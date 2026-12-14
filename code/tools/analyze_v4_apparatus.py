"""Analyze upgraded-apparatus C++ operating windows and COMSOL 6.4 verification runs."""

import argparse
import csv
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
import numpy as np
from scipy.signal import find_peaks

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code"))
from observation_model import camera_response, footprint_kernel, render_mass
from peak_detection import blind_pitch_analysis

DEFAULT_OUT = ROOT / "simulations" / "V4_COMSOL_apparatus_upgrade_2026-12-03"
SETTLED_FROM = 0.35
BIN_M = 1e-5
FOOTPRINT = (0.00025, 0.00004, 0.25, 0.000025)
COMMON = ("time_s", "board_speed_m_s", "gap_m", "normal_n", "side_n", "angle_rad", "bend_m",
          "centre_x_m", "centre_y_m", "vx_m_s", "vy_m_s", "omega_rad_s", "bend_rate_m_s",
          "mechanical_j", "board_power_w", "friction_power_w", "damping_power_w")
COLUMNS = COMMON + tuple(f"s{i}_{key}" for i in range(8) for key in ("board_m", "wear_w", "loss_w"))

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def load_comsol(path, expected_end):
    with path.open(encoding="utf-8-sig") as source:
        for line in source:
            if tuple(line.removeprefix("%").strip().split(",")) == COLUMNS:
                break
        else:
            raise ValueError(f"Unexpected headers in {path}")
        matrix = np.loadtxt(source, delimiter=",", comments="%", ndmin=2)
    data = dict(zip(COLUMNS, matrix.T))
    t = data["time_s"]
    if not np.isfinite(matrix).all() or not np.isclose(t[-1], expected_end, atol=1e-4):
        raise ValueError(f"Invalid trace in {path}")
    return data


def shape_gaps(data, rod_l):
    z = np.repeat([1.0, 0.97, 2.0 / 3, 1.0 / 3], 2)
    radius = 0.0035 * np.tile([-1.0, 1.0], 4)
    phi = 0.5 * z**2 * (3.0 - z) + 0.15 - 1.05 * z
    slope = (3.0 * z - 1.5 * z**2 - 1.05) / rod_l
    bend, angle = data["bend_m"][:, None], data["angle_rad"][:, None]
    along = (z - 0.5) * rod_l - radius * np.sin(bend * slope)
    across = bend * phi + radius * np.cos(bend * slope)
    nodes = data["centre_y_m"][:, None] - along * np.cos(angle) + across * np.sin(angle)
    np.testing.assert_allclose(nodes.min(axis=1), data["gap_m"], atol=2e-11, rtol=0)
    return nodes


def powder_transfer(dt, source, activity, attach_time=0.00012, air_time=0.0012):
    capture = activity / attach_time
    escape = (1.0 - activity) / air_time
    rate = capture + escape
    produced = source * dt[:, None]
    gain = -np.expm1(-rate * dt[:, None])
    supplied = source * gain / rate
    reservoir = np.zeros(source.shape[1])
    attached = np.empty_like(source)
    lost = np.empty_like(source)
    for i, (decay, refill) in enumerate(zip(gain, supplied)):
        remaining = (1.0 - decay) * reservoir + refill
        outgoing = np.maximum(reservoir + produced[i] - remaining, 0.0)
        attached[i] = outgoing * capture[i] / rate[i]
        lost[i] = outgoing * escape[i] / rate[i]
        reservoir = remaining
    np.testing.assert_allclose(produced.sum(), attached.sum() + lost.sum() + reservoir.sum(), rtol=2e-11)
    return attached, {
        "transfer_fraction": float(attached.sum() / produced.sum()) if produced.sum() else 0.0,
        "escaped_fraction": float(lost.sum() / produced.sum()) if produced.sum() else 0.0,
    }


def analyze_periodic_case(data, rod_l):
    t, g, n = data["time_s"], data["gap_m"], data["normal_n"]
    up = np.flatnonzero((g[:-1] <= 0) & (g[1:] > 0))
    down = np.flatnonzero((g[:-1] > 0) & (g[1:] <= 0))
    roots = lambda idx: t[idx] - g[idx] * (t[idx + 1] - t[idx]) / (g[idx + 1] - g[idx])
    liftoff, touchdown = roots(up), roots(down)
    ends = np.searchsorted(touchdown, liftoff)
    valid = (liftoff >= SETTLED_FROM) & (ends < touchdown.size)
    liftoff, touchdown = liftoff[valid], touchdown[ends[valid]]
    keeps = (touchdown - liftoff) >= 80e-6
    liftoff, touchdown = liftoff[keeps], touchdown[keeps]
    periods = np.diff(liftoff)
    flights = touchdown - liftoff
    keep = t >= SETTLED_FROM

    # Energy balance
    tk = t[keep]
    w_in = float(np.trapezoid(data["board_power_w"][keep], tk))
    w_fr = float(np.trapezoid(data["friction_power_w"][keep], tk))
    w_dp = float(np.trapezoid(data["damping_power_w"][keep], tk))
    d_e = float(data["mechanical_j"][keep][-1] - data["mechanical_j"][keep][0])
    rel_err = abs(w_in - w_fr - w_dp - d_e) / max(abs(w_in) + abs(w_fr) + abs(w_dp) + abs(d_e), 1e-12)

    # Powder and optical rendering
    gaps = shape_gaps(data, rod_l)
    pen = np.maximum(-gaps, 0.0)
    act = pen / (pen + 2e-6)
    mid = lambda a: 0.5 * (a[:-1] + a[1:])
    wear = np.column_stack([data[f"s{i}_wear_w"] for i in range(8)])
    pos = np.column_stack([data[f"s{i}_board_m"] for i in range(8)])
    powder, pstats = powder_transfer(np.diff(t), mid(wear), mid(act))
    mpos = mid(pos)
    active = powder > 0
    start = np.floor(mpos[active].min() / BIN_M) * BIN_M
    stop = np.ceil(mpos[active].max() / BIN_M) * BIN_M
    edges = start + BIN_M * np.arange(int(round((stop - start) / BIN_M)) + 2)
    weights, _ = np.histogram(mpos[active], edges, weights=powder[active])
    half_y, sigma_x, tilt, blur = FOOTPRINT
    kernel = footprint_kernel(half_y / BIN_M, sigma_x / BIN_M, tilt)
    x_px, y_px, field = render_mass(weights, kernel, source_x0=(edges[0] + BIN_M / 2) / BIN_M, psf_sigma_px=blur / BIN_M)
    reflected = camera_response(field, gain=0.8 / field.max(), mode="saturating")
    x_m, y_m = x_px * BIN_M, y_px * BIN_M

    # Restrict optical metrics to settled window; measure pitch blindly (no U*T prior)
    x_lo = float(np.interp(liftoff[1], t, data["s0_board_m"]))
    x_hi = float(np.interp(touchdown[-2], t, data["s0_board_m"]))
    sel = (x_m >= x_lo) & (x_m <= x_hi)
    prof = reflected.mean(axis=0)[sel]
    xs = x_m[sel]
    u = float(data["board_speed_m_s"][0])
    p_med = float(np.median(periods))
    blind = blind_pitch_analysis(xs * 1e3, prof, prominence_frac=0.15)
    peaks = blind["peak_indices"]
    pitch_opt = float(blind["pitch_median_mm"]) * 1e-3
    peaks_ut, _ = find_peaks(prof, distance=max(5, int(round(0.55 * u * p_med / BIN_M))), prominence=0.15 * prof.max())
    pitch_ut_guided = float(np.median(np.diff(xs[peaks_ut]))) if peaks_ut.size >= 2 else float("nan")
    below = prof < 0.05 * np.median(prof[peaks])
    gaps_opt = []
    for a, b in zip(peaks[:-1], peaks[1:]):
        gaps_opt.append(int(np.sum(below[a:b])) * BIN_M)

    summary = {
        "length_m": rod_l,
        "speed_m_s": u,
        "complete_flights": int(liftoff.size),
        "period_ms": p_med * 1e3,
        "period_cv": float(np.std(periods) / np.mean(periods)),
        "flight_ms": float(np.median(flights)) * 1e3,
        "duty_flight": float(np.median(flights) / p_med),
        "peak_gap_mm": float(g[keep].max()) * 1e3,
        "peak_force_n": float(n[keep].max()),
        "contact_pulse_ms": float((p_med - np.median(flights)) * 1e3),
        "optical_pitch_mm": pitch_opt * 1e3,
        "optical_pitch_blind_mm": blind["pitch_median_mm"],
        "optical_pitch_acf_mm": blind["pitch_acf_mm"],
        "optical_pitch_fft_mm": blind["pitch_fft_mm"],
        "blind_period_doubling_flag": blind["period_doubling_flag"],
        "optical_pitch_ut_guided_mm": pitch_ut_guided * 1e3,
        "optical_blank_5pct_mm": float(np.median(gaps_opt)) * 1e3,
        "energy_relative_residual": rel_err,
        "powder_balance": pstats,
    }
    return summary, (x_m, y_m, reflected, x_lo, x_hi, liftoff)


def plot_operating_windows(scan_csv, out_png):
    rows = list(csv.DictReader(scan_csv.open(encoding="utf-8")))
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.5), dpi=160)
    cmap = ListedColormap(["#d9534f", "#d9dee3", "#1b8a5a", "#f0ad4e"])

    # Panel A: Speed x Angle
    ax = axes[0, 0]
    sa = [r for r in rows if r["scan"] == "speed_angle"]
    us = sorted({float(r["speed_m_s"]) for r in sa})
    angs = sorted({float(r["theta_deg"]) for r in sa})
    grid = np.zeros((len(angs), len(us)), dtype=int)
    for r in sa:
        iu = us.index(float(r["speed_m_s"]))
        ia = angs.index(float(r["theta_deg"]))
        grid[ia, iu] = int(r["status"])
    ax.imshow(grid, origin="lower", aspect="auto", cmap=cmap, vmin=0, vmax=3,
              extent=[min(us) - 0.0125, max(us) + 0.0125, min(angs) - 1.25, max(angs) + 1.25])
    ax.scatter([0.50], [42.5], marker="*", s=180, color="gold", edgecolor="black", zorder=5, label="COMSOL 名义点 (0.50 m/s, 42.5°)")
    ax.set_xlabel("黑板速度 $U$ (m/s)")
    ax.set_ylabel("初始倾角 $\\theta_0$ (deg)")
    ax.set_title("A. 改进装置速度—倾角工作窗口 ($k_y=6000, k_\\theta=0.18, N_0=0.45$ N)")
    ax.legend(loc="lower left", fontsize=8.5, framealpha=0.9)

    # Panel B: Stiffness ky x kt
    ax = axes[0, 1]
    sk = [r for r in rows if r["scan"] == "stiffness_ky_kt"]
    kys = sorted({float(r["ky"]) for r in sk})
    kts = sorted({float(r["kt"]) for r in sk})
    kgrid = np.zeros((len(kts), len(kys)), dtype=int)
    for r in sk:
        kgrid[kts.index(float(r["kt"])), kys.index(float(r["ky"]))] = int(r["status"])
    ax.imshow(kgrid, origin="lower", aspect="auto", cmap=cmap, vmin=0, vmax=3)
    ax.set_xticks(range(len(kys)))
    ax.set_xticklabels([f"{v:.0e}" if v >= 1e4 else f"{int(v)}" for v in kys], rotation=35, fontsize=8)
    ax.set_yticks(range(len(kts)))
    ax.set_yticklabels([f"{v:g}" for v in kts], fontsize=8)
    ax.scatter([kys.index(6000.0)], [kts.index(0.18)], marker="*", s=180, color="gold", edgecolor="black", zorder=5, label="改进装置 ($6\\times10^3, 0.18$)")
    ax.scatter([kys.index(1e6), kys.index(1e6)], [kts.index(1000.0), kts.index(0.0)], marker="X", s=100, color="crimson", edgecolor="white", zorder=5, label="旧 v2 / v3 刚度区")
    ax.set_xlabel("法向支承刚度 $k_y$ (N/m)")
    ax.set_ylabel("转动支承刚度 $k_\\theta$ (N·m/rad)")
    ax.set_title("B. 夹持刚度设计窗（绿=稳定虚线，灰=贴板不离，黄=不规则）")
    ax.legend(loc="upper left", fontsize=8.2, framealpha=0.92)

    # Panel C: Preload ceiling
    ax = axes[1, 0]
    pr = sorted([r for r in rows if r["scan"] == "preload"], key=lambda r: float(r["preload_n"]))
    p_n = np.array([float(r["preload_n"]) for r in pr])
    p_st = np.array([int(r["status"]) for r in pr])
    p_gap = np.array([float(r["max_gap_m"]) * 1e3 for r in pr])
    p_pit = np.array([float(r["pitch_m"]) * 1e3 for r in pr])
    ok = p_st == 2
    ax.axvspan(p_n[ok].min(), p_n[ok].max(), color="#1b8a5a", alpha=0.14, label="稳定虚线预载窗 (0.20–0.75 N)")
    ax.plot(p_n[ok], p_gap[ok], "o-", color="#1b6ca8", lw=2, label="最大离板间隙 (mm)")
    ax.plot(p_n[~ok], np.zeros(np.sum(~ok)), "x", color="#888888", label="贴板稳滑（无离板）")
    ax.axvline(0.775, color="crimson", ls="--", lw=1.4, label="预载上限 ≈ 0.75 N")
    ax.set_xlabel("法向预载 $N_0$ (N)")
    ax.set_ylabel("峰值几何间隙 (mm)", color="#1b6ca8")
    ax.set_title("C. 法向预载窗口与失活上限 ($U=0.48$ m/s, $\\theta_0=48^\\circ$)")
    ax2 = ax.twinx()
    ax2.plot(p_n[ok], p_pit[ok], "s--", color="#d95f02", lw=1.6, ms=4, label="虚线点距 (mm)")
    ax2.set_ylabel("虚线点距 $p$ (mm)", color="#d95f02")
    ax2.set_ylim(1.5, 2.6)
    lines1, labels1 = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, labels1 + labels2, loc="upper right", fontsize=8)

    # Panel D: Protrusion length L scaling
    ax = axes[1, 1]
    pl = [r for r in rows if r["scan"] == "protrusion_length" and int(r["status"]) == 2]
    fl = sorted([r for r in pl if int(r["flexible"]) == 1], key=lambda r: float(r["length_m"]))
    rg = sorted([r for r in pl if int(r["flexible"]) == 0], key=lambda r: float(r["length_m"]))
    ax.plot([float(r["length_m"]) * 1e3 for r in fl], [float(r["period_s"]) * 1e3 for r in fl],
            "o-", color="#1b8a5a", lw=2.2, label="含弯曲模态 (Flexible)")
    ax.plot([float(r["length_m"]) * 1e3 for r in rg], [float(r["period_s"]) * 1e3 for r in rg],
            "s--", color="#555555", lw=1.8, label="锁定弯曲对照 (Rigid)")
    ax.set_xlabel("粉笔自由伸出长度 $L$ (mm)")
    ax.set_ylabel("跳跃周期 $T$ (ms)")
    ax.set_title("D. 伸出长度 $L$ 对周期的调制（实验判别曲线）")
    ax.grid(alpha=0.3)
    ax.legend(loc="upper left", fontsize=8.8)

    fig.suptitle("改进实验装置（可加工片簧柔度 + E1 实测 $\\mu_s=0.686$）工作窗口扫描", fontsize=13.5, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_png, dpi=180)
    plt.close(fig)


def plot_comsol_results(results, locked_data, out_png):
    fig, axes = plt.subplots(4, 1, figsize=(12.5, 10.5), dpi=170,
                             gridspec_kw={"height_ratios": [1.0, 1.0, 1.25, 1.0]})

    # Row 1: Synthetic 2D dashes for apparatus_nominal
    ax = axes[0]
    x_m, y_m, ref, x_lo, x_hi, lift = results["apparatus_nominal"][1]
    w_end = min(x_lo + 0.025, x_hi)
    sel = (x_m >= x_lo) & (x_m <= w_end)
    ax.imshow(ref[:, sel], origin="lower", aspect="auto", cmap="gray", vmin=0, vmax=1,
              extent=[0, (x_m[sel][-1] - x_m[sel][0]) * 1e3, y_m[0] * 1e3, y_m[-1] * 1e3])
    s = results["apparatus_nominal"][0]
    ax.set_title(f"COMSOL 改进装置名义工况 ($L=80$ mm, $U=0.50$ m/s, $\\theta_0=42.5^\\circ$, $N_0=0.45$ N)：点距 {s['optical_pitch_mm']:.2f} mm，空白 {s['optical_blank_5pct_mm']:.2f} mm")
    ax.set_ylabel("宽 (mm)")
    ax.set_xlabel("板面距离 (mm)")

    # Row 2: Synthetic 2D dashes for low_speed stage Route B
    ax = axes[1]
    x_m2, y_m2, ref2, x_lo2, x_hi2, _ = results["apparatus_low_speed"][1]
    w_end2 = min(x_lo2 + 0.010, x_hi2)
    sel2 = (x_m2 >= x_lo2) & (x_m2 <= w_end2)
    ax.imshow(ref2[:, sel2], origin="lower", aspect="auto", cmap="gray", vmin=0, vmax=1,
              extent=[0, (x_m2[sel2][-1] - x_m2[sel2][0]) * 1e3, y_m2[0] * 1e3, y_m2[-1] * 1e3])
    s2 = results["apparatus_low_speed"][0]
    ax.set_title(f"COMSOL 低速滑台路线 B ($U=0.14$ m/s, $\\theta_0=-10^\\circ$, $N_0=0.35$ N)：点距 {s2['optical_pitch_mm']:.2f} mm，空白 {s2['optical_blank_5pct_mm']:.2f} mm")
    ax.set_ylabel("宽 (mm)")
    ax.set_xlabel("板面距离 (mm)")

    # Row 3: Nominal gap & normal force time series
    ax = axes[2]
    d = results["apparatus_nominal"][2]
    t0 = results["apparatus_nominal"][1][5][0]
    sel_t = (d["time_s"] >= t0) & (d["time_s"] <= t0 + 0.024)
    tm = (d["time_s"][sel_t] - t0) * 1e3
    ax.plot(tm, d["gap_m"][sel_t] * 1e3, color="#1b6ca8", lw=1.8, label="最小表面间隙 (mm)")
    ax.axhline(0, color="gray", lw=0.8)
    ax.set_ylabel("间隙 (mm)", color="#1b6ca8")
    ax.set_xlabel("相对起跳时间 (ms)")
    ax2 = ax.twinx()
    ax2.plot(tm, d["normal_n"][sel_t], color="#a63603", lw=1.6, label="法向力 $N(t)$ (N)")
    ax2.set_ylabel("法向力 (N)", color="#a63603")
    ax.set_title(f"名义工况稳态动力学：周期 {s['period_ms']:.3f} ms ({1e3/s['period_ms']:.1f} Hz)，接触脉冲仅 {s['contact_pulse_ms']:.2f} ms，峰值力 {s['peak_force_n']:.2f} N")
    l1, lb1 = ax.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax.legend(l1 + l2, lb1 + lb2, loc="upper right", fontsize=8.5)

    # Row 4: Lock-pin engaged E2 steady sliding control
    ax = axes[3]
    tl = locked_data["time_s"] * 1e3
    ax.plot(tl, locked_data["normal_n"], color="#1b8a5a", lw=1.6, label="法向力 $N(t)$ (N)")
    ax.set_ylabel("法向力 (N)", color="#1b8a5a")
    ax.set_xlabel("时间 (ms)")
    ax.set_ylim(1.5, 2.5)
    ax2 = ax.twinx()
    ax2.plot(tl, locked_data["gap_m"] * 1e6, color="#666666", lw=1.2, ls="--", label="笔尖间隙 ($\\mu$m)")
    ax2.set_ylabel("间隙 ($\\mu$m)", color="#666666")
    ax.set_title("双模式锁止销验证（插销后 $k_y=10^6, k_\\theta=1000, U=0.05$ m/s, $N_0=2.0$ N）：零离板稳滑，适合 E2 摩擦标定")
    l1, lb1 = ax.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax.legend(l1 + l2, lb1 + lb2, loc="upper right", fontsize=8.5)

    fig.tight_layout()
    fig.savefig(out_png, dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    out = args.outdir

    plot_operating_windows(out / "apparatus_scans.csv", out / "apparatus_operating_windows.png")

    periodic_specs = [
        ("apparatus_nominal", 0.080),
        ("apparatus_short_L60", 0.060),
        ("apparatus_low_speed", 0.080),
    ]
    results = {}
    summary = {"comsol_cases": {}}
    for name, rod_l in periodic_specs:
        d = load_comsol(out / f"{name}.csv", 0.48)
        s, vis = analyze_periodic_case(d, rod_l)
        results[name] = (s, vis, d)
        summary["comsol_cases"][name] = s

    locked = load_comsol(out / "apparatus_locked_E2.csv", 0.20)
    keep_l = locked["time_s"] >= 0.05
    summary["comsol_cases"]["apparatus_locked_E2"] = {
        "speed_m_s": float(locked["board_speed_m_s"][0]),
        "normal_mean_n": float(locked["normal_n"][keep_l].mean()),
        "normal_min_n": float(locked["normal_n"][keep_l].min()),
        "normal_max_n": float(locked["normal_n"][keep_l].max()),
        "max_gap_um": float(locked["gap_m"][keep_l].max() * 1e6),
        "liftoff_count": int(np.sum(locked["gap_m"] > 0)),
    }

    plot_comsol_results(results, locked, out / "apparatus_comsol_dashes.png")
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
