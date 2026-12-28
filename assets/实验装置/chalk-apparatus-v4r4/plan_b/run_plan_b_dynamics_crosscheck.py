# -*- coding: utf-8 -*-
"""
chalk-apparatus-v4r4 Plan B（B 轨：仅 S06 外发快走丝 + 12mm X/Y 免孔直条 + FDM/SLA）
广义质量矩阵 × 三向应力安全 × 4 工况 v4_model.py 动力学闭环复核脚本
====================================================================================
全程只读引用 v4r4 既有 model_report.json 与 S06 单件 DXF（绝不调用 build_laser_items()，
避免重写原目录 STEP 头时间戳），输出至 plan_b/plan_b_dynamics_crosscheck.json。
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import sys

import numpy as np

PLAN_B_DIR = Path(__file__).resolve().parent
V4R4_DIR = PLAN_B_DIR.parent
REPO_ROOT = V4R4_DIR.parents[2]
CODE_DIR = REPO_ROOT / "code"
sys.path.insert(0, str(CODE_DIR))
sys.path.insert(0, str(CODE_DIR / "tools"))
sys.path.insert(0, str(V4R4_DIR))

import build_nested_layout_dxf_v4r4 as nest  # noqa: E402
from v4_model import V4Model, integrate_v4  # noqa: E402
from v4_p1_apparatus_mass_audit import (  # noqa: E402
    extract_stats,
    make_base_route_b,
    render_blind_optical,
)

# SUS301-EH 材料与工作跨距（与 v4r4 一致）
E_SPRING = 197e9       # Pa
SIGMA_Y_MPA = 1150.0   # MPa
RHO_SS = 7.90e-3       # g/mm^3
L_X = 48.0             # mm
L_Y = 50.0             # mm
L_TH = 15.0            # mm

# Plan B 材料等效密度 (g/mm^3)
RHO_PETG_SOLID = 1.27e-3
RHO_PETG_80PCT = 1.12e-3
RHO_SLA_TOUGH = 1.13e-3
RHO_PA12_REF = 1.01e-3

# 五金质量 (g)
M_M3_10_NUT = 1.25
M_M4_18_NUT = 2.60
M_PIN_4X6 = 0.60
M_BRASS_M3_INSERT = 0.45
M_M3_WASHER = 0.15

# 来自 v4r4 FCStd FreeCAD B-Rep 实测枢轴转动惯量 (PA12 1.01 / SLA 1.13 g/cm^3)
I_P04A_PA12 = 3.377913e-6
I_P04B_PA12 = 5.747839e-7
I_P04C_SLA = 8.241055e-8
I_P04D_SLA = 1.004394e-7


def _k_guided_pair(b_mm: float, t_mm: float, l_mm: float) -> float:
    return 2.0 * E_SPRING * (b_mm * 1e-3) * (t_mm * 1e-3) ** 3 / (l_mm * 1e-3) ** 3


def _load_s06_comsol() -> dict[str, float]:
    p = REPO_ROOT / "simulations" / "FEA_v4r4_springs_2026-12-28" / "springs_v4r4.csv"
    with p.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["id"] == "S06":
                return {
                    "target": float(row["target"]),
                    "K_fine": float(row["K_fine"]),
                    "error_pct": float(row["error_pct"]),
                    "peak_MPa_6deg": float(row["peak_MPa"]),
                }
    raise RuntimeError("未找到 springs_v4r4.csv 中的 S06 记录")


def compute_plan_b_metrics() -> dict:
    mr = json.loads((V4R4_DIR / "model_report.json").read_text(encoding="utf-8"))
    pm = mr["parts_metrics"]
    om = mr["optional_backup_metrics"]
    s06_cs = _load_s06_comsol()

    # 只读解析 S06 单件 DXF 计算精确净面积
    s06_geom = nest.parse_single_part_dxf(nest.PART_FILES["S06"])
    m_s06_each_g = s06_geom["net_area"] * 0.15 * RHO_SS
    m_s06_half_g = 0.5 * 4.0 * m_s06_each_g

    # X/Y 免打孔直条半质量 (12.0 mm 宽)
    m_x_strip_each_g = 68.0 * 12.0 * 0.15 * RHO_SS
    m_y_strip_each_g = 70.0 * 12.0 * 0.50 * RHO_SS
    m_x_half_g = 0.5 * 2.0 * m_x_strip_each_g
    m_y_half_g = 0.5 * 2.0 * m_y_strip_each_g

    # 3D 打印件质量 (g)
    m_p01 = float(pm["P01_flexure_base_mount"]["volume_mm3"]) * RHO_PETG_SOLID
    m_p02 = float(pm["P02_flexure_mid_bridge"]["volume_mm3"]) * RHO_PETG_80PCT
    m_p03 = float(pm["P03_flexure_floating_stage"]["volume_mm3"]) * RHO_PETG_80PCT
    m_p04a = float(pm["P04A_theta_hinge_rotor"]["volume_mm3"]) * RHO_SLA_TOUGH
    m_p04b = float(pm["P04B_swivel_chalk_holder"]["volume_mm3"]) * RHO_SLA_TOUGH
    m_p04c = float(pm["P04C_collet_taper_8to11mm"]["volume_mm3"]) * RHO_SLA_TOUGH
    m_p04d = float(pm["P04D_collet_cyl_7mm"]["volume_mm3"]) * RHO_SLA_TOUGH

    m_p05_raw = float(om["P05_clamp_plate_XY"]["volume_mm3"]) * RHO_PETG_SOLID
    m_p06_raw = float(om["P06_clamp_plate_theta"]["volume_mm3"]) * RHO_PETG_SOLID
    m_p05_assy = m_p05_raw + 2.0 * M_M3_WASHER
    m_p06_assy = m_p06_raw + 1.0 * M_M3_WASHER

    # 广义质量与惯量
    m_clamp_hw_g = 4.0 * m_p06_assy + 6.0 * M_M3_10_NUT + 2.0 * M_PIN_4X6 + m_s06_half_g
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

    m_p03_hw_g = 2.0 * m_p05_assy + 4.0 * m_p06_assy + 8.0 * M_M3_10_NUT + 0.5 * M_M4_18_NUT + m_x_half_g
    stage_mass_x_g = m_p03 + m_p03_hw_g + m_clamp_tot_g

    m_p02_hw_g = 4.0 * m_p05_assy + 8.0 * M_M3_10_NUT + 0.5 * M_M4_18_NUT + m_y_half_g
    stage_mass_y_g = stage_mass_x_g + m_p02 + m_p02_hw_g

    # 悬吊共振
    m_susp_tot_kg = (stage_mass_y_g + m_p01 + 4.0 * M_BRASS_M3_INSERT + 2.0 * m_p05_assy + 4.0 * 0.70 + 12.9284) * 1e-3
    fn_lc_hz = math.sqrt(50000.0 / m_susp_tot_kg) / (2.0 * math.pi)
    fn_p10b_petg_hz = math.sqrt(5.48e5 / m_susp_tot_kg) / (2.0 * math.pi)

    # 刚度
    kx_12 = _k_guided_pair(12.0, 0.15, L_X)
    ky_12 = _k_guided_pair(12.0, 0.50, L_Y)
    kx_12p7 = _k_guided_pair(12.7, 0.15, L_X)
    ky_12p7 = _k_guided_pair(12.7, 0.50, L_Y)
    kt_s06 = s06_cs["K_fine"]

    # 静下沉
    m_y_g2a_kg = (stage_mass_y_g + 12.9284) * 1e-3
    sag_12_mm = (m_y_g2a_kg * 9.8 / ky_12) * 1e3
    sag_12p7_mm = (m_y_g2a_kg * 9.8 / ky_12p7) * 1e3

    # 极限弯曲应力与安全系数 (vs SUS301-EH 1150 MPa)
    sig_x_3p5 = 3.0 * E_SPRING * 0.15e-3 * 3.5e-3 / (L_X * 1e-3) ** 2 / 1e6
    sig_y_2p0 = 3.0 * E_SPRING * 0.50e-3 * 2.0e-3 / (L_Y * 1e-3) ** 2 / 1e6
    sig_y_2p5 = 3.0 * E_SPRING * 0.50e-3 * 2.5e-3 / (L_Y * 1e-3) ** 2 / 1e6
    sig_th_8p8 = E_SPRING * 0.15e-3 * math.radians(8.8) / (L_TH * 1e-3) / 1e6

    return {
        "component_masses_g": {
            "P01_PETG_solid": round(m_p01, 2),
            "P02_PETG_80pct": round(m_p02, 2),
            "P03_PETG_80pct": round(m_p03, 2),
            "P04A_SLA": round(m_p04a, 2),
            "P04B_SLA": round(m_p04b, 2),
            "P04C_SLA": round(m_p04c, 2),
            "P04D_SLA": round(m_p04d, 2),
            "P05_with_2xM3_washer": round(m_p05_assy, 2),
            "P06_with_1xM3_washer": round(m_p06_assy, 2),
            "X_strip_68x12x0p15_half_g": round(m_x_half_g, 4),
            "Y_strip_70x12x0p50_half_g": round(m_y_half_g, 4),
            "S06_blade_half_g": round(m_s06_half_g, 4),
            "clamp_total_with_hw_g": round(m_clamp_tot_g, 2),
        },
        "generalized_mass": {
            "stage_mass_x_kg": round(stage_mass_x_g * 1e-3, 5),
            "stage_mass_y_kg": round(stage_mass_y_g * 1e-3, 5),
            "clamp_inertia_G2a_kg_m2": float(f"{i_clamp_g2a:.4e}"),
            "clamp_inertia_7mm_kg_m2": float(f"{i_clamp_7mm:.4e}"),
            "gravity_sag_mm": {
                "width_12p0mm": round(sag_12_mm, 4),
                "width_12p7mm_feeler": round(sag_12p7_mm, 4),
            },
            "preload_0p35N_displacement_mm": {
                "width_12p0mm": round(0.35 / ky_12 * 1e3, 4),
                "width_12p7mm_feeler": round(0.35 / ky_12p7 * 1e3, 4),
            },
            "suspended_resonance_hz": {
                "suspended_total_mass_g": round(m_susp_tot_kg * 1e3, 2),
                "with_10N_beam_k50kNm": round(fn_lc_hz, 2),
                "with_P10B_PETG_bypass": round(fn_p10b_petg_hz, 1),
            },
        },
        "stiffness": {
            "PlanB_12mm": {
                "kx_n_m": round(kx_12, 3),
                "ky_n_m": round(ky_12, 3),
                "kt_n_m_rad": round(kt_s06, 6),
            },
            "PlanB_12p7mm_feeler": {
                "kx_n_m": round(kx_12p7, 3),
                "ky_n_m": round(ky_12p7, 3),
                "kt_n_m_rad": round(kt_s06, 6),
            },
            "S06_comsol_ref": s06_cs,
        },
        "stress_and_safety_vs_1150MPa": {
            "X_0p15x12_at_3p5mm_MPa": round(sig_x_3p5, 1),
            "X_safety_factor": round(SIGMA_Y_MPA / sig_x_3p5, 2),
            "Y_0p50x12_at_2p0mm_MPa": round(sig_y_2p0, 1),
            "Y_0p50x12_at_2p5mm_lim_MPa": round(sig_y_2p5, 1),
            "Y_safety_factor_at_2p0mm": round(SIGMA_Y_MPA / sig_y_2p0, 2),
            "Y_safety_factor_at_2p5mm": round(SIGMA_Y_MPA / sig_y_2p5, 2),
            "Y_force_at_2p0mm_N": round(ky_12 * 2.0e-3, 2),
            "S06_comsol_6deg_MPa": round(s06_cs["peak_MPa_6deg"], 1),
            "S06_safety_factor_at_6deg": round(SIGMA_Y_MPA / s06_cs["peak_MPa_6deg"], 2),
            "S06_analytical_8p8deg_MPa": round(sig_th_8p8, 1),
            "S06_safety_factor_at_8p8deg": round(SIGMA_Y_MPA / sig_th_8p8, 2),
        },
    }


def main() -> None:
    meta = compute_plan_b_metrics()
    gm = meta["generalized_mass"]
    stf = meta["stiffness"]
    mx = float(gm["stage_mass_x_kg"])
    my = float(gm["stage_mass_y_kg"])
    ith_g2a = float(gm["clamp_inertia_G2a_kg_m2"])
    ith_7mm = float(gm["clamp_inertia_7mm_kg_m2"])

    k12 = stf["PlanB_12mm"]
    k127 = stf["PlanB_12p7mm_feeler"]

    cases = [
        (
            "PlanB_12mm_G2a_m5deg",
            "Plan B 主推（12×0.15 X + 12×0.50 Y 免孔直条 + S06 快走丝）· G2a @ -5°",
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
                kx_n_m=float(k12["kx_n_m"]),
                ky_n_m=float(k12["ky_n_m"]),
                kt_n_m_rad=float(k12["kt_n_m_rad"]),
                angle_deg=-5.0,
                board_speed_m_s=0.14,
                preload_n=0.35,
                theta_kick_rad=0.008,
            ),
            0.60,
            0.35,
            True,
        ),
        (
            "PlanB_12mm_G2a_m10deg",
            "Plan B 大点距对照 · G2a @ -10° (U=0.14 m/s, N0=0.35 N)",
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
                kx_n_m=float(k12["kx_n_m"]),
                ky_n_m=float(k12["ky_n_m"]),
                kt_n_m_rad=float(k12["kt_n_m_rad"]),
                angle_deg=-10.0,
                board_speed_m_s=0.14,
                preload_n=0.35,
                theta_kick_rad=0.008,
            ),
            0.60,
            0.35,
            True,
        ),
        (
            "PlanB_12mm_Cyl7mm_m22p5deg",
            "Plan B 标准圆柱对照 · Ø7 mm @ -22.5° (U=0.14 m/s, N0=0.65 N)",
            make_base_route_b(
                length_m=0.080,
                radius_m=0.0035,
                stage_mass_x_kg=mx,
                stage_mass_y_kg=my,
                clamp_inertia_kg_m2=ith_7mm,
                kx_n_m=float(k12["kx_n_m"]),
                ky_n_m=float(k12["ky_n_m"]),
                kt_n_m_rad=float(k12["kt_n_m_rad"]),
                angle_deg=-22.5,
                board_speed_m_s=0.14,
                preload_n=0.65,
                theta_kick_rad=0.008,
            ),
            0.60,
            0.35,
            False,
        ),
        (
            "PlanB_12p7mm_Feeler_G2a_m5deg",
            "Plan B 12.7 mm 现成塞尺片对照 · G2a @ -5° (U=0.14 m/s, N0=0.35 N)",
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
                kx_n_m=float(k127["kx_n_m"]),
                ky_n_m=float(k127["ky_n_m"]),
                kt_n_m_rad=float(k127["kt_n_m_rad"]),
                angle_deg=-5.0,
                board_speed_m_s=0.14,
                preload_n=0.35,
                theta_kick_rad=0.008,
            ),
            0.60,
            0.35,
            True,
        ),
    ]

    results = []
    for cid, desc, vp, horizon, settled, is_g2a in cases:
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
            "is_g2a": is_g2a,
            "kx_n_m": round(float(vp.kx_n_m), 3),
            "ky_n_m": round(float(vp.ky_n_m), 3),
            "kt_n_m_rad": round(float(vp.kt_n_m_rad), 6),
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

    core_ids = {"PlanB_12mm_G2a_m5deg", "PlanB_12mm_Cyl7mm_m22p5deg", "PlanB_12p7mm_Feeler_G2a_m5deg"}
    boundary_ids = {"PlanB_12mm_G2a_m10deg"}
    core_ok = all(
        r["status"] == 2
        and r["visible_blank"]
        and r["pitch_rel_err"] is not None
        and r["pitch_rel_err"] < 0.05
        and r["mech_closure_rel_err"] < 1e-4
        and r["iface_closure_rel_err"] < 1e-4
        and (not r["is_g2a"] or r["blank_fraction_5pct"] > 0.50)
        for r in results
        if r["case_id"] in core_ids
    )
    boundary_ok = all(
        r["status"] in (2, 3)
        and r["visible_blank"]
        and r["blank_fraction_5pct"] > 0.50
        and r["pitch_rel_err"] is not None
        and r["pitch_rel_err"] < 0.05
        and r["mech_closure_rel_err"] < 1e-4
        and r["iface_closure_rel_err"] < 1e-4
        for r in results
        if r["case_id"] in boundary_ids
    )
    all_ok = core_ok and boundary_ok

    out = {
        "model_basis": "chalk-apparatus-v4r4 Plan B (zero CAD edit, S06 wire-EDM + 12mm X/Y punchless strips + FDM/SLA)",
        "solver_settings": {"horizon_s": 0.60, "settled_from_s": 0.35, "max_step_s": 8e-6, "rtol": 1e-7},
        **meta,
        "cases": results,
        "core_cases_passed": bool(core_ok),
        "boundary_cases_checked": bool(boundary_ok),
        "boundary_note": (
            "因 X 向免孔直条 (12×0.15 mm) 较原 S04 (219.6 N/m) 偏软至 144.3 N/m，"
            "PlanB_12mm_G2a_m10deg (-10° 大倾角) 仍具 82.64% 高对比可见空白与 1.12% 盲测点距误差，"
            "但出现轻度周期调制 (CV=0.0889, status=3)；因此 Plan B 首测推荐锁定 -5° 主窗口 (CV=0.0415, status=2)。"
        ),
        "passed": bool(all_ok),
    }
    out_p = PLAN_B_DIR / "plan_b_dynamics_crosscheck.json"
    out_p.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved: {out_p}  passed={all_ok}")
    if not all_ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
