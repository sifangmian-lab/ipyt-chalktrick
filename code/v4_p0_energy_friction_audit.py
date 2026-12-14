"""P0-2: v4 energy balance, 4-term interface dissipation & contact smoothing/relaxation audit.

Covers Review Report Items 02 and 03.
Outputs to simulations/V4_P0_能量收支与接触摩擦审计_2026-12-15/.
"""
from __future__ import annotations

import csv
from dataclasses import replace
import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.integrate import solve_ivp

CODE_DIR = Path(__file__).resolve().parent
ROOT = CODE_DIR.parent
sys.path.insert(0, str(CODE_DIR))
sys.path.insert(0, str(CODE_DIR / "tools"))

from observation_model import camera_response, footprint_kernel, render_mass  # noqa: E402
from peak_detection import blind_pitch_analysis  # noqa: E402
from analyze_v4_apparatus import BIN_M, FOOTPRINT, powder_transfer  # noqa: E402
from v3_experiment_deductions import steady_mu_and_slope  # noqa: E402
from v4_model import V4Model, V4Parameters, integrate_v4  # noqa: E402

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

OUT_DIR = ROOT / "simulations" / "V4_P0_能量收支与接触摩擦审计_2026-12-15"

E1_MU_S = 0.68626
MUK = 0.51
VS = 0.01


def save_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    keys = list(rows[0].keys())
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for row in rows:
            w.writerow(row)


def activity_eval(pen: float, mode: str, p_smooth: float = 2e-6, f_smooth: float = 1e-3, kn: float = 1.3e5) -> float:
    if pen <= 0.0:
        return 0.0
    if mode == "step":
        return 1.0
    if mode == "rational":
        return pen / (pen + p_smooth)
    d_s = f_smooth / max(kn, 1.0)
    if pen >= d_s:
        return 1.0
    u = pen / d_s
    return u * u * (3.0 - 2.0 * u)


def analytical_mu_eff(
    u: float,
    preload: float,
    kn: float,
    slip_len: float,
    tau_air: float,
    mode: str,
    p_smooth: float = 2e-6,
    f_smooth: float = 1e-3,
    mu_s: float = E1_MU_S,
    mu_k: float = MUK,
    vs: float = VS,
) -> tuple[float, float, float]:
    mu_in, _ = steady_mu_and_slope(u, mu_s, mu_k, vs)
    pen = preload / kn
    act = activity_eval(pen, mode, p_smooth=p_smooth, f_smooth=f_smooth, kn=kn)
    if act <= 0.0:
        return mu_in, act, 0.0
    if act >= 1.0:
        return mu_in, act, mu_in
    inv_eff = 1.0 / mu_in + ((1.0 - act) / act) * (slip_len / (u * tau_air))
    return mu_in, act, 1.0 / inv_eff


def app_nominal_params(**overrides) -> V4Parameters:
    base = dict(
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
        mu_s=E1_MU_S,
        mu_k=MUK,
        stribeck_speed_m_s=VS,
        slip_len_m=90e-6,
        air_relax_s=5e-4,
        young_pa=3.0e9,
        bend_zeta=0.04,
        activity_mode="rational",
        p_smooth_m=2e-6,
        f_smooth_n=1e-3,
        steady_init=True,
        theta_kick_rad=0.005,
    )
    base.update(overrides)
    return V4Parameters(**base)


def locked_e2_params(**overrides) -> V4Parameters:
    base = dict(
        angle_deg=30.0,
        board_speed_m_s=0.05,
        preload_n=2.0,
        kx_n_m=300.0,
        ky_n_m=1.0e6,
        kt_n_m_rad=1000.0,
        cx_ns_m=0.5,
        cy_ns_m=2.0,
        ct_nms_rad=0.05,
        kn_n_m=1.3e5,
        cn_ns_m=1.2,
        mu_s=E1_MU_S,
        mu_k=MUK,
        stribeck_speed_m_s=VS,
        slip_len_m=90e-6,
        air_relax_s=5e-4,
        young_pa=3.0e9,
        bend_zeta=0.04,
        activity_mode="rational",
        p_smooth_m=2e-6,
        f_smooth_n=1e-3,
        steady_init=True,
        theta_kick_rad=0.0,
    )
    base.update(overrides)
    return V4Parameters(**base)


def run_effective_friction_sweep() -> list[dict]:
    rows = []
    kn = 1.3e5
    speeds_mm_s = (2.0, 5.0, 10.0, 20.0, 50.0, 140.0, 500.0)
    configs = [
        ("rational", 0.1e-6, 1e-3),
        ("rational", 0.5e-6, 1e-3),
        ("rational", 2.0e-6, 1e-3),
        ("rational", 5.0e-6, 1e-3),
        ("hermite", 2.0e-6, 1e-4),
        ("hermite", 2.0e-6, 1e-3),
        ("hermite", 2.0e-6, 1e-2),
        ("step", 2.0e-6, 1e-3),
    ]
    for mode, p_sm, f_sm in configs:
        for lb_um in (40.0, 90.0, 180.0):
            for tau_ms in (0.2, 0.5, 2.0, 100.0):
                for preload in (0.45, 2.0, 4.0):
                    for u_mm in speeds_mm_s:
                        mu_in, act, mu_eff = analytical_mu_eff(
                            u_mm * 1e-3,
                            preload,
                            kn,
                            lb_um * 1e-6,
                            tau_ms * 1e-3,
                            mode,
                            p_smooth=p_sm,
                            f_smooth=f_sm,
                        )
                        rows.append({
                            "activity_mode": mode,
                            "p_smooth_um": p_sm * 1e6,
                            "f_smooth_mn": f_sm * 1e3,
                            "slip_len_um": lb_um,
                            "tau_air_ms": tau_ms,
                            "preload_n": preload,
                            "penetration_um": (preload / kn) * 1e6,
                            "speed_mm_s": u_mm,
                            "activity_A": act,
                            "mu_input": mu_in,
                            "mu_eff": mu_eff,
                            "mu_eff_over_mu_input": mu_eff / mu_in,
                        })
    return rows


def run_locked_e2_dynamic_verification() -> list[dict]:
    rows = []
    modes = [
        ("rational_2um", "rational", 2.0e-6, 1e-3),
        ("hermite_1mN", "hermite", 2.0e-6, 1e-3),
        ("step_A1", "step", 2.0e-6, 1e-3),
    ]
    for label, mode, p_sm, f_sm in modes:
        for u_mm in (5.0, 10.0, 20.0, 50.0):
            vp = locked_e2_params(
                board_speed_m_s=u_mm * 1e-3,
                activity_mode=mode,
                p_smooth_m=p_sm,
                f_smooth_n=f_sm,
                theta_kick_rad=0.0,
            )
            m = V4Model(vp)
            sol, _, _ = integrate_v4(
                m, max_step=8e-6, rtol=1e-8, horizon=0.20,
                stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
            )
            t = np.linspace(0.15, 0.20, 1001)
            obs = m.sample_all(t, sol.sol(t))
            n_mean = float(obs["normal_tot"].mean())
            r_mean = float(obs["resistance_tot"].mean())
            ratio_sim = r_mean / max(n_mean, 1e-12)
            mu_in, act, mu_eff = analytical_mu_eff(
                u_mm * 1e-3, vp.preload_n, vp.kn_n_m, vp.slip_len_m, vp.air_relax_s,
                mode, p_smooth=p_sm, f_smooth=f_sm,
            )
            rows.append({
                "constitutive": label,
                "activity_mode": mode,
                "speed_mm_s": u_mm,
                "normal_mean_n": n_mean,
                "resistance_mean_n": r_mean,
                "sim_R_over_N": ratio_sim,
                "analytical_mu_eff": mu_eff,
                "input_mu": mu_in,
                "activity_at_preload": act,
                "sim_vs_analytical_abs_err": abs(ratio_sim - mu_eff),
                "max_gap_um": float(obs["gap_min"].max() * 1e6),
            })
    return rows


def extract_periodic_stats(t: np.ndarray, obs: dict[str, np.ndarray], settled_from: float = 0.35) -> dict:
    g = obs["gap_min"]
    up = np.flatnonzero((g[:-1] <= 0.0) & (g[1:] > 0.0))
    down = np.flatnonzero((g[:-1] > 0.0) & (g[1:] <= 0.0))
    if up.size == 0 or down.size == 0:
        keep = t >= settled_from
        in_c = obs["normal_tot"][keep] > 1e-4
        r_over_n = float(obs["resistance_tot"][keep][in_c].mean() / obs["normal_tot"][keep][in_c].mean()) if np.any(in_c) else 0.0
        return {
            "regime": "steady_contact",
            "complete_flights": 0,
            "period_ms": None,
            "period_cv": None,
            "flight_ms": None,
            "peak_gap_um": float(g[keep].max() * 1e6),
            "peak_normal_n": float(obs["normal_tot"][keep].max()),
            "contact_mean_R_over_N": r_over_n,
        }
    lo_all = t[up] - g[up] * (t[up + 1] - t[up]) / (g[up + 1] - g[up])
    td_all = t[down] - g[down] * (t[down + 1] - t[down]) / (g[down + 1] - g[down])
    ends = np.searchsorted(td_all, lo_all)
    valid = (lo_all >= settled_from) & (ends < td_all.size)
    lo, td = lo_all[valid], td_all[ends[valid]]
    keep_fl = (td - lo) >= 80e-6
    lo, td = lo[keep_fl], td[keep_fl]
    keep = t >= settled_from
    in_c = obs["normal_tot"][keep] > 1e-4
    r_over_n = float(obs["resistance_tot"][keep][in_c].mean() / obs["normal_tot"][keep][in_c].mean()) if np.any(in_c) else 0.0
    if lo.size < 4:
        return {
            "regime": "steady_contact" if lo.size == 0 else "irregular_or_few_flights",
            "complete_flights": int(lo.size),
            "period_ms": float(np.median(np.diff(lo)) * 1e3) if lo.size >= 2 else None,
            "period_cv": None,
            "flight_ms": float(np.median(td - lo) * 1e3) if lo.size >= 1 else None,
            "peak_gap_um": float(g[keep].max() * 1e6),
            "peak_normal_n": float(obs["normal_tot"][keep].max()),
            "contact_mean_R_over_N": r_over_n,
        }
    periods = np.diff(lo)
    flights = td - lo
    p_med = float(np.median(periods))
    cv = float(np.std(periods) / np.mean(periods))
    return {
        "regime": "periodic_dash" if (cv < 0.05 and g[keep].max() > 20e-6) else "irregular",
        "complete_flights": int(lo.size),
        "period_ms": p_med * 1e3,
        "period_cv": cv,
        "flight_ms": float(np.median(flights)) * 1e3,
        "peak_gap_um": float(g[keep].max() * 1e6),
        "peak_normal_n": float(obs["normal_tot"][keep].max()),
        "contact_mean_R_over_N": r_over_n,
        "liftoff_times": lo,
        "touchdown_times": td,
    }


def run_apparatus_constitutive_comparison() -> tuple[list[dict], dict]:
    cases = [
        ("nominal_rational_2um_tau0p5ms", dict(activity_mode="rational", p_smooth_m=2.0e-6, air_relax_s=0.5e-3)),
        ("nominal_rational_0p5um_tau0p5ms", dict(activity_mode="rational", p_smooth_m=0.5e-6, air_relax_s=0.5e-3)),
        ("nominal_rational_0p1um_tau0p5ms", dict(activity_mode="rational", p_smooth_m=0.1e-6, air_relax_s=0.5e-3)),
        ("nominal_hermite_1mN_tau0p5ms", dict(activity_mode="hermite", f_smooth_n=1.0e-3, air_relax_s=0.5e-3)),
        ("nominal_step_A1_tau0p5ms", dict(activity_mode="step", air_relax_s=0.5e-3)),
        ("nominal_rational_2um_tau0p2ms", dict(activity_mode="rational", p_smooth_m=2.0e-6, air_relax_s=0.2e-3)),
        ("nominal_rational_2um_tau2p0ms", dict(activity_mode="rational", p_smooth_m=2.0e-6, air_relax_s=2.0e-3)),
        ("nominal_rational_2um_tau100ms", dict(activity_mode="rational", p_smooth_m=2.0e-6, air_relax_s=100.0e-3)),
        ("nominal_hermite_1mN_tau0p2ms", dict(activity_mode="hermite", f_smooth_n=1.0e-3, air_relax_s=0.2e-3)),
        ("nominal_hermite_1mN_tau2p0ms", dict(activity_mode="hermite", f_smooth_n=1.0e-3, air_relax_s=2.0e-3)),
        ("nominal_hermite_1mN_tau100ms", dict(activity_mode="hermite", f_smooth_n=1.0e-3, air_relax_s=100.0e-3)),
    ]
    rows = []
    cached = {}
    for name, kw in cases:
        vp = app_nominal_params(**kw)
        m = V4Model(vp)
        max_st = 5e-6 if vp.activity_mode == "step" else 8e-6
        sol, _, _ = integrate_v4(
            m, max_step=max_st, rtol=1e-8, horizon=0.48,
            stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
        )
        t = np.arange(0.0, 0.48 + 1e-12, 1e-5)
        st = sol.sol(t)
        obs = m.sample_all(t, st)
        stats = extract_periodic_stats(t, obs, settled_from=0.35)
        lo_times = stats.pop("liftoff_times", None)
        td_times = stats.pop("touchdown_times", None)
        if name in ("nominal_rational_2um_tau0p5ms", "nominal_hermite_1mN_tau0p5ms", "nominal_step_A1_tau0p5ms"):
            cached[name] = (vp, m, sol, lo_times, td_times)
        rows.append({
            "case": name,
            "activity_mode": vp.activity_mode,
            "p_smooth_um": vp.p_smooth_m * 1e6 if vp.activity_mode == "rational" else None,
            "f_smooth_mn": vp.f_smooth_n * 1e3 if vp.activity_mode == "hermite" else None,
            "tau_air_ms": vp.air_relax_s * 1e3,
            "initial_gap_um": float(obs["gap_min"][0] * 1e6),
            **stats,
        })
    return rows, cached


def run_energy_budget_regimes(cached_app: dict) -> tuple[list[dict], dict]:
    rows = []
    cycle_plot_data = {}

    def record_budget(tag: str, regime_type: str, model: V4Model, t: np.ndarray, st: np.ndarray, note: str = "") -> dict:
        b = model.interface_energy_budget(t, st)
        row = {
            "case": tag,
            "regime_type": regime_type,
            "activity_mode": model.p.activity_mode,
            "t_start_s": float(t[0]),
            "t_end_s": float(t[-1]),
            "n_samples": int(t.size),
            "w_board_mj": b["w_board_j"] * 1e3,
            "w_fric_mj": b["w_fric_j"] * 1e3,
            "w_damp_grip_mj": b["w_damp_grip_j"] * 1e3,
            "w_damp_bend_mj": b["w_damp_bend_j"] * 1e3,
            "w_damp_contact_mj": b["w_damp_contact_j"] * 1e3,
            "de_mech_mj": b["de_mech_j"] * 1e3,
            "mech_closure_rel_err": b["mech_closure_rel_err"],
            "de_s_mj": b["de_s_j"] * 1e3,
            "w_irr_slip_mj": b["w_irr_slip_j"] * 1e3,
            "w_act_leak_mj": b["w_act_leak_j"] * 1e3,
            "w_air_relax_mj": b["w_air_relax_j"] * 1e3,
            "w_load_coupling_mj": b["w_load_coupling_j"] * 1e3,
            "w_iface_lhs_mj": b["w_iface_lhs_j"] * 1e3,
            "w_iface_rhs_mj": b["w_iface_rhs_j"] * 1e3,
            "iface_closure_rel_err": b["iface_closure_rel_err"],
            "note": note,
        }
        rows.append(row)
        return b

    # 1. Constant-load steady sliding (locked E2, 50 mm/s)
    for mode in ("rational", "hermite"):
        vp = locked_e2_params(board_speed_m_s=0.05, activity_mode=mode)
        m = V4Model(vp)
        sol, _, _ = integrate_v4(
            m, max_step=8e-6, rtol=1e-9, horizon=0.20,
            stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
        )
        t = np.linspace(0.15, 0.20, 2001)
        record_budget(f"const_load_locked_E2_{mode}", "1_constant_load_steady", m, t, sol.sol(t))

    # 2. Variable-load single mark (S0 nominal)
    for mode in ("hermite", "rational"):
        vp = V4Parameters(activity_mode=mode)
        m = V4Model(vp)
        sol, _, _ = integrate_v4(m, max_step=5e-6, rtol=1e-10, method="DOP853")
        t = np.linspace(0.0, sol.t[-1], 3001)
        record_budget(f"var_load_S0_{mode}", "2_variable_load_single_mark", m, t, sol.sol(t))

    # 3. Velocity reversal / stick-slip (S0 continued to 6 ms)
    for mode in ("hermite", "rational"):
        vp = V4Parameters(activity_mode=mode)
        m = V4Model(vp)
        sol, _, _ = integrate_v4(
            m, max_step=5e-6, rtol=1e-9, horizon=0.006,
            stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
        )
        t = np.linspace(0.0, 0.006, 6001)
        st = sol.sol(t)
        b = record_budget(
            f"reversal_S0_6ms_{mode}", "3_velocity_reversal", m, t, st,
            note=f"min_v_slip={float(m.sample_all(t, st)['lead_v_slip'].min()):.4f} m/s",
        )

    # 4. Unloading & re-contact: single settled period and 0.35-0.48s multi-cycle
    for key, label in (
        ("nominal_rational_2um_tau0p5ms", "rational"),
        ("nominal_hermite_1mN_tau0p5ms", "hermite"),
        ("nominal_step_A1_tau0p5ms", "step"),
    ):
        vp, m, sol, lo_times, _ = cached_app[key]
        # Single period [lo_times[2], lo_times[3]]
        t_cyc = np.linspace(float(lo_times[2]), float(lo_times[3]), 4001)
        st_cyc = sol.sol(t_cyc)
        b_cyc = record_budget(f"periodic_1cycle_{label}", "4a_unloading_recontact_1cycle", m, t_cyc, st_cyc)
        cycle_plot_data[label] = (t_cyc, st_cyc, b_cyc)
        # Multi-cycle 0.35 - 0.48 s
        t_win = np.linspace(0.35, 0.48, 26001)
        record_budget(f"periodic_window_{label}", "4b_unloading_recontact_window", m, t_win, sol.sol(t_win))

    return rows, cycle_plot_data


def run_m1_vs_m2_dash_comparison(cached_app: dict) -> tuple[list[dict], dict]:
    rows = []
    profiles_for_plot = {}
    for key, label in (
        ("nominal_rational_2um_tau0p5ms", "rational_2um"),
        ("nominal_hermite_1mN_tau0p5ms", "hermite_1mN"),
    ):
        vp, m, sol, lo_times, td_times = cached_app[key]
        t = np.arange(0.0, 0.48 + 1e-12, 2.4e-5)
        st = sol.sol(t)
        b = m.interface_energy_budget(t, st)
        obs = b["obs"]
        pen = np.maximum(-obs["gaps"], 0.0)
        act = obs["activities"]
        pos = obs["board_x"].T
        mpos = 0.5 * (pos[:-1] + pos[1:])
        act_mid = 0.5 * (act.T[:-1] + act.T[1:])
        dt = np.diff(t)

        mu_mat = m._mu_array(obs["v_slips"])
        s_states = st[8 : 8 + m.n_contacts]
        p_air_mat = (1.0 - act) * obs["normals"] * m.slip_len * (s_states ** 2) / vp.air_relax_s
        p_tot_nonneg = obs["m2_rates"] + p_air_mat

        law_sources = {
            "M1_wear": obs["m1_rates"].T,
            "M2_irr_slip": obs["m2_rates"].T,
            "M2_nonneg_total": p_tot_nonneg.T,
        }
        x_lo = float(np.interp(lo_times[1], t, obs["board_x"][0]))
        x_hi = float(np.interp(td_times[-2], t, obs["board_x"][0]))
        law_profs = {}
        for law_name, src in law_sources.items():
            src_mid = 0.5 * (src[:-1] + src[1:])
            powder, pstats = powder_transfer(dt, src_mid, act_mid)
            mask = powder > 0.0
            start_x = np.floor(mpos[mask].min() / BIN_M) * BIN_M
            stop_x = np.ceil(mpos[mask].max() / BIN_M) * BIN_M
            edges = start_x + BIN_M * np.arange(int(round((stop_x - start_x) / BIN_M)) + 2)
            weights, _ = np.histogram(mpos[mask], edges, weights=powder[mask])
            half_y, sig_x, tilt, blur = FOOTPRINT
            kern = footprint_kernel(half_y / BIN_M, sig_x / BIN_M, tilt)
            x_px, _, field = render_mass(weights, kern, source_x0=(edges[0] + BIN_M / 2) / BIN_M, psf_sigma_px=blur / BIN_M)
            refl = camera_response(field, gain=0.8 / field.max(), mode="saturating")
            x_m = x_px * BIN_M
            sel = (x_m >= x_lo) & (x_m <= x_hi)
            xs_mm = x_m[sel] * 1e3
            prof = refl.mean(axis=0)[sel]
            blind = blind_pitch_analysis(xs_mm, prof)
            peaks = blind["peak_indices"]
            below = prof < 0.05 * np.median(prof[peaks])
            blank_mm = float(np.median([int(np.sum(below[a:b])) * BIN_M * 1e3 for a, b in zip(peaks[:-1], peaks[1:])]))
            law_profs[law_name] = (xs_mm, prof / max(float(prof.max()), 1e-12))
            rows.append({
                "constitutive": label,
                "wear_law": law_name,
                "transfer_fraction": pstats["transfer_fraction"],
                "escaped_fraction": pstats["escaped_fraction"],
                "blind_pitch_mm": blind["pitch_median_mm"],
                "blind_acf_mm": blind["pitch_acf_mm"],
                "blind_fft_mm": blind["pitch_fft_mm"],
                "n_peaks": blind["n_peaks"],
                "period_doubling_flag": blind["period_doubling_flag"],
                "blank_5pct_mm": blank_mm,
                "profile_norm_nrmse_vs_M1": None,
            })

        # Compute normalized profile difference vs M1 on shared x grid
        x_m1, y_m1 = law_profs["M1_wear"]
        for r in rows[-3:]:
            law_name = r["wear_law"]
            xk, yk = law_profs[law_name]
            yk_interp = np.interp(x_m1, xk, yk)
            r["profile_norm_nrmse_vs_M1"] = float(np.sqrt(np.mean((yk_interp - y_m1) ** 2)))
        profiles_for_plot[label] = law_profs

    return rows, profiles_for_plot


def run_eq6_eq10_v4_check() -> list[dict]:
    rows = []
    # Eq (6): zero-initial-load startup ramp at U=20 mm/s, sigma0=1e5 N/m, N0=4 N
    from v4_experiment_deductions import steady_equilibrium_angle_v4

    for mode in ("hermite", "rational"):
        p = V4Parameters(
            mu_s=E1_MU_S, preload_n=4.0, board_speed_m_s=0.02, sigma0_n_m=1e5,
            activity_mode=mode, p_smooth_m=2.0e-6, f_smooth_n=1e-3,
        )
        p_eq, _, _, mu0, _ = steady_equilibrium_angle_v4(p)
        g0 = p.preload_n * mu0
        ell_m = g0 / p.sigma0_n_m
        tau_s = ell_m / p.board_speed_m_s
        p_stiff = replace(
            p_eq, kx_n_m=1e6, ky_n_m=1e6, kt_n_m_rad=1e3,
            cx_ns_m=50.0, cy_ns_m=50.0, ct_nms_rad=0.05, steady_init=True,
        )
        m_stiff = V4Model(p_stiff)
        y0 = m_stiff.initial.copy()
        y0[8:] = 0.0
        horizon = 4.5 * tau_s
        sol = solve_ivp(m_stiff.rhs, (0.0, horizon), y0, method="LSODA", rtol=1e-9, atol=1e-11, max_step=horizon / 1000.0, dense_output=True)
        t = np.linspace(0.0, horizon, 3001)
        obs = m_stiff.sample_all(t, sol.sol(t))
        v_abs = np.maximum(np.abs(obs["lead_v_slip"]), 1e-9)
        m2_norm = obs["m2_rate_tot"] / (v_abs * g0)
        for mult in (0.25, 0.5, 1.0, 2.0, 3.0):
            s_target = mult * ell_m
            r_sim = float(np.interp(s_target, obs["xi_lead"], obs["resistance_tot"]) / g0)
            m2_sim = float(np.interp(s_target, obs["xi_lead"], m2_norm))
            eq6_r = float(1.0 - np.exp(-mult))
            eq6_m2 = float((1.0 - np.exp(-mult)) ** 2)
            rows.append({
                "check_type": "Eq6_startup_ramp",
                "activity_mode": mode,
                "speed_mm_s": 20.0,
                "param_x": mult,
                "param_label": "s_over_ell",
                "theory_val_1": eq6_r,
                "sim_val_1": r_sim,
                "theory_val_2": eq6_m2,
                "sim_val_2": m2_sim,
                "rel_err_2": abs(m2_sim - eq6_m2) / max(eq6_m2, 1e-12),
            })

    # Eq (10): small-signal harmonic normal load N(t) = N0 * (1 + 0.05 * sin(w t)) at steady U
    # Compare phase lag of P_irr_slip relative to N(t) vs theoretical -2 * arctan(omega * tau_eff)
    n0, kn, lb, tau_air = 2.0, 1.3e5, 90e-6, 0.5e-3
    pen0 = n0 / kn
    for mode in ("hermite", "rational"):
        act0 = activity_eval(pen0, mode, p_smooth=2e-6, f_smooth=1e-3, kn=kn)
        for u_mm in (20.0, 50.0):
            u = u_mm * 1e-3
            mu0, _ = steady_mu_and_slope(u, E1_MU_S, MUK, VS)
            # Effective relaxation rate in linearized bristle ODE:
            # s_dot = (act0 / lb) * (u - u * s / mu0) - (1 - act0) * s / tau_air
            rate = (act0 * u / (lb * mu0)) + (1.0 - act0) / tau_air
            tau_eff = 1.0 / rate
            tau_v3 = lb * mu0 / u
            for freq_hz in (50.0, 100.0, 200.0, 400.0):
                w = 2.0 * np.pi * freq_hz
                # Integrate 12 cycles of linearized 1-contact bristle ODE with N(t) modulation
                n_cyc = 12
                t_end = n_cyc / freq_hz
                s0 = (act0 * u / lb) * tau_eff

                def s_rhs(t_cur, y_vec):
                    n_cur = n0 * (1.0 + 0.05 * np.sin(w * t_cur))
                    act_cur = activity_eval(n_cur / kn, mode, p_smooth=2e-6, f_smooth=1e-3, kn=kn)
                    s_val = y_vec[0]
                    return [act_cur * (u - u * s_val / mu0) / lb - (1.0 - act_cur) * s_val / tau_air]

                sol_s = solve_ivp(s_rhs, (0.0, t_end), [s0], method="DOP853", rtol=1e-10, atol=1e-12, max_step=1.0 / (200.0 * freq_hz), dense_output=True)
                tt = np.linspace((n_cyc - 4) / freq_hz, t_end, 4001)
                ss = sol_s.sol(tt)[0]
                nn = n0 * (1.0 + 0.05 * np.sin(w * tt))
                acts = np.array([activity_eval(val / kn, mode, p_smooth=2e-6, f_smooth=1e-3, kn=kn) for val in nn])
                p_irr = acts * nn * (ss ** 2) * u / mu0
                # Lock-in phase relative to sin(w t)
                p_ac = p_irr - np.mean(p_irr)
                c_cos = float(np.trapezoid(p_ac * np.cos(w * tt), tt))
                c_sin = float(np.trapezoid(p_ac * np.sin(w * tt), tt))
                # Since signal ~ A * sin(w t + phi) = A cos(phi) sin(wt) + A sin(phi) cos(wt):
                phase_sim_deg = float(np.degrees(np.arctan2(c_cos, c_sin)))
                phase_v3_deg = float(-2.0 * np.degrees(np.arctan(w * tau_v3)))
                phase_eff_deg = float(-2.0 * np.degrees(np.arctan(w * tau_eff)))
                rows.append({
                    "check_type": "Eq10_allpass_phase",
                    "activity_mode": mode,
                    "speed_mm_s": u_mm,
                    "param_x": freq_hz,
                    "param_label": "freq_hz",
                    "theory_val_1": phase_v3_deg,
                    "sim_val_1": phase_sim_deg,
                    "theory_val_2": phase_eff_deg,
                    "sim_val_2": tau_eff * 1e3,
                    "rel_err_2": abs(phase_sim_deg - phase_v3_deg),
                })
    return rows


def plot_figures(
    sweep_rows: list[dict],
    locked_rows: list[dict],
    app_rows: list[dict],
    budget_rows: list[dict],
    cycle_plot_data: dict,
    m1m2_profs: dict,
) -> None:
    # Figure 1: Effective friction constitutive curves
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 5.2), dpi=170)
    ax = axes[0]
    u_grid = np.geomspace(2.0, 500.0, 200)
    mu_raw = np.array([steady_mu_and_slope(u * 1e-3, E1_MU_S, MUK, VS)[0] for u in u_grid])
    ax.plot(u_grid, mu_raw, "k-", lw=2.3, label="输入 Stribeck 曲线 $\\mu(U)$ ($A=1$ / Step / Hermite)")
    for p_um, col, ls in ((0.1, "#1b8a5a", "--"), (0.5, "#2b6cb0", "-."), (2.0, "#d95f02", "-"), (5.0, "#a63603", ":")):
        mu_eff_grid = [
            analytical_mu_eff(u * 1e-3, 2.0, 1.3e5, 90e-6, 0.5e-3, "rational", p_smooth=p_um * 1e-6)[2]
            for u in u_grid
        ]
        ax.plot(u_grid, mu_eff_grid, color=col, ls=ls, lw=1.9, label=f"Rational $\\delta_s={p_um:g}\\,\\mu$m")
    # Overlay dynamic locked E2 points
    for label, marker, col in (
        ("rational_2um", "o", "#d95f02"),
        ("hermite_1mN", "s", "#111111"),
        ("step_A1", "^", "#1b8a5a"),
    ):
        sub = [r for r in locked_rows if r["constitutive"] == label]
        ax.scatter(
            [r["speed_mm_s"] for r in sub],
            [r["sim_R_over_N"] for r in sub],
            marker=marker, s=55, color=col, edgecolor="white", zorder=5,
            label=f"锁止动态仿真 {label}",
        )
    ax.set_xscale("log")
    ax.set_xlabel("板速 $U$ (mm/s)")
    ax.set_ylabel("有效稳滑力比 $\\mu_{\\mathrm{eff}} = R/N$")
    ax.set_title("A. 锁止态 ($N_0=2$ N, $\\ell_b=90\\,\\mu$m, $\\tau_{\\mathrm{air}}=0.5$ ms) 有效摩擦反转")
    ax.grid(alpha=0.25, which="both")
    ax.legend(fontsize=7.8, loc="lower right")

    ax = axes[1]
    for n0, col in ((0.45, "#d9534f"), (2.0, "#d95f02"), (4.0, "#2b6cb0")):
        for tau_ms, ls in ((0.5, "-"), (2.0, "--"), (100.0, ":")):
            vals = [
                analytical_mu_eff(u * 1e-3, n0, 1.3e5, 90e-6, tau_ms * 1e-3, "rational", p_smooth=2e-6)[2]
                for u in u_grid
            ]
            lbl = f"$N_0={n0}$ N, $\\tau_{{\\mathrm{{air}}}}={tau_ms:g}$ ms" if tau_ms in (0.5, 100.0) or n0 == 0.45 else None
            ax.plot(u_grid, vals, color=col, ls=ls, lw=1.7, label=lbl)
    ax.plot(u_grid, mu_raw, "k-", lw=1.5, alpha=0.6, label="输入 $\\mu(U)$ 上限")
    ax.set_xscale("log")
    ax.set_xlabel("板速 $U$ (mm/s)")
    ax.set_ylabel("有效稳滑力比 $\\mu_{\\mathrm{eff}}$")
    ax.set_title("B. 载荷 $N_0$ 与离板弛豫时间 $\\tau_{\\mathrm{air}}$ 对 $\\mu_{\\mathrm{eff}}(U)$ 的影响（$\\delta_s=2\\,\\mu$m）")
    ax.grid(alpha=0.25, which="both")
    ax.legend(fontsize=7.6, loc="lower right")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig1_effective_friction_constitutive.png", dpi=180)
    plt.close(fig)

    # Figure 2: Single-cycle 4-term interface power balance & bar comparison
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.2), dpi=170)
    ax = axes[0]
    t_cyc, _, b_rat = cycle_plot_data["rational"]
    tm_ms = (t_cyc - t_cyc[0]) * 1e3
    ax.plot(tm_ms, b_rat["obs"]["fric_power"], "k-", lw=2.0, label="$P_{\\mathrm{fric}}=\\sum R_i v_i$")
    ax.plot(tm_ms, b_rat["p_irr_slip"], color="#1b8a5a", lw=1.8, label="$P_{\\mathrm{irr,slip}}$ (M2 滑移不可逆)")
    ax.plot(tm_ms, b_rat["p_air_relax"], color="#2b6cb0", lw=1.6, ls="--", label="$P_{\\mathrm{air,relax}}$ (非负弛豫)")
    ax.plot(tm_ms, b_rat["p_act_leak"], color="#d95f02", lw=1.5, ls="-.", label="$P_{\\mathrm{act,leak}}$ (活性加权)")
    ax.plot(tm_ms, b_rat["p_load_coupling"], color="#7b5589", lw=1.4, label="$P_{\\mathrm{load,coup}}=-\\frac{1}{2}\\ell_b s^2 \\dot N$")
    ax.axhline(0, color="gray", lw=0.7)
    ax.set_xlabel("周期内时间 (ms)")
    ax.set_ylabel("瞬时功率 (W)")
    ax.set_title("A. 改进装置名义单周期接口四项功率分解（Rational $\\delta_s=2\\,\\mu$m）")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.0, loc="upper left")

    ax = axes[1]
    cyc_rows = [r for r in budget_rows if r["regime_type"] == "4a_unloading_recontact_1cycle"]
    terms = ["w_fric_mj", "w_irr_slip_mj", "w_air_relax_mj", "w_act_leak_mj", "w_load_coupling_mj", "de_s_mj"]
    term_labels = ["$W_{\\mathrm{fric}}$", "$W_{\\mathrm{irr,slip}}$", "$W_{\\mathrm{air}}$", "$W_{\\mathrm{act}}$", "$W_{\\mathrm{load}}$", "$\\Delta E_s$"]
    x_pos = np.arange(len(terms))
    width = 0.25
    colors = {"rational": "#d95f02", "hermite": "#1b8a5a", "step": "#2b6cb0"}
    for idx, mode in enumerate(("rational", "hermite", "step")):
        match = [r for r in cyc_rows if r["activity_mode"] == mode]
        if not match:
            continue
        r = match[0]
        vals = [r[k] for k in terms]
        ax.bar(x_pos + (idx - 1) * width, vals, width=width, color=colors[mode], alpha=0.88,
               label=f"{mode} (闭合误差 {r['iface_closure_rel_err']:.1e})")
    ax.axhline(0, color="gray", lw=0.8)
    ax.set_xticks(x_pos)
    ax.set_xticklabels(term_labels)
    ax.set_ylabel("单周期能量 (mJ)")
    ax.set_title("B. 三种接触活性下接口耗散与储能收支对比")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(fontsize=8.2)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig2_v4_energy_dissipation_budget.png", dpi=180)
    plt.close(fig)

    # Figure 3: M1 vs M2 synthetic dash profiles + constitutive period sensitivity
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 5.0), dpi=170)
    ax = axes[0]
    profs = m1m2_profs["rational_2um"]
    for law, col, ls in (("M1_wear", "#111111", "-"), ("M2_irr_slip", "#d95f02", "--"), ("M2_nonneg_total", "#2b6cb0", ":")):
        xs_mm, yn = profs[law]
        x0 = xs_mm[0]
        sel = (xs_mm - x0) <= 15.0
        ax.plot(xs_mm[sel] - x0, yn[sel], color=col, ls=ls, lw=1.8, label=law)
    ax.set_xlabel("沿程距离 (mm)")
    ax.set_ylabel("归一化光学反射剖面")
    ax.set_title("A. M1 磨耗律与 M2 耗散律合成虚线对比（Rational $\\delta_s=2\\,\\mu$m）")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.5)

    ax = axes[1]
    labels = [r["case"].replace("nominal_", "").replace("_", "\n") for r in app_rows[:5]]
    periods = [r["period_ms"] if r["period_ms"] is not None else 0.0 for r in app_rows[:5]]
    gaps = [r["peak_gap_um"] for r in app_rows[:5]]
    xp = np.arange(len(labels))
    bars = ax.bar(xp - 0.18, periods, width=0.35, color="#1b8a5a", label="周期 $T$ (ms)")
    ax2 = ax.twinx()
    ax2.bar(xp + 0.18, gaps, width=0.35, color="#2b6cb0", alpha=0.82, label="峰值间隙 ($\\mu$m)")
    ax.set_xticks(xp)
    ax.set_xticklabels(labels, fontsize=8.0)
    ax.set_ylabel("跳跃周期 (ms)", color="#1b8a5a")
    ax2.set_ylabel("峰值间隙 ($\\mu$m)", color="#2b6cb0")
    ax.set_title("B. 接触平滑尺度与步阶活性对装置名义周期虚线的影响")
    ax.grid(axis="y", alpha=0.2)
    l1, lb1 = ax.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax.legend(l1 + l2, lb1 + lb2, loc="upper right", fontsize=8.2)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig3_m1_vs_m2_and_constitutive_dashes.png", dpi=180)
    plt.close(fig)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("[1/5] Analytical effective friction sweep...")
    sweep_rows = run_effective_friction_sweep()
    save_csv(OUT_DIR / "effective_friction_sweep.csv", sweep_rows)

    print("[2/5] Dynamic locked E2 verification...")
    locked_rows = run_locked_e2_dynamic_verification()
    save_csv(OUT_DIR / "locked_e2_dynamic_verification.csv", locked_rows)

    print("[3/5] Apparatus constitutive comparison...")
    app_rows, cached_app = run_apparatus_constitutive_comparison()
    save_csv(OUT_DIR / "apparatus_constitutive_comparison.csv", app_rows)

    print("[4/5] 5-regime energy & bristle storage/dissipation budget...")
    budget_rows, cycle_plot_data = run_energy_budget_regimes(cached_app)
    save_csv(OUT_DIR / "energy_budget_regimes.csv", budget_rows)

    print("[5/5] M1 vs M2 synthetic dash comparison & Eq(6)/Eq(10) v4 check...")
    m1m2_rows, m1m2_profs = run_m1_vs_m2_dash_comparison(cached_app)
    save_csv(OUT_DIR / "m1_vs_m2_dash_comparison.csv", m1m2_rows)
    eq_rows = run_eq6_eq10_v4_check()
    save_csv(OUT_DIR / "eq6_eq10_v4_check.csv", eq_rows)

    plot_figures(sweep_rows, locked_rows, app_rows, budget_rows, cycle_plot_data, m1m2_profs)

    summary = {
        "locked_e2_verification": locked_rows,
        "apparatus_constitutive_comparison": app_rows,
        "energy_budget_regimes": budget_rows,
        "m1_vs_m2_dash_comparison": m1m2_rows,
        "eq6_eq10_v4_check": eq_rows,
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Done. Wrote outputs to {OUT_DIR}")


if __name__ == "__main__":
    main()
