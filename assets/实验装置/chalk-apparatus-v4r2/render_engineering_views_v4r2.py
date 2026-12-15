# -*- coding: utf-8 -*-
"""
chalk-apparatus-v4r2 五工艺定型高清工程图集渲染脚本
====================================================
生成 4 张高清工程视图至 assets/实验装置/chalk-apparatus-v4r2/views/：
  1. 01_v4r2_process_color_overview.png      —— 按五工艺/材料着色的整机总览与核心局部放大
  2. 02_v4r2_dfm_fixes_comparison.png        —— 12项DFM修复重点部位(P00/P01/P10A/P03/P04A/P04B/P04C)
  3. 03_v4r2_orthographic_and_metrics.png    —— 正交投影、-30°~+55°包络与 v4 vs v4r2 指标对比
  4. 04_v4r2_vendor_packages_layout.png      —— 5大发厂目录DXF与3D零件网格一览
"""

from __future__ import annotations

import json
import math
import os
import struct
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VIZ_STL = os.path.join(BASE_DIR, "_viz_stl")
DIR_CNC = os.path.join(BASE_DIR, "01_cnc_6061_al")
DIR_MJF = os.path.join(BASE_DIR, "02_mjf_pa12")
DIR_SLA = os.path.join(BASE_DIR, "03_sla_tough_resin")
DIR_BLADES = os.path.join(BASE_DIR, "04_etch_edm_sus301_blades")
DIR_PLATES = os.path.join(BASE_DIR, "05_laser_edm_plates_shims")
OUT_VIEWS = os.path.join(BASE_DIR, "views")
os.makedirs(OUT_VIEWS, exist_ok=True)


def load_stl_triangles(path: str):
    with open(path, "rb") as f:
        f.read(80)
        n_tri = struct.unpack("<I", f.read(4))[0]
        expected = 84 + n_tri * 50
        f.seek(0, os.SEEK_END)
        if f.tell() == expected and n_tri > 0:
            f.seek(84)
            dt = np.dtype([("n", "<f4", (3,)), ("v", "<f4", (3, 3)), ("attr", "<u2")])
            data = np.frombuffer(f.read(n_tri * 50), dtype=dt)
            return data["v"].astype(np.float64), data["n"].astype(np.float64)
    return np.zeros((0, 3, 3)), np.zeros((0, 3))


def shade_colors(base_rgb, normals, light_dir=(0.45, -0.55, 0.70)):
    ld = np.array(light_dir, dtype=np.float64)
    ld /= np.linalg.norm(ld)
    n_norm = np.linalg.norm(normals, axis=1, keepdims=True)
    n_unit = np.divide(normals, np.maximum(n_norm, 1e-9))
    diff = np.abs(n_unit @ ld)
    intensity = 0.44 + 0.56 * diff
    return np.clip(np.array(base_rgb)[None, :] * intensity[:, None], 0.0, 1.0)


def add_mesh(ax, path_or_key: str, rgb, alpha=1.0, offset=(0.0, 0.0, 0.0), from_viz=True, rot_y_deg=0.0, pivot=(0.0, 0.0, 0.0)):
    path = os.path.join(VIZ_STL, f"{path_or_key}.stl") if from_viz else path_or_key
    if not os.path.isfile(path):
        return None
    verts, norms = load_stl_triangles(path)
    if len(verts) == 0:
        return None
    if abs(rot_y_deg) > 1e-6:
        r = math.radians(rot_y_deg)
        c, s = math.cos(r), math.sin(r)
        px, py, pz = pivot
        v = verts.copy()
        dx = v[..., 0] - px
        dz = v[..., 2] - pz
        v[..., 0] = px + dx * c + dz * s
        v[..., 2] = pz - dx * s + dz * c
        verts = v
        nn = norms.copy()
        nn[..., 0] = norms[..., 0] * c + norms[..., 2] * s
        nn[..., 2] = -norms[..., 0] * s + norms[..., 2] * c
        norms = nn
    if offset != (0.0, 0.0, 0.0):
        verts = verts + np.array(offset, dtype=np.float64)[None, None, :]
    colors = shade_colors(rgb, norms)
    rgba = np.concatenate([colors, np.full((len(colors), 1), alpha)], axis=1)
    poly = Poly3DCollection(verts, facecolors=rgba, edgecolors="none")
    ax.add_collection3d(poly)
    return verts


def set_equal_box(ax, xlim, ylim, zlim):
    cx, cy, cz = np.mean(xlim), np.mean(ylim), np.mean(zlim)
    rx, ry, rz = (xlim[1] - xlim[0]) / 2, (ylim[1] - ylim[0]) / 2, (zlim[1] - zlim[0]) / 2
    r = max(rx, ry, rz)
    ax.set_xlim(cx - r, cx + r)
    ax.set_ylim(cy - r, cy + r)
    ax.set_zlim(cz - r, cz + r)
    ax.set_box_aspect([1, 1, 1])


# 按五大制造工艺严格着色
PALETTE = {
    "frame": (0.78, 0.81, 0.85),
    "rails": (0.50, 0.55, 0.60),
    "carriage": (0.66, 0.71, 0.76),
    "blackboard": (0.12, 0.26, 0.19),
    "z_stage": (0.30, 0.36, 0.44),
    "loadcell": (0.86, 0.66, 0.20),
    # 工艺1: CNC 6061-T6 铝合金 (钴蓝色系)
    "p00_adapter": (0.18, 0.45, 0.78),
    "p09_col": (0.24, 0.52, 0.84),
    "p10a_spacer": (0.32, 0.58, 0.88),
    "p10b_bypass": (0.48, 0.26, 0.78),
    "p01_base": (0.15, 0.42, 0.75),
    # 工艺2: HP MJF PA12 (深青灰 / 暖灰系)
    "p02_mid": (0.24, 0.30, 0.34),
    "p03_float": (0.32, 0.38, 0.43),
    "p04a_rotor": (0.82, 0.36, 0.16),
    "p04b_holder": (0.94, 0.54, 0.18),
    "p08_clamps": (0.28, 0.34, 0.39),
    # 工艺3: 工业级 SLA 韧性尼龙树脂 (翡翠绿)
    "p04c_collet": (0.18, 0.70, 0.42),
    # 工艺4: 光化学蚀刻 / 慢走丝 SUS301-EH (金黄色)
    "springs": (0.94, 0.78, 0.14),
    # 工艺5: 6061-T6 压板 (浅天蓝) & 304SS 锁止片 (绯红)
    "plates": (0.42, 0.72, 0.92),
    "shims": (0.86, 0.18, 0.22),
    "chalk": (0.96, 0.96, 0.92),
}


def render_01_overview():
    fig = plt.figure(figsize=(16.0, 7.6), dpi=200)
    fig.patch.set_facecolor("white")

    ax1 = fig.add_subplot(1, 2, 1, projection="3d")
    for k, col in PALETTE.items():
        if k == "p10b_bypass":
            continue
        add_mesh(ax1, k, col, alpha=0.95 if k != "frame" else 0.70)
    set_equal_box(ax1, (-310, 310), (-140, 140), (0, 440))
    ax1.view_init(elev=20, azim=-52)
    ax1.set_title("A. v4r2 五工艺协同装配总览 (CNC+MJF+SLA+蚀刻+精切)", fontsize=11.5, fontweight="bold", pad=8)
    ax1.set_xlabel("X 切向 (mm)")
    ax1.set_ylabel("Y 横向 (mm)")
    ax1.set_zlabel("Z 法向 (mm)")

    ax2 = fig.add_subplot(1, 2, 2, projection="3d")
    core = [
        "blackboard", "loadcell", "p10a_spacer", "p01_base", "p02_mid", "p03_float",
        "p04a_rotor", "p04b_holder", "p04c_collet", "plates", "springs", "shims", "chalk"
    ]
    for k in core:
        add_mesh(ax2, k, PALETTE[k], alpha=0.96)
    add_mesh(ax2, "p10b_bypass", PALETTE["p10b_bypass"], alpha=0.95, offset=(0.0, 62.0, 0.0))
    ax2.text(115, 62, 286, "P10B CNC 6061-T6 旁路桥\n(档位2换装避共振 fn>1600Hz)", fontsize=8.0, color="#5b21b6", fontweight="bold", ha="center", zorder=150)

    set_equal_box(ax2, (-65, 175), (-50, 95), (45, 295))
    ax2.view_init(elev=16, azim=-62)
    ax2.set_title("B. 柔度核心与五工艺着色分区 (12项DFM缺陷全部清零)", fontsize=11.5, fontweight="bold", pad=8)
    ax2.set_xlabel("X 切向 (mm)")
    ax2.set_ylabel("Y 横向 (mm)")
    ax2.set_zlabel("Z 法向 (mm)")

    legend_items = [
        Patch(facecolor=PALETTE["p01_base"], label="[01] CNC 6061-T6 铝合金 (P00/P01/P09/P10A/P10B)"),
        Patch(facecolor=PALETTE["p02_mid"], label="[02] HP MJF PA12 轻量化运动件 (P02/P03/P08)"),
        Patch(facecolor=PALETTE["p04b_holder"], label="[02] HP MJF PA12 夹持动座 (P04A/P04B, 修复加厚)"),
        Patch(facecolor=PALETTE["p04c_collet"], label="[03] 工业级 SLA 韧性尼龙树脂 (P04C/D/E 衬套)"),
        Patch(facecolor=PALETTE["springs"], label="[04] 光化学蚀刻/慢走丝 SUS301-EH 片簧 (S01..S06)"),
        Patch(facecolor=PALETTE["plates"], label="[05] 6061-T6 2.0mm 压板 H01/H02 (减重54%)"),
        Patch(facecolor=PALETTE["shims"], label="[05] 304SS 2.0mm 锁止垫片 H03"),
        Patch(facecolor=PALETTE["p10b_bypass"], label="P10B 等高旁路桥 (6061-T6, 档位2)"),
    ]
    fig.legend(handles=legend_items, loc="lower center", ncol=4, frameon=True, fontsize=8.3, bbox_to_anchor=(0.5, 0.01))
    plt.tight_layout(rect=[0, 0.12, 1, 1])
    out = os.path.join(OUT_VIEWS, "01_v4r2_process_color_overview.png")
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("Saved:", out)


def render_02_dfm_fixes():
    fig = plt.figure(figsize=(16.0, 9.5), dpi=200)
    fig.patch.set_facecolor("white")

    # 1. P00 + P09 + P10A + P01 Z-chain CNC closeup
    ax1 = fig.add_subplot(2, 2, 1, projection="3d")
    for k in ["p00_adapter", "p09_col", "z_stage", "p10a_spacer", "loadcell", "p01_base"]:
        add_mesh(ax1, k, PALETTE[k], alpha=0.95)
    add_mesh(ax1, "p10b_bypass", PALETTE["p10b_bypass"], alpha=0.95, offset=(0.0, 48.0, 0.0))
    set_equal_box(ax1, (75, 195), (-35, 70), (225, 415))
    ax1.view_init(elev=16, azim=-48)
    ax1.set_title("A. CNC 6061-T6 Z轴刚性链 (DFM-07/08/09 修复)\nP00平底M3攻丝 | P10A M4沉头 | P01底通扳手槽", fontsize=10.2, fontweight="bold")

    # 2. P02 + P03 + P04A MJF closeup (nut corridors + widened theta ears + X-lock shifted)
    ax2 = fig.add_subplot(2, 2, 2, projection="3d")
    for k in ["p02_mid", "p03_float", "p04a_rotor", "plates", "springs", "shims"]:
        add_mesh(ax2, k, PALETTE[k], alpha=0.94)
    set_equal_box(ax2, (-55, 25), (-40, 40), (100, 215))
    ax2.view_init(elev=18, azim=-38)
    ax2.set_title("B. MJF PA12 柔度核心 (DFM-01/03/04/05/06 修复)\n11mmθ锁耳 | +Y凸台背衬2.0mm | 螺母装入净空>=10mm", fontsize=10.2, fontweight="bold")

    # 3. P04A + P04B + P04C closeup
    ax3 = fig.add_subplot(2, 2, 3, projection="3d")
    for k in ["p04a_rotor", "p04b_holder", "p04c_collet", "chalk"]:
        add_mesh(ax3, k, PALETTE[k], alpha=0.95)
    set_equal_box(ax3, (-48, 12), (-25, 25), (85, 145))
    ax3.view_init(elev=15, azim=-125)
    ax3.set_title("C. 夹持头与衬套总成 (DFM-02/10/11 修复)\nP04B耳壁2.2mm/Ø14孔 | 6.1mm销座 | P04C全通释放槽", fontsize=10.2, fontweight="bold")

    # 4. P04C / P04D / P04E SLA collets standalone from 03_sla_tough_resin
    ax4 = fig.add_subplot(2, 2, 4, projection="3d")
    for idx, fn in enumerate(["P04C_collet_taper_8to11mm.stl", "P04D_collet_cyl_7mm.stl", "P04E_collet_cyl_10mm.stl"]):
        add_mesh(ax4, os.path.join(DIR_SLA, fn), PALETTE["p04c_collet"], alpha=0.96, from_viz=False, offset=((idx - 1) * 20.0, 0.0, 0.0))
    set_equal_box(ax4, (-30, 30), (-15, 15), (-2, 24))
    ax4.view_init(elev=28, azim=-55)
    ax4.set_title("D. 工业级 SLA 韧性树脂衬套 (DFM-10 修复)\nØ13.8外径(壁厚>=1.4mm) | 4条开槽全通尾端挡肩", fontsize=10.2, fontweight="bold")

    plt.tight_layout()
    out = os.path.join(OUT_VIEWS, "02_v4r2_dfm_fixes_comparison.png")
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("Saved:", out)


def render_03_orthographic_and_metrics():
    with open(os.path.join(BASE_DIR, "model_report.json"), "r", encoding="utf-8") as f:
        rep = json.load(f)
    with open(os.path.join(BASE_DIR, "dfm_audit_report.json"), "r", encoding="utf-8") as f:
        audit = json.load(f)
    px, _, pz = rep["key_coordinates_mm"]["clamp_pivot_H"]
    gm = audit["generalized_mass_and_resonance"]
    vc = gm["v4_baseline_comparison"]

    fig = plt.figure(figsize=(15.5, 11.2), dpi=200)
    fig.patch.set_facecolor("white")

    # A. XZ 正侧视图
    ax1 = fig.add_subplot(2, 2, 1, projection="3d")
    for k in ["blackboard", "p08_clamps", "loadcell", "p10a_spacer", "p01_base", "p02_mid", "p03_float",
              "p04a_rotor", "p04b_holder", "p04c_collet", "plates", "springs", "shims", "chalk"]:
        add_mesh(ax1, k, PALETTE[k], alpha=0.92)
    set_equal_box(ax1, (-65, 165), (-55, 55), (45, 295))
    ax1.view_init(elev=0, azim=-90)
    ax1.set_yticks([])
    ax1.set_title("A. 正侧视图 (XZ)：SUS301-EH + G2a (-5°, L_out=60.54 mm)", fontsize=10.5, fontweight="bold")
    ax1.set_xlabel("X (mm)")
    ax1.set_zlabel("Z (mm)")

    # B. -30° ~ +55° 11档扫掠包络
    ax2 = fig.add_subplot(2, 2, 2, projection="3d")
    for k in ["p03_float", "p04a_rotor", "springs", "plates"]:
        add_mesh(ax2, k, PALETTE[k], alpha=0.72)
    sweep_cols = [
        (-30.0, (0.15, 0.35, 0.85)),
        (-22.5, (0.10, 0.62, 0.78)),
        (-5.0, (0.16, 0.70, 0.35)),
        (15.0, (0.95, 0.65, 0.15)),
        (42.5, (0.90, 0.35, 0.15)),
        (55.0, (0.75, 0.15, 0.45)),
    ]
    for ang, col in sweep_cols:
        delta = ang - (-5.0)
        add_mesh(ax2, "p04b_holder", col, alpha=0.52, rot_y_deg=-delta, pivot=(px, 0.0, pz))
        add_mesh(ax2, "chalk", col, alpha=0.42, rot_y_deg=-delta, pivot=(px, 0.0, pz))
    set_equal_box(ax2, (px - 52, px + 52), (-34, 34), (pz - 65, pz + 40))
    ax2.view_init(elev=0, azim=-90)
    ax2.set_yticks([])
    ax2.set_title("B. -30° ~ +55° 11档零干涉扫掠包络 (加厚P04B与加宽P04A零擦碰)", fontsize=10.5, fontweight="bold")
    ax2.set_xlabel("X (mm)")
    ax2.set_zlabel("Z (mm)")

    # C. 12项 DFM 检出/修复前后阈值对照
    ax3 = fig.add_subplot(2, 2, 3)
    dfm_labels = [
        "DFM-01\nP04A背衬", "DFM-02\nP04B耳壁", "DFM-03\nP04A舌宽", "DFM-04\nP03耳壁",
        "DFM-05\nP03顶壁", "DFM-06\nP04A通道", "DFM-10\nP04C壁厚", "DFM-11\n销座余量"
    ]
    v4_vals = [0.0, 0.40, -0.925, 0.65, 0.256, 1.80, 1.00, 5.50]
    v4r2_vals = []
    dmap = {d["id"]: d for d in audit["dfm_12_remediation_checks"]}
    for did in ["DFM-01", "DFM-02", "DFM-03", "DFM-04", "DFM-05", "DFM-06", "DFM-10"]:
        v4r2_vals.append(dmap[did]["measured_mm"])
    v4r2_vals.append(dmap["DFM-11"]["pin_seat_mm"])
    x = np.arange(len(dfm_labels))
    w = 0.36
    b1 = ax3.bar(x - w / 2, v4_vals, w, label="v4 基线 (含严重缺陷)", color="#ef4444", alpha=0.85)
    b2 = ax3.bar(x + w / 2, v4r2_vals, w, label="v4r2 定型 (全达标)", color="#16a34a", alpha=0.90)
    ax3.axhline(0, color="#333", lw=0.8)
    for b, val in zip(b1, v4_vals):
        ax3.text(b.get_x() + b.get_width() / 2, max(val, 0) + 0.2, f"{val:.2f}", ha="center", fontsize=7.0, color="#991b1b")
    for b, val in zip(b2, v4r2_vals):
        ax3.text(b.get_x() + b.get_width() / 2, val + 0.2, f"{val:.2f}", ha="center", fontsize=7.0, color="#14532d", fontweight="bold")
    ax3.set_xticks(x)
    ax3.set_xticklabels(dfm_labels, fontsize=7.8)
    ax3.set_ylabel("实测关键壁厚 / 通道 / 孔深 (mm)")
    ax3.set_title("C. DFM 关键几何壁厚与通道修复前后定量对比", fontsize=10.5, fontweight="bold")
    ax3.grid(True, axis="y", alpha=0.3)
    ax3.legend(fontsize=8.2)

    # D. v4 vs v4r2 整机质量与共振对比
    ax4 = fig.add_subplot(2, 2, 4)
    m_labels = ["H01压板单重\n(×10 g)", "X向随动质量\n(g)", "Y向随动质量\n(g)", "S02静态下沉\n(×100 mm)", "P10B旁路fn\n(÷10 Hz)"]
    v4_m = [vc["v4_H01_304SS_g"] * 10.0, vc["v4_stage_mass_x_kg"] * 1e3, vc["v4_stage_mass_y_kg"] * 1e3, 0.2062 * 100.0, 255.5 / 10.0]
    v4r2_m = [vc["v4r2_H01_6061T6_g"] * 10.0, vc["v4r2_stage_mass_x_kg"] * 1e3, vc["v4r2_stage_mass_y_kg"] * 1e3, gm["gravity_sag_with_G2a_mm"]["S02_primary"] * 100.0, gm["suspended_resonance_hz"]["with_P10B_bypass_6061Al"] / 10.0]
    xm = np.arange(len(m_labels))
    bm1 = ax4.bar(xm - w / 2, v4_m, w, label="v4 (304SS压板 / PA12 P10B)", color="#94a3b8")
    bm2 = ax4.bar(xm + w / 2, v4r2_m, w, label="v4r2 (6061-T6压板 / CNC 6061 P10B)", color="#1d4ed8")
    for b, val in zip(bm1, v4_m):
        ax4.text(b.get_x() + b.get_width() / 2, val + 2.5, f"{val:.1f}", ha="center", fontsize=7.5, color="#475569")
    for b, val in zip(bm2, v4r2_m):
        ax4.text(b.get_x() + b.get_width() / 2, val + 2.5, f"{val:.1f}", ha="center", fontsize=7.5, color="#1e3a8a", fontweight="bold")
    ax4.set_xticks(xm)
    ax4.set_xticklabels(m_labels, fontsize=8.0)
    ax4.set_ylabel("指标数值 (按图注比例)")
    ax4.set_title("D. 工艺重选带来的性能提升：6061-T6减重压板 & 高频旁路", fontsize=10.5, fontweight="bold")
    ax4.set_ylim(0, max(max(v4_m), max(v4r2_m)) * 1.18)
    ax4.grid(True, axis="y", alpha=0.3)
    ax4.legend(fontsize=8.2)

    plt.tight_layout()
    out = os.path.join(OUT_VIEWS, "03_v4r2_orthographic_and_metrics.png")
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("Saved:", out)


def parse_dxf_2d(path: str):
    with open(path, "r", encoding="ascii") as f:
        raw = [l.strip() for l in f]
    in_e, i, cur_t, cur_d, ents = False, 0, None, {}, []
    while i + 1 < len(raw):
        c, v = raw[i], raw[i + 1]
        i += 2
        if c == "2" and v == "ENTITIES":
            in_e = True
            continue
        if not in_e:
            continue
        if c == "0":
            if cur_t:
                ents.append((cur_t, cur_d))
            if v == "ENDSEC":
                break
            cur_t, cur_d = v, {}
        else:
            cur_d[c] = v
    segs, circs = [], []
    for t, d in ents:
        if t == "LINE":
            segs.append(((float(d["10"]), float(d["20"])), (float(d["11"]), float(d["21"]))))
        elif t == "ARC":
            cx, cy, r = float(d["10"]), float(d["20"]), float(d["40"])
            a0, a1 = float(d["50"]), float(d["51"])
            th = np.linspace(math.radians(a0), math.radians(a1), 24)
            pts = np.column_stack([cx + r * np.cos(th), cy + r * np.sin(th)])
            for k in range(len(pts) - 1):
                segs.append((tuple(pts[k]), tuple(pts[k + 1])))
        elif t == "CIRCLE":
            circs.append((float(d["10"]), float(d["20"]), float(d["40"])))
    return segs, circs


def render_04_vendor_layout():
    fig = plt.figure(figsize=(16.5, 10.5), dpi=200)
    fig.patch.set_facecolor("white")

    ax_dxf = fig.add_subplot(1, 2, 1)
    dxf_list = [
        (DIR_BLADES, "S01_blade_X_routeA_SUS301EH_0p15mm_qty2.dxf", "S01 | 蚀刻/慢走丝 SUS301-EH t=0.15mm b=12.55 ×2"),
        (DIR_BLADES, "S02_blade_Y_routeA_SUS301EH_0p50mm_qty2.dxf", "S02 | 首件复用 Y向 SUS301-EH t=0.50mm b=15.70 ×2"),
        (DIR_BLADES, "S03_blade_theta_routeA_SUS301EH_0p20mm_qty4.dxf", "S03 | 蚀刻/慢走丝 SUS301-EH t=0.20mm b=5.25 ×4"),
        (DIR_BLADES, "S04_blade_X_routeB_SUS301EH_0p15mm_qty2.dxf", "S04 | 首件路线B X向 SUS301-EH t=0.15mm b=18.30 ×2"),
        (DIR_BLADES, "S05_blade_Y_routeB_SUS301EH_0p30mm_qty2.dxf", "S05 | 路线B 软Y备用 SUS301-EH t=0.30mm b=14.10 ×2"),
        (DIR_BLADES, "S06_blade_theta_routeB_SUS301EH_0p15mm_qty4.dxf", "S06 | 首件路线B θ向 SUS301-EH t=0.15mm b=3.75 ×4"),
        (DIR_PLATES, "H01_clamp_plate_XY_6061T6_2p0mm_qty8.dxf", "H01 | 6061-T6 压板 t=2.00mm (1.20g) ×8"),
        (DIR_PLATES, "H02_clamp_plate_theta_6061T6_2p0mm_qty8.dxf", "H02 | 6061-T6 θ压板 t=2.00mm (0.39g) ×8"),
        (DIR_PLATES, "H03_lock_u_shim_304SS_2p0mm_qty4.dxf", "H03 | 304SS 锁止垫片 t=2.00mm ×4"),
    ]
    y_cursor = 0.0
    for ddir, fname, title in reversed(dxf_list):
        segs, circs = parse_dxf_2d(os.path.join(ddir, fname))
        yc = y_cursor + 18.0
        col = "#b87a00" if fname.startswith("S") else ("#1d4ed8" if "6061T6" in fname else "#b91c1c")
        for p0, p1 in segs:
            ax_dxf.plot([p0[0], p1[0]], [p0[1] + yc, p1[1] + yc], color=col, lw=1.6)
        th = np.linspace(0, 2 * np.pi, 40)
        for cx, cy, r in circs:
            ax_dxf.plot(cx + r * np.cos(th), cy + r * np.sin(th) + yc, color="#dc2626", lw=1.3)
        ax_dxf.text(-37.0, yc + 13.5, title, fontsize=7.4, fontweight="bold", color="#222", ha="left")
        y_cursor += 35.0
    ax_dxf.set_aspect("equal")
    ax_dxf.set_xlim(-42, 92)
    ax_dxf.set_ylim(0, y_cursor + 8)
    ax_dxf.set_title("A. 厂家D(蚀刻SUS301-EH) + 厂家E(6061-T6/304SS) 9份1:1 DXF", fontsize=10.5, fontweight="bold")
    ax_dxf.set_xlabel("X (mm)")
    ax_dxf.set_ylabel("排版偏移 Y (mm)")
    ax_dxf.grid(True, ls=":", alpha=0.4)

    # B. 右侧展示 8 个 3D 打印零件 (MJF 5个 + SLA 3个) + 工艺说明
    with open(os.path.join(BASE_DIR, "model_report.json"), "r", encoding="utf-8") as f:
        rep = json.load(f)
    gs = fig.add_gridspec(3, 3, left=0.52, right=0.99, top=0.90, bottom=0.06, wspace=0.18, hspace=0.40)
    fig.text(0.755, 0.95, "B. 厂家B (MJF PA12 ×5) 与 厂家C (SLA 韧性树脂 ×3) Z=0 零件一览",
             ha="center", fontsize=10.5, fontweight="bold")

    items_3d = [
        (DIR_MJF, "P02_flexure_mid_bridge", PALETTE["p02_mid"], "MJF PA12"),
        (DIR_MJF, "P03_flexure_floating_stage", PALETTE["p03_float"], "MJF PA12"),
        (DIR_MJF, "P04A_theta_hinge_rotor", PALETTE["p04a_rotor"], "MJF PA12"),
        (DIR_MJF, "P04B_swivel_chalk_holder", PALETTE["p04b_holder"], "MJF PA12"),
        (DIR_MJF, "P08_blackboard_corner_clamp", PALETTE["p08_clamps"], "MJF PA12"),
        (DIR_SLA, "P04C_collet_taper_8to11mm", PALETTE["p04c_collet"], "SLA 韧性树脂"),
        (DIR_SLA, "P04D_collet_cyl_7mm", PALETTE["p04c_collet"], "SLA 韧性树脂"),
        (DIR_SLA, "P04E_collet_cyl_10mm", PALETTE["p04c_collet"], "SLA 韧性树脂"),
    ]
    for idx, (sdir, stem, col, tag) in enumerate(items_3d):
        r, c = divmod(idx, 3)
        ax_sub = fig.add_subplot(gs[r, c], projection="3d")
        add_mesh(ax_sub, os.path.join(sdir, f"{stem}.stl"), col, alpha=0.96, from_viz=False)
        meta = rep["parts_metrics"][stem]
        bx, by, bz = meta["bbox_mm"]
        rm = max(bx, by, bz) * 0.62
        ax_sub.set_xlim(-rm, rm)
        ax_sub.set_ylim(-rm, rm)
        ax_sub.set_zlim(0, max(2.0 * rm, bz * 1.1))
        ax_sub.set_box_aspect([1, 1, 1])
        ax_sub.view_init(elev=25, azim=-50)
        ax_sub.set_xticks([]); ax_sub.set_yticks([]); ax_sub.set_zticks([])
        code = stem.split("_")[0]
        ax_sub.set_title(f"{code} [{tag}]\n{bx:.0f}×{by:.0f}×{bz:.1f}mm | {meta['est_mass_g']}g", fontsize=7.8, pad=2)

    # 第9格放 CNC 5件汇总卡片
    ax_card = fig.add_subplot(gs[2, 2])
    ax_card.axis("off")
    cnc_lines = ["[01] 厂家A CNC 6061-T6 (STEP发厂):"]
    for stem in sorted(rep["parts_metrics"].keys()):
        if stem.startswith(("P00", "P01", "P09", "P10")):
            m = rep["parts_metrics"][stem]
            cnc_lines.append(f"• {stem.split('_')[0]}: {m['bbox_mm'][0]:.0f}×{m['bbox_mm'][1]:.0f}×{m['bbox_mm'][2]:.1f}mm ({m['est_mass_g']}g)")
    ax_card.text(0.05, 0.92, "\n".join(cnc_lines), va="top", ha="left", fontsize=7.8,
                 bbox=dict(boxstyle="round,pad=0.4", fc="#eff6ff", ec="#3b82f6"))

    out = os.path.join(OUT_VIEWS, "04_v4r2_vendor_packages_layout.png")
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("Saved:", out)


if __name__ == "__main__":
    render_01_overview()
    render_02_dfm_fixes()
    render_03_orthographic_and_metrics()
    render_04_vendor_layout()
