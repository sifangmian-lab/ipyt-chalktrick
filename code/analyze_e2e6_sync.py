"""P1 (Review Item 10): Synchronized E2/E6 sweep analyzer with strict clamp-mode guard.

Enforces separation between:
  - `locked_rigid`: direct force friction mu_force = R0 / N0; Eq. (7) torque balance DISABLED.
  - `free_hinge`: allows Eq. (7) mu_lock comparison with v4 finite-radius residual warning.
Implements 20%-80% steady-sliding windowing, zero-drift subtraction, normal/tangential
drift diagnostics, >15% oscillation rejection, and 3-way separation of liftoff counts
(positive-gap samples, continuous liftoff intervals, and steady-window liftoff events).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import sys

import numpy as np

CODE_DIR = Path(__file__).resolve().parent
ROOT = CODE_DIR.parent
DEFAULT_LOCKED_TRACE = ROOT / "simulations" / "V4_COMSOL_apparatus_upgrade_2026-12-03" / "apparatus_locked_E2.csv"


def load_trace_csv(path: Path) -> dict[str, np.ndarray]:
    """Load either COMSOL apparatus CSV or generic experimental force-motion CSV."""
    with path.open(encoding="utf-8-sig") as f:
        lines = f.readlines()

    header = None
    data_lines = []
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if s.startswith("% time_s"):
            header = s.removeprefix("%").strip().split(",")
            continue
        if s.startswith("%"):
            continue
        if header is None:
            header = s.split(",")
            continue
        data_lines.append(s)

    if header is None or not data_lines:
        raise ValueError(f"Could not parse trace CSV: {path}")

    mat = np.loadtxt(data_lines, delimiter=",")
    if mat.ndim == 1:
        mat = mat[None, :]
    idx = {col.strip(): i for i, col in enumerate(header)}

    t_col = next((c for c in ("time_s", "t", "time") if c in idx), None)
    n_col = next((c for c in ("normal_n", "N_N", "normal") if c in idx), None)
    if t_col is None or n_col is None:
        raise ValueError(f"Missing time/normal columns in {path}: {list(idx.keys())}")

    t = mat[:, idx[t_col]]
    normal = mat[:, idx[n_col]]

    if "resistance_n" in idx:
        resistance = mat[:, idx["resistance_n"]]
    elif "board_power_w" in idx and "board_speed_m_s" in idx:
        u = mat[:, idx["board_speed_m_s"]]
        resistance = mat[:, idx["board_power_w"]] / np.maximum(np.abs(u), 1e-12)
    else:
        raise ValueError(f"Missing resistance_n or board_power_w/board_speed_m_s in {path}")

    gap = mat[:, idx["gap_m"]] if "gap_m" in idx else np.full_like(t, np.nan)
    angle = mat[:, idx["angle_rad"]] if "angle_rad" in idx else np.full_like(t, np.nan)
    speed = mat[:, idx["board_speed_m_s"]] if "board_speed_m_s" in idx else np.full_like(t, np.nan)
    return {
        "t": t,
        "normal": normal,
        "resistance": resistance,
        "gap": gap,
        "angle": angle,
        "speed": speed,
    }


def _count_intervals(mask: np.ndarray, t: np.ndarray, min_dur_s: float = 0.0) -> int:
    if mask.size < 2 or not np.any(mask):
        return 0
    padded = np.r_[False, mask, False]
    starts = np.flatnonzero((~padded[:-1]) & padded[1:])
    ends = np.flatnonzero(padded[:-1] & (~padded[1:])) - 1
    if min_dur_s <= 0.0:
        return int(starts.size)
    return int(np.sum((t[ends] - t[starts]) >= min_dur_s))


def analyze_sync_run(
    trace: dict[str, np.ndarray],
    *,
    clamp_mode: str,
    window_frac: tuple[float, float] = (0.20, 0.80),
    zero_offset_pre_n: tuple[float, float] = (0.0, 0.0),
    zero_offset_post_n: tuple[float, float] = (0.0, 0.0),
    chalk_mass_kg: float = 0.007081,
    b_over_l: float = 0.5,
    osc_cv_limit: float = 0.15,
    drift_rel_limit: float = 0.03,
) -> dict:
    """Analyze a single E2/E6 run with strict clamp-mode and steady-window enforcement."""
    if clamp_mode not in ("locked_rigid", "free_hinge"):
        raise ValueError(f"clamp_mode must be 'locked_rigid' or 'free_hinge', got {clamp_mode!r}")

    t = trace["t"]
    n_raw = trace["normal"].copy()
    r_raw = trace["resistance"].copy()
    gap = trace["gap"]
    angle = trace["angle"]

    # Linear zero-drift subtraction across the run duration
    tau = (t - t[0]) / max(float(t[-1] - t[0]), 1e-12)
    n_corr = n_raw - (zero_offset_pre_n[0] + (zero_offset_post_n[0] - zero_offset_pre_n[0]) * tau)
    r_corr = r_raw - (zero_offset_pre_n[1] + (zero_offset_post_n[1] - zero_offset_pre_n[1]) * tau)

    # Steady-sliding window [f0, f1] (default 20%-80% of run)
    f0, f1 = window_frac
    t_win0 = float(t[0] + f0 * (t[-1] - t[0]))
    t_win1 = float(t[0] + f1 * (t[-1] - t[0]))
    win = (t >= t_win0) & (t <= t_win1)
    if int(np.sum(win)) < 10:
        raise ValueError("Steady window contains fewer than 10 samples.")

    tw = t[win]
    nw = n_corr[win]
    rw = r_corr[win]

    n0 = float(np.mean(nw))
    r0 = float(np.mean(rw))
    n_sd = float(np.std(nw))
    r_sd = float(np.std(rw))
    r_cv = r_sd / max(abs(r0), 1e-12)
    n_cv = n_sd / max(abs(n0), 1e-12)
    mu_force = r0 / max(n0, 1e-12)

    # First-half vs second-half drift inside steady window (and explicit 50-100 vs 150-200 ms diagnostic)
    mid = tw.size // 2
    n_half1 = float(np.mean(nw[:mid]))
    n_half2 = float(np.mean(nw[mid:]))
    r_half1 = float(np.mean(rw[:mid]))
    r_half2 = float(np.mean(rw[mid:]))
    n_drift_rel = abs(n_half2 - n_half1) / max(abs(n0), 1e-12)
    r_drift_rel = abs(r_half2 - r_half1) / max(abs(r0), 1e-12)
    drift_warning = bool(n_drift_rel > drift_rel_limit or r_drift_rel > drift_rel_limit)

    # Strict 3-way separation of out-of-contact / liftoff events
    has_gap = bool(np.all(np.isfinite(gap)))
    if has_gap:
        pos_gap_full = gap > 0.0
        pos_gap_win = gap[win] > 0.0
        liftoff_metrics = {
            "has_gap_channel": True,
            "positive_gap_samples_full": int(np.sum(pos_gap_full)),
            "continuous_liftoff_intervals_full": _count_intervals(pos_gap_full, t, min_dur_s=0.0),
            "positive_gap_samples_window": int(np.sum(pos_gap_win)),
            "settled_window_liftoff_events_80us": _count_intervals(pos_gap_win, tw, min_dur_s=80e-6),
            "normal_zero_samples_window": int(np.sum(nw <= 1e-6)),
        }
        any_liftoff_win = liftoff_metrics["positive_gap_samples_window"] > 0
    else:
        liftoff_metrics = {
            "has_gap_channel": False,
            "positive_gap_samples_full": None,
            "continuous_liftoff_intervals_full": None,
            "positive_gap_samples_window": None,
            "settled_window_liftoff_events_80us": None,
            "normal_zero_samples_window": int(np.sum(nw <= 1e-6)),
        }
        any_liftoff_win = liftoff_metrics["normal_zero_samples_window"] > 0

    is_steady = bool((r_cv <= osc_cv_limit) and (not any_liftoff_win))

    # Clamp-mode guard on Eq. (7) torque-balance inversion
    if clamp_mode == "locked_rigid":
        eq7_block = {
            "eq7_applicable": False,
            "mu_lock": None,
            "theta0_deg": round(float(np.degrees(np.mean(angle[win]))), 4) if np.all(np.isfinite(angle[win])) else None,
            "eq7_guard_reason": "locked_rigid 存在未测量的夹持反力偶，禁止使用式 (7) 由倾角反演摩擦系数。",
        }
    else:
        if not np.all(np.isfinite(angle[win])):
            raise ValueError("free_hinge mode requires finite angle_rad column for Eq. (7).")
        th0 = float(np.mean(angle[win]))
        mg = chalk_mass_kg * 9.8
        mu_lock = (1.0 - b_over_l * mg / max(n0, 1e-12)) * math.tan(th0)
        eq7_block = {
            "eq7_applicable": True,
            "mu_lock": round(mu_lock, 6),
            "theta0_deg": round(math.degrees(th0), 4),
            "mu_lock_minus_mu_force": round(mu_lock - mu_force, 6),
            "eq7_guard_reason": "free_hinge 允许式 (7) 检验，但需注意 v4 有限半径接触仍会带来约 2.5° 几何残差。",
        }

    return {
        "clamp_mode": clamp_mode,
        "window_s": [round(t_win0, 5), round(t_win1, 5)],
        "steady_n0_n": round(n0, 5),
        "steady_r0_n": round(r0, 5),
        "mu_force": round(mu_force, 6),
        "r_cv_pct": round(r_cv * 100.0, 3),
        "n_cv_pct": round(n_cv * 100.0, 3),
        "n_half1_n": round(n_half1, 5),
        "n_half2_n": round(n_half2, 5),
        "n_drift_rel_pct": round(n_drift_rel * 100.0, 3),
        "r_drift_rel_pct": round(r_drift_rel * 100.0, 3),
        "drift_warning": drift_warning,
        "is_steady_sliding": is_steady,
        "liftoff_metrics": liftoff_metrics,
        **eq7_block,
    }


def run_self_test() -> dict:
    """Verify analyzer on archived COMSOL apparatus_locked_E2.csv (Item 10 diagnostics)."""
    tr = load_trace_csv(DEFAULT_LOCKED_TRACE)
    # 1) Full 20%-80% window (0.04 - 0.16 s)
    res_20_80 = analyze_sync_run(tr, clamp_mode="locked_rigid", window_frac=(0.20, 0.80))
    # 2) Explicit 50-100 ms vs 150-200 ms check mentioned in Review Item 10
    t = tr["t"]
    m_early = (t >= 0.05) & (t <= 0.10)
    m_late = (t >= 0.15) & (t <= 0.20)
    n_50_100 = float(np.mean(tr["normal"][m_early]))
    n_150_200 = float(np.mean(tr["normal"][m_late]))

    return {
        "archive_file": str(DEFAULT_LOCKED_TRACE),
        "locked_20_80": res_20_80,
        "mean_normal_50_100ms_n": round(n_50_100, 4),
        "mean_normal_150_200ms_n": round(n_150_200, 4),
        "drift_50_100_vs_150_200_pct": round((n_150_200 - n_50_100) / n_50_100 * 100.0, 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze E2/E6 synchronized force/motion trace.")
    parser.add_argument("--input", type=Path, default=None, help="Path to CSV trace (omit to run archive self-test)")
    parser.add_argument("--clamp-mode", choices=["locked_rigid", "free_hinge"], default="locked_rigid")
    parser.add_argument("--win-start", type=float, default=0.20)
    parser.add_argument("--win-end", type=float, default=0.80)
    args = parser.parse_args()

    if args.input is None:
        out = run_self_test()
    else:
        tr = load_trace_csv(args.input)
        out = analyze_sync_run(tr, clamp_mode=args.clamp_mode, window_frac=(args.win_start, args.win_end))
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
