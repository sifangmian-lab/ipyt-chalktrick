# -*- coding: utf-8 -*-
"""
chalk-apparatus-v4r4 方案 A（FDM PETG 整合包 · 13 种共 46 件）一键生成脚本
==============================================================================
全程只读复用 plan_b/03_FDM自打或代打_PETG_11种36件.zip 与 plan_b_3dp_xy/ 校准 STL/报告，
绝不改动 plan_b/ 或任何既有历史归档；输出至 plan_b_3dp_xy/：
  1. 方案A_3DP_S02与S04_1比1尺寸检验图_A4实际大小.pdf （严格 297.0×210.0 mm，1 页）
  2. FDM分盘打印与3DP片簧验收卡_方案A_可打印版.pdf   （Edge headless，严格 1 页）
  3. FDM切片参数与数量清单_方案A必读.txt
  4. 03_方案A_FDM整合打印包_PETG_13种46件含S02S04.zip（16 文件，CRC 校验）
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import subprocess
import tempfile
import zipfile

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle
import pymupdf

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

P3D_DIR = Path(__file__).resolve().parent
V4R4_DIR = P3D_DIR.parent
REPO_ROOT = V4R4_DIR.parents[2]
PLAN_B_FDM_ZIP = V4R4_DIR / "plan_b" / "03_FDM自打或代打_PETG_11种36件.zip"
EDGE_EXE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")

A4_W, A4_H = 297.0, 210.0
_BULGE_90 = math.tan(math.pi / 8.0)


def _dogbone_verts(l_eff: float, b_work: float, pad_l: float = 10.0, pad_w: float = 24.0,
                   fillet_r: float = 1.5, outer_r: float = 1.5, shoulder_r: float = 0.5):
    hx = l_eff / 2.0 + pad_l
    hw_pad = pad_w / 2.0
    hw_work = b_work / 2.0
    xs = l_eff / 2.0
    r = max(0.2, min(fillet_r, (pad_w - b_work) / 2.0 - 0.05, pad_l - 0.5))
    b90 = _BULGE_90
    return [
        (-hx + outer_r, -hw_pad, 0.0),
        (-xs - shoulder_r, -hw_pad, +b90),
        (-xs, -hw_pad + shoulder_r, 0.0),
        (-xs, -hw_work - r, -b90),
        (-xs + r, -hw_work, 0.0),
        (xs - r, -hw_work, -b90),
        (xs, -hw_work - r, 0.0),
        (xs, -hw_pad + shoulder_r, +b90),
        (xs + shoulder_r, -hw_pad, 0.0),
        (hx - outer_r, -hw_pad, +b90),
        (hx, -hw_pad + outer_r, 0.0),
        (hx, hw_pad - outer_r, +b90),
        (hx - outer_r, hw_pad, 0.0),
        (xs + shoulder_r, hw_pad, +b90),
        (xs, hw_pad - shoulder_r, 0.0),
        (xs, hw_work + r, -b90),
        (xs - r, hw_work, 0.0),
        (-xs + r, hw_work, -b90),
        (-xs, hw_work + r, 0.0),
        (-xs, hw_pad - shoulder_r, +b90),
        (-xs - shoulder_r, hw_pad, 0.0),
        (-hx + outer_r, hw_pad, +b90),
        (-hx, hw_pad - outer_r, 0.0),
        (-hx, -hw_pad + outer_r, +b90),
    ]


def _sample_poly(verts, segs_per_arc: int = 24) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    n = len(verts)
    for k in range(n):
        x0, y0, b = verts[k]
        x1, y1, _ = verts[(k + 1) % n]
        if abs(b) < 1e-12:
            pts.append((x0, y0))
        else:
            theta = 4.0 * math.atan(b)
            dx, dy = x1 - x0, y1 - y0
            chord = math.hypot(dx, dy)
            rad = chord / (2.0 * abs(math.sin(theta / 2.0)))
            dist_c = rad * math.cos(theta / 2.0)
            ux, uy = dx / chord, dy / chord
            nx, ny = -uy, ux
            sgn = 1.0 if b > 0 else -1.0
            cx = 0.5 * (x0 + x1) + sgn * dist_c * nx
            cy = 0.5 * (y0 + y1) + sgn * dist_c * ny
            a0 = math.atan2(y0 - cy, x0 - cx)
            for i in range(segs_per_arc):
                ai = a0 + theta * (i / segs_per_arc)
                pts.append((cx + rad * math.cos(ai), cy + rad * math.sin(ai)))
    return pts


def _dim_arrow(ax, p0, p1, label, offset_vec=(0.0, 0.0), fontsize=6.8, color="#1e3a5f",
               label_bg="#ffffff", ha="center", va="center"):
    ax.annotate("", xy=p1, xytext=p0,
                arrowprops=dict(arrowstyle="<|-|>,head_length=0.35,head_width=0.18", color=color, lw=0.72))
    mx = 0.5 * (p0[0] + p1[0]) + offset_vec[0]
    my = 0.5 * (p0[1] + p1[1]) + offset_vec[1]
    ax.text(mx, my, label, ha=ha, va=va, fontsize=fontsize, color=color, fontweight="bold",
            bbox=dict(boxstyle="square,pad=0.12", facecolor=label_bg, edgecolor="none", alpha=0.92))


def build_1to1_inspection_pdf(geom_rep: dict, comsol_map: dict, out_pdf: Path) -> None:
    parts = {p["id"]: p for p in geom_rep["parts"]}
    s02 = parts["S02_3DP_PETG_SoftY"]
    s04 = parts["S04_3DP_PETG_Solid"]

    fig = plt.figure(figsize=(A4_W / 25.4, A4_H / 25.4), dpi=300)
    fig.patch.set_facecolor("white")
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.set_xlim(0.0, A4_W)
    ax.set_ylim(0.0, A4_H)
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")

    # 外边框（纯装饰，距页边 6 mm）
    ax.add_patch(Rectangle((6.0, 6.0), A4_W - 12.0, A4_H - 12.0, fill=False, edgecolor="#94a3b8", lw=0.7))

    # 顶栏标题条
    ax.add_patch(FancyBboxPatch((10.0, 188.0), A4_W - 20.0, 13.0,
                                boxstyle="round,pad=0,rounding_size=1.2", facecolor="#1e4d6b", edgecolor="none"))
    ax.text(14.5, 196.3, "方案 A｜3D 打印版 S02 / S04（FDM PETG）1:1 尺寸检验图 & 五点测厚记录卡",
            color="white", fontsize=11.0, fontweight="bold", va="center")
    ax.text(14.5, 191.2, "A4 横版严格 1:1 比例（297.0 × 210.0 mm）｜打印务必选【实际大小 / 100%】，严禁适应页面！｜先核对左上角 100 × 20 mm 校准尺",
            color="#e2e8f0", fontsize=6.8, va="center")
    ax.add_patch(FancyBboxPatch((248.0, 191.0), 35.0, 7.0,
                                boxstyle="round,pad=0,rounding_size=0.8", facecolor="#d97706", edgecolor="none"))
    ax.text(265.5, 194.5, "S06 仍须钢片", color="white", fontsize=7.0, fontweight="bold", ha="center", va="center")

    # ---- 左上：严格 100.0 × 20.0 mm 双轴校准尺 ----
    rx, ry = 12.0, 160.0
    ax.add_patch(Rectangle((rx, ry), 100.0, 20.0, facecolor="#f8fafc", edgecolor="#0f172a", lw=1.0))
    for mm in range(0, 101, 2):
        h = 5.2 if mm % 10 == 0 else (3.6 if mm % 5 == 0 else 2.2)
        ax.plot([rx + mm, rx + mm], [ry, ry + h], color="#0f172a", lw=0.7 if mm % 10 == 0 else 0.4)
        if mm % 10 == 0:
            tx = rx + mm + (0.8 if mm == 0 else (-0.8 if mm == 100 else 0.0))
            hal = "left" if mm == 0 else ("right" if mm == 100 else "center")
            ax.text(tx, ry + 6.3, str(mm), ha=hal, va="bottom", fontsize=5.5, color="#0f172a")
    for mm in (0, 5, 10, 15, 20):
        w = 4.0 if mm % 10 == 0 else 2.5
        ax.plot([rx, rx + w], [ry + mm, ry + mm], color="#0f172a", lw=0.6)
    ax.text(rx + 50.0, ry + 14.8, "1:1 比例校准尺：严格 100.0 × 20.0 mm（误差 ≤ ±0.3 mm）",
            ha="center", va="center", fontsize=6.6, fontweight="bold", color="#b91c1c")
    ax.text(rx + 50.0, ry + 11.2, "先用钢直尺量此框再放打印件比对！",
            ha="center", va="center", fontsize=5.7, color="#334155")

    # 打印参数小卡片（校准尺右侧）
    ax.add_patch(FancyBboxPatch((118.0, 160.0), 50.0, 20.0,
                                boxstyle="round,pad=0,rounding_size=1.0", facecolor="#fffbeb", edgecolor="#d97706", lw=0.8))
    ax.text(121.0, 176.8, "切片四条硬要求（FDM PETG）", fontsize=6.8, fontweight="bold", color="#92400e", va="center")
    ax.text(121.0, 172.9, "• S02：0.16 mm 层高 × 10 层 = 1.60 mm", fontsize=5.7, color="#1f2937", va="center")
    ax.text(121.0, 169.4, "• S04：0.12 mm 层高 ×  6 层 = 0.72 mm", fontsize=5.7, color="#1f2937", va="center")
    ax.text(121.0, 165.9, "• 墙 ≥6 圈 / 100% 平行线 0° 沿长边", fontsize=5.7, color="#1f2937", va="center")
    ax.text(121.0, 162.5, "• 象脚补偿 0.15–0.20 mm；冷床取件", fontsize=5.5, color="#92400e", va="center")

    # ---- 左区：1:1 S02_3DP_PETG_SoftY 实样轮廓 ----
    ax.add_patch(FancyBboxPatch((12.0, 87.0), 156.0, 67.0,
                                boxstyle="round,pad=0,rounding_size=1.2", facecolor="#ffffff", edgecolor="#94a3b8", lw=0.8, ls="-"))
    ax.text(16.0, 149.2, "检验区 1｜S02_3DP_PETG_SoftY（Y 向 · 打 4 片：2 用 2 备）｜把打印件平放于下方 1:1 黑框内比对轮廓与 4 孔",
            fontsize=6.9, fontweight="bold", color="#1e4d6b", va="center")
    ax.text(16.0, 144.4, f"目标厚 t = {s02['thickness_mm']:.2f} ±0.08 mm｜COMSOL 细网格 ky = {float(comsol_map['S02_3DP_PETG_SoftY']['K_fine_N_m']):.1f} N/m（+0.57%）｜安全系数 5.45×｜f1 = 853.6 Hz",
            fontsize=5.8, color="#475569", va="center")

    cx1, cy1 = 90.0, 118.0
    v_s02 = _dogbone_verts(50.0, float(s02["b_work_mm"]))
    pts_s02 = [(cx1 + x, cy1 + y) for x, y in _sample_poly(v_s02, 20)]
    ax.add_patch(Polygon(pts_s02, closed=True, facecolor="#f0f7fc", edgecolor="#0f172a", lw=0.9))
    for sx in (-30.0, 30.0):
        for sy in (-8.0, 8.0):
            ax.add_patch(Circle((cx1 + sx, cy1 + sy), 1.625, facecolor="white", edgecolor="#dc2626", lw=0.8))
            ax.plot([cx1 + sx - 2.6, cx1 + sx + 2.6], [cy1 + sy, cy1 + sy], color="#dc2626", lw=0.35, ls="--")
            ax.plot([cx1 + sx, cx1 + sx], [cy1 + sy - 2.6, cy1 + sy + 2.6], color="#dc2626", lw=0.35, ls="--")
    # 跨距虚线与中心填充箭头
    for ex in (-25.0, 25.0):
        ax.plot([cx1 + ex, cx1 + ex], [cy1 - 14.5, cy1 + 14.5], color="#d97706", lw=0.55, ls="--")
    ax.annotate("", xy=(cx1 + 13.0, cy1), xytext=(cx1 - 13.0, cy1),
                arrowprops=dict(arrowstyle="->", color="#1e4d6b", lw=1.0))
    ax.text(cx1, cy1 + 1.8, "0° 顺长边填充 → X", ha="center", va="bottom", fontsize=5.8, color="#1e4d6b", fontweight="bold")
    # 尺寸标注（置于 1:1 实体之外，避免干扰放置）
    _dim_arrow(ax, (cx1 - 35.0, cy1 - 19.5), (cx1 + 35.0, cy1 - 19.5), "总长 70.0 mm", offset_vec=(0.0, 0.0), fontsize=6.1)
    _dim_arrow(ax, (cx1 - 25.0, cy1 + 15.8), (cx1 + 25.0, cy1 + 15.8), "有效跨距 L_eff = 50.0 mm", offset_vec=(0.0, 0.0), fontsize=5.9, color="#b45309")
    _dim_arrow(ax, (cx1 - 30.0, cy1 - 15.0), (cx1 + 30.0, cy1 - 15.0), "孔距 60.0", offset_vec=(0.0, -0.2), fontsize=5.5, color="#dc2626")
    _dim_arrow(ax, (cx1 + 40.0, cy1 - 12.0), (cx1 + 40.0, cy1 + 12.0), "端宽\n24.0", offset_vec=(7.5, 0.0), fontsize=5.6)
    _dim_arrow(ax, (cx1 + 20.0, cy1 - 6.45), (cx1 + 20.0, cy1 + 6.45), f"b={s02['b_work_mm']:.2f}", offset_vec=(-8.5, 0.0), fontsize=5.5, color="#0f172a")
    _dim_arrow(ax, (cx1 - 40.0, cy1 - 8.0), (cx1 - 40.0, cy1 + 8.0), "孔距\n16.0", offset_vec=(-7.0, 0.0), fontsize=5.4, color="#dc2626")
    ax.text(cx1, 91.2, "4×Ø3.25 mm 通孔（M3 螺杆自由穿过无刮擦）｜外圆角 R1.5 · 颈部凹圆角 R1.5 · 肩部 R0.5｜平面公差 ±0.25 mm",
            ha="center", va="center", fontsize=5.6, color="#475569")

    # ---- 左下区：1:1 S04_3DP_PETG_Solid 实样轮廓 ----
    ax.add_patch(FancyBboxPatch((12.0, 14.0), 156.0, 67.0,
                                boxstyle="round,pad=0,rounding_size=1.2", facecolor="#ffffff", edgecolor="#94a3b8", lw=0.8))
    ax.text(16.0, 76.2, "检验区 2｜S04_3DP_PETG_Solid（X 向实心狗骨 · 打 6 片：2 用 4 备）｜把打印件平放于下方 1:1 黑框内比对",
            fontsize=6.9, fontweight="bold", color="#0f766e", va="center")
    ax.text(16.0, 71.4, f"目标厚 t = {s04['thickness_mm']:.2f} ±0.08 mm｜COMSOL 细网格 kx = {float(comsol_map['S04_3DP_PETG_Solid']['K_fine_N_m']):.2f} N/m（−0.15%）｜横向比 312.2×｜SF = 7.39×",
            fontsize=5.8, color="#475569", va="center")

    cx2, cy2 = 90.0, 45.0
    v_s04 = _dogbone_verts(48.0, float(s04["b_work_mm"]))
    pts_s04 = [(cx2 + x, cy2 + y) for x, y in _sample_poly(v_s04, 20)]
    ax.add_patch(Polygon(pts_s04, closed=True, facecolor="#effaf8", edgecolor="#0f172a", lw=0.9))
    for sx in (-29.0, 29.0):
        for sy in (-8.0, 8.0):
            ax.add_patch(Circle((cx2 + sx, cy2 + sy), 1.625, facecolor="white", edgecolor="#dc2626", lw=0.8))
            ax.plot([cx2 + sx - 2.6, cx2 + sx + 2.6], [cy2 + sy, cy2 + sy], color="#dc2626", lw=0.35, ls="--")
            ax.plot([cx2 + sx, cx2 + sx], [cy2 + sy - 2.6, cy2 + sy + 2.6], color="#dc2626", lw=0.35, ls="--")
    for ex in (-24.0, 24.0):
        ax.plot([cx2 + ex, cx2 + ex], [cy2 - 14.5, cy2 + 14.5], color="#d97706", lw=0.55, ls="--")
    ax.annotate("", xy=(cx2 + 13.0, cy2), xytext=(cx2 - 13.0, cy2),
                arrowprops=dict(arrowstyle="->", color="#0f766e", lw=1.0))
    ax.text(cx2, cy2 + 1.8, "0° 顺长边填充 → X", ha="center", va="bottom", fontsize=5.8, color="#0f766e", fontweight="bold")
    _dim_arrow(ax, (cx2 - 34.0, cy2 - 19.5), (cx2 + 34.0, cy2 - 19.5), "总长 68.0 mm", offset_vec=(0.0, 0.0), fontsize=6.1, color="#0f766e")
    _dim_arrow(ax, (cx2 - 24.0, cy2 + 15.8), (cx2 + 24.0, cy2 + 15.8), "有效跨距 L_eff = 48.0 mm", offset_vec=(0.0, 0.0), fontsize=5.9, color="#b45309")
    _dim_arrow(ax, (cx2 - 29.0, cy2 - 15.0), (cx2 + 29.0, cy2 - 15.0), "孔距 58.0", offset_vec=(0.0, -0.2), fontsize=5.5, color="#dc2626")
    _dim_arrow(ax, (cx2 + 39.0, cy2 - 12.0), (cx2 + 39.0, cy2 + 12.0), "端宽\n24.0", offset_vec=(7.5, 0.0), fontsize=5.6, color="#0f766e")
    _dim_arrow(ax, (cx2 + 19.0, cy2 - 7.47), (cx2 + 19.0, cy2 + 7.47), f"b={s04['b_work_mm']:.2f}", offset_vec=(-8.5, 0.0), fontsize=5.5, color="#0f172a")
    _dim_arrow(ax, (cx2 - 39.0, cy2 - 8.0), (cx2 - 39.0, cy2 + 8.0), "孔距\n16.0", offset_vec=(-7.0, 0.0), fontsize=5.4, color="#dc2626")
    ax.text(cx2, 18.2, "注：必须打印 0.72 mm 实心狗骨版（已否决横向偏软的 0.96 mm 双轨版）｜注意首层象脚修边，避免实测厚 > 0.80 mm",
            ha="center", va="center", fontsize=5.6, color="#475569")

    # ---- 右上区：M3×12 零改模夹持栈示意图 ----
    ax.add_patch(FancyBboxPatch((174.0, 114.0), 111.0, 66.0,
                                boxstyle="round,pad=0,rounding_size=1.2", facecolor="#f8fafc", edgecolor="#64748b", lw=0.8))
    ax.text(178.0, 175.0, "零改模夹持栈示意（唯一变更：M3×10 → M3×12）", fontsize=7.2, fontweight="bold", color="#1e4d6b", va="center")
    # 简明堆叠剖面（非 1:1，标明尺寸）
    bx0, bw_s = 186.0, 38.0
    layers = [
        (165.8, 5.2, "#334155", "M3×12 内六角螺钉头", "white"),
        (162.2, 3.6, "#cbd5e1", "M3 大平垫圈 (0.50)", "#0f172a"),
        (155.8, 6.4, "#94a3b8", "原 P05 压板 (2.00)", "#0f172a"),
        (149.4, 6.4, "#0f766e", "3DP 片簧 (1.60 / 0.72)", "white"),
        (138.6, 10.8, "#d6d3d1", "P01/P02/P03 槽底", "#0f172a"),
    ]
    for y_b, hh, fc, txt, tc in layers:
        ax.add_patch(Rectangle((bx0, y_b), bw_s, hh, facecolor=fc, edgecolor="#0f172a", lw=0.6))
        ax.text(bx0 + bw_s / 2, y_b + hh / 2, txt, ha="center", va="center", fontsize=5.3, color=tc, fontweight="bold")
    # 螺杆穿过中间
    ax.add_patch(Rectangle((bx0 + 16.5, 130.5), 5.0, 35.3, facecolor="#64748b", edgecolor="#0f172a", lw=0.5, alpha=0.85))
    ax.add_patch(Rectangle((bx0 + 13.5, 132.8), 11.0, 6.0, facecolor="#d97706", edgecolor="#0f172a", lw=0.6))
    ax.text(bx0 + 19.0, 135.8, "热熔/螺母", ha="center", va="center", fontsize=4.5, color="white", fontweight="bold")
    ax.text(bx0 + 19.0, 127.0, "↓ P01 孔底余隙 0.70 mm", ha="center", va="center", fontsize=5.0, color="#b45309", fontweight="bold")

    # 右侧文字核验
    notes = [
        "1. P01 Y 端（M3×6×OD4.2 热熔螺母）：",
        "   压合厚 3.80（不计槽 4.10），进 8.90 盲孔",
        "   7.90–8.20 mm → 咬满 6 mm 铜牙且不顶底",
        "2. P02 Y 端（防转六角螺母）：",
        "   穿出 2.4 mm 螺母 2.10–2.40 mm（安全）",
        "3. P02 / P03 X 端（防转六角螺母）：",
        "   穿出 2.4 mm 螺母 2.84–3.30 mm（安全）",
        "4. 免磨 D 形垫圈！手感轻拧贴平即可",
        "   （严禁暴力拧死压溃塑料产生蠕变）",
    ]
    yy = 166.5
    for ln in notes:
        is_hdr = ln[0].isdigit()
        ax.text(228.5, yy, ln, fontsize=5.2, color="#0f172a" if is_hdr else "#334155",
                fontweight="bold" if is_hdr else "normal", va="center")
        yy -= 4.8

    ax.add_patch(FancyBboxPatch((178.0, 117.0), 103.0, 6.2,
                                boxstyle="round,pad=0,rounding_size=0.6", facecolor="#fef2f2", edgecolor="#ef4444", lw=0.6))
    ax.text(229.5, 120.1, "闲置必插 P07 Y 轴锁止垫片卸重防蠕变｜测前拔销静置 3–5 min 再调 LZ40 零点",
            ha="center", va="center", fontsize=5.2, color="#991b1b", fontweight="bold")

    # ---- 右下区：可手写五点测厚配对记录表 ----
    ax.add_patch(FancyBboxPatch((174.0, 14.0), 111.0, 94.0,
                                boxstyle="round,pad=0,rounding_size=1.2", facecolor="#ffffff", edgecolor="#64748b", lw=0.8))
    ax.text(178.0, 103.0, "五点测厚与配对装机记录表（卡尺 / 千分尺打印后手填）", fontsize=7.0, fontweight="bold", color="#1e4d6b", va="center")
    ax.text(178.0, 98.2, "要求：厚差 ≤ ±0.08 mm；挑左右均值最接近、无翘曲（≤0.25 mm）的一对装机", fontsize=5.3, color="#475569", va="center")

    tx0, ty_top = 177.5, 93.5
    cols_w = [17.0, 12.0, 12.0, 12.0, 12.0, 12.0, 14.0, 13.0]
    hdrs = ["编号", "点1", "点2", "点3", "点4", "点5", "均值", "选用?"]
    row_h = 5.65
    cx = tx0
    for cw, hd in zip(cols_w, hdrs):
        ax.add_patch(Rectangle((cx, ty_top - row_h), cw, row_h, facecolor="#244b75", edgecolor="#cbd5e1", lw=0.5))
        ax.text(cx + cw / 2, ty_top - row_h / 2, hd, ha="center", va="center", fontsize=5.3, color="white", fontweight="bold")
        cx += cw

    rows_lbl = [
        ("S02 #1 (1.60)", "#f0f7fc"), ("S02 #2 (1.60)", "#ffffff"),
        ("S02 #3 (1.60)", "#f0f7fc"), ("S02 #4 (1.60)", "#ffffff"),
        ("S04 #1 (0.72)", "#effaf8"), ("S04 #2 (0.72)", "#ffffff"),
        ("S04 #3 (0.72)", "#effaf8"), ("S04 #4 (0.72)", "#ffffff"),
        ("S04 #5 (0.72)", "#effaf8"), ("S04 #6 (0.72)", "#ffffff"),
    ]
    for idx, (rl, bg) in enumerate(rows_lbl):
        y_b = ty_top - row_h * (idx + 2)
        cx = tx0
        for ci, cw in enumerate(cols_w):
            ax.add_patch(Rectangle((cx, y_b), cw, row_h, facecolor=bg, edgecolor="#cbd5e1", lw=0.5))
            if ci == 0:
                ax.text(cx + cw / 2, y_b + row_h / 2, rl, ha="center", va="center", fontsize=4.8, color="#0f172a", fontweight="bold")
            elif ci == 7:
                ax.text(cx + cw / 2, y_b + row_h / 2, "□", ha="center", va="center", fontsize=6.5, color="#64748b")
            cx += cw

    # E3 标定填空栏
    ax.add_patch(Rectangle((177.5, 17.5), 104.0, 10.5, facecolor="#f8fafc", edgecolor="#94a3b8", lw=0.6))
    ax.text(180.0, 24.8, "E3 装机挂砝码实测刚度（必做！覆盖塑料批次模量波动）：", fontsize=5.3, fontweight="bold", color="#1e4d6b", va="center")
    ax.text(180.0, 20.2, "kx = _________ N/m (参考 220)   ky = _________ N/m (参考 1800)   kθ = _________ N·m/rad (钢 0.0554)",
            fontsize=5.0, color="#334155", va="center")

    # 页脚
    ax.text(12.0, 9.2, "chalk-apparatus-v4r4 · 方案 A（FDM PETG 整合版）｜依据 COMSOL 6.4 校准（springs_3dp_comsol.csv）生成｜2026-12-29",
            fontsize=5.4, color="#64748b", va="center")
    ax.text(A4_W - 12.0, 9.2, "第 1 / 1 页（严格 A4 实际大小，勿缩放）", fontsize=5.4, color="#64748b", va="center", ha="right")

    # 严格禁用 bbox_inches="tight" 以保证物理尺寸精确 297.0 × 210.0 mm
    fig.savefig(out_pdf, format="pdf", facecolor="white")
    plt.close(fig)

    doc = pymupdf.open(out_pdf)
    w_mm = doc[0].rect.width * 25.4 / 72.0
    h_mm = doc[0].rect.height * 25.4 / 72.0
    pc = doc.page_count
    doc.close()
    assert pc == 1 and abs(w_mm - 297.0) <= 0.5 and abs(h_mm - 210.0) <= 0.5, f"PDF 尺寸异常: {w_mm:.2f}x{h_mm:.2f} ({pc}p)"
    print(f"[PDF 1:1 OK] {out_pdf.name}: {w_mm:.1f}×{h_mm:.1f} mm ({pc} page)", flush=True)


def build_slicing_card_pdf(out_pdf: Path, vol_s02_4: float, vol_s04_6: float, total_vol: float) -> None:
    if not EDGE_EXE.is_file():
        raise FileNotFoundError(f"未找到 Microsoft Edge: {EDGE_EXE}")
    html_doc = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>
  @page {{ size: A4 landscape; margin: 5.5mm 8.5mm; }}
  body {{ font-family: "Microsoft YaHei", "SimHei", sans-serif; color: #0f172a; font-size: 8.1pt; line-height: 1.30; margin: 0; }}
  .hdr {{ background: #1e4d6b; color: #fff; padding: 6px 13px; border-radius: 5px; display: flex; justify-content: space-between; align-items: center; gap: 12px; }}
  .hdr h1 {{ font-size: 12.2pt; margin: 0; }}
  .hdr .sub {{ font-size: 7.5pt; opacity: 0.94; margin-top: 2px; }}
  .hdr code {{ background: rgba(255,255,255,0.22); color: #fff; padding: 0.5px 3px; border-radius: 2px; }}
  .badge {{ background: #d97706; color: #fff; font-weight: bold; font-size: 7.7pt; padding: 4px 10px; border-radius: 3px; white-space: nowrap; }}
  h2 {{ font-size: 9.2pt; color: #16365c; border-left: 4px solid #1e6091; padding-left: 7px; margin: 6.5px 0 3px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 7.45pt; margin-bottom: 4px; }}
  th {{ background: #244b75; color: #fff; padding: 3px 5px; border: 1px solid #cbd5e1; text-align: left; }}
  td {{ padding: 2.7px 5px; border: 1px solid #cbd5e1; vertical-align: middle; }}
  tr.hl td {{ background: #effaf8; }}
  tr.hl2 td {{ background: #f0f7fc; }}
  .grid {{ display: flex; gap: 9px; margin-top: 4px; }}
  .box {{ flex: 1; border: 1px solid #cbd5e1; border-radius: 4px; padding: 5px 9px; background: #f8fafc; }}
  .box.red {{ border-color: #ef4444; background: #fef2f2; }}
  .box.grn {{ border-color: #16a34a; background: #f0fdf4; }}
  .box.amb {{ border-color: #d97706; background: #fffbeb; }}
  .box h3 {{ margin: 0 0 2.5px; font-size: 8.3pt; color: #16365c; }}
  .box.red h3 {{ color: #991b1b; }}
  .box.grn h3 {{ color: #166534; }}
  .box.amb h3 {{ color: #92400e; }}
  ul {{ margin: 0; padding-left: 14px; }}
  li {{ margin-bottom: 1.6px; font-size: 7.35pt; }}
  code {{ font-family: Consolas, monospace; background: #e2e8f0; padding: 0.3px 2.5px; border-radius: 2px; font-size: 7.1pt; }}
  .ft {{ margin-top: 6px; font-size: 6.9pt; color: #64748b; display: flex; justify-content: space-between; border-top: 1px solid #cbd5e1; padding-top: 2.5px; }}
</style></head><body>
  <div class="hdr">
    <div>
      <h1>chalk-apparatus-v4r4 方案 A｜FDM PETG 整合打印与 3DP 片簧验收卡</h1>
      <div class="sub">整合原 Plan B 包 3（11 种 36 件）+ COMSOL 6.4 校准 3D 打印版 <code>S02_SoftY ×4</code> + <code>S04_Solid ×6</code>｜零改模复用 <code>P01/P02/P03/P05</code>｜免剪钢带、免磨 D 垫圈</div>
    </div>
    <div class="badge">13 种 · 共 46 件 · {total_vol:.2f} cm³</div>
  </div>

  <h2>一、五盘分盘切片清单（文件名末尾 <code>_qtyN</code> 即打印数量｜通用：干燥 PETG、0.4 mm 喷嘴、无翘边热床）</h2>
  <table>
    <thead><tr><th style="width:11%;">盘号</th><th style="width:31%;">包含 STL 文件（_qtyN）</th><th style="width:9%;">实心体积</th><th style="width:14%;">层高 / 填充</th><th style="width:18%;">墙圈 / 方向 / 支撑</th><th style="width:17%;">打印验收要点</th></tr></thead>
    <tbody>
      <tr><td><b>盘 1</b><br>静态承力</td><td><code>P00_qty1, P01_qty1, P09_qty1, P10B_qty1</code></td><td>178.4 cm³</td><td>0.16–0.20 mm<br>60–80% 填充</td><td>≥5 圈壁；局部树状支撑<br>象脚补偿 0.15 mm</td><td>核对 14 处热熔底孔圆度，<code>P01</code> 浅槽无瘤</td></tr>
      <tr><td><b>盘 2</b><br>轻量化运动</td><td><code>P02_qty1, P03_qty1, P08_qty4</code></td><td>59.0 cm³</td><td>0.12–0.16 mm<br>60–80% 填充</td><td>≥5 圈壁；树状/有机支撑<br>拆支撑后清净螺母槽</td><td>16×M3 + 2×M4 螺母槽平贴到底无卡渣</td></tr>
      <tr><td><b>盘 3</b><br>实心压板垫片</td><td><code>P10A_qty1, P05_qty10, P06_qty10, P07_qty5</code></td><td>17.8 cm³</td><td>0.12 mm<br><b>100% 实心</b></td><td>≥5 圈壁；无支撑<br>象脚补偿 0.15 mm</td><td>卡尺测 <code>P07</code> 控厚 <b>1.95–2.00 mm</b></td></tr>
      <tr class="hl2"><td><b>盘 4A ★新</b><br>3DP Y 片簧</td><td><b><code>S02_3DP_PETG_SoftY_1800Nm_t1p60mm_qty4</code></b></td><td>{vol_s02_4:.2f} cm³</td><td><b>0.16 mm × 10 层</b><br><b>100% 平行线</b></td><td><b>≥6 圈壁；0° 沿长边</b><br>象脚 0.15–0.20 mm；零支撑</td><td>冷床(&lt;35°C)取件；测厚 <b>1.60 ±0.08 mm</b><br>挑厚差最小 2 片装机（COMSOL 1810 N/m）</td></tr>
      <tr class="hl"><td><b>盘 4B ★新</b><br>3DP X 片簧</td><td><b><code>S04_3DP_PETG_Solid_220Nm_t0p72mm_qty6</code></b></td><td>{vol_s04_6:.2f} cm³</td><td><b>0.12 mm × 6 层</b><br><b>100% 平行线</b></td><td><b>≥6 圈壁；0° 沿长边</b><br>象脚 0.15–0.20 mm；零支撑</td><td>严禁热撬拉弯；测厚 <b>0.72 ±0.08 mm</b><br>挑厚差最小 2 片装机（COMSOL 219.7 N/m）</td></tr>
    </tbody>
  </table>

  <div class="grid">
    <div class="box" style="flex:1.15;">
      <h3>二、14 颗极细外径热熔铜螺母压装表（电烙铁 220–240 °C 慢压）</h3>
      <table style="margin-bottom:2px; font-size:7.1pt;">
        <thead><tr><th>零件</th><th>颗数</th><th>型号（严禁买常规 OD!）</th><th>底孔 (mm)</th><th>压入方向</th></tr></thead>
        <tbody>
          <tr><td><code>P00</code></td><td>4</td><td><b>M3×6×OD4.2</b></td><td>Ø4.00×8.00 盲</td><td>底面（25×25）垂直压平</td></tr>
          <tr><td><code>P01</code></td><td>4</td><td><b>M3×6×OD4.2</b></td><td>Ø4.00×9.20 盲</td><td>上下 Y 槽底，略低 0.1 mm</td></tr>
          <tr><td><code>P09</code></td><td>4</td><td><b>M3×6×OD4.2</b></td><td>Ø4.00×7.00 通</td><td>下法兰底面（32×32）压平</td></tr>
          <tr><td><code>P10B</code></td><td>2</td><td><b>M4×8×OD5.3</b></td><td>下Ø4.3+上Ø5.0</td><td>左脚顶面压下抵住 2 mm 台阶</td></tr>
        </tbody>
      </table>
      <div style="font-size:6.9pt; color:#475569;">注：买 <b>M3×6×OD4.2</b>（25 颗）+ <b>M4×8×OD5.3</b>（10 颗）；其余仍沿用 Plan B 包 2（SLA <code>P04A/B/C</code> 4 件）与包 1（<b>钢片 <code>S06×6</code></b>）。</div>
    </div>
    <div class="box amb" style="flex:0.95;">
      <h3>三、零改模装配变更与防坑红线</h3>
      <ul>
        <li><b>螺钉升级（仅此一处）</b>：所有 <code>S02/S04</code> 压板处改用 BOM 已有 <b><code>M3×12</code></b> + 标准 M3 大平垫圈（原 M3×10 偏短），<b>免磨 D 形垫圈</b>；</li>
        <li><b>轻拧防压溃</b>：塑料片簧严禁暴力拧死，手感压平无间隙即可（<code>P01</code> 孔底留 0.70 mm 余隙，<code>P02/P03</code> 穿出螺母 2.10–3.24 mm）；</li>
        <li><b>1:1 检验</b>：用同包《1:1 尺寸检验图 PDF》先量 100×20 mm 校准尺，再放打印片核对轮廓与 4×Ø3.25 孔，最后完成五点测厚配对；</li>
        <li><b><code>S06</code> 红线</b>：θ 交叉片簧<b>严禁 3D 打印</b>，必须用 0.15 mm SUS301-EH 钢片。</li>
      </ul>
    </div>
  </div>

  <div class="grid">
    <div class="box red">
      <h3>四、防蠕变规程（3D 打印片簧必做）</h3>
      <ul>
        <li><b>闲置卸重</b>：只要不做实验，必须插回 <b><code>P07</code> Y 轴 U 型锁止垫片</b>卸掉 ~128 g 自重，防止 <code>S02</code> 长期蠕变下塌；</li>
        <li><b>测前热身</b>：每次拔出 <code>P07</code> 后<b>静置 3–5 分钟</b>等初始粘弹性变形稳定，再微调 <code>LZ40</code> 接触零点；</li>
        <li><b>首测窗口</b>：锁定 <b><code>G2a @ −5°</code>, <code>U=0.14 m/s</code>, <code>N₀=0.35 N</code></b>（对应静下沉 <code>0.69 mm</code>、下压量 <code>Δy≈0.193 mm</code>，2 mm 反力 <code>3.62 N &lt; 10 N</code>）；<code>−10°</code> 存在轻度调制（CV=0.1023）不作首测。</li>
      </ul>
    </div>
    <div class="box grn">
      <h3>五、E3 挂砝码标定 &amp; 代打发客服话术（复制即用）</h3>
      <ul>
        <li><b>必做标定</b>：PETG 批次/各向异性模量波动可达 ±20–30%，装机后挂砝码实测 <code>k_x</code>（参考 220）、<code>k_y</code>（参考 1800）、<code>k_θ</code>（钢 0.0554）并回代分析脚本；</li>
        <li><b>代打话术</b>：“您好，按包内文件名末尾 <code>_qtyN</code> 用 PETG 打印，共 <b>46 件</b>。<code>P02/P03</code> 用 0.16 mm 树状支撑并清螺母槽；<code>P05/P06/P07/P10A</code> 用 0.12 mm 100% 实心；<b><code>S02</code> 请 0.16 mm×10 层、<code>S04</code> 请 0.12 mm×6 层，均 100% 0° 顺长边平行线填充、≥6 圈墙、象脚补偿 0.15 mm，冷床平放寄回</b>。谢谢！”</li>
      </ul>
    </div>
  </div>

  <div class="ft">
    <span>依据：COMSOL 6.4 校准（springs_3dp_comsol.csv）与 v4_model.py 13 工况闭环（ζ=0.015–0.050 全通 status=2）</span>
    <span>chalk-apparatus-v4r4 · 方案 A 整合打印卡 · 2026-12-29（第 1 / 1 页）</span>
  </div>
</body></html>"""
    with tempfile.TemporaryDirectory() as td:
        hp = Path(td) / "card.html"
        hp.write_text(html_doc, encoding="utf-8")
        subprocess.run(
            [
                str(EDGE_EXE),
                "--headless=new",
                "--disable-gpu",
                "--no-pdf-header-footer",
                f"--print-to-pdf={out_pdf}",
                hp.as_uri(),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    doc = pymupdf.open(out_pdf)
    pc = doc.page_count
    doc.close()
    assert pc == 1, f"{out_pdf.name} 渲染为 {pc} 页（预期严格 1 页）！"
    print(f"[PDF CARD OK] {out_pdf.name} ({pc} page)", flush=True)


def main() -> None:
    geom_rep = json.loads((P3D_DIR / "geometry_report.json").read_text(encoding="utf-8"))
    comsol_map = {}
    cs_path = REPO_ROOT / "simulations" / "FEA_v4r4_3dp_S02_S04_2026-12-29" / "springs_3dp_comsol.csv"
    with cs_path.open("r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            comsol_map[r["id"]] = r

    parts = {p["id"]: p for p in geom_rep["parts"]}
    vol_s02_4 = float(parts["S02_3DP_PETG_SoftY"]["volume_mm3"]) * 4.0 / 1000.0
    vol_s04_6 = float(parts["S04_3DP_PETG_Solid"]["volume_mm3"]) * 6.0 / 1000.0
    total_vol = 255.23 + vol_s02_4 + vol_s04_6

    pdf_1to1 = P3D_DIR / "方案A_3DP_S02与S04_1比1尺寸检验图_A4实际大小.pdf"
    pdf_card = P3D_DIR / "FDM分盘打印与3DP片簧验收卡_方案A_可打印版.pdf"
    txt_readme = P3D_DIR / "FDM切片参数与数量清单_方案A必读.txt"
    out_zip = P3D_DIR / "03_方案A_FDM整合打印包_PETG_13种46件含S02S04.zip"

    build_1to1_inspection_pdf(geom_rep, comsol_map, pdf_1to1)
    build_slicing_card_pdf(pdf_card, vol_s02_4, vol_s04_6, total_vol)

    readme_text = (
        "========================================================================\n"
        "  chalk-apparatus-v4r4 方案 A｜FDM PETG 整合打印包（13 种共 46 件）\n"
        "========================================================================\n"
        f"总实心体积 {total_vol:.2f} cm³（含原 Plan B 11 种 36 件 255.23 cm³ + S02×4 {vol_s02_4:.2f} cm³ + S04×6 {vol_s04_6:.2f} cm³）。\n"
        "所有 STL 文件名末尾 _qtyN 即打印数量；本包不包含 HighY 对照件，请放心全打。\n"
        "\n"
        "【五盘切片参数（0.4 mm 喷嘴，干燥 PETG）】\n"
        "  - 盘 1（P00/P01/P09/P10B ×1）：0.16–0.20 mm 层高，≥5 圈壁，60–80% 填充，局部树状支撑；\n"
        "  - 盘 2（P02/P03 ×1 + P08 ×4）：0.12–0.16 mm 层高，≥5 圈壁，60–80% 填充，树状支撑并清净螺母槽；\n"
        "  - 盘 3（P10A ×1 + P05 ×10 + P06 ×10 + P07 ×5）：0.12 mm 层高，≥5 圈壁，100% 实心，无支撑；\n"
        "  - 盘 4A（S02_3DP_PETG_SoftY_1800Nm_t1p60mm_qty4）：0.16 mm 层高 × 10 层，≥6 圈壁，100% 0° 顺长边平行线填充，象脚补偿 0.15–0.20 mm，冷床(<35°C)取件；\n"
        "  - 盘 4B（S04_3DP_PETG_Solid_220Nm_t0p72mm_qty6）：0.12 mm 层高 ×  6 层，≥6 圈壁，100% 0° 顺长边平行线填充，象脚补偿 0.15–0.20 mm，严禁热撬拉弯。\n"
        "\n"
        "【代打发客服话术（复制即用）】\n"
        "“您好，按压缩包内文件名末尾 _qtyN 数量用 PETG 打印，合计 46 件。\n"
        " P02/P03 用 0.16 mm 树状支撑并大致清下螺母槽；P05/P06/P07/P10A 用 0.12 mm 100% 实心；\n"
        " S02 请用 0.16 mm×10 层、S04 请用 0.12 mm×6 层，两款片簧均需 100% 0° 顺长边平行线填充、\n"
        " ≥6 圈壁、象脚补偿 0.15 mm、无支撑冷床取件并夹硬纸板平放寄回。请报价并确认工期，谢谢！”\n"
        "\n"
        "【关键配套与防坑提醒】\n"
        "  1. S06 θ 交叉片簧仍须用 0.15 mm SUS301-EH 弹簧钢（见 plan_b/01_直发快走丝微激光厂_仅S06片簧6片.zip）；\n"
        "  2. P04A×1 + P04B×1 + P04C×2 仍用 SLA（见 plan_b/02_直发嘉立创SLA_仅P04A_P04B_P04C共4件.zip）；\n"
        "  3. S02/S04 夹持处改用 BOM 已有 M3×12 螺钉 + 标准 M3 大平垫圈，轻拧贴平，免磨 D 形垫圈；\n"
        "  4. 闲置必插 P07 Y 轴锁止垫片防蠕变；测前拔销静置 3–5 min 再对 LZ40 调零并做 E3 挂砝码标定；\n"
        "  5. 打印完成后先用同包《方案A_3DP_S02与S04_1比1尺寸检验图_A4实际大小.pdf》（100% 打印）核对校准尺与五点测厚配对。\n"
    )
    txt_readme.write_text(readme_text, encoding="utf-8-sig")

    # 构建 16 文件整合 ZIP（只读搬运 plan_b 包 3 的 11 个既有 STL）
    assert PLAN_B_FDM_ZIP.is_file()
    with zipfile.ZipFile(PLAN_B_FDM_ZIP, "r") as zsrc, zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zdst:
        copied_stls = 0
        for info in zsrc.infolist():
            if info.filename.lower().endswith(".stl"):
                zdst.writestr(info.filename, zsrc.read(info.filename))
                copied_stls += 1
        assert copied_stls == 11, f"预期复制 11 个既有 STL，实际 {copied_stls}"
        zdst.write(P3D_DIR / "S02_3DP_PETG_SoftY_1800Nm_t1p60mm.stl", arcname="S02_3DP_PETG_SoftY_1800Nm_t1p60mm_qty4.stl")
        zdst.write(P3D_DIR / "S04_3DP_PETG_Solid_220Nm_t0p72mm.stl", arcname="S04_3DP_PETG_Solid_220Nm_t0p72mm_qty6.stl")
        zdst.write(txt_readme, arcname=txt_readme.name)
        zdst.write(pdf_card, arcname=pdf_card.name)
        zdst.write(pdf_1to1, arcname=pdf_1to1.name)

    with zipfile.ZipFile(out_zip, "r") as zchk:
        assert zchk.testzip() is None
        names = zchk.namelist()
        assert len(names) == 16, f"预期 16 文件，实际 {len(names)}"
        print(f"[ZIP OK] {out_zip.name} ({out_zip.stat().st_size} B, {len(names)} files):")
        for nm in names:
            print("  -", nm)


if __name__ == "__main__":
    main()
