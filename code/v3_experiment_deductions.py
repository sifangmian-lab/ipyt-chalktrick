"""v3 experimental deductions & stability verification across E1-E8 and 2026-11-30 equations (6, 7, 10, 14-16).

Outputs:
  - eq7_steady_equilibrium.csv   : E2/E6 B1 steady-sliding angle theta_0 & moment-lock sensitivity (eq. 7)
  - eq6_b2_startup_ramp.csv      : E2/E6 B2 zero-preload start-up s^2 ramp (eq. 6 vs full 3-DOF v3)
  - eq10_allpass_phase.csv       : Contact-memory relaxation tau & all-pass phase lag (eq. 10)
  - eq14_speed_eigenvalues.csv   : 3-DOF + dry LuGre stability eigenvalues across U = 1..1000 mm/s (eq. 14-16)
  - eq14_param_stability.csv     : Stability map over (kx, kn, cn) for low-speed (Mech A) & high-speed (Mech B)
  - stability_overview.png       : Summary figure of growth rates, frequencies, wavelengths & loop work
  - summary.json                 : Verified metrics & Jacobian cross-check against Benchmark.rhs
"""
from __future__ import annotations

import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

import numpy as np
from scipy.integrate import solve_ivp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))

from v3_single_mark import Benchmark, Parameters, write_table  # noqa: E402
from v3_recalculate import BASE, E1, save_rows  # noqa: E402


def steady_mu_and_slope(U: float, mu_s: float, mu_k: float, vs: float) -> tuple[float, float]:
    """Dry LuGre steady friction mu(U) and derivative mu'(U)."""
    ratio2 = (U / vs) ** 2
    ex = float(np.exp(-ratio2)) if ratio2 < 700.0 else 0.0
    mu0 = mu_k + (mu_s - mu_k) * ex
    dmu_dU = -2.0 * (mu_s - mu_k) * (U / (vs ** 2)) * ex
    return mu0, dmu_dU


def steady_equilibrium_params(p: Parameters) -> tuple[Parameters, Benchmark, float, float, float]:
    """Return Parameters adjusted to exact steady-sliding equilibrium angle theta_0 (eq. 7)."""
    mass = p.density_kg_m3 * np.pi * p.radius_m ** 2 * p.length_m
    weight = mass * p.gravity_m_s2
    arm = p.length_m / 2.0
    support_arm = p.support_arm_ratio * p.length_m
    mu0, dmu = steady_mu_and_slope(p.board_speed_m_s, p.mu_s, p.mu_k, p.stribeck_speed_m_s)
    denom = p.preload_n - weight * support_arm / (arm + support_arm)
    if denom <= 0.0:
        raise ValueError("Preload too small to balance gravity torque.")
    theta0_rad = float(np.arctan((p.preload_n * mu0) / denom))
    p_eq = replace(p, angle_deg=float(np.degrees(theta0_rad)))
    model = Benchmark(p_eq)
    # Verify exact steady sliding equilibrium: force, torque, and z_dot balance
    net_f, net_tau, z_dot0 = model.loads(model.initial, p_eq.board_speed_m_s)
    if np.linalg.norm(net_f) > 1e-8 or abs(net_tau) > 1e-9 or abs(z_dot0) > 1e-12:
        raise RuntimeError(
            f"Steady sliding equilibrium residual too large: "
            f"|F|={np.linalg.norm(net_f):.3e}, |tau|={abs(net_tau):.3e}, |zdot|={abs(z_dot0):.3e}"
        )
    return p_eq, model, theta0_rad, mu0, dmu


def analytical_jacobian_eq14(model: Benchmark, theta0: float, mu0: float, dmu_dU: float) -> np.ndarray:
    """Assemble the exact 7x7 linearized state-space matrix of v3 (eq. 14) around steady sliding.

    State ordering matches v3_single_mark: [u, w, phi, u_dot, w_dot, phi_dot, dz].
    """
    p = model.p
    a = model.arm
    b = model.support_arm
    L = a + b
    m = model.mass
    I = model.inertia
    N0 = p.preload_n
    R0 = N0 * mu0
    U = p.board_speed_m_s
    s, c = np.sin(theta0), np.cos(theta0)

    M_inv = np.diag([1.0 / m, 1.0 / m, 1.0 / I])
    jt = np.array([1.0, 0.0, a * c])
    jn = np.array([0.0, 1.0, a * s])
    jHx = np.array([1.0, 0.0, -b * c])
    jHy = np.array([0.0, 1.0, -b * s])

    # Spring + geometric stiffness K_s (restoring: M q'' + K_s q = ...)
    K_spring = p.kx_n_m * np.outer(jHx, jHx) + p.ky_n_m * np.outer(jHy, jHy)
    dtau_dtheta_fixed = L * (R0 * s + N0 * c) - b * model.weight * c
    K_geom = np.zeros((3, 3))
    K_geom[2, 2] = -dtau_dtheta_fixed
    K_s = K_spring + K_geom

    # Normal contact linearized forces: n = -(kn jn^T q + cn jn^T q_dot)
    K_tot = K_s + p.kn_n_m * np.outer(jn, jn)
    C_tot = p.cn_ns_m * np.outer(jn, jn)

    # Dry LuGre linearization: r = sigma0 * dz, tau * dz_dot + dz = (1/sigma0) * B
    # where B = mu0 * n + N0 * mu'(U) * jt^T q_dot, tau = N0 * mu0 / (sigma0 * U)
    tau = (N0 * mu0) / (p.sigma0_n_m * U)
    # dz_dot = -(1/tau)*dz + (1/(sigma0*tau)) * (-mu0*kn jn^T q - mu0*cn jn^T q_dot + N0*dmu jt^T q_dot)
    A = np.zeros((7, 7))
    A[0:3, 3:6] = np.eye(3)
    A[3:6, 0:3] = -M_inv @ K_tot
    A[3:6, 3:6] = -M_inv @ C_tot
    A[3:6, 6] = -M_inv @ (jt * p.sigma0_n_m)

    inv_sig_tau = 1.0 / (p.sigma0_n_m * tau)  # = U / (N0 * mu0)
    A[6, 0:3] = inv_sig_tau * (-mu0 * p.kn_n_m * jn)
    A[6, 3:6] = inv_sig_tau * (-mu0 * p.cn_ns_m * jn + N0 * dmu_dU * jt)
    A[6, 6] = -1.0 / tau
    return A


def numerical_jacobian(model: Benchmark) -> np.ndarray:
    """Central-difference 7x7 Jacobian of Benchmark.rhs around model.initial."""
    x0 = model.initial.copy()
    J = np.zeros((7, 7))
    steps = np.array([1e-8, 1e-8, 1e-8, 1e-7, 1e-7, 1e-6, 1e-9])
    for j in range(7):
        dx = np.zeros(7)
        dx[j] = steps[j]
        fp = np.asarray(model.rhs(0.0, x0 + dx), dtype=float)
        fm = np.asarray(model.rhs(0.0, x0 - dx), dtype=float)
        J[:, j] = (fp - fm) / (2.0 * steps[j])
    return J


def analyze_mode(model: Benchmark, theta0: float, mu0: float, A: np.ndarray) -> dict:
    """Extract leading oscillatory & real eigenvalues and eq. (15) loop work indicator."""
    eigvals, eigvecs = np.linalg.eig(A)
    order = np.argsort(-eigvals.real)
    eigvals = eigvals[order]
    eigvecs = eigvecs[:, order]

    lead = eigvals[0]
    lead_vec = eigvecs[:, 0]

    # Pick leading oscillatory pair (imag > 1e-3 rad/s) if present
    osc_idx = [i for i, ev in enumerate(eigvals) if ev.imag > 1e-3]
    if osc_idx:
        idx = osc_idx[0]
        ev = eigvals[idx]
        vec = eigvecs[:, idx]
        freq_hz = float(ev.imag / (2.0 * np.pi))
        period_ms = float(1e3 / freq_hz)
        wavelength_mm = float(model.p.board_speed_m_s * 1e3 / freq_hz)
        # Tip perturbation amplitudes: u_T = u + a cos(th) phi, h_T = w + a sin(th) phi
        a = model.arm
        s, c = np.sin(theta0), np.cos(theta0)
        uT = vec[0] + a * c * vec[2]
        hT = vec[1] + a * s * vec[2]
        r_amp = model.p.sigma0_n_m * vec[6]
        norm2 = max(abs(uT) ** 2 + abs(hT) ** 2, 1e-30)
        tau = (model.p.preload_n * mu0) / (model.p.sigma0_n_m * model.p.board_speed_m_s)
        omega_tau = float(ev.imag * tau)
        # Exact tangential work per cycle: oint (-r) du_T = -pi * Im(r * conj(uT))
        w_r_exact = float(-np.pi * np.imag(r_amp * np.conj(uT)) / norm2)
        # Instantaneous-contact (tau->0, cn->0) eq. (15) approximation: mu0 * kn * oint h_T du_T
        loop_area_norm = float(np.pi * np.imag(hT * np.conj(uT)) / norm2)
        w_coup_norm = float(mu0 * model.p.kn_n_m * loop_area_norm)
        w_cn_norm = float(-model.p.cn_ns_m * ev.imag * np.pi * (abs(hT) ** 2) / norm2)
        phase_h_minus_u_deg = float(np.degrees(np.angle(hT / uT))) if abs(uT) > 1e-15 else 0.0
    else:
        ev = lead
        freq_hz = 0.0
        period_ms = None
        wavelength_mm = None
        omega_tau = 0.0
        w_r_exact = 0.0
        loop_area_norm = 0.0
        w_coup_norm = 0.0
        w_cn_norm = 0.0
        phase_h_minus_u_deg = 0.0

    n_unstable = int(np.sum(eigvals.real > 1e-6))
    return {
        "max_real_s_inv": float(lead.real),
        "lead_imag_rad_s": float(abs(lead.imag)),
        "lead_is_real_divergence": bool(lead.real > 1e-6 and abs(lead.imag) <= 1e-3),
        "osc_real_s_inv": float(ev.real),
        "osc_freq_hz": freq_hz,
        "osc_period_ms": period_ms,
        "pred_wavelength_mm": wavelength_mm,
        "omega_tau": omega_tau,
        "n_unstable_eigs": n_unstable,
        "unstable": bool(lead.real > 1e-6),
        "w_r_exact_per_m2_n_m": w_r_exact,
        "w_coup_eq15_per_m2_n_m": w_coup_norm,
        "w_cn_per_m2_n_m": w_cn_norm,
        "loop_area_norm": loop_area_norm,
        "phase_h_minus_u_deg": phase_h_minus_u_deg,
    }


def compute_eq7_table() -> list[dict]:
    """Compute v3 steady-sliding equilibrium (eq. 7) for 2026-12-01 E2/E6 manual matrix."""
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
                p_eq, model, theta0, mu0, dmu = steady_equilibrium_params(p)
                weight_factor = 1.0 - (model.support_arm / (model.arm + model.support_arm)) * model.weight / load_n
                # d(mu_lock)/d(theta_deg) = weight_factor * sec^2(theta0) * pi/180
                dmu_ddeg = weight_factor / (np.cos(theta0) ** 2) * (np.pi / 180.0)
                ell_um = (load_n * mu0 / p.sigma0_n_m) * 1e6
                tau_ms = (load_n * mu0 / (p.sigma0_n_m * p.board_speed_m_s)) * 1e3
                rows.append({
                    "vs_mm_s": vs_mm_s,
                    "preload_n": load_n,
                    "speed_mm_s": speed_mm_s,
                    "mu_s_e1": mu_s_e1,
                    "mu_k": p.mu_k,
                    "mu_steady": mu0,
                    "dmu_dU_s_m": dmu,
                    "theta0_eq_deg": float(np.degrees(theta0)),
                    "R0_steady_n": load_n * mu0,
                    "delta0_mm": (load_n / p.kn_n_m) * 1e3,
                    "dmu_lock_per_deg": float(dmu_ddeg),
                    "lugre_ell_um": float(ell_um),
                    "lugre_tau_ms": float(tau_ms),
                })
    return rows


def compute_eq6_b2_startup() -> list[dict]:
    """Compare closed-form eq. (6) s^2 start-up ramp against full 3-DOF v3 ODE (B2-Start)."""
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
            p_eq, model, theta0, mu0, _ = steady_equilibrium_params(p)
            G0 = p.preload_n * mu0
            ell_m = G0 / sigma0
            tau_s = ell_m / p.board_speed_m_s
            # Full 3-DOF simulation starting from z=0 (zero initial tangential load R_i = 0)
            # Keep spring anchor corresponding to steady equilibrium so we isolate R_i=0 transient
            # Wait: for a frictionless vertical touch-down (R_i = 0), sx_pre = 0, sy_pre = mg - N0.
            # Here we integrate at fixed angle_deg=0? No, for v3 common-point with z(0)=0 and spring
            # initially at equilibrium support0 (R_i=0 requires external hold or stiff kx):
            # Test constant-N/v closed form AND stiff-clamp v3 (kx=1e6, ky=1e6, angle=theta0, z0=0)
            p_stiff = replace(p_eq, kx_n_m=1e6, ky_n_m=1e6)
            m_stiff = Benchmark(p_stiff)
            y0 = m_stiff.initial.copy()
            y0[6] = 0.0  # R_i = 0
            horizon = max(8.0 * tau_s, 0.002)
            sol = solve_ivp(m_stiff.rhs, (0.0, horizon), y0, method="DOP853",
                            rtol=1e-10, atol=1e-12, max_step=horizon / 1000.0, dense_output=True)
            t = np.linspace(0.0, horizon, 2001)
            st = sol.sol(t)
            tip, _, _, _ = m_stiff.geometry(st)
            normal, res, _, g, v_rel = m_stiff.sample_contact(st, p_stiff.board_speed_m_s)
            xi = tip[0] - tip[0, 0] + p_stiff.board_speed_m_s * t
            # Closed-form eq. (6) at s = 0.5*ell, 1*ell, 2*ell, 3*ell
            for mult in (0.25, 0.5, 1.0, 2.0, 3.0):
                s_target = mult * ell_m
                eq6_m2_norm = float((1.0 - np.exp(-mult)) ** 2)
                eq6_r_norm = float(1.0 - np.exp(-mult))
                # Interpolate 3-DOF stiff-clamp trajectory at xi = s_target
                if s_target <= xi[-1]:
                    idx = int(np.searchsorted(xi, s_target))
                    idx = min(max(idx, 1), len(xi) - 1)
                    frac = (s_target - xi[idx - 1]) / max(xi[idx] - xi[idx - 1], 1e-30)
                    r_val = float(res[idx - 1] + frac * (res[idx] - res[idx - 1]))
                    g_val = float(g[idx - 1] + frac * (g[idx] - g[idx - 1]))
                    n_val = float(normal[idx - 1] + frac * (normal[idx] - normal[idx - 1]))
                    m2_val_norm = float((r_val ** 2 / max(g_val, 1e-12)) / G0)
                    m1_val_norm = float(n_val / p.preload_n)
                else:
                    r_val = m2_val_norm = m1_val_norm = float("nan")
                rows.append({
                    "speed_mm_s": speed_mm_s,
                    "sigma0_n_m": sigma0,
                    "G0_n": G0,
                    "ell_um": ell_m * 1e6,
                    "tau_ms": tau_s * 1e3,
                    "s_over_ell": mult,
                    "s_um": s_target * 1e6,
                    "eq6_R_over_G0": eq6_r_norm,
                    "eq6_M2_over_I0": eq6_m2_norm,
                    "v3_stiff_M1_over_I0": m1_val_norm,
                    "v3_stiff_M2_over_I0": m2_val_norm,
                })
    return rows


def compute_eq10_phase_table() -> list[dict]:
    """Compute eq. (10) all-pass phase lag -2*arctan(omega*tau) across speeds & frequencies."""
    rows = []
    mu_s_e1 = E1["center"]
    for speed_mm_s in (5.0, 10.0, 20.0, 50.0, 100.0, 500.0):
        mu0, _ = steady_mu_and_slope(speed_mm_s * 1e-3, mu_s_e1, BASE.mu_k, BASE.stribeck_speed_m_s)
        tau_s = (4.0 * mu0) / (BASE.sigma0_n_m * speed_mm_s * 1e-3)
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


def compute_stability_scans() -> tuple[list[dict], list[dict], float]:
    """Scan 3-DOF + dry LuGre eigenvalues (eq. 14) over speed and structural/contact parameters."""
    max_jac_err = 0.0
    speed_rows = []
    speeds_mm_s = np.concatenate([
        np.array([1.0, 2.0, 3.0, 5.0, 7.071, 10.0, 15.0, 20.0, 30.0, 50.0]),
        np.array([75.0, 100.0, 150.0, 200.0, 300.0, 500.0, 750.0, 1000.0]),
    ])
    for param_set, mu_s_val in (("v3_nominal_mu062", BASE.mu_s), ("E1_center_mu0686", E1["center"])):
        for u_mm in speeds_mm_s:
            p = replace(BASE, mu_s=mu_s_val, board_speed_m_s=float(u_mm) * 1e-3)
            p_eq, model, theta0, mu0, dmu = steady_equilibrium_params(p)
            A = analytical_jacobian_eq14(model, theta0, mu0, dmu)
            J = numerical_jacobian(model)
            jac_err = float(np.max(np.abs(A - J)) / max(np.max(np.abs(A)), 1.0))
            max_jac_err = max(max_jac_err, jac_err)
            info = analyze_mode(model, theta0, mu0, A)
            regime = "MechA_Stribeck" if abs(dmu) * p.preload_n > 1e-2 else "MechB_HighSpeedPlateau"
            speed_rows.append({
                "param_set": param_set,
                "speed_mm_s": float(u_mm),
                "mu_steady": mu0,
                "N0_dmu_dU_ns_m": p.preload_n * dmu,
                "theta0_eq_deg": float(np.degrees(theta0)),
                "regime": regime,
                "jacobian_rel_err": jac_err,
                **info,
            })

    # Parameter sensitivity around low-speed (5, 10, 20, 50 mm/s) & high-speed (200, 500 mm/s)
    param_rows = []
    # 1. kx sweep at E2/E6 speeds (5, 10, 20, 50 mm/s) and high speed (500 mm/s)
    for speed_mm_s in (5.0, 10.0, 20.0, 50.0, 200.0, 500.0):
        for kx in (100.0, 300.0, 1000.0, 3000.0, 10000.0, 50000.0):
            p = replace(BASE, mu_s=E1["center"], board_speed_m_s=speed_mm_s * 1e-3, kx_n_m=kx)
            _, model, theta0, mu0, dmu = steady_equilibrium_params(p)
            A = analytical_jacobian_eq14(model, theta0, mu0, dmu)
            info = analyze_mode(model, theta0, mu0, A)
            param_rows.append({
                "scan": "kx_sweep", "speed_mm_s": speed_mm_s, "kx_n_m": kx,
                "ky_n_m": p.ky_n_m, "kn_n_m": p.kn_n_m, "cn_ns_m": p.cn_ns_m,
                "support_arm_ratio": p.support_arm_ratio, "preload_n": p.preload_n,
                "theta0_eq_deg": float(np.degrees(theta0)), **info,
            })
    # 2. kn & cn sweep at high speed (500 mm/s) and low speed (10 mm/s)
    for speed_mm_s in (10.0, 500.0):
        for kn in (2e3, 2e4, 1e5, 2e5, 5e5, 2e6):
            for cn in (0.1, 1.0, 10.0):
                p = replace(BASE, mu_s=E1["center"], board_speed_m_s=speed_mm_s * 1e-3,
                            kn_n_m=kn, cn_ns_m=cn)
                _, model, theta0, mu0, dmu = steady_equilibrium_params(p)
                A = analytical_jacobian_eq14(model, theta0, mu0, dmu)
                info = analyze_mode(model, theta0, mu0, A)
                param_rows.append({
                    "scan": "kn_cn_sweep", "speed_mm_s": speed_mm_s, "kx_n_m": p.kx_n_m,
                    "ky_n_m": p.ky_n_m, "kn_n_m": kn, "cn_ns_m": cn,
                    "support_arm_ratio": p.support_arm_ratio, "preload_n": p.preload_n,
                    "theta0_eq_deg": float(np.degrees(theta0)), **info,
                })
    # 3. support_arm_ratio (b/L) sweep at 10 & 500 mm/s
    for speed_mm_s in (10.0, 500.0):
        for b_ratio in (0.0, 0.125, 0.25, 0.375, 0.5):
            p = replace(BASE, mu_s=E1["center"], board_speed_m_s=speed_mm_s * 1e-3,
                        support_arm_ratio=b_ratio)
            _, model, theta0, mu0, dmu = steady_equilibrium_params(p)
            A = analytical_jacobian_eq14(model, theta0, mu0, dmu)
            info = analyze_mode(model, theta0, mu0, A)
            param_rows.append({
                "scan": "support_arm_sweep", "speed_mm_s": speed_mm_s, "kx_n_m": p.kx_n_m,
                "ky_n_m": p.ky_n_m, "kn_n_m": p.kn_n_m, "cn_ns_m": p.cn_ns_m,
                "support_arm_ratio": b_ratio, "preload_n": p.preload_n,
                "theta0_eq_deg": float(np.degrees(theta0)), **info,
            })

    return speed_rows, param_rows, max_jac_err


def plot_stability(outdir: Path, speed_rows: list[dict], param_rows: list[dict]) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(10.2, 6.6), layout="constrained")
    fig.suptitle("v3 3-DOF Linear Stability Audit (Eq. 14–16)", fontsize=14, fontweight="bold")

    for pset, label, color, ls in (
        ("v3_nominal_mu062", r"v3 nominal ($\mu_s=0.62$)", "#176d68", "-"),
        ("E1_center_mu0686", r"E1 center ($\mu_s=0.686$)", "#ad5329", "--"),
    ):
        sub = [r for r in speed_rows if r["param_set"] == pset]
        u = [r["speed_mm_s"] for r in sub]
        re_max = [r["max_real_s_inv"] for r in sub]
        freq = [r["osc_freq_hz"] for r in sub]
        lam = [r["pred_wavelength_mm"] if r["pred_wavelength_mm"] is not None else np.nan for r in sub]
        axes[0, 0].semilogx(u, re_max, marker="o", ms=3.5, color=color, ls=ls, label=label)
        axes[0, 1].semilogx(u, freq, marker="o", ms=3.5, color=color, ls=ls, label=label)
        axes[1, 0].loglog(u, lam, marker="o", ms=3.5, color=color, ls=ls, label=label)

    axes[0, 0].axhline(0.0, color="#666666", lw=0.9, ls=":")
    axes[0, 0].axvline(10.0 / np.sqrt(2.0), color="#888888", lw=0.8, ls="--", label=r"$U_*=v_s/\sqrt{2}$")
    axes[0, 0].set(xlabel="Board speed U (mm/s)", ylabel=r"Max growth rate $\mathrm{Re}(\lambda)$ ($\mathrm{s}^{-1}$)",
                   title="Leading eigenvalue real part vs speed")
    axes[0, 0].legend(frameon=False, fontsize=8)

    axes[0, 1].set(xlabel="Board speed U (mm/s)", ylabel="Leading oscillatory freq (Hz)",
                   title="Leading oscillatory mode frequency")
    axes[0, 1].legend(frameon=False, fontsize=8)

    axes[1, 0].set(xlabel="Board speed U (mm/s)", ylabel=r"Predicted spacing $\lambda = U/f$ (mm)",
                   title=r"Linear-mode spatial spacing $\lambda = U T_{\rm osc}$")
    axes[1, 0].legend(frameon=False, fontsize=8)

    # Panel 4: kn & cn effect on high-speed (U=500 mm/s) oscillatory flutter vs real divergence
    for cn, color in ((0.1, "#176d68"), (1.0, "#315f8a"), (10.0, "#ad5329")):
        sub = [r for r in param_rows if r["scan"] == "kn_cn_sweep" and r["speed_mm_s"] == 500.0
               and r["cn_ns_m"] == cn]
        axes[1, 1].semilogx([r["kn_n_m"] for r in sub], [r["osc_real_s_inv"] for r in sub],
                            marker="o", ms=4.0, color=color, label=f"osc Re (cn={cn:g})")
        axes[1, 1].semilogx([r["kn_n_m"] for r in sub], [r["max_real_s_inv"] for r in sub],
                            marker="x", ms=4.5, ls="--", alpha=0.6, color=color, label=f"max Re (cn={cn:g})")
    axes[1, 1].axhline(0.0, color="#666666", lw=0.9, ls=":")
    axes[1, 1].set(xlabel=r"Contact stiffness $k_n$ (N/m)",
                   ylabel=r"Growth rate $\mathrm{Re}(\lambda)$ ($\mathrm{s}^{-1}$)",
                   title=r"High-speed ($U=500$ mm/s): divergence vs flutter")
    axes[1, 1].legend(frameon=False, fontsize=7.5, ncol=2)

    for ax in axes.flat:
        ax.grid(alpha=0.22)
        ax.spines[["right", "top"]].set_visible(False)
    fig.savefig(outdir / "stability_overview.png", dpi=170)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--outdir", type=Path,
        default=ROOT / "simulations" / "V3_全量复核_2026-12-01" / "experiment_deductions",
    )
    args = parser.parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)

    eq7_rows = compute_eq7_table()
    eq6_rows = compute_eq6_b2_startup()
    eq10_rows = compute_eq10_phase_table()
    speed_rows, param_rows, max_jac_err = compute_stability_scans()

    save_rows(args.outdir / "eq7_steady_equilibrium.csv", eq7_rows)
    save_rows(args.outdir / "eq6_b2_startup_ramp.csv", eq6_rows)
    save_rows(args.outdir / "eq10_allpass_phase.csv", eq10_rows)
    save_rows(args.outdir / "eq14_speed_eigenvalues.csv", speed_rows)
    save_rows(args.outdir / "eq14_param_stability.csv", param_rows)
    plot_stability(args.outdir, speed_rows, param_rows)

    e1_speed = [r for r in speed_rows if r["param_set"] == "E1_center_mu0686"]
    nom_speed = [r for r in speed_rows if r["param_set"] == "v3_nominal_mu062"]
    summary = {
        "max_analytical_vs_numerical_jacobian_rel_err": max_jac_err,
        "eq7_rows": len(eq7_rows),
        "eq6_rows": len(eq6_rows),
        "eq10_rows": len(eq10_rows),
        "eq14_speed_rows": len(speed_rows),
        "eq14_param_rows": len(param_rows),
        "nominal_mu062_speed_scan": [
            {k: r[k] for k in ("speed_mm_s", "theta0_eq_deg", "max_real_s_inv", "osc_freq_hz",
                               "pred_wavelength_mm", "unstable", "loop_area_norm", "regime")}
            for r in nom_speed if r["speed_mm_s"] in (5.0, 10.0, 20.0, 50.0, 200.0, 500.0, 1000.0)
        ],
        "e1_mu0686_speed_scan": [
            {k: r[k] for k in ("speed_mm_s", "theta0_eq_deg", "max_real_s_inv", "osc_freq_hz",
                               "pred_wavelength_mm", "unstable", "loop_area_norm", "regime")}
            for r in e1_speed if r["speed_mm_s"] in (5.0, 10.0, 20.0, 50.0, 200.0, 500.0, 1000.0)
        ],
    }
    (args.outdir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
                                              encoding="utf-8")
    print(f"Analytical vs numerical 7x7 Jacobian max rel err: {max_jac_err:.3e}")
    print("\n--- E1 center (mu_s=0.686, mu_k=0.51, vs=10 mm/s, nominal springs) ---")
    for r in summary["e1_mu0686_speed_scan"]:
        print(f"U={r['speed_mm_s']:6.1f} mm/s | th0={r['theta0_eq_deg']:5.2f} deg | "
              f"Re(lam)={r['max_real_s_inv']:+9.3f} s^-1 | f={r['osc_freq_hz']:7.2f} Hz | "
              f"lam_dash={r['pred_wavelength_mm']:6.3f} mm | loop={r['loop_area_norm']:+.3f} | {r['regime']}")


if __name__ == "__main__":
    main()
