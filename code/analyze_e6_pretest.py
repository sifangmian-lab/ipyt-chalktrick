"""Extract E6 optical profiles and endpoint sensitivity from the 2026-11-13 JPEGs."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ExifTags
from scipy import ndimage, signal


REPO = Path(__file__).resolve().parents[1]
EXPOSURES = ("dark", "normal", "light")
COLORS = {"dark": "#7b5589", "normal": "#187987", "light": "#b96527"}
BANDS = ((75, 245), (309, 455), (549, 707))
START, END = 1600, 3000
X = np.arange(START, END + 1)
THRESHOLDS = (20, 30, 40)
AXIS = np.array([-0.385, 0.923])
AXIS /= np.linalg.norm(AXIS)
ROTATION = np.vstack((AXIS, [AXIS[1], -AXIS[0]]))
AFFINE = np.column_stack((ROTATION, [2300, 400] - ROTATION @ [1536, 2048]))
ROTATE = np.vstack((AFFINE, [0, 0, 1]))


def save_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({
                key: f"{value:.10g}" if isinstance(value, (float, np.floating)) else value
                for key, value in row.items()
            })


def read_photo(path):
    data = path.read_bytes()
    # Use stored pixel coordinates for the original ruler and band geometry.
    rgb = cv2.imdecode(np.frombuffer(data, dtype=np.uint8),
                       cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
    with Image.open(path) as photo:
        exif = photo.getexif()
        tags = exif.get_ifd(ExifTags.IFD.Exif)
        metadata = {
            "file": path.name,
            "sha256": hashlib.sha256(data).hexdigest(),
            "size_px": list(photo.size),
            "orientation": exif.get(274, 1),
            "exposure_time_s": float(tags[33434]),
            "f_number": float(tags[33437]),
            "iso": tags[34855],
            "exposure_bias_ev": float(tags[37380]),
        }
    if rgb is None or rgb.shape[:2] != (4096, 3072):
        raise ValueError(f"Unexpected source image dimensions: {path}")
    return rgb, metadata


def sift_features(gray, sift):
    half = cv2.resize(gray, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    return sift.detectAndCompute(half, None)


def register(source, reference):
    keys, descriptors = source
    ref_keys, ref_descriptors = reference
    pairs = cv2.BFMatcher(cv2.NORM_L2).knnMatch(descriptors, ref_descriptors, k=2)
    matches = [a for a, b in pairs if a.distance < 0.75 * b.distance]
    src = np.float32([keys[m.queryIdx].pt for m in matches]).reshape(-1, 1, 2)
    dst = np.float32([ref_keys[m.trainIdx].pt for m in matches]).reshape(-1, 1, 2)
    half_transform, mask = cv2.findHomography(src, dst, cv2.RANSAC, 2.0)
    if half_transform is None:
        raise ValueError("SIFT matches did not support a homography")
    twice = np.diag([2.0, 2.0, 1.0])
    transform = twice @ half_transform @ np.linalg.inv(twice)
    rotated = cv2.transform(2 * dst, AFFINE)[:, 0]
    x, y = rotated.T
    in_band = np.logical_or.reduce([(y >= a) & (y < b) for a, b in BANDS])
    inliers = mask.ravel().astype(bool)
    roi = (x >= START) & (x <= END) & in_band & inliers
    residual = 2 * np.linalg.norm(cv2.perspectiveTransform(src, half_transform) - dst, axis=2).ravel()
    center = np.float32([[[1536, 2048]]])
    audit = {
        "ratio_test_matches": len(matches),
        "inliers": int(inliers.sum()),
        "roi_inliers": int(roi.sum()),
        "roi_median_residual_px": float(np.median(residual[roi])) if roi.any() else None,
        "roi_p95_residual_px": float(np.quantile(residual[roi], 0.95)) if roi.any() else None,
        "mapped_image_center_displacement_px": (cv2.perspectiveTransform(center, transform) - center)[0, 0].tolist(),
        "source_to_normal_homography": transform.tolist(),
    }
    return transform, audit


def source_highlights(rgb, transform):
    inverse = np.linalg.inv(transform)
    counts = []
    for low, high in BANDS:
        corners = np.float32([[[START, low], [END, low], [END, high - 1], [START, high - 1]]])
        native = cv2.perspectiveTransform(corners, inverse)[0]
        x0, y0 = np.floor(native.min(axis=0)).astype(int)
        x1, y1 = np.ceil(native.max(axis=0)).astype(int)
        if x0 < 0 or y0 < 0 or x1 >= rgb.shape[1] or y1 >= rgb.shape[0]:
            raise ValueError("Analysis band extends outside the original photo")
        mask = np.zeros((y1 - y0 + 1, x1 - x0 + 1), dtype=np.uint8)
        vertices = np.rint((native - [x0, y0]) * 256).astype(np.int32)
        cv2.fillConvexPoly(mask, vertices, 1, shift=8)
        rgb_max = rgb[y0:y1 + 1, x0:x1 + 1][mask != 0].max(axis=1)
        counts.append({
            "pixels": int(rgb_max.size),
            "max_channel": int(rgb_max.max()),
            "any_channel_ge_250": int(np.count_nonzero(rgb_max >= 250)),
            "any_channel_eq_255": int(np.count_nonzero(rgb_max == 255)),
        })
    return counts


def ruler_scale(normal):
    strip = normal[840:845, START:END + 1].mean(axis=0)
    minima, _ = signal.find_peaks(-strip, distance=8, prominence=12)
    if len(minima) != 97 or not np.all((np.diff(minima) >= 13) & (np.diff(minima) <= 16)):
        raise ValueError("The ruler interval check failed")
    # Refine local minima using a parabola through the three sampled pixels.
    left, mid, right = strip[minima - 1], strip[minima], strip[minima + 1]
    tick_x = START + minima + 0.5 * (left - right) / (left - 2 * mid + right)
    mm = np.arange(len(tick_x))
    slope, intercept = np.polyfit(mm, tick_x, 1)
    return {
        "px_per_mm": float(slope),
        "thirds_px_per_mm": [float(np.polyfit(mm[i], tick_x[i], 1)[0]) for i in np.array_split(mm, 3)],
        "fit_rms_px": float(np.sqrt(np.mean((tick_x - (slope * mm + intercept)) ** 2))),
        "tick_x_px": tick_x.tolist(),
    }


def measure_band(rectified, low, high):
    band = rectified[low:high].astype(float)
    background = np.median(np.vstack((band[:13], band[-13:])), axis=0)
    contrast = band - background
    integrated = contrast.sum(axis=0)
    smoothed = ndimage.gaussian_filter1d(integrated, 2)
    corrected = smoothed - ndimage.median_filter(smoothed, 101)
    # A light transverse smoothing stabilizes half-height crossings on grainy chalk.
    transverse = ndimage.gaussian_filter1d(contrast, 1, axis=0)
    roi = slice(START, END + 1)
    return (background[roi], integrated[roi], smoothed[roi], corrected[roi], transverse[:, roi])


def threshold_crossing(values, peak, threshold, step):
    side = values[peak::step] if step > 0 else values[peak::-1]
    indices = np.flatnonzero(side < threshold)
    if not len(indices) or indices[0] == 0:
        return None
    i = indices[0]
    fraction = (side[i - 1] - threshold) / (side[i - 1] - side[i])
    return float(peak + step * (i - 1 + fraction))


def interval_samples(values, low, high):
    interior = np.arange(np.floor(low) + 1, np.ceil(high))
    x = np.r_[low, interior, high]
    return x, np.interp(x, np.arange(len(values)), values)


def measure_mark(window, x0, scale):
    peak = int(np.argmax(window))
    height = float(window[peak])
    result = {"peak_x_px": x0 + peak, "peak_intensity_gray_px": height}
    for pct in THRESHOLDS:
        for name, step in (("start", -1), ("end", 1)):
            pos = threshold_crossing(window, peak, height * pct / 100, step)
            result[f"{name}_{pct}_px"] = x0 + pos if pos is not None else None
    low, high = result["start_30_px"], result["end_30_px"]
    result.update({
        "length_30_mm": None, "plateau_gray_px": None, "terminal_gray_px": None,
        "terminal_to_plateau": None, "normalized_terminal_slope": None,
        "area_30_gray_px_mm": None, "end_30_mm_from_roi_start": None,
    })
    if low is None or high is None:
        return result
    length = high - low
    _, central = interval_samples(window, low - x0 + 0.2 * length, high - x0 - 0.2 * length)
    tail_x, tail_y = interval_samples(window, high - x0 - 0.05 * length, high - x0)
    full_x, full_y = interval_samples(window, low - x0, high - x0)
    plateau = float(np.median(central))
    terminal = float(np.trapezoid(tail_y, tail_x) / (0.05 * length))
    slope = float((tail_y[-1] - tail_y[0]) / (0.05 * length))
    result.update({
        "length_30_mm": length / scale,
        "plateau_gray_px": plateau,
        "terminal_gray_px": terminal,
        "terminal_to_plateau": terminal / plateau if plateau > 0 else None,
        "normalized_terminal_slope": abs(slope) * length / plateau if plateau > 0 else None,
        "area_30_gray_px_mm": float(np.trapezoid(full_y, full_x) / scale),
        "end_30_mm_from_roi_start": (high - START) / scale,
    })
    return result


def analyze_stroke(stroke, data, scale, *, min_distance_px=35, min_prominence=300.0, prominence_frac=None):
    normal = data["normal"][3]
    prom = float(prominence_frac * np.max(normal)) if prominence_frac is not None else float(min_prominence)
    peaks, _ = signal.find_peaks(normal, distance=int(min_distance_px), prominence=prom)
    boundaries = np.r_[0, (peaks[1:] + peaks[:-1]) // 2, len(normal)]
    candidates, metrics, profiles = [], [], []
    mark_at = np.repeat(np.arange(len(peaks)), np.diff(boundaries))
    for j, p in enumerate(peaks):
        low, high = int(boundaries[j]), int(boundaries[j + 1])
        mark_id = f"L{stroke}-{j + 1:02d}"
        results = {
            name: measure_mark(data[name][3][low:high], START + low, scale)
            for name in EXPOSURES
        }
        flags = []
        if j == 0 or j == len(peaks) - 1:
            flags.append("roi_edge")
        if max(p - low, high - 1 - p) > 62:
            flags.append("long_window")
        if max(abs(row["peak_x_px"] - (START + p)) for row in results.values()) > 10:
            flags.append("peak_mismatch")
        if any(row[f"end_{pct}_px"] is None for row in results.values() for pct in THRESHOLDS):
            flags.append("missing_end_crossing")
        ends = [row["end_30_px"] for row in results.values()]
        normal_result = results["normal"]
        end20, end40 = normal_result["end_20_px"], normal_result["end_40_px"]
        local_only = measure_mark(data["normal"][2][low:high], START + low, scale)
        local_end = local_only["end_30_px"]
        local_peak_matched = abs(local_only["peak_x_px"] - (START + p)) <= 10
        compare_baseline = not flags and local_peak_matched and local_end is not None
        plateau = [row["plateau_gray_px"] for row in results.values()]
        ratios = [row["terminal_to_plateau"] for row in results.values()]
        candidates.append({
            "stroke_id": stroke,
            "mark_id": mark_id,
            "included": int(not flags),
            "exclusion_reason": "|".join(flags),
            "window_start_x_px": START + low,
            "window_last_x_px": START + high - 1,
            "normal_peak_x_px": START + p,
            "spacing_from_previous_peak_mm": (p - peaks[j - 1]) / scale if j else None,
            "end_30_exposure_range_px": max(ends) - min(ends) if not flags else None,
            "normal_end_20_to_40_range_px": abs(end20 - end40) if not flags else None,
            "normal_local_only_peak_x_px": local_only["peak_x_px"],
            "normal_local_only_end_30_px": local_end,
            "normal_end_30_baseline_shift_px": local_end - normal_result["end_30_px"] if compare_baseline else None,
            "plateau_exposure_range_over_normal": (
                (max(plateau) - min(plateau)) / normal_result["plateau_gray_px"]
                if not flags and all(plateau) else None
            ),
            "terminal_ratio_exposure_range_over_normal": (
                (max(ratios) - min(ratios)) / normal_result["terminal_to_plateau"]
                if not flags and all(ratios) else None
            ),
        })
        for name, result in results.items():
            metrics.append({
                "stroke_id": stroke, "mark_id": mark_id, "exposure": name,
                "included": int(not flags), **result,
            })
    for name in EXPOSURES:
        background, integrated, smoothed, corrected, transverse = data[name]
        for i, x in enumerate(X):
            j = mark_at[i]
            result = metrics[j * len(EXPOSURES) + EXPOSURES.index(name)]
            plateau = result["plateau_gray_px"]
            width = None
            low, high = result["start_30_px"], result["end_30_px"]
            if result["included"] and low is not None and high is not None and low <= x <= high:
                column = transverse[:, i]
                peak = int(np.argmax(column))
                half = column[peak] / 2
                left = threshold_crossing(column, peak, half, -1)
                right = threshold_crossing(column, peak, half, 1)
                if half > 0 and left is not None and right is not None:
                    width = right - left
            profiles.append({
                "stroke_id": stroke, "exposure": name, "x_px": x,
                "x_mm_from_roi_start": (x - START) / scale,
                "background_gray": background[i],
                "integrated_contrast_gray_px": integrated[i],
                "smoothed_contrast_gray_px": smoothed[i],
                "intensity_gray_px": corrected[i],
                "candidate_window_id": result["mark_id"],
                "intensity_over_plateau": corrected[i] / plateau if result["included"] and plateau else None,
                "transverse_fwhm_px": width,
            })
    return candidates, metrics, profiles


def save_figures(out, normal, data, candidates, metrics, scale):
    fig, axes = plt.subplots(4, 1, figsize=(12, 8), layout="constrained", sharex=True,
                             gridspec_kw={"height_ratios": [2.7, 1, 1, 1]})
    pos = (X - START) / scale
    axes[0].imshow(normal[45:900, START:END + 1], cmap="gray", vmin=25, vmax=190,
                   extent=(-0.5 / scale, pos[-1] + 0.5 / scale, 899.5, 44.5), aspect="auto")
    axes[0].set_title("E6 | Normal exposure, measurement bands and candidate peaks", loc="left")
    axes[0].set_ylabel("Cross-track [px]")
    axes[0].plot([], [], "|", color="#69d9e2", label="Included")
    axes[0].plot([], [], "x", color="#ffb575", label="Excluded")
    legend = axes[0].legend(loc="lower right", ncol=2, facecolor="#303030", labelcolor="white")
    legend.get_frame().set_edgecolor("#303030")
    for i, (low, high) in enumerate(BANDS, 1):
        axes[0].axhspan(low, high, color="#71dee4", alpha=0.12)
        ax = axes[i]
        for name in EXPOSURES:
            ax.plot(pos, data[name][i - 1][3], color=COLORS[name], label=name, lw=1)
        for row in candidates:
            if row["stroke_id"] == i:
                p = (row["normal_peak_x_px"] - START) / scale
                axes[0].plot(p, low + 8, marker="|" if row["included"] else "x", ms=5,
                             color="#69d9e2" if row["included"] else "#ffb575")
                if not row["included"]:
                    ax.axvline(p, lw=0.8, ls=":", color="#a86a3c", alpha=0.7)
        ax.axhline(0, color="#a2aab0", lw=0.7)
        ax.set_ylabel(f"Stroke {i}\n[gray × px]")
        ax.grid(axis="x", alpha=0.2)
    axes[1].legend(frameon=False, ncol=3, loc="upper right")
    axes[-1].set(xlabel="Distance along writing direction from ROI start [mm]", xlim=(pos[0], pos[-1]))
    fig.savefig(out / "stroke_profiles.png", dpi=160)
    plt.close(fig)

    included = [r for r in candidates if r["included"]]
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.8), layout="constrained", sharex="row", sharey="row")
    for i, (top, bottom) in enumerate(zip(*axes), 1):
        rows = [r for r in included if r["stroke_id"] == i]
        sample = rows[len(rows) // 2]
        mark = sample["mark_id"]
        peak = sample["normal_peak_x_px"]
        sl = slice(sample["window_start_x_px"] - START, sample["window_last_x_px"] - START + 1)
        for result in metrics:
            if result["mark_id"] != mark:
                continue
            name = result["exposure"]
            profile = data[name][i - 1][3][sl] / result["plateau_gray_px"]
            top.plot((X[sl] - peak) / scale, profile, color=COLORS[name], label=name)
            end = (result["end_30_px"] - peak) / scale
            top.axvline(end, color=COLORS[name], lw=1, ls=":")
        top.set_title(mark)
        bottom.scatter([r["end_30_exposure_range_px"] for r in rows],
                       [r["normal_end_20_to_40_range_px"] for r in rows],
                       color=COLORS["normal"], s=20, alpha=0.8)
        bottom.set_title(f"Stroke {i} ({len(rows)} candidates)")
        bottom.axvline(1, color="#a2aab0", lw=0.8, ls=":")
        for ax in (top, bottom):
            ax.grid(alpha=0.17)
    axes[0, 0].set_ylabel("Intensity / mid-mark median")
    axes[1, 0].set_ylabel("Endpoint shift, 20–40% threshold [px]")
    axes[0, 1].set_xlabel("Distance from normal peak [mm]")
    axes[1, 1].set_xlabel("Endpoint range across exposures [px]")
    axes[1, 0].set_xlim(0, 1.06 * max(r["end_30_exposure_range_px"] for r in included))
    axes[1, 0].set_ylim(0, 1.06 * max(r["normal_end_20_to_40_range_px"] for r in included))
    axes[0, 2].legend(frameon=False, fontsize=9)
    fig.savefig(out / "endpoint_comparison.png", dpi=160)
    plt.close(fig)


def quantiles(values):
    return [float(x) for x in np.quantile(values, [0.25, 0.5, 0.75])]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--photos", type=Path, default=REPO / "docs/研究记录/E6pictures")
    parser.add_argument("--out", type=Path, default=REPO / "experiments/E6_20261113_profiles")
    parser.add_argument("--min-peak-distance-mm", type=float, default=None,
                        help="Minimum inter-peak distance in physical mm (overrides --min-peak-distance-px)")
    parser.add_argument("--min-peak-distance-px", type=int, default=35,
                        help="Minimum inter-peak distance in pixels (default: 35)")
    parser.add_argument("--min-prominence", type=float, default=300.0,
                        help="Minimum peak prominence in encoded gray*px (default: 300.0)")
    parser.add_argument("--prominence-frac", type=float, default=None,
                        help="Optional relative prominence fraction of stroke peak maximum (overrides --min-prominence)")
    parser.add_argument("--blind-acf-audit", action="store_true",
                        help="Run blind ACF/FFT consensus audit from peak_detection.py")
    args = parser.parse_args()
    cv2.setRNGSeed(0)
    sift = cv2.SIFT_create(nfeatures=12000)
    normal_rgb, normal_meta = read_photo(args.photos / "normal.jpg")
    normal_gray = cv2.cvtColor(normal_rgb, cv2.COLOR_BGR2GRAY)
    reference = sift_features(normal_gray, sift)
    data, audit = {}, {}
    for name in (*EXPOSURES, *(f"empty-{name}" for name in EXPOSURES)):
        if name == "normal":
            rgb, gray, metadata = normal_rgb, normal_gray, normal_meta
            transform = np.eye(3)
        else:
            rgb, metadata = read_photo(args.photos / f"{name}.jpg")
            gray = cv2.cvtColor(rgb, cv2.COLOR_BGR2GRAY)
            transform, registration = register(sift_features(gray, sift), reference)
            metadata["registration_to_normal"] = registration
        audit[name] = metadata
        if name.startswith("empty"):
            continue
        total_transform = ROTATE @ transform
        metadata["roi_highlights_by_stroke"] = source_highlights(rgb, total_transform)
        rectified = cv2.warpPerspective(gray, total_transform, (4600, 900), flags=cv2.INTER_LINEAR)
        if name == "normal":
            normal = rectified
        data[name] = [measure_band(rectified, low, high) for low, high in BANDS]

    ruler = ruler_scale(normal)
    scale = ruler["px_per_mm"]
    min_distance_px = (
        max(1, int(round(args.min_peak_distance_mm * scale)))
        if args.min_peak_distance_mm is not None
        else int(args.min_peak_distance_px)
    )
    min_distance_mm = float(min_distance_px / scale)
    candidates, metrics, profiles = [], [], []
    blind_audits = {}
    if args.blind_acf_audit:
        from peak_detection import blind_pitch_analysis  # noqa: E402
    for stroke in range(1, len(BANDS) + 1):
        results = analyze_stroke(
            stroke,
            {name: rows[stroke - 1] for name, rows in data.items()},
            scale,
            min_distance_px=min_distance_px,
            min_prominence=args.min_prominence,
            prominence_frac=args.prominence_frac,
        )
        for destination, rows in zip((candidates, metrics, profiles), results):
            destination.extend(rows)
        if args.blind_acf_audit:
            x_mm = (X - START) / scale
            blind_audits[stroke] = blind_pitch_analysis(
                x_mm, data["normal"][stroke - 1][3],
                prominence_frac=args.prominence_frac if args.prominence_frac is not None else 0.15,
            )
    included = [row for row in candidates if row["included"]]
    exposure = [row["end_30_exposure_range_px"] for row in included]
    thresholds = [row["normal_end_20_to_40_range_px"] for row in included]
    baseline = [abs(row["normal_end_30_baseline_shift_px"]) for row in included
                if row["normal_end_30_baseline_shift_px"] is not None]
    summary = {
        "images": audit, "ruler": ruler, "roi_x_px_inclusive": [START, END],
        "stroke_y_bands_px_half_open": BANDS, "normal_to_measurement_affine": AFFINE.tolist(),
        "processing": {
            "background_side_pixels": 13,
            "longitudinal_gaussian_sigma_px": 2,
            "transverse_gaussian_sigma_px_for_fwhm": 1,
            "rolling_median_px": 101,
            "minimum_peak_distance_px": min_distance_px,
            "minimum_peak_distance_mm": min_distance_mm,
            "minimum_peak_prominence_gray_px": None if args.prominence_frac is not None else args.min_prominence,
            "minimum_peak_prominence_frac": args.prominence_frac,
            "maximum_window_half_length_px": 62,
            "maximum_peak_offset_px": 10,
            "thresholds_percent_of_peak": THRESHOLDS,
        },
        "quantile_order": ["p25", "median", "p75"],
        "candidates_total": len(candidates), "candidates_included": len(included),
        "end_30_exposure_range_px": quantiles(exposure),
        "end_30_exposure_range_max_px": max(exposure),
        "end_30_exposure_range_le_1px_count": sum(value <= 1 for value in exposure),
        "normal_end_20_to_40_range_px": quantiles(thresholds),
        "normal_end_20_to_40_range_le_1px_count": sum(value <= 1 for value in thresholds),
        "baseline_comparable_count": len(baseline),
        "normal_end_30_absolute_baseline_shift_px": quantiles(baseline),
        "normal_end_30_absolute_baseline_shift_le_1px_count": sum(value <= 1 for value in baseline),
        "plateau_exposure_range_over_normal": quantiles([
            row["plateau_exposure_range_over_normal"] for row in included
            if row["plateau_exposure_range_over_normal"] is not None
        ]),
        "terminal_ratio_exposure_range_over_normal": quantiles([
            row["terminal_ratio_exposure_range_over_normal"] for row in included
            if row["terminal_ratio_exposure_range_over_normal"] is not None
        ]),
        "strokes": {},
    }
    if blind_audits:
        summary["blind_acf_audit"] = {
            s: {
                "pitch_acf_mm": res["pitch_acf_mm"],
                "pitch_fft_mm": res["pitch_fft_mm"],
                "lambda_blind_mm": res["lambda_blind_mm"],
                "blind_pitch_median_mm": res["pitch_median_mm"],
                "period_doubling_flag": res["period_doubling_flag"],
            }
            for s, res in blind_audits.items()
        }
    for stroke in range(1, len(BANDS) + 1):
        rows = [row for row in candidates if row["stroke_id"] == stroke]
        normal_rows = [row for row in metrics
                       if row["stroke_id"] == stroke and row["exposure"] == "normal"
                       and row["included"] and row["length_30_mm"] is not None]
        summary["strokes"][stroke] = {
            "candidate_count": len(rows),
            "included_count": sum(row["included"] for row in rows),
            "peak_spacing_mm": quantiles([row["spacing_from_previous_peak_mm"] for row in rows[1:]]),
            "normal_length_30_mm": quantiles([row["length_30_mm"] for row in normal_rows]),
            "normal_terminal_to_plateau": quantiles([row["terminal_to_plateau"] for row in normal_rows]),
        }
    args.out.mkdir(parents=True, exist_ok=True)
    save_csv(args.out / "candidates.csv", candidates)
    save_csv(args.out / "mark_metrics.csv", metrics)
    save_csv(args.out / "stroke_profiles.csv", profiles)
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n",
                                         encoding="utf-8")
    save_figures(args.out, normal, data, candidates, metrics, scale)


if __name__ == "__main__":
    main()
