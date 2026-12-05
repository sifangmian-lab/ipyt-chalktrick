"""v4 experimental deductions, 16-state linear stability audit & compliant-grip dash map.

Outputs to simulations/V4_全量重算v3对照_2026-12-05/experiment_deductions/:
  - eq7_steady_equilibrium_v4.csv
  - eq6_b2_startup_ramp_v4.csv
  - eq10_allpass_phase_v4.csv
  - eq14_speed_eigenvalues_v4.csv
  - eq14_param_stability_v4.csv
  - s6b_v4_compliant_window.csv
  - summary.json
"""
from __future__ import annotations

import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

CODE_DIR = Path(__file__).resolve().parent
ROOT = CODE_DIR.parent
sys.path.insert(0, str(CODE_DIR))

from v3_experiment_deductions import steady_mu_and_slope  # noqa: E402
from v3_recalculate import E1, save_rows  # noqa: E402
from v4_model import V4Model, V4Parameters, integrate_v4  # noqa: E402


DEFAULT_OUT = ROOT / "simulations" / "V4_全量重算v3对照_2026-12-05" / "experiment_deductions"
BASE = V4Parameters()


def steady_equilibrium_angle_v4(p: V4Parameters) -> tuple[V4Parameters, V4Model, float, float, float]:
    """Find exact pin-grip (tau0=0) steady-sliding equilibrium angle theta0 under v4 finite-R & bending."""
    mu0, dmu = steady_mu_and_slope(p.board_speed_m_s, p.mu_s, p.mu_k, p.stribeck_speed_m_s)

    def residual(angle_deg: float) -> float:
        p_try = replace(p, angle_deg=angle_deg, mu_s=100.0, steady_init=False)
        m_try = V4Model(p_try)
        return m_try.initial_s0 - mu0

    theta_eq_deg = float(brentq(residual, 1.0, 75.0, xtol=1e-10))
    p_eq = replace(p, angle_deg=theta_eq_deg, steady_init=True)
    model = V4Model(p_eq)
    net_f, net_tau, net_modal, sdot = model.loads(model.initial, p_eq.board_speed_m_s)
    if (
        np.linalg.norm(net_f) > 1e-8
        or abs(net_tau) > 1e-9
        or abs(net_modal) > 1e-9
        or np.max(np.abs(sdot)) > 1e-10
    ):
        raise RuntimeError(f"v4 steady equilibrium failed: F={net_f}, tau={net_tau}, modal={net_modal}")
    return p_eq, model, float(np.radians(theta_eq_deg)), mu0, dmu


def numerical_jacobian_v4(model: V4Model, eps_scale: float = 1.0) -> np.ndarray:
    """Central-difference 16x16 Jacobian of V4Model.rhs around steady-sliding initial state."""
    x0 = model.initial.copy()
    n = len(x0)
    J = np.zeros((n, n), dtype=float)
    steps = np.full(n, 1e-8 * eps_scale)
    steps[4:8] = 1e-7 * eps_scale
    steps[6] = 1e-6 * eps_scale
    steps[8:] = 1e-7 * eps_scale
    u0 = model.p.board_speed_m_s
    for j in range(n):
        dx = np.zeros(n)
        dx[j] = steps[j]
        fp = np.asarray(model.rhs(0.0, x0 + dx, board_speed_override=u0), dtype=float)
        fm = np.asarray(model.rhs(0.0, x0 - dx, board_speed_override=u0), dtype=float)
        J[:, j] = (fp - fm) / (2.0 * steps[j])
    return J


def analyze_mode_v4(model: V4Model, mu0: float, J: np.ndarray) -> dict:
    """Analyze eigenvalues & modal loop work of the active (9x9) physical block of J."""
    lead = model.lead_idx
    active_idx = list(range(8)) + [8 + lead]
    A = J[np.ix_(active_idx, active_idx)]
    eigvals, eigvecs = np.linalg.eig(A)
    order = np.argsort(-eigvals.real)
    eigvals = eigvals[order]
    eigvecs = eigvecs[:, order]

    top = eigvals[0]
    osc_idx = [i for i, ev in enumerate(eigvals) if ev.imag > 1e-2]
    if osc_idx:
        # Pick the oscillatory mode with largest real part (most unstable / least damped)
        idx = osc_idx[0]
        ev = eigvals[idx]
        vec = eigvecs[:, idx]
        freq_hz = float(ev.imag / (2.0 * np.pi))
        period_ms = float(1e3 / freq_hz)
        wavelength_mm = float(model.p.board_speed_m_s * 1e3 / freq_hz)
        # Tip / leading contact perturbation u_T, h_T
        th0 = float(model.initial[2])
        q0 = float(model.initial[3])
        s_th, c_th = np.sin(th0), np.cos(th0)
        rx, ry, xq, yq, _ = model._point_scalar(
            model.zetas[lead], model.offsets[lead], model.phis[lead], model.slopes[lead], s_th, c_th, q0
        )
        u_t = vec[0] - ry * vec[2] + xq * vec[3]
        h_t = vec[1] + rx * vec[2] + yq * vec[3]
        # Perturbed tangential resistance r = N0 * ds + mu0 * (-kn * h_t - cn * i*w*h_t)
        n_amp = -model.p.kn_n_m * h_t
        r_amp = model.p.preload_n * vec[8] + mu0 * n_amp
        norm2 = max(abs(u_t) ** 2 + abs(h_t) ** 2, 1e-30)
        w_r_exact = float(-np.pi * np.imag(r_amp * np.conj(u_t)) / norm2)
        loop_area = float(np.pi * np.imag(h_t * np.conj(u_t)) / norm2)
        tau = model.slip_len / max(model.p.board_speed_m_s, 1e-12) * mu0
        omega_tau = float(ev.imag * tau)
    else:
        ev = top
        freq_hz = 0.0
        period_ms = None
        wavelength_mm = None
        w_r_exact = 0.0
        loop_area = 0.0
        omega_tau = 0.0

    # Also find the low-frequency structural/contact-coupling mode (< 500 Hz) if present
    low_osc = [i for i in osc_idx if eigvals[i].imag / (2.0 * np.pi) < 500.0]
    low_freq = float(eigvals[low_osc[0]].imag / (2.0 * np.pi)) if low_osc else None
    low_real = float(eigvals[low_osc[0]].real) if low_osc else None

    return {
        "max_real_s_inv": float(top.real),
        "lead_imag_rad_s": float(abs(top.imag)),
        "lead_is_real_divergence": bool(top.real > 1e-6 and abs(top.imag) <= 1e-2),
        "osc_real_s_inv": float(ev.real),
        "osc_freq_hz": freq_hz,
        "osc_period_ms": period_ms,
        "pred_wavelength_mm": wavelength_mm,
        "low_freq_mode_hz": low_freq,
        "low_freq_mode_real_s_inv": low_real,
        "omega_tau": omega_tau,
        "n_unstable_eigs": int(np.sum(eigvals.real > 1e-6)),
        "unstable": bool(top.real > 1e-6),
        "w_r_exact_per_m2_n_m": w_r_exact,
        "loop_area_norm": loop_area,
    }


def compute_eq7_table_v4() -> list[dict]:
    """Compare v4 finite-R flexible steady-sliding angle (tau0=0) vs v3 thin-rod eq. (7)."""
    rows = []
    mu_s_e1 = E1["center"]
    for vs_mm_s in (5.0, 10.0, 20.0):
        for load_n in (2.0, 4.0):
            for speed_mm_s in (5.0, 10.0, 20.0, 50.0, 100.0, 200.0):
                p = replace(
                    BASE,
                    mu_s=mu_s_e1,
                    stribeck_speed_m_s=vs_mm_s * 1e-3,
                    preload_n=load_n,
                    board_speed_m_s=speed_mm_s * 1e-3,
                )
                _, model, theta0_v4, mu0, dmu = steady_equilibrium_angle_v4(p)
                weight_factor = 1.0 - (0.5 * model.weight / load_n)
                theta0_v3 = float(np.arctan((load_n * mu0) / (load_n - 0.5 * model.weight)))
                # Numerical sensitivity d(mu_lock)/d(theta_deg) in v4
                dth = 0.05
                m_p = V4Model(replace(p, angle_deg=np.degrees(theta0_v4) + dth, mu_s=10.0, steady_init=False))
                m_m = V4Model(replace(p, angle_deg=np.degrees(theta0_v4) - dth, mu_s=10.0, steady_init=False))
                dmu_ddeg_v4 = (m_p.initial_s0 - m_m.initial_s0) / (2.0 * dth)
                tau_ms = (model.slip_len * mu0 / p.board_speed_m_s) * 1e3
                rows.append({
                    "vs_mm_s": vs_mm_s,
                    "preload_n": load_n,
                    "speed_mm_s": speed_mm_s,
                    "mu_steady": mu0,
                    "theta0_eq_v4_deg": float(np.degrees(theta0_v4)),
                    "theta0_eq_v3_deg": float(np.degrees(theta0_v3)),
                    "theta0_shift_deg": float(np.degrees(theta0_v4 - theta0_v3)),
                    "bend_q0_mm": float(model.initial[3] * 1e3),
                    "dmu_lock_per_deg_v4": float(dmu_ddeg_v4),
                    "lugre_tau_ms": float(tau_ms),
                })
    return rows


def compute_eq6_b2_startup_v4() -> list[dict]:
    """Compare closed-form eq. (6) vs 4-DOF flexible & rigid-beam stiff-clamped v4 ODE."""
    rows = []
    mu_s_e1 = E1["center"]
    for speed_mm_s in (5.0, 20.0):
        for sigma0 in (1e4, 1e5, 3e5):
            p = replace(
                BASE,
                mu_s=mu_s_e1,
                preload_n=4.0,
                board_speed_m_s=speed_mm_s * 1e-3,
                sigma0_n_m=sigma0,
            )
            p_eq, _, theta0, mu0, _ = steady_equilibrium_angle_v4(p)
            g0 = p.preload_n * mu0
            ell_m = g0 / sigma0
            tau_s = ell_m / p.board_speed_m_s

            # Damped rigid clamp (kx=ky=1e6, kt=1e3, cx=cy=50, ct=0.05), flexible chalk vs rigid-beam
            res_by_flex = {}
            for fl in (True, False):
                p_stiff = replace(
                    p_eq, kx_n_m=1e6, ky_n_m=1e6, kt_n_m_rad=1e3,
                    cx_ns_m=50.0, cy_ns_m=50.0, ct_nms_rad=0.05,
                    flexible=fl, steady_init=True,
                )
                m_stiff = V4Model(p_stiff)
                y0 = m_stiff.initial.copy()
                y0[8:] = 0.0  # Zero initial tangential load R_i = 0
                horizon = max(4.5 * tau_s, 0.004)
                sol = solve_ivp(
                    m_stiff.rhs, (0.0, horizon), y0, method="LSODA",
                    rtol=1e-9, atol=1e-11, max_step=max(horizon / 1000.0, 2e-5), dense_output=True,
                )
                t = np.linspace(0.0, horizon, 3001)
                obs = m_stiff.sample_all(t, sol.sol(t))
                # Spatial density M2(xi) = m2_rate / |v_slip|, normalized by G0
                v_abs = np.maximum(np.abs(obs["lead_v_slip"]), 1e-9)
                m2_dens_norm = obs["m2_rate_tot"] / (v_abs * g0)
                res_by_flex[fl] = (obs["xi_lead"], obs["resistance_tot"], obs["normal_tot"], m2_dens_norm)

            for mult in (0.25, 0.5, 1.0, 2.0, 3.0):
                s_target = mult * ell_m
                eq6_r = float(1.0 - np.exp(-mult))
                eq6_m2 = float((1.0 - np.exp(-mult)) ** 2)
                vals = {}
                for fl, tag in ((True, "flex"), (False, "rigid_beam")):
                    xi, res, norm, m2_dens = res_by_flex[fl]
                    if s_target <= xi[-1]:
                        idx = min(max(int(np.searchsorted(xi, s_target)), 1), len(xi) - 1)
                        frac = (s_target - xi[idx - 1]) / max(xi[idx] - xi[idx - 1], 1e-30)
                        r_v = float(res[idx - 1] + frac * (res[idx] - res[idx - 1]))
                        m2_v = float(m2_dens[idx - 1] + frac * (m2_dens[idx] - m2_dens[idx - 1]))
                        m1_v = float(norm[idx - 1] + frac * (norm[idx] - norm[idx - 1])) / p.preload_n
                    else:
                        r_v = m2_v = m1_v = float("nan")
                    vals[f"{tag}_R_over_G0"] = r_v / g0
                    vals[f"{tag}_M2_over_I0"] = m2_v
                    vals[f"{tag}_M1_over_I0"] = m1_v
                rows.append({
                    "speed_mm_s": speed_mm_s,
                    "sigma0_n_m": sigma0,
                    "ell_um": ell_m * 1e6,
                    "tau_ms": tau_s * 1e3,
                    "s_over_ell": mult,
                    "s_um": s_target * 1e6,
                    "eq6_R_over_G0": eq6_r,
                    "eq6_M2_over_I0": eq6_m2,
                    **vals,
                })
    return rows


def compute_eq10_phase_v4() -> list[dict]:
    rows = []
    mu_s_e1 = E1["center"]
    for speed_mm_s in (5.0, 10.0, 20.0, 50.0, 100.0, 500.0):
        mu0, _ = steady_mu_and_slope(speed_mm_s * 1e-3, mu_s_e1, BASE.mu_k, BASE.stribeck_speed_m_s)
        tau_s = (4.0 / BASE.sigma0_n_m * mu0) / (speed_mm_s * 1e-3)
        for freq_hz in (50.0, 100.0, 200.0, 400.0, 800.0):
            omega_tau = 2.0 * np.pi * freq_hz * tau_s
            phase_deg = float(-2.0 * np.degrees(np.arctan(omega_tau)))
            lag_um = float((-phase_deg / 360.0) * (speed_mm_s / freq_hz) * 1e3)
            rows.append({
                "speed_mm_s": speed_mm_s,
                "freq_hz": freq_hz,
                "mu_steady": mu0,
                "tau_ms": tau_s * 1e3,
                "omega_tau": omega_tau,
                "phase_lag_deg": phase_deg,
                "peak_shift_um": lag_um,
            })
    return rows


def compute_stability_scans_v4() -> tuple[list[dict], list[dict], float]:
    speed_rows = []
    param_rows = []
    max_jac_rel_diff = 0.0
    speeds_mm_s = np.array([
        1.0, 2.0, 3.0, 5.0, 7.071, 10.0, 15.0, 20.0, 30.0, 50.0,
        75.0, 100.0, 150.0, 200.0, 300.0, 500.0, 750.0, 1000.0,
    ])

    # 1. Legacy v3-support parameter sets (pin grip kt=0, ky=1e6, N0=4 N)
    for param_set, mu_s_val in (("v4_legacy_mu062", BASE.mu_s), ("v4_legacy_E1_mu0686", E1["center"])):
        for u_mm in speeds_mm_s:
            p = replace(BASE, mu_s=mu_s_val, board_speed_m_s=float(u_mm) * 1e-3)
            _, model, theta0, mu0, dmu = steady_equilibrium_angle_v4(p)
            J1 = numerical_jacobian_v4(model, eps_scale=1.0)
            J2 = numerical_jacobian_v4(model, eps_scale=0.2)
            jac_diff = float(np.max(np.abs(J1 - J2)) / max(np.max(np.abs(J1)), 1.0))
            max_jac_rel_diff = max(max_jac_rel_diff, jac_diff)
            info = analyze_mode_v4(model, mu0, J1)
            regime = "MechA_Stribeck" if abs(dmu) * p.preload_n > 1e-2 else "MechB_HighSpeedPlateau"
            speed_rows.append({
                "param_set": param_set,
                "speed_mm_s": float(u_mm),
                "mu_steady": mu0,
                "theta0_eq_deg": float(np.degrees(theta0)),
                "regime": regime,
                "jacobian_step_rel_diff": jac_diff,
                **info,
            })

    # 2. Upgraded v4 compliant-grip apparatus regime (kx=150, ky=6000, kt=0.18, N0=0.45 N, theta=42.5 deg)
    p_app_base = V4Parameters(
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
        mu_s=E1["center"],
        mu_k=0.51,
        stribeck_speed_m_s=0.01,
        slip_len_m=90e-6,
        young_pa=3.0e9,
        bend_zeta=0.04,
        activity_mode="rational",
        steady_init=True,
    )
    for u_mm in speeds_mm_s:
        if u_mm < 5.0:
            continue
        p = replace(p_app_base, board_speed_m_s=float(u_mm) * 1e-3)
        model = V4Model(p)
        mu0, dmu = steady_mu_and_slope(p.board_speed_m_s, p.mu_s, p.mu_k, p.stribeck_speed_m_s)
        J1 = numerical_jacobian_v4(model, eps_scale=1.0)
        info = analyze_mode_v4(model, mu0, J1)
        speed_rows.append({
            "param_set": "v4_apparatus_compliant",
            "speed_mm_s": float(u_mm),
            "mu_steady": mu0,
            "theta0_eq_deg": p.angle_deg,
            "regime": "CompliantGrip_Apparatus",
            "jacobian_step_rel_diff": 0.0,
            **info,
        })

    # 3. Parameter sensitivity sweeps at 10 & 500 mm/s (legacy) and (ky x kt) sweep (apparatus)
    for speed_mm_s in (10.0, 500.0):
        for kn in (2e3, 2e4, 1e5, 2e5, 5e5, 2e6):
            for cn in (0.1, 1.0, 10.0):
                p = replace(BASE, mu_s=E1["center"], board_speed_m_s=speed_mm_s * 1e-3, kn_n_m=kn, cn_ns_m=cn)
                _, model, theta0, mu0, _ = steady_equilibrium_angle_v4(p)
                info = analyze_mode_v4(model, mu0, numerical_jacobian_v4(model))
                param_rows.append({
                    "scan": "legacy_kn_cn", "speed_mm_s": speed_mm_s,
                    "kx_n_m": p.kx_n_m, "ky_n_m": p.ky_n_m, "kt_n_m_rad": 0.0,
                    "kn_n_m": kn, "cn_ns_m": cn, "young_pa": p.young_pa,
                    "theta0_eq_deg": float(np.degrees(theta0)), **info,
                })
    for young in (0.75e9, 1.5e9, 3.0e9, 6.0e9, 12.0e9):
        p = replace(BASE, mu_s=E1["center"], board_speed_m_s=0.50, young_pa=young)
        _, model, theta0, mu0, _ = steady_equilibrium_angle_v4(p)
        info = analyze_mode_v4(model, mu0, numerical_jacobian_v4(model))
        param_rows.append({
            "scan": "legacy_young", "speed_mm_s": 500.0,
            "kx_n_m": p.kx_n_m, "ky_n_m": p.ky_n_m, "kt_n_m_rad": 0.0,
            "kn_n_m": p.kn_n_m, "cn_ns_m": p.cn_ns_m, "young_pa": young,
            "theta0_eq_deg": float(np.degrees(theta0)), **info,
        })
    for ky in (1000.0, 2000.0, 6000.0, 2e4, 2e5, 1e6):
        for kt in (0.02, 0.18, 1.5, 1000.0):
            p = replace(p_app_base, ky_n_m=ky, kt_n_m_rad=kt)
            model = V4Model(p)
            mu0, _ = steady_mu_and_slope(p.board_speed_m_s, p.mu_s, p.mu_k, p.stribeck_speed_m_s)
            info = analyze_mode_v4(model, mu0, numerical_jacobian_v4(model))
            param_rows.append({
                "scan": "apparatus_ky_kt", "speed_mm_s": 500.0,
                "kx_n_m": p.kx_n_m, "ky_n_m": ky, "kt_n_m_rad": kt,
                "kn_n_m": p.kn_n_m, "cn_ns_m": p.cn_ns_m, "young_pa": p.young_pa,
                "theta0_eq_deg": p.angle_deg, **info,
            })

    return speed_rows, param_rows, max_jac_rel_diff


def compute_s6b_v4_compliant_window() -> list[dict]:
    """10x10 Angle-Friction periodic-dash phase map under v4 compliant grip."""
    angles = (15.0, 20.0, 25.0, 30.0, 35.0, 40.0, 42.5, 45.0, 50.0, 55.0)
    mus = (0.30, 0.38, 0.45, 0.52, 0.60, 0.68626, 0.75, 0.82, 0.90, 1.00)
    ratio = 0.68626 / 0.51
    rows = []
    dt_out = 2e-5
    horizon = 0.24
    t_eval = np.arange(0.0, horizon + 1e-12, dt_out)
    def div_angle(_, st):
        return 1.45 - abs(float(st[2]))

    def div_bend(_, st):
        return 0.018 - abs(float(st[3]))

    div_angle.terminal = True
    div_angle.direction = -1
    div_bend.terminal = True
    div_bend.direction = -1

    for idx_ang, ang in enumerate(angles):
        print(f"  [S6b v4 compliant] angle={ang:g} deg ({idx_ang + 1}/{len(angles)}) ...", flush=True)
        for mu_s in mus:
            p = V4Parameters(
                angle_deg=ang,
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
                mu_s=mu_s,
                mu_k=mu_s / ratio,
                stribeck_speed_m_s=0.01,
                slip_len_m=90e-6,
                young_pa=3.0e9,
                bend_zeta=0.04,
                activity_mode="rational",
                steady_init=True,
                theta_kick_rad=0.005,
            )
            model = V4Model(p)
            try:
                y0 = model.initial.copy()
                y0[2] += p.theta_kick_rad
                sol = solve_ivp(
                    model.rhs, (0.0, horizon), y0, method="LSODA",
                    events=(div_angle, div_bend), dense_output=True,
                    max_step=20e-6, rtol=1e-6, atol=1e-8,
                )
                if not sol.success or sol.t[-1] < horizon - 1e-6:
                    status = "diverged"
                    cycles, period_ms, cv, pitch_mm, max_gap, n_max = 0, float("nan"), float("nan"), float("nan"), float("nan"), float("nan")
                else:
                    st = sol.sol(t_eval)
                    obs = model.sample_all(t_eval, st)
                    keep = t_eval >= 0.5 * horizon
                    g = obs["gap_min"][keep]
                    tk = t_eval[keep]
                    n_max = float(obs["normal_tot"][keep].max())
                    max_gap = float(g.max())
                    if not np.isfinite(n_max) or np.max(np.abs(st[2, keep])) > 1.45:
                        status = "diverged"
                        cycles, period_ms, cv, pitch_mm = 0, float("nan"), float("nan"), float("nan")
                    else:
                        up = np.flatnonzero((g[:-1] <= 0.0) & (g[1:] > 0.0))
                        down = np.flatnonzero((g[:-1] > 0.0) & (g[1:] <= 0.0))
                        lo = tk[up] - g[up] * (tk[up + 1] - tk[up]) / (g[up + 1] - g[up])
                        td = tk[down] - g[down] * (tk[down + 1] - tk[down]) / (g[down + 1] - g[down])
                        ends = np.searchsorted(td, lo)
                        valid = ends < td.size
                        lo, td = lo[valid], td[ends[valid]]
                        fl = (td - lo) >= 80e-6
                        lo = lo[fl]
                        cycles = int(lo.size)
                        if cycles >= 4:
                            per = np.diff(lo)
                            period_ms = float(np.median(per) * 1e3)
                            cv = float(np.std(per) / np.mean(per))
                            pitch_mm = 0.50 * period_ms
                            status = "periodic_dash" if (cv < 0.05 and n_max < 35.0 and max_gap > 20e-6) else "irregular_bounce"
                        elif cycles == 0 and n_max < 35.0:
                            status = "steady_contact"
                            period_ms, cv, pitch_mm = float("nan"), float("nan"), float("nan")
                        else:
                            status = "irregular_bounce"
                            period_ms, cv, pitch_mm = float("nan"), float("nan"), float("nan")
            except Exception:
                status = "diverged"
                cycles, period_ms, cv, pitch_mm, max_gap, n_max = 0, float("nan"), float("nan"), float("nan"), float("nan"), float("nan")
            rows.append({
                "angle_deg": ang,
                "mu_s": mu_s,
                "mu_k": mu_s / ratio,
                "status": status,
                "cycles": cycles,
                "period_ms": period_ms,
                "period_cv": cv,
                "pitch_mm": pitch_mm,
                "max_gap_mm": max_gap * 1e3 if np.isfinite(max_gap) else float("nan"),
                "max_normal_n": n_max,
            })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--eq6-only", action="store_true")
    args = parser.parse_args()
    outdir = args.outdir
    outdir.mkdir(parents=True, exist_ok=True)

    if args.eq6_only:
        eq6 = compute_eq6_b2_startup_v4()
        save_rows(outdir / "eq6_b2_startup_ramp_v4.csv", eq6)
        print(f"Updated eq6_b2_startup_ramp_v4.csv ({len(eq6)} rows).", flush=True)
        return

    print("[v4 deductions] Eq. 7 steady equilibrium ...", flush=True)
    eq7 = compute_eq7_table_v4()
    print("[v4 deductions] Eq. 6 B2 startup ramp ...", flush=True)
    eq6 = compute_eq6_b2_startup_v4()
    print("[v4 deductions] Eq. 10 all-pass phase ...", flush=True)
    eq10 = compute_eq10_phase_v4()
    print("[v4 deductions] Eq. 14 16-state linear stability scans ...", flush=True)
    speed_rows, param_rows, max_jac_diff = compute_stability_scans_v4()
    print("[v4 deductions] S6b v4 compliant-grip 10x10 dash window ...", flush=True)
    s6b_v4 = compute_s6b_v4_compliant_window()

    save_rows(outdir / "eq7_steady_equilibrium_v4.csv", eq7)
    save_rows(outdir / "eq6_b2_startup_ramp_v4.csv", eq6)
    save_rows(outdir / "eq10_allpass_phase_v4.csv", eq10)
    save_rows(outdir / "eq14_speed_eigenvalues_v4.csv", speed_rows)
    save_rows(outdir / "eq14_param_stability_v4.csv", param_rows)
    save_rows(outdir / "s6b_v4_compliant_window.csv", s6b_v4)

    summary = {
        "max_jacobian_step_rel_diff": max_jac_diff,
        "eq7_rows": len(eq7),
        "eq6_rows": len(eq6),
        "eq10_rows": len(eq10),
        "eq14_speed_rows": len(speed_rows),
        "eq14_param_rows": len(param_rows),
        "s6b_v4_counts": {
            st: sum(1 for r in s6b_v4 if r["status"] == st)
            for st in dict.fromkeys(r["status"] for r in s6b_v4)
        },
        "v4_legacy_E1_speed_highlights": [
            {k: r[k] for k in ("speed_mm_s", "theta0_eq_deg", "max_real_s_inv", "osc_freq_hz", "unstable", "regime")}
            for r in speed_rows
            if r["param_set"] == "v4_legacy_E1_mu0686" and r["speed_mm_s"] in (5.0, 10.0, 20.0, 50.0, 200.0, 500.0, 1000.0)
        ],
        "v4_apparatus_speed_highlights": [
            {k: r[k] for k in ("speed_mm_s", "max_real_s_inv", "osc_freq_hz", "low_freq_mode_hz", "low_freq_mode_real_s_inv", "unstable")}
            for r in speed_rows
            if r["param_set"] == "v4_apparatus_compliant" and r["speed_mm_s"] in (5.0, 10.0, 20.0, 50.0, 200.0, 500.0, 1000.0)
        ],
    }
    (outdir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
