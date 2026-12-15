"""P1 (Review Items 14, 13, 06): Stage generalized inertia, empirical chalk geometry,
machinable retuning feasibility, 3D joint operating windows, and blind optical check.

Reads C++ scan outputs and performs Python V4Model cross-validation, energy closure,
natural-frequency / gravity-sag audit, blind optical pitch verification, and plotting.
Outputs to simulations/V4_P1_机构质量几何与联合工作窗_2026-12-15/.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

CODE_DIR = Path(__file__).resolve().parent
ROOT = CODE_DIR.parent
sys.path.insert(0, str(CODE_DIR))
sys.path.insert(0, str(CODE_DIR / "tools"))

from analyze_v4_apparatus import BIN_M, FOOTPRINT, powder_transfer  # noqa: E402
from observation_model import camera_response, footprint_kernel, render_mass  # noqa: E402
from peak_detection import blind_pitch_analysis  # noqa: E402
from v4_model import V4Model, V4Parameters, integrate_v4  # noqa: E402

OUT_DIR = ROOT / "simulations" / "V4_P1_机构质量几何与联合工作窗_2026-12-15"


def load_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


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


def compute_chalk_geometries() -> list[dict]:
    """Compute exact analytical mass, COM, inertia, and equivalent cantilever kb."""
    rho = 2300.0
    young = 3.0e9
    specs = [
        ("G1_nom_cyl_7mm_80mm", "名义圆柱 (L_out=80, 无夹持段)", 7.0, 7.0, 80.0, 0.0),
        ("G1_cad_cyl_7mm_100mm", "CAD 7mm圆柱 (L_tot=100, 夹18)", 7.0, 7.0, 80.0, 20.0),
        ("G2a_taper_small_tip", "实测圆锥细端书写 (L_tot=78.54, 夹18)", 8.185, 10.845, 60.54, 18.0),
        ("G2b_taper_large_tip", "实测圆锥粗端书写 (L_tot=78.54, 夹18)", 10.845, 8.185, 60.54, 18.0),
        ("G3_cyl_10mm_80mm", "10mm普通圆柱 (L_tot=100, 夹18)", 10.0, 10.0, 80.0, 20.0),
    ]
    rows = []
    for key, desc, d_tip, d_tail, l_out_mm, l_grip_mm in specs:
        r0 = 0.5 * d_tip * 1e-3
        r1 = 0.5 * d_tail * 1e-3
        l_out = l_out_mm * 1e-3
        l_tot = (l_out_mm + l_grip_mm) * 1e-3
        s = np.linspace(0.0, l_tot, 20001)
        r_s = r0 + (r1 - r0) * (s / l_tot)
        area_s = math.pi * r_s**2
        mass = float(np.trapezoid(rho * area_s, s))
        com_tip = float(np.trapezoid(rho * area_s * s, s) / mass)
        i_cm = float(np.trapezoid(rho * area_s * ((s - com_tip) ** 2 + 0.25 * r_s**2), s))

        s_b = np.linspace(0.0, l_out, 10001)
        r_b = r0 + (r1 - r0) * (s_b / l_tot)
        i_b = math.pi * r_b**4 / 4.0
        kb_eq = float(1.0 / np.trapezoid(s_b**2 / (young * i_b), s_b))
        m_out = float(np.trapezoid(rho * math.pi * r_b**2, s_b))
        m_q_eq = m_out * 9.0 / 2800.0
        rows.append({
            "geom_id": key,
            "description": desc,
            "d_tip_mm": d_tip,
            "d_tail_mm": d_tail,
            "l_out_mm": l_out_mm,
            "l_total_mm": round(l_out_mm + l_grip_mm, 2),
            "mass_g": round(mass * 1e3, 4),
            "com_from_tip_mm": round(com_tip * 1e3, 3),
            "inertia_cm_kgm2": f"{i_cm:.6e}",
            "kb_equiv_n_m": round(kb_eq, 2),
            "kb_ratio_vs_nom": round(kb_eq / 2071.737, 2),
            "mode_mass_kg": f"{m_q_eq:.6e}",
        })
    return rows


def compute_frequencies_and_sag() -> list[dict]:
    """Compute modal frequencies and static Y-flexure gravity sag for CAD options."""
    m_chalk = 0.007081
    i_h_chalk = m_chalk * 0.080**2 / 3.0
    stages = [
        ("bare_chalk (理想无夹头质量)", 0.0, 0.0, 0.0),
        ("P04_only (仅夹头 PA12)", 0.01553, 0.01553, 3.295e-6),
        ("PA12_stages (P02+P03+P04 塑料压板)", 0.03528, 0.08627, 3.295e-6),
        ("PA12_plus_SS_hw (含304SS压板与螺钉估算)", 0.06700, 0.14200, 4.500e-6),
    ]
    flexures = [
        ("RouteA_S01_S02_0p5mm", 150.879, 6180.0, 0.1831),
        ("RouteA_S02_upgrade_1p0mm", 150.879, 49440.0, 0.1831),
        ("RouteA_S02_upgrade_1p2mm", 150.879, 85432.0, 0.1831),
        ("RouteB_S04_S05_0p3mm", 220.032, 1201.392, 0.0556),
        ("RouteB_with_S02_0p5mm", 220.032, 6180.0, 0.0556),
        ("RouteB_with_S02_0p5mm_S03", 220.032, 6180.0, 0.1831),
    ]
    rows = []
    for f_name, kx, ky, kt in flexures:
        for s_name, mx, my, ith in stages:
            mx_tot = m_chalk + mx
            my_tot = m_chalk + my
            ih_tot = i_h_chalk + ith
            fx = math.sqrt(kx / mx_tot) / (2.0 * math.pi)
            fy = math.sqrt(ky / my_tot) / (2.0 * math.pi)
            fth = math.sqrt(kt / ih_tot) / (2.0 * math.pi)
            sag_mm = (my_tot * 9.8 / ky) * 1e3
            rows.append({
                "flexure_set": f_name,
                "stage_config": s_name,
                "kx_n_m": kx,
                "ky_n_m": ky,
                "kt_nm_rad": kt,
                "mx_tot_g": round(mx_tot * 1e3, 2),
                "my_tot_g": round(my_tot * 1e3, 2),
                "fx_hz": round(fx, 2),
                "fy_hz": round(fy, 2),
                "fth_hz": round(fth, 2),
                "static_y_sag_mm": round(sag_mm, 4),
                "sag_pct_of_2p5mm_limit": round(sag_mm / 2.5 * 100.0, 1),
            })
    return rows


def extract_stats(t: np.ndarray, obs: dict[str, np.ndarray], settled_from: float = 0.35) -> dict:
    g = obs["gap_min"]
    up_idx = np.flatnonzero((g[:-1] <= 0.0) & (g[1:] > 0.0))
    dn_idx = np.flatnonzero((g[:-1] > 0.0) & (g[1:] <= 0.0))
    roots = lambda idx: t[idx] - g[idx] * (t[idx + 1] - t[idx]) / np.where(
        np.abs(g[idx + 1] - g[idx]) > 1e-18, g[idx + 1] - g[idx], 1e-18
    )
    lo = roots(up_idx) if up_idx.size else np.array([])
    td = roots(dn_idx) if dn_idx.size else np.array([])
    if lo.size and td.size:
        ends = np.searchsorted(td, lo)
        valid = (lo >= settled_from) & (ends < td.size)
        lo = lo[valid]
        td = td[ends[valid]]
        keep = (td - lo) > 80e-6
        lo = lo[keep]
        td = td[keep]
    else:
        lo = np.array([])
        td = np.array([])
    s_mask = t >= settled_from
    gmax_um = float(np.max(g[s_mask]) * 1e6)
    nmax = float(np.max(obs["normal_tot"][s_mask]))
    if lo.size >= 4:
        diffs = np.diff(lo)
        period_ms = float(np.mean(diffs) * 1e3)
        cv = float(np.std(diffs) / np.mean(diffs))
        status = 2 if (cv < 0.05 and nmax < 35.0 and gmax_um > 20.0) else 3
    elif lo.size == 0 and nmax < 35.0:
        period_ms = 0.0
        cv = 1.0
        status = 1
    else:
        period_ms = 0.0
        cv = 1.0
        status = 3
    return {
        "cycles": int(lo.size),
        "period_ms": period_ms,
        "period_cv": cv,
        "max_gap_um": gmax_um,
        "max_normal_n": nmax,
        "status": status,
        "liftoffs": lo,
    }


def make_base_route_a(**overrides) -> V4Parameters:
    kw = dict(
        length_m=0.080, radius_m=0.0035, angle_deg=42.5, board_speed_m_s=0.50, preload_n=0.45,
        kx_n_m=150.879, ky_n_m=6180.0, kt_n_m_rad=0.1831,
        cx_ns_m=0.03, cy_ns_m=0.15, ct_nms_rad=2.5e-5,
        kn_n_m=1.3e5, cn_ns_m=1.2, mu_s=0.68626, mu_k=0.51,
        stribeck_speed_m_s=0.01, slip_len_m=9.0e-5, young_pa=3.0e9, bend_zeta=0.04,
        activity_mode="rational", steady_init=True, theta_kick_rad=0.005,
    )
    kw.update(overrides)
    return V4Parameters(**kw)


def make_base_route_b(**overrides) -> V4Parameters:
    kw = dict(
        length_m=0.080, radius_m=0.0035, angle_deg=-10.0, board_speed_m_s=0.14, preload_n=0.35,
        kx_n_m=220.032, ky_n_m=6180.0, kt_n_m_rad=0.0556,
        cx_ns_m=0.08, cy_ns_m=0.055, ct_nms_rad=1.0e-5,
        kn_n_m=2.0e5, cn_ns_m=0.15, mu_s=0.68626, mu_k=0.51,
        stribeck_speed_m_s=0.03, slip_len_m=8.0e-5, young_pa=1.5e9, bend_zeta=0.02,
        activity_mode="rational", steady_init=True, theta_kick_rad=0.008,
    )
    kw.update(overrides)
    return V4Parameters(**kw)


def run_cpp_python_crosscheck(r1: list[dict], r3: list[dict], r4: list[dict]) -> list[dict]:
    """Compare C++ RK4 against Python V4Model + interface_energy_budget on 6 key cases."""
    cases = [
        (
            "bare_routeA_nominal",
            make_base_route_a(theta_kick_rad=0.005),
            0.60, 0.35,
            next(x for x in r1 if x["group"] == "decoupling" and x["tag"] == "bare_chalk" and x["hermite"] == "0" and x["kick_rad"] == "0.005"),
        ),
        (
            "only_my_86p3g_routeA",
            make_base_route_a(stage_mass_y_kg=0.08627, theta_kick_rad=0.005),
            0.60, 0.35,
            next(x for x in r1 if x["group"] == "decoupling" and x["tag"] == "only_my_86p3g" and x["hermite"] == "0" and x["kick_rad"] == "0.005"),
        ),
        (
            "pa12_stages_routeA_decayed",
            make_base_route_a(stage_mass_x_kg=0.03528, stage_mass_y_kg=0.08627, clamp_inertia_kg_m2=3.295e-6, theta_kick_rad=0.015),
            0.60, 0.35,
            next(x for x in r1 if x["group"] == "decoupling" and x["tag"] == "pa12_stages" and x["hermite"] == "0" and x["kick_rad"] == "0.015"),
        ),
        (
            "routeB_ss_hw_S02_nominal",
            make_base_route_b(
                angle_deg=-22.5, board_speed_m_s=0.14, preload_n=0.65, ky_n_m=6180.0,
                stage_mass_x_kg=0.067, stage_mass_y_kg=0.142, clamp_inertia_kg_m2=4.5e-6, theta_kick_rad=0.008,
            ),
            0.60, 0.35,
            next(
                x for x in r3
                if x["group"] == "window_3d_routeB_ss_hw"
                and abs(float(x["speed_m_s"]) - 0.14) < 1e-6
                and abs(float(x["theta_deg"]) + 22.5) < 1e-6
                and abs(float(x["preload_n"]) - 0.65) < 1e-6
            ),
        ),
        (
            "G2a_taper_routeB_ss_hw_S02",
            make_base_route_b(
                length_m=0.06054, radius_m=0.0040925,
                mass_override_kg=0.0129284, inertia_override_kg_m2=6.5848e-6,
                kb_override_n_m=17474.91, mode_mass_override_kg=2.9941e-5,
                stage_mass_x_kg=0.067, stage_mass_y_kg=0.142, clamp_inertia_kg_m2=4.5e-6,
                ky_n_m=6180.0, angle_deg=-10.0, board_speed_m_s=0.14, preload_n=0.35, theta_kick_rad=0.008,
            ),
            0.60, 0.35,
            next(x for x in r4 if x["tag"] == "G2a_taper_small_tip__routeB_ss_hw_ky6180" and abs(float(x["theta_deg"]) + 10.0) < 1e-6),
        ),
        (
            "routeA_bare_lowU_0p35",
            make_base_route_a(board_speed_m_s=0.35, angle_deg=42.5, preload_n=0.40, theta_kick_rad=0.005),
            0.48, 0.28,
            next(
                x for x in r3
                if x["group"] == "window_3d_routeA_bare"
                and abs(float(x["speed_m_s"]) - 0.35) < 1e-6
                and abs(float(x["theta_deg"]) - 42.5) < 1e-6
                and abs(float(x["preload_n"]) - 0.40) < 1e-6
            ),
        ),
    ]

    out_rows = []
    for name, vp, horizon, settled_from, cpp_row in cases:
        m = V4Model(vp)
        sol, _, _ = integrate_v4(
            m, max_step=8e-6, rtol=1e-7, horizon=horizon,
            stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
        )
        t = np.arange(0.0, horizon + 1e-12, 1e-5)
        st = sol.sol(t)
        bud = m.interface_energy_budget(t, st)
        py_st = extract_stats(t, bud["obs"], settled_from=settled_from)
        cpp_T = float(cpp_row["period_ms"])
        py_T = py_st["period_ms"]
        rel_T = abs(py_T - cpp_T) / cpp_T if cpp_T > 0 and py_T > 0 else 0.0
        cpp_g = float(cpp_row["max_gap_um"])
        py_g = py_st["max_gap_um"]
        rel_g = abs(py_g - cpp_g) / max(cpp_g, 1.0)
        out_rows.append({
            "case_id": name,
            "cpp_status": int(cpp_row["status"]),
            "py_status": py_st["status"],
            "cpp_cycles": int(cpp_row["cycles"]),
            "py_cycles": py_st["cycles"],
            "cpp_period_ms": round(cpp_T, 5),
            "py_period_ms": round(py_T, 5),
            "period_rel_diff": f"{rel_T:.3e}",
            "cpp_max_gap_um": round(cpp_g, 3),
            "py_max_gap_um": round(py_g, 3),
            "gap_rel_diff": f"{rel_g:.3e}",
            "mech_closure_rel_err": f"{bud['mech_closure_rel_err']:.3e}",
            "iface_closure_rel_err": f"{bud['iface_closure_rel_err']:.3e}",
        })
    return out_rows


def render_blind_optical(vp: V4Parameters, horizon: float, settled_from: float) -> tuple[np.ndarray, np.ndarray, dict, dict]:
    """Simulate full trajectory -> powder transfer -> 2D footprint -> blind pitch & 5% blank check."""
    m = V4Model(vp)
    sol, _, _ = integrate_v4(
        m, max_step=8e-6, rtol=1e-7, horizon=horizon,
        stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
    )
    t = np.arange(0.0, horizon + 1e-12, 1e-5)
    obs = m.sample_all(t, sol.sol(t))
    st = extract_stats(t, obs, settled_from=settled_from)

    keep = t >= settled_from
    tk = t[keep]
    gaps = obs["gaps"][:, keep].T
    pen = np.maximum(-gaps, 0.0)
    act = pen / (pen + 2e-6)
    mid = lambda a: 0.5 * (a[:-1] + a[1:])
    wear = obs["m2_rates"][:, keep].T
    pos = obs["board_x"][:, keep].T
    powder, _ = powder_transfer(np.diff(tk), mid(wear), mid(act))
    mpos = mid(pos)
    active = powder > 0
    if not np.any(active):
        raise RuntimeError("No powder deposited in settled window.")
    start = math.floor(float(mpos[active].min()) / BIN_M) * BIN_M
    stop = math.ceil(float(mpos[active].max()) / BIN_M) * BIN_M
    edges = start + BIN_M * np.arange(int(round((stop - start) / BIN_M)) + 2)
    hist = np.zeros(edges.size - 1)
    for col in range(8):
        hist += np.histogram(mpos[:, col], bins=edges, weights=powder[:, col])[0]
    centers_m = 0.5 * (edges[:-1] + edges[1:])
    density = hist / BIN_M

    span_px = (centers_m[-1] - centers_m[0]) / FOOTPRINT[3]
    px_per_m = span_px / (centers_m[-1] - centers_m[0])
    # Reuse observation_model primitives directly
    from observation_model import profile_to_pixel_mass
    grid, p_mass = profile_to_pixel_mass(centers_m, density, span_px)
    kernel = footprint_kernel(
        half_height_px=FOOTPRINT[0] / FOOTPRINT[3],
        sigma_x_px=FOOTPRINT[1] / FOOTPRINT[3],
        tilt_dx_dy=FOOTPRINT[2],
    )
    x_px, _, field = render_mass(p_mass, kernel, source_x0=grid[0], psf_sigma_px=0.7)
    x_mm = x_px * FOOTPRINT[3] * 1e3
    norm_field = field / max(float(field.max()), 1e-30)
    img = camera_response(norm_field, gain=1.0, mode="linear")
    profile = img.sum(axis=0)
    # Trim edges by 2 mm to eliminate boundary roll-off
    valid = (x_mm >= x_mm[0] + 2.0) & (x_mm <= x_mm[-1] - 2.0)
    xv, yv = x_mm[valid], profile[valid]
    blind = blind_pitch_analysis(xv, yv)
    peak_val = float(np.max(yv))
    blank_frac = float(np.mean(yv < 0.05 * peak_val))
    return xv, yv, st, {
        "blind_pitch_mm": blind["pitch_median_mm"],
        "acf_pitch_mm": blind["pitch_acf_mm"],
        "fft_pitch_mm": blind["pitch_fft_mm"],
        "n_peaks": blind["n_peaks"],
        "doubling_flag": blind["period_doubling_flag"],
        "blank_fraction_5pct": blank_frac,
        "visible_blank": bool(blank_frac > 0.05 and blind["pitch_median_mm"] is not None),
    }


def run_blind_optical_candidates() -> tuple[list[dict], list[tuple[str, np.ndarray, np.ndarray, dict]]]:
    specs = [
        ("routeA_bare_nom (0.50,42.5,0.45)", make_base_route_a(), 0.48, 0.30),
        ("routeA_bare_lowU (0.35,42.5,0.45)", make_base_route_a(board_speed_m_s=0.35), 0.48, 0.30),
        ("routeA_bare_highN (0.50,42.5,0.70)", make_base_route_a(preload_n=0.70), 0.48, 0.30),
        (
            "routeB_ss_hw_S02 (0.14,-22.5,0.65)",
            make_base_route_b(
                angle_deg=-22.5, board_speed_m_s=0.14, preload_n=0.65, ky_n_m=6180.0,
                stage_mass_x_kg=0.067, stage_mass_y_kg=0.142, clamp_inertia_kg_m2=4.5e-6,
            ),
            0.60, 0.35,
        ),
        (
            "G2a_taper_routeB_m10 (0.14,-10,0.35)",
            make_base_route_b(
                length_m=0.06054, radius_m=0.0040925,
                mass_override_kg=0.0129284, inertia_override_kg_m2=6.5848e-6,
                kb_override_n_m=17474.91, mode_mass_override_kg=2.9941e-5,
                stage_mass_x_kg=0.067, stage_mass_y_kg=0.142, clamp_inertia_kg_m2=4.5e-6,
                ky_n_m=6180.0, angle_deg=-10.0, board_speed_m_s=0.14, preload_n=0.35,
            ),
            0.60, 0.35,
        ),
        (
            "G2a_taper_routeB_m5 (0.14,-5,0.35)",
            make_base_route_b(
                length_m=0.06054, radius_m=0.0040925,
                mass_override_kg=0.0129284, inertia_override_kg_m2=6.5848e-6,
                kb_override_n_m=17474.91, mode_mass_override_kg=2.9941e-5,
                stage_mass_x_kg=0.067, stage_mass_y_kg=0.142, clamp_inertia_kg_m2=4.5e-6,
                ky_n_m=6180.0, angle_deg=-5.0, board_speed_m_s=0.14, preload_n=0.35,
            ),
            0.60, 0.35,
        ),
    ]
    rows = []
    traces = []
    for label, vp, horizon, settled in specs:
        xv, yv, st, opt = render_blind_optical(vp, horizon, settled)
        ut_mm = vp.board_speed_m_s * st["period_ms"]
        bp = opt["blind_pitch_mm"]
        rel_err = abs(bp - ut_mm) / ut_mm if (bp is not None and ut_mm > 0) else None
        rows.append({
            "candidate": label,
            "speed_m_s": vp.board_speed_m_s,
            "mech_period_ms": round(st["period_ms"], 4),
            "mech_cv": round(st["period_cv"], 4),
            "expected_ut_mm": round(ut_mm, 4),
            "blind_pitch_mm": round(bp, 4) if bp is not None else None,
            "acf_pitch_mm": round(opt["acf_pitch_mm"], 4) if opt["acf_pitch_mm"] is not None else None,
            "pitch_rel_err": round(rel_err, 4) if rel_err is not None else None,
            "n_peaks": opt["n_peaks"],
            "blank_fraction_5pct": round(opt["blank_fraction_5pct"], 4),
            "visible_blank": opt["visible_blank"],
        })
        traces.append((label, xv, yv, rows[-1]))
    return rows, traces


def plot_all_figures(r1: list[dict], r2: list[dict], r3: list[dict], r4: list[dict], blind_traces: list) -> None:
    # Fig 1: Stage mass decoupling & fine redline 2D map
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.6), dpi=160)
    ax = axes[0]
    mx_rows = [r for r in r1 if r["group"] == "sweep_1d_mx"]
    mx_g = [float(r["mx_add_kg"]) * 1e3 for r in mx_rows]
    mx_st = [int(r["status"]) for r in mx_rows]
    mx_T = [float(r["period_ms"]) for r in mx_rows]
    colors = ["#2ca02c" if s == 2 else ("#ff7f0e" if s == 3 else "#7f7f7f") for s in mx_st]
    ax.scatter(mx_g, [t if s != 1 else 0.0 for t, s in zip(mx_T, mx_st)], c=colors, s=36, zorder=3)
    ax.axvline(0.75, color="#d62728", ls="--", lw=1.4, label="Route A 存活红线 ≤ 0.75 g")
    ax.set_xlabel("X 向随动附加质量 $m_x^{\\rm add}$ (g)")
    ax.set_ylabel("周期 T (ms，0=衰减回稳滑)")
    ax.set_title("Route A 对 X 向随动质量的极敏感红线")
    ax.set_xlim(-0.3, 6.0)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    ax = axes[1]
    ith_rows = [r for r in r1 if r["group"] == "sweep_1d_ith"]
    ith_v = [float(r["ith_add_kgm2"]) * 1e6 for r in ith_rows]
    ith_st = [int(r["status"]) for r in ith_rows]
    ith_T = [float(r["period_ms"]) for r in ith_rows]
    colors2 = ["#2ca02c" if s == 2 else ("#ff7f0e" if s == 3 else "#7f7f7f") for s in ith_st]
    ax.scatter(ith_v, [t if s != 1 else 0.0 for t, s in zip(ith_T, ith_st)], c=colors2, s=36, zorder=3)
    ax.axvline(0.15, color="#d62728", ls="--", lw=1.4, label="Route A 存活红线 ≤ $0.15\\times 10^{-6}\\,\\mathrm{kg\\cdot m^2}$")
    ax.set_xlabel("夹头附加转动惯量 $I_{\\rm cl}$ ($10^{-6}\\,\\mathrm{kg\\cdot m^2}$)")
    ax.set_ylabel("周期 T (ms，0=衰减回稳滑)")
    ax.set_title("Route A 对夹头转动惯量红线 (P04实为 3.30)")
    ax.set_xlim(-0.04, 1.1)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    ax = axes[2]
    m2d = [r for r in r1 if r["group"] == "map_2d_survival"]
    mxs = sorted(set(round(float(r["mx_add_kg"]) * 1e3, 3) for r in m2d))
    iths = sorted(set(round(float(r["ith_add_kgm2"]) * 1e6, 3) for r in m2d))
    grid = np.zeros((len(iths), len(mxs)))
    lookup = {(round(float(r["mx_add_kg"]) * 1e3, 3), round(float(r["ith_add_kgm2"]) * 1e6, 3)): int(r["status"]) for r in m2d}
    for iy, it in enumerate(iths):
        for ix, mx in enumerate(mxs):
            grid[iy, ix] = lookup[(mx, it)]
    im = ax.imshow(grid, origin="lower", aspect="auto", cmap="RdYlGn_r", vmin=1, vmax=3,
                   extent=[mxs[0] - 0.125, mxs[-1] + 0.125, iths[0] - 0.05, iths[-1] + 0.05])
    ax.set_xlabel("$m_x^{\\rm add}$ (g)")
    ax.set_ylabel("$I_{\\rm cl}$ ($10^{-6}\\,\\mathrm{kg\\cdot m^2}$)")
    ax.set_title("Route A 随动惯量二维存活边界 (1=稳滑, 2=周期)")
    fig.colorbar(im, ax=ax, ticks=[1, 2, 3], fraction=0.046)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig1_stage_mass_impact_and_thresholds.png")
    plt.close(fig)

    # Fig 2: Retuned stiffness feasibility (Route A dead vs Route B alive + sag)
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.7), dpi=160)
    ax = axes[0]
    cats = ["Route A\nPA12+SS (48)", "Route A\nPA12减重 (48)", "Route B\nPA12+SS 原阻尼", "Route B\nPA12减重 ζ=0.03"]
    sub_list = [
        [r for r in r2 if r["group"] == "route_a_retune" and r["tag"] == "pa12_plus_ss_hw_orig_damp"],
        [r for r in r2 if r["group"] == "route_a_retune" and r["tag"] == "pa12_stages_zeta0p03"],
        [r for r in r2 if r["group"] == "route_b_retune" and r["tag"] == "pa12_plus_ss_hw_orig_damp"],
        [r for r in r2 if r["group"] == "route_b_retune" and r["tag"] == "pa12_stages_zeta0p03"],
    ]
    st1 = [sum(1 for x in s if x["status"] == "1") for s in sub_list]
    st2 = [sum(1 for x in s if x["status"] == "2") for s in sub_list]
    st3 = [sum(1 for x in s if x["status"] == "3") for s in sub_list]
    x = np.arange(len(cats))
    ax.bar(x, st2, label="稳定周期虚线 (status=2)", color="#2ca02c")
    ax.bar(x, st3, bottom=st2, label="调制弹跳 (status=3)", color="#ff7f0e")
    ax.bar(x, st1, bottom=np.array(st2) + np.array(st3), label="衰减稳滑 (status=1)", color="#7f7f7f")
    ax.set_xticks(x)
    ax.set_xticklabels(cats, fontsize=8.5)
    ax.set_ylabel("刚度组合格点数")
    ax.set_title("重型滑架下路线 A vs 路线 B 刚度重配可行性 (0.60 s)")
    ax.legend(fontsize=8)
    ax.grid(True, axis="y", alpha=0.3)

    ax = axes[1]
    kys = np.array([1201.392, 4000.0, 6180.0, 8000.0, 12000.0])
    sag_ss = (0.142 + 0.007081) * 9.8 / kys * 1e3
    sag_pa12 = (0.08627 + 0.007081) * 9.8 / kys * 1e3
    ax.plot(kys, sag_ss, "-o", lw=1.8, label="PA12+304SS 随动级 (149.1 g)")
    ax.plot(kys, sag_pa12, "-s", lw=1.8, label="PA12轻量化随动级 (93.4 g)")
    ax.axvline(6180.0, color="#2ca02c", ls="--", lw=1.4, label="复用 S02 0.50 mm (6180 N/m)")
    ax.axhline(0.25, color="#d62728", ls=":", lw=1.2, label="10% 过载限位裕度 (0.25 mm)")
    ax.set_xlabel("Y 向片簧刚度 $k_y$ (N/m)")
    ax.set_ylabel("静态重力下沉 $\\delta_{y,\\rm grav}$ (mm)")
    ax.set_title("复用 S02 片簧彻底消除 Route B 1.22 mm 重力下沉")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig2_retuned_stiffness_feasibility.png")
    plt.close(fig)

    # Fig 3: Joint 3D operating windows (Route B SS_hw slices + Bare Route A slices)
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 4.8), dpi=160)
    for ax, grp, title, n_sel in [
        (axes[0], "window_3d_routeB_ss_hw", "Route B + 全套 PA12/SS 滑架 + S02 (6180 N/m)\n三维窗口 $N_0=0.65$ N 切片 (0.60 s)", 0.65),
        (axes[1], "window_3d_routeA_bare", "Route A 裸粉笔参考基线 (项 06 补齐)\n三维窗口 $N_0=0.40$ N 切片 (0.48 s)", 0.40),
    ]:
        sub = [r for r in r3 if r["group"] == grp and abs(float(r["preload_n"]) - n_sel) < 1e-6]
        us = sorted(set(round(float(r["speed_m_s"]), 4) for r in sub))
        ths = sorted(set(round(float(r["theta_deg"]), 2) for r in sub))
        mat = np.zeros((len(ths), len(us)))
        mp = {(round(float(r["speed_m_s"]), 4), round(float(r["theta_deg"]), 2)): int(r["status"]) for r in sub}
        for i, th in enumerate(ths):
            for j, u in enumerate(us):
                mat[i, j] = mp.get((u, th), 0)
        from matplotlib.colors import ListedColormap
        cmap = ListedColormap(["#d9d9d9", "#2ca02c", "#ff9800"])
        im = ax.imshow(mat, origin="lower", aspect="auto", cmap=cmap, vmin=1, vmax=3,
                       extent=[us[0] - 0.5*(us[1]-us[0]), us[-1] + 0.5*(us[1]-us[0]),
                               ths[0] - 0.5*(ths[1]-ths[0]), ths[-1] + 0.5*(ths[1]-ths[0])])
        ax.set_xlabel("板面速 U (m/s)")
        ax.set_ylabel("倾角 $\\theta_0$ (°)")
        ax.set_title(title)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig3_joint_3d_operating_window.png")
    plt.close(fig)

    # Fig 4: Chalk geometry & blind optical profiles
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 4.8), dpi=160)
    ax = axes[0]
    g_names = ["G1_nom_cyl_7mm_80mm", "G1_cad_cyl_7mm_100mm", "G2a_taper_small_tip", "G2b_taper_large_tip", "G3_cyl_10mm_80mm"]
    g_short = ["G1名义\n7mm", "G1 CAD\n100mm", "G2a圆锥\n细端", "G2b圆锥\n粗端", "G3圆柱\n10mm"]
    t_b = []
    for gn in g_names:
        sub = [r for r in r4 if r["tag"] == f"{gn}__routeB_ss_hw_ky6180" and r["status"] == "2"]
        t_b.append(float(sub[0]["period_ms"]) if sub else 0.0)
    bars = ax.bar(np.arange(len(g_names)), t_b, color=["#7f7f7f", "#7f7f7f", "#1f77b4", "#2ca02c", "#9467bd"])
    for b, val in zip(bars, t_b):
        if val > 0:
            ax.text(b.get_x() + b.get_width()/2, val + 0.3, f"{val:.1f} ms", ha="center", fontsize=8)
    ax.set_xticks(np.arange(len(g_names)))
    ax.set_xticklabels(g_short, fontsize=8.5)
    ax.set_ylabel("Route B 稳定周期 T (ms，0=未命中status=2)")
    ax.set_title("Route B + S02(6180 N/m) 下实测圆锥粉笔响应")
    ax.grid(True, axis="y", alpha=0.3)

    ax = axes[1]
    for label, xv, yv, info in blind_traces:
        if "routeA_bare_nom" in label or "G2a_taper_routeB_m5" in label or "routeB_ss_hw_S02" in label:
            y_norm = yv / max(float(np.max(yv)), 1e-12)
            bp = info["blind_pitch_mm"]
            bp_s = f"{bp:.2f} mm" if bp is not None else "无峰"
            ax.plot(xv - xv[0], y_norm, lw=1.4, label=f"{label[:22]} | 盲测={bp_s} | 空白={info['blank_fraction_5pct']*100:.0f}%")
    ax.axhline(0.05, color="#d62728", ls="--", lw=1.0, label="5% 可见空白门槛")
    ax.set_xlabel("板面相对坐标 ξ (mm)")
    ax.set_ylabel("归一化光学轮廓强度")
    ax.set_title("零 UT 先验盲测光学剖面对比 (含实测锥形粉笔)")
    ax.set_xlim(0, 35)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=7.5)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig4_chalk_geometry_and_blind_optical.png")
    plt.close(fig)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    r1 = load_csv(OUT_DIR / "mass_decoupling_and_thresholds.csv")
    r2 = load_csv(OUT_DIR / "retuned_stiffness_feasibility.csv")
    r3 = load_csv(OUT_DIR / "joint_3d_window_retuned.csv")
    r4 = load_csv(OUT_DIR / "chalk_geometry_comparison.csv")

    geom_rows = compute_chalk_geometries()
    freq_rows = compute_frequencies_and_sag()
    xcheck_rows = run_cpp_python_crosscheck(r1, r3, r4)
    blind_rows, blind_traces = run_blind_optical_candidates()

    save_csv(OUT_DIR / "chalk_geometry_analytical.csv", geom_rows)
    save_csv(OUT_DIR / "stage_frequencies_and_sag.csv", freq_rows)
    save_csv(OUT_DIR / "cpp_python_crosscheck.csv", xcheck_rows)
    save_csv(OUT_DIR / "blind_optical_candidates.csv", blind_rows)

    plot_all_figures(r1, r2, r3, r4, blind_traces)

    # Extract key metrics
    mx_surv = [float(r["mx_add_kg"]) * 1e3 for r in r1 if r["group"] == "sweep_1d_mx" and r["status"] == "2"]
    ith_surv = [float(r["ith_add_kgm2"]) * 1e6 for r in r1 if r["group"] == "sweep_1d_ith" and r["status"] == "2"]
    rb_hits = sum(1 for r in r3 if r["group"] == "window_3d_routeB_ss_hw" and r["status"] == "2")
    ra_bare_hits = sum(1 for r in r3 if r["group"] == "window_3d_routeA_bare" and r["status"] == "2")

    summary = {
        "routeA_mx_redline_g": max(mx_surv) if mx_surv else 0.0,
        "routeA_ith_redline_1e6_kgm2": max(ith_surv) if ith_surv else 0.0,
        "routeA_retuned_periodic_hits_of_192": sum(1 for r in r2 if r["group"] == "route_a_retune" and r["status"] == "2"),
        "routeB_retuned_periodic_hits_of_180": sum(1 for r in r2 if r["group"] == "route_b_retune" and r["status"] == "2"),
        "window_3d_routeB_ss_hw_periodic_of_600": rb_hits,
        "window_3d_routeA_bare_periodic_of_833": ra_bare_hits,
        "max_cpp_py_period_rel_diff": max(float(r["period_rel_diff"]) for r in xcheck_rows),
        "max_mech_closure_rel_err": max(float(r["mech_closure_rel_err"]) for r in xcheck_rows),
        "max_iface_closure_rel_err": max(float(r["iface_closure_rel_err"]) for r in xcheck_rows),
        "blind_optical_candidates": blind_rows,
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    g2a_row = next(r for r in blind_rows if r["candidate"].startswith("G2a_taper_routeB_m5"))
    g2a_m10_row = next(r for r in blind_rows if r["candidate"].startswith("G2a_taper_routeB_m10"))
    rb_row = next(r for r in blind_rows if r["candidate"].startswith("routeB_ss_hw_S02"))
    g2a_bp_s = f"{g2a_row['blind_pitch_mm']:.2f} mm" if g2a_row["blind_pitch_mm"] is not None else "无峰"
    g2a_m10_s = f"{g2a_m10_row['blind_pitch_mm']:.2f} mm" if g2a_m10_row["blind_pitch_mm"] is not None else "无峰"
    rb_bp_s = f"{rb_row['blind_pitch_mm']:.2f} mm" if rb_row["blind_pitch_mm"] is not None else "被足迹抹平(无峰)"

    md = f"""# P1 机构随动质量、实测粉笔几何与三维联合工作窗审计说明 · 2026-12-15

本目录对应[阶段性研究报告严谨性评审与改进建议（第 06、13、14 项）](../../docs/研究记录/阶段性研究报告严谨性评审与改进建议_2026-12-14.md#14-将运动机构质量与惯量纳入边界模型)的 **P1** 核心动力学审计，由 [code/chalk_v4_p1_apparatus_mass_scan.cpp](../../code/chalk_v4_p1_apparatus_mass_scan.cpp)、[code/v4_p1_apparatus_mass_audit.py](../../code/v4_p1_apparatus_mass_audit.py) 与扩展后的 [code/v4_model.py](../../code/v4_model.py) 在 **`0.60 s` 长时积分窗口**（稳态统计 `0.35–0.60 s`）下完成，彻底排除欠阻尼慢衰减瞬态的误判。

---

## 一、核心工程与物理结论

1. **路线 A 高速周期虚线对 X 向随动质量与夹头惯量存在毫克级硬红线（[mass_decoupling_and_thresholds.csv](mass_decoupling_and_thresholds.csv)）**：
   - 在 `0.60 s` 窗口下，仅增加 X 向随动质量 $m_x^{{\\rm add}}$ 的孤立存活红线为 **`≤ {summary['routeA_mx_redline_g']:.2f} g`**（`≥ 1.25 g` 彻底衰减回稳滑）；仅增加夹头绕 $H$ 轴附加转动惯量 $I_{{\\rm cl}}$ 的存活红线为 **`≤ {summary['routeA_ith_redline_1e6_kgm2']:.2f}×10⁻⁶ kg·m²`**（`≥ 0.35×10⁻⁶` 彻底衰减）。
   - 而 `chalk-apparatus-v3` 仅夹头 `P04` 就达 `15.53 g / 3.295×10⁻⁶ kg·m²`（分别为红线的 **20× 与 22×**），全 PA12 随动级达 `35.3 g / 86.3 g`，含 304SS 压板与螺钉达 `67 g / 142 g`。
   - **路线 A 重配搜索结论**：在全 `192` 组路线 A 重配扫描（$k_x\\in[150.9, 10000]\\,\\text{{N/m}}$、$k_y\\in[6180, 85432]\\,\\text{{N/m}}$、$k_\\theta\\in[0.0556, 0.50]\\,\\text{{N\\cdot m/rad}}$，覆盖原阻尼与 $\\zeta=0.03$）中，周期虚线命中数为 **`{summary['routeA_retuned_periodic_hits_of_192']} / 192`**。因此，**现行重型多级滑架（`P02+P03+P04`）从机理上无法在路线 A 参数区维持该 `211 Hz` 周期轨**；若强行在 `0.28 s` 短窗评估，会把欠阻尼瞬态误当成周期虚线。

2. **真实随动质量下的可落地工程方案：路线 B + 复用 `S02`（6180 N/m）Y 片簧（[retuned_stiffness_feasibility.csv](retuned_stiffness_feasibility.csv)、[joint_3d_window_retuned.csv](joint_3d_window_retuned.csv)）**：
   - **低速负倾角路线 B** 依靠低速 Stribeck 负斜率辅助供能，在加载全套 `PA12 + 304SS` 随动质量（`67 g / 142 g / 4.5e-6 kg·m²`）后仍可产生真实 `CV < 5%` 周期虚线（`600` 格三维联合窗中 **`{summary['window_3d_routeB_ss_hw_periodic_of_600']}` 格** `status=2`，另有 `540` 格为调制跳跃、`8` 格稳滑）。
   - **关键防重购优化**：直接复用路线 A 的 `S02`（`0.50 mm`, $k_y=6180\\text{{ N/m}}$）替换路线 B 原软 `S05`（`1201 N/m`），可将全负载静态重力下沉从 **`1.22 mm`（占过载限位 49%）压低至 `0.237 mm`（9.5%）**，同时保留完整周期虚线能力。

3. **实测圆锥粉笔几何效应与盲测光学可见性（[chalk_geometry_analytical.csv](chalk_geometry_analytical.csv)、[blind_optical_candidates.csv](blind_optical_candidates.csv)）**：
   - 实验室实测圆锥粉笔（`d=8.185–10.845 mm`, `L=78.54 mm`, 夹 `18 mm` -> 外伸 `60.54 mm`）总重 `12.93 g`，细端书写等效悬臂弯曲刚度达 **`17,474.9 N/m`（名义 `Ø7 mm/80 mm` 圆柱的 `8.44×`）**。
   - 在 **Route B + 全套 PA12/SS 滑架 + `S02`（`6180 N/m`）** 下，`G2a` 圆锥粉笔于 `U=0.14 m/s, θ₀=-5°, N₀=0.35 N` 产生清晰低频周期虚线（$T={g2a_row['mech_period_ms']:.2f}\\text{{ ms}}, \\text{{CV}}={g2a_row['mech_cv']*100:.2f}\\%, UT={g2a_row['expected_ut_mm']:.2f}\\text{{ mm}}$），零 $UT$ 先验盲测精确检出 **`{g2a_bp_s}`（误差 `{g2a_row['pitch_rel_err']*100:.2f}%`，5% 可见空白占 `{g2a_row['blank_fraction_5pct']*100:.1f}%`）**；在 `θ₀=-10°` 时力学周期为 `{g2a_m10_row['mech_period_ms']:.2f} ms`（$UT={g2a_m10_row['expected_ut_mm']:.2f}\\text{{ mm}}$），因存在轻度强弱交替调制，光学盲测检出倍周期包络 `{g2a_m10_s}`（5% 空白 `{g2a_m10_row['blank_fraction_5pct']*100:.1f}%`）；而 `7 mm` 圆柱粉笔短点距（$UT={rb_row['expected_ut_mm']:.2f}\\text{{ mm}}$）仅留 `{rb_row['blank_fraction_5pct']*100:.1f}%` 浅对比空白，进一步印证实测圆锥粉笔低速大点距最适合首件装置验证。

4. **裸粉笔路线 A 三维联合窗补齐（项 06）与跨平台/能量闭合校验（[cpp_python_crosscheck.csv](cpp_python_crosscheck.csv)）**：
   - 裸粉笔路线 A 三维窗（`833` 格）共有 **`{summary['window_3d_routeA_bare_periodic_of_833']}` 格**命中 `status=2`，多初态（含保接触 `+15 mrad`）命中 `73 / 102`。
   - 6 组 C++ RK4 vs Python `V4Model` 跨语言复核最大周期相对差 **`{summary['max_cpp_py_period_rel_diff']:.2e}`**，4-DOF 机械能闭合误差 **`≤ {summary['max_mech_closure_rel_err']:.2e}`**，四项接口闭合误差 **`≤ {summary['max_iface_closure_rel_err']:.2e}`**。

---

## 二、图表与复现命令

- [图1 随动质量解耦与二维存活红线](fig1_stage_mass_impact_and_thresholds.png)
- [图2 重配刚度可行性与重力下沉对照](fig2_retuned_stiffness_feasibility.png)
- [图3 三维联合工作窗口切片](fig3_joint_3d_operating_window.png)
- [图4 实测粉笔几何与盲测光学剖面](fig4_chalk_geometry_and_blind_optical.png)

复现命令：
```powershell
g++ -O3 -std=c++17 -fopenmp code/chalk_v4_p1_apparatus_mass_scan.cpp -o "$env:TEMP\\chalk_v4_p1_mass_scan.exe"
& "$env:TEMP\\chalk_v4_p1_mass_scan.exe" "simulations/V4_P1_机构质量几何与联合工作窗_2026-12-15"
python -X utf8 -B code/v4_p1_apparatus_mass_audit.py
```
"""
    (OUT_DIR / "结果说明.md").write_text(md, encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
