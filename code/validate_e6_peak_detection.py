"""P0-4: Blind E6 peak-detection validation, synthetic testbed & real-data re-audit.

Covers Review Report Item 11.
Outputs to experiments/E6_20261215_peak_validation/.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

CODE_DIR = Path(__file__).resolve().parent
ROOT = CODE_DIR.parent
sys.path.insert(0, str(CODE_DIR))

from peak_detection import (  # noqa: E402
    blind_pitch_analysis,
    detect_peaks_physical,
    estimate_pitch_acf,
    estimate_pitch_fft,
)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

OUT_DIR = ROOT / "experiments" / "E6_20261215_peak_validation"
E6_PROFILES_CSV = ROOT / "experiments" / "E6_20261113_profiles" / "stroke_profiles.csv"
V4_STABLE_CSV = ROOT / "simulations" / "V4_COMSOL_stable_dashes_2026-12-03" / "stable_profile.csv"
V4_NOMINAL_CSV = ROOT / "simulations" / "V4_全量重算v3对照_2026-12-05" / "full_batch" / "s9_480ms_optical_nominal.csv"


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


def generate_synthetic_profile(
    pitch_mm: float,
    px_per_mm: float,
    scenario: str,
    seed: int = 0,
    window_mm: float = 80.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generate known-pitch chalk dash optical profile on a pixel grid."""
    rng = np.random.default_rng(seed)
    dx = 1.0 / px_per_mm
    x = np.arange(0.0, window_mm + 0.5 * dx, dx)
    # Place true dashes away from edges
    centers = np.arange(0.75 * pitch_mm, window_mm - 0.5 * pitch_mm, pitch_mm)
    sigma_main = 0.13 * pitch_mm
    blur_sigma = 0.06
    if scenario == "blur_mild":
        blur_sigma = 0.15
    elif scenario == "blur_heavy":
        blur_sigma = 0.30
    w_eff = np.hypot(sigma_main, blur_sigma)

    keep_mask = np.ones(centers.size, dtype=bool)
    if scenario == "missing_15pct":
        keep_mask = rng.random(centers.size) >= 0.15
        # Always keep first & last so window spans full range
        keep_mask[0] = True
        keep_mask[-1] = True
    true_peaks = centers[keep_mask]

    y = np.zeros_like(x)
    for c in true_peaks:
        # Slight chalk-dash asymmetry (gradual start, sharper tail)
        d = x - c
        width = np.where(d <= 0.0, 1.15 * w_eff, 0.85 * w_eff)
        y += np.exp(-0.5 * (d / width) ** 2)
        if scenario == "double_peak":
            c_sub = c + 0.35 * pitch_mm
            y += 0.55 * np.exp(-0.5 * ((x - c_sub) / (0.65 * w_eff)) ** 2)

    if scenario == "exposure_shift":
        # Saturating light exposure (compresses peak contrast)
        y = 1.0 - np.exp(-1.8 * y)
    elif scenario == "noise_medium":
        y = y + rng.normal(0.0, 1.0 / 15.0, size=y.size)
        y = np.round(np.clip(y, 0.0, 1.5) * 255.0) / 255.0
    elif scenario == "noise_heavy":
        drift = 0.12 * np.sin(2.0 * np.pi * x / (1.3 * window_mm)) + 0.08 * (x / window_mm)
        y = y + drift + rng.normal(0.0, 1.0 / 6.0, size=y.size)

    return x, y, true_peaks


def match_peaks(det_x: np.ndarray, true_x: np.ndarray, tol_mm: float) -> tuple[int, int, int]:
    """Greedy one-to-one nearest matching within tol_mm. Returns (tp, fn, fp)."""
    if det_x.size == 0:
        return 0, int(true_x.size), 0
    if true_x.size == 0:
        return 0, 0, int(det_x.size)
    dist = np.abs(det_x[:, None] - true_x[None, :])
    pairs = []
    for i in range(det_x.size):
        for j in range(true_x.size):
            if dist[i, j] <= tol_mm:
                pairs.append((dist[i, j], i, j))
    pairs.sort()
    used_d, used_t = set(), set()
    tp = 0
    for _, i, j in pairs:
        if i not in used_d and j not in used_t:
            used_d.add(i)
            used_t.add(j)
            tp += 1
    fn = int(true_x.size) - tp
    fp = int(det_x.size) - tp
    return tp, fn, fp


def run_synthetic_benchmark() -> tuple[list[dict], list[dict]]:
    pitches = (0.62, 1.00, 1.50, 1.82, 1.92, 2.37, 3.50, 4.70)
    scales = (14.479, 30.0)
    scenarios = (
        ("clean", 1),
        ("blur_mild", 1),
        ("blur_heavy", 1),
        ("noise_medium", 8),
        ("noise_heavy", 8),
        ("exposure_shift", 1),
        ("missing_15pct", 8),
        ("double_peak", 4),
    )

    bench_rows = []
    for px_per_mm in scales:
        legacy_dist_mm = 35.0 / px_per_mm
        for pitch in pitches:
            tol_mm = 0.25 * pitch
            for scen, n_rep in scenarios:
                for rep in range(n_rep):
                    seed = 1000 * int(round(pitch * 100)) + 100 * int(round(px_per_mm)) + rep
                    x, y, true_peaks = generate_synthetic_profile(pitch, px_per_mm, scen, seed=seed)

                    # 1. Legacy fixed 35 px detector
                    det_leg = detect_peaks_physical(x, y, legacy_dist_mm, prominence_frac=0.15)
                    tp_l, fn_l, fp_l = match_peaks(det_leg["peak_x_mm"], true_peaks, tol_mm)
                    p_l = det_leg["pitch_median_mm"]
                    bench_rows.append({
                        "detector": "legacy_35px",
                        "px_per_mm": px_per_mm,
                        "true_pitch_mm": pitch,
                        "scenario": scen,
                        "rep": rep,
                        "n_true": int(true_peaks.size),
                        "n_detected": det_leg["n_peaks"],
                        "tp": tp_l,
                        "fn": fn_l,
                        "fp": fp_l,
                        "fn_rate": fn_l / max(true_peaks.size, 1),
                        "fp_rate": fp_l / max(det_leg["n_peaks"], 1),
                        "est_pitch_mm": p_l,
                        "pitch_rel_err": abs(p_l - pitch) / pitch if p_l is not None else 1.0,
                        "period_doubling": bool(p_l is not None and p_l / pitch > 1.75),
                        "period_doubling_flag": None,
                    })

                    # 2. Blind ACF+FFT consensus detector
                    det_b = blind_pitch_analysis(x, y, prominence_frac=0.15)
                    tp_b, fn_b, fp_b = match_peaks(det_b["peak_x_mm"], true_peaks, tol_mm)
                    p_b = det_b["pitch_median_mm"]
                    bench_rows.append({
                        "detector": "blind_consensus",
                        "px_per_mm": px_per_mm,
                        "true_pitch_mm": pitch,
                        "scenario": scen,
                        "rep": rep,
                        "n_true": int(true_peaks.size),
                        "n_detected": det_b["n_peaks"],
                        "tp": tp_b,
                        "fn": fn_b,
                        "fp": fp_b,
                        "fn_rate": fn_b / max(true_peaks.size, 1),
                        "fp_rate": fp_b / max(det_b["n_peaks"], 1),
                        "est_pitch_mm": p_b,
                        "pitch_rel_err": abs(p_b - pitch) / pitch if p_b is not None else 1.0,
                        "period_doubling": bool(p_b is not None and p_b / pitch > 1.75),
                        "period_doubling_flag": det_b["period_doubling_flag"],
                    })

    # Fixed-threshold sensitivity sweep on 14.479 px/mm for key pitches and scenarios
    sweep_rows = []
    min_dists = (0.30, 0.50, 0.80, 1.00, 1.50, 2.00, 2.417)
    prom_fracs = (0.05, 0.10, 0.15, 0.20, 0.30)
    for pitch in (0.62, 1.92, 2.37, 4.70):
        tol_mm = 0.25 * pitch
        for scen in ("clean", "noise_medium", "double_peak"):
            x, y, true_peaks = generate_synthetic_profile(pitch, 14.479, scen, seed=42)
            for d_mm in min_dists:
                for pf in prom_fracs:
                    det = detect_peaks_physical(x, y, d_mm, prominence_frac=pf)
                    tp, fn, fp = match_peaks(det["peak_x_mm"], true_peaks, tol_mm)
                    p_est = det["pitch_median_mm"]
                    sweep_rows.append({
                        "true_pitch_mm": pitch,
                        "scenario": scen,
                        "min_distance_mm": d_mm,
                        "prominence_frac": pf,
                        "n_true": int(true_peaks.size),
                        "n_detected": det["n_peaks"],
                        "fn_rate": fn / max(true_peaks.size, 1),
                        "fp_rate": fp / max(det["n_peaks"], 1),
                        "est_pitch_mm": p_est,
                        "pitch_rel_err": abs(p_est - pitch) / pitch if p_est is not None else 1.0,
                        "period_doubling": bool(p_est is not None and p_est / pitch > 1.75),
                    })
    return bench_rows, sweep_rows


def run_real_e6_reaudit() -> list[dict]:
    rows = []
    by_stroke: dict[int, tuple[list[float], list[float]]] = {1: ([], []), 2: ([], []), 3: ([], [])}
    with E6_PROFILES_CSV.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["exposure"] == "normal":
                sid = int(r["stroke_id"])
                by_stroke[sid][0].append(float(r["x_mm_from_roi_start"]))
                by_stroke[sid][1].append(float(r["intensity_gray_px"]))

    for sid in (1, 2, 3):
        x = np.asarray(by_stroke[sid][0], dtype=float)
        y = np.asarray(by_stroke[sid][1], dtype=float)
        acf = estimate_pitch_acf(x, y)
        fft = estimate_pitch_fft(x, y)
        blind = blind_pitch_analysis(x, y, prominence_frac=0.15)
        legacy = detect_peaks_physical(x, y, 35.0 / 14.47908, min_prominence_abs=300.0)
        rows.append({
            "stroke_id": sid,
            "method": "legacy_35px_prom300",
            "min_distance_mm": 35.0 / 14.47908,
            "prominence_frac": 300.0 / float(y.max()),
            "n_peaks": legacy["n_peaks"],
            "pitch_median_mm": legacy["pitch_median_mm"],
            "pitch_iqr_mm": legacy["pitch_iqr_mm"],
            "pitch_acf_mm": acf["pitch_acf_mm"],
            "acf_peak_value": acf["acf_peak_value"],
            "pitch_fft_mm": fft["pitch_fft_mm"],
            "period_doubling_flag": None,
        })
        rows.append({
            "stroke_id": sid,
            "method": "blind_consensus",
            "min_distance_mm": blind["min_distance_mm"],
            "prominence_frac": 0.15,
            "n_peaks": blind["n_peaks"],
            "pitch_median_mm": blind["pitch_median_mm"],
            "pitch_iqr_mm": blind["pitch_iqr_mm"],
            "pitch_acf_mm": blind["pitch_acf_mm"],
            "acf_peak_value": blind["acf_peak_value"],
            "pitch_fft_mm": blind["pitch_fft_mm"],
            "period_doubling_flag": blind["period_doubling_flag"],
        })
        for d_mm in (0.50, 0.80, 1.00, 1.50, 2.00, 2.417, 3.00):
            for pf in (0.05, 0.10, 0.15, 0.20, 0.30):
                det = detect_peaks_physical(x, y, d_mm, prominence_frac=pf)
                rows.append({
                    "stroke_id": sid,
                    "method": "sweep",
                    "min_distance_mm": d_mm,
                    "prominence_frac": pf,
                    "n_peaks": det["n_peaks"],
                    "pitch_median_mm": det["pitch_median_mm"],
                    "pitch_iqr_mm": det["pitch_iqr_mm"],
                    "pitch_acf_mm": acf["pitch_acf_mm"],
                    "acf_peak_value": acf["acf_peak_value"],
                    "pitch_fft_mm": fft["pitch_fft_mm"],
                    "period_doubling_flag": (
                        bool(det["pitch_median_mm"] / acf["pitch_acf_mm"] > 1.45)
                        if (det["pitch_median_mm"] is not None and acf["pitch_acf_mm"] is not None)
                        else None
                    ),
                })
    return rows


def run_v4_synthetic_blind_check() -> list[dict]:
    rows = []
    for tag, path, scale in (
        ("V4_COMSOL_stable_dashes", V4_STABLE_CSV, 1000.0),
        ("V4_apparatus_nominal_s9", V4_NOMINAL_CSV, 1.0),
    ):
        x, y = np.loadtxt(path, delimiter=",", skiprows=1).T
        x_mm = x * scale
        blind = blind_pitch_analysis(x_mm, y, prominence_frac=0.15)
        legacy = detect_peaks_physical(x_mm, y, 35.0 / 14.479, prominence_frac=0.15)
        rows.append({
            "profile": tag,
            "method": "blind_consensus",
            "min_distance_mm": blind["min_distance_mm"],
            "n_peaks": blind["n_peaks"],
            "pitch_median_mm": blind["pitch_median_mm"],
            "pitch_acf_mm": blind["pitch_acf_mm"],
            "pitch_fft_mm": blind["pitch_fft_mm"],
            "period_doubling_flag": blind["period_doubling_flag"],
        })
        rows.append({
            "profile": tag,
            "method": "legacy_35px_at_14p479",
            "min_distance_mm": 35.0 / 14.479,
            "n_peaks": legacy["n_peaks"],
            "pitch_median_mm": legacy["pitch_median_mm"],
            "pitch_acf_mm": blind["pitch_acf_mm"],
            "pitch_fft_mm": blind["pitch_fft_mm"],
            "period_doubling_flag": bool(legacy["pitch_median_mm"] / blind["pitch_acf_mm"] > 1.45),
        })
    return rows


def plot_figures(bench_rows: list[dict], sweep_rows: list[dict], real_rows: list[dict], v4_rows: list[dict]) -> None:
    # Fig 1: Legacy 35px vs Blind Consensus on 14.479 px/mm across true pitches
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.6), dpi=170)
    pitches = sorted({r["true_pitch_mm"] for r in bench_rows})
    for det_name, col, marker, lbl in (
        ("legacy_35px", "#d9534f", "s", "旧 35 px 固定门槛 (2.417 mm)"),
        ("blind_consensus", "#1b8a5a", "o", "盲测共识 (ACF+FFT+物理距离)"),
    ):
        sub = [r for r in bench_rows if r["detector"] == det_name and r["px_per_mm"] == 14.479]
        errs = [100.0 * np.mean([r["pitch_rel_err"] for r in sub if r["true_pitch_mm"] == p]) for p in pitches]
        fns = [100.0 * np.mean([r["fn_rate"] for r in sub if r["true_pitch_mm"] == p]) for p in pitches]
        fps = [100.0 * np.mean([r["fp_rate"] for r in sub if r["true_pitch_mm"] == p]) for p in pitches]
        axes[0].plot(pitches, errs, marker=marker, color=col, lw=2.0, label=lbl)
        axes[1].plot(pitches, fns, marker=marker, color=col, lw=2.0, label=lbl)
        axes[2].plot(pitches, fps, marker=marker, color=col, lw=2.0, label=lbl)
    for ax, title, yl in (
        (axes[0], "A. 全场景平均点距相对误差", "点距相对误差 (%)"),
        (axes[1], "B. 全场景平均漏峰率 (FN)", "漏峰率 (%)"),
        (axes[2], "C. 全场景平均误检率 (FP)", "误检率 (%)"),
    ):
        ax.axvline(35.0 / 14.479, color="gray", ls="--", lw=1.0, label="35 px 门槛 (2.417 mm)")
        ax.set_xlabel("真实点距 $\\lambda_{\\mathrm{true}}$ (mm)")
        ax.set_ylabel(yl)
        ax.set_title(title)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=7.8)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig1_synthetic_error_fn_fp.png", dpi=180)
    plt.close(fig)

    # Fig 2: Threshold sensitivity heatmap for lambda=1.92 mm & 2.37 mm (clean + double_peak)
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 4.8), dpi=170)
    dists = sorted({r["min_distance_mm"] for r in sweep_rows})
    pfs = sorted({r["prominence_frac"] for r in sweep_rows})
    for ax, (pitch, scen, ttl) in zip(
        axes,
        [
            (1.92, "clean", "A. $\\lambda=1.92$ mm (Clean)：点距测量倍比 $\\hat\\lambda / \\lambda_{\\mathrm{true}}$"),
            (2.37, "double_peak", "B. $\\lambda=2.37$ mm (双峰干扰)：点距测量倍比 $\\hat\\lambda / \\lambda_{\\mathrm{true}}$"),
        ],
    ):
        grid = np.zeros((len(pfs), len(dists)))
        for r in sweep_rows:
            if r["true_pitch_mm"] == pitch and r["scenario"] == scen:
                ip = pfs.index(r["prominence_frac"])
                id_ = dists.index(r["min_distance_mm"])
                grid[ip, id_] = (r["est_pitch_mm"] / pitch) if r["est_pitch_mm"] is not None else np.nan
        im = ax.imshow(grid, origin="lower", aspect="auto", cmap="RdYlGn_r", vmin=0.5, vmax=2.2)
        for ip in range(len(pfs)):
            for id_ in range(len(dists)):
                ax.text(id_, ip, f"{grid[ip, id_]:.2f}", ha="center", va="center", fontsize=8, color="black")
        ax.set_xticks(range(len(dists)))
        ax.set_xticklabels([f"{d:.2f}" for d in dists], fontsize=8)
        ax.set_yticks(range(len(pfs)))
        ax.set_yticklabels([f"{pf:.0%}" for pf in pfs], fontsize=8)
        ax.set_xlabel("最小物理峰距门槛 (mm)")
        ax.set_ylabel("峰显著度门槛 (占最大值比例)")
        ax.set_title(ttl)
        fig.colorbar(im, ax=ax, shrink=0.88)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig2_threshold_sensitivity_heatmap.png", dpi=180)
    plt.close(fig)

    # Fig 3: Real E6 strokes threshold sensitivity + v4 synthetic blind check
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 4.8), dpi=170)
    ax = axes[0]
    for sid, col in ((1, "#1b8a5a"), (2, "#2b6cb0"), (3, "#d95f02")):
        sub = sorted(
            [r for r in real_rows if r["stroke_id"] == sid and r["method"] == "sweep" and abs(r["prominence_frac"] - 0.15) < 1e-6],
            key=lambda x: x["min_distance_mm"],
        )
        ax.plot([r["min_distance_mm"] for r in sub], [r["pitch_median_mm"] for r in sub], "o-", color=col, lw=1.8, label=f"E6 笔画 {sid} (15% 显著度)")
        acf_val = sub[0]["pitch_acf_mm"]
        ax.axhline(acf_val, color=col, ls="--", lw=1.2, alpha=0.75, label=f"笔画 {sid} ACF={acf_val:.2f} mm")
    ax.axvline(35.0 / 14.479, color="crimson", ls=":", lw=1.4, label="原 35 px 门槛 (2.417 mm)")
    ax.set_xlabel("最小峰距门槛 (mm)")
    ax.set_ylabel("检出相邻峰距中位数 (mm)")
    ax.set_title("A. 2026-11-13 E6 实测三笔画盲测复核与门槛敏感性")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=7.6)

    ax = axes[1]
    profs = ["V4_COMSOL_stable_dashes", "V4_apparatus_nominal_s9"]
    true_vals = [1.92, 2.37]
    blind_vals = [next(r["pitch_median_mm"] for r in v4_rows if r["profile"] == p and r["method"] == "blind_consensus") for p in profs]
    leg_vals = [next(r["pitch_median_mm"] for r in v4_rows if r["profile"] == p and r["method"] == "legacy_35px_at_14p479") for p in profs]
    xp = np.arange(2)
    ax.bar(xp - 0.22, true_vals, width=0.22, color="#444444", label="无偏物理周期 $UT$")
    ax.bar(xp, blind_vals, width=0.22, color="#1b8a5a", label="盲测共识 (无 $UT$ 先验)")
    ax.bar(xp + 0.22, leg_vals, width=0.22, color="#d9534f", label="旧 35 px 门槛 (2.417 mm)")
    ax.set_xticks(xp)
    ax.set_xticklabels(["探索主工况\n(stable_profile)", "改进装置名义\n(s9_nominal)"])
    ax.set_ylabel("检出光学点距 (mm)")
    ax.set_title("B. v4 合成剖面无先验盲测恢复 vs 35 px 翻倍效应")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(fontsize=8.2)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig3_real_e6_and_v4_blind_audit.png", dpi=180)
    plt.close(fig)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bench_rows, sweep_rows = run_synthetic_benchmark()
    save_csv(OUT_DIR / "synthetic_benchmark.csv", bench_rows)
    save_csv(OUT_DIR / "threshold_sensitivity.csv", sweep_rows)

    real_rows = run_real_e6_reaudit()
    save_csv(OUT_DIR / "real_e6_reaudit.csv", real_rows)

    v4_rows = run_v4_synthetic_blind_check()
    save_csv(OUT_DIR / "v4_synthetic_blind_check.csv", v4_rows)

    plot_figures(bench_rows, sweep_rows, real_rows, v4_rows)

    # Aggregate summary
    agg = {}
    for det in ("legacy_35px", "blind_consensus"):
        sub = [r for r in bench_rows if r["detector"] == det]
        sub_sub24 = [r for r in sub if r["true_pitch_mm"] < 2.417 and r["px_per_mm"] == 14.479]
        agg[det] = {
            "total_trials": len(sub),
            "mean_fn_rate": float(np.mean([r["fn_rate"] for r in sub])),
            "mean_fp_rate": float(np.mean([r["fp_rate"] for r in sub])),
            "mean_pitch_rel_err": float(np.mean([r["pitch_rel_err"] for r in sub])),
            "period_doubling_count": int(sum(1 for r in sub if r["period_doubling"])),
            "sub_2p42mm_at_14p48px_mean_rel_err": float(np.mean([r["pitch_rel_err"] for r in sub_sub24])),
            "sub_2p42mm_at_14p48px_doubling_rate": float(np.mean([float(r["period_doubling"]) for r in sub_sub24])),
        }

    summary = {
        "synthetic_aggregate": agg,
        "real_e6_summary": [r for r in real_rows if r["method"] != "sweep"],
        "v4_synthetic_blind_check": v4_rows,
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
