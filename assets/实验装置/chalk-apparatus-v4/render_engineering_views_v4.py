# -*- coding: utf-8 -*-
"""
chalk-apparatus-v4 高清工程图集渲染脚本
======================================
生成 4 张高清工程视图至 views/：
  1. 01_v4_assembly_and_flexure_closeup.png   —— 首件(路线B+S02+G2a@-5°)整机总览 + 轻量化柔度核 & P10B 刚性旁路桥
  2. 02_v4_exploded_assembly_diagram.png      —— Z轴全链路爆炸装配图 (P00–P10B / S02-S04-S06 / H01-H03)
  3. 03_v4_orthographic_dimensioned_sheet.png —— 正交视图 + (-30°~+55°)扫掠包络 + v3 vs v4 减重/共振对照
  4. 04_v4_laser_dxf_and_3d_parts_layout.png  —— 9 份 1:1 激光 DXF 图样 + 13 个主 3D 打印零件网格一览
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
PARTS_STL = os.path.join(BASE_DIR, "manufacturing_3d_parts")
DXF_DIR = os.path.join(BASE_DIR, "manufacturing_laser_dxf")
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
    verts, norms = [], []
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        cur_n, cur_v = [0.0, 0.0, 1.0], []
        for line in f:
            s = line.strip().split()
            if not s:
                continue
            if s[0] == "facet" and len(s) >= 5:
                cur_n = [float(s[2]), float(s[3]), float(s[4])]
                cur_v = []
            elif s[0] == "vertex" and len(s) >= 4:
                cur_v.append([float(s[1]), float(s[2]), float(s[3])])
            elif s[0] == "endfacet" and len(cur_v) == 3:
                verts.append(cur_v)
                norms.append(cur_n)
    return np.array(verts), np.array(norms)


def shade_colors(base_rgb, normals, light_dir=(0.45, -0.55, 0.70)):
    ld = np.array(light_dir, dtype=np.float64)
    ld /= np.linalg.norm(ld)
    n_norm = np.linalg.norm(normals, axis=1, keepdims=True)
    n_unit = np.divide(normals, np.maximum(n_norm, 1e-9))
    diff = np.abs(n_unit @ ld)
    intensity = 0.42 + 0.58 * diff
    return np.clip(np.array(base_rgb)[None, :] * intensity[:, None], 0.0, 1.0)


def add_mesh(ax, path_or_key: str, rgb, alpha=1.0, offset=(0.0, 0.0, 0.0), from_viz=True, rot_y_deg=0.0, pivot=(0.0, 0.0, 0.0)):
    path = os.path.join(VIZ_STL, f"{path_or_key}.stl") if from_viz else path_or_key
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
    "frame": (0.76, 0.79, 0.83),
    "rails": (0.45, 0.50, 0.56),
    "carriage": (0.62, 0.68, 0.74),
    "blackboard": (0.12, 0.25, 0.19),
    "p08_clamps": (0.30, 0.45, 0.65),
    "p00_adapter": (0.35, 0.42, 0.52),
    "p09_col": (0.44, 0.52, 0.64),
    "z_stage": (0.28, 0.34, 0.42),
    "p10a_spacer": (0.58, 0.48, 0.72),
    "loadcell": (0.86, 0.66, 0.20),
    "p10b_bypass": (0.60, 0.24, 0.72),
    "p01_base": (0.20, 0.46, 0.76),
    "p02_mid": (0.16, 0.62, 0.56),
    "p03_float": (0.34, 0.56, 0.84),
    "p04a_rotor": (0.82, 0.36, 0.16),
    "p04b_holder": (0.95, 0.56, 0.20),
    "p04c_collet": (0.28, 0.72, 0.38),
    "plates": (0.56, 0.60, 0.64),
    "springs": (0.94, 0.80, 0.14),
    "shims": (0.86, 0.18, 0.22),
    "chalk": (0.96, 0.96, 0.93),
}


def render_01_overview():
    fig = plt.figure(figsize=(16.0, 7.6), dpi=200)
    fig.patch.set_facecolor("white")

    ax1 = fig.add_subplot(1, 2, 1, projection="3d")
    for k, col in PALETTE.items():
        if k == "p10b_bypass":
            continue
        add_mesh(ax1, k, col, alpha=0.95 if k != "frame" else 0.72)
    set_equal_box(ax1, (-310, 310), (-140, 140), (0, 440))
    ax1.view_init(elev=20, azim=-52)
    ax1.set_title("A. v4 首件整机装配总览 (路线B+S02+G2a圆锥 @ -5°)", fontsize=11.5, fontweight="bold", pad=8)
    ax1.set_xlabel("X 切向/导轨 (mm)")
    ax1.set_ylabel("Y 横向 (mm)")
    ax1.set_zlabel("Z 法向 (mm)")

    ax2 = fig.add_subplot(1, 2, 2, projection="3d")
    core = [
        "blackboard", "loadcell", "p10a_spacer", "p01_base", "p02_mid", "p03_float",
        "p04a_rotor", "p04b_holder", "p04c_collet", "plates", "springs", "shims", "chalk"
    ]
    for k in core:
        add_mesh(ax2, k, PALETTE[k], alpha=0.96)
    # 旁边单独并列显示可2分钟互换的 P10B 刚性旁路桥
    add_mesh(ax2, "p10b_bypass", PALETTE["p10b_bypass"], alpha=0.95, offset=(0.0, 62.0, 0.0))
    ax2.text(115, 62, 286, "P10B 刚性旁路桥\n(档位2换装避85.2Hz共振)", fontsize=8.0, color="#6d1b7b", fontweight="bold", ha="center", zorder=150)

    set_equal_box(ax2, (-65, 175), (-50, 95), (45, 295))
    ax2.view_init(elev=16, azim=-62)
    ax2.set_title("B. 轻量化柔度核、±8.5°限位、G2a锥衬套与 P10B 旁路对照", fontsize=11.5, fontweight="bold", pad=8)
    ax2.set_xlabel("X 切向 (mm)")
    ax2.set_ylabel("Y 横向 (mm)")
    ax2.set_zlabel("Z 法向 (mm)")

    legend_items = [
        Patch(facecolor=PALETTE["p09_col"], label="P09 Z轴刚性接柱 (补全连接)"),
        Patch(facecolor=PALETTE["loadcell"], label="10 N 平行梁 + P10A 垫高块"),
        Patch(facecolor=PALETTE["p10b_bypass"], label="P10B 等高刚性旁路桥 (档位2)"),
        Patch(facecolor=PALETTE["p01_base"], label="P01 基座 (完整4×LZ40孔)"),
        Patch(facecolor=PALETTE["p02_mid"], label="P02 掏空减重过渡块 (29.5g)"),
        Patch(facecolor=PALETTE["p03_float"], label="P03 浮动台 (含±8.5°限位柱)"),
        Patch(facecolor=PALETTE["p04a_rotor"], label="P04A 动座 (7.07g+刻线槽)"),
        Patch(facecolor=PALETTE["p04b_holder"], label="P04B 双颊中空夹体 (-30°~+55°)"),
        Patch(facecolor=PALETTE["p04c_collet"], label="P04C G2a内锥衬套 (含限深挡肩)"),
        Patch(facecolor=PALETTE["springs"], label="首件片簧 S04+S02+S06"),
        Patch(facecolor=PALETTE["shims"], label="H03 2.00mm垫片 (2.10mm防卡槽)"),
        Patch(facecolor=PALETTE["chalk"], edgecolor="#888", label="实测G2a圆锥粉笔 (L_out=60.54, -5°)"),
    ]
    fig.legend(handles=legend_items, loc="lower center", ncol=4, frameon=True, fontsize=8.3, bbox_to_anchor=(0.5, 0.01))
    plt.tight_layout(rect=[0, 0.13, 1, 1])
    out = os.path.join(OUT_VIEWS, "01_v4_assembly_and_flexure_closeup.png")
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("Saved:", out)


def render_02_exploded():
    fig = plt.figure(figsize=(16.0, 9.2), dpi=200)
    fig.patch.set_facecolor("white")
    ax = fig.add_subplot(1, 1, 1, projection="3d")

    offsets = {
        "p00_adapter": (55.0, 0.0, 125.0),
        "p09_col": (55.0, 0.0, 88.0),
        "z_stage": (55.0, 0.0, 62.0),
        "p10a_spacer": (55.0, 0.0, 42.0),
        "loadcell": (55.0, 0.0, 34.0),
        "p10b_bypass": (55.0, 75.0, 34.0),
        "p01_base": (55.0, 0.0, -4.0),
        "p02_mid": (0.0, 0.0, -34.0),
        "p03_float": (0.0, 0.0, -82.0),
        "p04a_rotor": (0.0, 0.0, -126.0),
        "p04b_holder": (-24.0, 0.0, -162.0),
        "p04c_collet": (-46.0, 0.0, -190.0),
        "chalk": (-70.0, 0.0, -218.0),
        "springs": (10.0, -56.0, -52.0),
        "plates": (14.0, -86.0, -52.0),
        "shims": (10.0, 66.0, -42.0),
    }
    centers = {}
    for k, off in offsets.items():
        v = add_mesh(ax, k, PALETTE[k], alpha=0.95, offset=off)
        if v is not None:
            centers[k] = v.reshape(-1, 3).mean(axis=0)

    label_targets = {
        "p00_adapter": ("P00 龙门—Z台转接座", (265, -20, 520)),
        "p09_col": ("P09 Z轴十字刚性接柱\n(76.5mm，全扳手可达)", (-160, 20, 465)),
        "z_stage": ("STD-03 LZ40微调台\n(±6.5mm行程)", (275, -15, 390)),
        "loadcell": ("STD-04 10N平行梁 + P10A\n(档位1稳滑，ADS1256≥200Hz)", (-180, -25, 345)),
        "p10b_bypass": ("P10B 等高刚性旁路桥\n(档位2换装，避85.2Hz共振)", (275, 110, 325)),
        "p01_base": ("P01 固定基座 (34.3g)\n(完整4×LZ40孔+2.10mm间隙)", (270, -35, 240)),
        "p02_mid": ("P02 轻量化过渡块 (29.5g)\n(减重42.1%，三处贯通窗)", (-205, 35, 225)),
        "shims": ("H03 (P07) 2.00mm垫片(×3)\n(配2.10mm防卡槽)", (270, 95, 165)),
        "springs": ("S04 / S02 / S06\n65Mn哑铃片簧 (首件配组)", (-210, -75, 130)),
        "plates": ("H01 / H02 1.50mm 304SS压板\n(厚度减至1.5mm减重25%)", (265, -95, 85)),
        "p03_float": ("P03 浮动载台 (18.8g)\n(含±8.5°机械硬限位柱)", (-215, 35, 45)),
        "p04a_rotor": ("P04A 交叉片簧动座 (7.1g)\n(2.6mm壁+外部0°刻度槽)", (265, 25, -5)),
        "p04b_holder": ("P04B 双颊中空夹体 (3.95g)\n(-30°~+55°扩槽+减重37%)", (-215, 25, -50)),
        "p04c_collet": ("P04C G2a内锥衬套 (0.92g)\n(尾部1.5mm挡肩+Ø6顶出孔)", (230, -20, -105)),
        "chalk": ("实测G2a圆锥粉笔\n(Ø8.19~10.85, L_out=60.54)", (-185, -35, -155)),
    }
    for k, (txt, tgt) in label_targets.items():
        c = centers[k]
        tx, ty, tz = tgt
        ax.plot([c[0], tx], [c[1], ty], [c[2], tz], color="#444", lw=0.95, ls="--", zorder=150)
        ax.text(tx, ty, tz, txt, fontsize=8.0, zorder=200,
                bbox=dict(boxstyle="round,pad=0.22", fc="#fffdf5", ec="#777", alpha=0.97),
                ha="center", va="center")

    set_equal_box(ax, (-235, 295), (-135, 145), (-165, 540))
    ax.view_init(elev=15, azim=-55)
    ax.set_title("v4 首件试制级全链路爆炸装配图 (含 P09/P10A/P10B 与轻量化模块)", fontsize=12.5, fontweight="bold", pad=10)
    ax.set_xlabel("X (mm)")
    ax.set_ylabel("Y (mm)")
    ax.set_zlabel("Z (mm)")
    plt.tight_layout()
    out = os.path.join(OUT_VIEWS, "02_v4_exploded_assembly_diagram.png")
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("Saved:", out)


def render_03_orthographic():
    with open(os.path.join(BASE_DIR, "model_report.json"), "r", encoding="utf-8") as f:
        rep = json.load(f)
    with open(os.path.join(BASE_DIR, "manufacturing_audit_report.json"), "r", encoding="utf-8") as f:
        audit = json.load(f)
    px, _, pz = rep["key_coordinates_mm"]["clamp_pivot_H"]
    gm = audit["generalized_mass_and_resonance"]
    vc = gm["v3_reference_comparison"]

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
    ax1.set_title("A. 正侧视图 (XZ)：路线B+S02+G2a (-5°, L_out=60.54 mm)", fontsize=10.5, fontweight="bold")
    ax1.set_xlabel("X (mm)")
    ax1.set_zlabel("Z (mm)")
    ax1.text(px + 60, -45, pz + 146, "Ly=50.0mm\n(S02: 6180 N/m)", fontsize=8.0, color="#143b6b", fontweight="bold", ha="center", zorder=100)
    ax1.text(px + 30, -45, pz + 62, "Lx=48.0mm\n(S04: 220 N/m)", fontsize=8.0, color="#0d594f", fontweight="bold", ha="left", zorder=100)
    ax1.text(px + 28, -45, pz - 42, "G2a θ0=-5.0°\nZ_board=52.0mm", fontsize=8.0, color="#7a2c0c", fontweight="bold", ha="left", zorder=100)

    # B. XY 俯视图
    ax2 = fig.add_subplot(2, 2, 2, projection="3d")
    for k in ["loadcell", "p10a_spacer", "p01_base", "p02_mid", "p03_float", "p04a_rotor", "p04b_holder", "plates", "springs", "shims"]:
        add_mesh(ax2, k, PALETTE[k], alpha=0.92)
    set_equal_box(ax2, (-65, 165), (-65, 65), (80, 295))
    ax2.view_init(elev=90, azim=-90)
    ax2.set_zticks([])
    ax2.set_title("B. 俯视图 (XY)：±19/±26mm跨骑、4×LZ40孔与2.10mm防卡间隙", fontsize=10.5, fontweight="bold")
    ax2.set_xlabel("X (mm)")
    ax2.set_ylabel("Y (mm)")

    # C. -30° ~ +55° 11档扫掠包络叠加
    ax3 = fig.add_subplot(2, 2, 3, projection="3d")
    for k in ["p03_float", "p04a_rotor", "springs", "plates"]:
        add_mesh(ax3, k, PALETTE[k], alpha=0.72)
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
        add_mesh(ax3, "p04b_holder", col, alpha=0.52, rot_y_deg=-delta, pivot=(px, 0.0, pz))
        add_mesh(ax3, "chalk", col, alpha=0.42, rot_y_deg=-delta, pivot=(px, 0.0, pz))
    set_equal_box(ax3, (px - 52, px + 52), (-34, 34), (pz - 65, pz + 40))
    ax3.view_init(elev=0, azim=-90)
    ax3.set_yticks([])
    ax3.set_title("C. -30° ~ +55° 11档零干涉包络 (覆盖路线B负倾角主力窗)", fontsize=10.5, fontweight="bold")
    ax3.set_xlabel("X (mm)")
    ax3.set_zlabel("Z (mm)")

    # D. v3 vs v4 轻量化与动力学指标定量对比
    ax4 = fig.add_subplot(2, 2, 4)
    labels = ["P02 过渡块\nPA12(g)", "P04 夹头组\nPA12(g)", "Y向全随动\n含SS/五金(g)", "G2a重力下沉\n×100(mm)", "悬吊共振fn\n×0.1(Hz)"]
    v3_vals = [vc["v3_P02_PA12_g"], vc["v3_P04_PA12_g"], vc["v3_stage_mass_y_with_SS_g"], gm["gravity_sag_with_G2a_mm"]["S05_1201Nm"] * 100.0, gm["suspended_resonance_hz"]["with_10N_parallel_beam_k50kNm"] * 0.1]
    v4_vals = [vc["v4_P02_PA12_g"], vc["v4_P04_PA12_g2a_g"], vc["v4_stage_mass_y_with_SS_g"], gm["gravity_sag_with_G2a_mm"]["S02_6180Nm"] * 100.0, gm["suspended_resonance_hz"]["with_P10B_bypass_PA12"] * 0.1]
    x = np.arange(len(labels))
    w = 0.36
    b1 = ax4.bar(x - w/2, v3_vals, w, label="v3 基线 (S05 / 10N平行梁)", color="#94a3b8")
    b2 = ax4.bar(x + w/2, v4_vals, w, label="v4 改进 (轻量化 / S02 / P10B)", color="#1d4ed8")
    for b, val in zip(b1, v3_vals):
        ax4.text(b.get_x() + b.get_width()/2, val + 2.0, f"{val:.1f}", ha="center", fontsize=7.5, color="#475569")
    for b, val in zip(b2, v4_vals):
        ax4.text(b.get_x() + b.get_width()/2, val + 2.0, f"{val:.1f}", ha="center", fontsize=7.5, color="#1e3a8a", fontweight="bold")
    ax4.set_xticks(x)
    ax4.set_xticklabels(labels, fontsize=8.2)
    ax4.set_ylabel("指标数值 (按图注比例)")
    ax4.set_title("D. v4 较 v3 减重、抑沉(S02)与避共振(P10B)定量对比", fontsize=10.5, fontweight="bold")
    ax4.set_ylim(0, max(max(v3_vals), max(v4_vals)) * 1.18)
    ax4.grid(True, axis="y", alpha=0.3)
    ax4.legend(fontsize=8.2)

    plt.tight_layout()
    out = os.path.join(OUT_VIEWS, "03_v4_orthographic_dimensioned_sheet.png")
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


def render_04_laser_and_3d_parts():
    fig = plt.figure(figsize=(16.5, 10.5), dpi=200)
    fig.patch.set_facecolor("white")

    ax_dxf = fig.add_subplot(1, 2, 1)
    dxf_list = [
        ("S01_blade_X_routeA_65Mn_0p15mm_qty2.dxf", "S01 | 路线A X向 65Mn t=0.15mm ×2"),
        ("S02_blade_Y_routeA_65Mn_0p50mm_qty2.dxf", "S02 | 首件复用 Y向 65Mn t=0.50mm ×2 (ky=6180)"),
        ("S03_blade_theta_routeA_65Mn_0p20mm_qty4.dxf", "S03 | 路线A θ向 65Mn t=0.20mm ×4"),
        ("S04_blade_X_routeB_65Mn_0p15mm_qty2.dxf", "S04 | 首件路线B X向 65Mn t=0.15mm ×2 (kx=220)"),
        ("S05_blade_Y_routeB_65Mn_0p30mm_qty2.dxf", "S05 | 路线B 软Y向备用 65Mn t=0.30mm ×2"),
        ("S06_blade_theta_routeB_65Mn_0p15mm_qty4.dxf", "S06 | 首件路线B θ向 65Mn t=0.15mm ×4 (kθ=0.056)"),
        ("H01_clamp_plate_XY_304SS_1p5mm_qty8.dxf", "H01 | X/Y 减重压板 304SS t=1.50mm ×8"),
        ("H02_clamp_plate_theta_304SS_1p5mm_qty8.dxf", "H02 | θ 减重压板 304SS t=1.50mm ×8"),
        ("H03_lock_u_shim_304SS_2p0mm_qty4.dxf", "H03 | 2.00mm U型锁止垫片 304SS t=2.00mm ×4"),
    ]
    y_cursor = 0.0
    for fname, title in reversed(dxf_list):
        segs, circs = parse_dxf_2d(os.path.join(DXF_DIR, fname))
        yc = y_cursor + 18.0
        col = "#b87a00" if fname.startswith("S") else "#2b5c8f"
        for p0, p1 in segs:
            ax_dxf.plot([p0[0], p1[0]], [p0[1] + yc, p1[1] + yc], color=col, lw=1.6)
        th = np.linspace(0, 2 * np.pi, 40)
        for cx, cy, r in circs:
            ax_dxf.plot(cx + r * np.cos(th), cy + r * np.sin(th) + yc, color="#c92a2a", lw=1.3)
        ax_dxf.text(-37.0, yc + 13.5, title, fontsize=7.6, fontweight="bold", color="#222", ha="left")
        y_cursor += 35.0
    ax_dxf.set_aspect("equal")
    ax_dxf.set_xlim(-42, 92)
    ax_dxf.set_ylim(0, y_cursor + 8)
    ax_dxf.set_title("A. 激光切割 1:1 DXF 全部 9 零件 (H01/H02 减薄至 1.50 mm)", fontsize=11, fontweight="bold")
    ax_dxf.set_xlabel("X (mm)")
    ax_dxf.set_ylabel("排版偏移 Y (mm)")
    ax_dxf.grid(True, ls=":", alpha=0.4)

    with open(os.path.join(BASE_DIR, "model_report.json"), "r", encoding="utf-8") as f:
        rep = json.load(f)
    p_items = sorted(rep["parts_3d_metrics"].items())
    gs = fig.add_gridspec(4, 4, left=0.52, right=0.99, top=0.92, bottom=0.05, wspace=0.14, hspace=0.36)
    fig.text(0.755, 0.96, "B. 13 个Z=0摆正主3D打印零件 (已隔离optional_3d_backup防误下单)",
             ha="center", fontsize=11, fontweight="bold")
    p_cols = [
        (0.35, 0.42, 0.52), (0.20, 0.46, 0.76), (0.16, 0.62, 0.56), (0.34, 0.56, 0.84),
        (0.82, 0.36, 0.16), (0.95, 0.56, 0.20), (0.28, 0.72, 0.38), (0.24, 0.64, 0.44),
        (0.22, 0.55, 0.50), (0.30, 0.45, 0.65), (0.44, 0.52, 0.64), (0.58, 0.48, 0.72),
        (0.60, 0.24, 0.72),
    ]
    for idx, (stem, meta) in enumerate(p_items):
        r, c = divmod(idx, 4)
        ax_sub = fig.add_subplot(gs[r, c], projection="3d")
        stl_p = os.path.join(PARTS_STL, f"{stem}.stl")
        add_mesh(ax_sub, stl_p, p_cols[idx % len(p_cols)], alpha=0.96, from_viz=False)
        bx, by, bz = meta["bbox_mm"]
        rm = max(bx, by, bz) * 0.62
        ax_sub.set_xlim(-rm, rm)
        ax_sub.set_ylim(-rm, rm)
        ax_sub.set_zlim(0, max(2.0 * rm, bz * 1.1))
        ax_sub.set_box_aspect([1, 1, 1])
        ax_sub.view_init(elev=25, azim=-50)
        ax_sub.set_xticks([]); ax_sub.set_yticks([]); ax_sub.set_zticks([])
        code = stem.split("_")[0]
        short_name = "_".join(stem.split("_")[1:3])
        ax_sub.set_title(f"{code} ({short_name})\n{bx:.0f}×{by:.0f}×{bz:.1f}mm | {meta['est_mass_pa12_g']}g",
                         fontsize=7.2, pad=2)

    out = os.path.join(OUT_VIEWS, "04_v4_laser_dxf_and_3d_parts_layout.png")
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("Saved:", out)


if __name__ == "__main__":
    render_01_overview()
    render_02_exploded()
    render_03_orthographic()
    render_04_laser_and_3d_parts()
