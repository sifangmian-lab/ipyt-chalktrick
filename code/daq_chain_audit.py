"""P1 (Review Item 12): DAQ chain mechanical resonance, sampling bandwidth & phase-skew audit.

Outputs to simulations/V4_P1_采集链带宽与同步相位审计_2026-12-15/.
Also provides CLI inspection tools (`--inspect-force-csv`, `--inspect-step-response`)
for hardware acceptance testing once physical sensors arrive.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import signal

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

CODE_DIR = Path(__file__).resolve().parent
ROOT = CODE_DIR.parent
OUT_DIR = ROOT / "simulations" / "V4_P1_采集链带宽与同步相位审计_2026-12-15"
NOMINAL_TRACE = ROOT / "simulations" / "V4_COMSOL_apparatus_upgrade_2026-12-03" / "apparatus_nominal.csv"


def save_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    keys = list(rows[0].keys())
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def load_nominal_settled(path: Path = NOMINAL_TRACE) -> dict[str, np.ndarray]:
    """Load COMSOL apparatus nominal trace (settled window t >= 0.35 s)."""
    cols = (
        "time_s", "board_speed_m_s", "gap_m", "normal_n", "side_n", "angle_rad", "bend_m",
        "centre_x_m", "centre_y_m", "vx_m_s", "vy_m_s", "omega_rad_s", "bend_rate_m_s",
        "mechanical_j", "board_power_w", "friction_power_w", "damping_power_w",
    )
    with path.open(encoding="utf-8-sig") as f:
        header = None
        for line in f:
            if line.startswith("% time_s"):
                header = line.removeprefix("%").strip().split(",")
                break
        if header is None:
            raise ValueError(f"Header not found in {path}")
        mat = np.loadtxt(f, delimiter=",", comments="%")
    idx = {name: i for i, name in enumerate(header)}
    t = mat[:, idx["time_s"]]
    keep = t >= 0.35
    t = t[keep]
    u = mat[keep, idx["board_speed_m_s"]]
    gap = mat[keep, idx["gap_m"]]
    normal = mat[keep, idx["normal_n"]]
    angle = mat[keep, idx["angle_rad"]]
    bend = mat[keep, idx["bend_m"]]
    xc = mat[keep, idx["centre_x_m"]]
    bp = mat[keep, idx["board_power_w"]]
    r_tot = bp / np.maximum(u, 1e-12)

    # Tip tangential displacement u_T at (zeta=1, r=0): phi(1) = 0.10, along = 0.5*L
    L = 0.080
    along = 0.5 * L
    across = 0.10 * bend
    u_tip = xc + along * np.sin(angle) + across * np.cos(angle)
    return {
        "t": t,
        "u_board": u,
        "gap": gap,
        "normal": normal,
        "r_tot": r_tot,
        "u_tip": u_tip,
        "angle": angle,
    }


def second_order_frf(f_hz: float, fn_hz: float, zeta: float = 0.02) -> tuple[float, float]:
    """Return amplitude gain |H(f)| and phase lag (deg, negative = delay) for 2nd-order transducer."""
    r = f_hz / max(fn_hz, 1e-9)
    denom = complex(1.0 - r * r, 2.0 * zeta * r)
    h = 1.0 / denom
    return float(abs(h)), float(np.degrees(np.angle(h)))


def audit_sensor_resonance(f_target_hz: float = 211.11) -> list[dict]:
    """Evaluate 10 N parallel-beam load-cell resonance vs board-side / piezo alternatives."""
    configs = [
        ("LC_1kg_soft (0.30 mm @ 10 N)", 10.0 / 0.30e-3),
        ("LC_1kg_typ (0.20 mm @ 10 N)", 10.0 / 0.20e-3),
        ("LC_1kg_stiff (0.10 mm @ 10 N)", 10.0 / 0.10e-3),
        ("LC_5kg_50N (0.15 mm @ 50 N)", 50.0 / 0.15e-3),
        ("Board_side_or_Piezo (k=2e6 N/m)", 2.0e6),
    ]
    masses_kg = [0.020, 0.050, 0.090, 0.150, 0.200, 0.250]
    rows = []
    for label, k_lc in configs:
        for m in masses_kg:
            fn = math.sqrt(k_lc / m) / (2.0 * math.pi)
            gain_211, phase_211 = second_order_frf(f_target_hz, fn, zeta=0.02)
            rows.append({
                "sensor_config": label,
                "k_lc_n_m": round(k_lc, 1),
                "suspended_mass_g": round(m * 1e3, 1),
                "fn_hz": round(fn, 2),
                "bw_ratio_fn_over_211": round(fn / f_target_hz, 3),
                "gain_at_211hz": round(gain_211, 3),
                "phase_deg_at_211hz": round(phase_211, 2),
                "usable_for_211hz_force": bool(fn >= 3.0 * f_target_hz),
            })
    return rows


def audit_pulse_sampling(trace: dict[str, np.ndarray], n_phases: int = 200) -> list[dict]:
    """Evaluate random-phase ADC sampling errors on peak force, contact pulse width & impulse."""
    t = trace["t"]
    n_sig = trace["normal"]
    g_sig = trace["gap"]

    # Extract clean reference contact intervals in settled trace
    in_c = n_sig > 0.05
    # Reference metrics over entire settled window
    ref_peak_med = []
    ref_dur_med = []
    ref_imp_med = []
    up = np.flatnonzero((~in_c[:-1]) & in_c[1:]) + 1
    dn = np.flatnonzero(in_c[:-1] & (~in_c[1:])) + 1
    if up.size and dn.size:
        if dn[0] < up[0]:
            dn = dn[1:]
        m = min(up.size, dn.size)
        for k in range(m):
            s0, s1 = max(0, up[k] - 1), min(t.size, dn[k] + 1)
            ref_peak_med.append(float(np.max(n_sig[s0:s1])))
            ref_dur_med.append(float(t[dn[k] - 1] - t[up[k]]) * 1e3)
            ref_imp_med.append(float(np.trapezoid(n_sig[s0:s1], t[s0:s1])) * 1e3)  # mN*s

    ref_peak = float(np.median(ref_peak_med))
    ref_dur = float(np.median(ref_dur_med))
    ref_imp = float(np.median(ref_imp_med))

    rates = [80.0, 240.0, 500.0, 1000.0, 2000.0, 5000.0, 10000.0, 20000.0]
    rows = []
    for fs in rates:
        dt_s = 1.0 / fs
        peak_errs = []
        dur_errs = []
        imp_errs = []
        missed_pulses = 0
        total_pulses = 0
        for iph in range(n_phases):
            phase = (iph / n_phases) * dt_s
            ts = np.arange(t[0] + phase, t[-1], dt_s)
            ns = np.interp(ts, t, n_sig)
            # Evaluate per reference pulse
            for k in range(len(ref_peak_med)):
                t_start = t[up[k]] - 0.1e-3
                t_end = t[dn[k] - 1] + 0.1e-3
                mask = (ts >= t_start) & (ts <= t_end)
                total_pulses += 1
                sub_n = ns[mask]
                sub_t = ts[mask]
                hits = sub_n > 0.05
                if not np.any(hits):
                    missed_pulses += 1
                    peak_errs.append(1.0)
                    dur_errs.append(1.0)
                    imp_errs.append(1.0)
                else:
                    pk = float(np.max(sub_n))
                    peak_errs.append(abs(pk - ref_peak_med[k]) / ref_peak_med[k])
                    dur_est = float(np.sum(hits)) * dt_s * 1e3
                    dur_errs.append(abs(dur_est - ref_dur_med[k]) / ref_dur_med[k])
                    if sub_t.size >= 2:
                        imp_est = float(np.trapezoid(sub_n, sub_t)) * 1e3
                    else:
                        imp_est = float(sub_n[0]) * dt_s * 1e3
                    imp_errs.append(abs(imp_est - ref_imp_med[k]) / ref_imp_med[k])

        rows.append({
            "sample_rate_hz": fs,
            "samples_per_cycle_4p737ms": round(4.7368e-3 * fs, 2),
            "samples_per_pulse_0p648ms": round(ref_dur * 1e-3 * fs, 2),
            "ref_peak_n": round(ref_peak, 4),
            "ref_pulse_ms": round(ref_dur, 4),
            "ref_impulse_mNs": round(ref_imp, 4),
            "pulse_miss_rate": round(missed_pulses / max(total_pulses, 1), 4),
            "peak_rel_err_mean": round(float(np.mean(peak_errs)), 4),
            "peak_rel_err_p95": round(float(np.percentile(peak_errs, 95)), 4),
            "dur_rel_err_p95": round(float(np.percentile(dur_errs, 95)), 4),
            "impulse_rel_err_p95": round(float(np.percentile(imp_errs, 95)), 4),
        })
    return rows


def compute_loop_work_per_cycle(t: np.ndarray, r_tot: np.ndarray, u_tip: np.ndarray, gap: np.ndarray) -> float:
    """Compute average cycle loop work W_loop = oint (-r) du_T (J/cycle) over settled liftoffs."""
    up = np.flatnonzero((gap[:-1] <= 0.0) & (gap[1:] > 0.0))
    if up.size < 3:
        raise ValueError("Insufficient liftoff cycles to compute periodic loop work.")
    i0, i1 = int(up[1]), int(up[-2])
    n_cyc = len(up) - 3
    w_tot = float(np.trapezoid(-r_tot[i0 : i1 + 1] * np.gradient(u_tip[i0 : i1 + 1], t[i0 : i1 + 1]), t[i0 : i1 + 1]))
    return w_tot / max(n_cyc, 1)


def audit_phase_skew_and_filtering(trace: dict[str, np.ndarray]) -> tuple[list[dict], dict]:
    """Quantify channel skew, Butterworth LPF, and 2nd-order load-cell resonance on loop work."""
    t = trace["t"]
    dt = float(np.median(np.diff(t)))
    fs = 1.0 / dt
    r_tot = trace["r_tot"]
    u_tip = trace["u_tip"]
    gap = trace["gap"]

    w_ref = compute_loop_work_per_cycle(t, r_tot, u_tip, gap)
    sign_ref = 1 if w_ref >= 0 else -1

    rows = []
    # 1. Pure inter-channel timing skew dt_skew in [-0.50, +0.50] ms (force shifted vs u_tip)
    skews_ms = np.linspace(-0.50, 0.50, 41)
    for dms in skews_ms:
        r_shift = np.interp(t - dms * 1e-3, t, r_tot, left=r_tot[0], right=r_tot[-1])
        w = compute_loop_work_per_cycle(t, r_shift, u_tip, gap)
        rel_err = abs(w - w_ref) / max(abs(w_ref), 1e-12)
        rows.append({
            "study": "channel_skew",
            "param_name": "skew_ms",
            "param_value": round(float(dms), 4),
            "phase_deg_211hz": round(float(dms * 1e-3 * 211.11 * 360.0), 2),
            "w_loop_ref_mj": round(w_ref * 1e3, 6),
            "w_loop_meas_mj": round(w * 1e3, 6),
            "rel_err": round(rel_err, 4),
            "sign_flipped": bool((w >= 0) != (w_ref >= 0)),
        })

    # 2. Causal 2nd-order Butterworth LPF on force channel
    for fc in (100.0, 150.0, 200.0, 300.0, 500.0, 800.0, 1200.0, 2000.0, 5000.0):
        b, a = signal.butter(2, fc / (0.5 * fs), btype="low")
        r_filt = signal.lfilter(b, a, r_tot)
        w = compute_loop_work_per_cycle(t, r_filt, u_tip, gap)
        rel_err = abs(w - w_ref) / max(abs(w_ref), 1e-12)
        rows.append({
            "study": "butterworth_causal",
            "param_name": "fc_hz",
            "param_value": fc,
            "phase_deg_211hz": round(-math.degrees(math.atan2(211.11, fc)) * 2.0, 2),
            "w_loop_ref_mj": round(w_ref * 1e3, 6),
            "w_loop_meas_mj": round(w * 1e3, 6),
            "rel_err": round(rel_err, 4),
            "sign_flipped": bool((w >= 0) != (w_ref >= 0)),
        })

    # 3. Load-cell 2nd-order mechanical resonance on force channel (zeta=0.02)
    for fn in (60.0, 80.0, 100.0, 120.0, 150.0, 250.0, 500.0, 1000.0, 2000.0):
        wn = 2.0 * math.pi * fn
        zeta = 0.02
        sys_c = signal.TransferFunction([wn * wn], [1.0, 2.0 * zeta * wn, wn * wn])
        _, r_res, _ = signal.lsim(sys_c, U=r_tot, T=t - t[0])
        w = compute_loop_work_per_cycle(t, r_res, u_tip, gap)
        rel_err = abs(w - w_ref) / max(abs(w_ref), 1e-12)
        _, ph = second_order_frf(211.11, fn, zeta=zeta)
        rows.append({
            "study": "load_cell_resonance",
            "param_name": "fn_hz",
            "param_value": fn,
            "phase_deg_211hz": round(ph, 2),
            "w_loop_ref_mj": round(w_ref * 1e3, 6),
            "w_loop_meas_mj": round(w * 1e3, 6),
            "rel_err": round(rel_err, 4),
            "sign_flipped": bool((w >= 0) != (w_ref >= 0)),
        })

    skew_rows = [r for r in rows if r["study"] == "channel_skew"]
    flip_skews = [abs(r["param_value"]) for r in skew_rows if r["sign_flipped"]]
    tol10_skews = [abs(r["param_value"]) for r in skew_rows if r["rel_err"] <= 0.10]
    crit_summary = {
        "w_loop_ref_mj": round(w_ref * 1e3, 6),
        "ref_sign": sign_ref,
        "max_tolerable_skew_10pct_ms": round(max(tol10_skews) if tol10_skews else 0.0, 4),
        "min_sign_flip_skew_ms": round(min(flip_skews), 4) if flip_skews else None,
        "note": "Positive skew_ms means force arrives delayed relative to u_tip.",
    }
    return rows, crit_summary


def inspect_force_csv(path: Path) -> dict:
    """Hardware acceptance inspector for an actual force-sensor CSV file."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    if not rows:
        raise ValueError(f"Empty CSV: {path}")
    t_col = next((c for c in ("time_s", "t", "time") if c in rows[0]), None)
    f_col = next((c for c in ("force_n", "normal_n", "resistance_n", "force") if c in rows[0]), None)
    if t_col is None or f_col is None:
        raise ValueError(f"Expected time and force columns in {list(rows[0].keys())}")
    t = np.array([float(r[t_col]) for r in rows], dtype=float)
    y = np.array([float(r[f_col]) for r in rows], dtype=float)
    dt = np.diff(t)
    fs = float(1.0 / np.median(dt))
    jitter_pct = float(np.std(dt) / np.median(dt) * 100.0)
    n0 = max(10, int(0.1 * y.size))
    drift_n = float(np.mean(y[-n0:]) - np.mean(y[:n0]))
    detrended = signal.detrend(y, type="linear")
    rms_n = float(np.std(detrended))
    freqs = np.fft.rfftfreq(detrended.size, d=float(np.median(dt)))
    amp = np.abs(np.fft.rfft(detrended * np.hanning(detrended.size)))
    dom_freq = float(freqs[int(np.argmax(amp[1:])) + 1]) if amp.size > 2 else 0.0
    return {
        "file": str(path),
        "n_samples": int(t.size),
        "duration_s": round(float(t[-1] - t[0]), 4),
        "sample_rate_hz": round(fs, 2),
        "dt_jitter_pct": round(jitter_pct, 3),
        "end_to_end_drift_n": round(drift_n, 5),
        "noise_rms_n": round(rms_n, 5),
        "dominant_freq_hz": round(dom_freq, 2),
        "meets_e2_steady_rate_200hz": bool(fs >= 200.0),
        "meets_dynamic_rate_5khz": bool(fs >= 5000.0),
    }


def inspect_step_response(path: Path) -> dict:
    """Estimate natural frequency fn and damping ratio zeta from free-decay step response CSV."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    t_col = next((c for c in ("time_s", "t", "time") if c in rows[0]), None)
    v_col = next((c for c in ("value", "force_n", "disp_mm", "normal_n") if c in rows[0]), None)
    if t_col is None or v_col is None:
        raise ValueError(f"Expected time and value columns in {list(rows[0].keys())}")
    t = np.array([float(r[t_col]) for r in rows], dtype=float)
    y = np.array([float(r[v_col]) for r in rows], dtype=float)
    y = y - np.mean(y[-max(10, y.size // 10) :])
    dt = float(np.median(np.diff(t)))
    peaks, _ = signal.find_peaks(y, distance=max(2, int(0.002 / dt)), prominence=0.05 * np.max(np.abs(y)))
    if peaks.size < 3:
        raise ValueError("Insufficient oscillation peaks to estimate damping.")
    tp = t[peaks]
    yp = np.abs(y[peaks])
    fd = float(1.0 / np.median(np.diff(tp)))
    n_cyc = peaks.size - 1
    delta = math.log(max(yp[0], 1e-12) / max(yp[-1], 1e-12)) / n_cyc
    zeta = delta / math.sqrt((2.0 * math.pi) ** 2 + delta**2)
    fn = fd / math.sqrt(max(1.0 - zeta**2, 1e-6))
    return {
        "file": str(path),
        "n_peaks": int(peaks.size),
        "fn_hz": round(fn, 2),
        "zeta": round(zeta, 4),
        "usable_for_211hz_force": bool(fn >= 633.0),
    }


def plot_results(res_rows: list[dict], samp_rows: list[dict], phase_rows: list[dict], crit: dict) -> None:
    # Fig 1: Sensor resonance & sampling errors
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.8), dpi=160)
    ax = axes[0]
    for cfg in dict.fromkeys(r["sensor_config"] for r in res_rows):
        sub = [r for r in res_rows if r["sensor_config"] == cfg]
        ax.plot([r["suspended_mass_g"] for r in sub], [r["fn_hz"] for r in sub], "-o", lw=1.8, ms=4, label=cfg)
    ax.axhline(211.11, color="#d62728", ls="--", lw=1.5, label="名义虚线基频 211.1 Hz")
    ax.axhline(633.33, color="#2ca02c", ls=":", lw=1.5, label="3×安全带宽门槛 633 Hz")
    ax.set_yscale("log")
    ax.set_xlabel("测力端悬吊随动质量 (g)")
    ax.set_ylabel("系统一阶共振频率 $f_n$ (Hz)")
    ax.set_title("10 N 平行梁传感器悬吊负载共振排雷")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=7.5, loc="upper right")

    ax = axes[1]
    fs = [r["sample_rate_hz"] for r in samp_rows]
    ax.plot(fs, [r["peak_rel_err_p95"] * 100 for r in samp_rows], "-s", lw=1.8, label="峰值法向力 95% 误差 (%)")
    ax.plot(fs, [r["dur_rel_err_p95"] * 100 for r in samp_rows], "-^", lw=1.8, label="接触脉宽 95% 误差 (%)")
    ax.plot(fs, [r["impulse_rel_err_p95"] * 100 for r in samp_rows], "-o", lw=1.8, label="单次冲量 95% 误差 (%)")
    ax.axvline(80.0, color="#d62728", ls="--", lw=1.2, label="HX711 上限 80 SPS")
    ax.axvline(5000.0, color="#2ca02c", ls=":", lw=1.4, label="动态推荐 ≥5 kS/s")
    ax.set_xscale("log")
    ax.set_xlabel("ADC 采样率 (Hz)")
    ax.set_ylabel("随机触发相位 95 分位相对误差 (%)")
    ax.set_title("4.737 ms 周期 / 0.648 ms 接触脉宽采样误差")
    ax.set_ylim(-2, 108)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=7.5, loc="upper right")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig1_sensor_resonance_and_sampling.png")
    plt.close(fig)

    # Fig 2: Phase skew & LPF/resonance effect on loop work
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.8), dpi=160)
    ax = axes[0]
    sk = [r for r in phase_rows if r["study"] == "channel_skew"]
    ax.plot([r["param_value"] for r in sk], [r["w_loop_meas_mj"] for r in sk], "-o", ms=3.5, lw=1.8, color="#1f77b4", label="含时延测量环路功")
    ax.axhline(crit["w_loop_ref_mj"], color="#2ca02c", ls="--", lw=1.4, label=f"零误差真值 ({crit['w_loop_ref_mj']:.4f} mJ)")
    ax.axhline(0.0, color="black", lw=1.0, ls=":")
    ax.axvspan(-0.10, 0.10, color="#2ca02c", alpha=0.12, label="±0.10 ms 同步窗口")
    ax.set_xlabel("力—位移通道时延 Δt (ms，正值表示力滞后)")
    ax.set_ylabel("单周期环路功 ∮(-r) du_T (mJ)")
    ax.set_title("通道同步时延对高频环路功数值与符号的影响")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    ax = axes[1]
    lpf = [r for r in phase_rows if r["study"] == "butterworth_causal"]
    res = [r for r in phase_rows if r["study"] == "load_cell_resonance"]
    ax.plot([r["param_value"] for r in lpf], [r["rel_err"] * 100 for r in lpf], "-s", lw=1.8, label="二阶因果 Butterworth 滤波 (f_c)")
    ax.plot([r["param_value"] for r in res], [r["rel_err"] * 100 for r in res], "-o", lw=1.8, label="传感器二阶机械共振 (f_n, ζ=0.02)")
    ax.axhline(10.0, color="#2ca02c", ls="--", lw=1.2, label="10% 相对误差红线")
    ax.set_xscale("log")
    ax.set_xlabel("截止频率 f_c 或传感器固有频率 f_n (Hz)")
    ax.set_ylabel("环路功相对误差 (%)")
    ax.set_title("抗混叠滤波与传感器共振对环路功的相移畸变")
    ax.set_ylim(0, min(250, max([r["rel_err"] * 100 for r in lpf + res]) * 1.1))
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig2_phase_skew_loop_work.png")
    plt.close(fig)


def run_full_audit() -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    trace = load_nominal_settled()
    res_rows = audit_sensor_resonance()
    samp_rows = audit_pulse_sampling(trace)
    phase_rows, crit = audit_phase_skew_and_filtering(trace)

    save_csv(OUT_DIR / "sensor_resonance_sweep.csv", res_rows)
    save_csv(OUT_DIR / "pulse_sampling_error.csv", samp_rows)
    save_csv(OUT_DIR / "phase_skew_and_filter_loop_work.csv", phase_rows)
    plot_results(res_rows, samp_rows, phase_rows, crit)

    summary = {
        "nominal_freq_hz": 211.11,
        "recommended_min_sensor_fn_hz": 633.33,
        "crit_loop_work": crit,
        "sampling_80hz": next(r for r in samp_rows if r["sample_rate_hz"] == 80.0),
        "sampling_1khz": next(r for r in samp_rows if r["sample_rate_hz"] == 1000.0),
        "sampling_5khz": next(r for r in samp_rows if r["sample_rate_hz"] == 5000.0),
        "sampling_10khz": next(r for r in samp_rows if r["sample_rate_hz"] == 10000.0),
        "sampling_20khz": next(r for r in samp_rows if r["sample_rate_hz"] == 20000.0),
        "lc_1kg_typ_at_150g": next(
            r for r in res_rows if "LC_1kg_typ" in r["sensor_config"] and r["suspended_mass_g"] == 150.0
        ),
        "board_side_at_150g": next(
            r for r in res_rows if "Board_side" in r["sensor_config"] and r["suspended_mass_g"] == 150.0
        ),
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    md = f"""# 采集链机械共振、采样带宽与同步相位审计结果说明 · 2026-12-15

本目录对应[阶段性研究报告严谨性评审与改进建议（第 12 项）](../../docs/研究记录/阶段性研究报告严谨性评审与改进建议_2026-12-14.md#12-按接触脉宽和相位误差设计高速采集)的 **P1** 硬件采集链专项定量审计，由 [code/daq_chain_audit.py](../../code/daq_chain_audit.py) 基于归档 [apparatus_nominal.csv](../V4_COMSOL_apparatus_upgrade_2026-12-03/apparatus_nominal.csv) 稳态轨迹（`t ≥ 0.35 s`，周期 `4.737 ms / 211.11 Hz`，接触脉宽 `0.648 ms`）计算生成。

---

## 一、核心定量结论

1. **1 kg (10 N) 平行梁传感器悬吊夹具的机械共振排雷（[sensor_resonance_sweep.csv](sensor_resonance_sweep.csv)）**：
   - 典型 `10 N` 平行梁传感器满量程挠度 `0.20 mm`（$k_{{\\rm LC}}=50,000\\text{{ N/m}}$），若按 `chalk-apparatus-v3` 原装配在传感端悬吊 `150 g` 夹具组件（`P01+P02+P03+P04+紧固件`），系统一阶固有频率仅 **`{summary['lc_1kg_typ_at_150g']['fn_hz']} Hz`**（低于 `211.1 Hz` 虚线基频！），在 `211.1 Hz` 处幅值衰减至 `{summary['lc_1kg_typ_at_150g']['gain_at_211hz']}×` 且产生 **`{summary['lc_1kg_typ_at_150g']['phase_deg_at_211hz']}°`** 相位反转。
   - 因此 **`10 N` 平行梁 + `HX711` 仅适用于阶段 B 稳滑 E2/E6（或静载/平均预载校核）**；若测高速 `211 Hz` 动态脉冲，必须改用高刚度测力方案（如黑板底座侧低质量压电传感器或 $k\\ge 2\\times 10^6\\text{{ N/m}}$ 方案，150 g 负载下 $f_n={summary['board_side_at_150g']['fn_hz']}\\text{{ Hz}}$）。

2. **采样率对 0.648 ms 接触脉宽与峰值力的影响（[pulse_sampling_error.csv](pulse_sampling_error.csv)）**：
   - **`80 SPS (HX711)`**：漏脉率 **`{summary['sampling_80hz']['pulse_miss_rate']*100:.1f}%`**，峰值力/脉宽/冲量 95% 误差均为 **`100%`**（完全不可用）；
   - **`1 kS/s`**：每脉宽仅 `0.65` 点，95% 峰值力误差 **`{summary['sampling_1khz']['peak_rel_err_p95']*100:.1f}%`**、脉宽误差 **`{summary['sampling_1khz']['dur_rel_err_p95']*100:.1f}%`**；
   - **`5 kS/s`**：每脉宽 `3.24` 点，95% 峰值力误差降至 **`{summary['sampling_5khz']['peak_rel_err_p95']*100:.1f}%`**、冲量误差 **`{summary['sampling_5khz']['impulse_rel_err_p95']*100:.1f}%`**；
   - **`10–20 kS/s`**：95% 峰值力误差降至 **`{summary['sampling_10khz']['peak_rel_err_p95']*100:.1f}%` / `{summary['sampling_20khz']['peak_rel_err_p95']*100:.1f}%`**，脉冲波形分辨可靠。

3. **通道同步时延与滤波对高频环路功 $\\oint (-r)\\,\\mathrm du_T$ 的影响（[phase_skew_and_filter_loop_work.csv](phase_skew_and_filter_loop_work.csv)）**：
   - 名义轨迹单周期参考环路功 $W_{{\\rm loop,ref}} = {crit['w_loop_ref_mj']:.5f}\\text{{ mJ}}$。
   - **10% 误差容许时延红线**：$|\\Delta t| \\le {crit['max_tolerable_skew_10pct_ms']:.3f}\\text{{ ms}}$；
   - **环路功符号翻转临界时延**：$|\\Delta t| \\ge {crit['min_sign_flip_skew_ms']}\\text{{ ms}}$（若采用因果二阶低通滤波且 $f_c \\le 800\\text{{ Hz}}$，相移同样导致环路功显著失真）。

---

## 二、图表与实测自检入口

- [图1 传感器机械共振与采样误差](fig1_sensor_resonance_and_sampling.png)
- [图2 同步时延与滤波对环路功的影响](fig2_phase_skew_loop_work.png)
- 规程文档：[分层采集链选型与同步验收规程（2026-12-15）](../../docs/实验指导/分层采集链选型与同步验收规程_2026-12-15.md)

复现审计与硬件实测验收命令：
```powershell
python -X utf8 -B code/daq_chain_audit.py
python -X utf8 -B code/daq_chain_audit.py --inspect-force-csv <force.csv>
python -X utf8 -B code/daq_chain_audit.py --inspect-step-response <decay.csv>
```
"""
    (OUT_DIR / "结果说明.md").write_text(md, encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="DAQ chain resonance, bandwidth & phase skew audit.")
    parser.add_argument("--inspect-force-csv", type=Path, default=None, help="Inspect measured force CSV")
    parser.add_argument("--inspect-step-response", type=Path, default=None, help="Inspect free-decay step response CSV")
    args = parser.parse_args()

    if args.inspect_force_csv is not None:
        print(json.dumps(inspect_force_csv(args.inspect_force_csv), indent=2, ensure_ascii=False))
        return
    if args.inspect_step_response is not None:
        print(json.dumps(inspect_step_response(args.inspect_step_response), indent=2, ensure_ascii=False))
        return

    summary = run_full_audit()
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
