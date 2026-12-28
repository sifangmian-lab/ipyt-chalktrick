# -*- coding: utf-8 -*-
"""
chalk-apparatus-v4r4 百元极限降本方案 广义质量矩阵 × 三轨刚度 × v4_model.py 动力学闭环复核
========================================================================================
直接复用 v4r4 现有 model_report.json / dfm_audit_report.json 实测体积与枢轴转动惯量，
按百元降本材料组合（FDM PETG P02/P03 + SLA 韧性树脂 P04A/B/C + P05/P06 塑料压板配 M3 平垫圈）
重算广义质量矩阵、静重力下沉、旁路共振与片簧应力安全系数，并在 code/v4_model.py 上复核：
  1. TrackA_DIY_G2a_m5deg        (主推 A 轨: 0.12 mm 矩形 X/θ + 12×0.50 mm 免孔 Y, -5°)
  2. TrackA_DIY_G2a_m10deg       (对照: 同 A 轨, -10°)
  3. TrackA_DIY_Cyl7mm_m22p5deg  (对照: 同 A 轨, Ø7 mm @ -22.5°)
  4. TrackB_S06EDM_G2a_m5deg     (备选 B 轨: 12×0.15 X + 12×0.50 Y + S06 快走丝, -5°)
  5. TrackC_3BladeEDM_G2a_m5deg  (备选 C 轨: 精简三组片簧快走丝 S04/S06/S02, -5°)

注意：本脚本仅输出至 budget_100rmb/budget_100rmb_dynamics_crosscheck.json，不改动任何既有 v4r4 文件。
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys

import numpy as np

BUDGET_DIR = Path(__file__).resolve().parent
V4R4_DIR = BUDGET_DIR.parent
REPO_ROOT = V4R4_DIR.parents[2]
CODE_DIR = REPO_ROOT / "code"
sys.path.insert(0, str(CODE_DIR))
sys.path.insert(0, str(CODE_DIR / "tools"))

from v4_model import V4Model, integrate_v4  # noqa: E402
from v4_p1_apparatus_mass_audit import (  # noqa: E402
    extract_stats,
    make_base_route_b,
    render_blind_optical,
)

# SUS301-EH 弹簧钢带材料常数与有效跨距（与 v4r4 build_chalk_apparatus_v4r4.py 一致）
E_SPRING = 197e9       # Pa
SIGMA_Y_MPA = 1150.0   # MPa
RHO_SS = 7.90e-3       # g/mm^3
L_X = 48.0             # mm
L_Y = 50.0             # mm
L_TH = 15.0            # mm

# 百元版 3D 打印件等效密度 (g/mm^3)
RHO_PETG_SOLID = 1.27e-3
RHO_PETG_80PCT = 1.12e-3   # FDM ≥5壁/80%填充实效密度
RHO_SLA_TOUGH = 1.13e-3    # 嘉立创/工业级高韧 SLA 树脂
RHO_PA12_REF = 1.01e-3     # 原 v4r4 MJF PA12 密度（用于转动惯量等比换算）

# 五金质量 (g)，与 dfm_manufacturability_audit_v4r4.py 一致
M_M3_10_NUT = 1.25
M_M4_18_NUT = 2.60
M_PIN_4X6 = 0.60
M_BRASS_M3_INSERT = 0.45
M_M3_WASHER = 0.15         # Ø7×0.5 mm 标准 M3 304SS 平垫圈约 0.15 g/枚

# v4r4 FreeCAD B-Rep 实测枢轴转动惯量 (PA12 1.01 g/cm^3 -> 换算至 SLA 1.13 g/cm^3)
# 来源：chalk_apparatus_v4r4_routeB_G2a.FCStd / routeA_ref.FCStd 实测
I_P04A_PA12 = 3.377913e-6  # kg·m^2
I_P04B_PA12 = 5.747839e-7  # kg·m^2
I_P04C_SLA = 8.241055e-8   # kg·m^2
I_P04D_SLA = 1.004394e-7   # kg·m^2


def _k_guided_pair(b_mm: float, t_mm: float, l_mm: float) -> float:
    """两片平行导向固定-固定梁平动刚度 K = 2 E b t^3 / L^3 [N/m]。"""
    return 2.0 * E_SPRING * (b_mm * 1e-3) * (t_mm * 1e-3) ** 3 / (l_mm * 1e-3) ** 3


def _k_theta_cross4(b_mm: float, t_mm: float, l_mm: float) -> float:
    """四片 ±45° 对称交叉片簧扭转刚度（一阶梁弯曲理论 K_θ = 4 * E I / L = E b t^3 / (3 L) [N·m/rad]）。"""
    return E_SPRING * (b_mm * 1e-3) * (t_mm * 1e-3) ** 3 / (3.0 * l_mm * 1e-3)


def compute_budget_mass_and_stiffness() -> dict:
    mr = json.loads((V4R4_DIR / "model_report.json").read_text(encoding="utf-8"))
    pm = mr["parts_metrics"]
    om = mr["optional_backup_metrics"]

    # 3D 定制件体积 (mm^3)
    v_p01 = float(pm["P01_flexure_base_mount"]["volume_mm3"])
    v_p02 = float(pm["P02_flexure_mid_bridge"]["volume_mm3"])
    v_p03 = float(pm["P03_flexure_floating_stage"]["volume_mm3"])
    v_p04a = float(pm["P04A_theta_hinge_rotor"]["volume_mm3"])
    v_p04b = float(pm["P04B_swivel_chalk_holder"]["volume_mm3"])
    v_p04c = float(pm["P04C_collet_taper_8to11mm"]["volume_mm3"])
    v_p04d = float(pm["P04D_collet_cyl_7mm"]["volume_mm3"])
    v_p05 = float(om["P05_clamp_plate_XY"]["volume_mm3"])
    v_p06 = float(om["P06_clamp_plate_theta"]["volume_mm3"])

    # 百元版部件质量 (g)
    m_p01 = v_p01 * RHO_PETG_SOLID
    m_p02 = v_p02 * RHO_PETG_80PCT
    m_p03 = v_p03 * RHO_PETG_80PCT
    m_p04a = v_p04a * RHO_SLA_TOUGH
    m_p04b = v_p04b * RHO_SLA_TOUGH
    m_p04c = v_p04c * RHO_SLA_TOUGH
    m_p04d = v_p04d * RHO_SLA_TOUGH

    # 塑料压板 + M3 平垫圈（替代 H01 1.20 g / H02 0.39 g）
    m_p05_raw = v_p05 * RHO_PETG_SOLID
    m_p06_raw = v_p06 * RHO_PETG_SOLID
    m_p05_assy = m_p05_raw + 2.0 * M_M3_WASHER  # 双孔各垫 1 枚 M3 平垫圈
    m_p06_assy = m_p06_raw + 1.0 * M_M3_WASHER  # 单孔垫 1 枚 M3 平垫圈

    # A 轨直条片簧半质量 (g)
    area_x_rect = 68.0 * 24.0 - 4.0 * math.pi * 1.75 ** 2
    area_th_rect = 33.0 * 9.0 - 2.0 * math.pi * 1.75 ** 2
    area_y_rect = 70.0 * 12.0  # 免打孔
    m_x_half_a = 0.5 * 2.0 * area_x_rect * 0.12 * RHO_SS
    m_th_half_a = 0.5 * 4.0 * area_th_rect * 0.12 * RHO_SS
    m_y_half_a = 0.5 * 2.0 * area_y_rect * 0.50 * RHO_SS

    # 按 dfm_manufacturability_audit_v4r4.py 完全一致的随动质量与枢轴转动惯量汇总
    m_clamp_hw_g = 4.0 * m_p06_assy + 6.0 * M_M3_10_NUT + 2.0 * M_PIN_4X6 + m_th_half_a
    m_clamp_tot_g = m_p04a + m_p04b + m_p04c + m_clamp_hw_g

    i_p04a_sla = I_P04A_PA12 * (RHO_SLA_TOUGH / RHO_PA12_REF)
    i_p04b_sla = I_P04B_PA12 * (RHO_SLA_TOUGH / RHO_PA12_REF)
    i_hw_kg_m2 = (
        (4.0 * m_p06_assy + 4.0 * M_M3_10_NUT) * 1e-3 * (0.017 ** 2)
        + M_M3_10_NUT * 1e-3 * (0.01687 ** 2)
        + M_M3_10_NUT * 1e-3 * (0.0130 ** 2)
    )
    i_clamp_g2a = i_p04a_sla + i_p04b_sla + I_P04C_SLA + i_hw_kg_m2
    i_clamp_7mm = i_p04a_sla + i_p04b_sla + I_P04D_SLA + i_hw_kg_m2

    m_p03_hw_g = 2.0 * m_p05_assy + 4.0 * m_p06_assy + 8.0 * M_M3_10_NUT + 0.5 * M_M4_18_NUT + m_x_half_a
    stage_mass_x_g = m_p03 + m_p03_hw_g + m_clamp_tot_g

    m_p02_hw_g = 4.0 * m_p05_assy + 8.0 * M_M3_10_NUT + 0.5 * M_M4_18_NUT + m_y_half_a
    stage_mass_y_g = stage_mass_x_g + m_p02 + m_p02_hw_g

    # 悬吊共振估算（含 P01 PETG + 4×M3 铜螺母 + Y 端五金 + G2a 粉笔）
    m_susp_tot_kg = (stage_mass_y_g + m_p01 + 4.0 * M_BRASS_M3_INSERT + 2.0 * m_p05_assy + 4.0 * 0.70 + 12.9284) * 1e-3
    fn_lc_hz = math.sqrt(50000.0 / m_susp_tot_kg) / (2.0 * math.pi)
    fn_p10b_petg_hz = math.sqrt(5.48e5 / m_susp_tot_kg) / (2.0 * math.pi)

    # 三轨理论刚度与应力核对
    kx_a = _k_guided_pair(24.0, 0.12, L_X)
    ky_a = _k_guided_pair(12.0, 0.50, L_Y)
    kt_a_formula = _k_theta_cross4(9.0, 0.12, L_TH)
    # 同时核对与 v4r4 解析无圆角基线（S06 b=3.66, t=0.15 -> 0.05408）的缩放一致性
    kt_a_scaled = 0.05408 * (9.0 / 3.66) * (0.12 / 0.15) ** 3

    kx_b = _k_guided_pair(12.0, 0.15, L_X)
    ky_b = _k_guided_pair(12.0, 0.50, L_Y)
    kt_b = 0.055391  # 原版 S06 COMSOL 6.4

    stiff_c = mr["theoretical_stiffness"]["route_B_S02_primary"]
    kx_c = float(stiff_c["kx_N_per_m"])
    ky_c = float(stiff_c["ky_N_per_m"])
    kt_c = float(stiff_c["ktheta_Nm_per_rad"])

    # 静重力下沉（含 G2a 粉笔 12.9284 g）
    m_y_g2a_kg = (stage_mass_y_g + 12.9284) * 1e-3
    sag_a_mm = (m_y_g2a_kg * 9.8 / ky_a) * 1e3
    sag_c_mm = (m_y_g2a_kg * 9.8 / ky_c) * 1e3

    # 限位行程弯曲应力与安全系数 (vs SUS301-EH 1150 MPa)
    sig_x_a = 3.0 * E_SPRING * 0.12e-3 * 3.5e-3 / (L_X * 1e-3) ** 2 / 1e6
    sig_y_a = 3.0 * E_SPRING * 0.50e-3 * 2.0e-3 / (L_Y * 1e-3) ** 2 / 1e6
    sig_y_a_lim = 3.0 * E_SPRING * 0.50e-3 * 2.5e-3 / (L_Y * 1e-3) ** 2 / 1e6
    sig_th_a = E_SPRING * 0.12e-3 * math.radians(8.8) / (L_TH * 1e-3) / 1e6
    sig_th_a_6deg = E_SPRING * 0.12e-3 * math.radians(6.0) / (L_TH * 1e-3) / 1e6
    f_y_a_2mm = ky_a * 2.0e-3

    # 无孔 12.7 mm 塞尺片对照（若用户买 1/2 英寸宽塞尺片）
    ky_feeler_12p7 = _k_guided_pair(12.7, 0.50, L_Y)

    return {
        "component_masses_g": {
            "P01_PETG_solid": round(m_p01, 2),
            "P02_PETG_80pct": round(m_p02, 2),
            "P03_PETG_80pct": round(m_p03, 2),
            "P04A_SLA": round(m_p04a, 2),
            "P04B_SLA": round(m_p04b, 2),
            "P04C_SLA": round(m_p04c, 2),
            "P04D_SLA": round(m_p04d, 2),
            "P05_raw_PETG": round(m_p05_raw, 2),
            "P05_with_2xM3_washer": round(m_p05_assy, 2),
            "P06_raw_PETG": round(m_p06_raw, 2),
            "P06_with_1xM3_washer": round(m_p06_assy, 2),
            "clamp_total_with_hw_g": round(m_clamp_tot_g, 2),
        },
        "generalized_mass": {
            "stage_mass_x_kg": round(stage_mass_x_g * 1e-3, 5),
            "stage_mass_y_kg": round(stage_mass_y_g * 1e-3, 5),
            "clamp_inertia_G2a_kg_m2": float(f"{i_clamp_g2a:.4e}"),
            "clamp_inertia_7mm_kg_m2": float(f"{i_clamp_7mm:.4e}"),
            "gravity_sag_mm": {
                "TrackA_B_ky4728": round(sag_a_mm, 4),
                "TrackC_ky6176": round(sag_c_mm, 4),
            },
            "suspended_resonance_hz": {
                "suspended_total_mass_g": round(m_susp_tot_kg * 1e3, 2),
                "with_10N_beam_k50kNm": round(fn_lc_hz, 2),
                "with_P10B_PETG_bypass": round(fn_p10b_petg_hz, 1),
            },
        },
        "track_stiffness": {
            "TrackA_DIY_rect": {
                "kx_n_m": round(kx_a, 3),
                "ky_n_m": round(ky_a, 3),
                "ky_12p7_feeler_n_m": round(ky_feeler_12p7, 3),
                "kt_formula_n_m_rad": round(kt_a_formula, 5),
                "kt_scaled_from_v4r4_n_m_rad": round(kt_a_scaled, 5),
                "kt_used_n_m_rad": round(kt_a_formula, 5),
            },
            "TrackB_S06_EDM": {
                "kx_n_m": round(kx_b, 3),
                "ky_n_m": round(ky_b, 3),
                "kt_n_m_rad": round(kt_b, 5),
            },
            "TrackC_3Blade_EDM": {
                "kx_n_m": round(kx_c, 3),
                "ky_n_m": round(ky_c, 3),
                "kt_n_m_rad": round(kt_c, 5),
            },
        },
        "trackA_stress_and_safety": {
            "X_0p12x24_at_3p5mm_MPa": round(sig_x_a, 1),
            "X_safety_factor": round(SIGMA_Y_MPA / sig_x_a, 2),
            "Y_0p50x12_at_2p0mm_MPa": round(sig_y_a, 1),
            "Y_0p50x12_at_2p5mm_lim_MPa": round(sig_y_a_lim, 1),
            "Y_safety_factor_at_2p0mm": round(SIGMA_Y_MPA / sig_y_a, 2),
            "Y_safety_factor_at_2p5mm": round(SIGMA_Y_MPA / sig_y_a_lim, 2),
            "Y_force_at_2p0mm_N": round(f_y_a_2mm, 2),
            "theta_0p12x9_at_6p0deg_MPa": round(sig_th_a_6deg, 1),
            "theta_0p12x9_at_8p8deg_lim_MPa": round(sig_th_a, 1),
            "theta_safety_factor_at_6p0deg": round(SIGMA_Y_MPA / sig_th_a_6deg, 2),
            "theta_safety_factor_at_8p8deg": round(SIGMA_Y_MPA / sig_th_a, 2),
        },
    }


def main() -> None:
    meta = compute_budget_mass_and_stiffness()
    gm = meta["generalized_mass"]
    ts = meta["track_stiffness"]

    mx = float(gm["stage_mass_x_kg"])
    my = float(gm["stage_mass_y_kg"])
    ith_g2a = float(gm["clamp_inertia_G2a_kg_m2"])
    ith_7mm = float(gm["clamp_inertia_7mm_kg_m2"])

    ka = ts["TrackA_DIY_rect"]
    kb = ts["TrackB_S06_EDM"]
    kc = ts["TrackC_3Blade_EDM"]

    cases = [
        (
            "TrackA_DIY_G2a_m5deg",
            "主推 A 轨（纯 DIY 矩形 0.12 mm X/θ + 12×0.50 mm 免孔 Y）· G2a @ -5°",
            make_base_route_b(
                length_m=0.06054,
                radius_m=0.0040925,
                mass_override_kg=0.0129284,
                inertia_override_kg_m2=6.5848e-6,
                kb_override_n_m=17474.91,
                mode_mass_override_kg=2.9941e-5,
                stage_mass_x_kg=mx,
                stage_mass_y_kg=my,
                clamp_inertia_kg_m2=ith_g2a,
                kx_n_m=float(ka["kx_n_m"]),
                ky_n_m=float(ka["ky_n_m"]),
                kt_n_m_rad=float(ka["kt_used_n_m_rad"]),
                angle_deg=-5.0,
                board_speed_m_s=0.14,
                preload_n=0.35,
                theta_kick_rad=0.008,
            ),
            0.60,
            0.35,
        ),
        (
            "TrackA_DIY_G2a_m10deg",
            "对照 A 轨 · G2a @ -10°（检验大倾角周期稳定性）",
            make_base_route_b(
                length_m=0.06054,
                radius_m=0.0040925,
                mass_override_kg=0.0129284,
                inertia_override_kg_m2=6.5848e-6,
                kb_override_n_m=17474.91,
                mode_mass_override_kg=2.9941e-5,
                stage_mass_x_kg=mx,
                stage_mass_y_kg=my,
                clamp_inertia_kg_m2=ith_g2a,
                kx_n_m=float(ka["kx_n_m"]),
                ky_n_m=float(ka["ky_n_m"]),
                kt_n_m_rad=float(ka["kt_used_n_m_rad"]),
                angle_deg=-10.0,
                board_speed_m_s=0.14,
                preload_n=0.35,
                theta_kick_rad=0.008,
            ),
            0.60,
            0.35,
        ),
        (
            "TrackA_DIY_Cyl7mm_m22p5deg",
            "对照 A 轨 · Ø7 mm 圆柱粉笔 @ -22.5° (N0=0.65 N)",
            make_base_route_b(
                length_m=0.080,
                radius_m=0.0035,
                stage_mass_x_kg=mx,
                stage_mass_y_kg=my,
                clamp_inertia_kg_m2=ith_7mm,
                kx_n_m=float(ka["kx_n_m"]),
                ky_n_m=float(ka["ky_n_m"]),
                kt_n_m_rad=float(ka["kt_used_n_m_rad"]),
                angle_deg=-22.5,
                board_speed_m_s=0.14,
                preload_n=0.65,
                theta_kick_rad=0.008,
            ),
            0.60,
            0.35,
        ),
        (
            "TrackB_S06EDM_G2a_m5deg",
            "备选 B 轨（12×0.15 X + 12×0.50 Y + S06 快走丝）· G2a @ -5°",
            make_base_route_b(
                length_m=0.06054,
                radius_m=0.0040925,
                mass_override_kg=0.0129284,
                inertia_override_kg_m2=6.5848e-6,
                kb_override_n_m=17474.91,
                mode_mass_override_kg=2.9941e-5,
                stage_mass_x_kg=mx,
                stage_mass_y_kg=my,
                clamp_inertia_kg_m2=ith_g2a,
                kx_n_m=float(kb["kx_n_m"]),
                ky_n_m=float(kb["ky_n_m"]),
                kt_n_m_rad=float(kb["kt_n_m_rad"]),
                angle_deg=-5.0,
                board_speed_m_s=0.14,
                preload_n=0.35,
                theta_kick_rad=0.008,
            ),
            0.60,
            0.35,
        ),
        (
            "TrackC_3BladeEDM_G2a_m5deg",
            "备选 C 轨（精简三组快走丝 S04/S06/S02 + 塑料压板）· G2a @ -5°",
            make_base_route_b(
                length_m=0.06054,
                radius_m=0.0040925,
                mass_override_kg=0.0129284,
                inertia_override_kg_m2=6.5848e-6,
                kb_override_n_m=17474.91,
                mode_mass_override_kg=2.9941e-5,
                stage_mass_x_kg=mx,
                stage_mass_y_kg=my,
                clamp_inertia_kg_m2=ith_g2a,
                kx_n_m=float(kc["kx_n_m"]),
                ky_n_m=float(kc["ky_n_m"]),
                kt_n_m_rad=float(kc["kt_n_m_rad"]),
                angle_deg=-5.0,
                board_speed_m_s=0.14,
                preload_n=0.35,
                theta_kick_rad=0.008,
            ),
            0.60,
            0.35,
        ),
    ]

    results = []
    for cid, desc, vp, horizon, settled in cases:
        m = V4Model(vp)
        sol, _, _ = integrate_v4(
            m,
            max_step=8e-6,
            rtol=1e-7,
            horizon=horizon,
            stop_at_velocity_zero=False,
            stop_at_force_zero=False,
            stop_at_gap_opening=False,
        )
        t = np.arange(0.0, horizon + 1e-12, 1e-5)
        bud = m.interface_energy_budget(t, sol.sol(t))
        st = extract_stats(t, bud["obs"], settled_from=settled)
        _, _, _, opt = render_blind_optical(vp, horizon, settled)
        ut_mm = vp.board_speed_m_s * st["period_ms"]
        bp = opt["blind_pitch_mm"]
        rel_err = abs(bp - ut_mm) / ut_mm if (bp is not None and ut_mm > 0) else None
        row = {
            "case_id": cid,
            "description": desc,
            "kx_n_m": round(float(vp.kx_n_m), 3),
            "ky_n_m": round(float(vp.ky_n_m), 3),
            "kt_n_m_rad": round(float(vp.kt_n_m_rad), 5),
            "status": st["status"],
            "cycles": st["cycles"],
            "period_ms": round(st["period_ms"], 4),
            "period_cv": round(st["period_cv"], 4),
            "max_gap_um": round(st["max_gap_um"], 2),
            "max_normal_n": round(st["max_normal_n"], 3),
            "expected_ut_mm": round(ut_mm, 4),
            "blind_pitch_mm": round(bp, 4) if bp is not None else None,
            "acf_pitch_mm": round(opt["acf_pitch_mm"], 4) if opt["acf_pitch_mm"] is not None else None,
            "pitch_rel_err": round(rel_err, 4) if rel_err is not None else None,
            "blank_fraction_5pct": round(opt["blank_fraction_5pct"], 4),
            "visible_blank": bool(opt["visible_blank"]),
            "mech_closure_rel_err": float(f"{bud['mech_closure_rel_err']:.3e}"),
            "iface_closure_rel_err": float(f"{bud['iface_closure_rel_err']:.3e}"),
        }
        results.append(row)
        print(
            f"[{cid}] st={row['status']} cyc={row['cycles']:2d} T={row['period_ms']:.3f}ms "
            f"CV={row['period_cv']:.4f} gap={row['max_gap_um']:.1f}um pitch={row['blind_pitch_mm']}mm "
            f"(err={row['pitch_rel_err'] if row['pitch_rel_err'] is not None else -1:.4f}) "
            f"b5={row['blank_fraction_5pct']:.4f} vis={row['visible_blank']} "
            f"E_mech={row['mech_closure_rel_err']:.2e} E_iface={row['iface_closure_rel_err']:.2e}",
            flush=True,
        )

    primary_ids = {"TrackA_DIY_G2a_m5deg", "TrackB_S06EDM_G2a_m5deg", "TrackC_3BladeEDM_G2a_m5deg"}
    primary_rows = [r for r in results if r["case_id"] in primary_ids]
    passed = all(
        r["status"] == 2
        and r["visible_blank"]
        and r["blank_fraction_5pct"] > 0.50
        and r["pitch_rel_err"] is not None
        and r["pitch_rel_err"] < 0.05
        and r["mech_closure_rel_err"] < 1e-4
        and r["iface_closure_rel_err"] < 1e-4
        for r in primary_rows
    )

    out = {
        "model_basis": "chalk-apparatus-v4r4 (zero CAD edit) + budget material substitution",
        "solver_settings": {"horizon_s": 0.60, "settled_from_s": 0.35, "max_step_s": 8e-6, "rtol": 1e-7},
        **meta,
        "cases": results,
        "primary_cases_passed": bool(passed),
        "passed": bool(passed),
    }
    out_path = BUDGET_DIR / "budget_100rmb_dynamics_crosscheck.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved: {out_path}  passed={passed}")
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
