"""Run the v4 S0 single-mark benchmark and 5-stage v3->v4 physical ablation."""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict
import json
from pathlib import Path
import sys

import numpy as np
from scipy.integrate import cumulative_trapezoid

CODE_DIR = Path(__file__).resolve().parent
ROOT = CODE_DIR.parent
sys.path.insert(0, str(CODE_DIR))

from deposit_profile import total_deposit, trace_coordinate  # noqa: E402
from v3_single_mark import Benchmark as V3Benchmark, Parameters as V3Parameters, analyze as v3_analyze, integrate as v3_integrate  # noqa: E402
from v4_model import V4Model, V4Parameters, integrate_v4, multi_point_spatial_profiles  # noqa: E402


DEFAULT_OUT = ROOT / "simulations" / "V4_全量重算v3对照_2026-12-05" / "single_mark"


def require(cond: bool, msg: str) -> None:
    if not cond:
        raise RuntimeError(msg)


def write_table(path: Path, columns: dict[str, list | np.ndarray]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = list(columns)
    rows = zip(*(columns[k] for k in keys))
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(keys)
        w.writerows(rows)


def analyze_v4_trace(model: V4Model, sol, end: str, event_times: dict) -> tuple[dict, dict, dict]:
    p = model.p
    t = np.linspace(0.0, sol.t[-1], max(4001, int(sol.t[-1] / 1e-6) + 1))
    t = np.unique(np.r_[t, sol.t])
    state = sol.sol(t)
    obs = model.sample_all(t, state)
    lead = model.lead_idx

    centres, m1_dens, m2_dens, m1_tot, m2_tot = multi_point_spatial_profiles(t, obs, lead_idx=lead, nbins=200)
    widths = np.diff(np.linspace(centres[0] - 0.5 * (centres[1] - centres[0]),
                                 centres[-1] + 0.5 * (centres[1] - centres[0]), len(centres) + 1))
    space_m1 = float(np.sum(m1_dens * widths))
    space_m2 = float(np.sum(m2_dens * widths))

    work_board = total_deposit(t, obs["board_power"])
    work_fric = total_deposit(t, obs["fric_power"])
    work_damp = total_deposit(t, obs["damp_power"])
    de_mech = float(obs["mech_e"][-1] - obs["mech_e"][0])
    e_scale = max(abs(work_board) + abs(work_fric) + abs(work_damp) + abs(de_mech), 1e-12)
    mech_energy_rel_err = abs(de_mech - (work_board - work_fric - work_damp)) / e_scale

    # Interface dissipation check (exact for dry LuGre / tanh)
    m2_int_err = abs(m2_tot - (work_fric - (obs["bristle_energy"][-1] - obs["bristle_energy"][0]))) / max(abs(work_fric), 1e-12)
    coord_err = float(np.max(np.abs(obs["xi_lead"] - trace_coordinate(t, obs["lead_v_slip"]))))
    map_err = max(
        abs(space_m1 - m1_tot) / max(m1_tot, 1e-12),
        abs(space_m2 - m2_tot) / max(abs(m2_tot), 1e-12),
    )

    m1_tail_ratio = float(m1_dens[-10:].mean() / m1_dens[40:160].mean()) if m1_dens[40:160].mean() > 0 else float("nan")
    m2_tail_ratio = float(m2_dens[-10:].mean() / m2_dens[40:160].mean()) if m2_dens[40:160].mean() > 0 else float("nan")

    # Resample uniformly to 4001 rows for trajectory.csv
    t_out = np.linspace(0.0, sol.t[-1], 4001)
    st_out = sol.sol(t_out)
    obs_out = model.sample_all(t_out, st_out)
    trace = {
        "time_s": t_out,
        "xi_m": obs_out["xi_lead"],
        "x_c_m": st_out[0],
        "y_c_m": st_out[1],
        "theta_deg": np.degrees(st_out[2]),
        "bend_q_m": st_out[3],
        "gap_min_m": obs_out["gap_min"],
        "relative_speed_m_s": obs_out["lead_v_slip"],
        "normal_n": obs_out["normal_tot"],
        "normal_side_n": obs_out["normal_side"],
        "tangential_force_n": -obs_out["resistance_tot"],
        "lead_bristle_state": st_out[8 + lead],
        "m1_rate_n_m_s": obs_out["m1_rate_tot"],
        "m2_rate_w": obs_out["m2_rate_tot"],
        "mech_e_j": obs_out["mech_e"],
    }
    edges = np.linspace(centres[0] - 0.5 * (centres[1] - centres[0]),
                        centres[-1] + 0.5 * (centres[1] - centres[0]), len(centres) + 1)
    profile = {
        "xi_left_m": edges[:-1],
        "xi_right_m": edges[1:],
        "xi_m": centres,
        "m1_density_n": m1_dens,
        "m2_density_j_m": m2_dens,
    }
    summary = {
        "end_reason": end,
        "events_s": event_times,
        "end_time_s": float(t[-1]),
        "span_m": float(np.ptp(obs["xi_lead"])),
        "first_stop_xi_m": float(obs["xi_lead"][-1]) if end == "first_velocity_zero" else None,
        "normal_min_n": float(obs["normal_tot"].min()),
        "normal_max_n": float(obs["normal_tot"].max()),
        "normal_at_end_n": float(obs["normal_tot"][-1]),
        "side_normal_max_n": float(obs["normal_side"].max()),
        "gap_min_at_end_m": float(obs["gap_min"][-1]),
        "gap_max_m": float(obs["gap_min"].max()),
        "bend_q_initial_m": float(state[3, 0]),
        "bend_q_at_end_m": float(state[3, -1]),
        "bend_q_range_m": float(np.ptp(state[3])),
        "relative_speed_at_end_m_s": float(obs["lead_v_slip"][-1]),
        "coordinate_error_m": coord_err,
        "m1_integral_n_m": m1_tot,
        "m2_dissipation_j": m2_tot,
        "m1_last_5pct_to_middle": m1_tail_ratio,
        "m2_last_5pct_to_middle": m2_tail_ratio,
        "board_work_j": work_board,
        "friction_work_j": work_fric,
        "damping_loss_j": work_damp,
        "mech_energy_change_j": de_mech,
        "mech_energy_balance_relative_error": mech_energy_rel_err,
        "spatial_mapping_relative_error": map_err,
    }
    return summary, trace, profile


def run_ablation() -> list[dict]:
    """Run 5-stage physical ablation isolating each v3 -> v4 model difference."""
    rows = []

    # Stage 0: Pure v3 baseline
    p3 = V3Parameters()
    m3 = V3Benchmark(p3)
    sol3, end3, ev3 = v3_integrate(m3, max_step=5e-6)
    sum3, _, prof3 = v3_analyze(m3, sol3, end3, ev3)
    m1_r3 = float(prof3["m1_density_n"][-10:].mean() / prof3["m1_density_n"][40:160].mean())
    m2_r3 = float(prof3["m2_density_j_m"][-10:].mean() / prof3["m2_density_j_m"][40:160].mean())
    rows.append({
        "stage": "0_v3_pure",
        "description": "v3 基线（刚体无弯曲+尖端R=0+维度鬃毛z）",
        "end_reason": end3,
        "end_time_ms": sum3["end_time_s"] * 1e3,
        "span_mm": sum3["span_m"] * 1e3,
        "normal_end_n": sum3["normal_at_end_n"],
        "bend_q_end_mm": 0.0,
        "m1_integral_mj": sum3["m1_integral_n_m"] * 1e3,
        "m2_dissipation_mj": sum3["m2_dissipation_j"] * 1e3,
        "m1_tail_ratio": m1_r3,
        "m2_tail_ratio": m2_r3,
    })

    # Stages 1..3c in V4Model
    ablation_configs = [
        ("1_v4_finiteR_rigidRod_dimZ", "仅加有限半径 R=3.5 mm 与 8 接触点（刚杆+维度z）",
         V4Parameters(flexible=False, finite_radius=True, normalized_bristle=False)),
        ("2_v4_finiteR_rigidRod_normS", "再改用归一化无量纲刷毛 s_i（l_b=40 um, 刚杆）",
         V4Parameters(flexible=False, finite_radius=True, normalized_bristle=True)),
        ("3_v4_full_nominal_lb40", "完整 v4 方程（+Euler-Bernoulli 弯曲 E=3.0 GPa, l_b=40 um）",
         V4Parameters(flexible=True, finite_radius=True, normalized_bristle=True)),
        ("3b_v4_full_nominal_lb90", "完整 v4 方程改用装置扫描刷毛尺度 l_b=90 um",
         V4Parameters(flexible=True, finite_radius=True, normalized_bristle=True, slip_len_m=90e-6)),
    ]
    for tag, desc, vp in ablation_configs:
        m = V4Model(vp)
        sol, end, ev = integrate_v4(m, max_step=5e-6, rtol=1e-10, horizon=0.020)
        s, _, _ = analyze_v4_trace(m, sol, end, ev)
        rows.append({
            "stage": tag,
            "description": desc,
            "end_reason": end,
            "end_time_ms": s["end_time_s"] * 1e3,
            "span_mm": s["span_m"] * 1e3,
            "normal_end_n": s["normal_at_end_n"],
            "bend_q_end_mm": s["bend_q_at_end_m"] * 1e3,
            "m1_integral_mj": s["m1_integral_n_m"] * 1e3,
            "m2_dissipation_mj": s["m2_dissipation_j"] * 1e3,
            "m1_tail_ratio": s["m1_last_5pct_to_middle"],
            "m2_tail_ratio": s["m2_last_5pct_to_middle"],
        })

    # Stage 4: v4 upgraded compliant-grip nominal (0.48 s multi-cycle periodic dashes)
    vp_app = V4Parameters(
        angle_deg=42.5,
        board_speed_m_s=0.50,
        preload_n=0.45,
        kx_n_m=150.0,
        ky_n_m=6000.0,
        kt_n_m_rad=0.18,
        cx_ns_m=0.03,
        cy_ns_m=0.15,
        ct_nms_rad=2.5e-5,
        kn_n_m=1.3e5,
        cn_ns_m=1.2,
        mu_s=0.68626,
        mu_k=0.51,
        stribeck_speed_m_s=0.01,
        slip_len_m=90e-6,
        young_pa=3.0e9,
        bend_zeta=0.04,
        activity_mode="rational",
        steady_init=True,
        theta_kick_rad=0.005,
    )
    m_app = V4Model(vp_app)
    sol_app, end_app, ev_app = integrate_v4(
        m_app, max_step=8e-6, rtol=1e-7, horizon=0.48,
        stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
    )
    t_eval = np.arange(0.0, 0.48 + 1e-9, 2.4e-5)
    obs_app = m_app.sample_all(t_eval, sol_app.sol(t_eval))
    g = obs_app["gap_min"]
    up = np.flatnonzero((g[:-1] <= 0.0) & (g[1:] > 0.0))
    down = np.flatnonzero((g[:-1] > 0.0) & (g[1:] <= 0.0))
    liftoffs = t_eval[up] - g[up] * (t_eval[up + 1] - t_eval[up]) / (g[up + 1] - g[up])
    touchdowns = t_eval[down] - g[down] * (t_eval[down + 1] - t_eval[down]) / (g[down + 1] - g[down])
    ends = np.searchsorted(touchdowns, liftoffs)
    valid = (liftoffs >= 0.35) & (ends < touchdowns.size)
    lo, td = liftoffs[valid], touchdowns[ends[valid]]
    keep = (td - lo) >= 80e-6
    lo, td = lo[keep], td[keep]
    period_ms = float(np.median(np.diff(lo)) * 1e3)
    rows.append({
        "stage": "4_v4_apparatus_periodic",
        "description": "v4 改进柔度夹持稳态周期跳跃（ky=6000, kt=0.18, N0=0.45 N, 42.5°）",
        "end_reason": "periodic_limit_cycle",
        "end_time_ms": period_ms,
        "span_mm": float(0.50 * period_ms),
        "normal_end_n": float(obs_app["normal_tot"][t_eval >= 0.35].max()),
        "bend_q_end_mm": float(np.ptp(sol_app.sol(t_eval)[3, t_eval >= 0.35]) * 1e3),
        "m1_integral_mj": float(np.trapezoid(obs_app["m1_rate_tot"][t_eval >= 0.35], t_eval[t_eval >= 0.35]) * 1e3),
        "m2_dissipation_mj": float(np.trapezoid(obs_app["m2_rate_tot"][t_eval >= 0.35], t_eval[t_eval >= 0.35]) * 1e3),
        "m1_tail_ratio": float("nan"),
        "m2_tail_ratio": float("nan"),
    })
    return rows


def run(outdir: Path = DEFAULT_OUT) -> dict:
    p = V4Parameters()
    model = V4Model(p)
    f0, tau0, modal0, sdot0 = model.loads(model.initial, 0.0)
    require(
        np.max(np.abs(f0)) < 1e-10
        and abs(tau0) < 1e-11
        and abs(modal0) < 1e-11
        and np.max(np.abs(sdot0)) < 1e-12,
        f"v4 static balance failed: F={f0}, tau={tau0}, modal={modal0}, sdot={sdot0}",
    )

    convergence = []
    summary = trace = profile = None
    for max_step in (20e-6, 10e-6, 5e-6):
        sol, end, events = integrate_v4(model, max_step=max_step, rtol=1e-10, method="DOP853")
        summary, trace, profile = analyze_v4_trace(model, sol, end, events)
        require(
            end == "first_velocity_zero"
            and summary["normal_min_n"] > 0.0
            and summary["gap_max_m"] < 0.0
            and abs(summary["relative_speed_at_end_m_s"]) < 1e-8,
            f"Unexpected v4 S0 result at max_step={max_step:g}: {summary}",
        )
        convergence.append({
            "method": "DOP853",
            "max_step_s": max_step,
            "rtol": 1e-10,
            "atol": 1e-12,
            "end_time_s": summary["end_time_s"],
            "span_m": summary["span_m"],
            "normal_at_end_n": summary["normal_at_end_n"],
            "m2_dissipation_j": summary["m2_dissipation_j"],
            "bend_q_at_end_m": summary["bend_q_at_end_m"],
        })

    for key in ("end_time_s", "span_m", "normal_at_end_n", "m2_dissipation_j"):
        ref_val = convergence[-1][key]
        worst_rel = max(abs(item[key] / ref_val - 1.0) for item in convergence)
        require(worst_rel < 1e-4, f"v4 S0 step convergence failed for {key}: {worst_rel:g}")
    require(summary["coordinate_error_m"] < 1e-9, "Coordinate check failed.")
    require(summary["mech_energy_balance_relative_error"] < 1e-6, "4-DOF mechanical energy balance failed.")
    require(summary["spatial_mapping_relative_error"] < 1e-10, "Spatial mapping failed.")

    ablation_rows = run_ablation()

    v3_summary = json.loads((ROOT / "simulations" / "V3_单痕基准_2026-11-17" / "summary.json").read_text(encoding="utf-8"))
    report = {
        "parameters": asdict(p),
        "mass_kg": model.mass,
        "inertia_kg_m2": model.inertia,
        "mode_mass_kg": model.mode_mass,
        "bending_stiffness_kb_n_m": model.kb,
        "bending_damping_cb_ns_m": model.cb,
        "slip_len_m": model.slip_len,
        "lead_contact_index": model.lead_idx,
        "initial_state": model.initial.tolist(),
        "spring_anchor_m_rad": (model.support0 + model.spring_preload / np.where(model.stiffness > 0, model.stiffness, 1.0)).tolist(),
        "initial_spring_force_n": model.spring_preload.tolist(),
        "initial_net_force_n": f0.tolist(),
        "initial_net_torque_n_m": float(tau0),
        "initial_net_modal_force_n": float(modal0),
        "initial_s_dot_max": float(np.max(np.abs(sdot0))),
        "result": summary,
        "convergence": convergence,
        "v3_reference_result": v3_summary["result"],
        "v4_vs_v3_delta": {
            "end_time_rel_pct": (summary["end_time_s"] / v3_summary["result"]["end_time_s"] - 1.0) * 100.0,
            "span_rel_pct": (summary["span_m"] / v3_summary["result"]["span_m"] - 1.0) * 100.0,
            "normal_end_rel_pct": (summary["normal_at_end_n"] / v3_summary["result"]["normal_at_end_n"] - 1.0) * 100.0,
            "m1_rel_pct": (summary["m1_integral_n_m"] / v3_summary["result"]["m1_integral_n_m"] - 1.0) * 100.0,
            "m2_rel_pct": (summary["m2_dissipation_j"] / v3_summary["result"]["m2_dissipation_j"] - 1.0) * 100.0,
        },
        "ablation": ablation_rows,
    }

    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_table(outdir / "trajectory.csv", trace)
    write_table(outdir / "profile.csv", profile)
    ab_cols = {k: [r[k] for r in ablation_rows] for k in ablation_rows[0]}
    write_table(outdir / "ablation.csv", ab_cols)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    report = run(args.outdir)
    r = report["result"]
    d = report["v4_vs_v3_delta"]
    print("=== v4 S0 Single-Mark Benchmark ===")
    print(f"End: {r['end_reason']} at {r['end_time_s']*1e3:.4f} ms ({d['end_time_rel_pct']:+.2f}% vs v3)")
    print(f"Span: {r['span_m']*1e3:.4f} mm ({d['span_rel_pct']:+.2f}% vs v3)")
    print(f"Normal end: {r['normal_at_end_n']:.4f} N ({d['normal_end_rel_pct']:+.2f}% vs v3)")
    print(f"Bend q: {r['bend_q_initial_m']*1e3:.4f} -> {r['bend_q_at_end_m']*1e3:.4f} mm")
    print(f"4-DOF mech energy rel err: {r['mech_energy_balance_relative_error']:.3e}")
    print("\n=== 5-Stage Ablation ===")
    for row in report["ablation"]:
        print(f"{row['stage']:28s} | t={row['end_time_ms']:7.3f} ms | span={row['span_mm']:6.3f} mm | N_end={row['normal_end_n']:6.3f} N | q_end={row['bend_q_end_mm']:+.3f} mm")


if __name__ == "__main__":
    main()
