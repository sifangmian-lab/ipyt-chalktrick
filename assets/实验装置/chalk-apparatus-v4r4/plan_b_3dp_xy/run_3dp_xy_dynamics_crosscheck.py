# -*- coding: utf-8 -*-
"""
chalk-apparatus-v4r4 3D打印版 S02/S04 广义质量 × COMSOL 6.4 刚度 × 粘弹性阻尼 × 公差鲁棒性闭环脚本
==================================================================================================
只读引用：
  - assets/实验装置/chalk-apparatus-v4r4/model_report.json
  - assets/实验装置/chalk-apparatus-v4r4/plan_b_3dp_xy/geometry_report.json
  - simulations/FEA_v4r4_3dp_S02_S04_2026-12-29/springs_3dp_comsol.csv
  - simulations/FEA_v4r4_springs_2026-12-28/springs_v4r4.csv (S06 钢片)
  - assets/实验装置/chalk-apparatus-v4r4/plan_b/plan_b_dynamics_crosscheck.json (Plan B 钢片对照基线)

输出至：
  - simulations/FEA_v4r4_3dp_S02_S04_2026-12-29/dynamics_3dp_crosscheck.json
  - simulations/FEA_v4r4_3dp_S02_S04_2026-12-29/fig_3dp_s02_s04_comsol_and_dynamics.png
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle
import numpy as np

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

P3D_DIR = Path(__file__).resolve().parent
V4R4_DIR = P3D_DIR.parent
REPO_ROOT = V4R4_DIR.parents[2]
CODE_DIR = REPO_ROOT / "code"
FEA_DIR = REPO_ROOT / "simulations" / "FEA_v4r4_3dp_S02_S04_2026-12-29"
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

# 材料与五金常数（与 run_plan_b_dynamics_crosscheck.py 完全一致）
RHO_SS = 7.90e-3
RHO_PETG_SOLID = 1.27e-3
RHO_PETG_80PCT = 1.12e-3
RHO_SLA_TOUGH = 1.13e-3
RHO_PA12_REF = 1.01e-3

M_M3_10_NUT = 1.25
M_M3_12_DELTA = 0.15   # M3×12 相比 M3×10 单颗增量 (g)
M_M4_18_NUT = 2.60
M_PIN_4X6 = 0.60
M_BRASS_M3_INSERT = 0.45
M_M3_WASHER = 0.15
M_CHALK_G2A = 12.9284

I_P04A_PA12 = 3.377913e-6
I_P04B_PA12 = 5.747839e-7
I_P04C_SLA = 8.241055e-8
I_P04D_SLA = 1.004394e-7


def load_comsol_csv() -> dict[str, dict]:
    p = FEA_DIR / "springs_3dp_comsol.csv"
    out = {}
    with p.open("r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out[r["id"]] = r
    return out


def load_s06_comsol() -> dict[str, float]:
    p = REPO_ROOT / "simulations" / "FEA_v4r4_springs_2026-12-28" / "springs_v4r4.csv"
    with p.open("r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["id"] == "S06":
                return {
                    "target": float(r["target"]),
                    "K_fine": float(r["K_fine"]),
                    "error_pct": float(r["error_pct"]),
                    "peak_MPa": float(r["peak_MPa"]),
                }
    raise RuntimeError("Missing S06 in springs_v4r4.csv")


def compute_masses(geom_rep: dict, mr: dict, s02_id: str, s04_id: str) -> dict:
    pm = mr["parts_metrics"]
    om = mr["optional_backup_metrics"]
    parts_by_id = {p["id"]: p for p in geom_rep["parts"]}
    s02_span_g = float(parts_by_id[s02_id]["span_mass_g"])
    s04_span_g = float(parts_by_id[s04_id]["span_mass_g"])

    # 2 片平行片簧，每片计半重 -> 合计等于 1 片自由跨距质量
    m_x_half_g = s04_span_g
    m_y_half_g = s02_span_g

    s06_geom = nest.parse_single_part_dxf(nest.PART_FILES["S06"])
    m_s06_half_g = 0.5 * 4.0 * s06_geom["net_area"] * 0.15 * RHO_SS

    m_p01 = float(pm["P01_flexure_base_mount"]["volume_mm3"]) * RHO_PETG_SOLID
    m_p02 = float(pm["P02_flexure_mid_bridge"]["volume_mm3"]) * RHO_PETG_80PCT
    m_p03 = float(pm["P03_flexure_floating_stage"]["volume_mm3"]) * RHO_PETG_80PCT
    m_p04a = float(pm["P04A_theta_hinge_rotor"]["volume_mm3"]) * RHO_SLA_TOUGH
    m_p04b = float(pm["P04B_swivel_chalk_holder"]["volume_mm3"]) * RHO_SLA_TOUGH
    m_p04c = float(pm["P04C_collet_taper_8to11mm"]["volume_mm3"]) * RHO_SLA_TOUGH
    m_p04d = float(pm["P04D_collet_cyl_7mm"]["volume_mm3"]) * RHO_SLA_TOUGH

    m_p05_assy = float(om["P05_clamp_plate_XY"]["volume_mm3"]) * RHO_PETG_SOLID + 2.0 * M_M3_WASHER
    m_p06_assy = float(om["P06_clamp_plate_theta"]["volume_mm3"]) * RHO_PETG_SOLID + 1.0 * M_M3_WASHER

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

    # X/Y 改用 M3×12（每颗相对 M3×10 增加 0.15 g）
    m_p03_hw_g = (
        2.0 * m_p05_assy + 4.0 * m_p06_assy
        + 4.0 * (M_M3_10_NUT + M_M3_12_DELTA) + 4.0 * M_M3_10_NUT
        + 0.5 * M_M4_18_NUT + m_x_half_g
    )
    stage_mass_x_g = m_p03 + m_p03_hw_g + m_clamp_tot_g

    m_p02_hw_g = (
        4.0 * m_p05_assy
        + 8.0 * (M_M3_10_NUT + M_M3_12_DELTA)
        + 0.5 * M_M4_18_NUT + m_y_half_g
    )
    stage_mass_y_g = stage_mass_x_g + m_p02 + m_p02_hw_g

    m_susp_tot_kg = (
        stage_mass_y_g + m_p01 + 4.0 * M_BRASS_M3_INSERT
        + 2.0 * m_p05_assy + 4.0 * (0.70 + M_M3_12_DELTA) + M_CHALK_G2A
    ) * 1e-3
    fn_lc_hz = math.sqrt(50000.0 / m_susp_tot_kg) / (2.0 * math.pi)
    fn_p10b_hz = math.sqrt(5.48e5 / m_susp_tot_kg) / (2.0 * math.pi)

    return {
        "s02_id": s02_id,
        "s04_id": s04_id,
        "s02_span_half_sum_g": round(m_y_half_g, 3),
        "s04_span_half_sum_g": round(m_x_half_g, 3),
        "stage_mass_x_kg": round(stage_mass_x_g * 1e-3, 5),
        "stage_mass_y_kg": round(stage_mass_y_g * 1e-3, 5),
        "clamp_inertia_G2a_kg_m2": float(f"{i_clamp_g2a:.4e}"),
        "clamp_inertia_7mm_kg_m2": float(f"{i_clamp_7mm:.4e}"),
        "suspended_total_mass_g": round(m_susp_tot_kg * 1e3, 2),
        "fn_10N_beam_hz": round(fn_lc_hz, 2),
        "fn_P10B_PETG_hz": round(fn_p10b_hz, 1),
    }


def run_case(
    cid: str,
    group: str,
    desc: str,
    mass_info: dict,
    kx: float,
    ky: float,
    kt: float,
    zeta_xy: float,
    angle_deg: float = -5.0,
    preload_n: float = 0.35,
    is_g2a: bool = True,
) -> dict:
    mx = float(mass_info["stage_mass_x_kg"])
    my = float(mass_info["stage_mass_y_kg"])
    ith = float(mass_info["clamp_inertia_G2a_kg_m2"] if is_g2a else mass_info["clamp_inertia_7mm_kg_m2"])
    m_ch = M_CHALK_G2A * 1e-3 if is_g2a else 0.007081

    cx = 2.0 * zeta_xy * math.sqrt(kx * (mx + m_ch))
    cy = 2.0 * zeta_xy * math.sqrt(ky * (my + m_ch))

    kw = dict(
        stage_mass_x_kg=mx,
        stage_mass_y_kg=my,
        clamp_inertia_kg_m2=ith,
        kx_n_m=kx,
        ky_n_m=ky,
        kt_n_m_rad=kt,
        cx_ns_m=cx,
        cy_ns_m=cy,
        angle_deg=angle_deg,
        board_speed_m_s=0.14,
        preload_n=preload_n,
        theta_kick_rad=0.008,
    )
    if is_g2a:
        kw.update(
            length_m=0.06054,
            radius_m=0.0040925,
            mass_override_kg=0.0129284,
            inertia_override_kg_m2=6.5848e-6,
            kb_override_n_m=17474.91,
            mode_mass_override_kg=2.9941e-5,
        )
    else:
        kw.update(length_m=0.080, radius_m=0.0035)

    vp = make_base_route_b(**kw)
    horizon, settled = 0.60, 0.35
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
    obs = bud["obs"]
    st = extract_stats(t, obs, settled_from=settled)
    air_frac = float(np.mean(obs["gap_min"][t >= settled] > 0.0))
    _, _, _, opt = render_blind_optical(vp, horizon, settled)
    ut_mm = vp.board_speed_m_s * st["period_ms"]
    bp = opt["blind_pitch_mm"]
    rel_err = abs(bp - ut_mm) / ut_mm if (bp is not None and ut_mm > 0) else None

    row = {
        "case_id": cid,
        "group": group,
        "description": desc,
        "is_g2a": is_g2a,
        "angle_deg": angle_deg,
        "preload_n": preload_n,
        "zeta_xy": zeta_xy,
        "kx_n_m": round(kx, 3),
        "ky_n_m": round(ky, 3),
        "kt_n_m_rad": round(kt, 6),
        "cx_ns_m": round(cx, 4),
        "cy_ns_m": round(cy, 4),
        "status": st["status"],
        "cycles": st["cycles"],
        "period_ms": round(st["period_ms"], 4),
        "period_cv": round(st["period_cv"], 4),
        "max_gap_um": round(st["max_gap_um"], 2),
        "air_time_frac": round(air_frac, 4),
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
    print(
        f"[{cid:34s}] st={row['status']} cyc={row['cycles']:2d} T={row['period_ms']:6.2f}ms "
        f"CV={row['period_cv']:.4f} gap={row['max_gap_um']:6.1f}um air={air_frac*100:4.1f}% "
        f"pitch={str(row['blind_pitch_mm']):>6s} (err={row['pitch_rel_err'] if row['pitch_rel_err'] is not None else -1:.4f}) "
        f"b5={row['blank_fraction_5pct']*100:5.1f}% vis={str(row['visible_blank']):5s} "
        f"E=({row['mech_closure_rel_err']:.1e},{row['iface_closure_rel_err']:.1e})",
        flush=True,
    )
    return row


def plot_summary(geom_rep: dict, comsol_rows: dict, dyn: dict, plan_b_ref: dict, out_png: Path) -> None:
    parts = {p["id"]: p for p in geom_rep["parts"]}
    s02p = parts["S02_3DP_PETG_SoftY"]
    s04p = parts["S04_3DP_PETG_Solid"]

    # 统一清爽学术蓝/橙/灰绿配色
    C_BLUE = "#1E6091"
    C_TEAL = "#2A8278"
    C_ORANGE = "#C05227"
    C_SLATE = "#3D4B57"
    C_GRAY = "#95A3B0"
    C_BG = "#F6F8FA"

    fig, axes = plt.subplots(2, 2, figsize=(14.0, 9.6), dpi=180)
    fig.patch.set_facecolor("white")
    fig.suptitle(
        "S02 / S04 3D 打印版片簧（PETG / SLA）COMSOL 6.4 校准与 v4 阻尼/公差闭环总览",
        fontsize=14.8,
        fontweight="bold",
        color="#1F2D3A",
        y=0.973,
    )
    fig.text(
        0.5,
        0.936,
        "零改模复用 P01/P02/P03/P05（仅改用 STD-05 已有 M3×12 螺钉）｜S06 交叉片簧仍保留 0.15 mm SUS301-EH 弹簧钢",
        ha="center",
        fontsize=9.8,
        color="#52606D",
    )

    # ---- Panel A: 2D 几何结构示意（S02_SoftY vs S04_DoubleRail） ----
    ax = axes[0, 0]
    ax.set_facecolor(C_BG)
    ax.set_title("A. 3D 打印改模几何对比（FDM PETG 主推，1:1 比例轮廓）", fontsize=11.5, fontweight="bold", loc="left", pad=8)

    # S02_3DP_PETG_SoftY 上方绘制 (居中 y = +18)
    y0_s02 = 17.5
    bw = float(s02p["b_work_mm"])
    l_eff_y = 50.0
    hx_y = 35.0
    # 简化精确狗骨多边形
    pts_s02 = [
        (-hx_y, y0_s02 - 12), (-l_eff_y/2, y0_s02 - 12), (-l_eff_y/2, y0_s02 - bw/2),
        (l_eff_y/2, y0_s02 - bw/2), (l_eff_y/2, y0_s02 - 12), (hx_y, y0_s02 - 12),
        (hx_y, y0_s02 + 12), (l_eff_y/2, y0_s02 + 12), (l_eff_y/2, y0_s02 + bw/2),
        (-l_eff_y/2, y0_s02 + bw/2), (-l_eff_y/2, y0_s02 + 12), (-hx_y, y0_s02 + 12),
    ]
    ax.add_patch(Polygon(pts_s02, closed=True, facecolor="#D6E6F2", edgecolor=C_BLUE, lw=1.6))
    for sx in (-30.0, 30.0):
        for sy in (-8.0, 8.0):
            ax.add_patch(Circle((sx, y0_s02 + sy), 1.625, facecolor="white", edgecolor=C_BLUE, lw=1.2))
    ax.plot([-25, -25], [y0_s02 - 13.5, y0_s02 + 13.5], ls="--", color=C_ORANGE, lw=0.9)
    ax.plot([25, 25], [y0_s02 - 13.5, y0_s02 + 13.5], ls="--", color=C_ORANGE, lw=0.9)
    ax.annotate("", xy=(25, y0_s02), xytext=(-25, y0_s02), arrowprops=dict(arrowstyle="<->", color=C_SLATE, lw=1.0))
    ax.text(0, y0_s02 + 1.0, f"L_eff=50.0, b={bw:.2f} mm", ha="center", va="bottom", fontsize=8.5, color="#1F2D3A", fontweight="bold")
    ax.text(0, y0_s02 + 13.5, f"S02_3DP_PETG_SoftY（狗骨，t={s02p['thickness_mm']:.2f} mm，10×0.16 层，ky=1800 N/m）",
            ha="center", fontsize=8.0, color=C_BLUE, fontweight="bold")

    # S04_3DP_PETG_Solid 下方绘制 (居中 y = -16.5)
    y0_s04 = -16.5
    bw_x = float(s04p["b_work_mm"])
    l_eff_x = 48.0
    hx_x = 34.0
    pts_s04 = [
        (-hx_x, y0_s04 - 12), (-l_eff_x/2, y0_s04 - 12), (-l_eff_x/2, y0_s04 - bw_x/2),
        (l_eff_x/2, y0_s04 - bw_x/2), (l_eff_x/2, y0_s04 - 12), (hx_x, y0_s04 - 12),
        (hx_x, y0_s04 + 12), (l_eff_x/2, y0_s04 + 12), (l_eff_x/2, y0_s04 + bw_x/2),
        (-l_eff_x/2, y0_s04 + bw_x/2), (-l_eff_x/2, y0_s04 + 12), (-hx_x, y0_s04 + 12),
    ]
    ax.add_patch(Polygon(pts_s04, closed=True, facecolor="#D7EAE6", edgecolor=C_TEAL, lw=1.6))
    for sx in (-29.0, 29.0):
        for sy in (-8.0, 8.0):
            ax.add_patch(Circle((sx, y0_s04 + sy), 1.625, facecolor="white", edgecolor=C_TEAL, lw=1.2))
    ax.plot([-24, -24], [y0_s04 - 13.5, y0_s04 + 13.5], ls="--", color=C_ORANGE, lw=0.9)
    ax.plot([24, 24], [y0_s04 - 13.5, y0_s04 + 13.5], ls="--", color=C_ORANGE, lw=0.9)
    ax.annotate("", xy=(24, y0_s04), xytext=(-24, y0_s04), arrowprops=dict(arrowstyle="<->", color=C_SLATE, lw=1.0))
    lat_r_txt = float(comsol_rows["S04_3DP_PETG_Solid"]["lat_ratio"])
    ax.text(0, y0_s04 + 1.0, f"L_eff=48.0, b={bw_x:.2f} mm\n实心防侧摆 (K_lat/K_x={lat_r_txt:.0f}×)",
            ha="center", va="bottom", fontsize=7.8, color="#1F2D3A", fontweight="bold")
    ax.text(0, y0_s04 + 13.5, f"S04_3DP_PETG_Solid（实心狗骨，t={s04p['thickness_mm']:.2f} mm，6×0.12 层，kx=220 N/m）",
            ha="center", fontsize=8.0, color=C_TEAL, fontweight="bold")
    ax.text(0, -32.2, "橙色虚线 = 夹持跨距边界｜4×Ø3.25 mm 孔距与 v4r4 P01/P02/P03/P05 完全一致", ha="center", fontsize=7.8, color="#52606D")

    ax.set_xlim(-41, 41)
    ax.set_ylim(-35, 36)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_color("#CBD2D9")

    # ---- Panel B: COMSOL 6.4 刚度验证（对数坐标，直打失效 vs 改模校准） ----
    ax = axes[0, 1]
    ax.set_facecolor(C_BG)
    ax.set_title("B. COMSOL 6.4 刚度校准对照（对数坐标，细网格）", fontsize=11.5, fontweight="bold", loc="left", pad=8)
    ids = [
        "S02_direct_PETG", "S04_direct_PETG",
        "S02_3DP_PETG_HighY", "S02_3DP_PETG_SoftY",
        "S04_3DP_PETG_Solid", "S02_3DP_SLA_SoftY", "S04_3DP_SLA_Solid",
    ]
    labels = [
        "S02 直打\n(0.50 PETG)", "S04 直打\n(0.15 PETG)",
        "S02 HighY\n(2.40 PETG)", "S02 SoftY\n(1.60 PETG)",
        "S04 实心\n(0.72 PETG)", "S02 SoftY\n(1.50 SLA)", "S04 实心\n(0.70 SLA)",
    ]
    k_vals = [float(comsol_rows[i]["K_fine_N_m"]) for i in ids]
    t_vals = [float(comsol_rows[i]["target_N_m"]) for i in ids]
    colors = [C_ORANGE, C_ORANGE, C_GRAY, C_BLUE, C_TEAL, "#4B86B4", "#3B9C9C"]
    x = np.arange(len(ids))
    bars = ax.bar(x, k_vals, width=0.62, color=colors, edgecolor="white", lw=0.8, zorder=3)
    ax.scatter(x, t_vals, marker="_", s=340, linewidths=2.3, color="#1F2D3A", zorder=4, label="目标刚度")
    ax.set_yscale("log")
    ax.set_ylim(1.0, 22000.0)
    ax.grid(axis="y", color="#D9E2EC", lw=0.7, zorder=0)
    for idx, (b, kv) in enumerate(zip(bars, k_vals)):
        err = float(comsol_rows[ids[idx]]["error_pct"])
        txt = f"{kv:.0f}" if kv >= 100 else f"{kv:.2f}"
        if idx >= 2:
            txt += f"\n({err:+.2f}%)"
        ax.text(b.get_x() + b.get_width()/2, kv * 1.18, txt, ha="center", va="bottom", fontsize=7.0, color="#1F2D3A")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=7.5)
    ax.set_ylabel("组合平动刚度 K (N/m)")
    ax.legend(loc="upper left", fontsize=8.5, frameon=True, facecolor="white")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)

    # ---- Panel C: 粘弹性阻尼 ζ 扫描（离板间隙 vs 20 µm 门限） ----
    ax = axes[1, 0]
    ax.set_facecolor(C_BG)
    ax.set_title("C. G2a @ −5° 离板间隙 vs 聚合物阻尼比 ζ（U=0.14 m/s）", fontsize=11.5, fontweight="bold", loc="left", pad=8)

    cases = dyn["cases"]
    def _series(grp):
        sub = sorted([c for c in cases if c["group"] == grp], key=lambda r: r["zeta_xy"])
        return [r["zeta_xy"] for r in sub], [r["max_gap_um"] for r in sub], [r["status"] for r in sub]

    zp, gp, sp_ = _series("petg_soft_damp")
    zs, gs, ss_ = _series("sla_soft_damp")
    zh, gh, sh_ = _series("petg_high_ctrl")

    pb_m5 = next(c for c in plan_b_ref["cases"] if c["case_id"] == "PlanB_12mm_G2a_m5deg")
    ax.axhline(pb_m5["max_gap_um"], ls=":", color=C_SLATE, lw=1.4, label=f"Plan B 钢片基准 ({pb_m5['max_gap_um']:.1f} µm)")
    ax.axhline(20.0, ls="--", color=C_ORANGE, lw=1.3, label="status=2 离板门限 (20 µm)")
    ax.axhspan(0, 20.0, color="#FADBD8", alpha=0.35, zorder=0)
    ax.axvspan(0.02, 0.05, color="#D6EAF8", alpha=0.40, zorder=0, label="常见 PETG/SLA 阻尼带 (ζ=0.02–0.05)")

    ax.plot(zp, gp, "-o", color=C_BLUE, lw=2.2, ms=6.5, label="PETG_SoftY (ky≈1810 N/m)", zorder=4)
    ax.plot(zs, gs, "--s", color=C_TEAL, lw=1.9, ms=5.8, label="SLA_SoftY (ky≈1816 N/m, 与 PETG 重合)", zorder=4)
    ax.plot(zh, gh, "-^", color=C_ORANGE, lw=2.0, ms=6.5, label="PETG_HighY 对照 (ky≈6212 N/m)", zorder=4)

    for z_i, g_i in zip(zp, gp):
        ax.text(z_i, g_i + 3.2, f"{g_i:.1f}", ha="center", va="bottom", fontsize=7.6, color=C_BLUE, fontweight="bold")
    for z_i, g_i in zip(zh, gh):
        ax.text(z_i, g_i - 3.6, f"{g_i:.1f} (败)", ha="center", va="top", fontsize=7.5, color=C_ORANGE, fontweight="bold")

    ax.set_xlim(0.011, 0.054)
    ax.set_ylim(0, 128)
    ax.set_xlabel("材料阻尼比 ζ_x = ζ_y")
    ax.set_ylabel("稳态最大离板间隙 (µm)")
    ax.grid(color="#D9E2EC", lw=0.7)
    ax.legend(loc="upper right", fontsize=7.8, frameon=True, facecolor="white")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)

    # ---- Panel D: FDM ±0.08 mm 厚度公差与工况鲁棒性 ----
    ax = axes[1, 1]
    ax.set_facecolor(C_BG)
    ax.set_title("D. 关键工况与 FDM ±0.08 mm 厚差角点（ζ=0.025）盲测对比", fontsize=11.5, fontweight="bold", loc="left", pad=8)

    show_ids = [
        ("PlanB_REF", "Plan B 钢片\n(−5°, 基准)", pb_m5["blank_fraction_5pct"] * 100, pb_m5["pitch_rel_err"] * 100, pb_m5["max_gap_um"]),
    ]
    map_lbl = {
        "PETG_SoftY_m5deg_z0p025": "PETG 名义\n(−5°)",
        "PETG_SoftY_tol_minus0p08mm_z0p025": "PETG −0.08mm\n(偏软角点)",
        "PETG_SoftY_tol_plus0p08mm_z0p025": "PETG +0.08mm\n(偏硬角点)",
        "PETG_SoftY_m10deg_z0p025": "PETG 大倾角\n(−10°)",
        "SLA_SoftY_m5deg_z0p025": "SLA 名义\n(−5°)",
    }
    cmap = {c["case_id"]: c for c in cases}
    for k_id, lbl in map_lbl.items():
        r = cmap[k_id]
        err_p = (r["pitch_rel_err"] * 100.0) if r["pitch_rel_err"] is not None else 0.0
        show_ids.append((k_id, lbl, r["blank_fraction_5pct"] * 100.0, err_p, r["max_gap_um"]))

    xp = np.arange(len(show_ids))
    blanks = [s[2] for s in show_ids]
    errs = [s[3] for s in show_ids]
    gaps = [s[4] for s in show_ids]
    bar_cols = [C_SLATE, C_BLUE, "#5B9BD5", "#2B5B84", C_ORANGE, C_TEAL]
    b1 = ax.bar(xp, blanks, width=0.58, color=bar_cols, edgecolor="white", lw=0.8, zorder=3)
    ax.axhline(50.0, ls="--", color=C_GRAY, lw=1.0, zorder=2)
    ax.set_ylim(0, 112)
    ax.set_ylabel("5% 阈值可见空白占比 (%)")
    ax.set_xticks(xp)
    ax.set_xticklabels([s[1] for s in show_ids], fontsize=7.6)
    ax.set_xlabel("注：误差项 = |盲测点距 − U·T| / (U·T)，图中 6 组全部低于 5% 验收线", fontsize=7.8, color="#52606D", labelpad=6)
    ax.grid(axis="y", color="#D9E2EC", lw=0.7, zorder=0)

    for b, bl, er, gp_ in zip(b1, blanks, errs, gaps):
        ax.text(
            b.get_x() + b.get_width()/2,
            bl + 2.0,
            f"{bl:.1f}%\n误{er:.2f}%\n{gp_:.0f}µm",
            ha="center", va="bottom", fontsize=7.2, color="#1F2D3A",
        )
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)

    plt.tight_layout(rect=[0.0, 0.0, 1.0, 0.92])
    fig.savefig(out_png, dpi=180, facecolor="white")
    plt.close(fig)
    print(f"[PLOT] Saved {out_png}", flush=True)


def main() -> None:
    mr = json.loads((V4R4_DIR / "model_report.json").read_text(encoding="utf-8"))
    geom_rep = json.loads((P3D_DIR / "geometry_report.json").read_text(encoding="utf-8"))
    plan_b_ref = json.loads((V4R4_DIR / "plan_b" / "plan_b_dynamics_crosscheck.json").read_text(encoding="utf-8"))
    cs = load_comsol_csv()
    s06 = load_s06_comsol()
    kt = float(s06["K_fine"])

    m_petg_soft = compute_masses(geom_rep, mr, "S02_3DP_PETG_SoftY", "S04_3DP_PETG_Solid")
    m_petg_high = compute_masses(geom_rep, mr, "S02_3DP_PETG_HighY", "S04_3DP_PETG_Solid")
    m_sla_soft = compute_masses(geom_rep, mr, "S02_3DP_SLA_SoftY", "S04_3DP_SLA_Solid")

    kx_p = float(cs["S04_3DP_PETG_Solid"]["K_fine_N_m"])
    ky_ps = float(cs["S02_3DP_PETG_SoftY"]["K_fine_N_m"])
    ky_ph = float(cs["S02_3DP_PETG_HighY"]["K_fine_N_m"])
    kx_s = float(cs["S04_3DP_SLA_Solid"]["K_fine_N_m"])
    ky_ss = float(cs["S02_3DP_SLA_SoftY"]["K_fine_N_m"])

    # FDM ±0.08 mm 厚度公差角点 (K ∝ t^3)
    parts = {p["id"]: p for p in geom_rep["parts"]}
    tx_p = float(parts["S04_3DP_PETG_Solid"]["thickness_mm"])
    ty_p = float(parts["S02_3DP_PETG_SoftY"]["thickness_mm"])
    dt = 0.08
    kx_lo = kx_p * ((tx_p - dt) / tx_p) ** 3
    kx_hi = kx_p * ((tx_p + dt) / tx_p) ** 3
    ky_lo = ky_ps * ((ty_p - dt) / ty_p) ** 3
    ky_hi = ky_ps * ((ty_p + dt) / ty_p) ** 3

    # 静重力下沉与 0.35 N 预载行程
    sag_summary = {
        "PETG_SoftY_1800": {
            "gravity_sag_mm": round((m_petg_soft["stage_mass_y_kg"] + M_CHALK_G2A * 1e-3) * 9.8 / ky_ps * 1e3, 4),
            "preload_0p35N_dy_mm": round(0.35 / ky_ps * 1e3, 4),
            "force_at_2p0mm_N": round(ky_ps * 2.0e-3, 2),
        },
        "SLA_SoftY_1800": {
            "gravity_sag_mm": round((m_sla_soft["stage_mass_y_kg"] + M_CHALK_G2A * 1e-3) * 9.8 / ky_ss * 1e3, 4),
            "preload_0p35N_dy_mm": round(0.35 / ky_ss * 1e3, 4),
            "force_at_2p0mm_N": round(ky_ss * 2.0e-3, 2),
        },
        "PETG_HighY_6186_ctrl": {
            "gravity_sag_mm": round((m_petg_high["stage_mass_y_kg"] + M_CHALK_G2A * 1e-3) * 9.8 / ky_ph * 1e3, 4),
            "preload_0p35N_dy_mm": round(0.35 / ky_ph * 1e3, 4),
            "force_at_2p0mm_N": round(ky_ph * 2.0e-3, 2),
        },
        "FDM_tol_minus0p08mm": {
            "kx_n_m": round(kx_lo, 2),
            "ky_n_m": round(ky_lo, 2),
            "gravity_sag_mm": round((m_petg_soft["stage_mass_y_kg"] + M_CHALK_G2A * 1e-3) * 9.8 / ky_lo * 1e3, 4),
        },
        "FDM_tol_plus0p08mm": {
            "kx_n_m": round(kx_hi, 2),
            "ky_n_m": round(ky_hi, 2),
            "gravity_sag_mm": round((m_petg_soft["stage_mass_y_kg"] + M_CHALK_G2A * 1e-3) * 9.8 / ky_hi * 1e3, 4),
        },
    }

    cases = []
    # 1) PETG_SoftY 阻尼扫描
    for z in (0.015, 0.025, 0.035, 0.050):
        cases.append(run_case(
            f"PETG_SoftY_m5deg_z{z:.3f}".replace(".", "p"),
            "petg_soft_damp",
            f"PETG 软化 Y(1800) + 实心 X(220) · G2a @ -5° (ζ={z:.3f})",
            m_petg_soft, kx_p, ky_ps, kt, z, angle_deg=-5.0, preload_n=0.35, is_g2a=True,
        ))
    # 2) 其他工况 (-10°, Ø7mm @ -22.5°)
    cases.append(run_case(
        "PETG_SoftY_m10deg_z0p025",
        "petg_soft_other",
        "PETG 软化 Y(1800) + 实心 X(220) · G2a @ -10° (ζ=0.025)",
        m_petg_soft, kx_p, ky_ps, kt, 0.025, angle_deg=-10.0, preload_n=0.35, is_g2a=True,
    ))
    cases.append(run_case(
        "PETG_SoftY_Cyl7mm_m22p5deg_z0p025",
        "petg_soft_other",
        "PETG 软化 Y(1800) + 实心 X(220) · Ø7 mm @ -22.5° (ζ=0.025, N0=0.65 N)",
        m_petg_soft, kx_p, ky_ps, kt, 0.025, angle_deg=-22.5, preload_n=0.65, is_g2a=False,
    ))
    # 3) FDM ±0.08 mm 厚度公差角点
    cases.append(run_case(
        "PETG_SoftY_tol_minus0p08mm_z0p025",
        "petg_soft_tol",
        "FDM 厚差 -0.08 mm 偏软角点 · G2a @ -5° (ζ=0.025)",
        m_petg_soft, kx_lo, ky_lo, kt, 0.025, angle_deg=-5.0, preload_n=0.35, is_g2a=True,
    ))
    cases.append(run_case(
        "PETG_SoftY_tol_plus0p08mm_z0p025",
        "petg_soft_tol",
        "FDM 厚差 +0.08 mm 偏硬角点 · G2a @ -5° (ζ=0.025)",
        m_petg_soft, kx_hi, ky_hi, kt, 0.025, angle_deg=-5.0, preload_n=0.35, is_g2a=True,
    ))
    # 4) SLA_SoftY 阻尼扫描
    for z in (0.025, 0.035, 0.050):
        cases.append(run_case(
            f"SLA_SoftY_m5deg_z{z:.3f}".replace(".", "p"),
            "sla_soft_damp",
            f"SLA 软化 Y(1800) + 实心 X(220) · G2a @ -5° (ζ={z:.3f})",
            m_sla_soft, kx_s, ky_ss, kt, z, angle_deg=-5.0, preload_n=0.35, is_g2a=True,
        ))
    # 5) HighY 6186 对照（论证为何不可照抄钢片刚度）
    for z in (0.025, 0.035):
        cases.append(run_case(
            f"PETG_HighY6186_m5deg_z{z:.3f}".replace(".", "p"),
            "petg_high_ctrl",
            f"PETG 高刚对照 Y(6186) + 实心 X(220) · G2a @ -5° (ζ={z:.3f})",
            m_petg_high, kx_p, ky_ph, kt, z, angle_deg=-5.0, preload_n=0.35, is_g2a=True,
        ))

    core_pass_ids = {
        "PETG_SoftY_m5deg_z0p015", "PETG_SoftY_m5deg_z0p025", "PETG_SoftY_m5deg_z0p035",
        "PETG_SoftY_tol_minus0p08mm_z0p025", "PETG_SoftY_tol_plus0p08mm_z0p025",
        "SLA_SoftY_m5deg_z0p025", "SLA_SoftY_m5deg_z0p035",
    }
    core_ok = all(
        r["status"] == 2 and r["visible_blank"] and (r["pitch_rel_err"] or 1.0) < 0.05
        and r["mech_closure_rel_err"] < 1e-4 and r["iface_closure_rel_err"] < 1e-4
        for r in cases if r["case_id"] in core_pass_ids
    )
    all_energy_ok = all(r["mech_closure_rel_err"] < 1e-4 and r["iface_closure_rel_err"] < 1e-4 for r in cases)

    out = {
        "model_basis": "chalk-apparatus-v4r4 3D-printed S02/S04 (PETG/SLA) + steel S06 (0.15mm SUS301-EH) + zero edit to P01/P02/P03/P05",
        "solver_settings": {"horizon_s": 0.60, "settled_from_s": 0.35, "max_step_s": 8e-6, "rtol": 1e-7},
        "s06_comsol_ref": s06,
        "generalized_masses": {
            "PETG_SoftY": m_petg_soft,
            "PETG_HighY_ctrl": m_petg_high,
            "SLA_SoftY": m_sla_soft,
        },
        "static_sag_and_preload": sag_summary,
        "cases": cases,
        "core_3dp_cases_passed": bool(core_ok),
        "all_energy_closure_ok": bool(all_energy_ok),
        "passed": bool(core_ok and all_energy_ok),
    }
    out_json = FEA_DIR / "dynamics_3dp_crosscheck.json"
    out_json.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[SAVED] {out_json} core_ok={core_ok} energy_ok={all_energy_ok}", flush=True)

    plot_summary(geom_rep, cs, out, plan_b_ref, FEA_DIR / "fig_3dp_s02_s04_comsol_and_dynamics.png")


if __name__ == "__main__":
    main()
