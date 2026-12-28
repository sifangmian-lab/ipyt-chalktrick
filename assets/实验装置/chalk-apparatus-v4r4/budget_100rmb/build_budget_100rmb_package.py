# -*- coding: utf-8 -*-
"""
chalk-apparatus-v4r4 百元极限降本制作方案 物料包与图纸一键生成脚本
====================================================================
在不修改任何既有 v4r4 文件的前提下，在 budget_100rmb/ 目录生成：
  1. 1:1 严格比例 A4 横版裁剪冲孔纸模 PDF + 预览 PNG
     - v4r4_百元版_片簧1比1裁剪冲孔纸模_A4实际大小打印.pdf
     - views_budget_01_diy_template_preview.png
  2. 两份极简快/中走丝严格 AutoCAD R12 DXF（复用 build_nested_layout_dxf_v4r4.py）+ 黑底预览 PNG
     - v4r4_百元版_极简仅S06快走丝叠切_6片.dxf (1框, 6件, 12孔)
     - v4r4_百元版_精简三组片簧快走丝叠切_11片.dxf (2框, 11件, 32孔)
     - views_budget_02_minimal_wire_edm_dxf.png
  3. 三份直用打印/外发 ZIP 压缩包（打包后逐件解压校验）
     - 01_FDM自打包_PETG_含P05P06P07塑料压板垫片.zip
     - 02_嘉立创SLA外发精件包_仅3种4件_约35元.zip
     - 03_快走丝极简片簧发厂包_备选升级.zip
  4. 百元极限降本采购清单 CSV（UTF-8-SIG，Excel 直开）
     - BOM_百元极限降本采购清单.csv
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import sys
import zipfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle
import pymupdf
from shapely.geometry import Polygon as ShpPolygon, box as shp_box

BUDGET_DIR = Path(__file__).resolve().parent
V4R4_DIR = BUDGET_DIR.parent
sys.path.insert(0, str(V4R4_DIR))

import build_nested_layout_dxf_v4r4 as nest  # noqa: E402

DIR_01 = V4R4_DIR / "01_heatset_petg_pa12"
DIR_02 = V4R4_DIR / "02_mjf_pa12"
DIR_03 = V4R4_DIR / "03_sla_tough_resin"
DIR_04 = V4R4_DIR / "04_etch_edm_sus301_blades"
DIR_OPT = V4R4_DIR / "optional_3d_backup"

A4_W, A4_H = 297.0, 210.0  # mm (landscape)


# =============================================================================
# 1. 1:1 严格比例 A4 横版裁剪与冲孔纸模 PDF + 预览 PNG
# =============================================================================
def _draw_dim_h(ax: plt.Axes, x0: float, x1: float, y: float, label: str, fs: float = 5.8, col: str = "#1d4ed8", y_ext: float | None = None) -> None:
    if y_ext is not None:
        ax.plot([x0, x0], [y_ext, y + (0.8 if y >= y_ext else -0.8)], color=col, lw=0.45, ls=":")
        ax.plot([x1, x1], [y_ext, y + (0.8 if y >= y_ext else -0.8)], color=col, lw=0.45, ls=":")
    ax.annotate("", xy=(x1, y), xytext=(x0, y), arrowprops=dict(arrowstyle="<->", color=col, lw=0.6, shrinkA=0, shrinkB=0))
    ax.text(0.5 * (x0 + x1), y + 0.7, label, color=col, fontsize=fs, ha="center", va="bottom", fontweight="bold")


def _draw_dim_v(ax: plt.Axes, y0: float, y1: float, x: float, label: str, fs: float = 5.8, col: str = "#1d4ed8", x_ext: float | None = None, side: str = "left") -> None:
    if x_ext is not None:
        dx = -0.8 if side == "left" else 0.8
        ax.plot([x_ext, x + dx], [y0, y0], color=col, lw=0.45, ls=":")
        ax.plot([x_ext, x + dx], [y1, y1], color=col, lw=0.45, ls=":")
    ax.annotate("", xy=(x, y1), xytext=(x, y0), arrowprops=dict(arrowstyle="<->", color=col, lw=0.6, shrinkA=0, shrinkB=0))
    tx = x - 1.0 if side == "left" else x + 1.0
    ha = "right" if side == "left" else "left"
    ax.text(tx, 0.5 * (y0 + y1), label, color=col, fontsize=fs, ha=ha, va="center", rotation=90, fontweight="bold")


def _draw_crosshair(ax: plt.Axes, cx: float, cy: float, r: float, col_circle: str = "#dc2626", col_cross: str = "#475569") -> None:
    ax.add_patch(Circle((cx, cy), r, fill=False, edgecolor=col_circle, linewidth=0.75, zorder=5))
    ext = r + 1.2
    ax.plot([cx - ext, cx + ext], [cy, cy], color=col_cross, lw=0.4, zorder=4)
    ax.plot([cx, cx], [cy - ext, cy + ext], color=col_cross, lw=0.4, zorder=4)
    ax.plot([cx], [cy], marker="+", markersize=2.2, color=col_circle, mew=0.5, zorder=6)


def build_diy_template_pdf(out_pdf: Path, out_png: Path) -> dict[str, float]:
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    # 绝对禁止 bbox_inches='tight'，确保 1:1 严格物理毫米输出
    fig = plt.figure(figsize=(A4_W / 25.4, A4_H / 25.4), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.set_xlim(0.0, A4_W)
    ax.set_ylim(0.0, A4_H)
    ax.set_aspect("equal")
    ax.axis("off")

    # 外边界细线与裁剪角标
    ax.add_patch(Rectangle((5.0, 5.0), A4_W - 10.0, A4_H - 10.0, fill=False, edgecolor="#cbd5e1", lw=0.5))

    # 顶部标题条
    ax.add_patch(Rectangle((8.0, 189.0), 281.0, 13.0, facecolor="#16365c", edgecolor="none"))
    ax.text(13.0, 197.2, "chalk-apparatus-v4r4 百元极限降本版（A 轨）· 三向片簧 1:1 裁剪与冲孔纸模", color="#FFFFFF", fontsize=11.5, fontweight="bold", va="center")
    ax.text(13.0, 192.1, "警告：打印必须选【实际大小 / 100% 缩放】，严禁勾选“适应页面”！裁剪前先用钢直尺核验左上校准尺（严格 100.0 × 20.0 mm）", color="#fde68a", fontsize=7.6, fontweight="bold", va="center")
    ax.add_patch(FancyBboxPatch((246.0, 191.5), 39.0, 8.0, boxstyle="round,pad=0.3,rounding_size=1.2", facecolor="#dc2626", edgecolor="none"))
    ax.text(265.5, 195.5, "A4 横版 · 1:1 mm", color="#FFFFFF", fontsize=7.8, fontweight="bold", ha="center", va="center")

    # 1) 双轴 100.0 × 20.0 mm 实测校准尺
    rx0, ry0 = 12.0, 165.0
    ax.add_patch(Rectangle((rx0, ry0), 100.0, 20.0, facecolor="#f8fafc", edgecolor="#0f172a", lw=0.85))
    for mm in range(0, 101, 5):
        tx = rx0 + mm
        is_maj = (mm % 10 == 0)
        h_tk = 5.5 if is_maj else 3.0
        ax.plot([tx, tx], [ry0, ry0 + h_tk], color="#0f172a", lw=0.75 if is_maj else 0.45)
        ax.plot([tx, tx], [ry0 + 20.0, ry0 + 20.0 - (3.5 if is_maj else 2.0)], color="#0f172a", lw=0.6 if is_maj else 0.4)
        if is_maj:
            lbl_x = tx + (0.8 if mm == 0 else (-0.8 if mm == 100 else 0.0))
            lbl_ha = "left" if mm == 0 else ("right" if mm == 100 else "center")
            ax.text(lbl_x, ry0 + 6.4, f"{mm}", fontsize=5.2, ha=lbl_ha, va="bottom", color="#0f172a")
    for mm in (0, 5, 10, 15, 20):
        ty = ry0 + mm
        w_tk = 3.5 if mm % 10 == 0 else 2.0
        ax.plot([rx0, rx0 + w_tk], [ty, ty], color="#0f172a", lw=0.6)
        ax.plot([rx0 + 100.0, rx0 + 100.0 - w_tk], [ty, ty], color="#0f172a", lw=0.6)
    ax.text(rx0 + 50.0, ry0 + 13.0, "打印校准尺：100.0 × 20.0 mm（误差须 ≤ ±0.3 mm）", fontsize=6.6, fontweight="bold", ha="center", va="center", color="#b91c1c")
    ax.text(rx0 + 102.0, ry0 + 10.0, "20 mm", fontsize=5.2, ha="left", va="center", rotation=90, color="#0f172a")

    # 顶部右侧物料与防坑提示框
    ax.add_patch(Rectangle((121.0, 165.0), 165.0, 20.0, facecolor="#fefce8", edgecolor="#ca8a04", lw=0.75))
    ax.text(124.5, 181.2, "钢带采购与裁剪要点（全部必须选 SUS301-EH 全硬冷轧精密不锈钢弹簧带，HV ≥ 430）", fontsize=6.8, fontweight="bold", color="#854d0e", va="center")
    ax.text(124.5, 176.2, "• 0.12 mm 厚钢带（宽 ≥ 25 mm, 买 0.5–1 m）：用于剪 X (68×24×4片) + θ (33×9×8片)，与打印纸双面胶贴合后剪冲", fontsize=6.0, color="#1e293b", va="center")
    ax.text(124.5, 171.7, "• 0.50 mm 厚 × 12.0 mm 宽钢带（买 0.5 m；塞尺片 12.7 mm 亦可）：仅按 70 mm 长度直剪 Y (4片)，免打孔！", fontsize=6.0, color="#1e293b", va="center")
    ax.text(124.5, 167.3, "• 轧制方向：所有片簧钢带轧向必须平行长边（→ X 水平方向）；冲孔直径推荐 Ø3.5 mm（或 Ø3.2 mm 轻扩），去毛刺压平", fontsize=6.0, color="#b91c1c", fontweight="bold", va="center")

    # 2) 区 1：X 片簧 68.0 × 24.0 × 0.12 mm × 4（替代 S04）
    ax.add_patch(Rectangle((10.0, 88.0), 156.0, 72.0, facecolor="#f8fafc", edgecolor="#334155", lw=0.8, ls="--"))
    ax.text(14.0, 155.8, "区 1｜X 片簧（替代 S04）：68.0 × 24.0 × 0.12 mm × 4 片（2用 2备）   理论 kx = 147.74 N/m", fontsize=7.0, fontweight="bold", color="#0f172a", va="center")
    ax.text(14.0, 151.3, "纯矩形零狗骨头 · 四角 Ø3.5 mm 冲孔（孔距 58.0 × 16.0 mm，距端 5.0 mm，距边 4.0 mm） · 落入 P02/P03 的 24.4 mm 浅槽", fontsize=5.8, color="#475569", va="center")

    x_cols = [17.0, 91.0]
    x_rows = [92.5, 121.0]
    for r_i, y0 in enumerate(x_rows):
        for c_i, x0 in enumerate(x_cols):
            idx = (1 - r_i) * 2 + c_i + 1
            ax.add_patch(Rectangle((x0, y0), 68.0, 24.0, facecolor="#FFFFFF", edgecolor="#000000", lw=0.95, zorder=3))
            # 有效工作区参考淡虚线（仅指示，不剪）
            ax.plot([x0 + 10.0, x0 + 10.0], [y0, y0 + 24.0], color="#94a3b8", lw=0.35, ls=":", zorder=2)
            ax.plot([x0 + 58.0, x0 + 58.0], [y0, y0 + 24.0], color="#94a3b8", lw=0.35, ls=":", zorder=2)
            holes = [(x0 + 5.0, y0 + 4.0), (x0 + 5.0, y0 + 20.0), (x0 + 63.0, y0 + 4.0), (x0 + 63.0, y0 + 20.0)]
            for hx, hy in holes:
                _draw_crosshair(ax, hx, hy, 1.75)
            ax.text(x0 + 34.0, y0 + 14.0, f"X-{idx}  68×24×0.12", fontsize=6.4, fontweight="bold", ha="center", va="center", color="#0f172a")
            ax.annotate("", xy=(x0 + 49.0, y0 + 8.5), xytext=(x0 + 19.0, y0 + 8.5), arrowprops=dict(arrowstyle="->", color="#0284c7", lw=0.8))
            ax.text(x0 + 34.0, y0 + 6.4, "轧制方向 → X（长边）", fontsize=5.2, color="#0284c7", ha="center", va="top")

            # 在左上首件标注精确尺寸
            if idx == 1:
                _draw_dim_h(ax, x0, x0 + 68.0, y0 - 2.6, "68.0", fs=5.2, y_ext=y0)
                _draw_dim_h(ax, x0 + 5.0, x0 + 63.0, y0 + 25.0, "孔距 58.0 (端距 5.0)", fs=4.9, y_ext=y0 + 24.0)
                _draw_dim_v(ax, y0, y0 + 24.0, x0 - 2.6, "24.0", fs=5.2, x_ext=x0, side="left")
                _draw_dim_v(ax, y0 + 4.0, y0 + 20.0, x0 + 70.0, "16.0", fs=4.8, x_ext=x0 + 68.0, side="right")

    # 3) 区 2：θ 片簧 33.0 × 9.0 × 0.12 mm × 8（替代 S06）
    ax.add_patch(Rectangle((10.0, 12.0), 156.0, 71.0, facecolor="#f8fafc", edgecolor="#334155", lw=0.8, ls="--"))
    ax.text(14.0, 78.6, "区 2｜θ 交叉片簧（替代 S06）：33.0 × 9.0 × 0.12 mm × 8 片（4用 4备）   理论 kθ = 0.0681 N·m/rad", fontsize=7.0, fontweight="bold", color="#0f172a", va="center")
    ax.text(14.0, 74.1, "与区 1 同卷 0.12 mm 钢带 · 双端 Ø3.5 mm 冲孔（孔距 24.0 mm，端距 4.5 mm，侧壁 2.75 mm） · 直配 9.40 mm 槽", fontsize=5.8, color="#475569", va="center")

    th_cols = [16.5, 55.5]
    th_rows = [18.5, 31.0, 43.5, 56.0]
    for r_i, y0 in enumerate(th_rows):
        for c_i, x0 in enumerate(th_cols):
            idx = (3 - r_i) * 2 + c_i + 1
            ax.add_patch(Rectangle((x0, y0), 33.0, 9.0, facecolor="#FFFFFF", edgecolor="#000000", lw=0.95, zorder=3))
            ax.plot([x0 + 9.0, x0 + 9.0], [y0, y0 + 9.0], color="#94a3b8", lw=0.35, ls=":", zorder=2)
            ax.plot([x0 + 24.0, x0 + 24.0], [y0, y0 + 9.0], color="#94a3b8", lw=0.35, ls=":", zorder=2)
            _draw_crosshair(ax, x0 + 4.5, y0 + 4.5, 1.75)
            _draw_crosshair(ax, x0 + 28.5, y0 + 4.5, 1.75)
            ax.text(x0 + 16.5, y0 + 4.5, f"θ-{idx}  33×9", fontsize=5.3, fontweight="bold", ha="center", va="center", color="#0f172a")
            if idx == 1:
                _draw_dim_h(ax, x0 + 4.5, x0 + 28.5, y0 + 10.2, "孔距 24.0 (端 4.5)", fs=4.7, y_ext=y0 + 9.0)
                _draw_dim_v(ax, y0, y0 + 9.0, x0 - 2.3, "9.0", fs=4.8, x_ext=x0, side="left")
            if idx == 2:
                _draw_dim_h(ax, x0, x0 + 33.0, y0 + 10.2, "总长 33.0 (轧向→)", fs=4.7, y_ext=y0 + 9.0)

    # 区 2 右侧：DIY 冲剪步骤说明卡
    ax.add_patch(Rectangle((94.0, 18.0), 67.5, 51.0, facecolor="#eff6ff", edgecolor="#2563eb", lw=0.7))
    ax.text(97.0, 64.5, "0.12 mm 钢带剪冲实操 5 步", fontsize=6.6, fontweight="bold", color="#1e3a8a", va="center")
    steps = [
        "1. 将纸模用固体胶/双面胶贴平于",
        "   SUS301-EH 0.12 mm 钢带表面，",
        "   确认纸模 X 方向沿钢带轧向。",
        "2. 先在木垫块上用样冲轻点全部",
        "   红圈十字中心，再用 Ø3.5 mm",
        "   打孔钳/冲子垂直冲孔（或夹在",
        "   两块废木板间用 Ø3.5 钻头钻）。",
        "3. 用直铁皮剪/精密剪刀沿黑实线",
        "   外框一次直剪，切勿来回反复折弯。",
        "4. 酒精撕去纸模，用 800# 细砂纸",
        "   平压在玻璃板上轻倒毛刺，严禁",
        "   搓折出死褶。",
        "5. 四片 θ 簧测宽配对装入 9.4 mm 槽；",
        "   装完必用砝码标定 kx / ky / kθ。",
    ]
    for k, line in enumerate(steps):
        ax.text(96.5, 59.3 - k * 3.0, line, fontsize=5.35, color="#1e293b", va="center")

    # 4) 区 3：Y 片簧 70.0 × 12.0 × 0.50 mm × 4（免打孔直条）+ 夹持示意图
    ax.add_patch(Rectangle((171.0, 12.0), 115.0, 148.0, facecolor="#f8fafc", edgecolor="#334155", lw=0.8, ls="--"))
    ax.text(175.0, 155.8, "区 3｜Y 片簧（替代 S02）：70.0 × 12.0 × 0.50 mm × 4（免打孔！）", fontsize=6.7, fontweight="bold", color="#0f172a", va="center")
    ax.text(175.0, 151.3, "理论 ky = 4728 N/m（12.7 mm 塞尺片约 5004 N/m） · 2用 2备", fontsize=5.7, color="#475569", va="center")

    y_x0 = 193.5
    y_rows = [85.0, 102.0, 119.0, 136.0]
    for k, yy in enumerate(y_rows):
        idx = 4 - k
        ax.add_patch(Rectangle((y_x0, yy), 70.0, 12.0, facecolor="#FFFFFF", edgecolor="#000000", lw=0.95, zorder=3))
        ax.plot([y_x0 + 10.0, y_x0 + 10.0], [yy, yy + 12.0], color="#94a3b8", lw=0.35, ls=":", zorder=2)
        ax.plot([y_x0 + 60.0, y_x0 + 60.0], [yy, yy + 12.0], color="#94a3b8", lw=0.35, ls=":", zorder=2)
        ax.text(y_x0 + 35.0, yy + 6.8, f"Y-{idx}  70.0×12.0×0.50（免打孔）", fontsize=5.9, fontweight="bold", ha="center", va="center", color="#0f172a")
        ax.text(y_x0 + 35.0, yy + 2.8, "→ X 轧向沿长边（直剪即可）", fontsize=4.8, ha="center", va="center", color="#0284c7")
        if idx == 1:
            _draw_dim_h(ax, y_x0, y_x0 + 70.0, yy - 2.6, "总长 70.0（工作跨距 50.0）", fs=4.9, y_ext=yy)
            _draw_dim_v(ax, yy, yy + 12.0, y_x0 - 2.6, "12.0", fs=4.9, x_ext=y_x0, side="left")

    # 1:1 放大示意：Y 端免打孔夹装与 0.50 mm 找平垫圈布局（清晰标注，标明放大2×）
    ax.add_patch(Rectangle((175.0, 16.5), 107.0, 61.5, facecolor="#fff7ed", edgecolor="#ea580c", lw=0.75))
    ax.text(178.5, 73.8, "关键防弯装配图：Y 免打孔夹持端（示意图放大 2×）", fontsize=6.4, fontweight="bold", color="#9a3412", va="center")
    # 放大 2×: 实际 10×24.4 mm -> 图上 20×48.8 mm
    sc = 2.0
    cx_d, cy_d = 203.0, 44.0
    pk_w, pk_h = 10.0 * sc, 24.4 * sc
    ax.add_patch(Rectangle((cx_d - pk_w / 2, cy_d - pk_h / 2), pk_w, pk_h, facecolor="#e2e8f0", edgecolor="#475569", lw=0.7, ls="--"))
    # 12 mm 钢带 (宽 12*sc)
    st_h = 12.0 * sc
    ax.add_patch(Rectangle((cx_d - pk_w / 2 - 2.0, cy_d - st_h / 2), pk_w + 15.0, st_h, facecolor="#cbd5e1", edgecolor="#0f172a", lw=0.9))
    ax.text(cx_d + pk_w / 2 + 1.5, cy_d, "0.50mm\n钢带", fontsize=4.8, ha="left", va="center", color="#0f172a", fontweight="bold")
    # 两颗 M3 螺钉 (y=±8 mm) + D 形磨边 M3×0.50 mm 找平垫圈 (精确圆-弦截断)
    for sy in (-8.0, 8.0):
        yc = cy_d + sy * sc
        r_w = 3.5 * sc
        d_flat = 1.8 * sc  # 靠钢带侧截平留 1.8 mm（距 12 mm 钢带边缘留 0.2 mm）
        a_cut = math.asin(d_flat / r_w)
        if sy > 0:
            # 保留 y >= yc - d_flat（即角 -a_cut 逆时针到 pi + a_cut）
            angles = [-a_cut + (math.pi + 2.0 * a_cut) * (k / 48.0) for k in range(49)]
        else:
            # 保留 y <= yc + d_flat（即角 pi - a_cut 逆时针到 2*pi + a_cut）
            angles = [math.pi - a_cut + (math.pi + 2.0 * a_cut) * (k / 48.0) for k in range(49)]
        pts = [(cx_d + r_w * math.cos(a), yc + r_w * math.sin(a)) for a in angles]
        ax.add_patch(Polygon(pts, closed=True, facecolor="#fde047", edgecolor="#a16207", lw=0.75, zorder=4))
        ax.add_patch(Circle((cx_d, yc), 1.625 * sc, facecolor="#FFFFFF", edgecolor="#dc2626", lw=0.8, zorder=5))
        ax.plot([cx_d - 2.2, cx_d + 2.2], [yc, yc], color="#dc2626", lw=0.45, zorder=6)
        ax.plot([cx_d, cx_d], [yc - 2.2, yc + 2.2], color="#dc2626", lw=0.45, zorder=6)
    ax.text(230.0, 62.5, "① M3 螺距 16.0 mm", fontsize=5.3, color="#1e293b", va="center", fontweight="bold")
    ax.text(230.0, 56.5, "   螺杆净空 13.0 mm", fontsize=5.2, color="#1e293b", va="center")
    ax.text(230.0, 50.5, "   钢带 12.0 mm 每边留 0.5 mm", fontsize=5.0, color="#0284c7", va="center")
    ax.text(230.0, 42.5, "② 黄色 = D形磨平垫圈", fontsize=5.3, color="#854d0e", va="center", fontweight="bold")
    ax.text(230.0, 37.0, "   用 M3×0.50 不锈钢垫圈", fontsize=5.0, color="#1e293b", va="center")
    ax.text(230.0, 32.0, "   靠钢带侧磨/剪平 1.5 mm", fontsize=5.0, color="#1e293b", va="center")
    ax.text(230.0, 27.0, "   防止 P05 塑料压板压弯！", fontsize=5.0, color="#b91c1c", va="center", fontweight="bold")
    ax.text(230.0, 21.0, "③ 夹面可贴极薄细砂纸防滑", fontsize=5.0, color="#475569", va="center")

    # 底部页脚
    ax.text(14.0, 7.6, "项目：粉笔虚线 (ipyt-chalktrick) · chalk-apparatus-v4r4 百元极限降本版（零改 CAD）", fontsize=5.6, color="#64748b", va="center")
    ax.text(283.0, 7.6, "验证基线：TrackA_DIY_G2a_m5deg 已通过 v4_model.py 闭环复核", fontsize=5.6, color="#64748b", ha="right", va="center")

    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    # 严禁 bbox_inches='tight' !
    fig.savefig(out_pdf, format="pdf")
    fig.savefig(out_png, format="png", dpi=220, facecolor="#FFFFFF")
    plt.close(fig)

    # 使用 PyMuPDF 严格核验物理页面尺寸
    doc = pymupdf.open(out_pdf)
    assert doc.page_count == 1, f"纸模 PDF 页数异常: {doc.page_count}"
    rect = doc[0].rect
    w_mm = rect.width * 25.4 / 72.0
    h_mm = rect.height * 25.4 / 72.0
    doc.close()
    assert abs(w_mm - A4_W) < 0.5 and abs(h_mm - A4_H) < 0.5, f"PDF 物理尺寸偏差: {w_mm:.2f}×{h_mm:.2f} mm"
    return {"pages": 1, "width_mm": round(w_mm, 2), "height_mm": round(h_mm, 2)}


# =============================================================================
# 2. 两份极简快/中走丝严格 AutoCAD R12 DXF + 黑底双面板预览 PNG
# =============================================================================
def _verify_nested_any_frames(
    dxf_path: Path,
    expected_frames: int,
    expected_parts: int,
    expected_holes: int,
    parts_src: dict,
    expected_counts: dict[str, int],
) -> dict:
    """兼容 1 框及以上（避开 build_nested_layout_dxf_v4r4.verify_nested_dxf 的 1 框 min() 空序列异常）。"""
    if expected_frames >= 2:
        return nest.verify_nested_dxf(dxf_path, expected_frames, expected_parts, expected_holes, parts_src, expected_counts)

    parsed = nest.parse_nested_dxf_gbk(dxf_path)
    hdr = parsed["header"]
    assert hdr.get("$ACADVER") == "AC1009"
    assert hdr.get("$DWGCODEPAGE") == "ANSI_936"
    assert hdr.get("$MEASUREMENT") == "1"
    assert parsed["has_blocks"] and "CONTINUOUS" in parsed["ltypes"] and "STANDARD" in parsed["styles"]
    for req_layer, req_col in (("0", 7), ("CUT_OUTER", 7), ("CUT_HOLES", 7), ("SHEET_FRAME", 4), ("MATERIAL_LABEL", 7)):
        assert parsed["layers"].get(req_layer) == req_col

    frame_polys = [p for p in parsed["polylines"] if p["layer"] == "SHEET_FRAME"]
    outer_polys = [p for p in parsed["polylines"] if p["layer"] == "CUT_OUTER"]
    hole_circs = [c for c in parsed["circles"] if c["layer"] == "CUT_HOLES"]
    label_texts = [t for t in parsed["texts"] if t["layer"] == "MATERIAL_LABEL"]
    assert len(frame_polys) == expected_frames == len(label_texts)
    assert len(outer_polys) == expected_parts
    assert len(hole_circs) == expected_holes
    assert all(p["flag"] == 1 for p in frame_polys + outer_polys)

    frame_shps = [ShpPolygon(nest.sample_polyline_points(fp["verts"], 1)) for fp in frame_polys]
    part_shps = [ShpPolygon(nest.sample_polyline_points(op["verts"], 64)) for op in outer_polys]
    part_bboxes = [nest.poly_exact_extents(op["verts"]) for op in outer_polys]
    assert all(sp.is_valid and sp.area > 0 for sp in part_shps)

    net_area_dxf = sum(sp.area for sp in part_shps) - sum(math.pi * c["r"] ** 2 for c in hole_circs)
    net_area_expected = sum(parts_src[pid]["net_area"] * qty for pid, qty in expected_counts.items())
    area_rel_err = abs(net_area_dxf - net_area_expected) / max(net_area_expected, 1e-9)
    assert area_rel_err < 1e-6

    min_margin = 1e9
    for sp, bb in zip(part_shps, part_bboxes):
        assert frame_shps[0].contains(sp)
        fb = frame_shps[0].bounds
        margin = min(bb[0] - fb[0], bb[1] - fb[1], fb[2] - bb[2], fb[3] - bb[3])
        min_margin = min(min_margin, margin)
        assert margin >= nest.FRAME_MARGIN - 0.05
        assert (bb[2] - bb[0]) > (bb[3] - bb[1])

    min_pair_dist = min(
        part_shps[i].distance(part_shps[j])
        for i in range(len(part_shps))
        for j in range(i + 1, len(part_shps))
    )
    assert min_pair_dist >= nest.PART_GAP - 0.05
    for c in hole_circs:
        cpt = shp_box(c["cx"] - c["r"], c["cy"] - c["r"], c["cx"] + c["r"], c["cy"] + c["r"])
        assert any(sp.contains(cpt.centroid) for sp in part_shps)

    return {
        "file": dxf_path.name,
        "frames": 1,
        "parts": len(outer_polys),
        "holes": len(hole_circs),
        "area_rel_err": float(f"{area_rel_err:.2e}"),
        "net_area_mm2": round(net_area_dxf, 4),
        "min_frame_margin_mm": round(min_margin, 3),
        "min_part_gap_mm": round(min_pair_dist, 3),
        "min_col_gap_mm": None,
        "min_text_gap_mm": None,
        "parsed": parsed,
    }


def build_minimal_wire_edm_dxfs() -> tuple[dict, dict, Path]:
    parts_src = {pid: nest.parse_single_part_dxf(nest.PART_FILES[pid]) for pid in ("S02", "S04", "S06")}

    cols_s06 = [
        nest.build_column_spec("SUS301-EH全硬0.15MM", "stack_y", [("S06", 3, 2)], parts_src),
    ]
    counts_s06 = {"S06": 6}
    dxf_s06 = BUDGET_DIR / "v4r4_百元版_极简仅S06快走丝叠切_6片.dxf"
    nest.write_nested_r12_dxf(dxf_s06, cols_s06, parts_src)
    res_s06 = _verify_nested_any_frames(dxf_s06, 1, 6, 12, parts_src, counts_s06)

    cols_3b = [
        nest.build_column_spec("SUS301-EH全硬0.15MM", "stack_y", [("S06", 3, 2), ("S04", 1, 3)], parts_src),
        nest.build_column_spec("SUS301-EH全硬0.50MM", "stack_y", [("S02", 1, 2)], parts_src),
    ]
    counts_3b = {"S06": 6, "S04": 3, "S02": 2}
    dxf_3b = BUDGET_DIR / "v4r4_百元版_精简三组片簧快走丝叠切_11片.dxf"
    nest.write_nested_r12_dxf(dxf_3b, cols_3b, parts_src)
    res_3b = _verify_nested_any_frames(dxf_3b, 2, 11, 32, parts_src, counts_3b)

    # 双面板 AutoCAD 风格预览图
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    fig = plt.figure(figsize=(14.5, 6.4), dpi=200)
    fig.patch.set_facecolor("#181d23")
    ax1 = fig.add_axes([0.04, 0.11, 0.42, 0.74])
    ax2 = fig.add_axes([0.51, 0.11, 0.45, 0.74])
    fig.text(
        0.5,
        0.935,
        "v4r4 百元降本方案 · 备选 B/C 轨极简快走丝叠切严格 R12 DXF（1:1 mm / 仅裁减数量与删 H01-H03）",
        color="#F1F5F9",
        fontsize=11.8,
        fontweight="bold",
        ha="center",
        va="center",
    )
    nest._render_panel(
        ax1,
        res_s06["parsed"],
        f"B 轨：极简仅 S06（1框 {cols_s06[0]['frame_w']:.0f}×{cols_s06[0]['frame_h']:.0f} · 6件 · 12孔）",
    )
    nest._render_panel(
        ax2,
        res_3b["parsed"],
        f"C 轨：精简三组片簧（2框 11件 · 32孔 · S04×3+S06×6+S02×2）",
    )
    fig.text(
        0.5,
        0.04,
        "青框(SHEET_FRAME)=材质分组外框(不切割)  ｜  白线(CUT_OUTER/CUT_HOLES)=切穿轮廓与通孔  ｜  片簧长边均沿 X 轴水平轧向，严禁自动排版旋转！",
        color="#94A3B8",
        fontsize=8.4,
        ha="center",
        va="center",
    )
    out_png = BUDGET_DIR / "views_budget_02_minimal_wire_edm_dxf.png"
    fig.savefig(out_png, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    return res_s06, res_3b, out_png


# =============================================================================
# 3. 三份直用打印 / 外发 ZIP 压缩包
# =============================================================================
def _verify_zip(zip_path: Path, expected_count: int) -> list[str]:
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad = zf.testzip()
        assert bad is None, f"{zip_path.name} CRC 损坏: {bad}"
        infos = [i for i in zf.infolist() if not i.is_dir()]
        assert len(infos) == expected_count, f"{zip_path.name} 文件数 {len(infos)} != {expected_count}"
        for inf in infos:
            assert inf.file_size > 0, f"{zip_path.name} 空文件: {inf.filename}"
        return [i.filename for i in infos]


def build_three_zips(dxf_s06: Path, dxf_3b: Path) -> dict[str, dict]:
    mr = json.loads((V4R4_DIR / "model_report.json").read_text(encoding="utf-8"))
    pm = mr["parts_metrics"]
    om = mr["optional_backup_metrics"]

    # --- ZIP 1: FDM 自打包 ---
    z1 = BUDGET_DIR / "01_FDM自打包_PETG_含P05P06P07塑料压板垫片.zip"
    fdm_list = [
        (DIR_01 / "P00_gantry_z_adapter.stl", 1, "5壁/60-80%填充", "底面 4×Ø4.0×8.0 热熔 M3×6×OD4.2"),
        (DIR_01 / "P01_flexure_base_mount.stl", 1, "5壁/80%填充", "Y槽 24.6×10.4 + 4×Ø4.0×9.2 热熔 M3×6×OD4.2（无左窗）"),
        (DIR_01 / "P09_z_column_spacer.stl", 1, "5壁/60-80%填充", "下法兰 42×42 四角 Ø4.0 通孔热熔 M3×6×OD4.2"),
        (DIR_01 / "P10A_loadcell_top_spacer.stl", 1, "5壁/100%实心", "全光孔免热熔；装配 M4 必垫窄平垫防压塌 2.5 mm 台阶"),
        (DIR_01 / "P10B_loadcell_rigid_bypass.stl", 1, "5壁/80-100%填充", "左脚 2×阶梯孔自顶面压入 M4×8×OD5.3 抵住 2 mm 台阶"),
        (DIR_02 / "P02_flexure_mid_bridge.stl", 1, "层高0.12-0.16 / 4-5壁 / 60-80%", "树状支撑，彻底清净 8×M3+1×M4 螺母槽与 2.1 mm 锁止槽"),
        (DIR_02 / "P03_flexure_floating_stage.stl", 1, "层高0.12-0.16 / 4-5壁 / 60-80%", "树状支撑，彻底清净 8×M3+1×M4 螺母槽与 9.4 mm 浅槽"),
        (DIR_02 / "P08_blackboard_corner_clamp.stl", 4, "4壁/80%填充", "配 ~0.48 mm 硬垫+软垫限位控压，禁强拧贴底"),
        (DIR_OPT / "P05_clamp_plate_XY.stl", 10, "层高0.12-0.16 / 100%实心", "取代 H01 (8用2备)；螺钉头下各垫 1 枚 M3 大平垫圈"),
        (DIR_OPT / "P06_clamp_plate_theta.stl", 10, "层高0.12-0.16 / 100%实心", "取代 H02 (8用2备)；螺钉头下各垫 1 枚 M3 大平垫圈"),
        (DIR_OPT / "P07_lock_u_shim_2mm.stl", 5, "层高0.12 / 100%实心", "取代 H03 (3用2备)；按实测槽宽微调 Z 缩放控厚 1.95-2.00 mm"),
    ]
    fdm_vol = sum(
        (float(pm[p.stem]["volume_mm3"]) if p.stem in pm else float(om[p.stem]["volume_mm3"])) * qty
        for p, qty, _, _ in fdm_list
    ) / 1000.0
    fdm_txt = [
        "======================================================================",
        "  v4r4 百元极限降本版 · FDM 自打印件切片参数与数量清单（PETG/PLA+）",
        "======================================================================",
        f"合计实心总体积：{fdm_vol:.2f} cm³（80% 填充约 {fdm_vol*1.12:.0f} g，含支撑约 300–330 g，耗材成本约 ¥18–22）",
        "通用参数：PETG（优先）或 PLA+，喷嘴 0.4 mm，层高 0.16 mm（P02/P03/P05/P06/P07 推荐 0.12–0.16 mm），",
        "          墙圈数 ≥ 5（或壁厚 ≥ 2.0 mm），象脚补偿 0.15 mm，严禁开启过大水平扩张。",
        "",
        "打印数量与专项说明：",
    ]
    for p, qty, slc, note in fdm_list:
        fdm_txt.append(f"  - {p.name:36s} ×{qty:2d} | {slc} | {note}")
    fdm_txt.extend([
        "",
        "【防坑提示】",
        "1. P02 / P03 切片启用树状/有机支撑，拆完后用小一字批与 M3/M4 螺母逐槽试插，确保螺母平贴到底。",
        "2. P05 / P06 为塑料压板，紧固 M3×10 时螺钉头下必须各加 1 枚 M3 大平垫圈分散压力；",
        "   A 轨免孔 Y 片簧 (12×0.50 mm) 在两颗 M3 螺钉处还须加 D 形磨平 M3×0.50 mm 找平垫圈。",
        "3. P07 装入 2.10 mm 滑槽前先用卡尺测厚：>2.00 mm 砂平或 Z 轴缩放到 95%；<1.90 mm 可加厚到 102%。",
        "4. 无自备 FDM 时可打包本 ZIP 去学校创客空间/拼单代打（注意 P02/P03 选 0.16 mm 精度）。",
        "",
    ])
    with zipfile.ZipFile(z1, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p, _, _, _ in fdm_list:
            zf.write(p, arcname=p.name)
        zf.writestr("FDM切片参数与打印数量清单.txt", "\r\n".join(fdm_txt).encode("utf-8-sig"))
    z1_files = _verify_zip(z1, len(fdm_list) + 1)

    # --- ZIP 2: 嘉立创 SLA 外发精件包 ---
    z2 = BUDGET_DIR / "02_嘉立创SLA外发精件包_仅3种4件_约35元.zip"
    sla_files = [
        DIR_02 / "P04A_theta_hinge_rotor.step",
        DIR_02 / "P04A_theta_hinge_rotor.stl",
        DIR_02 / "P04B_swivel_chalk_holder.step",
        DIR_02 / "P04B_swivel_chalk_holder.stl",
        DIR_03 / "P04C_collet_taper_8to11mm.step",
        DIR_03 / "P04C_collet_taper_8to11mm.stl",
    ]
    sla_vol = (
        float(pm["P04A_theta_hinge_rotor"]["volume_mm3"])
        + float(pm["P04B_swivel_chalk_holder"]["volume_mm3"])
        + 2.0 * float(pm["P04C_collet_taper_8to11mm"]["volume_mm3"])
    ) / 1000.0
    sla_txt = [
        "======================================================================",
        "  v4r4 百元极限降本版 · 嘉立创/三维猴 SLA 外发精件下单说明",
        "======================================================================",
        f"仅发 3 种共 4 件（合计实心体积 {sla_vol:.2f} cm³；叠用新人/学生券参考 ¥25–45 包邮）",
        "  1. P04A_theta_hinge_rotor   × 1 件（9.12 cm³）",
        "  2. P04B_swivel_chalk_holder × 1 件（4.34 cm³；预算宽裕可多打 1 个备用）",
        "  3. P04C_collet_taper_8to11mm × 2 件（共 2.45 cm³；【必须沿 Z 轴竖直摆放打印，严禁水平躺打！】）",
        "",
        "（P04D / P04E 圆柱衬套首件暂缓，待测完 G2a 主工况后再补单。）",
        "",
        "【下单材质选择（按推荐度）】",
        "  - 首选高韧性/类尼龙树脂：8228 / LEDO 6060 / 未来 8000 高韧版 / Somos Taurus",
        "  - 备选高性价比通用树脂：9600 / 9000R（装销孔与反复夹紧时务必轻拧防脆裂）",
        "",
        "【下单备注（直接复制给客服/填备注框）】",
        "  “P04C 两个件必须 Z 轴竖直方向摆放打印，保证锥面同心与四瓣弹性不开裂；请清干净 P04A/P04B 内部",
        "   六角螺母槽和 P04C 四条开槽的残脂并做好 UV 后固化；本包 .step 与 .stl 几何相同，二选一上传即可。”",
        "",
        "【到手检查】",
        "  - 用 Ø4.0 mm 钻头手转轻通 P04A/P04B 销孔，严禁蛮力硬敲定位销；",
        "  - 用真实 G2a 粉笔试插 P04C 与 P04B，确认 4 槽全通尾端、无咬死打滑。",
        "",
    ]
    with zipfile.ZipFile(z2, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sla_files:
            zf.write(p, arcname=p.name)
        zf.writestr("嘉立创SLA下单说明.txt", "\r\n".join(sla_txt).encode("utf-8-sig"))
    z2_files = _verify_zip(z2, len(sla_files) + 1)

    # --- ZIP 3: 快走丝极简片簧发厂包 ---
    z3 = BUDGET_DIR / "03_快走丝极简片簧发厂包_备选升级.zip"
    edm_singles = [
        DIR_04 / "S02_blade_Y_routeA_SUS301EH_0p50mm_qty4.dxf",
        DIR_04 / "S02_blade_Y_routeA_SUS301EH_0p50mm_qty4.step",
        DIR_04 / "S04_blade_X_routeB_SUS301EH_0p15mm_qty6.dxf",
        DIR_04 / "S04_blade_X_routeB_SUS301EH_0p15mm_qty6.step",
        DIR_04 / "S06_blade_theta_routeB_SUS301EH_0p15mm_qty8.dxf",
        DIR_04 / "S06_blade_theta_routeB_SUS301EH_0p15mm_qty8.step",
    ]
    edm_txt = [
        "======================================================================",
        "  v4r4 百元降本方案 · 快/中走丝极简片簧叠切发厂说明（备选 B / C 轨）",
        "======================================================================",
        "本包供不想手工剪冲 θ 弹簧（B 轨）或想升级原版狗骨头片簧（C 轨）时发给淘宝/本地快中走丝店：",
        "  - B 轨直发文件：v4r4_百元版_极简仅S06快走丝叠切_6片.dxf（1 列青框，仅 0.15 mm S06 × 6 片，12 孔）",
        "  - C 轨直发文件：v4r4_百元版_精简三组片簧快走丝叠切_11片.dxf（2 列青框：S06×6 + S04×3 + S02×2，32 孔）",
        "  * 单件复核/ 仅供单件尺寸与三维复核，【切勿与总图 DXF 重复切割】！",
        "  * 原 H01/H02/H03 金属板已由 FDM P05/P06/P07 取代，本包不含。",
        "",
        "【来料夹板叠切工艺备注（最省钱，直接复制发给师傅）】",
        "  1. 材质：顾客自购寄送的 SUS301-EH 全硬不锈钢弹簧带（0.15 mm / 0.50 mm），严禁用 304 替代。",
        "  2. 装夹：请用两块 3–5 mm 平整废铁板/铝板上下夹紧叠成“三明治”后用快/中走丝一次叠切，",
        "     严禁直接单张裸切或用普通光纤激光切割（防热翘曲退火）。",
        "  3. 方向：严格按 DXF 原方向排版，【严禁旋转 90°】，保证钢带轧向平行于片簧 X 轴长边！",
        "  4. 进刀：请把穿丝/进刀线放在两端夹持直边，尽量避开工作区窄颈与 R1.0/R1.5 凹圆角。",
        "  5. 交付：硬纸板夹平密封寄回，避免折痕。",
        "",
    ]
    with zipfile.ZipFile(z3, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(dxf_s06, arcname=dxf_s06.name)
        zf.write(dxf_3b, arcname=dxf_3b.name)
        for p in edm_singles:
            zf.write(p, arcname=f"单件复核_勿重复切割/{p.name}")
        zf.writestr("快走丝叠切加工说明.txt", "\r\n".join(edm_txt).encode("utf-8-sig"))
    z3_files = _verify_zip(z3, 2 + len(edm_singles) + 1)

    return {
        "zip_fdm": {"file": z1.name, "bytes": z1.stat().st_size, "count": len(z1_files), "vol_cm3": round(fdm_vol, 2)},
        "zip_sla": {"file": z2.name, "bytes": z2.stat().st_size, "count": len(z2_files), "vol_cm3": round(sla_vol, 2)},
        "zip_edm": {"file": z3.name, "bytes": z3.stat().st_size, "count": len(z3_files)},
    }


# =============================================================================
# 4. 采购与预算总表 CSV (UTF-8-SIG)
# =============================================================================
def build_bom_csv(out_csv: Path) -> None:
    rows = [
        # (类别, 代号/物料, 推荐搜索关键词, 规格与数量, A轨_低, A轨_中, A轨_高, B轨_低, B轨_中, B轨_高, C轨_低, C轨_中, C轨_高, 备注)
        ("定制件-FDM自打", "P00/P01/P09/P10A/P10B/P02/P03/P08 + P05×10/P06×10/P07×5", "PETG 耗材 1.75mm（自备打印机/学校创客空间）", "实心 255.2 cm³，80% 填充含支撑约 310 g", 18, 20, 22, 18, 20, 22, 18, 20, 22, "用 01_FDM自打包 ZIP；无打印机时拼单代打约 +¥45–75"),
        ("定制件-SLA外发", "P04A×1 + P04B×1 + P04C×2（仅 3 种 4 件）", "嘉立创 3D打印 8228 / LEDO 6060 高韧树脂", "实心 15.9 cm³；P04C 强制竖直打印", 25, 35, 45, 25, 35, 45, 25, 35, 45, "用 02_嘉立创SLA包 ZIP；叠新人/学生券包邮"),
        ("金属板取消", "H01 / H02 / H03（原 6061-T6 与 304SS）", "已由上方 P05/P06/P07 塑料件取代", "0 片外发", 0, 0, 0, 0, 0, 0, 0, 0, 0, "立省 2 列激光开机费与运费约 ¥100–250"),
        ("片簧原材料", "SUS301-EH 全硬钢带 0.12 mm（宽 ≥25 mm）", "SUS301-EH 全硬不锈钢弹簧带 0.12mm 30mm宽", "0.5–1 米（A轨剪 X×4 + θ×8）", 15, 18, 22, 0, 0, 0, 0, 0, 0, "务必选全硬 EH (HV≥430)，禁用 304 软片"),
        ("片簧原材料", "SUS301-EH 全硬钢带 0.15 mm（宽 ≥30 mm）", "SUS301-EH 全硬不锈钢弹簧带 0.15mm 30mm宽", "0.5–1 米（B轨 X 直条+S06来料；C轨 S04+S06来料）", 0, 0, 0, 15, 18, 22, 18, 22, 26, "B轨 X 用 12 mm 宽×0.15 直条或从宽带剪"),
        ("片簧原材料", "SUS301-EH 全硬钢带 0.50×12 mm（或 12.7 mm 塞尺）", "SUS301-EH 0.5mm 12mm宽 弹簧钢带 / 不锈钢塞尺片", "0.5 米（Y×4 免打孔；C轨买宽 ≥30 mm 切 S02）", 12, 16, 20, 12, 16, 20, 15, 20, 25, "12.7 mm 塞尺片亦可（ky≈5004 N/m）"),
        ("片簧外发加工", "极简快/中走丝夹板叠切（不含 H01-H03）", "淘宝 快走丝 中走丝 线切割 来料加工", "B轨仅 S06×6(12孔)；C轨 S04×3+S06×6+S02×2(32孔)", 0, 0, 0, 45, 55, 70, 80, 95, 120, "用 03_快走丝发厂包 ZIP；上下夹废铁板叠切"),
        ("DIY 工具耗材", "Ø3.5 mm 手动打孔钳/冲子 + 铁皮剪 + M3平垫圈", "不锈钢薄片打孔钳 3.5mm / M3×0.5 不锈钢平垫圈", "一次性工具（已有则 ¥0；M3 大平垫圈约 ¥3）", 12, 16, 22, 3, 5, 8, 3, 5, 8, "已有钻头/冲子/垫圈则 A 轨定制件可低至 ~¥70"),
    ]
    # 汇总定制件+片簧小计
    t_a = [sum(r[i] for r in rows) for i in (4, 5, 6)]
    t_b = [sum(r[i] for r in rows) for i in (7, 8, 9)]
    t_c = [sum(r[i] for r in rows) for i in (10, 11, 12)]
    sum_row = (
        "合计（定制+片簧）", "不含机架/滑台/测力链等标准件", "—", "—",
        t_a[0], t_a[1], t_a[2], t_b[0], t_b[1], t_b[2], t_c[0], t_c[1], t_c[2],
        "原 v4r4 五工艺定制件参考 ¥1,324–2,375（中值 ¥1,839）",
    )
    extra_rows = [
        ("可选-标准紧固件", "M3/M4/M5 螺钉螺母 + Ø4×6 销 + 极细外径热熔铜螺母", "304 DIN912 螺丝包 + M3×6×OD4.2 / M4×8×OD5.3 滚花螺母", "热熔用14颗（买25+10）+ 螺丝盒装", 25, 32, 40, 25, 32, 40, 25, 32, 40, "若实验室有现成五金可省"),
        ("分阶段-可暂缓", "STD-04: 10 N 平行梁 + ADS1256 高速采集", "先装 P10B 刚性旁路 + 手机 960fps/48kHz 录音", "首阶段 ¥0（后续再配约 ¥150–300）", 0, 0, 0, 0, 0, 0, 0, 0, 0, "首阶段用 Z 轴下压量×实测 ky 估算预载 N0"),
        ("分阶段-可借用", "STD-02: 直线光轴滑台 + 步进驱动", "借用实验室电动滑台/气垫导轨/闲置3D打印机X轴", "首阶段 ¥0（新购约 ¥250–400）", 0, 0, 0, 0, 0, 0, 0, 0, 0, "满足匀速段 ≥ 200 mm 即可"),
    ]
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "类别", "代号/物料", "淘宝/嘉立创推荐搜索关键词", "规格与数量",
            "A轨DIY_低(¥)", "A轨DIY_中(¥)", "A轨DIY_高(¥)",
            "B轨S06快走丝_低(¥)", "B轨S06快走丝_中(¥)", "B轨S06快走丝_高(¥)",
            "C轨三片簧快走丝_低(¥)", "C轨三片簧快走丝_中(¥)", "C轨三片簧快走丝_高(¥)",
            "备注与避坑",
        ])
        for r in rows:
            w.writerow(r)
        w.writerow(sum_row)
        for r in extra_rows:
            w.writerow(r)


def main() -> None:
    pdf_path = BUDGET_DIR / "v4r4_百元版_片簧1比1裁剪冲孔纸模_A4实际大小打印.pdf"
    pdf_preview = BUDGET_DIR / "views_budget_01_diy_template_preview.png"
    pdf_meta = build_diy_template_pdf(pdf_path, pdf_preview)
    print(f"[1/4] 1:1 纸模 PDF 校验通过: {pdf_path.name} ({pdf_meta['width_mm']}×{pdf_meta['height_mm']} mm, {pdf_meta['pages']} 页)")

    res_s06, res_3b, dxf_png = build_minimal_wire_edm_dxfs()
    print(f"[2/4] 极简快走丝 R12 DXF 校验通过:")
    print(f"      - {res_s06['file']}: {res_s06['frames']}框 {res_s06['parts']}件 {res_s06['holes']}孔 area_err={res_s06['area_rel_err']:.2e} min_margin={res_s06['min_frame_margin_mm']}mm min_gap={res_s06['min_part_gap_mm']}mm")
    print(f"      - {res_3b['file']}: {res_3b['frames']}框 {res_3b['parts']}件 {res_3b['holes']}孔 area_err={res_3b['area_rel_err']:.2e} min_margin={res_3b['min_frame_margin_mm']}mm min_gap={res_3b['min_part_gap_mm']}mm")
    print(f"      - 预览图: {dxf_png.name}")

    z_info = build_three_zips(BUDGET_DIR / res_s06["file"], BUDGET_DIR / res_3b["file"])
    print(f"[3/4] 三份直用 ZIP 打包与 CRC 校验通过:")
    for k, v in z_info.items():
        print(f"      - {v['file']}: {v['bytes']:,} bytes, {v['count']} files")

    bom_csv = BUDGET_DIR / "BOM_百元极限降本采购清单.csv"
    build_bom_csv(bom_csv)
    print(f"[4/4] 采购总表 CSV 已生成: {bom_csv.name}")


if __name__ == "__main__":
    main()
