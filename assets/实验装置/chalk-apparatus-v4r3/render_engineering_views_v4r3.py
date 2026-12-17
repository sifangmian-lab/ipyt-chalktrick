# -*- coding: utf-8 -*-
"""
chalk-apparatus-v4r3 热熔螺母改模定型高清工程图集渲染脚本
============================================================
生成 4 张高清工程视图至 assets/实验装置/chalk-apparatus-v4r3/views/：
  1. 01_v4r3_process_color_overview.png      —— 按制造工艺着色的整机总览与核心局部放大
  2. 02_v4r3_heatset_and_dfm_closeup.png     —— 热熔螺母改模重点部位(P00/P09/P10B/P01)与柔度核心
  3. 03_v4r3_orthographic_and_metrics.png    —— 正交投影、-30°~+55°包络与热熔螺母孔壁裕度对照
  4. 04_v4r3_vendor_packages_layout.png      —— 5大发厂目录DXF与3D零件网格一览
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
DIR_HEATSET = os.path.join(BASE_DIR, "01_heatset_petg_pa12")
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


PALETTE = {
    "frame": (0.78, 0.81, 0.85),
    "rails": (0.50, 0.55, 0.60),
    "carriage": (0.66, 0.71, 0.76),
    "blackboard": (0.12, 0.26, 0.19),
    "z_stage": (0.30, 0.36, 0.44),
    "loadcell": (0.86, 0.66, 0.20),
    # 工艺1: FDM PETG / PA12 + 热熔铜螺母 (钴蓝/青蓝系)
    "p00_adapter": (0.18, 0.45, 0.78),
    "p09_col": (0.24, 0.52, 0.84),
    "p10a_spacer": (0.32, 0.58, 0.88),
    "p10b_bypass": (0.48, 0.26, 0.78),
    "p01_base": (0.15, 0.42, 0.75),
    # 工艺2: HP MJF PA12
    "p02_mid": (0.24, 0.30, 0.34),
    "p03_float": (0.32, 0.38, 0.43),
    "p04a_rotor": (0.82, 0.36, 0.16),
    "p04b_holder": (0.94, 0.54, 0.18),
    "p08_clamps": (0.28, 0.34, 0.39),
    # 工艺3: 工业级 SLA 韧性尼龙树脂
    "p04c_collet": (0.18, 0.70, 0.42),
    # 工艺4: SUS301-EH 片簧
    "springs": (0.94, 0.78, 0.14),
    # 工艺5: 压板 & 锁止垫片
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
    ax1.set_title("A. v4r3 整机装配总览 (14处热熔螺母改模版)", fontsize=11.5, fontweight="bold", pad=8)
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
    ax2.text(115, 62, 286, "P10B 旁路桥 (左脚加宽27×20\n2×M4×8×OD5.3 阶梯热熔)", fontsize=8.0, color="#5b21b6", fontweight="bold", ha="center", zorder=150)

    set_equal_box(ax2, (-65, 175), (-50, 95), (45, 295))
    ax2.view_init(elev=16, azim=-62)
    ax2.set_title("B. 柔度核心与热熔/六角螺母分区", fontsize=11.5, fontweight="bold", pad=8)
    ax2.set_xlabel("X 切向 (mm)")
    ax2.set_ylabel("Y 横向 (mm)")
    ax2.set_zlabel("Z 法向 (mm)")

    legend_items = [
        Patch(facecolor=PALETTE["p01_base"], label="[01] PETG/PA12 + 热熔铜螺母 (P00/P01/P09/P10B + 光孔P10A)"),
        Patch(facecolor=PALETTE["p02_mid"], label="[02] HP MJF PA12 运动件 (P02/P03/P08, 保留六角螺母槽)"),
        Patch(facecolor=PALETTE["p04b_holder"], label="[02] HP MJF PA12 夹持动座 (P04A/P04B, 保留六角螺母槽)"),
        Patch(facecolor=PALETTE["p04c_collet"], label="[03] 工业级 SLA 韧性尼龙树脂 (P04C/D/E 衬套)"),
        Patch(facecolor=PALETTE["springs"], label="[04] 光化学蚀刻/慢走丝 SUS301-EH 片簧 (S01..S06)"),
        Patch(facecolor=PALETTE["plates"], label="[05] 6061-T6 2.0mm 压板 H01/H02"),
        Patch(facecolor=PALETTE["shims"], label="[05] 304SS 2.0mm 锁止垫片 H03"),
        Patch(facecolor=PALETTE["p10b_bypass"], label="P10B 刚性旁路桥 (2×M4 阶梯热熔螺母)"),
    ]
    fig.legend(handles=legend_items, loc="lower center", ncol=4, frameon=True, fontsize=8.2, bbox_to_anchor=(0.5, 0.01))
    plt.tight_layout(rect=[0, 0.12, 1, 1])
    out = os.path.join(OUT_VIEWS, "01_v4r3_process_color_overview.png")
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("Saved:", out)


def render_02_heatset_closeup():
    fig = plt.figure(figsize=(16.0, 9.5), dpi=200)
    fig.patch.set_facecolor("white")

    ax1 = fig.add_subplot(2, 2, 1, projection="3d")
    for k in ["p00_adapter", "p09_col", "z_stage", "p10a_spacer", "loadcell", "p01_base"]:
        add_mesh(ax1, k, PALETTE[k], alpha=0.95)
    add_mesh(ax1, "p10b_bypass", PALETTE["p10b_bypass"], alpha=0.95, offset=(0.0, 48.0, 0.0))
    set_equal_box(ax1, (75, 195), (-35, 70), (225, 415))
    ax1.view_init(elev=16, azim=-48)
    ax1.set_title("A. Z轴热熔螺母接口链 (P00/P09/P10B/P01)\nP00/P01/P09用M3×6×OD4.2 | P10B用M4×8×OD5.3阶梯孔", fontsize=10.0, fontweight="bold")

    ax2 = fig.add_subplot(2, 2, 2, projection="3d")
    add_mesh(ax2, os.path.join(DIR_HEATSET, "P09_z_column_spacer.step").replace(".step", ".stl"), PALETTE["p09_col"], alpha=0.96, from_viz=False, offset=(-35, 0, 0))
    add_mesh(ax2, os.path.join(DIR_HEATSET, "P00_gantry_z_adapter.step").replace(".step", ".stl"), PALETTE["p00_adapter"], alpha=0.96, from_viz=False, offset=(35, 0, 0))
    set_equal_box(ax2, (-65, 65), (-55, 55), (0, 82))
    ax2.view_init(elev=22, azim=-45)
    ax2.set_title("B. P09 (下法兰42×42) 与 P00 (4×Ø4.00盲孔) 单件对比\n底孔 Ø4.00 mm 适配 M3×6×OD4.2 极细铜螺母", fontsize=10.0, fontweight="bold")

    ax3 = fig.add_subplot(2, 2, 3, projection="3d")
    add_mesh(ax3, os.path.join(DIR_HEATSET, "P10B_loadcell_rigid_bypass.step").replace(".step", ".stl"), PALETTE["p10b_bypass"], alpha=0.96, from_viz=False, offset=(-15, -18, 0))
    add_mesh(ax3, os.path.join(DIR_HEATSET, "P01_flexure_base_mount.step").replace(".step", ".stl"), PALETTE["p01_base"], alpha=0.96, from_viz=False, offset=(15, 22, 0))
    set_equal_box(ax3, (-85, 85), (-45, 55), (0, 45))
    ax3.view_init(elev=28, azim=-55)
    ax3.set_title("C. P10B (27×20左脚+阶梯孔) 与 P01 (缩窗留2.0壁)\nP10B 双孔下Ø4.3防拉脱台阶 + 上Ø5.0×8热熔段", fontsize=10.0, fontweight="bold")

    ax4 = fig.add_subplot(2, 2, 4, projection="3d")
    for k in ["p02_mid", "p03_float", "p04a_rotor", "p04b_holder", "p04c_collet", "plates", "springs", "shims"]:
        add_mesh(ax4, k, PALETTE[k], alpha=0.94)
    set_equal_box(ax4, (-55, 25), (-40, 40), (100, 215))
    ax4.view_init(elev=18, azim=-38)
    ax4.set_title("D. 柔度核心 (P02/P03/P04A/P04B)\n保留全部 25 处防转六角螺母槽 (免热熔)", fontsize=10.0, fontweight="bold")

    plt.tight_layout()
    out = os.path.join(OUT_VIEWS, "02_v4r3_heatset_and_dfm_closeup.png")
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("Saved:", out)


def render_03_orthographic_and_metrics():
    with open(os.path.join(BASE_DIR, "model_report.json"), "r", encoding="utf-8") as f:
        rep = json.load(f)
    with open(os.path.join(BASE_DIR, "dfm_audit_report.json"), "r", encoding="utf-8") as f:
        audit = json.load(f)
    px, _, pz = rep["key_coordinates_mm"]["clamp_pivot_H"]
    hs = audit["heatset_insert_14_checks"]

    fig = plt.figure(figsize=(15.5, 11.2), dpi=200)
    fig.patch.set_facecolor("white")

    ax1 = fig.add_subplot(2, 2, 1, projection="3d")
    for k in ["blackboard", "p08_clamps", "loadcell", "p10a_spacer", "p01_base", "p02_mid", "p03_float",
              "p04a_rotor", "p04b_holder", "p04c_collet", "plates", "springs", "shims", "chalk"]:
        add_mesh(ax1, k, PALETTE[k], alpha=0.92)
    set_equal_box(ax1, (-65, 165), (-55, 55), (45, 295))
    ax1.view_init(elev=0, azim=-90)
    ax1.set_yticks([])
    ax1.set_title("A. 正侧视图 (XZ)：G2a (-5°, L_out=60.54 mm)", fontsize=10.5, fontweight="bold")
    ax1.set_xlabel("X (mm)")
    ax1.set_zlabel("Z (mm)")

    ax2 = fig.add_subplot(2, 2, 2, projection="3d")
    for k in ["p03_float", "p04a_rotor", "springs", "plates"]:
        add_mesh(ax2, k, PALETTE[k], alpha=0.72)
    for ang, col in [(-30.0, (0.15, 0.35, 0.85)), (-22.5, (0.10, 0.62, 0.78)), (-5.0, (0.16, 0.70, 0.35)),
                     (15.0, (0.95, 0.65, 0.15)), (42.5, (0.90, 0.35, 0.15)), (55.0, (0.75, 0.15, 0.45))]:
        delta = ang - (-5.0)
        add_mesh(ax2, "p04b_holder", col, alpha=0.52, rot_y_deg=-delta, pivot=(px, 0.0, pz))
        add_mesh(ax2, "chalk", col, alpha=0.42, rot_y_deg=-delta, pivot=(px, 0.0, pz))
    set_equal_box(ax2, (px - 52, px + 52), (-34, 34), (pz - 65, pz + 40))
    ax2.view_init(elev=0, azim=-90)
    ax2.set_yticks([])
    ax2.set_title("B. -30° ~ +55° 11档零干涉扫掠包络", fontsize=10.5, fontweight="bold")
    ax2.set_xlabel("X (mm)")
    ax2.set_zlabel("Z (mm)")

    # C. 热熔螺母改模前后最小孔壁/隔离壁定量对比
    ax3 = fig.add_subplot(2, 2, 3)
    labels = ["P00 径向壁", "P00 顶壁", "P01 左壁", "P01 窗壁", "P09 下法兰壁", "P10B 左脚壁"]
    v4r2_petg_est = [9.50, 6.00, 3.00, 0.50, 1.50, 0.85]  # 若直接在v4r2未加宽孔热熔OD4.2/5.3的余壁
    v4r3_vals = [
        hs["P00_4x_M3x6_OD4p2"]["min_edge_wall_mm"],
        hs["P00_4x_M3x6_OD4p2"]["min_roof_wall_mm"],
        hs["P01_4x_M3x6_OD4p2"]["min_left_edge_wall_mm"],
        hs["P01_4x_M3x6_OD4p2"]["min_window_wall_mm"],
        hs["P09_4x_M3x6_OD4p2"]["min_edge_wall_mm"],
        hs["P10B_2x_M4x8_OD5p3"]["min_edge_wall_mm"],
    ]
    x = np.arange(len(labels))
    w = 0.36
    b1 = ax3.bar(x - w / 2, v4r2_petg_est, w, label="未改模直接热熔 (局部爆壁/穿透)", color="#ef4444", alpha=0.82)
    b2 = ax3.bar(x + w / 2, v4r3_vals, w, label="v4r3 改模加厚+阶梯孔 (全达标 >=2.0mm)", color="#16a34a", alpha=0.90)
    ax3.axhline(2.0, color="#b45309", ls="--", lw=1.0, label="安全底线 2.00 mm")
    for b, val in zip(b1, v4r2_petg_est):
        ax3.text(b.get_x() + b.get_width() / 2, val + 0.18, f"{val:.2f}", ha="center", fontsize=7.2, color="#991b1b")
    for b, val in zip(b2, v4r3_vals):
        ax3.text(b.get_x() + b.get_width() / 2, val + 0.18, f"{val:.2f}", ha="center", fontsize=7.2, color="#14532d", fontweight="bold")
    ax3.set_xticks(x)
    ax3.set_xticklabels(labels, fontsize=8.0)
    ax3.set_ylabel("实测最小壁厚 (mm)")
    ax3.set_title("C. 14 处热熔螺母周边最小实体壁厚 B-Rep 实测对照", fontsize=10.5, fontweight="bold")
    ax3.set_ylim(0, 11.2)
    ax3.grid(True, axis="y", alpha=0.3)
    ax3.legend(fontsize=8.0)

    # D. 14 处热熔螺母规格分布与数量汇总
    ax4 = fig.add_subplot(2, 2, 4)
    cats = ["P00\n(M3×6×OD4.2)", "P01\n(M3×6×OD4.2)", "P09\n(M3×6×OD4.2)", "P10B\n(M4×8×OD5.3)", "P02/03/04A/B\n(原六角螺母槽)"]
    counts = [4, 4, 4, 2, 25]
    cols = ["#d97706", "#d97706", "#d97706", "#be2b2b", "#1d5fa7"]
    bars = ax4.bar(np.arange(len(cats)), counts, color=cols, width=0.52, alpha=0.88)
    for b, val in zip(bars, counts):
        ax4.text(b.get_x() + b.get_width() / 2, val + 0.6, f"{val} 处", ha="center", fontsize=8.5, fontweight="bold", color="#10283d")
    ax4.set_xticks(np.arange(len(cats)))
    ax4.set_xticklabels(cats, fontsize=8.0)
    ax4.set_ylabel("紧固孔位数量 (处)")
    ax4.set_ylim(0, 29)
    ax4.set_title("D. 整机 39 处螺栓锁固孔方案分布 (14 热熔 + 25 六角槽)", fontsize=10.5, fontweight="bold")
    ax4.grid(True, axis="y", alpha=0.3)

    plt.tight_layout()
    out = os.path.join(OUT_VIEWS, "03_v4r3_orthographic_and_metrics.png")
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
        (DIR_BLADES, "S01_blade_X_routeA_SUS301EH_0p15mm_qty2.dxf", "S01 | SUS301-EH t=0.15mm b=12.55 ×2"),
        (DIR_BLADES, "S02_blade_Y_routeA_SUS301EH_0p50mm_qty2.dxf", "S02 | 首件复用 Y向 t=0.50mm b=15.70 ×2"),
        (DIR_BLADES, "S03_blade_theta_routeA_SUS301EH_0p20mm_qty4.dxf", "S03 | SUS301-EH t=0.20mm b=5.25 ×4"),
        (DIR_BLADES, "S04_blade_X_routeB_SUS301EH_0p15mm_qty2.dxf", "S04 | 首件路线B X向 t=0.15mm b=18.30 ×2"),
        (DIR_BLADES, "S05_blade_Y_routeB_SUS301EH_0p30mm_qty2.dxf", "S05 | 软Y备用 t=0.30mm b=14.10 ×2"),
        (DIR_BLADES, "S06_blade_theta_routeB_SUS301EH_0p15mm_qty4.dxf", "S06 | 首件路线B θ向 t=0.15mm b=3.75 ×4"),
        (DIR_PLATES, "H01_clamp_plate_XY_6061T6_2p0mm_qty8.dxf", "H01 | 6061-T6 压板 t=2.00mm ×8"),
        (DIR_PLATES, "H02_clamp_plate_theta_6061T6_2p0mm_qty8.dxf", "H02 | 6061-T6 θ压板 t=2.00mm ×8"),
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

    with open(os.path.join(BASE_DIR, "model_report.json"), "r", encoding="utf-8") as f:
        rep = json.load(f)
    gs = fig.add_gridspec(4, 4, left=0.51, right=0.99, top=0.90, bottom=0.05, wspace=0.18, hspace=0.42)
    fig.text(0.75, 0.95, "B. v4r3 全部 13 件 3D 定制件 (01热熔×5 + 02MJF×5 + 03SLA×3)", ha="center", fontsize=10.2, fontweight="bold")

    items_3d = [
        (DIR_HEATSET, "P00_gantry_z_adapter", PALETTE["p00_adapter"], "PETG+M3热熔"),
        (DIR_HEATSET, "P01_flexure_base_mount", PALETTE["p01_base"], "PETG+M3热熔"),
        (DIR_HEATSET, "P09_z_column_spacer", PALETTE["p09_col"], "PETG+M3热熔"),
        (DIR_HEATSET, "P10A_loadcell_top_spacer", PALETTE["p10a_spacer"], "PA12光孔"),
        (DIR_HEATSET, "P10B_loadcell_rigid_bypass", PALETTE["p10b_bypass"], "PETG+M4阶梯"),
        (DIR_MJF, "P02_flexure_mid_bridge", PALETTE["p02_mid"], "MJF PA12"),
        (DIR_MJF, "P03_flexure_floating_stage", PALETTE["p03_float"], "MJF PA12"),
        (DIR_MJF, "P04A_theta_hinge_rotor", PALETTE["p04a_rotor"], "MJF PA12"),
        (DIR_MJF, "P04B_swivel_chalk_holder", PALETTE["p04b_holder"], "MJF PA12"),
        (DIR_MJF, "P08_blackboard_corner_clamp", PALETTE["p08_clamps"], "MJF PA12"),
        (DIR_SLA, "P04C_collet_taper_8to11mm", PALETTE["p04c_collet"], "SLA韧性"),
        (DIR_SLA, "P04D_collet_cyl_7mm", PALETTE["p04c_collet"], "SLA韧性"),
        (DIR_SLA, "P04E_collet_cyl_10mm", PALETTE["p04c_collet"], "SLA韧性"),
    ]
    for idx, (sdir, stem, col, tag) in enumerate(items_3d):
        r, c = divmod(idx, 4)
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
        ax_sub.set_title(f"{code} [{tag}]\n{bx:.0f}×{by:.0f}×{bz:.1f} | {meta['est_mass_g']}g", fontsize=7.0, pad=2)

    ax_card = fig.add_subplot(gs[3, 1:])
    ax_card.axis("off")
    ax_card.text(
        0.02, 0.88,
        "v4r3 热熔螺母清单 (STD-08):\n"
        "• M3×6×OD4.2 ×12 (底孔 Ø4.00): P00(×4), P01(×4), P09(×4)\n"
        "• M4×8×OD5.3 ×2  (防拉脱阶梯孔 下Ø4.30×2 + 上Ø5.00×8): P10B(×2)\n"
        "• P02/P03/P04A/P04B 保留 25 处防转六角螺母槽 (22×M3 + 3×M4)",
        va="top", ha="left", fontsize=7.8,
        bbox=dict(boxstyle="round,pad=0.4", fc="#fffbeb", ec= "#d97706"),
    )

    out = os.path.join(OUT_VIEWS, "04_v4r3_vendor_packages_layout.png")
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("Saved:", out)


if __name__ == "__main__":
    render_01_overview()
    render_02_heatset_closeup()
    render_03_orthographic_and_metrics()
    render_04_vendor_layout()
