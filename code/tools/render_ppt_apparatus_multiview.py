# -*- coding: utf-8 -*-
"""
Render a 4-panel multi-view 3D illustration of the latest chalk apparatus:
  v4r4 Plan B + Option A COMSOL-calibrated 3DP PETG flexures (S02 / S04)
  + SUS301-EH S06 crossed flexures + G2a cone chalk (-5 deg).

Strictly READ-ONLY on assets/实验装置/chalk-apparatus-v4r4/.
Writes ONLY to:
  docs/研究记录/实验汇报/chalk_trick_final_v1_ppt169_20261228/images/cad_v4r4_planA_multiview.png

Run with FreeCAD 1.1 Python:
  $env:APPDATA = $env:TEMP; $env:USERPROFILE = $env:TEMP
  & "C:\\Program Files\\FreeCAD 1.1\\bin\\python.exe" -u -X utf8 code/tools/render_ppt_apparatus_multiview.py
"""
from __future__ import annotations

import os
import sys

_FC_BIN = r"C:\Program Files\FreeCAD 1.1\bin"
if os.path.isdir(_FC_BIN) and _FC_BIN not in sys.path:
    sys.path.append(_FC_BIN)

import FreeCAD as App
import Part
from FreeCAD import Vector as V

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
V4R4_DIR = os.path.join(ROOT, "assets", "实验装置", "chalk-apparatus-v4r4")
FCSTD_PATH = os.path.join(V4R4_DIR, "chalk_apparatus_v4r4_routeB_G2a.FCStd")
P3DP_DIR = os.path.join(V4R4_DIR, "plan_b_3dp_xy")
S02_3DP_STEP = os.path.join(P3DP_DIR, "S02_3DP_PETG_SoftY_1800Nm_t1p60mm.step")
S04_3DP_STEP = os.path.join(P3DP_DIR, "S04_3DP_PETG_Solid_220Nm_t0p72mm.step")
P05_STEP = os.path.join(V4R4_DIR, "optional_3d_backup", "P05_clamp_plate_XY.step")

OUT_PNG = os.path.join(
    ROOT,
    "docs",
    "研究记录",
    "实验汇报",
    "chalk_trick_final_v1_ppt169_20261228",
    "images",
    "cad_v4r4_planA_multiview.png",
)

# Exact geometry constants from build_chalk_apparatus_v4r4.py
PIVOT_H = V(-19.939, 0.0, 121.652)
CX = PIVOT_H.x
P03_Z_BOT = PIVOT_H.z + 23.0
P03_Z_TOP = P03_Z_BOT + 15.0
LX_EFF = 48.0
LY_EFF = 50.0
Y_SPRING_SPAN = 26.0
P02_Z_BOT = P03_Z_TOP + LX_EFF
P02_Y_Z_BOT = P02_Z_BOT + 20.0
P02_Y_Z_TOP = P02_Y_Z_BOT + Y_SPRING_SPAN
Y_SPR_X0 = CX + 34.0
Y_SPR_X1 = Y_SPR_X0 + LY_EFF
X_SPRING_SPAN = 38.0
POCKET_DEPTH_MJF = 0.40
POCKET_DEPTH_CNC = 0.30
PLATE_THK = 2.00
TX_S04_3DP = 0.72
TY_S02_3DP = 1.60


def hex_to_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


PALETTE = {
    "frame": hex_to_rgb("#CFD8DF"),
    "rails": hex_to_rgb("#7A8B99"),
    "carriage": hex_to_rgb("#98A7B3"),
    "blackboard": hex_to_rgb("#244238"),
    "z_stage": hex_to_rgb("#4A6572"),
    "loadcell": hex_to_rgb("#D6A84E"),
    "petg_struct": hex_to_rgb("#2E6B8A"),      # P00, P01, P09, P10A
    "petg_motion": hex_to_rgb("#688194"),      # P02, P03, P08
    "petg_clamp": hex_to_rgb("#8FA5B5"),       # P05, theta clamp plates
    "flex_3dp": hex_to_rgb("#1CA394"),         # S02/S04 3DP PETG flexures (highlighted)
    "sla_chuck": hex_to_rgb("#C05227"),        # P04A, P04B, P04C
    "steel_s06": hex_to_rgb("#D99A26"),        # S06 SUS301-EH steel crossed flexures
    "lock_shims": hex_to_rgb("#B84233"),       # P07 lock U-shims
    "chalk": hex_to_rgb("#F2EFE6"),            # G2a cone chalk
}


def center_xy_z0(shp: Part.Shape) -> Part.Shape:
    s = shp.copy()
    bb = s.BoundBox
    s.translate(V(-0.5 * (bb.XMin + bb.XMax), -0.5 * (bb.YMin + bb.YMax), -bb.ZMin))
    return s


def tessellate_to_tris(shape: Part.Shape, deflection: float) -> tuple[np.ndarray, np.ndarray]:
    pts, facets = shape.tessellate(deflection)
    if not facets:
        return np.zeros((0, 3, 3), dtype=np.float64), np.zeros((0, 3), dtype=np.float64)
    p = np.array([(v.x, v.y, v.z) for v in pts], dtype=np.float64)
    f = np.array(facets, dtype=np.int64)
    verts = p[f]
    e1 = verts[:, 1, :] - verts[:, 0, :]
    e2 = verts[:, 2, :] - verts[:, 0, :]
    norms = np.cross(e1, e2)
    return verts, norms


def shade_colors(base_rgb, normals, light_dir=(0.45, -0.58, 0.68), ambient=0.46):
    ld = np.array(light_dir, dtype=np.float64)
    ld /= np.linalg.norm(ld)
    n_len = np.linalg.norm(normals, axis=1, keepdims=True)
    n_unit = np.divide(normals, np.maximum(n_len, 1e-9))
    diff = np.abs(n_unit @ ld)
    intensity = ambient + (1.0 - ambient) * diff
    return np.clip(np.array(base_rgb)[None, :] * intensity[:, None], 0.0, 1.0)


def draw_group(ax, verts: np.ndarray, norms: np.ndarray, rgb, alpha: float = 1.0, edge_lw: float = 0.0):
    if len(verts) == 0:
        return
    colors = shade_colors(rgb, norms)
    rgba = np.concatenate([colors, np.full((len(colors), 1), alpha)], axis=1)
    poly = Poly3DCollection(verts, facecolors=rgba, edgecolors="none", linewidths=edge_lw)
    ax.add_collection3d(poly)


def set_box(ax, xlim, ylim, zlim, ortho: bool = False):
    cx, cy, cz = np.mean(xlim), np.mean(ylim), np.mean(zlim)
    rx = 0.5 * (xlim[1] - xlim[0])
    ry = 0.5 * (ylim[1] - ylim[0])
    rz = 0.5 * (zlim[1] - zlim[0])
    r = max(rx, ry, rz)
    ax.set_xlim(cx - r, cx + r)
    ax.set_ylim(cy - r, cy + r)
    ax.set_zlim(cz - r, cz + r)
    ax.set_box_aspect([1, 1, 1])
    if ortho:
        ax.set_proj_type("ortho")


def clean_3d_axes(ax, show_labels: bool = True, hide_y: bool = False):
    ax.set_facecolor("#FFFFFF")
    for pane in (ax.xaxis.pane, ax.yaxis.pane, ax.zaxis.pane):
        pane.fill = False
        pane.set_edgecolor("#DDE4EA")
        pane.set_linewidth(0.7)
    ax.xaxis._axinfo["grid"]["color"] = "#E8EEF2"
    ax.yaxis._axinfo["grid"]["color"] = "#E8EEF2"
    ax.zaxis._axinfo["grid"]["color"] = "#E8EEF2"
    ax.xaxis._axinfo["grid"]["linewidth"] = 0.6
    ax.yaxis._axinfo["grid"]["linewidth"] = 0.6
    ax.zaxis._axinfo["grid"]["linewidth"] = 0.6
    ax.tick_params(labelsize=7.5, colors="#5C6F7E", pad=1)
    if show_labels:
        ax.set_xlabel("X 切向 (mm)", fontsize=8.5, color="#3D4B57", labelpad=4)
        if not hide_y:
            ax.set_ylabel("Y 横向 (mm)", fontsize=8.5, color="#3D4B57", labelpad=4)
        ax.set_zlabel("Z 法向 (mm)", fontsize=8.5, color="#3D4B57", labelpad=4)
    if hide_y:
        ax.set_yticks([])
        ax.set_ylabel("")


def load_assembly_meshes():
    doc = App.openDocument(FCSTD_PATH)
    objs = {o.Name: o.Shape.copy() for o in doc.Objects if hasattr(o, "Shape")}
    App.closeDocument(doc.Name)

    # Extract S06 steel blades (4 solids, ZMax < 145) & theta clamp plates (8 solids, ZMax < 145)
    s06_solids = [s for s in objs["SpringBladesRouteB_S02"].Solids if s.BoundBox.ZMax < 145.0]
    th_plate_solids = [s for s in objs["ClampPlatesXYTheta"].Solids if s.BoundBox.ZMax < 145.0]
    print(f"Extracted S06 solids: {len(s06_solids)} (expected 4), theta plates: {len(th_plate_solids)} (expected 8)")
    if len(s06_solids) != 4 or len(th_plate_solids) != 8:
        raise RuntimeError(f"Unexpected solid counts: S06={len(s06_solids)}, theta_plates={len(th_plate_solids)}")

    # Load Option A 3DP PETG flexures and P05 clamp plates
    s02_3dp = center_xy_z0(Part.read(S02_3DP_STEP))
    s04_3dp = center_xy_z0(Part.read(S04_3DP_STEP))
    p05_base = center_xy_z0(Part.read(P05_STEP))
    print("S02_3DP bbox:", [round(v, 3) for v in (s02_3dp.BoundBox.XLength, s02_3dp.BoundBox.YLength, s02_3dp.BoundBox.ZLength)])
    print("S04_3DP bbox:", [round(v, 3) for v in (s04_3dp.BoundBox.XLength, s04_3dp.BoundBox.YLength, s04_3dp.BoundBox.ZLength)])
    print("P05 bbox:    ", [round(v, 3) for v in (p05_base.BoundBox.XLength, p05_base.BoundBox.YLength, p05_base.BoundBox.ZLength)])

    flex_3dp_list = []
    p05_list = []

    # 1) X blades (S04_3DP_PETG_Solid, tx=0.72 mm) + 4x X P05 plates
    z_xmid = 0.5 * (P03_Z_TOP + P02_Z_BOT)
    for sx, n_dir in [(-X_SPRING_SPAN / 2.0, -1.0), (X_SPRING_SPAN / 2.0, 1.0)]:
        b = s04_3dp.copy()
        b.rotate(V(0, 0, 0), V(0, 1, 0), -90.0)
        x_face = CX + sx - n_dir * (POCKET_DEPTH_MJF - 0.02)
        if n_dir < 0:
            b.translate(V(x_face, 0.0, z_xmid))
        else:
            b.translate(V(x_face + TX_S04_3DP, 0.0, z_xmid))
        flex_3dp_list.append(b)
        for z_pl in (P02_Z_BOT + 5.0, P03_Z_TOP - 5.0):
            pl = p05_base.copy()
            pl.rotate(V(0, 0, 0), V(0, 0, 1), 90.0)
            pl.rotate(V(0, 0, 0), V(0, 1, 0), -90.0)
            if n_dir < 0:
                pl.translate(V(x_face - TX_S04_3DP - 0.02, 0.0, z_pl))
            else:
                pl.translate(V(x_face + TX_S04_3DP + PLATE_THK + 0.02, 0.0, z_pl))
            p05_list.append(pl)

    # 2) Y blades (S02_3DP_PETG_SoftY, ty=1.60 mm) + 4x Y P05 plates
    x_ymid = 0.5 * (Y_SPR_X0 + Y_SPR_X1)
    for z_face, n_dir in [(P02_Y_Z_BOT, -1.0), (P02_Y_Z_TOP, 1.0)]:
        b = s02_3dp.copy()
        z_seat = z_face - n_dir * (POCKET_DEPTH_CNC - 0.02)
        if n_dir < 0:
            b.translate(V(x_ymid, 0.0, z_seat - TY_S02_3DP))
        else:
            b.translate(V(x_ymid, 0.0, z_seat))
        flex_3dp_list.append(b)
        for x_pl in (Y_SPR_X0 - 5.0, Y_SPR_X1 + 5.0):
            pl = p05_base.copy()
            pl.rotate(V(0, 0, 0), V(0, 0, 1), 90.0)
            if n_dir < 0:
                pl.translate(V(x_pl, 0.0, z_seat - TY_S02_3DP - PLATE_THK - 0.02))
            else:
                pl.translate(V(x_pl, 0.0, z_seat + TY_S02_3DP + 0.02))
            p05_list.append(pl)

    for idx, b in enumerate(flex_3dp_list):
        bb = b.BoundBox
        print(f"3DP blade {idx} bb: X=[{bb.XMin:.2f},{bb.XMax:.2f}] Y=[{bb.YMin:.2f},{bb.YMax:.2f}] Z=[{bb.ZMin:.2f},{bb.ZMax:.2f}]")

    # Assemble tessellated draw list: (key, verts, norms, color_key, alpha_full, alpha_core)
    # Visualization-only cropped blackboard patch for close-up views (never touches CAD)
    bb_crop = Part.makeBox(190.0, 100.0, 6.0, V(-68.0, -50.0, 46.0))
    entries = [
        ("frame", objs["AluminumFrameGantry"], 0.16, "frame", 0.50),
        ("rails", objs["LinearStageDrive"], 0.14, "rails", 0.92),
        ("carriage", objs["StageCarriage"], 0.14, "carriage", 0.95),
        ("blackboard", objs["BlackboardSample"], 0.14, "blackboard", 0.96),
        ("blackboard_crop", bb_crop, 0.25, "blackboard", 0.92),
        ("p08", objs["P08_CornerClamps"], 0.08, "petg_motion", 0.96),
        ("p00", objs["P00_GantryZAdapter"], 0.10, "petg_struct", 0.96),
        ("p09", objs["P09_ZColumnSpacer"], 0.10, "petg_struct", 0.96),
        ("z_stage", objs["ZMicroStage"], 0.12, "z_stage", 0.95),
        ("p10a", objs["P10A_LoadCellTopSpacer"], 0.08, "petg_struct", 0.96),
        ("loadcell", objs["LoadCell10N"], 0.10, "loadcell", 0.96),
        ("p01", objs["P01_FlexureBase"], 0.07, "petg_struct", 0.96),
        ("p02", objs["P02_MidBridge"], 0.06, "petg_motion", 0.96),
        ("p03", objs["P03_FloatingStage"], 0.06, "petg_motion", 0.96),
        ("p04a", objs["P04A_ThetaRotor"], 0.05, "sla_chuck", 0.97),
        ("p04b", objs["P04B_SwivelHolder"], 0.05, "sla_chuck", 0.97),
        ("p04c", objs["P04C_ColletConeG2a"], 0.05, "sla_chuck", 0.97),
        ("p05_xy", Part.makeCompound(p05_list), 0.05, "petg_clamp", 0.96),
        ("p06_th", Part.makeCompound(th_plate_solids), 0.05, "petg_clamp", 0.96),
        ("s02_s04", Part.makeCompound(flex_3dp_list), 0.04, "flex_3dp", 0.99),
        ("s06", Part.makeCompound(s06_solids), 0.04, "steel_s06", 0.99),
        ("p07", objs["P07_LockUShims"], 0.05, "lock_shims", 0.98),
        ("chalk", objs["ChalkStick_G2a"], 0.05, "chalk", 0.99),
    ]

    meshes = {}
    for key, shp, defl, ckey, alpha in entries:
        v, n = tessellate_to_tris(shp, defl)
        meshes[key] = (v, n, PALETTE[ckey], alpha)
        print(f"  mesh {key:10s}: {len(v):6d} tris")
    return meshes


def render():
    os.makedirs(os.path.dirname(OUT_PNG), exist_ok=True)
    meshes = load_assembly_meshes()

    fig = plt.figure(figsize=(14.4, 9.0), dpi=200)
    fig.patch.set_facecolor("#FFFFFF")

    full_keys = [k for k in meshes.keys() if k != "blackboard_crop"]
    core_keys = [
        "blackboard_crop", "p01", "p02", "p03", "p04a", "p04b", "p04c",
        "p05_xy", "p06_th", "s02_s04", "s06", "p07", "chalk",
    ]
    side_keys = core_keys + ["loadcell", "p10a"]

    # Panel A: Full assembly isometric overview
    ax1 = fig.add_subplot(2, 2, 1, projection="3d")
    for k in full_keys:
        v, n, rgb, alpha = meshes[k]
        draw_group(ax1, v, n, rgb, alpha=alpha)
    set_box(ax1, (-305, 305), (-130, 130), (0, 435), ortho=False)
    ax1.view_init(elev=20, azim=-52)
    clean_3d_axes(ax1, show_labels=True)
    ax1.set_title("A. 整机等轴测总览（v4r4 龙门滑台 + 方案 A 柔度头）", fontsize=10.5, fontweight="bold", color="#2E6B8A", pad=2)

    # Panel B: Side orthographic view (XZ plane)
    ax2 = fig.add_subplot(2, 2, 2, projection="3d")
    for k in side_keys:
        v, n, rgb, alpha = meshes[k]
        draw_group(ax2, v, n, rgb, alpha=alpha)
    set_box(ax2, (-68, 168), (-50, 50), (44, 282), ortho=True)
    ax2.view_init(elev=0, azim=-90)
    clean_3d_axes(ax2, show_labels=True, hide_y=True)
    ax2.plot([-1, 32], [0, 0], [184, 184], color="#1CA394", lw=1.0, zorder=210)
    ax2.text(36, 0, 184, "S04 (X)\nPETG 0.72 mm", fontsize=8.0, color="#167C71", fontweight="bold",
             ha="left", va="center", zorder=220,
             bbox=dict(facecolor="#FFFFFF", edgecolor="#1CA394", boxstyle="square,pad=0.22", lw=0.8))
    ax2.plot([74, 96], [0, 0], [227, 214], color="#1CA394", lw=1.0, zorder=210)
    ax2.text(98, 0, 210, "S02 (Y)\nPETG 1.60 mm", fontsize=8.0, color="#167C71", fontweight="bold",
             ha="left", va="center", zorder=220,
             bbox=dict(facecolor="#FFFFFF", edgecolor="#1CA394", boxstyle="square,pad=0.22", lw=0.8))
    ax2.plot([-14, 16], [0, 0], [116, 116], color="#D99A26", lw=1.0, zorder=210)
    ax2.text(20, 0, 116, "S06 (θ)\nSUS301 0.15 mm", fontsize=7.8, color="#9E6C14", fontweight="bold",
             ha="left", va="center", zorder=220,
             bbox=dict(facecolor="#FFFFFF", edgecolor="#D99A26", boxstyle="square,pad=0.20", lw=0.8))
    ax2.text(4, 0, 76, r"$\theta_0 = -5^\circ$" + "\nL_out = 60.5 mm", fontsize=8.2, color="#C05227",
             fontweight="bold", ha="left", va="center", zorder=220,
             bbox=dict(facecolor="#FFFFFF", edgecolor="#C05227", boxstyle="square,pad=0.22", lw=0.8))
    ax2.set_title("B. 正侧视图 XZ（正交）：Z→Y→X→θ 串联链与 G2a 倾角", fontsize=10.5, fontweight="bold", color="#2E6B8A", pad=2)

    # Panel C: Flexure core zoomed isometric
    ax3 = fig.add_subplot(2, 2, 3, projection="3d")
    for k in core_keys:
        v, n, rgb, alpha = meshes[k]
        draw_group(ax3, v, n, rgb, alpha=alpha)
    set_box(ax3, (-66, 116), (-46, 46), (46, 260), ortho=False)
    ax3.view_init(elev=18, azim=-40)
    clean_3d_axes(ax3, show_labels=True)
    ax3.set_title("C. 柔度核心放大（前斜等轴测）：3DP S02/S04 + 钢片 S06", fontsize=10.5, fontweight="bold", color="#2E6B8A", pad=2)

    # Panel D: Elevated rear-oblique complementary view
    ax4 = fig.add_subplot(2, 2, 4, projection="3d")
    for k in core_keys:
        v, n, rgb, alpha = meshes[k]
        draw_group(ax4, v, n, rgb, alpha=alpha)
    set_box(ax4, (-66, 116), (-46, 46), (46, 260), ortho=False)
    ax4.view_init(elev=36, azim=132)
    clean_3d_axes(ax4, show_labels=True)
    ax4.set_title("D. 俯斜后视互补视角：实心狗骨 S04 与对称交叉 S06", fontsize=10.5, fontweight="bold", color="#2E6B8A", pad=2)

    legend_items = [
        Patch(facecolor=PALETTE["frame"], edgecolor="#7A8B99", linewidth=0.6, label="2020 铝型材龙门架 / 双光轴 GT2 滑台"),
        Patch(facecolor=PALETTE["petg_struct"], label="FDM PETG 结构件（P00/P01/P09/P10A）"),
        Patch(facecolor=PALETTE["petg_motion"], label="FDM PETG 运动件与夹码（P02/P03/P08）"),
        Patch(facecolor=PALETTE["petg_clamp"], label="FDM PETG 压板（P05/P06）"),
        Patch(facecolor=PALETTE["flex_3dp"], label="方案 A 3DP PETG 片簧（S02 1.60 / S04 0.72 mm）"),
        Patch(facecolor=PALETTE["steel_s06"], label="SUS301-EH 弹簧钢 S06（0.15 mm 交叉枢轴）"),
        Patch(facecolor=PALETTE["sla_chuck"], label="SLA 韧性树脂调角夹头（P04A/B/C）"),
        Patch(facecolor=PALETTE["lock_shims"], label="P07 锁止 U 型垫片（双模式/防蠕变）"),
    ]
    fig.legend(
        handles=legend_items,
        loc="lower center",
        ncol=4,
        frameon=True,
        facecolor="#F7F9FA",
        edgecolor="#CFD8DF",
        fontsize=8.3,
        bbox_to_anchor=(0.5, 0.015),
        handlelength=1.5,
        columnspacing=1.4,
    )
    fig.subplots_adjust(left=0.015, right=0.985, top=0.955, bottom=0.135, wspace=0.02, hspace=0.13)
    fig.savefig(OUT_PNG, dpi=200, facecolor="#FFFFFF")
    plt.close(fig)
    print(f"Saved: {OUT_PNG} ({os.path.getsize(OUT_PNG):,} bytes)")


if __name__ == "__main__":
    render()
