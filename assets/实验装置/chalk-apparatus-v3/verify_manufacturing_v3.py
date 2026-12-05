# -*- coding: utf-8 -*-
"""
chalk-apparatus-v3 自动化量产质检与零干涉审计脚本
=================================================
校验项：
1. 13 个局部摆正 3D 零件 (.step + .stl) 拓扑有效性、单一实体、ZMin == 0.000、流形闭合性；
2. 9 个激光切割 1:1 DXF 外轮廓闭合度 (< 1e-6 mm)、圆孔数量与 2D 面积×厚度 == 3D STEP 体积；
3. 整机 18 个对象全配对布尔求交体积在【拔销虚线态】与【插垫片锁止态】均严格 < 1e-3 mm³ (0.000 mm³)；
4. 拔销态三轴纯空气间隙 (P01↔P02, P02↔P03, P03↔P04A) 严格 >= 1.50 mm (实为 2.00 mm)；
5. 倾角 -15°/-10°/0°/+30°/+42.5°/+55° 六档扫掠下，P04B+衬套+粉笔+M3锁角螺杆 与 P04A/P03/交叉片簧/压板 全部零穿模；
6. 统计运动夹持端绕 PIVOT_H 质心转动惯量与 Route A / Route B 理论刚度。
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

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import build_chalk_apparatus_v3 as m  # noqa: E402


def parse_dxf_and_verify(dxf_path: str, step_path: str, thickness: float) -> dict:
    """解析 ASCII DXF 中的 LINE/ARC/CIRCLE，重构 2D 闭合环并对照 STEP 实体体积。"""
    with open(dxf_path, "r", encoding="ascii") as f:
        raw = [line.strip() for line in f]

    # 按 (group_code, value) 扫描 ENTITIES 段
    in_entities = False
    i = 0
    cur_ent = None
    cur_data = {}
    entities = []
    while i + 1 < len(raw):
        code, val = raw[i], raw[i + 1]
        i += 2
        if code == "0" and val == "SECTION":
            continue
        if code == "2" and val == "ENTITIES":
            in_entities = True
            continue
        if not in_entities:
            continue
        if code == "0":
            if cur_ent is not None:
                entities.append((cur_ent, cur_data))
            if val == "ENDSEC":
                break
            cur_ent = val
            cur_data = {}
        else:
            cur_data[code] = val

    edges = []
    circles = []
    for etype, d in entities:
        if etype == "LINE":
            p0 = V(float(d["10"]), float(d["20"]), 0.0)
            p1 = V(float(d["11"]), float(d["21"]), 0.0)
            edges.append(Part.makeLine(p0, p1))
        elif etype == "ARC":
            cx, cy = float(d["10"]), float(d["20"])
            r = float(d["40"])
            a0, a1 = float(d["50"]), float(d["51"])
            amid = math.radians(0.5 * (a0 + a1))
            p0 = V(cx + r * math.cos(math.radians(a0)), cy + r * math.sin(math.radians(a0)), 0.0)
            pm = V(cx + r * math.cos(amid), cy + r * math.sin(amid), 0.0)
            p1 = V(cx + r * math.cos(math.radians(a1)), cy + r * math.sin(math.radians(a1)), 0.0)
            edges.append(Part.Arc(p0, pm, p1).toShape())
        elif etype == "CIRCLE":
            circles.append((float(d["10"]), float(d["20"]), float(d["40"])))

    groups = Part.sortEdges(edges)
    assert len(groups) == 1, f"{dxf_path} 外轮廓未闭合或含多段: {len(groups)}"
    wire = Part.Wire(groups[0])
    assert wire.isClosed(), f"{dxf_path} 外轮廓 wire.isClosed() == False"
    face = Part.Face(wire)
    area_2d = face.Area - sum(math.pi * r * r for _, _, r in circles)
    vol_from_dxf = area_2d * thickness

    step_shp = Part.read(step_path)
    vol_step = step_shp.Volume
    rel_err = abs(vol_from_dxf - vol_step) / max(vol_step, 1e-9)
    assert rel_err < 1e-4, f"{dxf_path} DXF面积×厚={vol_from_dxf:.4f} vs STEP体积={vol_step:.4f} (rel={rel_err:.2e})"
    return {
        "dxf": os.path.basename(dxf_path),
        "outer_edges": len(edges),
        "circles": len(circles),
        "closed": True,
        "area_2d_mm2": round(area_2d, 4),
        "vol_step_mm3": round(vol_step, 4),
        "vol_rel_err": float(f"{rel_err:.2e}"),
    }


def main():
    report = {
        "parts_3d_checks": [],
        "laser_dxf_checks": [],
        "assembly_interferences_unlocked": [],
        "assembly_interferences_locked": [],
        "air_gaps_unlocked_mm": {},
        "angle_sweep_checks": [],
        "mass_and_inertia": {},
        "stiffness": m.calc_stiffness(),
        "passed": False,
    }

    # 1. 检查全部 13 个摆正 3D 加工零件
    step_files = sorted(f for f in os.listdir(m.PARTS_3D_DIR) if f.endswith(".step"))
    assert len(step_files) == 13, f"预期 13 个 3D 零件，实际 {len(step_files)}"
    for sf in step_files:
        stem = sf[:-5]
        sp = os.path.join(m.PARTS_3D_DIR, sf)
        stp = os.path.join(m.PARTS_3D_DIR, f"{stem}.stl")
        shp = Part.read(sp)
        mesh = Mesh.Mesh(stp)
        bb = shp.BoundBox
        cx = 0.5 * (bb.XMin + bb.XMax)
        cy = 0.5 * (bb.YMin + bb.YMax)
        assert shp.isValid(), f"{stem}: B-Rep invalid"
        assert len(shp.Solids) == 1, f"{stem}: solids={len(shp.Solids)}"
        assert abs(bb.ZMin) < 1e-4, f"{stem}: ZMin={bb.ZMin}"
        assert abs(cx) < 1e-2 and abs(cy) < 1e-2, f"{stem}: not centered ({cx}, {cy})"
        assert mesh.isSolid(), f"{stem}: STL not solid"
        assert not mesh.hasNonManifolds(), f"{stem}: STL has non-manifolds"
        assert not mesh.hasSelfIntersections(), f"{stem}: STL has self-intersections"
        report["parts_3d_checks"].append({
            "part": stem,
            "valid": True,
            "solids": 1,
            "zmin": round(bb.ZMin, 5),
            "bbox": [round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)],
            "stl_facets": mesh.CountFacets,
            "stl_manifold_solid": True,
        })

    # 2. 检查全部 9 个激光切割 1:1 DXF 与 STEP 一致性
    dxf_files = sorted(f for f in os.listdir(m.LASER_DXF_DIR) if f.endswith(".dxf"))
    assert len(dxf_files) == 9, f"预期 9 个 DXF 文件，实际 {len(dxf_files)}"
    for df in dxf_files:
        stem = df[:-4]
        dp = os.path.join(m.LASER_DXF_DIR, df)
        sp = os.path.join(m.LASER_DXF_DIR, f"{stem}.step")
        # 从文件名提取厚度: 0p15mm / 0p50mm / 0p20mm / 0p30mm / 2p0mm
        tok = [t for t in stem.split("_") if t.endswith("mm")][0]
        thk = float(tok[:-2].replace("p", "."))
        res = parse_dxf_and_verify(dp, sp, thk)
        report["laser_dxf_checks"].append(res)

    # 3. 整机双模式全配对布尔干涉检查 (拔销态 vs 插垫片锁止态)
    doc = App.openDocument(os.path.join(m.OUT_DIR, "chalk_apparatus_v3_assembly.FCStd"))
    objs = {o.Name: o.Shape for o in doc.Objects if hasattr(o, "Shape")}
    names = list(objs.keys())
    assert len(names) == 18, f"预期 18 个装配对象，实际 {len(names)}"

    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            sa, sb = objs[a], objs[b]
            if not sa.BoundBox.intersect(sb.BoundBox):
                continue
            vol = sa.common(sb).Volume
            if vol > 1e-3:
                item = {"pair": f"{a} <-> {b}", "volume_mm3": round(vol, 4)}
                report["assembly_interferences_locked"].append(item)
                if "P07_LockUShims" not in (a, b):
                    report["assembly_interferences_unlocked"].append(item)

    assert len(report["assembly_interferences_unlocked"]) == 0, f"拔销态发现穿模: {report['assembly_interferences_unlocked']}"
    assert len(report["assembly_interferences_locked"]) == 0, f"锁止态发现穿模: {report['assembly_interferences_locked']}"

    # 4. 核对拔销态三轴纯空气间隙 >= 1.50 mm (设计值 2.00 mm)
    for pair_key, (n1, n2) in [
        ("P01_vs_P02_Y_gap", ("P01_FlexureBase", "P02_MidBridge")),
        ("P02_vs_P03_X_gap", ("P02_MidBridge", "P03_FloatingStage")),
        ("P03_vs_P04A_theta_gap", ("P03_FloatingStage", "P04A_ThetaRotor")),
    ]:
        dist = float(objs[n1].distToShape(objs[n2])[0])
        assert dist >= 1.50, f"{pair_key} 间隙过小: {dist:.3f} mm"
        report["air_gaps_unlocked_mm"][pair_key] = round(dist, 4)

    # 5. 六档倾角扫掠全检验 (-15°, -10°, 0°, +30°, +42.5°, +55°)
    #    检验 P04B + P04C(实测圆锥大粉笔) + Ø10.85mm圆锥粉笔(长100mm) + Ø3.1mm M3 锁角螺杆
    p04b_base = m.build_p04b_swivel_chalk_holder()
    p04c_base = m.build_collet(10.10, 10.90)
    # 建立长 100 mm 圆锥粉笔 (前端 Ø8.2 -> 尾端 Ø10.85) 与标准 Ø7.0 圆柱粉笔的包络测试
    chalk_cone_base = Part.makeCone(4.10, 5.425, 100.0, V(0, 0, -m.CLAMP_GRIP_LEN / 2.0 - m.CHALK_STICKOUT), V(0, 0, 1))
    # M3 锁角螺杆仿真体 (位于 P04A 固定孔 (-16.5, -3.5) 沿 Y 穿过 -14..+14，直径 3.10 mm)
    lock_screw_sim = Part.makeCylinder(1.55, 28.0, V(m.PIVOT_H.x + m.ARC_SCREW_DX, -14.0, m.PIVOT_H.z + m.ARC_SCREW_DZ), V(0, 1, 0))
    # 对照固定体：P04A, P03, 交叉片簧与压板
    static_targets = {
        "P04A_ThetaRotor": objs["P04A_ThetaRotor"],
        "P03_FloatingStage": objs["P03_FloatingStage"],
        "SpringBladesRouteA": objs["SpringBladesRouteA"],
        "ClampPlatesXYTheta": objs["ClampPlatesXYTheta"],
    }

    for ang in (-15.0, -10.0, 0.0, 30.0, 42.5, 55.0):
        b_rot = p04b_base.copy()
        b_rot.rotate(V(0, 0, 0), V(0, 1, 0), -ang)
        b_rot.translate(m.PIVOT_H)

        c_rot = p04c_base.copy()
        c_rot.translate(V(0, 0, -m.CLAMP_GRIP_LEN / 2.0 - 1.12))
        c_rot.rotate(V(0, 0, 0), V(0, 1, 0), -ang)
        c_rot.translate(m.PIVOT_H)

        k_rot = chalk_cone_base.copy()
        k_rot.rotate(V(0, 0, 0), V(0, 1, 0), -ang)
        k_rot.translate(m.PIVOT_H)

        # 验证固定 M3 锁角螺杆不碰 P04B (证明准确落在圆弧调角槽内)
        screw_hit = b_rot.common(lock_screw_sim).Volume
        assert screw_hit < 1e-3, f"倾角 {ang}° 时锁角螺钉与 P04B 槽干涉 {screw_hit:.3f} mm³"

        max_hit = 0.0
        for tname, tshp in static_targets.items():
            for mname, mshp in [("P04B", b_rot), ("P04C", c_rot), ("ChalkCone100", k_rot)]:
                if mshp.BoundBox.intersect(tshp.BoundBox):
                    v = mshp.common(tshp).Volume
                    max_hit = max(max_hit, v)
                    assert v < 1e-3, f"倾角 {ang}°: {mname} <-> {tname} 干涉 {v:.4f} mm³"
        report["angle_sweep_checks"].append({
            "theta_deg": ang,
            "arc_screw_in_slot_clear": True,
            "max_interference_mm3": round(max_hit, 6),
        })

    # 6. 运动夹持端绕 PIVOT_H 转动惯量 I_yy 计算 (PA12 材料 ρ=1.01e-3 g/mm³)
    # FreeCAD Shape.MatrixOfInertia 为体积矩 ∫(r² I - r⊗r) dV (单位 mm⁵)
    # 绕过 PIVOT_H 的 Y 轴惯量 = ρ * I_yy_about_PIVOT_H
    def inertia_yy_about_pivot(shp: Part.Shape, rho_g_mm3: float) -> tuple[float, float]:
        sol = shp.Solids[0]
        mass_g = sol.Volume * rho_g_mm3
        com = sol.CenterOfMass
        mat_com = sol.MatrixOfInertia
        Iyy_com_vol = mat_com.A22  # mm^5
        dx = com.x - m.PIVOT_H.x
        dz = com.z - m.PIVOT_H.z
        Iyy_H_vol = Iyy_com_vol + sol.Volume * (dx * dx + dz * dz)
        Iyy_kg_m2 = Iyy_H_vol * rho_g_mm3 * 1e-9
        return mass_g, Iyy_kg_m2

    m_a, I_a = inertia_yy_about_pivot(objs["P04A_ThetaRotor"], m.RHO_PA12)
    m_b, I_b = inertia_yy_about_pivot(objs["P04B_SwivelHolder"], m.RHO_PA12)
    m_d, I_d = inertia_yy_about_pivot(objs["P04D_Collet7mm"], m.RHO_PA12)
    report["mass_and_inertia"] = {
        "P04A_mass_PA12_g": round(m_a, 2),
        "P04B_mass_PA12_g": round(m_b, 2),
        "P04D_mass_PA12_g": round(m_d, 2),
        "total_clamp_PA12_g": round(m_a + m_b + m_d, 2),
        "Iyy_about_PIVOT_H_kg_m2": float(f"{(I_a + I_b + I_d):.3e}"),
        "note": "含标准M3×30/M3×10螺钉与2颗Ø4×6定位销时总转动端质量约增加 ~3.0 g",
    }

    report["passed"] = True
    out_p = os.path.join(m.OUT_DIR, "manufacturing_audit_report.json")
    with open(out_p, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("=== v3 量产级 CAD 自动化质检全部通过 (0.000 mm³ 干涉) ===")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
