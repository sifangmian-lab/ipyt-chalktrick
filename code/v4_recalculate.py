"""Recompute all v3 simulation studies (1,074 cases + S8 + E2 + 200/480ms + audit) using v4."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict, replace
from itertools import product
import json
from pathlib import Path
import sys
import time

import numpy as np
import scipy
from scipy.signal import find_peaks

CODE_DIR = Path(__file__).resolve().parent
ROOT = CODE_DIR.parent
sys.path.insert(0, str(CODE_DIR))

from deposit_profile import total_deposit, trace_coordinate  # noqa: E402
from observation_model import camera_response, footprint_kernel, profile_to_pixel_mass, render_mass  # noqa: E402
from demo_observation_model import register_projection  # noqa: E402
from v3_recalculate import ANGLES, CONTACTS, E1, FRICTION, RATIO, cases as v3_cases, save_rows  # noqa: E402
from v3_speed_design import assess  # noqa: E402
from v4_model import InfeasiblePreload, V4Model, V4Parameters, integrate_v4, multi_point_spatial_profiles  # noqa: E402


DEFAULT_OUT = ROOT / "simulations" / "V4_全量重算v3对照_2026-12-05" / "full_batch"
BASE = V4Parameters()


def require(cond: bool, msg: str) -> None:
    if not cond:
        raise RuntimeError(msg)


def calculate_v4(
    study: str,
    case: str,
    changes: dict,
    *,
    keep_series: bool = False,
    method: str = "LSODA",
) -> tuple[dict, tuple | None]:
    changes = dict(changes)
    controls = dict(
        rtol=1e-8,
        max_step=20e-6,
        horizon=0.012,
        initial_omega=0.0,
        stop_at_velocity_zero=True,
    )
    for k in list(controls):
        if k in changes:
            controls[k] = changes.pop(k)
    p = replace(BASE, **changes)
    row = {"study": study, "case": case, **asdict(p), **controls}
    try:
        model = V4Model(p)
    except InfeasiblePreload:
        row["static_friction_ratio_required"] = None
        return row | {"end_reason": "infeasible_preload"}, None

    row["static_friction_ratio_required"] = abs(model.initial_s0)
    if p.tanh_speed_m_s is None and not p.steady_init:
        f0, tau0, modal0, _ = model.loads(model.initial, 0.0)
        require(
            np.linalg.norm(f0) < 1e-8 and abs(tau0) < 1e-9 and abs(modal0) < 1e-9,
            f"v4 static balance failed for {study}/{case}: |F|={np.linalg.norm(f0)}, tau={tau0}, modal={modal0}",
        )

    n_state = len(model.initial)
    atol = np.full(n_state, controls["rtol"] * 0.01)
    atol[3] = min(atol[3], 1e-11)
    atol[8:] = min(float(atol[8]), 1e-11)

    sol, end, events = integrate_v4(
        model,
        method=method,
        atol=atol,
        max_step=controls["max_step"],
        rtol=controls["rtol"],
        horizon=controls["horizon"],
        initial_omega=controls["initial_omega"],
        stop_at_velocity_zero=controls["stop_at_velocity_zero"],
    )

    t = np.linspace(0.0, sol.t[-1], max(4001, int(sol.t[-1] / 2e-6) + 1))
    ev_vals = [v for v in events.values() if v is not None]
    t = np.unique(np.r_[t, sol.t, ev_vals])
    state = sol.sol(t)
    obs = model.sample_all(t, state)
    lead = model.lead_idx

    centres, m1_dens, m2_dens, m1_tot, m2_tot = multi_point_spatial_profiles(t, obs, lead_idx=lead, nbins=200)
    edges_span = (centres[-1] - centres[0]) + (centres[1] - centres[0])
    width = edges_span / len(centres)
    space_m1 = float(np.sum(m1_dens) * width)
    space_m2 = float(np.sum(m2_dens) * width)

    coord_err = float(np.max(np.abs(obs["xi_lead"] - trace_coordinate(t, obs["lead_v_slip"]))))
    map_err = max(
        abs(space_m1 - m1_tot) / max(m1_tot, 1e-12),
        abs(space_m2 - m2_tot) / max(abs(m2_tot), 1e-12),
    )
    work_board = total_deposit(t, obs["board_power"])
    work_fric = total_deposit(t, obs["fric_power"])
    work_damp = total_deposit(t, obs["damp_power"])
    de_mech = float(obs["mech_e"][-1] - obs["mech_e"][0])
    e_scale = max(abs(work_board) + abs(work_fric) + abs(work_damp) + abs(de_mech), 1e-12)
    mech_energy_err = abs(de_mech - (work_board - work_fric - work_damp)) / e_scale

    require(map_err < 1e-8, f"Spatial integral failed for {study}/{case}: {map_err}")
    require(coord_err < 5e-6, f"Coordinate error for {study}/{case}: {coord_err}")

    first = events.get("first_velocity_zero")
    first_xi = None
    if first is not None:
        first_xi = float(obs["xi_lead"][min(np.searchsorted(t, first), len(t) - 1)])

    xi = obs["xi_lead"]
    normal = obs["normal_tot"]
    speed = obs["lead_v_slip"]
    m2_neg = total_deposit(t, np.maximum(-obs["m2_rate_tot"], 0.0))

    row.update(
        end_reason=end,
        end_time_s=float(t[-1]),
        first_stop_s=first,
        force_zero_s=events.get("normal_force_zero"),
        gap_opening_s=events.get("geometric_gap_opening"),
        first_stop_xi_m=first_xi,
        span_m=float(np.ptp(xi)),
        travel_m=total_deposit(t, np.abs(speed)),
        normal_min_n=float(normal.min()),
        normal_max_n=float(normal.max()),
        normal_end_n=float(normal[-1]),
        normal_initial_n=float(normal[0]),
        side_normal_max_n=float(obs["normal_side"].max()),
        relative_speed_min_m_s=float(speed.min()),
        relative_speed_final_m_s=float(speed[-1]),
        tip_height_max_m=float(obs["gap_min"].max()),
        bend_q_initial_m=float(state[3, 0]),
        bend_q_end_m=float(state[3, -1]),
        bend_q_range_m=float(np.ptp(state[3])),
        velocity_downcrossings=int(len(sol.t_events[0])),
        m1_integral_n_m=m1_tot,
        m2_residual_j=m2_tot,
        m2_negative_part_j=m2_neg,
        board_work_j=work_board,
        friction_work_j=work_fric,
        damping_loss_j=work_damp,
        mech_energy_change_j=de_mech,
        energy_balance_relative_error=mech_energy_err,
        spatial_balance_relative_error=map_err,
        coordinate_error_m=coord_err,
    )
    if end == "first_velocity_zero":
        for key, dens in (("m1", m1_dens), ("m2", m2_dens)):
            mid = float(dens[40:160].mean())
            row[f"{key}_last_5pct_to_middle"] = float(dens[-10:].mean() / mid) if mid > 0 else None

    series = (
        t, xi, normal, speed, obs["gap_min"], state[3], obs["normal_side"], centres, m1_dens, m2_dens
    ) if keep_series else None
    return row, series


def e2_span_um_v4(speed_mm_s: float, mu_s: float, fitted: np.ndarray) -> float:
    mu_k, log_vs = fitted
    row, _ = calculate_v4(
        "E2",
        "uncertainty",
        dict(
            board_speed_m_s=speed_mm_s / 1000.0,
            mu_s=mu_s,
            mu_k=mu_k,
            stribeck_speed_m_s=float(np.exp(log_vs)) / 1000.0,
            rtol=1e-10,
        ),
    )
    require(row["end_reason"] == "first_velocity_zero", "E2 span requires first_velocity_zero in v4.")
    return 1e6 * float(row["first_stop_xi_m"])


def run_s8_observations(outdir: Path, centres: np.ndarray, m1_density: np.ndarray, m2_density: np.ndarray) -> dict:
    prior = ROOT / "simulations" / "S8_有限足迹观测模型"
    obs_marks = {
        mark: np.loadtxt(prior / f"mark{mark}_comparison.csv", encoding="utf-8-sig", delimiter=",", skiprows=1, usecols=1)
        for mark in (44, 51)
    }
    footprints = {
        "point": footprint_kernel(0, 0),
        "upright": footprint_kernel(tilt_dx_dy=0),
        "tilted": footprint_kernel(),
    }
    rows, scores = [], []
    for source, density in (("M1", m1_density), ("M2", m2_density)):
        for span, (name, kernel) in product((2, 4, 8, 16), footprints.items()):
            grid, mass = profile_to_pixel_mass(centres, density, span)
            total = mass.sum()
            x, _, field = render_mass(mass / total, kernel, grid[0], 0.7)
            error = float(abs(field.sum() - 1.0))
            require(error < 1e-10, "S8 v4 footprint or optical blur lost deposit.")
            for mark, obs in obs_marks.items():
                fit = register_projection(x, field, obs)
                scores.append(
                    dict(
                        deposition=source,
                        span_px=span,
                        footprint=name,
                        mark=mark,
                        shift_px=fit["x_shift_px"],
                        gain=fit["gain"],
                        nrmse=fit["nrmse"],
                    )
                )
            for mode in ("linear", "saturating", "clipped"):
                gain = (3.0 if mode == "clipped" else 1.0) / field.max()
                projection = camera_response(field, gain=gain, mode=mode).sum(axis=0)
                rows.extend(
                    dict(
                        deposition=source,
                        span_px=span,
                        footprint=name,
                        camera=mode,
                        source_integral=total,
                        mass_balance_relative_error=error,
                        x_px=xx,
                        projected_intensity=yy,
                    )
                    for xx, yy in zip(x, projection)
                )
    save_rows(outdir / "footprints.csv", rows)
    save_rows(outdir / "photo_comparison.csv", scores)
    return {
        "scenarios": 72,
        "photo_comparisons": len(scores),
        "max_mass_balance_relative_error": max(r["mass_balance_relative_error"] for r in rows),
    }


def run_young_modulus_sweep(outdir: Path) -> list[dict]:
    """Supplementary S5 sweep quantifying Young's modulus E sensitivity (unique to v4)."""
    rows = []
    for tag, young, flex in (
        ("E_0p75GPa", 0.75e9, True),
        ("E_1p50GPa", 1.50e9, True),
        ("E_3p00GPa_nominal", 3.00e9, True),
        ("E_6p00GPa", 6.00e9, True),
        ("E_12p0GPa", 12.0e9, True),
        ("E_inf_rigid_beam", 3.00e9, False),
    ):
        row, _ = calculate_v4(
            "S5_young",
            tag,
            dict(young_pa=young, flexible=flex, rtol=1e-10, max_step=5e-6),
        )
        rows.append(row)
    save_rows(outdir / "s5_young_sweep.csv", rows)
    return rows


def run_long_horizon_studies(outdir: Path) -> dict:
    """Run 200 ms v4 legacy-support runs (vs V3_COMSOL_chalk) and 480 ms v4 apparatus periodic runs."""
    # 1. Legacy v3-parameter 200 ms run at U=0.50 m/s (+ 50 ms at 0.10, 1.00 m/s)
    legacy_summary = {}
    legacy_rows = []
    for tag, speed, horizon in (
        ("legacy_0p10_50ms", 0.10, 0.05),
        ("legacy_0p50_200ms", 0.50, 0.20),
        ("legacy_1p00_50ms", 1.00, 0.05),
    ):
        p = replace(BASE, board_speed_m_s=speed)
        model = V4Model(p)
        sol, _, _ = integrate_v4(
            model,
            max_step=10e-6,
            rtol=1e-8,
            horizon=horizon,
            stop_at_velocity_zero=False,
            stop_at_force_zero=False,
            stop_at_gap_opening=False,
        )
        t = np.linspace(0.0, horizon, int(round(horizon / 2e-5)) + 1)
        st = sol.sol(t)
        obs = model.sample_all(t, st)
        n_tot = obs["normal_tot"]
        n_side = obs["normal_side"]
        g_min = obs["gap_min"]
        v_lead = obs["lead_v_slip"]
        de_mech = float(obs["mech_e"][-1] - obs["mech_e"][0])
        wb = total_deposit(t, obs["board_power"])
        wf = total_deposit(t, obs["fric_power"])
        wd = total_deposit(t, obs["damp_power"])
        e_err = abs(de_mech - (wb - wf - wd)) / max(abs(wb) + abs(wf) + abs(wd) + abs(de_mech), 1e-12)

        # Detect unloading / opening / sidewall contact events
        unload_idx = np.flatnonzero((n_tot[:-1] > 1e-6) & (n_tot[1:] <= 1e-6))
        open_idx = np.flatnonzero((g_min[:-1] <= 0.0) & (g_min[1:] > 0.0))
        side_idx = np.flatnonzero((n_side[:-1] <= 1e-6) & (n_side[1:] > 1e-6))
        legacy_summary[tag] = {
            "speed_m_s": speed,
            "horizon_s": horizon,
            "normal_min_n": float(n_tot.min()),
            "normal_max_n": float(n_tot.max()),
            "side_normal_max_n": float(n_side.max()),
            "gap_max_mm": float(g_min.max() * 1e3),
            "theta_min_deg": float(np.degrees(st[2].min())),
            "theta_max_deg": float(np.degrees(st[2].max())),
            "bend_q_range_mm": float(np.ptp(st[3]) * 1e3),
            "first_unload_ms": float(t[unload_idx[0] + 1] * 1e3) if unload_idx.size else None,
            "first_opening_ms": float(t[open_idx[0] + 1] * 1e3) if open_idx.size else None,
            "first_sidewall_contact_ms": float(t[side_idx[0] + 1] * 1e3) if side_idx.size else None,
            "velocity_downcrossings": int(np.sum((v_lead[:-1] > 0.0) & (v_lead[1:] <= 0.0))),
            "mech_energy_rel_err": float(e_err),
        }
        stride = 2 if horizon > 0.1 else 1
        for k in range(0, len(t), stride):
            legacy_rows.append({
                "case": tag,
                "time_s": t[k],
                "xi_m": obs["xi_lead"][k],
                "normal_n": n_tot[k],
                "side_normal_n": n_side[k],
                "gap_min_m": g_min[k],
                "relative_speed_m_s": v_lead[k],
                "theta_deg": float(np.degrees(st[2, k])),
                "bend_q_m": st[3, k],
            })
    save_rows(outdir / "s9_long_horizon_v4_legacy.csv", legacy_rows)

    # 2. Upgraded v4 compliant-grip apparatus runs (480 ms nominal + low-speed + 200 ms locked E2)
    app_configs = {
        "apparatus_nominal": (
            V4Parameters(
                angle_deg=42.5, board_speed_m_s=0.50, preload_n=0.45,
                kx_n_m=150.0, ky_n_m=6000.0, kt_n_m_rad=0.18,
                cx_ns_m=0.03, cy_ns_m=0.15, ct_nms_rad=2.5e-5,
                kn_n_m=1.3e5, cn_ns_m=1.2, mu_s=0.68626, mu_k=0.51,
                stribeck_speed_m_s=0.01, slip_len_m=90e-6, young_pa=3.0e9, bend_zeta=0.04,
                activity_mode="rational", steady_init=True, theta_kick_rad=0.005,
            ),
            0.48,
        ),
        "apparatus_low_speed": (
            V4Parameters(
                angle_deg=-10.0, board_speed_m_s=0.14, preload_n=0.35,
                kx_n_m=220.0, ky_n_m=1200.0, kt_n_m_rad=0.055,
                cx_ns_m=0.08, cy_ns_m=0.055, ct_nms_rad=1.0e-5,
                kn_n_m=2.0e5, cn_ns_m=0.15, mu_s=0.68626, mu_k=0.51,
                stribeck_speed_m_s=0.03, slip_len_m=80e-6, young_pa=1.5e9, bend_zeta=0.02,
                activity_mode="rational", steady_init=True, theta_kick_rad=0.005,
            ),
            0.48,
        ),
        "apparatus_locked_E2": (
            V4Parameters(
                angle_deg=30.0, board_speed_m_s=0.05, preload_n=2.0,
                kx_n_m=300.0, ky_n_m=1.0e6, kt_n_m_rad=1000.0,
                cx_ns_m=0.5, cy_ns_m=2.0, ct_nms_rad=0.05,
                kn_n_m=1.3e5, cn_ns_m=1.2, mu_s=0.68626, mu_k=0.51,
                stribeck_speed_m_s=0.01, slip_len_m=90e-6, young_pa=3.0e9, bend_zeta=0.04,
                activity_mode="rational", steady_init=True, theta_kick_rad=0.002,
            ),
            0.20,
        ),
    }

    app_summary = {}
    app_trace_rows = []
    optical_rows = []
    for name, (vp, horizon) in app_configs.items():
        model = V4Model(vp)
        sol, _, _ = integrate_v4(
            model, max_step=8e-6, rtol=1e-7, horizon=horizon,
            stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
        )
        dt_out = 2.4e-5 if horizon > 0.3 else 4.0e-5
        t = np.arange(0.0, horizon + 1e-12, dt_out)
        st = sol.sol(t)
        obs = model.sample_all(t, st)
        if name == "apparatus_locked_E2":
            keep = t >= 0.05
            app_summary[name] = {
                "speed_m_s": vp.board_speed_m_s,
                "normal_mean_n": float(obs["normal_tot"][keep].mean()),
                "normal_min_n": float(obs["normal_tot"][keep].min()),
                "normal_max_n": float(obs["normal_tot"][keep].max()),
                "max_gap_um": float(obs["gap_min"][keep].max() * 1e6),
                "complete_flights": 0,
            }
        else:
            g = obs["gap_min"]
            up = np.flatnonzero((g[:-1] <= 0.0) & (g[1:] > 0.0))
            down = np.flatnonzero((g[:-1] > 0.0) & (g[1:] <= 0.0))
            lo_all = t[up] - g[up] * (t[up + 1] - t[up]) / (g[up + 1] - g[up])
            td_all = t[down] - g[down] * (t[down + 1] - t[down]) / (g[down + 1] - g[down])
            ends = np.searchsorted(td_all, lo_all)
            valid = (lo_all >= 0.35) & (ends < td_all.size)
            lo, td = lo_all[valid], td_all[ends[valid]]
            keep_fl = (td - lo) >= 80e-6
            lo, td = lo[keep_fl], td[keep_fl]
            periods = np.diff(lo)
            flights = td - lo
            keep = t >= 0.35
            de_m = float(obs["mech_e"][keep][-1] - obs["mech_e"][keep][0])
            wb = total_deposit(t[keep], obs["board_power"][keep])
            wf = total_deposit(t[keep], obs["fric_power"][keep])
            wd = total_deposit(t[keep], obs["damp_power"][keep])
            e_rel = abs(de_m - (wb - wf - wd)) / max(abs(wb) + abs(wf) + abs(wd) + abs(de_m), 1e-12)

            # Powder reservoir + finite-footprint 2D trace (matching analyze_v4_apparatus.py)
            from tools.analyze_v4_apparatus import powder_transfer, BIN_M, FOOTPRINT  # noqa: E402
            pen = np.maximum(-obs["gaps"], 0.0)
            act = pen / (pen + 2e-6)
            wear = obs["m1_rates"].T
            pos = obs["board_x"].T
            powder, pstats = powder_transfer(np.diff(t), 0.5 * (wear[:-1] + wear[1:]), 0.5 * (act.T[:-1] + act.T[1:]))
            mpos = 0.5 * (pos[:-1] + pos[1:])
            mask_p = powder > 0.0
            start_x = np.floor(mpos[mask_p].min() / BIN_M) * BIN_M
            stop_x = np.ceil(mpos[mask_p].max() / BIN_M) * BIN_M
            edges = start_x + BIN_M * np.arange(int(round((stop_x - start_x) / BIN_M)) + 2)
            weights, _ = np.histogram(mpos[mask_p], edges, weights=powder[mask_p])
            half_y, sig_x, tilt, blur = FOOTPRINT
            kern = footprint_kernel(half_y / BIN_M, sig_x / BIN_M, tilt)
            x_px, _, field = render_mass(weights, kern, source_x0=(edges[0] + BIN_M / 2) / BIN_M, psf_sigma_px=blur / BIN_M)
            refl = camera_response(field, gain=0.8 / field.max(), mode="saturating")
            x_m = x_px * BIN_M
            x_lo = float(np.interp(lo[1], t, obs["board_x"][0]))
            x_hi = float(np.interp(td[-2], t, obs["board_x"][0]))
            sel = (x_m >= x_lo) & (x_m <= x_hi)
            prof = refl.mean(axis=0)[sel]
            xs = x_m[sel]
            p_med = float(np.median(periods))
            peaks, _ = find_peaks(prof, distance=max(5, int(round(0.55 * vp.board_speed_m_s * p_med / BIN_M))), prominence=0.15 * prof.max())
            pitch_opt = float(np.median(np.diff(xs[peaks])))
            below = prof < 0.05 * np.median(prof[peaks])
            blank_opt = float(np.median([int(np.sum(below[a:b])) * BIN_M for a, b in zip(peaks[:-1], peaks[1:])]))

            app_summary[name] = {
                "speed_m_s": vp.board_speed_m_s,
                "complete_flights": int(lo.size),
                "period_ms": p_med * 1e3,
                "period_cv": float(np.std(periods) / np.mean(periods)),
                "flight_ms": float(np.median(flights)) * 1e3,
                "contact_pulse_ms": float((p_med - np.median(flights)) * 1e3),
                "peak_gap_mm": float(g[keep].max() * 1e3),
                "peak_force_n": float(obs["normal_tot"][keep].max()),
                "optical_pitch_mm": pitch_opt * 1e3,
                "optical_blank_5pct_mm": blank_opt * 1e3,
                "mech_energy_rel_err": float(e_rel),
                "powder_transfer_fraction": pstats["transfer_fraction"],
            }
            if name == "apparatus_nominal":
                # Save 1D intensity profile for figure plotting
                for xm_v, iv in zip(xs - xs[0], prof / np.median(prof[peaks])):
                    optical_rows.append({"board_mm": xm_v * 1e3, "norm_intensity": iv})

        # Save window sample of time trace
        sel_t = (t >= 0.35) & (t <= 0.38) if name != "apparatus_locked_E2" else (t <= 0.20)
        for idx_t in np.flatnonzero(sel_t)[::2]:
            app_trace_rows.append({
                "case": name,
                "time_s": t[idx_t],
                "gap_min_m": obs["gap_min"][idx_t],
                "normal_n": obs["normal_tot"][idx_t],
                "bend_q_m": st[3, idx_t],
            })

    save_rows(outdir / "s9_480ms_v4_apparatus.csv", app_trace_rows)
    if optical_rows:
        save_rows(outdir / "s9_480ms_optical_nominal.csv", optical_rows)

    res = {"legacy_v4": legacy_summary, "apparatus_v4": app_summary}
    (outdir / "long_horizon_summary.json").write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return res


def cross_integrator_audit(outdir: Path, batch_rows: list[dict]) -> dict:
    """Compare LSODA batch against independent DOP853 (rtol=1e-10, max_step=5 us) on 13 representative cases."""
    audit_cases = [
        ("S0_nominal", "S0", "nominal", {}),
        ("S1_unload_kn1e5_N1_w6", "S1", "fixed_preload", dict(kn_n_m=1e5, preload_n=1.0, initial_omega=6.0)),
        ("S1_fixed_pen_kn1e6_w3", "S1", "fixed_penetration", dict(kn_n_m=1e6, preload_n=200.0, initial_omega=3.0)),
        ("S2_tanh_unload_eps1", "S2", "tanh", dict(kn_n_m=2e4, tanh_speed_m_s=1.0, mu_k=0.35)),
        ("S4_B", "S4", "B", dict(kx_n_m=1000.0, ky_n_m=1e5)),
        ("S4_C_slow", "S4", "C", dict(board_speed_m_s=0.1)),
        ("S5b_stiff_2e6", "S5b", "penalty", dict(kn_n_m=2e6, rtol=1e-10, max_step=1e-6)),
        ("S5b_rigid_surface", "S5b", "rigid", dict(rigid=True, rtol=1e-10)),
        ("S6b_stiff_35_080", "S6b", "stiff", dict(kn_n_m=2e6, angle_deg=35.0, mu_s=0.80, mu_k=0.80 / RATIO)),
        ("S6b_soft_20_040", "S6b", "soft", dict(kn_n_m=2e4, angle_deg=20.0, mu_s=0.40, mu_k=0.40 / RATIO)),
        ("S7_viscous", "S7", "viscous", dict(sigma1_ns_m=30.0, sigma2_ns_m=5.0)),
        ("E1_center_10mms", "E1", "center", dict(mu_s=E1["center"], board_speed_m_s=0.01)),
        ("S9_050_50ms", "S9", "continuous_contact", dict(board_speed_m_s=0.5, horizon=0.05, stop_at_velocity_zero=False)),
    ]
    checks = []
    for tag, study, case, ch in audit_cases:
        row_lsoda, _ = calculate_v4(study, case, ch, method="LSODA")
        ch_dop = dict(ch)
        ch_dop.update(rtol=1e-10, max_step=5e-6)
        row_dop, _ = calculate_v4(study, case, ch_dop, method="DOP853")
        require(row_lsoda["end_reason"] != "infeasible_preload" and row_dop["end_reason"] != "infeasible_preload",
                f"Audit case {tag} infeasible.")
        t_rel = abs(row_lsoda["end_time_s"] - row_dop["end_time_s"]) / max(row_dop["end_time_s"], 1e-12)
        sp_rel = abs(row_lsoda["span_m"] - row_dop["span_m"]) / max(row_dop["span_m"], 1e-12)
        n_abs = abs(row_lsoda["normal_end_n"] - row_dop["normal_end_n"])
        checks.append({
            "tag": tag,
            "same_end_reason": row_lsoda["end_reason"] == row_dop["end_reason"],
            "end_reason": row_dop["end_reason"],
            "time_rel_diff": float(t_rel),
            "span_rel_diff": float(sp_rel),
            "normal_end_abs_diff_n": float(n_abs),
            "mech_energy_rel_err_dop": float(row_dop["energy_balance_relative_error"]),
        })
    summary = {
        "cases_checked": len(checks),
        "end_reason_matches": sum(1 for c in checks if c["same_end_reason"]),
        "max_time_rel_diff": max(c["time_rel_diff"] for c in checks),
        "max_span_rel_diff": max(c["span_rel_diff"] for c in checks),
        "max_normal_end_abs_diff_n": max(c["normal_end_abs_diff_n"] for c in checks),
        "max_mech_energy_rel_err": max(c["mech_energy_rel_err_dop"] for c in checks),
        "details": checks,
    }
    (outdir / "audit_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def compare_with_v3(rows_v4: list[dict], outdir: Path) -> dict:
    """Compute exact study-level and case-level comparison against v3 1,074 cases."""
    import csv as _csv
    v3_csv = ROOT / "simulations" / "V3_全量复核_2026-12-01" / "full_batch" / "cases.csv"
    with v3_csv.open("r", encoding="utf-8", newline="") as f:
        rows_v3 = list(_csv.DictReader(f))

    # Exclude S0 tight row only if matching pairs (both have 1074 exact cases)
    require(len(rows_v3) == len(rows_v4), f"Row count mismatch: v3={len(rows_v3)}, v4={len(rows_v4)}")
    by_study = {}
    paired_first_stop = []
    outcome_transitions = Counter()

    for r3, r4 in zip(rows_v3, rows_v4):
        st = r4["study"]
        e3 = r3["end_reason"]
        e4 = r4["end_reason"]
        outcome_transitions[f"{e3} -> {e4}"] += 1
        bucket = by_study.setdefault(st, {"total": 0, "v3_outcomes": Counter(), "v4_outcomes": Counter(), "both_first_stop": 0, "span_ratio_sum": 0.0})
        bucket["total"] += 1
        bucket["v3_outcomes"][e3] += 1
        bucket["v4_outcomes"][e4] += 1
        if e3 == "first_velocity_zero" and e4 == "first_velocity_zero":
            s3 = float(r3["span_m"])
            s4 = float(r4["span_m"])
            if s3 > 0:
                bucket["both_first_stop"] += 1
                bucket["span_ratio_sum"] += s4 / s3
                paired_first_stop.append((st, r4["case"], s4 / s3, float(r4["end_time_s"]) / float(r3["end_time_s"])))

    study_summary = {}
    for st, b in by_study.items():
        study_summary[st] = {
            "total": b["total"],
            "v3_outcomes": dict(b["v3_outcomes"]),
            "v4_outcomes": dict(b["v4_outcomes"]),
            "both_first_stop": b["both_first_stop"],
            "mean_v4_over_v3_span_ratio": (b["span_ratio_sum"] / b["both_first_stop"]) if b["both_first_stop"] else None,
        }
    ratios = [x[2] for x in paired_first_stop]
    t_ratios = [x[3] for x in paired_first_stop]
    comp = {
        "total_cases": len(rows_v4),
        "outcome_transitions": dict(outcome_transitions),
        "paired_both_first_stop_count": len(paired_first_stop),
        "v4_over_v3_span_ratio_median": float(np.median(ratios)) if ratios else None,
        "v4_over_v3_span_ratio_min": float(np.min(ratios)) if ratios else None,
        "v4_over_v3_span_ratio_max": float(np.max(ratios)) if ratios else None,
        "v4_over_v3_time_ratio_median": float(np.median(t_ratios)) if t_ratios else None,
        "by_study": study_summary,
    }
    (outdir / "v4_vs_v3_comparison.json").write_text(json.dumps(comp, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return comp


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    outdir = args.outdir
    outdir.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    rows, post_stop, traces, profiles = [], [], [], []
    studies = list(v3_cases())
    last = None
    baseline = None
    for study, case, changes in studies:
        if study != last:
            print(f"[v4 batch] Computing {study} ...", flush=True)
            last = study
        row, trace = calculate_v4(study, case, changes, keep_series=(study in ("S0", "S4", "S7", "E1", "S9")))
        rows.append(row)
        if study == "S0":
            baseline = trace
        if study in ("S4", "S7", "E1"):
            speed = row["board_speed_m_s"]
            centres, m1_d, m2_d = trace[-3:]
            profiles.extend(
                dict(study=study, case=case, board_speed_m_s=speed, xi_m=x, m1_density_n=m1, m2_density_j_m=m2)
                for x, m1, m2 in zip(centres, m1_d, m2_d)
            )
        if study == "S9":
            speed = row["board_speed_m_s"]
            post_stop.append((speed, trace))
            t_arr, xi, normal, velocity, gap_min, bend_q, side_n, *_ = trace
            samples = np.unique(
                np.r_[
                    np.linspace(0, len(t_arr) - 1, 1201, dtype=int),
                    np.searchsorted(t_arr, row["first_stop_s"]) if row["first_stop_s"] is not None else 0,
                ]
            )
            traces.extend(
                dict(
                    board_speed_m_s=speed,
                    time_s=a,
                    xi_m=b,
                    normal_n=c,
                    relative_speed_m_s=d,
                    gap_min_m=e,
                    bend_q_m=fq,
                    side_normal_n=sn,
                )
                for a, b, c, d, e, fq, sn in zip(
                    t_arr[samples], xi[samples], normal[samples], velocity[samples],
                    gap_min[samples], bend_q[samples], side_n[samples]
                )
            )

    # Tight convergence check on S0 nominal
    ref_row = rows[0]
    tight_row, _ = calculate_v4("S0", "tight", dict(rtol=1e-10, max_step=5e-6))
    for field in ("end_time_s", "span_m", "normal_end_n", "m1_integral_n_m", "m2_residual_j"):
        require(abs(ref_row[field] / tight_row[field] - 1.0) < 1e-4, f"v4 nominal convergence failed: {field}")
    rows.append(tight_row)

    save_rows(outdir / "cases.csv", rows)
    save_rows(outdir / "post_stop.csv", traces)
    save_rows(outdir / "profiles.csv", profiles)

    print("[v4 batch] Running S8 finite-footprint observations ...", flush=True)
    s8_stats = run_s8_observations(outdir, *baseline[-3:])

    print("[v4 batch] Running E2 sweep identifiability & uncertainty ...", flush=True)
    assess(outdir, E1, BASE.mu_k, e2_span_um_v4, save_rows)

    print("[v4 batch] Running Young's modulus sweep, long-horizon 200/480 ms, & cross-integrator audit ...", flush=True)
    run_young_modulus_sweep(outdir)
    long_sum = run_long_horizon_studies(outdir)
    audit_sum = cross_integrator_audit(outdir, rows)
    comp_sum = compare_with_v3(rows, outdir)

    valid = [r for r in rows if r["end_reason"] != "infeasible_preload"]
    summary = {
        "cases": len(rows),
        "elapsed_s": time.perf_counter() - t0,
        "by_study": {
            st: dict(Counter(r["end_reason"] for r in rows if r["study"] == st))
            for st in dict.fromkeys(r["study"] for r in rows)
        },
        "by_outcome": dict(Counter(r["end_reason"] for r in rows)),
        "max_coordinate_error_m": max(r["coordinate_error_m"] for r in valid),
        "max_spatial_balance_relative_error": max(r["spatial_balance_relative_error"] for r in valid),
        "max_mech_energy_balance_relative_error": max(r["energy_balance_relative_error"] for r in valid),
        "footprints": s8_stats,
        "long_horizon": long_sum,
        "audit": {k: v for k, v in audit_sum.items() if k != "details"},
        "v4_vs_v3": {k: v for k, v in comp_sum.items() if k != "by_study"},
        "environment": {"numpy": np.__version__, "scipy": scipy.__version__},
    }
    (outdir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
