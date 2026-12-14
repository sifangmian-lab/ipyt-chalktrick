"""Blind optical pitch estimation and physical-scale peak detection for E6 and synthetic profiles.

All methods operate purely on spatial optical profiles (x_mm, y) without any prior
mechanical period U*T, avoiding confirmation bias and period-doubling aliasing.
"""
from __future__ import annotations

import numpy as np
from scipy import signal


def _as_1d_arrays(x_mm: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    x = np.asarray(x_mm, dtype=float).ravel()
    vals = np.asarray(y, dtype=float).ravel()
    if x.size < 16 or x.size != vals.size:
        raise ValueError("x_mm and y must be 1D arrays of equal length >= 16.")
    if not np.all(np.isfinite(x)) or not np.all(np.isfinite(vals)):
        raise ValueError("x_mm and y must be finite.")
    dx = float(np.median(np.diff(x)))
    if dx <= 0.0:
        raise ValueError("x_mm must be strictly increasing.")
    return x, vals, dx


def estimate_pitch_acf(
    x_mm: np.ndarray,
    y: np.ndarray,
    *,
    min_lag_mm: float = 0.25,
    max_lag_mm: float | None = None,
) -> dict[str, float | None]:
    """Estimate spatial wavelength via normalized autocorrelation without U*T priors."""
    x, vals, dx = _as_1d_arrays(x_mm, y)
    span = float(x[-1] - x[0])
    if max_lag_mm is None:
        max_lag_mm = 0.45 * span

    detrended = signal.detrend(vals, type="linear")
    energy = float(np.dot(detrended, detrended))
    if energy <= 1e-24:
        return {"pitch_acf_mm": None, "acf_peak_value": 0.0}

    n = detrended.size
    nfft = 1 << int(np.ceil(np.log2(2 * n)))
    spec = np.fft.rfft(detrended, n=nfft)
    acf = np.fft.irfft(spec * np.conj(spec), n=nfft)[:n] / energy

    min_idx = max(2, int(np.ceil(min_lag_mm / dx)))
    max_idx = min(n - 2, int(np.floor(max_lag_mm / dx)))
    if max_idx <= min_idx + 2:
        return {"pitch_acf_mm": None, "acf_peak_value": 0.0}

    sub = acf[min_idx : max_idx + 1]
    max_pos = float(np.max(sub))
    if max_pos <= 0.05:
        return {"pitch_acf_mm": None, "acf_peak_value": max_pos}

    # Require a substantial correlation peak so sub-peaks inside split dashes do not trigger first
    height_thr = max(0.10, 0.50 * max_pos)
    prom_thr = max(0.05, 0.20 * max_pos)
    peaks, props = signal.find_peaks(sub, height=height_thr, prominence=prom_thr)
    if peaks.size == 0:
        # Fallback to global positive peak in valid lag range
        k_rel = int(np.argmax(sub))
    else:
        # Pick the first strong fundamental peak rather than 2*lambda
        k_rel = int(peaks[0])
        # If the very first peak is still noticeably weaker than the strongest peak (e.g. split dash sub-peak),
        # prefer the earliest peak within 75% of the global maximum.
        strong_mask = props["peak_heights"] >= 0.75 * max_pos
        if np.any(strong_mask):
            k_rel = int(peaks[np.flatnonzero(strong_mask)[0]])

    k = min_idx + k_rel
    if 1 <= k < n - 1:
        left, mid, right = acf[k - 1], acf[k], acf[k + 1]
        denom = left - 2.0 * mid + right
        delta = 0.5 * (left - right) / denom if abs(denom) > 1e-18 else 0.0
        delta = float(np.clip(delta, -0.5, 0.5))
    else:
        delta = 0.0
    lag_mm = float((k + delta) * dx)
    return {"pitch_acf_mm": lag_mm, "acf_peak_value": float(acf[k])}


def estimate_pitch_fft(
    x_mm: np.ndarray,
    y: np.ndarray,
    *,
    min_wavelength_mm: float = 0.25,
    max_wavelength_mm: float | None = None,
) -> dict[str, float | None]:
    """Estimate dominant fundamental spatial wavelength via Hann-windowed zero-padded FFT."""
    x, vals, dx = _as_1d_arrays(x_mm, y)
    span = float(x[-1] - x[0])
    if max_wavelength_mm is None:
        max_wavelength_mm = 0.45 * span

    detrended = signal.detrend(vals, type="linear")
    if float(np.std(detrended)) <= 1e-18:
        return {"pitch_fft_mm": None, "fft_power_ratio": 0.0}

    win = np.hanning(detrended.size)
    sig = detrended * win
    nfft = max(8192, 1 << int(np.ceil(np.log2(8 * sig.size))))
    freqs = np.fft.rfftfreq(nfft, d=dx)  # cycles per mm
    power = np.abs(np.fft.rfft(sig, n=nfft)) ** 2

    f_min = 1.0 / max(max_wavelength_mm, 1e-6)
    f_max = 1.0 / max(min_wavelength_mm, 1e-6)
    mask = (freqs >= f_min) & (freqs <= f_max)
    if not np.any(mask):
        return {"pitch_fft_mm": None, "fft_power_ratio": 0.0}

    idxs = np.flatnonzero(mask)
    p_sub = power[idxs]
    total_p = float(np.sum(p_sub))
    if total_p <= 1e-24:
        return {"pitch_fft_mm": None, "fft_power_ratio": 0.0}

    peaks, _ = signal.find_peaks(p_sub, height=0.15 * np.max(p_sub))
    if peaks.size == 0:
        best_rel = int(np.argmax(p_sub))
    else:
        best_rel = int(peaks[np.argmax(p_sub[peaks])])

    f0 = float(freqs[idxs[best_rel]])
    # Check if dominant peak is the 2nd harmonic of a real fundamental at f0/2
    if 0.5 * f0 >= f_min:
        half_mask = (freqs >= 0.45 * f0) & (freqs <= 0.55 * f0)
        if np.any(half_mask):
            p_half = float(np.max(power[half_mask]))
            if p_half >= 0.55 * float(p_sub[best_rel]):
                half_idx = np.flatnonzero(half_mask)[int(np.argmax(power[half_mask]))]
                f0 = float(freqs[half_idx])

    lam = 1.0 / max(f0, 1e-12)
    return {
        "pitch_fft_mm": float(lam),
        "fft_power_ratio": float(p_sub[best_rel] / total_p),
    }


def detect_peaks_physical(
    x_mm: np.ndarray,
    y: np.ndarray,
    min_distance_mm: float,
    *,
    prominence_frac: float = 0.15,
    min_prominence_abs: float | None = None,
) -> dict:
    """Detect peaks using an explicit physical minimum spacing (mm) and prominence threshold."""
    x, vals, dx = _as_1d_arrays(x_mm, y)
    dist_samples = max(1, int(round(float(min_distance_mm) / dx)))
    ymax = float(np.max(vals))
    if min_prominence_abs is not None:
        prom = float(min_prominence_abs)
    else:
        prom = float(prominence_frac) * max(ymax, 1e-18)

    peaks, props = signal.find_peaks(vals, distance=dist_samples, prominence=prom)
    px = x[peaks]
    spacings = np.diff(px) if peaks.size >= 2 else np.array([], dtype=float)
    if spacings.size >= 1:
        q25, med, q75 = [float(v) for v in np.quantile(spacings, [0.25, 0.5, 0.75])]
        iqr = q75 - q25
    else:
        med, iqr = None, None
    return {
        "peak_indices": peaks,
        "peak_x_mm": px,
        "peak_values": vals[peaks],
        "prominences": props["prominences"] if peaks.size else np.array([], dtype=float),
        "spacings_mm": spacings,
        "pitch_median_mm": med,
        "pitch_iqr_mm": iqr,
        "n_peaks": int(peaks.size),
        "dx_mm": dx,
        "min_distance_mm": float(min_distance_mm),
        "distance_samples": dist_samples,
        "prominence_threshold": prom,
    }


def blind_pitch_analysis(
    x_mm: np.ndarray,
    y: np.ndarray,
    *,
    prominence_frac: float = 0.15,
    min_distance_floor_mm: float = 0.25,
    distance_scale: float = 0.50,
    audit_scales: tuple[float, ...] = (0.25, 0.40, 0.50, 0.65, 0.80),
) -> dict:
    """Blindly estimate pitch via ACF + FFT consensus, detect peaks, and audit threshold sensitivity."""
    x, vals, dx = _as_1d_arrays(x_mm, y)
    acf_res = estimate_pitch_acf(x, vals)
    fft_res = estimate_pitch_fft(x, vals)
    l_acf = acf_res["pitch_acf_mm"]
    l_fft = fft_res["pitch_fft_mm"]

    if l_acf is not None and l_fft is not None:
        rel_diff = abs(l_acf - l_fft) / max(l_acf, l_fft)
        if rel_diff <= 0.20:
            lambda_blind = 0.5 * (l_acf + l_fft)
        elif float(acf_res["acf_peak_value"] or 0.0) >= 0.25:
            lambda_blind = l_acf
        else:
            lambda_blind = l_fft
    elif l_acf is not None:
        lambda_blind = l_acf
    elif l_fft is not None:
        lambda_blind = l_fft
    else:
        lambda_blind = None

    if lambda_blind is None:
        min_dist_mm = max(min_distance_floor_mm, 2.0 * dx)
    else:
        min_dist_mm = max(min_distance_floor_mm, distance_scale * lambda_blind)

    det = detect_peaks_physical(x, vals, min_dist_mm, prominence_frac=prominence_frac)
    med = det["pitch_median_mm"]

    sensitivity_audit = []
    if lambda_blind is not None:
        for sc in audit_scales:
            d_mm = max(min_distance_floor_mm, sc * lambda_blind)
            sub = detect_peaks_physical(x, vals, d_mm, prominence_frac=prominence_frac)
            sensitivity_audit.append({
                "scale": float(sc),
                "min_distance_mm": float(d_mm),
                "n_peaks": sub["n_peaks"],
                "pitch_median_mm": sub["pitch_median_mm"],
            })

    doubling_flag = False
    ratio_to_acf = None
    if med is not None and l_acf is not None and l_acf > 0.0:
        ratio_to_acf = float(med / l_acf)
        doubling_flag = bool(ratio_to_acf > 1.45 or ratio_to_acf < 0.70)

    return {
        **det,
        "pitch_acf_mm": l_acf,
        "acf_peak_value": acf_res["acf_peak_value"],
        "pitch_fft_mm": l_fft,
        "fft_power_ratio": fft_res["fft_power_ratio"],
        "lambda_blind_mm": lambda_blind,
        "ratio_peaks_to_acf": ratio_to_acf,
        "period_doubling_flag": doubling_flag,
        "sensitivity_audit": sensitivity_audit,
    }
