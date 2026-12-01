"""Independent audit of v3 full recalculation: baseline diff, Euler-Lagrange,
global 3-DOF energy balance, cross-integrator check, and report-number verification.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code"))

from v3_single_mark import Benchmark, Parameters, integrate  # noqa: E402
from v3_recalculate import BASE, E1, RATIO, calculate  # noqa: E402


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def compare_csv(old_path: Path, new_path: Path) -> dict:
    with old_path.open("r", encoding="utf-8", newline="") as f1, \
         new_path.open("r", encoding="utf-8", newline="") as f2:
        r1 = list(csv.reader(f1))
        r2 = list(csv.reader(f2))
    same_shape = (len(r1) == len(r2)) and (len(r1[0]) == len(r2[0]) if r1 else True)
    same_header = (r1[0] == r2[0]) if (r1 and r2) else False
    max_abs = 0.0
    max_rel = 0.0
    text_mismatches = 0
    if same_shape:
        for row1, row2 in zip(r1[1:], r2[1:]):
            for c1, c2 in zip(row1, row2):
                if c1 == c2:
                    continue
                try:
                    v1, v2 = float(c1), float(c2)
                    d = abs(v1 - v2)
                    max_abs = max(max_abs, d)
                    denom = max(abs(v1), abs(v2), 1e-30)
                    max_rel = max(max_rel, d / denom)
                except ValueError:
                    text_mismatches += 1
    return {
        "file": old_path.name,
        "rows_old": len(r1) - 1,
        "rows_new": len(r2) - 1,
        "same_header": same_header,
        "byte_identical": sha256(old_path) == sha256(new_path),
        "max_abs_diff": max_abs,
        "max_rel_diff": max_rel,
        "text_mismatches": text_mismatches,
    }


def audit_baseline_diff(old_single: Path, new_single: Path,
                        old_batch: Path, new_batch: Path) -> dict:
    single_csvs = [compare_csv(old_single / name, new_single / name)
                   for name in ("trajectory.csv", "profile.csv")]
    single_json_same = (json.loads((old_single / "summary.json").read_text(encoding="utf-8"))
                        == json.loads((new_single / "summary.json").read_text(encoding="utf-8")))
    batch_files = [
        "cases.csv", "profiles.csv", "post_stop.csv",
        "footprints.csv", "photo_comparison.csv",
        "e2_designs.csv", "e2_synthetic_recovery.csv",
        "e2_steady_ratios.csv", "e2_span_uncertainty.csv",
    ]
    batch_csvs = [compare_csv(old_batch / name, new_batch / name) for name in batch_files]
    batch_json_same = (json.loads((old_batch / "summary.json").read_text(encoding="utf-8"))
                       == json.loads((new_batch / "summary.json").read_text(encoding="utf-8")))
    return {
        "single_mark": {
            "summary_json_identical": single_json_same,
            "csvs": single_csvs,
        },
        "full_batch": {
            "summary_json_identical": batch_json_same,
            "csvs": batch_csvs,
        },
    }


def audit_euler_lagrange() -> dict:
    """Verify Benchmark.loads() and Benchmark.rhs() against independent finite-difference
    Euler-Lagrange equations d/dt(dL/dqdot) - dL/dq = -j_t R + j_n N.
    """
    rng = np.random.default_rng(20261201)
    configs = [
        ("penalty_dry", Parameters()),
        ("penalty_viscous", Parameters(sigma1_ns_m=30.0, sigma2_ns_m=5.0)),
        ("penalty_tanh", Parameters(tanh_speed_m_s=0.02)),
        ("penalty_eccentric", Parameters(support_arm_ratio=0.25, angle_deg=30.0, mu_s=0.80)),
        ("rigid_dry", Parameters(rigid=True)),
    ]
    max_rhs_err = 0.0
    max_rigid_accel_err = 0.0
    details = []
    eps = 1e-7

    for tag, p in configs:
        model = Benchmark(p)
        anchor = model.support0 + model.spring_preload / model.stiffness

        def V_potential(q):
            x, y, th = q
            xh = x - model.support_arm * np.sin(th)
            yh = y + model.support_arm * np.cos(th)
            vs = 0.5 * p.kx_n_m * (xh - anchor[0]) ** 2 + 0.5 * p.ky_n_m * (yh - anchor[1]) ** 2
            vg = model.weight * y
            return vs + vg

        def tip_xy(q):
            x, y, th = q
            return np.array([x + model.arm * np.sin(th), y - model.arm * np.cos(th)])

        worst = 0.0
        worst_rigid = 0.0
        for _ in range(12):
            state = model.initial.copy()
            # Small realistic perturbations around initial state; keep tip penetrated for penalty
            state[0] += rng.uniform(-2e-3, 2e-3)
            state[2] += rng.uniform(-0.15, 0.15)
            if p.rigid:
                state[1] = model.arm * np.cos(state[2])
                state[3] = rng.uniform(-0.2, 0.2)
                state[5] = rng.uniform(-5.0, 5.0)
                state[4] = -model.arm * np.sin(state[2]) * state[5]
            else:
                state[1] = model.arm * np.cos(state[2]) - rng.uniform(5e-5, 5e-4)
                state[3] = rng.uniform(-0.2, 0.2)
                state[4] = rng.uniform(-0.05, 0.05)
                state[5] = rng.uniform(-5.0, 5.0)
            state[6] = rng.uniform(-2e-5, 3e-5)

            q = state[:3]
            grad_V = np.zeros(3)
            jt = np.zeros(3)
            jn = np.zeros(3)
            for i in range(3):
                dq = np.zeros(3)
                dq[i] = eps
                grad_V[i] = (V_potential(q + dq) - V_potential(q - dq)) / (2.0 * eps)
                dtip = (tip_xy(q + dq) - tip_xy(q - dq)) / (2.0 * eps)
                jt[i], jn[i] = dtip[0], dtip[1]

            normal, resistance, z_dot, _, _ = model.sample_contact(state, p.board_speed_m_s)
            gen_force = -grad_V - jt * resistance + jn * normal
            mass_vec = np.array([model.mass, model.mass, model.inertia])
            qddot_fd = gen_force / mass_vec
            rhs_fd = np.r_[state[3:6], qddot_fd, z_dot]
            rhs_code = np.asarray(model.rhs(0.0, state), dtype=float)
            err = float(np.max(np.abs(rhs_fd - rhs_code) / np.maximum(np.abs(rhs_code), 1.0)))
            worst = max(worst, err)
            if p.rigid and normal > 0.0:
                # Verify y_T'' = vy' + a*sin(th)*omega' + a*cos(th)*omega^2 == 0
                y_tip_dd = (rhs_code[4] + model.arm * np.sin(state[2]) * rhs_code[5]
                            + model.arm * np.cos(state[2]) * state[5] ** 2)
                worst_rigid = max(worst_rigid, abs(float(y_tip_dd)))
        max_rhs_err = max(max_rhs_err, worst)
        max_rigid_accel_err = max(max_rigid_accel_err, worst_rigid)
        details.append({"config": tag, "max_rel_rhs_err": worst,
                        "max_rigid_constraint_accel_err": worst_rigid})

    return {
        "max_rel_rhs_err": max_rhs_err,
        "max_rigid_constraint_accel_err": max_rigid_accel_err,
        "details": details,
    }


def global_energy_audit(tag: str, p: Parameters, *, horizon: float = 0.012,
                        stop_at_velocity_zero: bool = True, max_step: float = 5e-6) -> dict:
    """Verify full 3-DOF mechanical + elastic + LuGre energy balance:
    d/dt(T + V_g + V_spring + V_normal + E_z) = R * U - c_n * delta_dot^2 * I_{N>0} - P_irr
    """
    model = Benchmark(p)
    sol, end, events = integrate(
        model, max_step=max_step, rtol=1e-10, atol=1e-12, horizon=horizon,
        stop_at_velocity_zero=stop_at_velocity_zero, method="DOP853",
    )
    n_pts = max(8001, int(sol.t[-1] / 1e-6) + 1)
    t = np.linspace(0.0, sol.t[-1], n_pts)
    state = sol.sol(t)
    tip, support, tip_vel, _ = model.geometry(state)
    normal, resistance, z_dot, g, v_rel = model.sample_contact(state, p.board_speed_m_s)

    anchor = model.support0 + model.spring_preload / model.stiffness
    T_kin = (0.5 * model.mass * (state[3] ** 2 + state[4] ** 2)
             + 0.5 * model.inertia * state[5] ** 2)
    V_grav = model.weight * state[1]
    V_spring = (0.5 * p.kx_n_m * (support[0] - anchor[0]) ** 2
                + 0.5 * p.ky_n_m * (support[1] - anchor[1]) ** 2)
    delta = -tip[1]
    V_normal = np.zeros_like(t) if p.rigid else 0.5 * p.kn_n_m * np.maximum(delta, 0.0) ** 2
    E_z = 0.5 * p.sigma0_n_m * state[6] ** 2
    E_tot = T_kin + V_grav + V_spring + V_normal + E_z

    P_board = resistance * p.board_speed_m_s
    # Normal damping power dissipated: c_n * delta_dot^2 when N > 0 and delta > 0
    delta_dot = -tip_vel[1]
    active_n = (normal > 0.0) & (delta > 0.0) if not p.rigid else np.zeros_like(t, dtype=bool)
    P_cn = np.where(active_n, p.cn_ns_m * delta_dot ** 2, 0.0)
    # Dry LuGre irreversible tangential dissipation
    P_irr = np.where(normal > 1e-9 * p.preload_n,
                     resistance ** 2 * np.abs(v_rel) / np.maximum(g, 1e-12), 0.0)

    dE_actual = float(E_tot[-1] - E_tot[0])
    W_board = float(np.trapezoid(P_board, t))
    D_cn = float(np.trapezoid(P_cn, t))
    D_irr = float(np.trapezoid(P_irr, t))
    dE_expected = W_board - D_cn - D_irr
    scale = max(abs(W_board), abs(D_irr), abs(dE_actual), 1e-12)
    rel_err = abs(dE_actual - dE_expected) / scale
    return {
        "case": tag,
        "end_reason": end,
        "end_time_ms": float(t[-1] * 1e3),
        "delta_E_tot_mJ": dE_actual * 1e3,
        "W_board_mJ": W_board * 1e3,
        "D_cn_mJ": D_cn * 1e3,
        "D_irr_mJ": D_irr * 1e3,
        "residual_mJ": (dE_actual - dE_expected) * 1e3,
        "relative_error": float(rel_err),
    }


def audit_cross_integrator(cases_csv: Path) -> dict:
    """Compare batch LSODA results in cases.csv against independent DOP853 (rtol=1e-10, max_step=5e-6)."""
    with cases_csv.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    # Find worst rate_quadrature_relative_error and worst coordinate_error_m in batch
    valid = [r for r in rows if r["end_reason"] != "infeasible_preload"]
    worst_rate = max(valid, key=lambda r: float(r["rate_quadrature_relative_error"]))
    worst_coord = max(valid, key=lambda r: float(r["coordinate_error_m"]))
    worst_energy = max(valid, key=lambda r: float(r["energy_balance_relative_error"]))
    worst_spatial = max(valid, key=lambda r: float(r["spatial_balance_relative_error"]))

    panel = [
        ("S0_nominal", dict()),
        ("S1_unload_kn1e5_N1_w6", dict(kn_n_m=1e5, preload_n=1.0, initial_omega=6.0)),
        ("S1_fixed_pen_kn1e6_w3", dict(kn_n_m=1e6, preload_n=200.0, initial_omega=3.0)),
        ("S2_tanh_unload_eps1", dict(kn_n_m=2e4, tanh_speed_m_s=1.0, mu_k=0.35)),
        ("S4_B", dict(kx_n_m=1000.0, ky_n_m=1e5)),
        ("S4_C", dict(board_speed_m_s=0.1)),
        ("S5b_rigid", dict(rigid=True)),
        ("S6b_stiff_unload_35_080", dict(kn_n_m=2e6, angle_deg=35.0, mu_s=0.80, mu_k=0.80 / RATIO)),
        ("S6b_soft_timelimit_20_040", dict(kn_n_m=2e4, angle_deg=20.0, mu_s=0.40, mu_k=0.40 / RATIO)),
        ("S7_viscous", dict(sigma1_ns_m=30.0, sigma2_ns_m=5.0)),
        ("E1_center_10mm_s", dict(mu_s=E1["center"], board_speed_m_s=0.010)),
        ("E1_center_500mm_s", dict(mu_s=E1["center"], board_speed_m_s=0.500)),
        ("S9_050_50ms", dict(board_speed_m_s=0.5, horizon=0.05, stop_at_velocity_zero=False)),
    ]

    comparisons = []
    for label, changes in panel:
        lsoda_row, _ = calculate("AUDIT", label, changes)
        # Independent DOP853 run
        c = changes.copy()
        horizon = c.pop("horizon", 0.012)
        initial_omega = c.pop("initial_omega", 0.0)
        stop_v0 = c.pop("stop_at_velocity_zero", True)
        p = replace(BASE, **c)
        model = Benchmark(p)
        atol = np.full(7, 1e-12)
        sol, end, events = integrate(
            model, max_step=5e-6, rtol=1e-10, atol=atol, horizon=horizon,
            stop_at_velocity_zero=stop_v0, method="DOP853", initial_omega=initial_omega,
        )
        if not stop_v0:
            end = next((n for n in ("normal_force_zero", "geometric_gap_opening")
                        if events.get(n) is not None), "time_limit")
        t = np.linspace(0.0, sol.t[-1], max(4001, int(sol.t[-1] / 2e-6) + 1))
        state = sol.sol(t)
        tip, _, _, _ = model.geometry(state)
        normal, _, _, _, _ = model.sample_contact(state, p.board_speed_m_s)
        xi = tip[0] - tip[0, 0] + p.board_speed_m_s * t
        span_dop = float(np.ptp(xi))
        end_t_dop = float(t[-1])
        n_end_dop = float(normal[-1])
        comparisons.append({
            "label": label,
            "end_lsoda": lsoda_row["end_reason"],
            "end_dop853": end,
            "end_match": lsoda_row["end_reason"] == end,
            "end_time_rel_diff": abs(lsoda_row["end_time_s"] - end_t_dop) / max(end_t_dop, 1e-12),
            "span_rel_diff": abs(lsoda_row["span_m"] - span_dop) / max(span_dop, 1e-12),
            "normal_end_abs_diff_n": abs(lsoda_row["normal_end_n"] - n_end_dop),
        })

    return {
        "worst_batch_errors": {
            "rate_quadrature": {
                "study": worst_rate["study"], "case": worst_rate["case"],
                "end_reason": worst_rate["end_reason"],
                "kn_n_m": worst_rate["kn_n_m"], "preload_n": worst_rate["preload_n"],
                "value": float(worst_rate["rate_quadrature_relative_error"]),
            },
            "coordinate_error_m": {
                "study": worst_coord["study"], "case": worst_coord["case"],
                "end_reason": worst_coord["end_reason"],
                "value": float(worst_coord["coordinate_error_m"]),
            },
            "energy_balance": {
                "study": worst_energy["study"], "case": worst_energy["case"],
                "value": float(worst_energy["energy_balance_relative_error"]),
            },
            "spatial_balance": {
                "study": worst_spatial["study"], "case": worst_spatial["case"],
                "value": float(worst_spatial["spatial_balance_relative_error"]),
            },
        },
        "panel": comparisons,
    }


def audit_report_numbers(batch_dir: Path, single_dir: Path) -> dict:
    """Spot-check key quantitative claims across v3 reports and 2026-12-01 E2/E6 manual."""
    single_sum = json.loads((single_dir / "summary.json").read_text(encoding="utf-8"))
    with (batch_dir / "cases.csv").open("r", encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))
    with (batch_dir / "e2_steady_ratios.csv").open("r", encoding="utf-8", newline="") as f:
        ratios = list(csv.DictReader(f))
    with (batch_dir / "e2_span_uncertainty.csv").open("r", encoding="utf-8", newline="") as f:
        span_unc = list(csv.DictReader(f))
    with (batch_dir / "photo_comparison.csv").open("r", encoding="utf-8", newline="") as f:
        photos = list(csv.DictReader(f))

    # Check E2 5 vs 50 mm/s ratios for manual claim "1.13–1.32"
    r5 = {int(r["true_vs_mm_s"]): float(r["m2_ratio_to_50"])
          for r in ratios if int(r["speed_mm_s"]) == 5}
    # Check rigid nominal S5b
    rigid_row = next(r for r in cases if r["study"] == "S5b" and r["case"] == "rigid"
                     and float(r["rtol"]) == 1e-10)
    # Check S9 rows
    s9_rows = [r for r in cases if r["study"] == "S9"]
    # Check S8 4px tilted for marks 44, 51
    s8_4px = [r for r in photos if int(r["span_px"]) == 4 and r["footprint"] == "tilted"]
    # Check S7 rows
    s7_rows = {r["case"]: r for r in cases if r["study"] == "S7"}
    # Check E1 10mm/s & 500mm/s
    e1_10 = {r["case"]: float(r["first_stop_xi_m"]) * 1e6
             for r in cases if r["study"] == "E1" and abs(float(r["board_speed_m_s"]) - 0.01) < 1e-9}
    e1_500 = {r["case"]: float(r["first_stop_xi_m"]) * 1e3
              for r in cases if r["study"] == "E1" and abs(float(r["board_speed_m_s"]) - 0.5) < 1e-9}

    return {
        "nominal_single_mark": {
            "t_stop_ms": single_sum["result"]["end_time_s"] * 1e3,
            "span_mm": single_sum["result"]["span_m"] * 1e3,
            "N_end_N": single_sum["result"]["normal_at_end_n"],
            "m1_mJ": single_sum["result"]["m1_integral_n_m"] * 1e3,
            "m2_mJ": single_sum["result"]["m2_dissipation_j"] * 1e3,
        },
        "rigid_s5b_rtol1e-10": {
            "t_stop_ms": float(rigid_row["end_time_s"]) * 1e3,
            "span_mm": float(rigid_row["span_m"]) * 1e3,
            "N_end_N": float(rigid_row["normal_end_n"]),
        },
        "e2_m2_ratio_5_to_50_by_vs": r5,
        "e1_span_10mm_s_um": e1_10,
        "e1_span_500mm_s_mm": e1_500,
        "s7_end_ratios": {
            k: {
                "end_reason": v["end_reason"],
                "end_time_ms": float(v["end_time_s"]) * 1e3,
                "span_mm": float(v["span_m"]) * 1e3,
                "m1_last5_to_mid": v["m1_last_5pct_to_middle"],
                "m2_last5_to_mid": v["m2_last_5pct_to_middle"],
            }
            for k, v in s7_rows.items()
        },
        "s8_4px_tilted": [
            {"dep": r["deposition"], "mark": int(r["mark"]), "nrmse": float(r["nrmse"])}
            for r in s8_4px
        ],
        "s9_summary": [
            {
                "U_m_s": float(r["board_speed_m_s"]),
                "first_stop_mm": float(r["first_stop_xi_m"]) * 1e3,
                "span_50ms_mm": float(r["span_m"]) * 1e3,
                "travel_50ms_mm": float(r["travel_m"]) * 1e3,
                "N_min_N": float(r["normal_min_n"]),
                "v_downcrossings": int(r["velocity_downcrossings"]),
            }
            for r in s9_rows
        ],
        "e2_span_uncertainty": span_unc,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old-single", type=Path, default=ROOT / "simulations" / "V3_单痕基准_2026-11-17")
    parser.add_argument("--new-single", type=Path, default=ROOT / "simulations" / "V3_全量复核_2026-12-01" / "single_mark")
    parser.add_argument("--old-batch", type=Path, default=ROOT / "simulations" / "V3_全量复算_2026-11-17")
    parser.add_argument("--new-batch", type=Path, default=ROOT / "simulations" / "V3_全量复核_2026-12-01" / "full_batch")
    parser.add_argument("--out", type=Path, default=ROOT / "simulations" / "V3_全量复核_2026-12-01" / "audit_summary.json")
    args = parser.parse_args()

    print("1/5 Comparing against 2026-11-17 archived baselines...", flush=True)
    baseline_diff = audit_baseline_diff(args.old_single, args.new_single, args.old_batch, args.new_batch)

    print("2/5 Auditing Euler-Lagrange equations vs Benchmark.rhs...", flush=True)
    el_audit = audit_euler_lagrange()

    print("3/5 Auditing global 3-DOF mechanical + elastic + LuGre energy balance...", flush=True)
    energy_cases = [
        global_energy_audit("S0_nominal_penalty", Parameters()),
        global_energy_audit("S5b_nominal_rigid", Parameters(rigid=True)),
        global_energy_audit("S9_010_50ms", Parameters(board_speed_m_s=0.1), horizon=0.05, stop_at_velocity_zero=False),
        global_energy_audit("S9_050_50ms", Parameters(board_speed_m_s=0.5), horizon=0.05, stop_at_velocity_zero=False),
        global_energy_audit("S9_100_50ms", Parameters(board_speed_m_s=1.0), horizon=0.05, stop_at_velocity_zero=False),
    ]

    print("4/5 Running cross-integrator audit (LSODA vs DOP853)...", flush=True)
    cross_int = audit_cross_integrator(args.new_batch / "cases.csv")

    print("5/5 Spot-checking report & manual numbers...", flush=True)
    report_nums = audit_report_numbers(args.new_batch, args.new_single)

    result = {
        "baseline_diff": baseline_diff,
        "euler_lagrange_audit": el_audit,
        "global_energy_audit": energy_cases,
        "cross_integrator_audit": cross_int,
        "report_numbers": report_nums,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Compact console summary
    all_bytes_match = (
        baseline_diff["single_mark"]["summary_json_identical"]
        and baseline_diff["full_batch"]["summary_json_identical"]
        and all(c["byte_identical"] for c in baseline_diff["single_mark"]["csvs"])
        and all(c["byte_identical"] for c in baseline_diff["full_batch"]["csvs"])
    )
    print(f"\n[BASELINE] All JSON & CSV byte-identical to 2026-11-17: {all_bytes_match}")
    print(f"[EULER-LAGRANGE] max_rel_rhs_err = {el_audit['max_rel_rhs_err']:.3e}, "
          f"max_rigid_accel_err = {el_audit['max_rigid_constraint_accel_err']:.3e}")
    for ec in energy_cases:
        print(f"[GLOBAL ENERGY] {ec['case']}: dE={ec['delta_E_tot_mJ']:.6f} mJ, "
              f"W_board={ec['W_board_mJ']:.6f}, D_cn={ec['D_cn_mJ']:.6f}, D_irr={ec['D_irr_mJ']:.6f}, "
              f"rel_err={ec['relative_error']:.3e}")
    print(f"[CROSS-INT] Worst batch rate_quadrature error: {cross_int['worst_batch_errors']['rate_quadrature']}")
    for row in cross_int["panel"]:
        print(f"[CROSS-INT] {row['label']}: match={row['end_match']} ({row['end_lsoda']}), "
              f"dt_rel={row['end_time_rel_diff']:.2e}, span_rel={row['span_rel_diff']:.2e}, "
              f"dN={row['normal_end_abs_diff_n']:.2e}")
    print(f"[MANUAL CHECK] E2 M2 5/50 ratios by vs: {report_nums['e2_m2_ratio_5_to_50_by_vs']}")


if __name__ == "__main__":
    main()
