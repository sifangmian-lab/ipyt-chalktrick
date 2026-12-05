# -*- coding: utf-8 -*-
"""
chalk-apparatus-v3 高清工程图集渲染脚本
======================================
生成 4 张直接用于下单核对、机械装配与文档配图的高清工程视图至 views/：
  1. 01_v3_assembly_and_flexure_closeup.png   —— 整机三维总览 + 核心正交柔度模块放大
  2. 02_v3_exploded_assembly_diagram.png      —— 分层爆炸装配分解图 (含 P00~P07/S01~S03 标注)
  3. 03_v3_orthographic_dimensioned_sheet.png —— 正交工程视图尺寸标注 + 调角夹头与 6 档倾角包络核对
  4. 04_v3_laser_dxf_and_3d_parts_layout.png  —— 9 份 1:1 激光切割 DXF 图样 + 13 个 Z=0 摆正 3D 零件网格一览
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
from matplotlib.patches import Patch, Polygon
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
        file_size = f.tell()
        if file_size == expected and n_tri > 0:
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
    "z_stage": (0.28, 0.34, 0.42),
    "loadcell": (0.86, 0.66, 0.20),
    "p01_base": (0.20, 0.46, 0.76),
    "p02_mid": (0.16, 0.62, 0.56),
    "p03_float": (0.34, 0.56, 0.84),
    "p04a_rotor": (0.82, 0.36, 0.16),
    "p04b_holder": (0.95, 0.56, 0.20),
    "p04d_collet": (0.28, 0.72, 0.38),
    "plates": (0.56, 0.60, 0.64),
    "springs": (0.94, 0.80, 0.14),
    "shims": (0.86, 0.18, 0.22),
    "chalk": (0.96, 0.96, 0.93),
}


def render_01_overview():
    fig = plt.figure(figsize=(15.5, 7.2), dpi=200)
    fig.patch.set_facecolor("white")

    ax1 = fig.add_subplot(1, 2, 1, projection="3d")
    for k, col in PALETTE.items():
        add_mesh(ax1, k, col, alpha=0.95 if k != "frame" else 0.72)
    set_equal_box(ax1, (-310, 310), (-140, 140), (0, 440))
    ax1.view_init(elev=20, azim=-52)
    ax1.set_title("A. v3 量产级整机三维装配总览 (600×220×430 mm)", fontsize=12, fontweight="bold", pad=8)
    ax1.set_xlabel("X 切向/导轨 (mm)")
    ax1.set_ylabel("Y 横向 (mm)")
    ax1.set_zlabel("Z 法向 (mm)")

    ax2 = fig.add_subplot(1, 2, 2, projection="3d")
    core = [
        "blackboard", "loadcell", "p01_base", "p02_mid", "p03_float",
        "p04a_rotor", "p04b_holder", "p04d_collet", "plates", "springs", "shims", "chalk"
    ]
    for k in core:
        add_mesh(ax2, k, PALETTE[k], alpha=0.96)
    set_equal_box(ax2, (-105, 115), (-55, 55), (45, 290))
    ax2.view_init(elev=14, azim=-65)
    ax2.set_title("B. 零穿模正交片簧柔度核与跨骑式分体夹头放大", fontsize=12, fontweight="bold", pad=8)
    ax2.set_xlabel("X 切向 (mm)")
    ax2.set_ylabel("Y 横向 (mm)")
    ax2.set_zlabel("Z 法向 (mm)")

    legend_items = [
        Patch(facecolor=PALETTE["p00_adapter"], label="P00 龙门—Z台转接座"),
        Patch(facecolor=PALETTE["loadcell"], label="10 N 平行梁传感器"),
        Patch(facecolor=PALETTE["p01_base"], label="P01 固定基座 (带Z±2.5mm限位)"),
        Patch(facecolor=PALETTE["p02_mid"], label="P02 两阶梯YX过渡块"),
        Patch(facecolor=PALETTE["p03_float"], label="P03 跨骑式X-θ浮动载台"),
        Patch(facecolor=PALETTE["p04a_rotor"], label="P04A 交叉片簧动座 (恒0°)"),
        Patch(facecolor=PALETTE["p04b_holder"], label="P04B 分体调角夹体 (-15°~+55°)"),
        Patch(facecolor=PALETTE["p04d_collet"], label="P04C/D/E 开口弹性衬套"),
        Patch(facecolor=PALETTE["springs"], label="65Mn 哑铃片簧 S01–S03"),
        Patch(facecolor=PALETTE["shims"], label="P07 2.00mm快插锁止垫片 (×3)"),
        Patch(facecolor=PALETTE["blackboard"], label="黑板 (Z=52.0mm) + P08侧压夹码"),
        Patch(facecolor=PALETTE["chalk"], edgecolor="#888", label="粉笔 (Ø7/8~11, L=80mm, 42.5°)"),
    ]
    fig.legend(handles=legend_items, loc="lower center", ncol=4, frameon=True, fontsize=8.5, bbox_to_anchor=(0.5, 0.01))
    plt.tight_layout(rect=[0, 0.13, 1, 1])
    out = os.path.join(OUT_VIEWS, "01_v3_assembly_and_flexure_closeup.png")
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("Saved:", out)


def render_02_exploded():
    fig = plt.figure(figsize=(15.5, 8.8), dpi=200)
    fig.patch.set_facecolor("white")
    ax = fig.add_subplot(1, 1, 1, projection="3d")

    # 沿 Z / X / Y 大跨度分层炸开核心组件，并把所有标注引出到左右两侧空白区，避免相互遮挡
    offsets = {
        "loadcell": (55.0, 0.0, 128.0),
        "p01_base": (55.0, 0.0, 68.0),
        "p02_mid": (0.0, 0.0, 26.0),
        "p03_float": (0.0, 0.0, -28.0),
        "p04a_rotor": (0.0, 0.0, -76.0),
        "p04b_holder": (-28.0, 0.0, -112.0),
        "p04d_collet": (-55.0, 0.0, -142.0),
        "chalk": (-85.0, 0.0, -172.0),
        "springs": (12.0, -52.0, 2.0),
        "plates": (18.0, -82.0, 2.0),
        "shims": (12.0, 68.0, 14.0),
    }
    centers = {}
    for k, off in offsets.items():
        v = add_mesh(ax, k, PALETTE[k], alpha=0.95, offset=off)
        if v is not None:
            pts = v.reshape(-1, 3)
            centers[k] = pts.mean(axis=0)

    # 所有标签绝对错开布置到左右远端空白区，且设置 zorder=200 防止被 3D 实体遮挡
    label_targets = {
        "loadcell": ("STD-04 10N平行梁传感器\n(固定端接LZ40微调台)", (185, 20, 395)),
        "p01_base": ("P01 固定基座\n(含3mm让位台+Z±2.5mm爪)", (205, 45, 315)),
        "p02_mid": ("P02 两阶梯YX过渡块\n(含X锁止臂+±3.5mm爪)", (-205, 45, 275)),
        "shims": ("P07 (H03)\n2.00mm U型锁止垫片(×3)", (205, 95, 220)),
        "springs": ("S01/S02/S03\n65Mn哑铃激光片簧(×8)", (-205, -75, 190)),
        "plates": ("P05/P06 (H01/H02)\n通用304SS压板(×16)", (205, -95, 140)),
        "p03_float": ("P03 跨骑式X-θ浮动载台\n(4处±45°定位浅槽)", (-210, 35, 105)),
        "p04a_rotor": ("P04A 交叉片簧U型动座\n(恒0°基准+θ锁止舌片)", (210, 25, 50)),
        "p04b_holder": ("P04B 分体式调角夹体\n(弧槽-15°~+55°, 1颗M3锁紧)", (-215, 25, 20)),
        "p04d_collet": ("P04C/D/E 开口弹性衬套\n(快换适配圆锥/Ø7/Ø10粉笔)", (200, -20, -35)),
        "chalk": ("粉笔试样\n(伸出L=80mm)", (-175, -35, -85)),
    }
    for k, (txt, tgt) in label_targets.items():
        c = centers[k]
        tx, ty, tz = tgt
        ax.plot([c[0], tx], [c[1], ty], [c[2], tz], color="#444", lw=0.95, ls="--", zorder=150)
        ax.text(tx, ty, tz, txt, fontsize=8.3, zorder=200,
                bbox=dict(boxstyle="round,pad=0.25", fc="#fffdf5", ec="#777", alpha=0.97),
                ha="center", va="center")

    set_equal_box(ax, (-235, 235), (-145, 145), (-100, 420))
    ax.view_init(elev=16, azim=-55)
    ax.set_title("v3 核心正交柔度与分体式调角夹持模块分层爆炸装配图 (含零件代号与装调层次)", fontsize=13, fontweight="bold", pad=10)
    ax.set_xlabel("X (mm)")
    ax.set_ylabel("Y (mm)")
    ax.set_zlabel("Z (mm)")
    plt.tight_layout()
    out = os.path.join(OUT_VIEWS, "02_v3_exploded_assembly_diagram.png")
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("Saved:", out)


def render_03_orthographic():
    with open(os.path.join(BASE_DIR, "model_report.json"), "r", encoding="utf-8") as f:
        rep = json.load(f)
    px, _, pz = rep["key_coordinates_mm"]["clamp_pivot_H"]

    fig = plt.figure(figsize=(15.5, 11.2), dpi=200)
    fig.patch.set_facecolor("white")

    # A. 正侧视图 (XZ 平面) + 关键尺寸标尺
    ax1 = fig.add_subplot(2, 2, 1, projection="3d")
    for k in ["blackboard", "p08_clamps", "loadcell", "p01_base", "p02_mid", "p03_float",
              "p04a_rotor", "p04b_holder", "p04d_collet", "plates", "springs", "shims", "chalk"]:
        add_mesh(ax1, k, PALETTE[k], alpha=0.92)
    set_equal_box(ax1, (-105, 105), (-55, 55), (45, 290))
    ax1.view_init(elev=0, azim=-90)
    ax1.set_yticks([])
    ax1.set_title("A. 正侧视图 (XZ 平面)：力链、Y=50/X=48 片簧跨度与 42.5° 几何", fontsize=10.5, fontweight="bold")
    ax1.set_xlabel("X (mm)")
    ax1.set_zlabel("Z (mm)")
    ax1.text(px + 58, -45, pz + 148, "Ly = 50.0 mm\n(ky=6180 N/m)", fontsize=8.0, color="#143b6b", fontweight="bold", ha="center", zorder=100)
    ax1.text(px + 30, -45, pz + 62, "Lx = 48.0 mm\n(kx=150.9 N/m)", fontsize=8.0, color="#0d594f", fontweight="bold", ha="left", zorder=100)
    ax1.text(px + 34, -45, pz - 42, "L=80.0 mm, θ0=42.5°\nZ_board=52.0 mm", fontsize=8.0, color="#7a2c0c", fontweight="bold", ha="left", zorder=100)

    # B. 俯视图 (XY 平面) 显示跨骑式左右错开与 2.00 mm 空气间隙
    ax2 = fig.add_subplot(2, 2, 2, projection="3d")
    for k in ["loadcell", "p01_base", "p02_mid", "p03_float", "p04a_rotor", "p04b_holder", "plates", "springs", "shims"]:
        add_mesh(ax2, k, PALETTE[k], alpha=0.92)
    set_equal_box(ax2, (-105, 105), (-65, 65), (80, 290))
    ax2.view_init(elev=90, azim=-90)
    ax2.set_zticks([])
    ax2.set_title("B. 俯视图 (XY 平面)：±45° 跨骑偏置 (±19/±26 mm) 与 2.0 mm 锁止通道", fontsize=10.5, fontweight="bold")
    ax2.set_xlabel("X (mm)")
    ax2.set_ylabel("Y (mm)")
    ax2.text(px + 20, 48, 280, "θ交叉片簧偏置 (±19 / ±26 mm)", fontsize=8.0, color="#8a5a00", ha="center", fontweight="bold")
    ax2.text(px + 25, -48, 280, "2.00 mm 无摩擦间隙 / P07 垫片槽", fontsize=8.0, color="#a6171c", ha="center", fontweight="bold")

    # C. 跨骑式交叉片簧与分体调角夹头 3D 特写
    ax3 = fig.add_subplot(2, 2, 3, projection="3d")
    for k in ["p03_float", "p04a_rotor", "p04b_holder", "p04d_collet", "plates", "springs", "shims", "chalk"]:
        add_mesh(ax3, k, PALETTE[k], alpha=0.95)
    set_equal_box(ax3, (px - 36, px + 36), (-36, 36), (pz - 30, pz + 42))
    ax3.view_init(elev=18, azim=-52)
    ax3.set_title("C. 跨骑式 4 片交叉片簧 + 分体调角夹头 (P04A/P04B/P04D) 特写", fontsize=10.5, fontweight="bold")
    ax3.set_xlabel("X (mm)")
    ax3.set_ylabel("Y (mm)")
    ax3.set_zlabel("Z (mm)")

    # D. -15° ~ +55° 调角扫掠零干涉包络验证 (绕 PIVOT_H 叠绘 -15°, +30°, +42.5°, +55° 的 P04B+粉笔)
    ax4 = fig.add_subplot(2, 2, 4, projection="3d")
    for k in ["p03_float", "p04a_rotor", "springs", "plates"]:
        add_mesh(ax4, k, PALETTE[k], alpha=0.72)
    sweep_cols = [(-15.0, (0.20, 0.55, 0.90)), (30.0, (0.25, 0.72, 0.45)), (42.5, (0.95, 0.56, 0.20)), (55.0, (0.85, 0.22, 0.35))]
    for ang, col in sweep_cols:
        delta = ang - 42.5
        # 注意: 名义网格已在 42.5°；绕 Y 旋转 -(ang - 42.5) -> 在 add_mesh 中 rot_y_deg 为 +alpha (绕 +Y 顺/逆符号)
        # 检验: add_mesh 中 dx' = dx*cos(r) + dz*sin(r), dz' = -dx*sin(r) + dz*cos(r) -> 对应 FreeCAD rotate(Y, +r)
        # 而绕 Y 增加 θ 是 rotate(Y, -delta)，故传 -delta！
        add_mesh(ax4, "p04b_holder", col, alpha=0.55, rot_y_deg=-delta, pivot=(px, 0.0, pz))
        add_mesh(ax4, "chalk", col, alpha=0.45, rot_y_deg=-delta, pivot=(px, 0.0, pz))
    set_equal_box(ax4, (px - 42, px + 55), (-34, 34), (pz - 55, pz + 42))
    ax4.view_init(elev=0, azim=-90)
    ax4.set_yticks([])
    ax4.set_title("D. 倾角 -15° / +30° / +42.5° / +55° 扫掠零干涉叠绘 (P04A 恒0°不碰片簧)", fontsize=10.5, fontweight="bold")
    ax4.set_xlabel("X (mm)")
    ax4.set_zlabel("Z (mm)")

    plt.tight_layout()
    out = os.path.join(OUT_VIEWS, "03_v3_orthographic_dimensioned_sheet.png")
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

    # 左侧：9 个 1:1 激光切割 DXF 实样图 (用统一比例绘制，展示哑铃头、压板、U型垫片)
    ax_dxf = fig.add_subplot(1, 2, 1)
    dxf_list = [
        ("S01_blade_X_routeA_65Mn_0p15mm_qty2.dxf", "S01 | 路线A X向 65Mn t=0.15mm ×2 (L=48, b=12)"),
        ("S02_blade_Y_routeA_65Mn_0p50mm_qty2.dxf", "S02 | 路线A Y向 65Mn t=0.50mm ×2 (L=50, b=15)"),
        ("S03_blade_theta_routeA_65Mn_0p20mm_qty4.dxf", "S03 | 路线A θ向 65Mn t=0.20mm ×4 (L=15, b=5.0)"),
        ("S04_blade_X_routeB_65Mn_0p15mm_qty2.dxf", "S04 | 路线B X向 65Mn t=0.15mm ×2 (L=48, b=17.5)"),
        ("S05_blade_Y_routeB_65Mn_0p30mm_qty2.dxf", "S05 | 路线B Y向 65Mn t=0.30mm ×2 (L=50, b=13.5)"),
        ("S06_blade_theta_routeB_65Mn_0p15mm_qty4.dxf", "S06 | 路线B θ向 65Mn t=0.15mm ×4 (L=15, b=3.6)"),
        ("H01_clamp_plate_XY_304SS_2p0mm_qty8.dxf", "H01 | X/Y 通用压板 304SS t=2.0mm ×8"),
        ("H02_clamp_plate_theta_304SS_2p0mm_qty8.dxf", "H02 | θ 交叉压板 304SS t=2.0mm ×8"),
        ("H03_lock_u_shim_304SS_2p0mm_qty4.dxf", "H03 | 2.0mm U型锁止垫片 304SS t=2.0mm ×4"),
    ]
    y_cursor = 0.0
    for idx, (fname, title) in enumerate(reversed(dxf_list)):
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
    ax_dxf.set_title("A. 激光切割 1:1 DXF 全部 9 零件轮廓核对图 (红圈=Ø3.25/Ø3.5 切割孔)", fontsize=11, fontweight="bold")
    ax_dxf.set_xlabel("X (mm)")
    ax_dxf.set_ylabel("排版偏移 Y (mm)")
    ax_dxf.grid(True, ls=":", alpha=0.4)

    # 右侧：13 个 Z=0 摆正 3D 加工零件预览 (4×4 网格里的前 13 格)
    with open(os.path.join(BASE_DIR, "model_report.json"), "r", encoding="utf-8") as f:
        rep = json.load(f)
    p_items = sorted(rep["parts_3d_metrics"].items())
    # 使用 GridSpec 在右侧划出 4×4 小子图
    gs = fig.add_gridspec(4, 4, left=0.52, right=0.99, top=0.92, bottom=0.05, wspace=0.14, hspace=0.35)
    fig.text(0.755, 0.96, "B. 13 个局部底面 Z=0 摆正可直发 3D 打印 / CNC 零件包 (.step + .stl)",
             ha="center", fontsize=11, fontweight="bold")
    p_cols = [
        (0.35, 0.42, 0.52), (0.20, 0.46, 0.76), (0.16, 0.62, 0.56), (0.34, 0.56, 0.84),
        (0.82, 0.36, 0.16), (0.95, 0.56, 0.20), (0.28, 0.72, 0.38), (0.24, 0.64, 0.44),
        (0.22, 0.55, 0.50), (0.56, 0.60, 0.64), (0.50, 0.54, 0.58), (0.86, 0.18, 0.22),
        (0.30, 0.45, 0.65)
    ]
    for idx, (stem, meta) in enumerate(p_items):
        r, c = divmod(idx, 4)
        ax_sub = fig.add_subplot(gs[r, c], projection="3d")
        stl_p = os.path.join(PARTS_STL, f"{stem}.stl")
        v = add_mesh(ax_sub, stl_p, p_cols[idx], alpha=0.96, from_viz=False)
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
                         fontsize=7.3, pad=2)

    out = os.path.join(OUT_VIEWS, "04_v3_laser_dxf_and_3d_parts_layout.png")
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("Saved:", out)


if __name__ == "__main__":
    render_01_overview()
    render_02_exploded()
    render_03_orthographic()
    render_04_laser_and_3d_parts()
