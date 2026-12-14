"""P0-3: Initiation basin of attraction, cold-start ramps, hysteresis, Poincare/Floquet & one-sided Jacobian audit.

Covers Review Report Item 01.
Outputs to simulations/V4_P0_起振吸引域与分岔审计_2026-12-15/.
"""
from __future__ import annotations

import csv
from dataclasses import replace
import json
import os
from pathlib import Path
import shutil
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.integrate import solve_ivp

CODE_DIR = Path(__file__).resolve().parent
ROOT = CODE_DIR.parent
sys.path.insert(0, str(CODE_DIR))

from v4_model import V4Model, V4Parameters, integrate_v4  # noqa: E402
from v4_p0_energy_friction_audit import app_nominal_params, extract_periodic_stats  # noqa: E402

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

OUT_DIR = ROOT / "simulations" / "V4_P0_起振吸引域与分岔审计_2026-12-15"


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


def load_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def import_cpp_outputs(cpp_dir: Path) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for fname in (
        "basin_1d_rays.csv",
        "basin_2d_contact_preserving.csv",
        "basin_2d_raw_kick.csv",
        "separatrix_bisection.csv",
        "hysteresis_continuation.csv",
    ):
        src = cpp_dir / fname
        if src.exists():
            shutil.copy2(src, OUT_DIR / fname)


def run_cold_start_ramps() -> list[dict]:
    rows = []
    for mode in ("rational", "hermite"):
        # 1. Sudden step-start at U=0.50 m/s from static/zero-bristle contact (s_i = 0)
        vp_nom = app_nominal_params(activity_mode=mode, theta_kick_rad=0.0)
        m_nom = V4Model(vp_nom)
        y_zero_s = m_nom.initial.copy()
        y_zero_s[8:] = 0.0
        sol_step, _, _ = integrate_v4(
            m_nom, max_step=8e-6, rtol=1e-8, horizon=0.48,
            stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
            initial_state=y_zero_s,
        )
        t = np.arange(0.0, 0.48 + 1e-12, 1e-5)
        obs = m_nom.sample_all(t, sol_step.sol(t))
        st_step = extract_periodic_stats(t, obs, settled_from=0.30)
        st_step.pop("liftoff_times", None)
        st_step.pop("touchdown_times", None)
        rows.append({
            "activity_mode": mode,
            "scenario": "step_start_0p50_from_zero_bristle",
            "ramp_time_s": 0.0,
            "omega_pert_rad_s": 0.0,
            "initial_gap_um": float(obs["gap_min"][0] * 1e6),
            **st_step,
        })

        # 2. Smooth speed ramps U: 0.005 -> 0.50 m/s over T_ramp = 0.02, 0.10, 0.30 s (in-contact start)
        for t_ramp in (0.02, 0.10, 0.30):
            for omega_pert in (0.0, 1e-3):
                vp_low = app_nominal_params(activity_mode=mode, board_speed_m_s=0.005, theta_kick_rad=0.0)
                m_low = V4Model(vp_low)
                y0 = m_low.initial.copy()
                y0[6] = omega_pert
                horizon = t_ramp + 0.38

                def speed_fn(tc: float, tr: float = t_ramp) -> float:
                    if tc >= tr:
                        return 0.50
                    s = tc / tr
                    return 0.005 + (0.50 - 0.005) * (s * s * (3.0 - 2.0 * s))

                sol_r, _, _ = integrate_v4(
                    m_nom, max_step=10e-6, rtol=1e-7, horizon=horizon,
                    stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
                    initial_state=y0, board_speed_fn=speed_fn,
                )
                tr_grid = np.arange(0.0, horizon + 1e-12, 2e-5)
                obs_r = m_nom.sample_all(tr_grid, sol_r.sol(tr_grid))
                st_r = extract_periodic_stats(tr_grid, obs_r, settled_from=t_ramp + 0.20)
                st_r.pop("liftoff_times", None)
                st_r.pop("touchdown_times", None)
                rows.append({
                    "activity_mode": mode,
                    "scenario": f"smooth_ramp_0p005_to_0p50",
                    "ramp_time_s": t_ramp,
                    "omega_pert_rad_s": omega_pert,
                    "initial_gap_um": float(obs_r["gap_min"][0] * 1e6),
                    **st_r,
                })
    return rows


def min_gap_scalar(model: V4Model, state: np.ndarray) -> float:
    s_th, c_th = np.sin(state[2]), np.cos(state[2])
    q = float(state[3])
    g_min = 1e9
    for i in range(model.n_contacts):
        _, ry, _, _, _ = model._point_scalar(
            model.zetas[i], model.offsets[i], model.phis[i], model.slopes[i], s_th, c_th, q
        )
        g = float(state[1]) + ry
        if g < g_min:
            g_min = g
    return g_min


def project_to_sigma(model: V4Model, state: np.ndarray) -> np.ndarray:
    """Enforce exact g_min(state) = 0 on Poincare section Sigma by solving yc analytically."""
    st = np.asarray(state, dtype=float).copy()
    g = min_gap_scalar(model, st)
    st[1] -= g
    return st


def poincare_return(model: V4Model, x_sigma: np.ndarray, t_guess: float) -> tuple[np.ndarray, float, float]:
    """Integrate one period from Sigma (g_min=0, g_dot>0) back to next upward crossing of Sigma."""
    t_mid = 0.45 * t_guess
    sol1 = solve_ivp(
        model.rhs, (0.0, t_mid), x_sigma, method="LSODA",
        rtol=1e-10, atol=1e-12, max_step=5e-6,
    )
    if not sol1.success:
        raise RuntimeError(f"Poincare leg1 failed: {sol1.message}")

    def liftoff_ev(_t, st):
        return min_gap_scalar(model, st)

    liftoff_ev.direction = 1
    liftoff_ev.terminal = True

    sol2 = solve_ivp(
        model.rhs, (t_mid, 1.8 * t_guess), sol1.y[:, -1], method="LSODA",
        events=[liftoff_ev], rtol=1e-10, atol=1e-12, max_step=5e-6, dense_output=True,
    )
    if not sol2.success or sol2.t_events[0].size == 0:
        raise RuntimeError("Poincare return crossing not found")
    t_hit = float(sol2.t_events[0][0])
    x_hit = sol2.y_events[0][0].copy()
    # Record min gap & touchdown normal speed over leg2 for grazing check
    ts = np.linspace(t_mid, t_hit, 400)
    obs = model.sample_all(ts, sol2.sol(ts))
    min_g = float(obs["gap_min"].min())
    return x_hit, t_hit, min_g


def run_poincare_floquet_branch() -> tuple[list[dict], list[dict]]:
    branch_rows = []
    conv_rows = []

    # Step down along the periodic branch from 0.60 down to fold extinction
    speeds = [0.60, 0.55, 0.50, 0.45, 0.40, 0.35, 0.32, 0.30, 0.29, 0.28, 0.27, 0.26, 0.25]
    vp_ref = app_nominal_params(activity_mode="rational", board_speed_m_s=0.50)
    m_ref = V4Model(vp_ref)

    # Seed on 0.60 m/s
    vp_seed = replace(vp_ref, board_speed_m_s=0.60, theta_kick_rad=0.005)
    m_seed = V4Model(vp_seed)
    sol_seed, _, _ = integrate_v4(
        m_seed, max_step=6e-6, rtol=1e-9, horizon=0.40,
        stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
    )
    cur_state = sol_seed.y[:, -1].copy()

    reduced_idx = [0] + list(range(2, 16))
    eps_vec = np.array([
        1e-6,        # xc
        1e-6, 1e-8,  # theta, q
        1e-5, 1e-5,  # vx, vy
        1e-4, 1e-5,  # omega, wq
        1e-6, 1e-6, 1e-6, 1e-6, 1e-6, 1e-6, 1e-6, 1e-6,  # s0..s7
    ])

    for u in speeds:
        vp_u = replace(vp_ref, board_speed_m_s=u, theta_kick_rad=0.0)
        # Keep fixed nominal apparatus clamp springs, only vary board speed u
        m_u = V4Model(replace(vp_ref, board_speed_m_s=u, theta_kick_rad=0.0))
        # Preserve fixed nominal support0 and spring_preload so it matches physical continuation
        m_u.support0 = m_ref.support0.copy()
        m_u.spring_preload = m_ref.spring_preload.copy()

        sol_u, _, _ = integrate_v4(
            m_u, max_step=6e-6, rtol=1e-9, horizon=0.35,
            stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
            initial_state=cur_state,
        )
        t_grid = np.arange(0.0, 0.35 + 1e-12, 1e-5)
        obs_u = m_u.sample_all(t_grid, sol_u.sol(t_grid))
        stats_u = extract_periodic_stats(t_grid, obs_u, settled_from=0.20)
        lo_times = stats_u.get("liftoff_times")
        if stats_u["regime"] != "periodic_dash" or lo_times is None or len(lo_times) < 5:
            branch_rows.append({
                "speed_m_s": u,
                "regime": stats_u["regime"],
                "period_ms": stats_u["period_ms"],
                "max_gap_um": stats_u["peak_gap_um"],
                "max_normal_n": stats_u["peak_normal_n"],
                "return_err_l2": None,
                "max_floquet_abs": None,
                "lead_floquet_real": None,
                "lead_floquet_imag": None,
                "second_floquet_abs": None,
                "min_penetration_um": None,
            })
            break

        # Record return-map convergence across last few crossings at U=0.50
        crossings = [project_to_sigma(m_u, sol_u.sol(float(tk))) for tk in lo_times[-12:]]
        if abs(u - 0.50) < 1e-9:
            for k in range(1, len(crossings)):
                err_k = float(np.linalg.norm(crossings[k] - crossings[k - 1]))
                per_k = float((lo_times[-12 + k] - lo_times[-12 + k - 1]) * 1e3)
                conv_rows.append({
                    "crossing_idx": k,
                    "time_s": float(lo_times[-12 + k]),
                    "period_ms": per_k,
                    "return_diff_l2": err_k,
                })

        x_star = crossings[-1]
        t_guess = float(stats_u["period_ms"]) * 1e-3
        # Polish fixed point by 2 Picard iterates on Poincare map
        for _ in range(2):
            x_next, t_hit, min_g = poincare_return(m_u, x_star, t_guess)
            x_star = project_to_sigma(m_u, x_next)
            t_guess = t_hit
        x_chk, t_chk, min_g = poincare_return(m_u, x_star, t_guess)
        ret_err = float(np.linalg.norm(x_chk[reduced_idx] - x_star[reduced_idx]))

        # Compute 15x15 Poincare Jacobian DP(x*)
        dp = np.zeros((15, 15), dtype=float)
        ok_jac = True
        for col, idx in enumerate(reduced_idx):
            h = eps_vec[col]
            xp = x_star.copy()
            xp[idx] += h
            xp = project_to_sigma(m_u, xp)
            xm = x_star.copy()
            xm[idx] -= h
            xm = project_to_sigma(m_u, xm)
            try:
                rp, _, _ = poincare_return(m_u, xp, t_guess)
                rm, _, _ = poincare_return(m_u, xm, t_guess)
            except RuntimeError:
                ok_jac = False
                break
            dp[:, col] = (rp[reduced_idx] - rm[reduced_idx]) / (2.0 * h)

        if ok_jac:
            eigs = np.linalg.eigvals(dp)
            order = np.argsort(-np.abs(eigs))
            eigs = eigs[order]
            lead_rho = eigs[0]
            sec_rho = eigs[1]
            branch_rows.append({
                "speed_m_s": u,
                "regime": "periodic_dash",
                "period_ms": t_chk * 1e3,
                "max_gap_um": stats_u["peak_gap_um"],
                "max_normal_n": stats_u["peak_normal_n"],
                "return_err_l2": ret_err,
                "max_floquet_abs": float(abs(lead_rho)),
                "lead_floquet_real": float(lead_rho.real),
                "lead_floquet_imag": float(lead_rho.imag),
                "second_floquet_abs": float(abs(sec_rho)),
                "min_penetration_um": float(-min_g * 1e6),
            })
        else:
            branch_rows.append({
                "speed_m_s": u,
                "regime": "periodic_dash_jac_failed",
                "period_ms": t_chk * 1e3,
                "max_gap_um": stats_u["peak_gap_um"],
                "max_normal_n": stats_u["peak_normal_n"],
                "return_err_l2": ret_err,
                "max_floquet_abs": None,
                "lead_floquet_real": None,
                "lead_floquet_imag": None,
                "second_floquet_abs": None,
                "min_penetration_um": float(-min_g * 1e6),
            })
        cur_state = sol_u.y[:, -1].copy()

    return branch_rows, conv_rows


def run_onesided_jacobian_audit() -> list[dict]:
    rows = []
    speeds = np.unique(np.r_[np.linspace(0.005, 0.05, 16), np.linspace(0.06, 0.65, 34)])
    for mode in ("rational", "hermite"):
        for u in speeds:
            vp = app_nominal_params(activity_mode=mode, board_speed_m_s=float(u), theta_kick_rad=0.0)
            model = V4Model(vp)
            x0 = model.initial.copy()
            lead = model.lead_idx
            active_idx = list(range(8)) + [8 + lead]

            # Build J+ (vy_contact > 0), J- (vy_contact < 0), and Jc (central)
            steps = np.full(16, 1e-8)
            steps[4:8] = 1e-7
            steps[6] = 1e-6
            steps[8:] = 1e-7
            f0 = np.asarray(model.rhs(0.0, x0, board_speed_override=float(u)), dtype=float)
            s_th, c_th = np.sin(x0[2]), np.cos(x0[2])
            rx, _, _, yq, _ = model._point_scalar(
                model.zetas[lead], model.offsets[lead], model.phis[lead], model.slopes[lead], s_th, c_th, x0[3]
            )
            vn_sens = np.zeros(16)
            vn_sens[5] = 1.0
            vn_sens[6] = rx
            vn_sens[7] = yq

            j_plus = np.zeros((16, 16))
            j_minus = np.zeros((16, 16))
            j_cent = np.zeros((16, 16))
            for col in range(16):
                dx = np.zeros(16)
                dx[col] = steps[col]
                fp = np.asarray(model.rhs(0.0, x0 + dx, board_speed_override=float(u)), dtype=float)
                fm = np.asarray(model.rhs(0.0, x0 - dx, board_speed_override=float(u)), dtype=float)
                j_cent[:, col] = (fp - fm) / (2.0 * steps[col])
                if vn_sens[col] > 0.0:
                    j_plus[:, col] = (fp - f0) / steps[col]
                    j_minus[:, col] = (f0 - fm) / steps[col]
                elif vn_sens[col] < 0.0:
                    j_plus[:, col] = (f0 - fm) / steps[col]
                    j_minus[:, col] = (fp - f0) / steps[col]
                else:
                    j_plus[:, col] = j_cent[:, col]
                    j_minus[:, col] = j_cent[:, col]

            def spec_summary(J: np.ndarray) -> tuple[float, float]:
                A = J[np.ix_(active_idx, active_idx)]
                evs = np.linalg.eigvals(A)
                evs = evs[np.argsort(-evs.real)]
                osc = [e for e in evs if e.imag > 1e-2]
                freq = float(osc[0].imag / (2.0 * np.pi)) if osc else 0.0
                return float(evs[0].real), freq

            rp, fp_hz = spec_summary(j_plus)
            rm, fm_hz = spec_summary(j_minus)
            rc, fc_hz = spec_summary(j_cent)
            rows.append({
                "activity_mode": mode,
                "speed_m_s": float(u),
                "max_real_J_plus": rp,
                "osc_freq_J_plus_hz": fp_hz,
                "max_real_J_minus": rm,
                "osc_freq_J_minus_hz": fm_hz,
                "max_real_J_cent": rc,
                "osc_freq_J_cent_hz": fc_hz,
            })
    return rows


def run_python_crosscheck() -> list[dict]:
    rows = []
    vp = app_nominal_params(activity_mode="rational", board_speed_m_s=0.50, theta_kick_rad=0.0)
    m = V4Model(vp)
    cases = [
        ("unperturbed_0", m.initial.copy(), 0.50),
        ("raw_dtheta_0p00010_closed", m.initial.copy(), 0.50),
        ("raw_dtheta_0p005_open", m.initial.copy(), 0.50),
        ("omega0_0p5_closed", m.initial.copy(), 0.50),
        ("omega0_1p5_closed", m.initial.copy(), 0.50),
        ("down_branch_0p35_from_0p50", None, 0.35),
    ]
    cases[1][1][2] += 0.00010
    cases[2][1][2] += 0.005
    cases[3][1][6] = 0.5
    cases[4][1][6] = 1.5

    periodic_050_end = None
    for name, y0, u in cases:
        if name == "down_branch_0p35_from_0p50":
            y0 = periodic_050_end
        m_u = V4Model(replace(vp, board_speed_m_s=u))
        m_u.support0 = m.support0.copy()
        m_u.spring_preload = m.spring_preload.copy()
        sol, _, _ = integrate_v4(
            m_u, max_step=8e-6, rtol=1e-8, horizon=0.48,
            stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
            initial_state=y0,
        )
        if name == "raw_dtheta_0p005_open":
            periodic_050_end = sol.y[:, -1].copy()
        t = np.arange(0.0, 0.48 + 1e-12, 1e-5)
        obs = m_u.sample_all(t, sol.sol(t))
        st = extract_periodic_stats(t, obs, settled_from=0.30)
        st.pop("liftoff_times", None)
        st.pop("touchdown_times", None)
        rows.append({"case": name, "speed_m_s": u, "g0_um": float(obs["gap_min"][0] * 1e6), **st})
    return rows


def plot_figures(
    rays: list[dict],
    b2d_contact: list[dict],
    b2d_raw: list[dict],
    hyst: list[dict],
    branch_rows: list[dict],
    conv_rows: list[dict],
    sep_rows: list[dict],
    jac_rows: list[dict],
) -> None:
    # Figure 1: Basin of attraction (1D omega0 & contact angle + 2D contact-preserving vs raw)
    fig, axes = plt.subplots(2, 2, figsize=(13.2, 9.4), dpi=170)

    ax = axes[0, 0]
    for mode, ray, col, ls, lbl in (
        ("rational", "omega0_rad_s", "#d95f02", "-", "Rational $\\omega_0$ (全程闭缝起振)"),
        ("hermite", "omega0_rad_s", "#1b8a5a", "--", "Hermite $\\omega_0$ (全程闭缝起振)"),
    ):
        sub = sorted([r for r in rays if r["activity_mode"] == mode and r["ray"] == ray], key=lambda x: float(x["param_val"]))
        ax.plot([float(r["param_val"]) for r in sub], [float(r["max_gap_um"]) for r in sub], color=col, ls=ls, lw=2.0, label=lbl)
    ax.axvline(0, color="gray", lw=0.8)
    ax.set_xlabel("初始角速度扰动 $\\omega_0$ (rad/s)，$g_0 = -3.46\\,\\mu$m")
    ax.set_ylabel("后段最大离板间隙 ($\\mu$m)")
    ax.set_title("A. 严格全接触初态下角速度扰动起振阈值")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.2)

    ax = axes[0, 1]
    for ray, col, ls, lbl in (
        ("raw_angle_rad", "#d9534f", "-", "固定质心 $\\Delta\\theta$（$>0.142$ mrad 初始开缝）"),
        ("contact_angle_rad", "#2b6cb0", "--", "保接触同步调 $y_C$（全程 $g_0=-3.46\\,\\mu$m）"),
    ):
        sub = sorted([r for r in rays if r["activity_mode"] == "rational" and r["ray"] == ray], key=lambda x: float(x["param_val"]))
        ax.plot([float(r["param_val"]) * 1e3 for r in sub], [float(r["max_gap_um"]) for r in sub], color=col, ls=ls, lw=2.0, label=lbl)
    ax.axvline(0.142, color="black", ls=":", lw=1.2, label="几何开缝阈值 +0.142 mrad")
    ax.axvline(5.0, color="gold", ls="-.", lw=1.4, label="原名义扰动 +5.0 mrad")
    ax.set_xlabel("初始倾角扰动 $\\Delta\\theta$ (mrad)")
    ax.set_ylabel("后段最大离板间隙 ($\\mu$m)")
    ax.set_title("B. 固定质心与保接触角度扰动起振范围对比")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.0)

    for ax, rows_2d, xkey, ttl, mark_open in (
        (axes[1, 0], b2d_contact, "dtheta_contact_rad", "C. 二维保接触吸引域（100% 格点 $g_0=-3.46\\,\\mu$m）", False),
        (axes[1, 1], b2d_raw, "dtheta_raw_rad", "D. 二维固定质心吸引域（虚线右侧初始即离板）", True),
    ):
        xs = sorted({float(r[xkey]) for r in rows_2d})
        ys = sorted({float(r["omega0_rad_s"]) for r in rows_2d})
        grid = np.zeros((len(ys), len(xs)))
        for r in rows_2d:
            grid[ys.index(float(r["omega0_rad_s"])), xs.index(float(r[xkey]))] = int(r["status"])
        ax.imshow(
            grid, origin="lower", aspect="auto", cmap=plt.cm.colors.ListedColormap(["#d9534f", "#d9dee3", "#1b8a5a", "#f0ad4e"]),
            vmin=0, vmax=3, extent=[min(xs) * 1e3, max(xs) * 1e3, min(ys), max(ys)],
        )
        ax.scatter([0.0], [0.0], marker="*", s=160, color="gold", edgecolor="black", zorder=5, label="无扰动稳滑点 (0, 0)")
        if mark_open:
            ax.axvline(0.142, color="black", ls="--", lw=1.4, label="初始开缝界 +0.142 mrad")
            ax.scatter([5.0], [0.0], marker="o", s=70, color="white", edgecolor="black", zorder=5, label="原名义点 (+5 mrad, 0)")
        ax.set_xlabel("$\\Delta\\theta$ (mrad)")
        ax.set_ylabel("$\\omega_0$ (rad/s)")
        ax.set_title(ttl)
        ax.legend(fontsize=8.0, loc="lower left")

    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig1_basin_of_attraction.png", dpi=180)
    plt.close(fig)

    # Figure 2: Hysteresis continuation (rational & hermite)
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.0), dpi=170)
    for ax, mode, ttl in (
        (axes[0], "rational", "A. 升降速滞回与共存分支（Rational $\\delta_s=2\\,\\mu$m）"),
        (axes[1], "hermite", "B. 升降速滞回与共存分支（Hermite $A=1$）"),
    ):
        styles = [
            ("up_from_contact_fixed_clamp", "#666666", "o-", "从接触态升速（无额外扰动）"),
            ("up_from_contact_tiny_kick", "#2b6cb0", "x--", "从接触态升速（每档 $\\delta\\omega=10^{-3}$）"),
            ("down_from_periodic_fixed_clamp", "#1b8a5a", "s-", "从周期轨道降速（固定夹具零点）"),
            ("fresh_raw_0p005", "#d95f02", "^:", "每档重初始化 (+5 mrad 扰动)"),
        ]
        for br, col, fmt, lbl in styles:
            sub = sorted([r for r in hyst if r["activity_mode"] == mode and r["branch"] == br], key=lambda x: float(x["speed_m_s"]))
            us = [float(r["speed_m_s"]) for r in sub]
            gaps = [float(r["max_gap_um"]) if int(r["status"]) == 2 else 0.0 for r in sub]
            ax.plot(us, gaps, fmt, color=col, ms=3.5, lw=1.7, label=lbl)
        ax.set_xlabel("黑板速度 $U$ (m/s)")
        ax.set_ylabel("稳态周期最大间隙 ($\\mu$m)（0 = 贴板稳滑）")
        ax.set_title(ttl)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8.0, loc="upper left")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig2_hysteresis_continuation.png", dpi=180)
    plt.close(fig)

    # Figure 3: Poincare return error, Floquet multipliers & separatrix dwell
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.6), dpi=170)
    ax = axes[0]
    ax.semilogy([r["crossing_idx"] for r in conv_rows], [max(r["return_diff_l2"], 1e-16) for r in conv_rows], "o-", color="#1b8a5a", lw=1.8)
    ax.set_xlabel("截面对 $\\Sigma$ 连续穿过序号 $k$")
    ax.set_ylabel("相邻返回状态差 $\\|x^{(k)}-x^{(k-1)}\\|_2$")
    ax.set_title("A. $U=0.50$ m/s 庞加莱截面返回收敛")
    ax.grid(alpha=0.25, which="both")

    ax = axes[1]
    ok_b = [r for r in branch_rows if r["max_floquet_abs"] is not None]
    ax.plot([r["speed_m_s"] for r in ok_b], [r["max_floquet_abs"] for r in ok_b], "o-", color="#2b6cb0", lw=1.9, label="主 Floquet 乘子 $|\\rho_{\\max}|$")
    ax.plot([r["speed_m_s"] for r in ok_b], [r["second_floquet_abs"] for r in ok_b], "s--", color="#d95f02", lw=1.5, label="次 Floquet 乘子 $|\\rho_2|$")
    ax.axhline(1.0, color="crimson", ls=":", lw=1.4, label="单位圆 $|\\rho|=1$")
    ax.set_xlabel("黑板速度 $U$ (m/s)")
    ax.set_ylabel("Floquet 乘子模长")
    ax.set_title("B. 周期轨道分支 Floquet 乘子随速度演化")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.0)

    ax = axes[2]
    sep_w = [r for r in sep_rows if r["ray"] == "omega0_pos"]
    w_est = float(sep_w[-1]["val"])
    diffs = [max(abs(float(r["val"]) - w_est), 1e-10) for r in sep_w]
    dwell = [float(r["last_liftoff_ms"]) if float(r["last_liftoff_ms"]) > 0 else 0.0 for r in sep_w]
    ax.scatter(np.log10(diffs), dwell, c=[int(r["status"]) for r in sep_w], cmap="coolwarm", s=38)
    ax.set_xlabel("$\\log_{10}|\\omega_0 - \\omega_{0,c}|$ (rad/s)")
    ax.set_ylabel("末次离板时刻 (ms)（600 ms = 持续振荡）")
    ax.set_title(f"C. $\\omega_0$ 吸引域边界二分（$\\omega_{{0,c}}\\approx {w_est:.4f}$ rad/s）")
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig3_poincare_floquet_separatrix.png", dpi=180)
    plt.close(fig)

    # Figure 4: One-sided Jacobian spectrum at vn=0 kink
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 4.8), dpi=170)
    for ax, mode, ttl in (
        (axes[0], "rational", "A. $v_n=0$ 折点单侧雅可比主特征值实部（Rational）"),
        (axes[1], "hermite", "B. $v_n=0$ 折点单侧雅可比主特征值实部（Hermite）"),
    ):
        sub = [r for r in jac_rows if r["activity_mode"] == mode]
        us = [r["speed_m_s"] for r in sub]
        ax.plot(us, [r["max_real_J_plus"] for r in sub], "-", color="#d9534f", lw=1.8, label="$J_+$ ($v_n>0$, 仅 $k_n$)")
        ax.plot(us, [r["max_real_J_minus"] for r in sub], "--", color="#1b8a5a", lw=1.8, label="$J_-$ ($v_n<0$, 含 $c_n$)")
        ax.plot(us, [r["max_real_J_cent"] for r in sub], ":", color="#2b6cb0", lw=1.8, label="$J_c$ (中心差分)")
        ax.axhline(0.0, color="black", lw=1.0)
        ax.set_xlabel("黑板速度 $U$ (m/s)")
        ax.set_ylabel("$\\max \\mathrm{Re}(\\lambda)$ ($\\mathrm{s}^{-1}$)")
        ax.set_title(ttl)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8.2)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig4_onesided_jacobian_spectrum.png", dpi=180)
    plt.close(fig)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cpp_dir = Path(os.environ.get("TEMP", "/tmp")) / "p0_basin_out"
    print("[1/5] Importing C++ basin & continuation CSVs...")
    import_cpp_outputs(cpp_dir)

    print("[2/5] Running Python cold-start & speed-ramp initiation tests...")
    cold_rows = run_cold_start_ramps()
    save_csv(OUT_DIR / "cold_start_ramps.csv", cold_rows)

    print("[3/5] Running Python Poincare return-map & Floquet branch...")
    branch_rows, conv_rows = run_poincare_floquet_branch()
    save_csv(OUT_DIR / "poincare_floquet_branch.csv", branch_rows)
    save_csv(OUT_DIR / "poincare_convergence.csv", conv_rows)

    print("[4/5] Running one-sided Jacobian spectrum audit & Python cross-check...")
    jac_rows = run_onesided_jacobian_audit()
    save_csv(OUT_DIR / "onesided_jacobian_eigs.csv", jac_rows)
    xchk_rows = run_python_crosscheck()
    save_csv(OUT_DIR / "python_crosscheck.csv", xchk_rows)

    print("[5/5] Plotting figures & writing summary.json...")
    rays = load_csv(OUT_DIR / "basin_1d_rays.csv")
    b2d_c = load_csv(OUT_DIR / "basin_2d_contact_preserving.csv")
    b2d_r = load_csv(OUT_DIR / "basin_2d_raw_kick.csv")
    hyst = load_csv(OUT_DIR / "hysteresis_continuation.csv")
    sep = load_csv(OUT_DIR / "separatrix_bisection.csv")
    plot_figures(rays, b2d_c, b2d_r, hyst, branch_rows, conv_rows, sep, jac_rows)

    # Summarize key thresholds
    sep_summary = {}
    for ray_name in ("omega0_pos", "omega0_neg", "raw_dtheta_pos", "contact_dtheta_pos", "contact_dtheta_neg"):
        sub = [r for r in sep if r["ray"] == ray_name]
        if sub:
            sep_summary[ray_name] = {"final_val": float(sub[-1]["val"]), "status": int(sub[-1]["status"]), "label": sub[-1]["label"]}

    hyst_summary = {}
    for mode in ("rational", "hermite"):
        down_p = [float(r["speed_m_s"]) for r in hyst if r["activity_mode"] == mode and r["branch"] == "down_from_periodic_fixed_clamp" and int(r["status"]) == 2]
        up_c = [float(r["speed_m_s"]) for r in hyst if r["activity_mode"] == mode and r["branch"] == "up_from_contact_fixed_clamp" and int(r["status"]) == 2]
        up_tk = [float(r["speed_m_s"]) for r in hyst if r["activity_mode"] == mode and r["branch"] == "up_from_contact_tiny_kick" and int(r["status"]) == 2]
        hyst_summary[mode] = {
            "down_periodic_min_U": min(down_p) if down_p else None,
            "down_periodic_max_U": max(down_p) if down_p else None,
            "up_contact_periodic_speeds": up_c,
            "up_tiny_kick_periodic_speeds": up_tk,
        }

    summary = {
        "separatrix_thresholds": sep_summary,
        "hysteresis_summary": hyst_summary,
        "cold_start_ramps": cold_rows,
        "poincare_floquet_branch": branch_rows,
        "python_crosscheck": xchk_rows,
        "onesided_jacobian_max_real": {
            mode: {
                "max_J_plus": max(r["max_real_J_plus"] for r in jac_rows if r["activity_mode"] == mode),
                "max_J_minus": max(r["max_real_J_minus"] for r in jac_rows if r["activity_mode"] == mode),
                "max_J_cent": max(r["max_real_J_cent"] for r in jac_rows if r["activity_mode"] == mode),
            }
            for mode in ("rational", "hermite")
        },
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Done. Wrote outputs to {OUT_DIR}")


if __name__ == "__main__":
    main()
