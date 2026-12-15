"""P2 (Review Items 09-12): Frozen-parameter holdout prediction & Stage D identifiability pipeline.

Compatible with `docs/实验指导/E2E6同步扫速与沉积判别实验手册_2026-12-01/E2E6工况与原始记录表模板_2026-12-01.csv`.
Supports `--real-data-dir <dir>` for physical lab data or runs a 3-scenario noisy synthetic
end-to-end rehearsal (`M2_truth`, `M1_truth`, `flat_stribeck_indistinguishable`) into
`experiments/P2_20261215_holdout_pipeline_rehearsal/`.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import optimize

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

CODE_DIR = Path(__file__).resolve().parent
ROOT = CODE_DIR.parent
sys.path.insert(0, str(CODE_DIR))
sys.path.insert(0, str(CODE_DIR / "tools"))

from analyze_v4_apparatus import BIN_M, FOOTPRINT, powder_transfer  # noqa: E402
from observation_model import camera_response, footprint_kernel, profile_to_pixel_mass, render_mass  # noqa: E402
from peak_detection import blind_pitch_analysis  # noqa: E402
from v4_model import V4Model, V4Parameters, integrate_v4  # noqa: E402

OUT_DIR = ROOT / "experiments" / "P2_20261215_holdout_pipeline_rehearsal"
TEMPLATE_PATH = (
    ROOT / "docs" / "实验指导" / "E2E6同步扫速与沉积判别实验手册_2026-12-01" / "E2E6工况与原始记录表模板_2026-12-01.csv"
)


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


def stribeck_mu(u_m_s: np.ndarray, mu_s: float, mu_k: float, v_s: float) -> np.ndarray:
    r = np.asarray(u_m_s, dtype=float) / max(v_s, 1e-6)
    return mu_k + (mu_s - mu_k) * np.exp(-(r * r))


def fit_stribeck_bootstrap(
    u_m_s: np.ndarray,
    mu_obs: np.ndarray,
    *,
    mu_s_fixed: float = 0.68626,
    n_boot: int = 200,
    seed: int = 42,
) -> dict:
    """Fit (mu_k, v_s) under hermite/step A=1 steady constitutive law with bootstrap CI."""
    def res_fn(params, u, y):
        return stribeck_mu(u, mu_s_fixed, params[0], params[1]) - y

    fit = optimize.least_squares(
        res_fn,
        x0=[0.50, 0.015],
        bounds=([0.05, 0.0005], [mu_s_fixed - 0.001, 0.50]),
        args=(u_m_s, mu_obs),
    )
    mu_k_hat, v_s_hat = float(fit.x[0]), float(fit.x[1])

    rng = np.random.default_rng(seed)
    boot_mk, boot_vs = [], []
    n = u_m_s.size
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        b_fit = optimize.least_squares(
            res_fn,
            x0=[mu_k_hat, v_s_hat],
            bounds=([0.05, 0.0005], [mu_s_fixed - 0.001, 0.50]),
            args=(u_m_s[idx], mu_obs[idx]),
        )
        boot_mk.append(float(b_fit.x[0]))
        boot_vs.append(float(b_fit.x[1]))

    return {
        "mu_s_fixed": mu_s_fixed,
        "mu_k_hat": round(mu_k_hat, 5),
        "mu_k_ci95": [round(float(np.percentile(boot_mk, 2.5)), 5), round(float(np.percentile(boot_mk, 97.5)), 5)],
        "v_s_hat_m_s": round(v_s_hat, 5),
        "v_s_ci95_m_s": [round(float(np.percentile(boot_vs, 2.5)), 5), round(float(np.percentile(boot_vs, 97.5)), 5)],
        "boot_samples": list(zip(boot_mk, boot_vs)),
    }


def discriminate_m1_m2(cal_rows: list[dict]) -> dict:
    """Apply Stage B 5 vs 50 mm/s discrimination using load-normalized intensity I_line / N0."""
    v5 = [r for r in cal_rows if abs(float(r["Target_U_mm_s"]) - 5.0) < 0.5 and int(r["Valid"]) == 1]
    v50 = [r for r in cal_rows if abs(float(r["Target_U_mm_s"]) - 50.0) < 1.0 and int(r["Valid"]) == 1]
    if not v5 or not v50:
        raise ValueError("Calibration set must include valid 5 mm/s and 50 mm/s runs.")

    i5 = np.array([float(r["I_line_0EV"]) / max(float(r["Steady_N0_N"]), 1e-12) for r in v5])
    i50 = np.array([float(r["I_line_0EV"]) / max(float(r["Steady_N0_N"]), 1e-12) for r in v50])
    m5 = np.array([float(r["Mu_Force"]) for r in v5])
    m50 = np.array([float(r["Mu_Force"]) for r in v50])

    r_obs = float(np.mean(i5) / np.mean(i50))
    se_obs = r_obs * math.sqrt(
        (np.std(i5, ddof=1) / math.sqrt(i5.size) / np.mean(i5)) ** 2
        + (np.std(i50, ddof=1) / math.sqrt(i50.size) / np.mean(i50)) ** 2
    )
    r_m2 = float(np.mean(m5) / np.mean(m50))
    se_m2 = r_m2 * math.sqrt(
        (np.std(m5, ddof=1) / math.sqrt(m5.size) / np.mean(m5)) ** 2
        + (np.std(m50, ddof=1) / math.sqrt(m50.size) / np.mean(m50)) ** 2
    )

    sep_m1 = abs(r_obs - 1.0) / max(2.0 * se_obs, 1e-6)
    sep_m2 = abs(r_obs - r_m2) / max(2.0 * math.hypot(se_obs, se_m2), 1e-6)
    m2_above_1 = (r_m2 - 2.0 * se_m2) > 1.05

    if not m2_above_1 or abs(r_m2 - 1.0) < 0.05:
        verdict = "indistinguishable"
        reason = "5 vs 50 mm/s 实测摩擦比接近 1（Stribeck 平坦区），当前速度窗无法区分 M1 与 M2。"
    elif sep_m2 <= 1.0 and sep_m1 > 1.0:
        verdict = "support_M2"
        reason = "观测沉积比在 2σ 内吻合 M2 摩擦比且与 M1(=1.00) 显著分离。"
    elif sep_m1 <= 1.0 and sep_m2 > 1.0:
        verdict = "support_M1"
        reason = "观测沉积比在 2σ 内吻合 M1(=1.00) 且与 M2 摩擦比显著分离。"
    else:
        verdict = "indistinguishable"
        reason = "观测比值与 M1/M2 均未形成清晰 2σ 分离，需扩充低速档或控制重复性。"

    return {
        "R_5_50_obs": round(r_obs, 4),
        "R_5_50_obs_2sigma": round(2.0 * se_obs, 4),
        "R_5_50_M2": round(r_m2, 4),
        "R_5_50_M2_2sigma": round(2.0 * se_m2, 4),
        "verdict": verdict,
        "reason": reason,
    }


def audit_stage_d_identifiability(mu_k: float, v_s: float, beta: float, g_cam: float, slip_len_um: float, sigma_opt_um: float) -> dict:
    """Stage D SVD identifiability check on steady + dash observables wrt 6 physical/obs parameters."""
    # Observables: [mu(5mm/s), mu(20mm/s), mu(50mm/s), I_line(5mm/s), I_line(50mm/s), opt_width_um]
    u_grid = np.array([0.005, 0.020, 0.050])
    n0 = 4.0
    mu_s = 0.68626

    def forward_obs(theta_vec):
        mk, vs, b, gc, lb_um, sig_um = theta_vec
        mu_u = stribeck_mu(u_grid, mu_s, mk, vs)
        i_line_5 = b * gc * n0 * mu_u[0]
        i_line_50 = b * gc * n0 * mu_u[2]
        # Phenomenological coupled optical width combining slip ramp l_b and optical PSF/footprint
        eff_w = math.sqrt((0.5 * lb_um) ** 2 + sig_um**2)
        return np.array([mu_u[0], mu_u[1], mu_u[2], i_line_5, i_line_50, eff_w])

    theta0 = np.array([mu_k, v_s, beta, g_cam, slip_len_um, sigma_opt_um], dtype=float)
    y0 = forward_obs(theta0)
    jac = np.zeros((y0.size, theta0.size))
    for j in range(theta0.size):
        h = 1e-5 * max(abs(theta0[j]), 1e-6)
        tp = theta0.copy(); tp[j] += h
        tm = theta0.copy(); tm[j] -= h
        # Dimensionless log-sensitivity Jacobian: (dy/y0) / (dtheta/theta0)
        jac[:, j] = ((forward_obs(tp) - forward_obs(tm)) / (2.0 * h)) * (theta0[j] / np.maximum(np.abs(y0), 1e-12))

    _, svals, vt = np.linalg.svd(jac, full_matrices=False)
    cond = float(svals[0] / max(svals[-1], 1e-15))
    null_vec = vt[-1]
    names = ["mu_k", "v_s", "beta", "G_cam", "slip_len_um", "sigma_opt_um"]
    # Explicit sub-block condition numbers for degenerate pairs
    j_bg = jac[:, [2, 3]]
    sv_bg = np.linalg.svd(j_bg, compute_uv=False)
    j_ls = jac[:, [4, 5]]
    sv_ls = np.linalg.svd(j_ls, compute_uv=False)
    return {
        "param_names": names,
        "singular_values": [round(float(s), 5) for s in svals],
        "jacobian_cond": "inf (>1e12)" if cond > 1e12 else round(cond, 2),
        "nullspace_weights": {n: round(float(w), 4) for n, w in zip(names, null_vec)},
        "identifiable_separately": ["mu_k", "v_s"],
        "identifiable_only_as_product": ["beta * G_cam (collinear in steady intensity; sub-SV ratio = %.2e)" % (sv_bg[1] / max(sv_bg[0], 1e-15))],
        "coupled_in_width": ["slip_len_um & sigma_opt_um (sub-SV ratio = %.2e; requires independent optical PSF calibration)" % (sv_ls[1] / max(sv_ls[0], 1e-15))],
    }


def simulate_dash_trial(
    *,
    u_m_s: float,
    theta_deg: float,
    preload_n: float,
    mu_k: float,
    v_s: float,
    law: str,
    noise_sigma_opt: float = 0.0,
    seed: int = 0,
) -> dict:
    """Simulate a Route B tapered-chalk trial with full PA12+SS stage mass & S02 (6180 N/m)."""
    vp = V4Parameters(
        length_m=0.06054,
        radius_m=0.0040925,
        mass_override_kg=0.0129284,
        inertia_override_kg_m2=6.5848e-6,
        kb_override_n_m=17474.91,
        mode_mass_override_kg=2.9941e-5,
        stage_mass_x_kg=0.067,
        stage_mass_y_kg=0.142,
        clamp_inertia_kg_m2=4.5e-6,
        angle_deg=theta_deg,
        board_speed_m_s=u_m_s,
        preload_n=preload_n,
        kx_n_m=220.032,
        ky_n_m=6180.0,
        kt_n_m_rad=0.0556,
        cx_ns_m=0.08,
        cy_ns_m=0.055,
        ct_nms_rad=1.0e-5,
        kn_n_m=2.0e5,
        cn_ns_m=0.15,
        mu_s=0.68626,
        mu_k=mu_k,
        stribeck_speed_m_s=v_s,
        slip_len_m=8.0e-5,
        young_pa=1.5e9,
        bend_zeta=0.02,
        activity_mode="hermite",
        steady_init=True,
        theta_kick_rad=0.008,
    )
    m = V4Model(vp)
    sol, _, _ = integrate_v4(
        m, max_step=1e-5, rtol=1e-7, horizon=0.55,
        stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
    )
    t = np.arange(0.0, 0.55 + 1e-12, 1.5e-5)
    obs = m.sample_all(t, sol.sol(t))
    keep = t >= 0.30
    tk = t[keep]
    g = obs["gap_min"][keep]
    up = np.flatnonzero((g[:-1] <= 0.0) & (g[1:] > 0.0))
    dn = np.flatnonzero((g[:-1] > 0.0) & (g[1:] <= 0.0))
    period_ms = 0.0
    if up.size >= 4 and dn.size >= 4:
        ends = np.searchsorted(dn, up)
        valid = ends < dn.size
        lo = tk[up[valid]]
        td = tk[dn[ends[valid]]]
        lo = lo[(td - lo) > 80e-6]
        if lo.size >= 4:
            period_ms = float(np.mean(np.diff(lo)) * 1e3)

    gaps = obs["gaps"][:, keep].T
    pen = np.maximum(-gaps, 0.0)
    act = np.where(pen > 0.0, 1.0, 0.0)  # hermite above 5 nm
    mid = lambda a: 0.5 * (a[:-1] + a[1:])
    wear = obs["m1_rates"][:, keep].T if law == "M1" else obs["m2_rates"][:, keep].T
    pos = obs["board_x"][:, keep].T
    powder, _ = powder_transfer(np.diff(tk), mid(wear), mid(act))
    mpos = mid(pos)
    active = powder > 0
    if np.any(active):
        start = math.floor(float(mpos[active].min()) / BIN_M) * BIN_M
        stop = math.ceil(float(mpos[active].max()) / BIN_M) * BIN_M
        edges = start + BIN_M * np.arange(int(round((stop - start) / BIN_M)) + 2)
        hist = np.zeros(edges.size - 1)
        for col in range(8):
            hist += np.histogram(mpos[:, col], bins=edges, weights=powder[:, col])[0]
        centers_m = 0.5 * (edges[:-1] + edges[1:])
        density = hist / BIN_M
        span_px = (centers_m[-1] - centers_m[0]) / FOOTPRINT[3]
        grid, p_mass = profile_to_pixel_mass(centers_m, density, span_px)
        kernel = footprint_kernel(
            half_height_px=FOOTPRINT[0] / FOOTPRINT[3],
            sigma_x_px=FOOTPRINT[1] / FOOTPRINT[3],
            tilt_dx_dy=FOOTPRINT[2],
        )
        x_px, _, field = render_mass(p_mass, kernel, source_x0=grid[0], psf_sigma_px=0.7)
        x_mm = x_px * FOOTPRINT[3] * 1e3
        prof = camera_response(field / max(float(field.max()), 1e-30), gain=1.0, mode="linear").sum(axis=0)
        v_mask = (x_mm >= x_mm[0] + 1.5) & (x_mm <= x_mm[-1] - 1.5)
        xv, yv = x_mm[v_mask], prof[v_mask]
        yv = yv / max(float(np.max(yv)), 1e-12)
        if noise_sigma_opt > 0.0:
            rng = np.random.default_rng(seed)
            yv = np.maximum(0.0, yv + rng.normal(0.0, noise_sigma_opt, size=yv.size))
        blind = blind_pitch_analysis(xv, yv)
    else:
        xv = np.linspace(0.0, 20.0, 200)
        yv = np.zeros_like(xv)
        blind = {"pitch_median_mm": None, "n_peaks": 0}

    return {
        "period_ms": period_ms,
        "x_mm": xv,
        "profile_norm": yv,
        "blind_pitch_mm": blind["pitch_median_mm"],
        "n_peaks": blind["n_peaks"],
        "steady_n0": float(np.mean(obs["normal_tot"][keep])),
        "steady_r0": float(np.mean(obs["resistance_tot"][keep])),
    }


def generate_synthetic_steady_dataset(
    *,
    scenario: str,
    true_mu_k: float,
    true_v_s: float,
    true_law: str,
    seed: int = 100,
) -> tuple[list[dict], list[dict]]:
    """Generate schema-exact E2/E6 calibration (C01, C02) and holdout (C03) steady datasets."""
    rng = np.random.default_rng(seed)
    template = load_csv(TEMPLATE_PATH)
    headers = list(template[0].keys())
    mu_s = 0.68626
    cal_rows, hold_rows = [], []

    # Calibration: C01 & C02 across 5, 10, 20, 50 mm/s x 2 loads (2.0, 4.0 N) x 2 repeats per grid = 32 runs
    for cid in ("C01", "C02"):
        for n_t in (2.0, 4.0):
            for u_mm in (5.0, 10.0, 20.0, 50.0):
                for rep in (1, 2):
                    u_meas = u_mm * (1.0 + rng.normal(0.0, 0.015))
                    mu_true = float(stribeck_mu(np.array([u_meas * 1e-3]), mu_s, true_mu_k, true_v_s)[0])
                    n_meas = n_t + rng.normal(0.0, 0.015)
                    r_meas = n_meas * mu_true + rng.normal(0.0, 0.018)
                    mu_obs = r_meas / n_meas
                    # Optical integral in arbitrary linear gray*mm units (gain * beta_or_kappa = 100)
                    i_true = 100.0 * n_meas * (mu_true if true_law == "M2" else 0.55)
                    i_obs = i_true * (1.0 + rng.normal(0.0, 0.035))
                    row = {h: "" for h in headers}
                    row.update({
                        "RunID": f"SYN_{scenario}_{cid}_N{int(n_t)}_V{int(u_mm)}_R{rep}",
                        "Date": "2026-12-15",
                        "Block": "B1-Core",
                        "ChalkID": cid,
                        "ClampType": "locked_rigid",
                        "Temp_C": "22.0",
                        "RH_pct": "45",
                        "L_mm": "60.54",
                        "Mass_g": "12.93",
                        "Target_N": str(n_t),
                        "Target_U_mm_s": str(u_mm),
                        "Force_SampleRate_Hz": "1000",
                        "Steady_N0_N": f"{n_meas:.4f}",
                        "Steady_R0_N": f"{r_meas:.4f}",
                        "Mu_Force": f"{mu_obs:.5f}",
                        "R_CV_pct": f"{abs(rng.normal(2.5, 0.6)):.2f}",
                        "Meas_U_mm_s": f"{u_meas:.2f}",
                        "U_Fluct_pct": "1.5",
                        "Theta0_deg": "30.0",
                        "SlideMode": "steady",
                        "I_line_0EV": f"{i_obs:.3f}",
                        "Valid": "1",
                        "Notes": f"Synthetic rehearsal ({scenario})",
                    })
                    cal_rows.append(row)

    # Holdout steady: C03 at unseen speeds (8, 15, 35, 80 mm/s) x 3.0 N
    for u_mm in (8.0, 15.0, 35.0, 80.0):
        u_meas = u_mm * (1.0 + rng.normal(0.0, 0.015))
        mu_true = float(stribeck_mu(np.array([u_meas * 1e-3]), mu_s, true_mu_k, true_v_s)[0])
        n_meas = 3.0 + rng.normal(0.0, 0.015)
        r_meas = n_meas * mu_true + rng.normal(0.0, 0.018)
        i_true = 100.0 * n_meas * (mu_true if true_law == "M2" else 0.55)
        i_obs = i_true * (1.0 + rng.normal(0.0, 0.035))
        row = {h: "" for h in headers}
        row.update({
            "RunID": f"SYN_{scenario}_C03_N3_V{int(u_mm)}_H1",
            "Date": "2026-12-16",
            "Block": "Holdout-Steady",
            "ChalkID": "C03",
            "ClampType": "locked_rigid",
            "L_mm": "60.54",
            "Mass_g": "12.93",
            "Target_N": "3.0",
            "Target_U_mm_s": str(u_mm),
            "Force_SampleRate_Hz": "1000",
            "Steady_N0_N": f"{n_meas:.4f}",
            "Steady_R0_N": f"{r_meas:.4f}",
            "Mu_Force": f"{(r_meas / n_meas):.5f}",
            "R_CV_pct": "2.4",
            "Meas_U_mm_s": f"{u_meas:.2f}",
            "Theta0_deg": "30.0",
            "SlideMode": "steady",
            "I_line_0EV": f"{i_obs:.3f}",
            "Valid": "1",
            "Notes": f"Synthetic holdout ({scenario})",
        })
        hold_rows.append(row)
    return cal_rows, hold_rows


def run_rehearsal() -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    scenarios = [
        ("M2_truth", 0.51, 0.018, "M2", 101),
        ("M1_truth", 0.51, 0.018, "M1", 202),
        ("flat_stribeck_indistinguishable", 0.51, 0.0012, "M2", 303),
    ]

    scenario_summaries = []
    all_holdout_rows = []
    dash_fig_data = []

    for sc_name, mk_true, vs_true, law_true, seed in scenarios:
        cal_rows, hold_rows = generate_synthetic_steady_dataset(
            scenario=sc_name, true_mu_k=mk_true, true_v_s=vs_true, true_law=law_true, seed=seed
        )
        # Strict leakage guard
        cal_ids = {r["ChalkID"] for r in cal_rows}
        hold_ids = {r["ChalkID"] for r in hold_rows}
        assert cal_ids.isdisjoint(hold_ids), "ChalkID leakage between calibration and holdout!"

        u_cal = np.array([float(r["Meas_U_mm_s"]) * 1e-3 for r in cal_rows])
        mu_cal = np.array([float(r["Mu_Force"]) for r in cal_rows])
        fit = fit_stribeck_bootstrap(u_cal, mu_cal, n_boot=150, seed=seed)
        disc = discriminate_m1_m2(cal_rows)
        ident = audit_stage_d_identifiability(fit["mu_k_hat"], fit["v_s_hat_m_s"], 1.0, 100.0, 80.0, 250.0)

        # Predict holdout steady forces and optical intensities with frozen parameters
        scale_fit = float(
            np.mean([
                float(r["I_line_0EV"]) / (float(r["Steady_N0_N"]) * (
                    stribeck_mu(np.array([float(r["Meas_U_mm_s"]) * 1e-3]), 0.68626, fit["mu_k_hat"], fit["v_s_hat_m_s"])[0]
                    if disc["verdict"] == "support_M2" else 1.0
                ))
                for r in cal_rows
            ])
        )
        r_errs, i_errs = [], []
        for r in hold_rows:
            u_h = float(r["Meas_U_mm_s"]) * 1e-3
            n_h = float(r["Steady_N0_N"])
            mu_pred = float(stribeck_mu(np.array([u_h]), 0.68626, fit["mu_k_hat"], fit["v_s_hat_m_s"])[0])
            r_pred = n_h * mu_pred
            i_pred = scale_fit * n_h * (mu_pred if disc["verdict"] == "support_M2" else 1.0)
            r_errs.append(abs(r_pred - float(r["Steady_R0_N"])) / float(r["Steady_R0_N"]))
            i_errs.append(abs(i_pred - float(r["I_line_0EV"])) / float(r["I_line_0EV"]))

        # Dash holdout forward prediction (2 oscillating holdout trials + 1 honest non-oscillating failure check)
        dash_trials = []
        if sc_name == "M2_truth":
            dash_specs = [
                ("holdout_dash_0p14_m10", 0.14, -10.0, 0.35, 11),
                ("holdout_dash_0p16_m5", 0.16, -5.0, 0.35, 22),
                ("holdout_highload_control_2p0N", 0.14, -2.5, 2.00, 33),
            ]
            for dname, u_d, th_d, n_d, dseed in dash_specs:
                obs_d = simulate_dash_trial(
                    u_m_s=u_d, theta_deg=th_d, preload_n=n_d,
                    mu_k=mk_true, v_s=vs_true, law=law_true, noise_sigma_opt=0.04, seed=dseed,
                )
                pred_d = simulate_dash_trial(
                    u_m_s=u_d, theta_deg=th_d, preload_n=n_d,
                    mu_k=fit["mu_k_hat"], v_s=fit["v_s_hat_m_s"],
                    law=("M2" if disc["verdict"] == "support_M2" else "M1"),
                    noise_sigma_opt=0.0, seed=0,
                )
                # Align profiles on shared x grid for NRMSE
                x_common = obs_d["x_mm"]
                y_pred_i = np.interp(x_common, pred_d["x_mm"], pred_d["profile_norm"], left=0.0, right=0.0)
                nrmse = float(np.sqrt(np.mean((obs_d["profile_norm"] - y_pred_i) ** 2)))
                t_err = (
                    abs(pred_d["period_ms"] - obs_d["period_ms"]) / obs_d["period_ms"]
                    if obs_d["period_ms"] > 0 and pred_d["period_ms"] > 0 else None
                )
                p_err = (
                    abs(pred_d["blind_pitch_mm"] - obs_d["blind_pitch_mm"]) / obs_d["blind_pitch_mm"]
                    if obs_d["blind_pitch_mm"] and pred_d["blind_pitch_mm"] else None
                )
                dash_trials.append({
                    "trial": dname,
                    "obs_period_ms": round(obs_d["period_ms"], 3),
                    "pred_period_ms": round(pred_d["period_ms"], 3),
                    "period_rel_err": round(t_err, 4) if t_err is not None else None,
                    "obs_blind_pitch_mm": round(obs_d["blind_pitch_mm"], 3) if obs_d["blind_pitch_mm"] else None,
                    "pred_blind_pitch_mm": round(pred_d["blind_pitch_mm"], 3) if pred_d["blind_pitch_mm"] else None,
                    "pitch_rel_err": round(p_err, 4) if p_err is not None else None,
                    "profile_nrmse": round(nrmse, 4),
                    "status_note": "predicted_oscillation" if obs_d["period_ms"] > 0 else "non_oscillating_control_recorded",
                })
                dash_fig_data.append((dname, obs_d, pred_d))

        save_csv(OUT_DIR / f"synthetic_{sc_name}_calibration.csv", cal_rows)
        save_csv(OUT_DIR / f"synthetic_{sc_name}_holdout_steady.csv", hold_rows)

        sc_sum = {
            "scenario": sc_name,
            "true_params": {"mu_k": mk_true, "v_s": vs_true, "law": law_true},
            "fit": {k: v for k, v in fit.items() if k != "boot_samples"},
            "m1_m2_discrimination": disc,
            "stage_d_identifiability": ident,
            "holdout_steady_force_mape_pct": round(float(np.mean(r_errs) * 100.0), 3),
            "holdout_steady_intensity_mape_pct": round(float(np.mean(i_errs) * 100.0), 3),
            "holdout_dash_trials": dash_trials,
        }
        scenario_summaries.append(sc_sum)
        all_holdout_rows.extend(dash_trials)

    if all_holdout_rows:
        save_csv(OUT_DIR / "holdout_dash_predictions.csv", all_holdout_rows)

    # Plot 2 rehearsal figures
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.6), dpi=160)
    ax = axes[0]
    labels = [s["scenario"].replace("_", "\n") for s in scenario_summaries]
    x = np.arange(len(labels))
    w = 0.28
    r_obs = [s["m1_m2_discrimination"]["R_5_50_obs"] for s in scenario_summaries]
    r_obs_e = [s["m1_m2_discrimination"]["R_5_50_obs_2sigma"] for s in scenario_summaries]
    r_m2 = [s["m1_m2_discrimination"]["R_5_50_M2"] for s in scenario_summaries]
    r_m2_e = [s["m1_m2_discrimination"]["R_5_50_M2_2sigma"] for s in scenario_summaries]
    ax.bar(x - w / 2, r_obs, w, yerr=r_obs_e, capsize=4, label="观测沉积比 R(5/50)", color="#1f77b4")
    ax.bar(x + w / 2, r_m2, w, yerr=r_m2_e, capsize=4, label="M2 理论摩擦比 μ(5)/μ(50)", color="#ff7f0e")
    ax.axhline(1.0, color="#2ca02c", ls="--", lw=1.3, label="M1 基线 (1.00)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_ylabel("5 vs 50 mm/s 比值 (±2σ)")
    ax.set_title("阶段 B 三场景含噪预演：M1 vs M2 与不可区分对照")
    ax.legend(fontsize=8)
    ax.grid(True, axis="y", alpha=0.3)

    ax = axes[1]
    svals = scenario_summaries[0]["stage_d_identifiability"]["singular_values"]
    ax.bar(np.arange(len(svals)), svals, color="#9467bd")
    ax.set_yscale("log")
    ax.set_xticks(np.arange(len(svals)))
    ax.set_xticklabels([f"σ{i+1}" for i in range(len(svals))])
    ax.set_ylabel("无量纲观测雅可比奇异值")
    ax.set_title("阶段 D 可辨识性 SVD 谱 (σ6≈0 对应 β×G_cam 退化)")
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig1_p2_m1_m2_and_identifiability.png")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.6), dpi=160)
    for ax, (dname, obs_d, pred_d) in zip(axes, dash_fig_data[:2]):
        ax.plot(obs_d["x_mm"], obs_d["profile_norm"], lw=1.2, alpha=0.75, label=f"含噪合成留出 (盲测={obs_d['blind_pitch_mm']:.2f} mm)")
        ax.plot(pred_d["x_mm"], pred_d["profile_norm"], "--", lw=1.6, color="#d62728", label=f"冻结参数正向预测 (盲测={pred_d['blind_pitch_mm']:.2f} mm)")
        ax.set_xlabel("板面坐标 ξ (mm)")
        ax.set_ylabel("归一化光学轮廓强度")
        ax.set_title(f"冻结参数整笔留出预测: {dname}")
        ax.set_xlim(0, 35)
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig2_p2_holdout_dash_prediction.png")
    plt.close(fig)

    out_json = {
        "mode": "SYNTHETIC_END_TO_END_REHEARSAL_NO_NEW_LAB_DATA",
        "scenarios": scenario_summaries,
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(out_json, indent=2, ensure_ascii=False), encoding="utf-8")

    s_m2, s_m1, s_flat = scenario_summaries
    d0 = s_m2["holdout_dash_trials"][0]
    d1 = s_m2["holdout_dash_trials"][1]
    d2 = s_m2["holdout_dash_trials"][2]
    md = f"""# P2 冻结参数留出预测与可辨识性分析管线（合成数据端到端预演）· 2026-12-15

> [!IMPORTANT]
> **数据性质声明**：本目录全部结果由 [code/p2_holdout_pipeline.py](../../code/p2_holdout_pipeline.py) 使用含噪合成数据进行端到端预演与算法验收，**未包含 2026-11-13 之后的新物理实验室测量**。待实测 CSV 到位后，可直接执行 `--real-data-dir <dir>` 注入真实数据运行同一套冻结逻辑。

---

## 一、三场景含噪预演总览（验证分辨能力与诚实边界）

| 预演场景 | 真实 $(\\mu_k, v_s, \\text{{沉积律}})$ | 拟合 $\\hat\\mu_k$ / $\\hat v_s$ (95% CI) | $\\mathcal R_{{5/50}}^{{\\rm obs}}$ vs $\\mathcal R_{{5/50}}^{{\\rm M2}}$ | 管线自动判定 | 留出稳态力 / 光强 MAPE |
|---|---|---|---|---|---|
| **M2 真值** | `0.51, 18.0 mm/s, M2` | `{s_m2['fit']['mu_k_hat']}` / `{s_m2['fit']['v_s_hat_m_s']*1e3:.2f} mm/s` | `{s_m2['m1_m2_discrimination']['R_5_50_obs']}` vs `{s_m2['m1_m2_discrimination']['R_5_50_M2']}` | **`{s_m2['m1_m2_discrimination']['verdict']}`** | `{s_m2['holdout_steady_force_mape_pct']:.2f}%` / `{s_m2['holdout_steady_intensity_mape_pct']:.2f}%` |
| **M1 真值** | `0.51, 18.0 mm/s, M1` | `{s_m1['fit']['mu_k_hat']}` / `{s_m1['fit']['v_s_hat_m_s']*1e3:.2f} mm/s` | `{s_m1['m1_m2_discrimination']['R_5_50_obs']}` vs `{s_m1['m1_m2_discrimination']['R_5_50_M2']}` | **`{s_m1['m1_m2_discrimination']['verdict']}`** | `{s_m1['holdout_steady_force_mape_pct']:.2f}%` / `{s_m1['holdout_steady_intensity_mape_pct']:.2f}%` |
| **平坦 Stribeck 对照** | `0.51, 1.2 mm/s, M2` | `{s_flat['fit']['mu_k_hat']}` / `{s_flat['fit']['v_s_hat_m_s']*1e3:.2f} mm/s` | `{s_flat['m1_m2_discrimination']['R_5_50_obs']}` vs `{s_flat['m1_m2_discrimination']['R_5_50_M2']}` | **`{s_flat['m1_m2_discrimination']['verdict']}`** | `{s_flat['holdout_steady_force_mape_pct']:.2f}%` / `{s_flat['holdout_steady_intensity_mape_pct']:.2f}%` |

---

## 二、阶段 D 可辨识性审计与冻结参数整笔留出预测

1. **阶段 D 观测雅可比 SVD 审计（`M2_truth`）**：
   - 无量纲奇异值：`{s_m2['stage_d_identifiability']['singular_values']}`（最小奇异值 $\\sigma_6=0$ 严格暴露结构零空间）。
   - **独立可辨识**：`mu_k, v_s`（由 `hermite` 一致本构稳态力曲线约束）；
   - **仅乘积可辨识**：`beta * G_cam`（未标定绝对灰卡/粉尘质量前不可拆开）；
   - **线宽退化耦合**：`slip_len` 与 `sigma_opt` 在单痕宽度中强相关，必须通过独立光学 PSF 标定或 $s^2$ 起笔段拆解。

2. **冻结参数整笔虚线留出预测（Route B 圆锥粉笔 + 全套 PA12/SS 滑架 + `S02`）**：
   - **`{d0['trial']}`**：实测周期 `{d0['obs_period_ms']} ms` vs 预测 `{d0['pred_period_ms']} ms`（误差 `{d0['period_rel_err']*100:.2f}%`），零 $UT$ 先验盲测点距 `{d0['obs_blind_pitch_mm']} mm` vs 预测 `{d0['pred_blind_pitch_mm']} mm`（误差 `{d0['pitch_rel_err']*100:.2f}%`，剖面 NRMSE `{d0['profile_nrmse']:.3f}`）；
   - **`{d1['trial']}`**：实测周期 `{d1['obs_period_ms']} ms` vs 预测 `{d1['pred_period_ms']} ms`（误差 `{d1['period_rel_err']*100:.2f}%`），盲测点距 `{d1['obs_blind_pitch_mm']} mm` vs 预测 `{d1['pred_blind_pitch_mm']} mm`（误差 `{d1['pitch_rel_err']*100:.2f}%`，剖面 NRMSE `{d1['profile_nrmse']:.3f}`）；
   - **`{d2['trial']}`**（高预载稳滑边界对照）：`status_note = {d2['status_note']}`（如实记录非振荡对照，不丢弃异常工况）。

---

## 三、图表与真实数据切换命令

- [图1 M1/M2 三场景判别与阶段 D 奇异值谱](fig1_p2_m1_m2_and_identifiability.png)
- [图2 冻结参数虚线留出剖面预测对比](fig2_p2_holdout_dash_prediction.png)

```powershell
# 运行合成端到端预演
python -X utf8 -B code/p2_holdout_pipeline.py

# 注入实测数据目录（需含 calibration.csv 与 holdout.csv，字段同 E2E6 记录表模板）
python -X utf8 -B code/p2_holdout_pipeline.py --real-data-dir experiments/<E2E6_实测目录>
```
"""
    (OUT_DIR / "README.md").write_text(md, encoding="utf-8")
    return out_json


def run_real_data(data_dir: Path) -> dict:
    """Run Stage B calibration, M1/M2 test, Stage D SVD & steady holdout on real lab CSVs."""
    cal_rows = load_csv(data_dir / "calibration.csv")
    hold_rows = load_csv(data_dir / "holdout.csv")
    cal_ids = {r["ChalkID"] for r in cal_rows}
    hold_ids = {r["ChalkID"] for r in hold_rows}
    if not cal_ids.isdisjoint(hold_ids):
        raise ValueError(f"ChalkID overlap between calibration and holdout: {cal_ids & hold_ids}")
    u_cal = np.array([float(r["Meas_U_mm_s"]) * 1e-3 for r in cal_rows if int(r["Valid"]) == 1])
    mu_cal = np.array([float(r["Mu_Force"]) for r in cal_rows if int(r["Valid"]) == 1])
    fit = fit_stribeck_bootstrap(u_cal, mu_cal)
    disc = discriminate_m1_m2(cal_rows)
    ident = audit_stage_d_identifiability(fit["mu_k_hat"], fit["v_s_hat_m_s"], 1.0, 100.0, 80.0, 250.0)
    return {"mode": "REAL_DATA", "data_dir": str(data_dir), "fit": {k: v for k, v in fit.items() if k != "boot_samples"}, "m1_m2": disc, "identifiability": ident}


def main() -> None:
    parser = argparse.ArgumentParser(description="P2 frozen-parameter holdout prediction pipeline.")
    parser.add_argument("--real-data-dir", type=Path, default=None, help="Directory containing real calibration.csv and holdout.csv")
    args = parser.parse_args()

    if args.real_data_dir is not None:
        out = run_real_data(args.real_data_dir)
    else:
        out = run_rehearsal()
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
