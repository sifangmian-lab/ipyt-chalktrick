# -*- coding: utf-8 -*-
"""从 FreeCAD 导出的分组 STL 渲染整机、柔度模块与轻量化夹头的高清 3D 视图。"""
import os
import struct
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VIZ_STL = os.path.join(BASE_DIR, "_viz_stl")
OUT_VIEWS = os.path.join(BASE_DIR, "views")
os.makedirs(OUT_VIEWS, exist_ok=True)


def load_stl_triangles(path):
    """读取二进制或 ASCII STL，返回 (N, 3, 3) 顶点数组与 (N, 3) 法向数组。"""
    with open(path, "rb") as f:
        header = f.read(80)
        n_bytes = f.read(4)
        n_tri = struct.unpack("<I", n_bytes)[0]
        expected = 84 + n_tri * 50
        f.seek(0, os.SEEK_END)
        file_size = f.tell()
        if file_size == expected and n_tri > 0:
            f.seek(84)
            dt = np.dtype([
                ("n", "<f4", (3,)),
                ("v", "<f4", (3, 3)),
                ("attr", "<u2"),
            ])
            data = np.frombuffer(f.read(n_tri * 50), dtype=dt)
            return data["v"].astype(np.float64), data["n"].astype(np.float64)
    # fallback ASCII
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
    rgb = np.clip(np.array(base_rgb)[None, :] * intensity[:, None], 0.0, 1.0)
    return rgb


def add_mesh(ax, name, rgb, alpha=1.0, edge_alpha=0.0):
    path = os.path.join(VIZ_STL, f"{name}.stl")
    verts, norms = load_stl_triangles(path)
    if len(verts) == 0:
        return
    colors = shade_colors(rgb, norms)
    rgba = np.concatenate([colors, np.full((len(colors), 1), alpha)], axis=1)
    ec = (0.15, 0.15, 0.15, edge_alpha) if edge_alpha > 0 else "none"
    poly = Poly3DCollection(verts, facecolors=rgba, edgecolors=ec, linewidths=0.2)
    ax.add_collection3d(poly)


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
    "blackboard": (0.13, 0.25, 0.19),
    "z_stage": (0.28, 0.34, 0.42),
    "loadcell": (0.85, 0.65, 0.22),
    "p01_base": (0.22, 0.48, 0.76),
    "p02_mid": (0.18, 0.62, 0.58),
    "p03_float": (0.35, 0.55, 0.82),
    "p04_clamp": (0.90, 0.42, 0.18),
    "plates": (0.55, 0.58, 0.62),
    "springs": (0.92, 0.78, 0.15),
    "pins": (0.84, 0.18, 0.20),
    "chalk": (0.96, 0.96, 0.94),
}


def render_assembly():
    fig = plt.figure(figsize=(15, 6.8), dpi=200)
    fig.patch.set_facecolor("white")

    # 左图：整机等轴测总览
    ax1 = fig.add_subplot(1, 2, 1, projection="3d")
    for k, col in PALETTE.items():
        add_mesh(ax1, k, col, alpha=0.95 if k != "frame" else 0.78)
    set_equal_box(ax1, (-310, 310), (-140, 140), (0, 380))
    ax1.view_init(elev=22, azim=-52)
    ax1.set_title("A. 整机三维装配总览 (600×220×370 mm)", fontsize=12, fontweight="bold", pad=8)
    ax1.set_xlabel("X 切向/导轨 (mm)")
    ax1.set_ylabel("Y 横向 (mm)")
    ax1.set_zlabel("Z 法向 (mm)")

    # 右图：核心正交柔度模块 + 调角夹头 + 粉笔局部放大
    ax2 = fig.add_subplot(1, 2, 2, projection="3d")
    core_keys = ["blackboard", "loadcell", "p01_base", "p02_mid", "p03_float",
                 "plates", "springs", "pins", "p04_clamp", "chalk"]
    for k in core_keys:
        add_mesh(ax2, k, PALETTE[k], alpha=0.96)
    set_equal_box(ax2, (-105, 60), (-55, 55), (45, 255))
    ax2.view_init(elev=14, azim=-68)
    ax2.set_title("B. 正交片簧柔度模块、双模式锁止销与轻量化夹头放大", fontsize=12, fontweight="bold", pad=8)
    ax2.set_xlabel("X 切向 (mm)")
    ax2.set_ylabel("Y 横向 (mm)")
    ax2.set_zlabel("Z 法向 (mm)")

    # 统一图例
    from matplotlib.patches import Patch
    legend_items = [
        Patch(facecolor=PALETTE["frame"], label="2020 铝型材底框/龙门架"),
        Patch(facecolor=PALETTE["blackboard"], label="可换黑板试样 (Z=52 mm)"),
        Patch(facecolor=PALETTE["loadcell"], label="10 N 测力传感器"),
        Patch(facecolor=PALETTE["p01_base"], label="定制件 01/03 固定基座与浮动载台"),
        Patch(facecolor=PALETTE["p02_mid"], label="定制件 02 Y-X 正交过渡块"),
        Patch(facecolor=PALETTE["springs"], label="65Mn 弹簧钢片 (kx=151, ky=6180, kθ=0.183)"),
        Patch(facecolor=PALETTE["pins"], label="M4 快拆锁止销 (插销=E2稳滑 / 拔销=虚线)"),
        Patch(facecolor=PALETTE["p04_clamp"], label="定制件 04 轻量化调角夹头 (PLA 5.45 g)"),
        Patch(facecolor=PALETTE["chalk"], edgecolor="#888", label="粉笔 (Ø7 mm, L=80 mm, θ0=42.5°)"),
    ]
    fig.legend(handles=legend_items, loc="lower center", ncol=3, frameon=True, fontsize=9, bbox_to_anchor=(0.5, 0.01))
    plt.tight_layout(rect=[0, 0.11, 1, 1])
    out1 = os.path.join(OUT_VIEWS, "01_apparatus_v2_overview_and_core.png")
    fig.savefig(out1, dpi=200)
    plt.close(fig)
    print("Saved:", out1)


def render_side_and_clamp():
    fig = plt.figure(figsize=(14, 6.2), dpi=200)
    fig.patch.set_facecolor("white")

    # 左图：正侧视图 (XZ 平面，清晰展示力传递链与 42.5° 倾角)
    ax1 = fig.add_subplot(1, 2, 1, projection="3d")
    for k in ["blackboard", "loadcell", "p01_base", "p02_mid", "p03_float",
              "plates", "springs", "pins", "p04_clamp", "chalk"]:
        add_mesh(ax1, k, PALETTE[k], alpha=0.95)
    set_equal_box(ax1, (-105, 55), (-55, 55), (45, 255))
    ax1.view_init(elev=0, azim=-90)
    ax1.set_title("A. 正侧视图 (XZ 平面)：力链、正交片簧与 42.5° 粉笔倾角", fontsize=11, fontweight="bold")
    ax1.set_xlabel("X 切向 (mm)")
    ax1.set_zlabel("Z 法向 (mm)")
    ax1.set_yticks([])

    # 右图：轻量化调角粉笔夹头 chalk-clamp-v2 特写
    ax2 = fig.add_subplot(1, 2, 2, projection="3d")
    add_mesh(ax2, "p04_clamp", PALETTE["p04_clamp"], alpha=0.98)
    add_mesh(ax2, "chalk", PALETTE["chalk"], alpha=0.85)
    add_mesh(ax2, "springs", PALETTE["springs"], alpha=0.9)
    set_equal_box(ax2, (-92, -32), (-30, 30), (92, 152))
    ax2.view_init(elev=20, azim=-55)
    ax2.set_title("B. 轻量化调角夹头 chalk-clamp-v2 特写 (PLA 5.45 g, -15°~+55°)", fontsize=11, fontweight="bold")
    ax2.set_xlabel("X (mm)")
    ax2.set_ylabel("Y (mm)")
    ax2.set_zlabel("Z (mm)")

    plt.tight_layout()
    out2 = os.path.join(OUT_VIEWS, "02_side_section_and_clamp_v2.png")
    fig.savefig(out2, dpi=200)
    plt.close(fig)
    print("Saved:", out2)


if __name__ == "__main__":
    render_assembly()
    render_side_and_clamp()
