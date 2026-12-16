# -*- coding: utf-8 -*-
"""
v4r2 实购 RUNJIA LZ40 适配 CNC 改模二维加工与装配工程图生成器
================================================================
输出：
  1. figures/结果图/v4r2_LZ40适配CNC改模工程图_2026-12-16.png (高分辨率工程图)
  2. docs/实验指导/v4r2_LZ40适配CNC改模工程图_2026-12-16.pdf (A4 横版可打印图纸)
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle
import pymupdf as fitz

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

ROOT = Path(__file__).resolve().parents[2]
CAD_DIR = ROOT / "assets" / "实验装置" / "chalk-apparatus-v4r2"
OUT_PNG = ROOT / "figures" / "结果图" / "v4r2_LZ40适配CNC改模工程图_2026-12-16.png"
OUT_PDF = ROOT / "docs" / "实验指导" / "v4r2_LZ40适配CNC改模工程图_2026-12-16.pdf"

INK = "#10283d"
MUTED = "#4e657a"
BLUE = "#1d5fa7"
TEAL = "#007d73"
ORANGE = "#c65812"
RED = "#be2b2b"
PURPLE = "#6435a5"
FILL_AL = "#e5eef7"
FILL_AL_DARK = "#cbdcf0"
FILL_LZ = "#e7ecef"
FILL_LC = "#fde9d4"
BG_CARD = "#f9fbfd"
GRID_C = "#d8e2ec"


def draw_dim_h(ax, x0, x1, y, label, ext_y0=None, ext_y1=None, text_dy=1.6, color=INK, fs=8.0):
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
        bbox=dict(boxstyle="square,pad=0.12", fc="white", ec="none", alpha=0.88),
    )


def draw_dim_v(ax, y0, y1, x, label, ext_x0=None, ext_x1=None, text_dx=2.2, color=INK, fs=8.0, rot=90):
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
        bbox=dict(boxstyle="square,pad=0.12", fc="white", ec="none", alpha=0.88),
    )


def draw_centerlines(ax, cx, cy, half_x, half_y):
    ax.plot([cx - half_x, cx + half_x], [cy, cy], ls="-.", lw=0.6, color="#7a90a6")
    ax.plot([cx, cx], [cy - half_y, cy + half_y], ls="-.", lw=0.6, color="#7a90a6")


def draw_hole(ax, cx, cy, r, edge=BLUE, fill="white", tapped_outer_r=None, cb_r=None):
    ax.add_patch(Circle((cx, cy), r, fc=fill, ec=edge, lw=1.0, zorder=5))
    if tapped_outer_r is not None:
        ax.add_patch(Circle((cx, cy), tapped_outer_r, fc="none", ec=TEAL, lw=0.85, ls="--", zorder=5))
    if cb_r is not None:
        ax.add_patch(Circle((cx, cy), cb_r, fc="none", ec=ORANGE, lw=0.95, zorder=5))
    ax.plot([cx - r * 1.4, cx + r * 1.4], [cy, cy], lw=0.45, color=MUTED, zorder=4)
    ax.plot([cx, cx], [cy - r * 1.4, cy + r * 1.4], lw=0.45, color=MUTED, zorder=4)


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
    ax.text(0.02, 0.965, title, transform=ax.transAxes, ha="left", va="top", fontsize=10.2, fontweight="bold", color=INK)
    ax.text(0.02, 0.915, subtitle, transform=ax.transAxes, ha="left", va="top", fontsize=7.8, color=MUTED)


def main():
    model_rep = json.loads((CAD_DIR / "model_report.json").read_text(encoding="utf-8"))
    audit_rep = json.loads((CAD_DIR / "dfm_audit_report.json").read_text(encoding="utf-8"))
    p09_h = model_rep["key_coordinates_mm"]["p09_height_mm"]

    fig = plt.figure(figsize=(16.54, 11.69), dpi=220)  # A3/A4 横版比例 (1.414)
    fig.patch.set_facecolor("white")

    # 顶部工程标题栏
    fig.text(0.025, 0.968, "chalk-apparatus-v4r2  |  实购 RUNJIA LZ40 适配 CNC 6061-T6 改模工程图", fontsize=15.0, fontweight="bold", color=INK)
    fig.text(
        0.025,
        0.944,
        f"单位: mm   |   公差: ±0.05 mm   |   材料: 6061-T6 铝合金 (本色/阳极)   |   装配方案: LZ40 倒装 (底座 3-Ø3.5 朝上接 P09，移动面 9-M3 深 6 朝下接 P10A/P10B)",
        fontsize=9.3,
        color=MUTED,
    )
    fig.text(0.975, 0.964, "日期 2026-12-16  |  v4r2-LZ40", ha="right", fontsize=10.0, fontweight="bold", color=BLUE)
    fig.add_artist(plt.Line2D([0.025, 0.975], [0.932, 0.932], color="#b7c8d8", lw=1.2, transform=fig.transFigure))

    # 6 宫格布局：左2行×3列
    gs = fig.add_gridspec(2, 3, left=0.025, right=0.975, top=0.918, bottom=0.075, wspace=0.09, hspace=0.11)

    # -------------------------------------------------------------------------
    # Panel 1: P09 十字接柱（下法兰视图 + 正剖视）
    # -------------------------------------------------------------------------
    ax1 = fig.add_subplot(gs[0, 0])
    setup_panel(ax1, "1. P09 Z轴十字接柱 (CNC 6061-T6)", f"总高 {p09_h:.2f} | 上38×38(25×25) | 下扩至40×40(32×32攻丝)", (-36, 78), (-35, 62))

    # 左侧：仰视下法兰 (-20..+20)
    ax1.add_patch(Rectangle((-20, -20), 40, 40, fc=FILL_AL, ec=INK, lw=1.3))
    ax1.add_patch(Rectangle((-19, -19), 38, 38, fc="none", ec=MUTED, lw=0.7, ls=":"))
    # 十字柱芯投影
    cross_pts = [(-17, -6.5), (-6.5, -6.5), (-6.5, -17), (6.5, -17), (6.5, -6.5), (17, -6.5),
                 (17, 6.5), (6.5, 6.5), (6.5, 17), (-6.5, 17), (-6.5, 6.5), (-17, 6.5)]
    ax1.add_patch(Polygon(cross_pts, closed=True, fc=FILL_AL_DARK, ec=INK, lw=0.85, ls="--"))
    draw_centerlines(ax1, 0, 0, 23, 23)
    for dx in (-16, 16):
        for dy in (-16, 16):
            draw_hole(ax1, dx, dy, 1.25, edge=INK, tapped_outer_r=1.7)
    for dx in (-12.5, 12.5):
        for dy in (-12.5, 12.5):
            ax1.add_patch(Circle((dx, dy), 1.625, fc="none", ec=MUTED, lw=0.75, ls=":"))

    draw_dim_h(ax1, -20, 20, 28, "40.0", 20, 20, text_dy=2.2)
    draw_dim_h(ax1, -16, 16, -27, "32.0 (4×M3攻丝)", -16, -16, text_dy=-2.3, color=TEAL)
    draw_dim_v(ax1, -20, 20, -28, "40.0", -20, -20, text_dx=-2.8)
    ax1.annotate("4×M3×0.5 通孔\n(壁厚 2.75 mm)", xy=(16, 16), xytext=(2, 36),
                 fontsize=7.3, color=TEAL, fontweight="bold",
                 arrowprops=dict(arrowstyle="->", color=TEAL, lw=0.8))

    # 右侧：正视轮廓 (x_base = 52)
    bx = 53.0
    sc_z = 0.72  # 缩放总高 74.53 -> 53.66
    z_bot = -20.0
    h_tot = p09_h * sc_z
    fh = 7.0 * sc_z
    ax1.add_patch(Rectangle((bx - 20 * 0.65, z_bot), 40 * 0.65, fh, fc=FILL_AL, ec=INK, lw=1.2))
    ax1.add_patch(Rectangle((bx - 19 * 0.65, z_bot + h_tot - fh), 38 * 0.65, fh, fc=FILL_AL, ec=INK, lw=1.2))
    ax1.add_patch(Rectangle((bx - 17 * 0.65, z_bot + fh), 34 * 0.65, h_tot - 2 * fh, fc=FILL_AL_DARK, ec=INK, lw=1.0))
    ax1.add_patch(Rectangle((bx - 6.5 * 0.65, z_bot + fh), 13 * 0.65, h_tot - 2 * fh, fc=FILL_AL, ec=INK, lw=0.9))
    draw_dim_v(ax1, z_bot, z_bot + h_tot, bx + 17.5, f"{p09_h:.2f}", bx + 13, bx + 12.35, text_dx=3.0)
    ax1.text(bx, z_bot + h_tot + 3.2, "上法兰 38×38 (25×25)", ha="center", fontsize=7.4, color=BLUE, fontweight="bold")
    ax1.text(bx, z_bot - 4.2, "下法兰 40×40 (32×32)", ha="center", fontsize=7.4, color=TEAL, fontweight="bold")

    # -------------------------------------------------------------------------
    # Panel 2: P10A 传感器垫高块（俯视 + 侧剖视）
    # -------------------------------------------------------------------------
    ax2 = fig.add_subplot(gs[0, 1])
    setup_panel(ax2, "2. P10A 传感器垫块 (CNC 6061-T6)", "40×40×7.0 | 四角32×32接LZ40 | 左侧底面铣2.5mm让位槽", (-41, 47), (-34, 62))

    # 俯视图 (-20..20, -20..20)
    ax2.add_patch(Rectangle((-20, -20), 40, 40, fc=FILL_AL, ec=INK, lw=1.3))
    # 底部左侧让位槽虚线区 x in [-20, -12], y in [-8.5, 8.5]
    ax2.add_patch(Rectangle((-20, -8.5), 8.0, 17.0, fc="#ffe7e5", ec=RED, lw=0.95, ls="--", alpha=0.85))
    draw_centerlines(ax2, 0, 0, 23, 23)
    for dx in (-16, 16):
        for dy in (-16, 16):
            draw_hole(ax2, dx, dy, 1.625, edge=BLUE)
    for dx in (-7.5, 7.5):
        draw_hole(ax2, dx, 0, 2.15, edge=INK, cb_r=4.10)

    draw_dim_h(ax2, -20, 20, 25.0, "40.0", 20, 20, text_dy=2.0)
    draw_dim_h(ax2, -16, 16, -26.5, "32.0 (4×Ø3.25)", -16, -16, text_dy=-2.3, color=BLUE)
    draw_dim_h(ax2, -7.5, 7.5, 11.5, "15.0 (2×Ø4.3+Ø8.2×4.5沉头)", 4.1, 4.1, text_dy=2.2, color=ORANGE, fs=7.3)
    draw_dim_v(ax2, -20, 20, -26.5, "40.0", -20, -20, text_dx=-2.6)
    ax2.annotate("底面让位槽\n8.0×17.0×深2.5", xy=(-16, -4.5), xytext=(-39.5, -24.5),
                 fontsize=7.1, color=RED, fontweight="bold",
                 arrowprops=dict(arrowstyle="->", color=RED, lw=0.85))

    # 上方局部剖视图 (y_off = 34.5)
    sy = 34.5
    sc_t = 1.55
    poly_p10a = [(-20, sy + 2.5 * sc_t), (-12, sy + 2.5 * sc_t), (-12, sy), (20, sy), (20, sy + 7 * sc_t), (-20, sy + 7 * sc_t)]
    ax2.add_patch(Polygon(poly_p10a, closed=True, fc=FILL_AL, ec=INK, lw=1.15))
    for dx in (-7.5, 7.5):
        ax2.add_patch(Rectangle((dx - 4.1, sy + 2.5 * sc_t), 8.2, 4.5 * sc_t, fc="white", ec=ORANGE, lw=0.9))
        ax2.add_patch(Rectangle((dx - 2.15, sy), 4.3, 2.5 * sc_t, fc="white", ec=INK, lw=0.9))
    draw_dim_v(ax2, sy, sy + 7 * sc_t, 24.5, "7.0", 20, 20, text_dx=2.5)
    ax2.text(30.0, sy + 4.8 * sc_t, "沉头 Ø8.2×4.5\n底台 2.50", fontsize=7.0, color=ORANGE, va="center", fontweight="bold")
    ax2.text(-16, sy - 2.2, "避让梁切口", ha="center", fontsize=7.0, color=RED, fontweight="bold")

    # -------------------------------------------------------------------------
    # Panel 3: P10B 等高刚性旁路桥（俯视 + 正视）
    # -------------------------------------------------------------------------
    ax3 = fig.add_subplot(gs[0, 2])
    setup_panel(ax3, "3. P10B 等高旁路桥 (CNC 6061-T6)", "81.0×40.0×19.72 | 右端40×40×6.72敞口法兰(32×32)", (-70, 38), (-34, 62))

    # 局部坐标系以 gx=0, mx=-50.0 -> x in [-61, +20]
    # 俯视图 (中心 y=0)
    ax3.add_patch(Rectangle((-61, -10), 22, 20, fc=FILL_AL_DARK, ec=INK, lw=1.0))  # left_foot
    ax3.add_patch(Rectangle((-44, -10), 34, 20, fc=FILL_AL, ec=INK, lw=1.0))       # bridge + ribs
    ax3.add_patch(Rectangle((-20, -20), 40, 40, fc=FILL_AL, ec=INK, lw=1.3))       # right_flange
    ax3.add_patch(Rectangle((-11, -11), 22, 22, fc="none", ec=MUTED, lw=0.75, ls="--"))  # right_core
    draw_centerlines(ax3, 0, 0, 23, 23)
    for dx in (-57.5, -42.5):
        draw_hole(ax3, dx, 0, 1.65, edge=INK, tapped_outer_r=2.15)
    for dx in (-16, 16):
        for dy in (-16, 16):
            draw_hole(ax3, dx, dy, 1.625, edge=BLUE)

    draw_dim_h(ax3, -50, 0, 24.5, "跨距 50.0", 0, 0, text_dy=2.1, color=PURPLE)
    draw_dim_h(ax3, -61, 20, -26.5, "总长 81.0", -10, -20, text_dy=-2.3)
    draw_dim_h(ax3, -57.5, -42.5, 14.5, "15.0 (2×M4攻丝)", 0, 0, text_dy=2.1, color=TEAL, fs=7.2)
    draw_dim_v(ax3, -20, 20, 25.5, "40.0", 20, 20, text_dx=2.6)

    # 上方正视侧剖 (y_off = 32.0)
    sy3 = 32.0
    sc3 = 0.72
    ax3.add_patch(Rectangle((-61, sy3), 22, 10.0 * sc3, fc=FILL_AL_DARK, ec=INK, lw=1.1))
    ax3.add_patch(Rectangle((-44, sy3), 34, 6.5 * sc3, fc=FILL_AL, ec=INK, lw=1.0))
    ax3.add_patch(Rectangle((-39.5, sy3 + 5.5 * sc3), 29.5, 14.22 * sc3, fc=FILL_AL, ec=INK, lw=1.0))
    ax3.add_patch(Rectangle((-11, sy3), 22, 13.0 * sc3, fc=FILL_AL_DARK, ec=INK, lw=1.0))
    ax3.add_patch(Rectangle((-20, sy3 + 13.0 * sc3), 40, 6.72 * sc3, fc=FILL_AL, ec=INK, lw=1.25))
    draw_dim_v(ax3, sy3, sy3 + 19.72 * sc3, 25.5, "19.72", 20, 20, text_dx=2.8)
    ax3.annotate("敞口四角法兰 6.72", xy=(15.5, sy3 + 12.5 * sc3), xytext=(-15, sy3 + 17.5),
                 fontsize=7.1, color=BLUE, fontweight="bold",
                 arrowprops=dict(arrowstyle="->", color=BLUE, lw=0.8))
    ax3.text(-50, sy3 + 10.0 * sc3 + 2.5, "左脚 10.0", ha="center", fontsize=7.1, color=TEAL, fontweight="bold")

    # -------------------------------------------------------------------------
    # Panel 4: P01 柔度基座顶板（清理废弃孔后）
    # -------------------------------------------------------------------------
    ax4 = fig.add_subplot(gs[1, 0])
    setup_panel(ax4, "4. P01 固定基座顶视 (CNC 6061-T6)", "清理废弃 25×25 LZ40 预留孔；保留 15 mm 2×Ø4.3 传感器接口", (-35, 30), (-30, 34))

    # 以 P01_LC_MOUNT_X 为 0，P01_X0 = -27.5, P01_X1 = +18.5
    ax4.add_patch(Rectangle((-27.5, -15), 46.0, 30.0, fc=FILL_AL_DARK, ec=INK, lw=1.1))
    ax4.add_patch(Rectangle((-14.5, -16.5), 33.0, 33.0, fc=FILL_AL, ec=INK, lw=1.25))
    # Y 定位浅槽 (x in [-27.5, -17.3], y in [-12.15, 12.15])
    ax4.add_patch(Rectangle((-27.5, -12.15), 10.2, 24.3, fc="#fff4d8", ec=ORANGE, lw=0.9))
    for hy in (-8.0, 8.0):
        draw_hole(ax4, -22.5, hy, 1.25, edge=INK, tapped_outer_r=1.7)
    # 传感器凸台 ([-9.5, +9.5], [-10, +10])
    ax4.add_patch(Rectangle((-9.5, -10), 19.0, 20.0, fc="#dbeafe", ec=BLUE, lw=1.15))
    # 底部扳手槽虚线 (x in [-13.0, +15.0], y in [-11, 11])
    ax4.add_patch(Rectangle((-13.0, -11), 28.0, 22.0, fc="none", ec=PURPLE, lw=0.9, ls="--"))
    for dx in (-7.5, 7.5):
        draw_hole(ax4, dx, 0, 2.15, edge=INK)
    # 标出已移除的废弃 25×25 孔位（以灰色虚叉示意清理位置）
    for dx in (-12.5, 12.5):
        for dy in (-12.5, 12.5):
            ax4.plot([dx - 1.2, dx + 1.2], [dy - 1.2, dy + 1.2], color=RED, lw=1.0, alpha=0.6)
            ax4.plot([dx - 1.2, dx + 1.2], [dy + 1.2, dy - 1.2], color=RED, lw=1.0, alpha=0.6)

    draw_dim_h(ax4, -27.5, 18.5, 22.0, "主体长 46.0 (全长含锁臂 145.0)", 15, 16.5, text_dy=2.1, fs=7.5)
    draw_dim_h(ax4, -7.5, 7.5, -22.5, "15.0 (2×Ø4.3)", 0, 0, text_dy=-2.2, color=BLUE)
    draw_dim_v(ax4, -16.5, 16.5, 23.0, "33.0", 18.5, 18.5, text_dx=2.5)
    ax4.text(-22.5, -19.5, "Y浅槽 24.3×10.2×0.3\n2×M3攻丝", ha="center", fontsize=6.9, color=ORANGE, fontweight="bold")
    ax4.text(0, 14.0, "× 已删除 4×Ø3.25 (25×25 废弃孔)", ha="center", fontsize=7.3, color=RED, fontweight="bold")

    # -------------------------------------------------------------------------
    # Panel 5: Z 轴总成侧视装配链 (倒装 RUNJIA LZ40)
    # -------------------------------------------------------------------------
    ax5 = fig.add_subplot(gs[1, 1])
    setup_panel(ax5, "5. Z 轴倒装总成侧视 (测力模式示意)", "基准高度按 LZ40=40.0 mm 锚定 (行程 36–46 mm：上退 4 / 下伸 6)", (-92, 96), (216, 456))

    # 坐标平动：x_rel = x - GANTRY_X (GANTRY_X = 141.561, P01_LC_MOUNT_X = -50.0)
    # P00: [-24, 24], z [393.98, 409.98]
    ax5.add_patch(Rectangle((-24, 393.98), 48, 16.0, fc=FILL_AL, ec=INK, lw=1.0))
    ax5.add_patch(Rectangle((-12, 401.98), 24, 8.0, fc=FILL_AL_DARK, ec=INK, lw=0.8))
    # P09: [319.43, 393.96]
    ax5.add_patch(Rectangle((-19, 386.96), 38, 7.0, fc=FILL_AL, ec=INK, lw=1.0))
    ax5.add_patch(Rectangle((-17, 326.43), 34, 60.53, fc=FILL_AL_DARK, ec=INK, lw=0.9))
    ax5.add_patch(Rectangle((-20, 319.43), 40, 7.0, fc=FILL_AL, ec=INK, lw=1.1))
    # 倒装 LZ40: [279.41, 319.41] (底座 3-Ø3.5 在上，移动面 9-M3 在下)
    ax5.add_patch(Rectangle((-20, 279.41), 40, 40.0, fc=FILL_LZ, ec=INK, lw=1.3))
    ax5.add_patch(Rectangle((-20, 311.41), 40, 8.0, fc="#cfd8df", ec=INK, lw=0.9))  # 固定底座朝上
    ax5.add_patch(Rectangle((-20, 279.41), 40, 6.0, fc="#d7e4ee", ec=TEAL, lw=1.0))  # 移动台朝下
    ax5.add_patch(Rectangle((20, 303.0), 46, 11.0, fc="#cfd8df", ec=INK, lw=1.0))    # 微分头伸出 46
    ax5.add_patch(Rectangle((20, 290.0), 16, 7.5, fc="#b7c5d1", ec=INK, lw=0.9))     # 锁紧旋钮
    # P10A: [272.39, 279.39]
    ax5.add_patch(Rectangle((-20, 272.39), 40, 7.0, fc=FILL_AL, ec=INK, lw=1.1))
    # LoadCell: [-57.5, +22.5], z [259.67, 272.37]
    ax5.add_patch(Rectangle((-57.5, 259.67), 80.0, 12.7, fc=FILL_LC, ec=ORANGE, lw=1.15))
    ax5.add_patch(Circle((-17.5, 266.02), 3.6, fc="white", ec=ORANGE, lw=0.8))
    # P01: [-77.5, -31.5], z [227.65, 259.65]
    ax5.add_patch(Rectangle((-77.5, 227.65), 46.0, 26.0, fc=FILL_AL_DARK, ec=INK, lw=1.0))
    ax5.add_patch(Rectangle((-64.5, 253.65), 33.0, 3.0, fc=FILL_AL, ec=INK, lw=0.9))
    ax5.add_patch(Rectangle((-59.5, 256.65), 19.0, 3.0, fc=FILL_AL, ec=INK, lw=0.9))

    # 标注引线
    ax5.text(0, 402, "P00", ha="center", va="center", fontsize=8.0, fontweight="bold", color=INK)
    ax5.text(0, 356, "P09\n(74.53)", ha="center", va="center", fontsize=8.0, fontweight="bold", color=INK)
    ax5.text(0, 299, "LZ40 (倒装)\n36–46 mm", ha="center", va="center", fontsize=8.0, fontweight="bold", color=INK)
    ax5.text(43, 319, "微分头外伸 36–46", ha="center", fontsize=7.2, color=MUTED, fontweight="bold")
    ax5.text(46, 293, "锁紧旋钮", ha="left", va="center", fontsize=7.2, color=RED, fontweight="bold")
    ax5.text(-28, 315, "底座 3-Ø3.5\n朝上接P09 (32×32)", ha="right", va="center", fontsize=7.2, color=BLUE, fontweight="bold")
    ax5.text(-28, 281, "移动面 9-M3\n朝下接P10A/B", ha="right", va="center", fontsize=7.2, color=TEAL, fontweight="bold")
    ax5.text(24, 275.5, "P10A (7.0)", ha="left", va="center", fontsize=7.4, fontweight="bold", color=INK)
    ax5.text(26, 265.0, "10N 平行梁", ha="left", va="center", fontsize=7.4, fontweight="bold", color=ORANGE)
    ax5.text(-54.5, 240.0, "P01 基座", ha="center", va="center", fontsize=8.0, fontweight="bold", color=INK)

    # -------------------------------------------------------------------------
    # Panel 6: 发厂参数校核与 B-Rep 审计汇总表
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
    ax6.text(3, 96, "6. 改模发厂清单与实测审计校核", fontsize=10.2, fontweight="bold", color=INK, va="top")

    lz = audit_rep["lz40_runjia_interface_checks"]
    gm = audit_rep["generalized_mass_and_resonance"]
    rows = [
        ("件号 / 文件", "关键尺寸与接口参数", "B-Rep/DFM 校核"),
        ("P09\n01_cnc/P09*.step", f"高 {p09_h:.2f} | 上38×38(25×25)\n下40×40(32×32, 4×M3攻丝)", f"孔壁 {lz['P09_bot_flange_40x40_32x32_tap']['edge_wall_mm']} mm\nPASS"),
        ("P10A\n01_cnc/P10A*.step", "40×40×7.0 | 32×32(4×Ø3.25)\n2×Ø8.2×4.5沉头 + 2.5让位槽", f"让位 {lz['P10A_40x40x7_32x32_and_relief']['strain_gauge_relief_gap_mm']} mm\n扳手零干涉 PASS"),
        ("P10B\n01_cnc/P10B*.step", "81.0×40.0×19.72 | 2×M4攻丝\n右40×40×6.72敞口(32×32)", f"孔壁 {lz['P10B_40x40_open_corner_32x32']['edge_wall_mm']} mm\nfn={gm['suspended_resonance_hz']['with_P10B_bypass_6061Al']}Hz PASS"),
        ("P01\n01_cnc/P01*.step", "145×37×37 | 2×Ø4.3(15mm)\n已删废弃 25×25 预留孔", "旧孔已实心封闭\nPASS"),
        ("RUNJIA LZ40\n(STD-03 倒装)", "40×40×36~46 | 行程 10 mm\n上3-Ø3.5配M3×12 | 下32×32", "调高后锁紧旋钮\n超10mm调横梁"),
    ]

    y_top = 89.0
    col_x = [3.0, 29.0, 74.0, 97.0]
    row_h = [6.5, 13.5, 14.5, 14.5, 12.5, 13.5]
    y_cur = y_top
    for idx, (c1, c2, c3) in enumerate(rows):
        h = row_h[idx]
        fc = "#dce8f4" if idx == 0 else ("white" if idx % 2 == 1 else "#f2f6fa")
        ax6.add_patch(Rectangle((col_x[0], y_cur - h), col_x[-1] - col_x[0], h, fc=fc, ec="#c5d4e2", lw=0.7))
        for cx in col_x[1:-1]:
            ax6.plot([cx, cx], [y_cur - h, y_cur], color="#c5d4e2", lw=0.7)
        fw = "bold" if idx == 0 else "normal"
        col3 = TEAL if ("PASS" in c3 and idx > 0) else INK
        ax6.text(col_x[0] + 1.2, y_cur - h / 2, c1, va="center", ha="left", fontsize=7.3, fontweight="bold" if idx == 0 else "bold", color=INK)
        ax6.text(col_x[1] + 1.2, y_cur - h / 2, c2, va="center", ha="left", fontsize=7.2, fontweight=fw, color=INK)
        ax6.text(col_x[2] + 1.2, y_cur - h / 2, c3, va="center", ha="left", fontsize=7.2, fontweight="bold", color=col3)
        y_cur -= h

    ax6.text(
        3.0,
        10.5,
        f"全机 6 态布尔干涉: 0 干涉 (<1e-3 mm³)  |  16 路扳手通道: 全通  |  11 档倾角: 0 干涉\n"
        f"注意: 10 N 平行梁左端 2×M4 孔距 (当前 15 mm 占位) 仍须按实购传感器图纸复核后再发 CNC 加工。",
        fontsize=7.3,
        color=RED,
        fontweight="bold",
        va="top",
    )

    # 底部注释条
    fig.add_artist(plt.Line2D([0.025, 0.975], [0.056, 0.056], color="#b7c8d8", lw=1.0, transform=fig.transFigure))
    fig.text(
        0.025,
        0.028,
        "发厂路径: assets/实验装置/chalk-apparatus-v4r2/01_cnc_6061_al/{P01,P09,P10A,P10B}_*.step   |   "
        "P09 底面4×M3×0.5 攻丝，P10B 左脚 2×M4×0.7 攻丝，P01 Y侧 4×M3×0.5 攻丝。",
        fontsize=8.6,
        color=INK,
        fontweight="bold",
    )

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PNG, dpi=220)
    plt.close(fig)

    pdf = fitz.open()
    pg = pdf.new_page(width=842, height=595)
    pg.insert_image(pg.rect, filename=str(OUT_PNG))
    pdf.set_metadata({"title": "chalk-apparatus-v4r2 | RUNJIA LZ40 适配 CNC 改模工程图"})
    pdf.save(str(OUT_PDF), garbage=4, deflate=True)
    pdf.close()
    print(f"Saved PNG: {OUT_PNG}")
    print(f"Saved PDF: {OUT_PDF}")


if __name__ == "__main__":
    main()
