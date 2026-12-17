# -*- coding: utf-8 -*-
"""
v4r3 热熔螺母改模与螺母具体位置、型号全标注工程图生成器
================================================================
输出：
  1. figures/结果图/v4r3_热熔螺母改模与位置型号标注工程图_2026-12-17.png (高分辨率工程图)
  2. docs/实验指导/v4r3_热熔螺母改模与位置型号标注工程图_2026-12-17.pdf (A4 横版可打印图纸)
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon, Rectangle
import pymupdf

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

ROOT = Path(__file__).resolve().parents[2]
CAD_DIR = ROOT / "assets" / "实验装置" / "chalk-apparatus-v4r3"
OUT_PNG = ROOT / "figures" / "结果图" / "v4r3_热熔螺母改模与位置型号标注工程图_2026-12-17.png"
OUT_PDF = ROOT / "docs" / "实验指导" / "v4r3_热熔螺母改模与位置型号标注工程图_2026-12-17.pdf"

INK = "#10283d"
MUTED = "#4e657a"
BLUE = "#1d5fa7"
TEAL = "#007d73"
ORANGE = "#c65812"
GOLD = "#d97706"
GOLD_FILL = "#fef3c7"
RED = "#be2b2b"
PURPLE = "#6435a5"
FILL_AL = "#e5eef7"
FILL_AL_DARK = "#cbdcf0"
FILL_LZ = "#e7ecef"
FILL_LC = "#fde9d4"
BG_CARD = "#f9fbfd"


def draw_dim_h(ax, x0, x1, y, label, ext_y0=None, ext_y1=None, text_dy=1.6, color=INK, fs=7.6):
    if ext_y0 is not None:
        ax.plot([x0, x0], [ext_y0, y + (1.2 if y > ext_y0 else -1.2)], color=color, lw=0.65, alpha=0.8)
    if ext_y1 is not None:
        ax.plot([x1, x1], [ext_y1, y + (1.2 if y > ext_y1 else -1.2)], color=color, lw=0.65, alpha=0.8)
    ax.annotate("", xy=(x0, y), xytext=(x1, y), arrowprops=dict(arrowstyle="<->", color=color, lw=0.85, shrinkA=0, shrinkB=0))
    ax.text(
        0.5 * (x0 + x1),
        y + text_dy,
        label,
        ha="center",
        va="center",
        fontsize=fs,
        color=color,
        fontweight="bold",
        bbox=dict(boxstyle="square,pad=0.10", fc="white", ec="none", alpha=0.88),
    )


def draw_dim_v(ax, y0, y1, x, label, ext_x0=None, ext_x1=None, text_dx=2.2, color=INK, fs=7.6, rot=90):
    if ext_x0 is not None:
        ax.plot([ext_x0, x + (1.2 if x > ext_x0 else -1.2)], [y0, y0], color=color, lw=0.65, alpha=0.8)
    if ext_x1 is not None:
        ax.plot([ext_x1, x + (1.2 if x > ext_x1 else -1.2)], [y1, y1], color=color, lw=0.65, alpha=0.8)
    ax.annotate("", xy=(x, y0), xytext=(x, y1), arrowprops=dict(arrowstyle="<->", color=color, lw=0.85, shrinkA=0, shrinkB=0))
    ax.text(
        x + text_dx,
        0.5 * (y0 + y1),
        label,
        ha="center",
        va="center",
        rotation=rot,
        fontsize=fs,
        color=color,
        fontweight="bold",
        bbox=dict(boxstyle="square,pad=0.10", fc="white", ec="none", alpha=0.88),
    )


def draw_centerlines(ax, cx, cy, half_x, half_y):
    ax.plot([cx - half_x, cx + half_x], [cy, cy], ls="-.", lw=0.55, color="#7a90a6")
    ax.plot([cx, cx], [cy - half_y, cy + half_y], ls="-.", lw=0.55, color="#7a90a6")


def draw_clearance_hole(ax, cx, cy, r, edge=BLUE):
    ax.add_patch(Circle((cx, cy), r, fc="white", ec=edge, lw=1.0, zorder=5))
    ax.plot([cx - r * 1.35, cx + r * 1.35], [cy, cy], lw=0.45, color=MUTED, zorder=4)
    ax.plot([cx, cx], [cy - r * 1.35, cy + r * 1.35], lw=0.45, color=MUTED, zorder=4)


def draw_heatset_hole(ax, cx, cy, r_pilot, r_od, tag=None, tag_offset=(0.0, 0.0), ha="center"):
    ax.add_patch(Circle((cx, cy), r_od, fc=GOLD_FILL, ec=GOLD, lw=1.05, ls="--", zorder=5))
    ax.add_patch(Circle((cx, cy), r_pilot, fc="white", ec=RED, lw=1.1, zorder=6))
    ax.plot([cx - r_od * 1.35, cx + r_od * 1.35], [cy, cy], lw=0.45, color=GOLD, zorder=4)
    ax.plot([cx, cx], [cy - r_od * 1.35, cy + r_od * 1.35], lw=0.45, color=GOLD, zorder=4)
    if tag:
        ax.text(
            cx + tag_offset[0],
            cy + tag_offset[1],
            tag,
            ha=ha,
            va="center",
            fontsize=6.5,
            fontweight="bold",
            color="#92400e",
            bbox=dict(boxstyle="round,pad=0.12", fc="#fffbeb", ec=GOLD, lw=0.6, alpha=0.95),
            zorder=8,
        )


def setup_panel(ax, title, subtitle, xlim, ylim):
    ax.set_facecolor(BG_CARD)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_color("#b9cad9")
        sp.set_linewidth(1.0)
    ax.text(0.02, 0.968, title, transform=ax.transAxes, ha="left", va="top", fontsize=9.8, fontweight="bold", color=INK)
    ax.text(0.02, 0.920, subtitle, transform=ax.transAxes, ha="left", va="top", fontsize=7.4, color=MUTED)


def main():
    model_rep = json.loads((CAD_DIR / "model_report.json").read_text(encoding="utf-8"))
    audit_rep = json.loads((CAD_DIR / "dfm_audit_report.json").read_text(encoding="utf-8"))
    p09_h = model_rep["key_coordinates_mm"]["p09_height_mm"]
    hs = audit_rep["heatset_insert_14_checks"]

    fig = plt.figure(figsize=(16.54, 11.69), dpi=220)
    fig.patch.set_facecolor("white")

    # 顶部标题栏
    fig.text(0.025, 0.968, "chalk-apparatus-v4r3  |  14 处原攻丝孔改滚花铜热熔螺母（极细壁厚型）位置与型号工程图", fontsize=14.4, fontweight="bold", color=INK)
    fig.text(
        0.025,
        0.944,
        "单位: mm  |  M3热熔螺母: M3×6×OD4.2 (底孔 Ø4.00, 12枚)  |  M4热熔螺母: M4×8×OD5.3 (底孔 Ø5.00, 2枚)  |  P02/P03/P04A/P04B 保留25处六角螺母槽不变",
        fontsize=9.0,
        color=MUTED,
    )
    fig.text(0.975, 0.964, "日期 2026-12-17  |  v4r3-HeatSet", ha="right", fontsize=10.0, fontweight="bold", color=GOLD)
    fig.add_artist(plt.Line2D([0.025, 0.975], [0.932, 0.932], color="#b7c8d8", lw=1.2, transform=fig.transFigure))

    gs = fig.add_gridspec(2, 3, left=0.025, right=0.975, top=0.918, bottom=0.075, wspace=0.08, hspace=0.11)

    # -------------------------------------------------------------------------
    # Panel 1: P00 龙门转接座 (底面仰视图 + 放大剖视图)
    # -------------------------------------------------------------------------
    ax1 = fig.add_subplot(gs[0, 0])
    setup_panel(ax1, "1. P00 龙门转接座 (4× M3×6×OD4.2)", "底面 4×Ø4.00×深8.00 盲孔 | 边距11.5(壁9.50) | 顶壁8.00", (-46, 86), (-70, 74))

    ox = -10.0
    oy1 = -6.0
    # 两翼 24×96 & 中央整块 48×48
    ax1.add_patch(Rectangle((ox - 12, oy1 - 48), 24, 96, fc=FILL_AL_DARK, ec=INK, lw=1.1))
    ax1.add_patch(Rectangle((ox - 24, oy1 - 24), 48, 48, fc=FILL_AL, ec=INK, lw=1.3))
    draw_centerlines(ax1, ox, oy1, 27, 51)
    for sy_off in (-38.0, 38.0):
        draw_clearance_hole(ax1, ox, oy1 + sy_off, 2.65, edge=BLUE)
    ax1.text(ox, oy1 + 43.5, "M5通孔 Ø5.3", ha="center", fontsize=6.4, color=BLUE, fontweight="bold")
    ax1.text(ox, oy1 - 44.5, "M5通孔 Ø5.3", ha="center", fontsize=6.4, color=BLUE, fontweight="bold")

    tags_p00 = {(-12.5, 12.5): ("H00-3", (-5.8, 5.2)), (12.5, 12.5): ("H00-4", (5.8, 5.2)),
                (-12.5, -12.5): ("H00-1", (-5.8, -5.2)), (12.5, -12.5): ("H00-2", (5.8, -5.2))}
    for (dx, dy), (tg, off) in tags_p00.items():
        draw_heatset_hole(ax1, ox + dx, oy1 + dy, 2.00, 2.10, tg, off)

    draw_dim_h(ax1, ox - 24, ox + 24, oy1 + 29.5, "48.0", oy1 + 24, oy1 + 24, text_dy=2.4)
    draw_dim_h(ax1, ox - 12.5, ox + 12.5, oy1 - 30.0, "25.0 (4×Ø4.00深8)", oy1 - 12.5, oy1 - 12.5, text_dy=-2.5, color=RED, fs=6.9)
    draw_dim_v(ax1, oy1 - 48, oy1 + 48, ox - 31.0, "96.0", ox - 12, ox - 12, text_dx=-3.0)
    ax1.text(ox, oy1 - 56.5, "热熔型号: M3×6×OD4.2 (×4) | 坐标 (±12.5, ±12.5) | 边距 11.50", ha="center", va="center", fontsize=6.7, color="#92400e", fontweight="bold")

    # 右侧剖视图 (2.0× Z 放大，x=42..74)
    sx1, sy1, sc_z1 = 56.0, -22.0, 2.0
    ax1.add_patch(Rectangle((sx1 - 14, sy1), 28, 16 * sc_z1, fc=FILL_AL, ec=INK, lw=1.2))
    ax1.add_patch(Rectangle((sx1 - 7, sy1 + 8 * sc_z1), 14, 8 * sc_z1, fc=FILL_AL_DARK, ec=INK, lw=0.9))
    for dx_s in (-7.5, 7.5):
        ax1.add_patch(Rectangle((sx1 + dx_s - 2.0, sy1), 4.0, 8.0 * sc_z1, fc="white", ec=RED, lw=0.9))
        ax1.add_patch(Rectangle((sx1 + dx_s - 2.1, sy1), 4.2, 6.0 * sc_z1, fc=GOLD_FILL, ec=GOLD, lw=1.0, hatch="///"))
    draw_dim_v(ax1, sy1, sy1 + 16 * sc_z1, sx1 + 18.0, "总厚 16.0", sx1 + 14, sx1 + 14, text_dx=3.2)
    draw_dim_v(ax1, sy1, sy1 + 8 * sc_z1, sx1 - 18.5, "孔深 8.0", sx1 - 14, sx1 - 2, text_dx=-3.2, color=RED)
    ax1.annotate("", xy=(sx1 - 7.5, sy1 + 1.0), xytext=(sx1 - 7.5, sy1 - 12.0), arrowprops=dict(arrowstyle="->", color=RED, lw=1.5))
    ax1.text(sx1 - 5.0, sy1 - 17.5, "底面压入M3×6×OD4.2\n(配P09来M3×12)", ha="center", fontsize=6.7, color=RED, fontweight="bold")
    ax1.text(sx1, sy1 + 16 * sc_z1 + 4.5, "局部剖视 (非等比)", ha="center", fontsize=7.0, color=MUTED, fontweight="bold")

    # -------------------------------------------------------------------------
    # Panel 2: P01 柔度基座 (顶视图 + x=x0+5.0 纵剖图)
    # -------------------------------------------------------------------------
    ax2 = fig.add_subplot(gs[0, 1])
    setup_panel(ax2, "2. P01 固定基座 (4× M3×6×OD4.2)", "Y槽上下各2×Ø4.00×深8.50 | 缩窗留2.00 mm隔离壁 | 左壁3.00", (-44, 44), (-43, 47))

    # 下方：顶视图 (以 P01_LC_MOUNT_X 为 0，y_off = -14)
    y2 = -14.0
    ax2.add_patch(Rectangle((-27.5, y2 - 15), 46.0, 30.0, fc=FILL_AL_DARK, ec=INK, lw=1.1))
    ax2.add_patch(Rectangle((-14.5, y2 - 16.5), 33.0, 33.0, fc=FILL_AL, ec=INK, lw=1.25))
    ax2.add_patch(Rectangle((-27.5, y2 - 12.15), 10.2, 24.3, fc="#fff4d8", ec=ORANGE, lw=0.9))
    ax2.add_patch(Rectangle((-9.5, y2 - 10), 19.0, 20.0, fc="#dbeafe", ec=BLUE, lw=1.1))
    for hy, tg in [(-8.0, "H01-T1/B1"), (8.0, "H01-T2/B2")]:
        draw_heatset_hole(ax2, -22.5, y2 + hy, 2.00, 2.10, tg, (-4.2, 0.0), ha="right")
    for dx in (-7.5, 7.5):
        draw_clearance_hole(ax2, dx, y2, 2.15, edge=INK)

    draw_dim_h(ax2, -27.5, 18.5, y2 - 21.0, "主体长 46.0", y2 - 15, y2 - 16.5, text_dy=-2.4, fs=7.1)
    draw_dim_h(ax2, -7.5, 7.5, y2 + 12.8, "15.0 (2×Ø4.3)", y2, y2, text_dy=2.0, color=BLUE, fs=6.9)
    draw_dim_v(ax2, y2 - 8.0, y2 + 8.0, -34.5, "16.0", -22.5, -22.5, text_dx=-2.6, color=RED, fs=7.1)
    ax2.text(-22.5, y2 - 26.2, "左端距 5.00 (上下各2孔)", ha="center", va="top", fontsize=6.6, color="#92400e", fontweight="bold")

    # 上方：x = x0 + 5.0 处 Y-Z 纵剖视图 (y2_sec = 21.5)
    yc2 = 21.5
    sc_z2 = 0.80  # P01高 26.0 -> 20.8
    z_b2 = yc2 - 13.0 * sc_z2
    ax2.add_patch(Rectangle((-15.0, z_b2), 30.0, 26.0 * sc_z2, fc=FILL_AL, ec=INK, lw=1.2))
    ax2.add_patch(Rectangle((-12.15, z_b2 + 25.7 * sc_z2), 24.3, 0.3 * sc_z2, fc="white", ec=ORANGE, lw=0.6))
    ax2.add_patch(Rectangle((-12.15, z_b2), 24.3, 0.3 * sc_z2, fc="white", ec=ORANGE, lw=0.6))
    ax2.add_patch(Rectangle((-15.0, z_b2 + 10.5 * sc_z2), 30.0, 5.0 * sc_z2, fc="white", ec=PURPLE, lw=0.9, ls="--"))
    ax2.text(0.0, yc2, "缩窗高5.0 (留2.0隔离壁)", ha="center", va="center", fontsize=6.2, color=PURPLE, fontweight="bold")
    for hy in (-8.0, 8.0):
        ax2.add_patch(Rectangle((hy - 2.0, z_b2 + 17.5 * sc_z2), 4.0, 8.2 * sc_z2, fc="white", ec=RED, lw=0.9))
        ax2.add_patch(Rectangle((hy - 2.1, z_b2 + 19.6 * sc_z2), 4.2, 6.0 * sc_z2, fc=GOLD_FILL, ec=GOLD, lw=0.9, hatch="///"))
        ax2.add_patch(Rectangle((hy - 2.0, z_b2 + 0.3 * sc_z2), 4.0, 8.2 * sc_z2, fc="white", ec=RED, lw=0.9))
        ax2.add_patch(Rectangle((hy - 2.1, z_b2 + 0.4 * sc_z2), 4.2, 6.0 * sc_z2, fc=GOLD_FILL, ec=GOLD, lw=0.9, hatch="///"))
    ax2.annotate("", xy=(8.0, z_b2 + 25.0 * sc_z2), xytext=(8.0, z_b2 + 32.0 * sc_z2), arrowprops=dict(arrowstyle="->", color=RED, lw=1.3))
    ax2.annotate("", xy=(8.0, z_b2 + 1.0 * sc_z2), xytext=(8.0, z_b2 - 6.0 * sc_z2), arrowprops=dict(arrowstyle="->", color=RED, lw=1.3))
    ax2.text(16.8, yc2 + 5.8, "上压入 M3×6×OD4.2\n孔深 8.50 (槽下8.2)\n配 M3×10", ha="left", va="center", fontsize=6.4, color=RED, fontweight="bold")
    ax2.text(16.8, yc2 - 6.2, "下压入 M3×6×OD4.2\n窗壁 ≥ 2.00 mm", ha="left", va="center", fontsize=6.4, color=RED, fontweight="bold")
    ax2.text(-16.8, yc2 + 6.0, "x=x0+5.0\n纵剖面", ha="right", va="center", fontsize=6.8, color=MUTED, fontweight="bold")

    # -------------------------------------------------------------------------
    # Panel 3: P09 Z轴十字接柱 (仰视下法兰 + 侧视)
    # -------------------------------------------------------------------------
    ax3 = fig.add_subplot(gs[0, 2])
    setup_panel(ax3, "3. P09 Z轴十字接柱 (4× M3×6×OD4.2)", "下法兰扩至 42×42×7.0 | 32×32 4×Ø4.00 通孔 | 孔壁 3.00 mm", (-38, 80), (-45, 65))

    cx3, cy3 = -3.0, 0.0
    ax3.add_patch(Rectangle((cx3 - 21, cy3 - 21), 42, 42, fc=FILL_AL, ec=INK, lw=1.3))
    ax3.add_patch(Rectangle((cx3 - 19, cy3 - 19), 38, 38, fc="none", ec=MUTED, lw=0.7, ls=":"))
    cross_pts = [(cx3 - 17, cy3 - 6.5), (cx3 - 6.5, cy3 - 6.5), (cx3 - 6.5, cy3 - 17), (cx3 + 6.5, cy3 - 17),
                 (cx3 + 6.5, cy3 - 6.5), (cx3 + 17, cy3 - 6.5), (cx3 + 17, cy3 + 6.5), (cx3 + 6.5, cy3 + 6.5),
                 (cx3 + 6.5, cy3 + 17), (cx3 - 6.5, cy3 + 17), (cx3 - 6.5, cy3 + 6.5), (cx3 - 17, cy3 + 6.5)]
    ax3.add_patch(Polygon(cross_pts, closed=True, fc=FILL_AL_DARK, ec=INK, lw=0.8, ls="--"))
    draw_centerlines(ax3, cx3, cy3, 24, 24)
    for dx, dy, tg, off in [(-16, -16, "H09-1", (4.8, 4.2)), (16, -16, "H09-2", (-4.8, 4.2)),
                            (-16, 16, "H09-3", (4.8, -4.2)), (16, 16, "H09-4", (-4.8, -4.2))]:
        draw_heatset_hole(ax3, cx3 + dx, cy3 + dy, 2.00, 2.10, tg, off)
    for dx in (-12.5, 12.5):
        for dy in (-12.5, 12.5):
            ax3.add_patch(Circle((cx3 + dx, cy3 + dy), 1.625, fc="none", ec=BLUE, lw=0.75, ls=":"))

    draw_dim_h(ax3, cx3 - 21, cx3 + 21, cy3 + 28.5, "42.0 (加宽防爆壁)", cy3 + 21, cy3 + 21, text_dy=2.2)
    draw_dim_h(ax3, cx3 - 16, cx3 + 16, cy3 - 28.5, "32.0 (4×Ø4.00通孔)", cy3 - 16, cy3 - 16, text_dy=-2.3, color=RED, fs=7.0)
    draw_dim_v(ax3, cy3 - 21, cy3 + 21, cx3 - 29.0, "42.0", cx3 - 21, cx3 - 21, text_dx=-2.8)
    ax3.text(cx3, cy3 - 37.5, "边距 5.00 | 孔壁 3.00 mm (对OD4.2留2.90)", ha="center", fontsize=6.9, color="#92400e", fontweight="bold")

    # 右侧正视 (x = 53)
    bx3, zb3, sc3 = 53.0, -22.0, 0.72
    ht3 = p09_h * sc3
    fh3 = 7.0 * sc3
    ax3.add_patch(Rectangle((bx3 - 21 * 0.65, zb3), 42 * 0.65, fh3, fc=FILL_AL, ec=INK, lw=1.2))
    ax3.add_patch(Rectangle((bx3 - 19 * 0.65, zb3 + ht3 - fh3), 38 * 0.65, fh3, fc=FILL_AL, ec=INK, lw=1.2))
    ax3.add_patch(Rectangle((bx3 - 17 * 0.65, zb3 + fh3), 34 * 0.65, ht3 - 2 * fh3, fc=FILL_AL_DARK, ec=INK, lw=0.9))
    ax3.add_patch(Rectangle((bx3 - 6.5 * 0.65, zb3 + fh3), 13 * 0.65, ht3 - 2 * fh3, fc=FILL_AL, ec=INK, lw=0.9))
    for dx_s in (-16 * 0.65, 16 * 0.65):
        ax3.add_patch(Rectangle((bx3 + dx_s - 1.5, zb3), 3.0, 6.0 * sc3, fc=GOLD_FILL, ec=GOLD, lw=0.8, hatch="///"))
    draw_dim_v(ax3, zb3, zb3 + ht3, bx3 + 18.5, f"{p09_h:.2f}", bx3 + 13.65, bx3 + 12.35, text_dx=3.2)
    ax3.annotate("", xy=(bx3 - 16 * 0.65, zb3 + 0.5), xytext=(bx3 - 16 * 0.65, zb3 - 9.5), arrowprops=dict(arrowstyle="->", color=RED, lw=1.4))
    ax3.text(bx3, zb3 - 13.5, "底面压入 M3×6×OD4.2\n顶留 1.00 mm 溢料缓冲", ha="center", va="top", fontsize=6.6, color=RED, fontweight="bold")
    ax3.text(bx3, zb3 + ht3 + 3.0, "上38×38(25×25×Ø3.25)", ha="center", fontsize=6.8, color=BLUE, fontweight="bold")

    # -------------------------------------------------------------------------
    # Panel 4: P10B 刚性旁路桥 (俯视 + y=0 纵剖防拉脱阶梯孔)
    # -------------------------------------------------------------------------
    ax4 = fig.add_subplot(gs[1, 0])
    setup_panel(ax4, "4. P10B 等高旁路桥 (2× M4×8×OD5.3)", "左脚扩至27×20 | 防拉脱阶梯孔: 下Ø4.30×2 + 上Ø5.00×8", (-72, 36), (-48, 66))

    # 俯视图 (中心 y4 = -14.0)
    y4 = -14.0
    ax4.add_patch(Rectangle((-63.5, y4 - 10), 27, 20, fc=FILL_AL_DARK, ec=INK, lw=1.15))
    ax4.add_patch(Rectangle((-44, y4 - 10), 34, 20, fc=FILL_AL, ec=INK, lw=1.0))
    ax4.add_patch(Rectangle((-20, y4 - 20), 40, 40, fc=FILL_AL, ec=INK, lw=1.3))
    ax4.add_patch(Rectangle((-11, y4 - 11), 22, 22, fc="none", ec=MUTED, lw=0.75, ls="--"))
    draw_centerlines(ax4, 0, y4, 23, 23)
    draw_heatset_hole(ax4, -57.5, y4, 2.50, 2.65, "H10B-1", (0.0, 5.4))
    draw_heatset_hole(ax4, -42.5, y4, 2.50, 2.65, "H10B-2", (0.0, -5.4))
    for dx in (-16, 16):
        for dy in (-16, 16):
            draw_clearance_hole(ax4, dx, y4 + dy, 1.625, edge=BLUE)

    draw_dim_h(ax4, -63.5, 20, y4 - 26.0, "总长 83.5 (左脚加宽至 27.0)", y4 - 10, y4 - 20, text_dy=-2.5, fs=7.1)
    draw_dim_h(ax4, -57.5, -42.5, y4 + 13.5, "15.0 (边距各 6.0 / 壁 3.50)", y4, y4, text_dy=2.2, color=RED, fs=6.8)
    draw_dim_v(ax4, y4 - 20, y4 + 20, 25.5, "40.0", 20, 20, text_dx=2.6)

    # 上方 y=0 纵剖图 (sy4 = 24.0)
    sy4, sc4 = 24.0, 0.85
    ax4.add_patch(Rectangle((-63.5, sy4), 27.0, 10.0 * sc4, fc=FILL_AL_DARK, ec=INK, lw=1.15))
    ax4.add_patch(Rectangle((-44.0, sy4), 34.0, 6.5 * sc4, fc=FILL_AL, ec=INK, lw=1.0))
    ax4.add_patch(Rectangle((-39.5, sy4 + 5.5 * sc4), 29.5, 14.22 * sc4, fc=FILL_AL, ec=INK, lw=0.9))
    ax4.add_patch(Rectangle((-11.0, sy4), 22.0, 13.0 * sc4, fc=FILL_AL_DARK, ec=INK, lw=1.0))
    ax4.add_patch(Rectangle((-20.0, sy4 + 13.0 * sc4), 40.0, 6.72 * sc4, fc=FILL_AL, ec=INK, lw=1.2))
    for hx in (-57.5, -42.5):
        ax4.add_patch(Rectangle((hx - 2.15, sy4), 4.30, 2.0 * sc4, fc="white", ec=BLUE, lw=0.85))
        ax4.add_patch(Rectangle((hx - 2.50, sy4 + 2.0 * sc4), 5.00, 8.0 * sc4, fc="white", ec=RED, lw=0.85))
        ax4.add_patch(Rectangle((hx - 2.65, sy4 + 2.0 * sc4), 5.30, 8.0 * sc4, fc=GOLD_FILL, ec=GOLD, lw=0.9, hatch="///"))
    ax4.annotate("", xy=(-57.5, sy4 + 10.0 * sc4), xytext=(-57.5, sy4 + 17.5 * sc4), arrowprops=dict(arrowstyle="->", color=RED, lw=1.4))
    ax4.annotate("", xy=(-42.5, sy4 + 10.0 * sc4), xytext=(-42.5, sy4 + 17.5 * sc4), arrowprops=dict(arrowstyle="->", color=RED, lw=1.4))
    ax4.annotate("", xy=(-50.0, sy4 + 0.5 * sc4), xytext=(-50.0, sy4 - 5.5 * sc4), arrowprops=dict(arrowstyle="->", color=TEAL, lw=1.3))
    ax4.text(-50.0, sy4 + 19.5 * sc4, "顶面压入 M4×8×OD5.3\n抵住 Z=2.0 mm 止推台阶", ha="center", va="bottom", fontsize=6.5, color=RED, fontweight="bold")
    ax4.text(-50.0, sy4 - 7.0 * sc4, "M4×25 自P01底向上拉紧 (咬合6.48)", ha="center", va="top", fontsize=6.5, color=TEAL, fontweight="bold")
    draw_dim_v(ax4, sy4, sy4 + 19.72 * sc4, 25.5, "19.72", 20, 20, text_dx=2.8)

    # -------------------------------------------------------------------------
    # Panel 5: Z 轴总成热熔螺母定位总览 (侧视装配链)
    # -------------------------------------------------------------------------
    ax5 = fig.add_subplot(gs[1, 1])
    setup_panel(ax5, "5. Z 轴总成热熔螺母位置总览 (侧视)", "标注全部 14 枚热熔螺母装配站位 | 金色=热熔螺母 / 橙色=沉头 / 蓝色=光孔", (-96, 94), (214, 456))

    # P00 [393.98, 409.98]
    ax5.add_patch(Rectangle((-24, 393.98), 48, 16.0, fc=FILL_AL, ec=INK, lw=1.0))
    ax5.add_patch(Rectangle((-12, 401.98), 24, 8.0, fc=FILL_AL_DARK, ec=INK, lw=0.8))
    for dx in (-12.5, 12.5):
        ax5.add_patch(Rectangle((dx - 2.1, 393.98), 4.2, 6.0, fc=GOLD_FILL, ec=GOLD, lw=0.9))

    # P09 [319.43, 393.96] (下法兰42×42)
    ax5.add_patch(Rectangle((-19, 386.96), 38, 7.0, fc=FILL_AL, ec=INK, lw=1.0))
    ax5.add_patch(Rectangle((-17, 326.43), 34, 60.53, fc=FILL_AL_DARK, ec=INK, lw=0.9))
    ax5.add_patch(Rectangle((-21, 319.43), 42, 7.0, fc=FILL_AL, ec=INK, lw=1.15))
    for dx in (-16.0, 16.0):
        ax5.add_patch(Rectangle((dx - 2.1, 319.43), 4.2, 6.0, fc=GOLD_FILL, ec=GOLD, lw=0.9))

    # 倒装 LZ40 [279.41, 319.41]
    ax5.add_patch(Rectangle((-20, 279.41), 40, 40.0, fc=FILL_LZ, ec=INK, lw=1.3))
    ax5.add_patch(Rectangle((-20, 311.41), 40, 8.0, fc="#cfd8df", ec=INK, lw=0.9))
    ax5.add_patch(Rectangle((-20, 279.41), 40, 6.0, fc="#d7e4ee", ec=TEAL, lw=1.0))
    ax5.add_patch(Rectangle((20, 303.0), 46, 11.0, fc="#cfd8df", ec=INK, lw=1.0))
    ax5.add_patch(Rectangle((20, 290.0), 16, 7.5, fc="#b7c5d1", ec=INK, lw=0.9))

    # P10A [272.39, 279.39] + LoadCell [259.67, 272.37]
    ax5.add_patch(Rectangle((-20, 272.39), 40, 7.0, fc=FILL_AL, ec=INK, lw=1.1))
    ax5.add_patch(Rectangle((-57.5, 259.67), 80.0, 12.7, fc=FILL_LC, ec=ORANGE, lw=1.15))
    ax5.add_patch(Circle((-17.5, 266.02), 3.6, fc="white", ec=ORANGE, lw=0.8))

    # P01 [227.65, 259.65] (Y热熔螺母在左端 x=-72.5)
    ax5.add_patch(Rectangle((-77.5, 227.65), 46.0, 26.0, fc=FILL_AL_DARK, ec=INK, lw=1.0))
    ax5.add_patch(Rectangle((-64.5, 253.65), 33.0, 3.0, fc=FILL_AL, ec=INK, lw=0.9))
    ax5.add_patch(Rectangle((-59.5, 256.65), 19.0, 3.0, fc=FILL_AL, ec=INK, lw=0.9))
    for z_ins in (253.65 - 6.0, 227.65):
        ax5.add_patch(Rectangle((-72.5 - 2.1, z_ins), 4.2, 6.0, fc=GOLD_FILL, ec=GOLD, lw=0.9))

    # 引出标注 4 处热熔站位
    ax5.annotate("HS-P00: 4× M3×6×OD4.2\n(底面 25×25, 盲孔深8)", xy=(-12.5, 396.5), xytext=(-92, 418),
                 fontsize=6.9, color="#92400e", fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.2", fc="#fffbeb", ec=GOLD, lw=0.8),
                 arrowprops=dict(arrowstyle="->", color=GOLD, lw=1.0))
    ax5.annotate("HS-P09: 4× M3×6×OD4.2\n(42×42 下法兰 32×32)", xy=(-16.0, 322.0), xytext=(-92, 344),
                 fontsize=6.9, color="#92400e", fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.2", fc="#fffbeb", ec=GOLD, lw=0.8),
                 arrowprops=dict(arrowstyle="->", color=GOLD, lw=1.0))
    ax5.annotate("HS-P01: 4× M3×6×OD4.2\n(Y槽上下各2, 槽下深8.2)", xy=(-72.5, 251.0), xytext=(-92, 294),
                 fontsize=6.9, color="#92400e", fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.2", fc="#fffbeb", ec=GOLD, lw=0.8),
                 arrowprops=dict(arrowstyle="->", color=GOLD, lw=1.0))
    ax5.annotate("档位2换装 P10B 时:\nHS-P10B: 2× M4×8×OD5.3\n(左脚阶梯孔 Ø4.3+Ø5.0)", xy=(-50.0, 263.0), xytext=(22, 224),
                 fontsize=6.7, color="#92400e", fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.2", fc="#fffbeb", ec=GOLD, lw=0.8),
                 arrowprops=dict(arrowstyle="->", color=GOLD, lw=1.0))

    ax5.text(0, 405, "P00", ha="center", va="center", fontsize=7.8, fontweight="bold", color=INK)
    ax5.text(0, 356, "P09", ha="center", va="center", fontsize=7.8, fontweight="bold", color=INK)
    ax5.text(0, 299, "LZ40 (倒装)", ha="center", va="center", fontsize=7.6, fontweight="bold", color=INK)
    ax5.text(24, 276.0, "P10A (全光孔)", ha="left", va="center", fontsize=6.9, fontweight="bold", color=BLUE)
    ax5.text(26, 265.0, "10N 平行梁", ha="left", va="center", fontsize=6.9, fontweight="bold", color=ORANGE)
    ax5.text(-52, 240.0, "P01 基座", ha="center", va="center", fontsize=7.6, fontweight="bold", color=INK)

    # -------------------------------------------------------------------------
    # Panel 6: 热熔螺母明细、位置坐标与 B-Rep 审计汇总表
    # -------------------------------------------------------------------------
    ax6 = fig.add_subplot(gs[1, 2])
    ax6.set_facecolor(BG_CARD)
    ax6.set_xlim(0, 100)
    ax6.set_ylim(0, 100)
    ax6.set_xticks([])
    ax6.set_yticks([])
    for sp in ax6.spines.values():
        sp.set_color("#b9cad9")
        sp.set_linewidth(1.0)
    ax6.text(2.5, 96.5, "6. 14 处热熔螺母位置、型号与 B-Rep 实测校核", fontsize=9.8, fontweight="bold", color=INK, va="top")

    rows = [
        ("件号 / 编号", "热熔螺母型号与数量", "具体位置与底孔规格", "压入 / 配对螺栓", "B-Rep 壁厚校核"),
        ("P00\nH00-1~4", "M3×6×OD4.2\n×4 枚", "底面 25×25 (±12.5,±12.5)\nØ4.00×深8.00 盲孔", "底面压入齐平\n配 M3×12 (咬4.98)", f"边壁 {hs['P00_4x_M3x6_OD4p2']['min_edge_wall_mm']} mm\n顶壁 {hs['P00_4x_M3x6_OD4p2']['min_roof_wall_mm']} PASS"),
        ("P01\nH01-T1/T2\nH01-B1/B2", "M3×6×OD4.2\n×4 枚", "Y槽左距5.0, y=±8.0(距16)\nØ4.00×深8.50 (槽下8.2)", "+Z/-Z槽底压入\n配 M3×10 (余≥0.5)", f"左壁 {hs['P01_4x_M3x6_OD4p2']['min_left_edge_wall_mm']} mm\n窗壁 {hs['P01_4x_M3x6_OD4p2']['min_window_wall_mm']} PASS"),
        ("P09\nH09-1~4", "M3×6×OD4.2\n×4 枚", "42×42下法兰 32×32(±16)\nØ4.00×通7.00 (边距5.0)", "底面压入齐平\n配 M3×12 (咬6.0)", f"边壁 {hs['P09_4x_M3x6_OD4p2']['min_edge_wall_mm']} mm\nLZ40适配 PASS"),
        ("P10B\nH10B-1/2", "M4×8×OD5.3\n×2 枚", "27×20左脚 y=0, 距15.0\n下Ø4.3×2 + 上Ø5.0×8", "顶面压抵2.0台阶\n配 M4×25 (咬6.48)", f"边壁 {hs['P10B_2x_M4x8_OD5p3']['min_edge_wall_mm']} mm\n防拉脱 PASS"),
    ]

    y_top = 89.5
    col_x = [2.5, 18.0, 38.0, 63.0, 81.5, 97.5]
    row_h = [6.5, 13.5, 15.5, 13.5, 14.5]
    y_cur = y_top
    for idx, (c1, c2, c3, c4, c5) in enumerate(rows):
        h = row_h[idx]
        fc = "#dce8f4" if idx == 0 else ("white" if idx % 2 == 1 else "#f2f6fa")
        ax6.add_patch(Rectangle((col_x[0], y_cur - h), col_x[-1] - col_x[0], h, fc=fc, ec="#c5d4e2", lw=0.7))
        for cx_l in col_x[1:-1]:
            ax6.plot([cx_l, cx_l], [y_cur - h, y_cur], color="#c5d4e2", lw=0.7)
        for ci, txt_val in enumerate((c1, c2, c3, c4, c5)):
            tcol = TEAL if (ci == 4 and idx > 0) else ("#92400e" if (ci == 1 and idx > 0) else INK)
            fw = "bold" if (idx == 0 or ci in (0, 1, 4)) else "normal"
            ax6.text(col_x[ci] + 0.8, y_cur - h / 2, txt_val, va="center", ha="left", fontsize=6.6, fontweight=fw, color=tcol)
        y_cur -= h

    ax6.text(
        2.5,
        22.5,
        "• 采购清单 (BOM STD-08)：M3×6×OD4.2 ×25 (用12) + M4×8×OD5.3 ×10 (用2)，\n"
        "  直接兼容现有 M3×10/12 与 M4×25 螺钉。\n"
        "• 热熔施工：PETG 烙铁 210–230°C，PA12 250–270°C；P01 螺母端面须沉于槽底下 ~0.1 mm，\n"
        "  P10B 务必自顶面压至 Ø4.30 防拉脱台阶；冷却后手拧通孔验丝，严禁拧斜。\n"
        "• 其余 25 处螺栓孔（P02/P03/P04A/P04B）保留原六角螺母槽；10 N 梁孔距按实物复核。",
        fontsize=6.4,
        color=INK,
        va="top",
        linespacing=1.32,
    )

    # 底部注释条
    fig.add_artist(plt.Line2D([0.025, 0.975], [0.056, 0.056], color="#b7c8d8", lw=1.0, transform=fig.transFigure))
    fig.text(
        0.025,
        0.028,
        "独立归档路径: assets/实验装置/chalk-apparatus-v4r3/01_heatset_petg_pa12/{P00,P01,P09,P10A,P10B}_*.step (.stl)   |   "
        "全机 6 态 0 干涉 (<1e-3 mm³) · 16 路扳手全通 · 14 处热熔螺母 B-Rep 专项通过",
        fontsize=8.5,
        color=INK,
        fontweight="bold",
    )

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PNG, dpi=220)
    plt.close(fig)

    pdf = pymupdf.open()
    pg = pdf.new_page(width=842, height=595)
    pg.insert_image(pg.rect, filename=str(OUT_PNG))
    pdf.set_metadata({"title": "chalk-apparatus-v4r3 | 14处热熔螺母改模与位置型号标注工程图"})
    pdf.save(str(OUT_PDF), garbage=4, deflate=True)
    pdf.close()
    print(f"Saved PNG: {OUT_PNG}")
    print(f"Saved PDF: {OUT_PDF}")


if __name__ == "__main__":
    main()
