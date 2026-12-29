# -*- coding: utf-8 -*-
"""
chalk-apparatus-v4r4 3D 打印版 S02（Y 向）与 S04（X 向）片簧 CAD 生成脚本
========================================================================
全程只读不改任何既有 v4r4 / plan_b / budget_100rmb 归档文件；
输出 5 组改模后的 3D 打印聚合物片簧 STEP + STL 至独立目录 plan_b_3dp_xy/：
  1. S02_3DP_PETG_HighY_6186Nm_t2p40mm  （高刚对照：论证塑料复刻 6186 N/m 阻尼必死）
  2. S02_3DP_PETG_SoftY_1800Nm_t1p60mm  （主推 FDM PETG 软化重调 Y 片簧，目标 1800 N/m）
  3. S04_3DP_PETG_Solid_220Nm_t0p72mm（主推 FDM PETG 实心狗骨 X 片簧，目标 220 N/m）
  4. S02_3DP_SLA_SoftY_1800Nm_t1p50mm   （备选 SLA 韧性树脂 Y 片簧，目标 1800 N/m）
  5. S04_3DP_SLA_Solid_220Nm_t0p70mm （备选 SLA 韧性树脂实心狗骨 X 片簧，目标 220 N/m）

运行方式：
  $env:APPDATA = $env:TEMP; $env:USERPROFILE = $env:TEMP
  & "C:\\Program Files\\FreeCAD 1.1\\bin\\python.exe" -u -X utf8 assets/实验装置/chalk-apparatus-v4r4/plan_b_3dp_xy/build_3dp_s02_s04.py
"""
from __future__ import annotations

import json
import math
import os
import sys

_FC_BIN = r"C:\Program Files\FreeCAD 1.1\bin"
if os.path.isdir(_FC_BIN) and _FC_BIN not in sys.path:
    sys.path.append(_FC_BIN)

import FreeCAD as App
import Mesh
import Part
from FreeCAD import Vector as V

OUT_DIR = os.path.dirname(os.path.abspath(__file__))

# 复用 v4r4 既有夹持接口基准尺寸（零改模 P01/P02/P03/P05）
R_M3_CLR = 1.625          # Ø3.25 mm 过孔
XY_PAD_W = 24.0
XY_PAD_L = 10.0
XY_HOLE_PITCH = 16.0
LX_EFF = 48.0             # S04 有效跨距（全长 68.0 mm）
LY_EFF = 50.0             # S02 有效跨距（全长 70.0 mm）
_BULGE_90 = math.tan(math.pi / 8.0)

# 材料名义参数（与 FEA_v4r2_2026-12-16 保持一致）
RHO_PETG = 1.27e-3        # g/mm^3
RHO_SLA_TAURUS = 1.13e-3  # g/mm^3

# =============================================================================
# 5 组 3D 打印片簧参数（COMSOL 校准环可更新 b_work / b_rail）
# =============================================================================
SPECS = [
    {
        "id": "S02_3DP_PETG_HighY",
        "stem": "S02_3DP_PETG_HighY_6186Nm_t2p40mm",
        "type": "dogbone",
        "axis": "Y",
        "material": "PETG",
        "E_GPa": 2.0,
        "rho_g_mm3": RHO_PETG,
        "target_K": 6185.8,
        "L_eff": LY_EFF,
        "thickness_mm": 2.40,
        "b_work_mm": 13.20,
        "qty_label": "对照(不上机)",
        "desc": "PETG 高刚对照：按 6186 N/m 复刻钢片刚度，用于证明塑料阻尼导致离板失效",
    },
    {
        "id": "S02_3DP_PETG_SoftY",
        "stem": "S02_3DP_PETG_SoftY_1800Nm_t1p60mm",
        "type": "dogbone",
        "axis": "Y",
        "material": "PETG",
        "E_GPa": 2.0,
        "rho_g_mm3": RHO_PETG,
        "target_K": 1800.0,
        "L_eff": LY_EFF,
        "thickness_mm": 1.60,
        "b_work_mm": 12.90,
        "qty_label": "qty4 (2用2备)",
        "desc": "主推 FDM PETG 软化重调 Y 向片簧（10×0.16 mm 层），目标 ky=1800 N/m",
    },
    {
        "id": "S04_3DP_PETG_Solid",
        "stem": "S04_3DP_PETG_Solid_220Nm_t0p72mm",
        "type": "dogbone",
        "axis": "X",
        "material": "PETG",
        "E_GPa": 2.0,
        "rho_g_mm3": RHO_PETG,
        "target_K": 220.0,
        "L_eff": LX_EFF,
        "thickness_mm": 0.72,
        "b_work_mm": 14.94,
        "qty_label": "qty6 (2用4备)",
        "desc": "主推 FDM PETG 实心狗骨 X 向片簧（6×0.12 mm 层，横向刚度比 >400×），目标 kx=220 N/m",
    },
    {
        "id": "S02_3DP_SLA_SoftY",
        "stem": "S02_3DP_SLA_SoftY_1800Nm_t1p50mm",
        "type": "dogbone",
        "axis": "Y",
        "material": "SLA_Taurus",
        "E_GPa": 2.31,
        "rho_g_mm3": RHO_SLA_TAURUS,
        "target_K": 1800.0,
        "L_eff": LY_EFF,
        "thickness_mm": 1.50,
        "b_work_mm": 13.55,
        "qty_label": "qty4 (2用2备)",
        "desc": "备选 SLA 韧性树脂软化重调 Y 向片簧（Somos Taurus 2.31 GPa），目标 ky=1800 N/m",
    },
    {
        "id": "S04_3DP_SLA_Solid",
        "stem": "S04_3DP_SLA_Solid_220Nm_t0p70mm",
        "type": "dogbone",
        "axis": "X",
        "material": "SLA_Taurus",
        "E_GPa": 2.31,
        "rho_g_mm3": RHO_SLA_TAURUS,
        "target_K": 220.0,
        "L_eff": LX_EFF,
        "thickness_mm": 0.70,
        "b_work_mm": 14.12,
        "qty_label": "qty6 (2用4备)",
        "desc": "备选 SLA 韧性树脂实心狗骨 X 向片簧（Somos Taurus 2.31 GPa，横向刚度比 >400×），目标 kx=220 N/m",
    },
]


def _poly_arc_mid(x0: float, y0: float, x1: float, y1: float, bulge: float) -> tuple[float, float]:
    mx = 0.5 * (x0 + x1)
    my = 0.5 * (y0 + y1)
    dx = 0.5 * (x1 - x0)
    dy = 0.5 * (y1 - y0)
    return mx + bulge * dy, my - bulge * dx


def _wire_from_ccw_poly(verts: list[tuple[float, float, float]]) -> Part.Wire:
    edges = []
    n = len(verts)
    for k in range(n):
        x0, y0, b = verts[k]
        x1, y1, _ = verts[(k + 1) % n]
        if abs(b) < 1e-12:
            edges.append(Part.makeLine(V(x0, y0, 0.0), V(x1, y1, 0.0)))
        else:
            pmx, pmy = _poly_arc_mid(x0, y0, x1, y1, b)
            edges.append(Part.Arc(V(x0, y0, 0.0), V(pmx, pmy, 0.0), V(x1, y1, 0.0)).toShape())
    groups = Part.sortEdges(edges)
    if len(groups) != 1:
        raise ValueError(f"2D 轮廓未能形成单一闭合环: {len(groups)}")
    wire = Part.Wire(groups[0])
    if not wire.isClosed():
        raise ValueError("2D 轮廓 wire 未闭合")
    return wire


def _dogbone_verts(
    l_eff: float,
    b_work: float,
    pad_l: float = XY_PAD_L,
    pad_w: float = XY_PAD_W,
    fillet_r: float = 1.5,
    outer_corner_r: float = 1.5,
    shoulder_r: float = 0.5,
) -> list[tuple[float, float, float]]:
    hx = l_eff / 2.0 + pad_l
    hw_pad = pad_w / 2.0
    hw_work = b_work / 2.0
    xs_neck = l_eff / 2.0
    r = max(0.2, min(fillet_r, (pad_w - b_work) / 2.0 - 0.05, pad_l - 0.5))
    if hw_pad - (hw_work + r) < shoulder_r + 0.05:
        raise ValueError(f"肩部直段不足: hw_pad={hw_pad}, hw_work={hw_work}, r={r}, r_sh={shoulder_r}")
    b90 = _BULGE_90
    return [
        (-hx + outer_corner_r, -hw_pad, 0.0),
        (-xs_neck - shoulder_r, -hw_pad, +b90),
        (-xs_neck, -hw_pad + shoulder_r, 0.0),
        (-xs_neck, -hw_work - r, -b90),
        (-xs_neck + r, -hw_work, 0.0),
        (xs_neck - r, -hw_work, -b90),
        (xs_neck, -hw_work - r, 0.0),
        (xs_neck, -hw_pad + shoulder_r, +b90),
        (xs_neck + shoulder_r, -hw_pad, 0.0),
        (hx - outer_corner_r, -hw_pad, +b90),
        (hx, -hw_pad + outer_corner_r, 0.0),
        (hx, hw_pad - outer_corner_r, +b90),
        (hx - outer_corner_r, hw_pad, 0.0),
        (xs_neck + shoulder_r, hw_pad, +b90),
        (xs_neck, hw_pad - shoulder_r, 0.0),
        (xs_neck, hw_work + r, -b90),
        (xs_neck - r, hw_work, 0.0),
        (-xs_neck + r, hw_work, -b90),
        (-xs_neck, hw_work + r, 0.0),
        (-xs_neck, hw_pad - shoulder_r, +b90),
        (-xs_neck - shoulder_r, hw_pad, 0.0),
        (-hx + outer_corner_r, hw_pad, +b90),
        (-hx, hw_pad - outer_corner_r, 0.0),
        (-hx, -hw_pad + outer_corner_r, +b90),
    ]


def _rounded_rect_verts(hx: float, hy: float, r: float) -> list[tuple[float, float, float]]:
    b90 = _BULGE_90
    return [
        (-hx + r, -hy, 0.0),
        (hx - r, -hy, +b90),
        (hx, -hy + r, 0.0),
        (hx, hy - r, +b90),
        (hx - r, hy, 0.0),
        (-hx + r, hy, +b90),
        (-hx, hy - r, 0.0),
        (-hx, -hy + r, +b90),
    ]


def _build_dogbone(spec: dict) -> Part.Shape:
    l_eff = float(spec["L_eff"])
    t = float(spec["thickness_mm"])
    b_work = float(spec["b_work_mm"])
    verts = _dogbone_verts(l_eff, b_work)
    face = Part.Face(_wire_from_ccw_poly(verts))
    solid = face.extrude(V(0, 0, t))
    hx_hole = l_eff / 2.0 + 5.0
    for sx in (-hx_hole, hx_hole):
        for sy in (-XY_HOLE_PITCH / 2.0, XY_HOLE_PITCH / 2.0):
            solid = solid.cut(Part.makeCylinder(R_M3_CLR, t + 2.0, V(sx, sy, -1.0), V(0, 0, 1)))
    return solid.removeSplitter()


def _build_double_rail(spec: dict) -> Part.Shape:
    l_eff = float(spec["L_eff"])
    t = float(spec["thickness_mm"])
    b_rail = float(spec["b_rail_mm"])
    win_hx = float(spec["win_half_x_mm"])
    win_r = float(spec["win_fillet_r_mm"])
    hx = l_eff / 2.0 + XY_PAD_L
    hy = XY_PAD_W / 2.0
    win_hy = hy - b_rail
    if win_hy <= win_r + 0.5:
        raise ValueError(f"双边轨道窗口半高过小: win_hy={win_hy}, win_r={win_r}")
    if win_hx >= l_eff / 2.0 - 0.1:
        raise ValueError(f"窗口须在跨距内保留实心领口: win_hx={win_hx}, L_eff/2={l_eff / 2.0}")

    outer_face = Part.Face(_wire_from_ccw_poly(_rounded_rect_verts(hx, hy, 1.5)))
    solid = outer_face.extrude(V(0, 0, t))

    win_face = Part.Face(_wire_from_ccw_poly(_rounded_rect_verts(win_hx, win_hy, win_r)))
    win_solid = win_face.extrude(V(0, 0, t + 2.0))
    win_solid.translate(V(0, 0, -1.0))
    solid = solid.cut(win_solid)

    hx_hole = l_eff / 2.0 + 5.0
    for sx in (-hx_hole, hx_hole):
        for sy in (-XY_HOLE_PITCH / 2.0, XY_HOLE_PITCH / 2.0):
            solid = solid.cut(Part.makeCylinder(R_M3_CLR, t + 2.0, V(sx, sy, -1.0), V(0, 0, 1)))
    return solid.removeSplitter()


def _bolt_stack_check(t_y_mm: float, t_x_mm: float, label: str) -> dict:
    """核验沿用原 P01/P02/P03/P05 不改模时改用 M3×12（STD-05 已有）的夹持与余隙。"""
    bolt_len = 12.0
    p05_t = 2.00
    washer_t = 0.50
    nut_h = 2.40  # DIN934 M3 标准六角螺母高

    # P01: Y 浅槽深 0.30 mm，槽底以下热熔盲孔深 8.90 mm (M3×6×OD4.2 沉于槽底 0.10 mm)
    p01_stack_seated = (t_y_mm - 0.30) + p05_t + washer_t
    p01_stack_unseated = t_y_mm + p05_t + washer_t
    p01_insert_in = bolt_len - p01_stack_seated
    p01_bottom_clr = 8.90 - p01_insert_in

    # P02 Y 端: 槽底至螺母bearing面 3.40 mm (up_z1 - 3.70 vs up_z1 - 0.30)
    p02_y_to_nut = 3.40 + (t_y_mm - 0.30) + p05_t + washer_t
    p02_y_protrusion = bolt_len - (p02_y_to_nut + nut_h)

    # P02/P03 X 端: MJF 槽深 0.40 mm，槽底至螺母面 3.30 mm
    p023_x_to_nut = 3.30 + (t_x_mm - 0.40) + p05_t + washer_t
    p023_x_protrusion = bolt_len - (p023_x_to_nut + nut_h)

    # 无沉槽保守口径 (假设完全不沉入浅槽)
    p02_y_protrusion_cons = bolt_len - (3.40 + t_y_mm + p05_t + washer_t + nut_h)
    p023_x_protrusion_cons = bolt_len - (3.30 + t_x_mm + p05_t + washer_t + nut_h)

    return {
        "config": label,
        "bolt": "M3×12 (DIN912, STD-05 已有)",
        "t_y_mm": t_y_mm,
        "t_x_mm": t_x_mm,
        "P01_stack_seated_mm": round(p01_stack_seated, 2),
        "P01_stack_unseated_mm": round(p01_stack_unseated, 2),
        "P01_depth_into_8p9mm_hole_mm": round(p01_insert_in, 2),
        "P01_tip_clearance_mm": round(p01_bottom_clr, 2),
        "P01_full_6mm_brass_engaged": p01_insert_in >= 6.10,
        "P01_no_bottoming": p01_bottom_clr >= 0.50,
        "P02_Y_to_nut_mm": round(p02_y_to_nut, 2),
        "P02_Y_protrusion_past_nut_mm": round(p02_y_protrusion, 2),
        "P02_Y_protrusion_conservative_mm": round(p02_y_protrusion_cons, 2),
        "P02_P03_X_to_nut_mm": round(p023_x_to_nut, 2),
        "P02_P03_X_protrusion_past_nut_mm": round(p023_x_protrusion, 2),
        "P02_P03_X_protrusion_conservative_mm": round(p023_x_protrusion_cons, 2),
    }


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    parts_out = []
    for spec in SPECS:
        if spec["type"] == "dogbone":
            shp = _build_dogbone(spec)
        else:
            shp = _build_double_rail(spec)

        bb = shp.BoundBox
        shp.translate(V(-(bb.XMin + bb.XMax) / 2.0, -(bb.YMin + bb.YMax) / 2.0, -bb.ZMin))
        bb = shp.BoundBox
        assert shp.isValid(), f"{spec['stem']} invalid shape"
        assert len(shp.Solids) == 1, f"{spec['stem']} solids={len(shp.Solids)}"
        assert abs(bb.ZMin) < 1e-5, f"{spec['stem']} zmin={bb.ZMin}"

        step_p = os.path.join(OUT_DIR, f"{spec['stem']}.step")
        stl_p = os.path.join(OUT_DIR, f"{spec['stem']}.stl")
        shp.exportStep(step_p)
        m = Mesh.Mesh(shp.tessellate(0.03))
        assert m.isSolid() and not m.hasNonManifolds(), f"{spec['stem']} mesh check failed"
        m.write(stl_p)

        vol_mm3 = float(shp.Volume)
        mass_g = vol_mm3 * float(spec["rho_g_mm3"])
        entry = {
            **spec,
            "step_file": f"{spec['stem']}.step",
            "stl_file": f"{spec['stem']}.stl",
            "valid": bool(shp.isValid()),
            "solids": len(shp.Solids),
            "zmin_mm": round(bb.ZMin, 6),
            "bbox_mm": [round(bb.XLength, 3), round(bb.YLength, 3), round(bb.ZLength, 3)],
            "volume_mm3": round(vol_mm3, 2),
            "mass_g": round(mass_g, 3),
            "stl_facets": int(m.CountFacets),
            "stl_solid": bool(m.isSolid()),
            "stl_nonmanifolds": bool(m.hasNonManifolds()),
        }
        # 计算自由跨距部分体积（用于广义质量半重）
        span_box = Part.makeBox(float(spec["L_eff"]), 30.0, 10.0, V(-float(spec["L_eff"]) / 2.0, -15.0, -2.0))
        span_shp = shp.common(span_box)
        entry["span_volume_mm3"] = round(float(span_shp.Volume), 2)
        entry["span_mass_g"] = round(float(span_shp.Volume) * float(spec["rho_g_mm3"]), 3)
        parts_out.append(entry)
        print(
            f"[OK] {spec['stem']} | bbox={entry['bbox_mm']} vol={entry['volume_mm3']} mm3 "
            f"mass={entry['mass_g']} g span_mass={entry['span_mass_g']} g facets={entry['stl_facets']}",
            flush=True,
        )

    bolt_checks = [
        _bolt_stack_check(1.60, 0.72, "PETG_SoftY_1800Nm + PETG_Solid_220Nm"),
        _bolt_stack_check(1.50, 0.70, "SLA_SoftY_1800Nm + SLA_Solid_220Nm"),
        _bolt_stack_check(2.40, 0.72, "PETG_HighY_6186Nm_control + PETG_Solid_220Nm"),
    ]
    report = {
        "design_version": "chalk-apparatus-v4r4-plan_b_3dp_xy",
        "zero_cad_edit_to_v4r4_base": True,
        "parts": parts_out,
        "m3x12_bolt_stack_checks": bolt_checks,
    }
    rep_p = os.path.join(OUT_DIR, "geometry_report.json")
    with open(rep_p, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"[SAVED] {rep_p}", flush=True)


if __name__ == "__main__":
    main()
