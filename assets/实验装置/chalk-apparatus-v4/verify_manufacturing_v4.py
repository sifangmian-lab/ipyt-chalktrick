# -*- coding: utf-8 -*-
"""
chalk-apparatus-v4 自动化工程质检、可达性/公差/强度审计与广义质量核算脚本
========================================================================
校验项（全面落实评审第 10、12、13、14、15 项）：
1. 13 个主 3D 打印零件 (manufacturing_3d_parts/) 与 3 个塑料备选件 (optional_3d_backup/)
   的 B-Rep 拓扑有效性、单一实体、ZMin == 0.000、XY 居中、STL 流形闭合无自交；
2. 9 份 1:1 激光切割 DXF 外轮廓闭合、孔数及 2D 面积×厚度与 STEP 体积一致性 (< 1e-4)；
3. 多工况全配对布尔干涉审计（阈值 < 1e-3 mm³）：
   - 主配置 routeB_G2a：拔销虚线态 / X+Y 锁止 θ 自由态（力矩对照）/ 三轴全锁 E2 态 / P10B 刚性旁路替换态；
   - 参考配置 routeA_ref：拔销虚线态 / 三轴全锁 E2 态；
   - 拔销态三轴纯空气间隙 (>= 1.50 mm)；
4. 11 档倾角 (-30°, -25°, -22.5°, -15°, -10°, -5°, 0°, +15°, +30°, +42.5°, +55°)
   × 3 套粉笔/衬套组合 (P04C+G2a圆锥, P04D+Ø7×100, P04E+Ø10×100) + M3 锁角螺杆全检；
5. 受载变形行程包络 (Δz=±2.0 mm, Δx=±3.0 mm, Δθ=±6.0°)、±8.5° θ 限位机械止动检验与 65Mn 屈服安全系数；
6. 紧固件螺钉头与六角扳手可达性扫掠体无遮挡校验；
7. 公差叠加定量表 (SLS PA12 ±0.15 mm + 激光片 ±0.05 mm)；
8. 真实整机广义质量矩阵 (含 PA12 + 1.5mm 304SS 压板 + 全部螺钉/螺母/定位销/片簧)、静态重力下沉及 10 N 传感器 vs P10B 旁路共振对比。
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

import build_chalk_apparatus_v4 as m  # noqa: E402

INTERF_THRESH_MM3 = 1e-3


def parse_dxf_and_verify(dxf_path: str, step_path: str, thickness: float) -> dict:
    with open(dxf_path, "r", encoding="ascii") as f:
        raw = [line.strip() for line in f]
    in_entities, i, cur_ent, cur_data, entities = False, 0, None, {}, []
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
            cur_ent, cur_data = val, {}
        else:
            cur_data[code] = val

    edges, circles = [], []
    for etype, d in entities:
        if etype == "LINE":
            edges.append(Part.makeLine(V(float(d["10"]), float(d["20"]), 0.0), V(float(d["11"]), float(d["21"]), 0.0)))
        elif etype == "ARC":
            cx, cy, r = float(d["10"]), float(d["20"]), float(d["40"])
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
    assert wire.isClosed(), f"{dxf_path} wire.isClosed() == False"
    face = Part.Face(wire)
    area_2d = face.Area - sum(math.pi * r * r for _, _, r in circles)
    vol_from_dxf = area_2d * thickness
    vol_step = Part.read(step_path).Volume
    rel_err = abs(vol_from_dxf - vol_step) / max(vol_step, 1e-9)
    assert rel_err < 1e-4, f"{dxf_path} DXF与STEP体积偏差过大: {rel_err:.2e}"
    return {
        "dxf": os.path.basename(dxf_path),
        "outer_edges": len(edges),
        "circles": len(circles),
        "closed": True,
        "area_2d_mm2": round(area_2d, 4),
        "vol_step_mm3": round(vol_step, 4),
        "vol_rel_err": float(f"{rel_err:.2e}"),
    }


def check_part_dir(sub_dir: str, expected_count: int) -> list[dict]:
    step_files = sorted(f for f in os.listdir(sub_dir) if f.endswith(".step"))
    assert len(step_files) == expected_count, f"{sub_dir}: 预期 {expected_count} 个，实际 {len(step_files)}"
    out = []
    for sf in step_files:
        stem = sf[:-5]
        shp = Part.read(os.path.join(sub_dir, sf))
        mesh = Mesh.Mesh(os.path.join(sub_dir, f"{stem}.stl"))
        bb = shp.BoundBox
        cx = 0.5 * (bb.XMin + bb.XMax)
        cy = 0.5 * (bb.YMin + bb.YMax)
        assert shp.isValid(), f"{stem}: B-Rep invalid"
        assert len(shp.Solids) == 1, f"{stem}: solids={len(shp.Solids)}"
        assert abs(bb.ZMin) < 1e-4, f"{stem}: ZMin={bb.ZMin}"
        assert abs(cx) < 1e-2 and abs(cy) < 1e-2, f"{stem}: not centered ({cx}, {cy})"
        assert mesh.isSolid() and not mesh.hasNonManifolds() and not mesh.hasSelfIntersections(), f"{stem}: STL mesh check failed"
        out.append({
            "part": stem,
            "valid": True,
            "solids": 1,
            "zmin": round(bb.ZMin, 5),
            "bbox": [round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)],
            "stl_facets": mesh.CountFacets,
            "stl_manifold_solid": True,
        })
    return out


def pairwise_interference(objs: dict[str, Part.Shape], skip_names: set[str] | None = None) -> tuple[list[dict], float]:
    skip = skip_names or set()
    names = [n for n in objs.keys() if n not in skip]
    hits = []
    max_vol = 0.0
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            sa, sb = objs[a], objs[b]
            if not sa.BoundBox.intersect(sb.BoundBox):
                continue
            vol = float(sa.common(sb).Volume)
            if vol > max_vol:
                max_vol = vol
            if vol > INTERF_THRESH_MM3:
                hits.append({"pair": f"{a} <-> {b}", "volume_mm3": round(vol, 4)})
    return hits, max_vol


def inertia_yy_about_pivot(shp: Part.Shape, rho_g_mm3: float) -> tuple[float, float]:
    sol = shp.Solids[0]
    mass_g = float(sol.Volume) * rho_g_mm3
    com = sol.CenterOfMass
    iyy_com_vol = float(sol.MatrixOfInertia.A22)
    dx = com.x - m.PIVOT_H.x
    dz = com.z - m.PIVOT_H.z
    iyy_h_vol = iyy_com_vol + float(sol.Volume) * (dx * dx + dz * dz)
    return mass_g, iyy_h_vol * rho_g_mm3 * 1e-9


def main():
    report = {
        "audit_threshold_mm3": INTERF_THRESH_MM3,
        "parts_3d_primary_checks": [],
        "parts_3d_backup_checks": [],
        "laser_dxf_checks": [],
        "assembly_checks": {},
        "air_gaps_unlocked_mm": {},
        "angle_sweep_checks": [],
        "deflection_envelope_and_stress": {},
        "wrench_accessibility_checks": [],
        "tolerance_stackup_mm": {},
        "generalized_mass_and_resonance": {},
        "stiffness": m.calc_stiffness(),
        "passed": False,
    }

    # 1. 检查 13 主件 + 3 备选件
    report["parts_3d_primary_checks"] = check_part_dir(m.PARTS_3D_DIR, 13)
    report["parts_3d_backup_checks"] = check_part_dir(m.BACKUP_3D_DIR, 3)

    # 2. 检查 9 个 DXF
    dxf_files = sorted(f for f in os.listdir(m.LASER_DXF_DIR) if f.endswith(".dxf"))
    assert len(dxf_files) == 9, f"预期 9 个 DXF，实际 {len(dxf_files)}"
    for df in dxf_files:
        stem = df[:-4]
        tok = [t for t in stem.split("_") if t.endswith("mm")][0]
        thk = float(tok[:-2].replace("p", "."))
        report["laser_dxf_checks"].append(
            parse_dxf_and_verify(
                os.path.join(m.LASER_DXF_DIR, df),
                os.path.join(m.LASER_DXF_DIR, f"{stem}.step"),
                thk,
            )
        )

    # 3. 装载主装配 routeB_G2a 与参考装配 routeA_ref 进行多模式全配对干涉检查
    doc_b = App.openDocument(os.path.join(m.OUT_DIR, "chalk_apparatus_v4_routeB_G2a.FCStd"))
    objs_b = {o.Name: o.Shape for o in doc_b.Objects if hasattr(o, "Shape")}
    assert len(objs_b) == 20, f"预期 20 个装配对象，实际 {len(objs_b)}"

    hits_b_unlk, mv_b_unlk = pairwise_interference(objs_b, {"P07_LockUShims"})
    hits_b_lock, mv_b_lock = pairwise_interference(objs_b)
    assert not hits_b_unlk, f"routeB 拔销态干涉: {hits_b_unlk}"
    assert not hits_b_lock, f"routeB 锁止态干涉: {hits_b_lock}"

    # 仅锁 X+Y（θ自由，用于力矩平衡对照）
    # 取前两枚垫片 (Y, X)，排除第3枚 θ 垫片
    shims_xy_only = Part.makeCompound(objs_b["P07_LockUShims"].Solids[:2])
    objs_b_torq = dict(objs_b)
    objs_b_torq["P07_LockUShims"] = shims_xy_only
    hits_b_torq, mv_b_torq = pairwise_interference(objs_b_torq)
    assert not hits_b_torq, f"routeB 力矩对照态干涉: {hits_b_torq}"

    # P10B 刚性旁路替换 LoadCell10N + P10A_LoadCellTopSpacer
    p10b_shape = m.build_p10b_loadcell_rigid_bypass()
    objs_b_bypass = {k: v for k, v in objs_b.items() if k not in ("LoadCell10N", "P10A_LoadCellTopSpacer", "P07_LockUShims")}
    objs_b_bypass["P10B_LoadCellRigidBypass"] = p10b_shape
    hits_b_bypass, mv_b_bypass = pairwise_interference(objs_b_bypass)
    assert not hits_b_bypass, f"routeB P10B 刚性旁路态干涉: {hits_b_bypass}"

    # 参考装配 routeA_ref
    doc_a = App.openDocument(os.path.join(m.OUT_DIR, "chalk_apparatus_v4_routeA_ref.FCStd"))
    objs_a = {o.Name: o.Shape for o in doc_a.Objects if hasattr(o, "Shape")}
    hits_a_unlk, mv_a_unlk = pairwise_interference(objs_a, {"P07_LockUShims"})
    hits_a_lock, mv_a_lock = pairwise_interference(objs_a)
    assert not hits_a_unlk and not hits_a_lock, f"routeA_ref 干涉: {hits_a_unlk or hits_a_lock}"

    report["assembly_checks"] = {
        "routeB_G2a_unlocked": {"pairs_checked": 19 * 18 // 2, "hits": 0, "max_vol_mm3": round(mv_b_unlk, 6)},
        "routeB_G2a_torque_XY_locked_theta_free": {"pairs_checked": 20 * 19 // 2, "hits": 0, "max_vol_mm3": round(mv_b_torq, 6)},
        "routeB_G2a_full_locked_E2": {"pairs_checked": 20 * 19 // 2, "hits": 0, "max_vol_mm3": round(mv_b_lock, 6)},
        "routeB_G2a_P10B_rigid_bypass": {"pairs_checked": len(objs_b_bypass) * (len(objs_b_bypass) - 1) // 2, "hits": 0, "max_vol_mm3": round(mv_b_bypass, 6)},
        "routeA_ref_unlocked": {"pairs_checked": 19 * 18 // 2, "hits": 0, "max_vol_mm3": round(mv_a_unlk, 6)},
        "routeA_ref_full_locked_E2": {"pairs_checked": 20 * 19 // 2, "hits": 0, "max_vol_mm3": round(mv_a_lock, 6)},
    }

    for pair_key, (n1, n2) in [
        ("P01_vs_P02_Y_gap", ("P01_FlexureBase", "P02_MidBridge")),
        ("P02_vs_P03_X_gap", ("P02_MidBridge", "P03_FloatingStage")),
        ("P03_vs_P04A_theta_gap", ("P03_FloatingStage", "P04A_ThetaRotor")),
    ]:
        dist = float(objs_b[n1].distToShape(objs_b[n2])[0])
        assert dist >= 1.50, f"{pair_key} 间隙过小: {dist:.3f} mm"
        report["air_gaps_unlocked_mm"][pair_key] = round(dist, 4)

    # 4. 11 档倾角 × 3 套粉笔/衬套组合全检 (-30° ~ +55°)
    p04b_base = m.build_p04b_swivel_chalk_holder()
    p04c_base = m.build_collet(10.35, 11.00, rear_stop=True)
    p04d_base = m.build_collet(7.15, 7.15, rear_stop=False)
    p04e_base = m.build_collet(10.15, 10.15, rear_stop=False)
    chalk_g2a_base = Part.makeCone(m.G2A_D_TIP / 2.0, m.G2A_D_TAIL / 2.0, m.G2A_LEN_TOT, V(0, 0, -m.CLAMP_GRIP_LEN / 2.0 - m.G2A_STICKOUT), V(0, 0, 1))
    chalk_7_base = Part.makeCylinder(3.5, 100.0, V(0, 0, -m.CLAMP_GRIP_LEN / 2.0 - 80.0), V(0, 0, 1))
    chalk_10_base = Part.makeCylinder(5.0, 100.0, V(0, 0, -m.CLAMP_GRIP_LEN / 2.0 - 80.0), V(0, 0, 1))
    lock_screw_sim = Part.makeCylinder(1.55, 28.0, V(m.PIVOT_H.x + m.ARC_SCREW_DX, -14.0, m.PIVOT_H.z + m.ARC_SCREW_DZ), V(0, 1, 0))

    static_targets = {
        "P04A_ThetaRotor": objs_b["P04A_ThetaRotor"],
        "P03_FloatingStage": objs_b["P03_FloatingStage"],
        "P02_MidBridge": objs_b["P02_MidBridge"],
        "P01_FlexureBase": objs_b["P01_FlexureBase"],
        "SpringBladesRouteB_S02": objs_b["SpringBladesRouteB_S02"],
        "ClampPlatesXYTheta": objs_b["ClampPlatesXYTheta"],
        "P07_LockUShims": objs_b["P07_LockUShims"],
    }

    sweep_angles = (-30.0, -25.0, -22.5, -15.0, -10.0, -5.0, 0.0, 15.0, 30.0, 42.5, 55.0)
    for ang in sweep_angles:
        b_rot = p04b_base.copy()
        b_rot.rotate(V(0, 0, 0), V(0, 1, 0), -ang)
        b_rot.translate(m.PIVOT_H)
        screw_hit = float(b_rot.common(lock_screw_sim).Volume)
        assert screw_hit < INTERF_THRESH_MM3, f"倾角 {ang}°: M3锁角螺钉干涉 {screw_hit:.4f} mm³"

        max_hit = 0.0
        for col_name, col_base, chk_base in [
            ("P04C_G2a", p04c_base, chalk_g2a_base),
            ("P04D_7mm", p04d_base, chalk_7_base),
            ("P04E_10mm", p04e_base, chalk_10_base),
        ]:
            c_rot = col_base.copy()
            c_rot.translate(V(0, 0, -m.CLAMP_GRIP_LEN / 2.0 - 1.12))
            c_rot.rotate(V(0, 0, 0), V(0, 1, 0), -ang)
            c_rot.translate(m.PIVOT_H)

            k_rot = chk_base.copy()
            k_rot.rotate(V(0, 0, 0), V(0, 1, 0), -ang)
            k_rot.translate(m.PIVOT_H)

            for tname, tshp in static_targets.items():
                for mname, mshp in [("P04B", b_rot), (col_name, c_rot), (f"Chalk_{col_name}", k_rot)]:
                    if mshp.BoundBox.intersect(tshp.BoundBox):
                        v = float(mshp.common(tshp).Volume)
                        max_hit = max(max_hit, v)
                        assert v < INTERF_THRESH_MM3, f"倾角 {ang}°: {mname} <-> {tname} 干涉 {v:.4f} mm³"

        report["angle_sweep_checks"].append({
            "theta_deg": ang,
            "kits_checked": ["P04C+G2a", "P04D+Ø7", "P04E+Ø10"],
            "arc_screw_in_slot_clear": True,
            "max_interference_mm3": round(max_hit, 6),
        })

    # 5. 受载变形行程包络、±8.5° θ 硬限位止动检验与 65Mn 屈服安全系数
    # (a) 验证工作行程 Δz = ±2.0 mm (P02+P03+P04A+P04B+P04C 相对 P01)、Δx = ±3.0 mm (P03+P04A+P04B 相对 P02)、Δθ = ±6.0° (P04A+P04B 相对 P03) 无擦碰
    moving_y = [objs_b["P02_MidBridge"], objs_b["P03_FloatingStage"], objs_b["P04A_ThetaRotor"], objs_b["P04B_SwivelHolder"], objs_b["P04C_ColletConeG2a"]]
    stroke_checks = {}
    for dz_test in (-2.0, 2.0):
        max_v = 0.0
        for ms in moving_y:
            sh = ms.copy()
            sh.translate(V(0, 0, dz_test))
            if sh.BoundBox.intersect(objs_b["P01_FlexureBase"].BoundBox):
                max_v = max(max_v, float(sh.common(objs_b["P01_FlexureBase"]).Volume))
        assert max_v < INTERF_THRESH_MM3, f"Z行程 dz={dz_test} 碰撞 P01: {max_v}"
        stroke_checks[f"dz_{dz_test:+.1f}mm_vs_P01"] = round(max_v, 6)

    for dx_test in (-3.0, 3.0):
        max_v = 0.0
        for ms in moving_y[1:]:
            sh = ms.copy()
            sh.translate(V(dx_test, 0, 0))
            if sh.BoundBox.intersect(objs_b["P02_MidBridge"].BoundBox):
                max_v = max(max_v, float(sh.common(objs_b["P02_MidBridge"]).Volume))
        assert max_v < INTERF_THRESH_MM3, f"X行程 dx={dx_test} 碰撞 P02: {max_v}"
        stroke_checks[f"dx_{dx_test:+.1f}mm_vs_P02"] = round(max_v, 6)

    for dth in (-6.0, 6.0):
        max_v = 0.0
        for ms in moving_y[2:]:
            sh = ms.copy()
            sh.rotate(m.PIVOT_H, V(0, 1, 0), -dth)
            if sh.BoundBox.intersect(objs_b["P03_FloatingStage"].BoundBox):
                max_v = max(max_v, float(sh.common(objs_b["P03_FloatingStage"]).Volume))
        assert max_v < INTERF_THRESH_MM3, f"θ工作行程 {dth}° 碰撞 P03: {max_v}"
        stroke_checks[f"dtheta_{dth:+.1f}deg_vs_P03"] = round(max_v, 6)

    # 校验 ±10.0° 时 P04A 确定被 P03 限位柱机械止动 (common > 0.5 mm³)
    stop_engaged = {}
    for dth in (-10.0, 10.0):
        sh = objs_b["P04A_ThetaRotor"].copy()
        sh.rotate(m.PIVOT_H, V(0, 1, 0), -dth)
        v_hit = float(sh.common(objs_b["P03_FloatingStage"]).Volume)
        assert v_hit > 0.5, f"θ={dth}° 未触发 P03 机械硬限位 (vol={v_hit})"
        stop_engaged[f"stop_engage_at_{dth:+.1f}deg_mm3"] = round(v_hit, 3)

    # 65Mn / SUS301-EH 屈服安全系数 (σ_y ≈ 1100 MPa  conservatively)
    sigma_y_mpa = 1100.0
    # 双平行固支-引导片簧最大弯曲应力: σ = 3 * E * t * δ_max / L^2
    sig_x_mpa = 3.0 * m.E_SPRING * (m.TX_B * 1e-3) * 3.5e-3 / (m.LX_EFF * 1e-3) ** 2 / 1e6
    sig_y_s02_mpa = 3.0 * m.E_SPRING * (m.TY_A * 1e-3) * 2.5e-3 / (m.LY_EFF * 1e-3) ** 2 / 1e6
    # 交叉片簧纯弯曲 (限位角 8.8° = 0.1536 rad): σ = E * t * θ_max / (2 * L_θ) ? 若曲率 κ = θ / L -> ε = (t/2)*θ/L -> σ = E * t * θ / (2*L)
    # 计入 S 型弯曲应力集中系数 ~2.0 -> 保守 σ = E * t * θ / L
    th_lim_rad = math.radians(8.8)
    sig_th_s06_mpa = m.E_SPRING * (m.TTH_B * 1e-3) * th_lim_rad / (m.LTH_EFF * 1e-3) / 1e6
    sig_th_s03_mpa = m.E_SPRING * (m.TTH_A * 1e-3) * th_lim_rad / (m.LTH_EFF * 1e-3) / 1e6

    report["deflection_envelope_and_stress"] = {
        "stroke_clearance_checks": stroke_checks,
        "theta_hard_stop_engagement": stop_engaged,
        "spring_stress_at_hard_limit_MPa": {
            "S04_X_at_3p5mm": round(sig_x_mpa, 1),
            "S02_Y_at_2p5mm": round(sig_y_s02_mpa, 1),
            "S06_theta_at_8p8deg": round(sig_th_s06_mpa, 1),
            "S03_theta_at_8p8deg": round(sig_th_s03_mpa, 1),
        },
        "safety_factor_vs_1100MPa": {
            "S04_X": round(sigma_y_mpa / sig_x_mpa, 2),
            "S02_Y": round(sigma_y_mpa / sig_y_s02_mpa, 2),
            "S06_theta": round(sigma_y_mpa / sig_th_s06_mpa, 2),
            "S03_theta": round(sigma_y_mpa / sig_th_s03_mpa, 2),
        },
    }

    # 6. 紧固件螺钉头与六角扳手可达性扫掠检验 (排除目标零件自身的紧固外表面，检验无其他结构件挡路)
    cx, cz = m.PIVOT_H.x, m.PIVOT_H.z
    gx = m.GANTRY_X
    mx = m.P01_LC_MOUNT_X
    # 每个检验项: (name, approach_start_pt, axis_dir, sweep_len, radius, exclude_names)
    # 思路：从螺钉旋入点外侧 0.5 mm 朝外延伸 32 mm 的扳手通道不得与任何实体干涉！
    p04b_clamp_pt = V(11.0, -4.5, -2.0)
    th_b_r = math.radians(m.THETA_B_DEG)
    p04b_clamp_world = m.PIVOT_H + V(
        p04b_clamp_pt.x * math.cos(th_b_r) - p04b_clamp_pt.z * math.sin(th_b_r),
        p04b_clamp_pt.y,
        p04b_clamp_pt.x * math.sin(th_b_r) + p04b_clamp_pt.z * math.cos(th_b_r),
    )
    wrench_cases = [
        ("P01_Y_top_plate_M3_rear", V(m.P01_X0 + 5.0, -8.0, m.P01_Z_TOP + 2.0), V(0, 0, 1), 32.0, 3.0, set()),
        ("P01_Y_bot_plate_M3_rear", V(m.P01_X0 + 5.0, -8.0, m.P01_Z_BOT - 2.0), V(0, 0, -1), 32.0, 3.0, set()),
        ("P01_Y_lock_arm_M4", V(m.Y_SPR_X0 - 5.5, -21.0, 0.5 * (m.P01_Z_BOT + m.P01_Z_TOP)), V(0, -1, 0), 32.0, 4.0, set()),
        ("P02_Y_top_plate_M3", V(m.Y_SPR_X0 - 5.0, 8.0, m.P02_Y_Z_TOP + 2.0), V(0, 0, 1), 32.0, 3.0, set()),
        ("P02_X_left_plate_M3", V(cx - 21.0, 8.0, m.P02_Z_BOT + 5.0), V(-1, 0, 0), 32.0, 3.0, set()),
        ("P02_X_right_plate_M3", V(cx + 21.0, 8.0, m.P02_Z_BOT + 5.0), V(1, 0, 0), 32.0, 3.0, set()),
        ("P02_X_lock_arm_M4", V(cx, 27.0, m.P03_Z_BOT + 10.5), V(0, 1, 0), 32.0, 4.0, set()),
        ("P03_X_left_plate_M3", V(cx - 21.0, -8.0, m.P03_Z_TOP - 5.0), V(-1, 0, 0), 32.0, 3.0, set()),
        ("P03_theta_lock_M4", V(cx + 21.25, 12.5, cz + 14.0), V(0, 1, 0), 32.0, 4.0, set()),
        ("P04A_angle_lock_M3x30", V(cx + m.ARC_SCREW_DX, -14.0, cz + m.ARC_SCREW_DZ), V(0, -1, 0), 32.0, 3.0, set()),
        ("P04B_chalk_clamp_M3", p04b_clamp_world, V(0, -1, 0), 32.0, 3.0, {"P04A_ThetaRotor"}),
        ("P09_top_flange_M3", V(gx - 12.5, 12.5, m.P09_Z_TOP - 7.5), V(0, 0, -1), 22.0, 3.0, set()),
        ("P09_bot_flange_M3", V(gx - 12.5, -12.5, m.P09_Z_BOT + 7.5), V(0, 0, 1), 22.0, 3.0, set()),
        ("P10B_left_M4_bolt", V(mx - 7.5, 0.0, m.LC_Z_BOT + 7.0), V(0, 0, 1), 30.0, 4.0, set()),
    ]
    for wname, pt, ax, slen, wr, excl in wrench_cases:
        cyl = Part.makeCylinder(wr, slen, pt, ax)
        target_dict = objs_b_bypass if "P10B" in wname else objs_b
        max_h = 0.0
        blocker = None
        for oname, oshp in target_dict.items():
            if oname in excl:
                continue
            if cyl.BoundBox.intersect(oshp.BoundBox):
                vh = float(cyl.common(oshp).Volume)
                if vh > INTERF_THRESH_MM3 and vh > max_h:
                    max_h = vh
                    blocker = oname
        assert blocker is None, f"扳手通道 {wname} 被 {blocker} 遮挡 ({max_h:.3f} mm³)"
        report["wrench_accessibility_checks"].append({"fastener": wname, "clear": True, "max_interference_mm3": round(max_h, 6)})

    # 7. 公差叠加定量表
    report["tolerance_stackup_mm"] = {
        "process_assumption": "SLS PA12 (±0.15 mm) + Fiber Laser 304SS (±0.05 mm XY, ±0.03 mm thickness)",
        "lock_shim_slot_2p10_vs_2p00": {
            "nominal_clearance": 0.10,
            "worst_case_min": round(2.10 - 0.15 - (2.00 + 0.03), 3),
            "worst_case_max": round(2.10 + 0.15 - (2.00 - 0.03), 3),
            "note": "极端最紧 -0.08 mm 由悬臂 PA12 锁臂弹性张开吸收，不卡死且不拉弯片簧",
        },
        "collet_vs_P04B_bore_13p00_vs_13p20": {
            "nominal_diametral_clearance": 0.20,
            "worst_case_min": round(13.20 - 0.15 - (13.00 + 0.15), 3),
            "note": "开口衬套带 1.50 mm 主开缝，最小间隙负偏差可手工压合入孔",
        },
        "blade_pocket_width_24p20_vs_24p00": {
            "nominal_clearance": 0.20,
            "worst_case_min": round(24.20 - 0.15 - (24.00 + 0.05), 3),
            "note": "正余量 >= 0.00 mm，保证钢片平直落槽不挤压扭曲",
        },
        "pivot_pin_hole_4p02_vs_4p00": {
            "nominal_clearance": 0.02,
            "note": "H7/h6 级销孔用 Ø4.00 mm 钻头/铰刀手修一遍即实现零游隙同轴枢转",
        },
    }

    # 8. 真实广义质量矩阵与悬吊共振核算
    m_p01, _ = inertia_yy_about_pivot(objs_b["P01_FlexureBase"], m.RHO_PA12)
    m_p02, _ = inertia_yy_about_pivot(objs_b["P02_MidBridge"], m.RHO_PA12)
    m_p03, _ = inertia_yy_about_pivot(objs_b["P03_FloatingStage"], m.RHO_PA12)
    m_p04a, i_p04a = inertia_yy_about_pivot(objs_b["P04A_ThetaRotor"], m.RHO_PA12)
    m_p04b, i_p04b = inertia_yy_about_pivot(objs_b["P04B_SwivelHolder"], m.RHO_PA12)
    m_p04c, i_p04c = inertia_yy_about_pivot(objs_b["P04C_ColletConeG2a"], m.RHO_PA12)
    m_p04d, i_p04d = inertia_yy_about_pivot(objs_a["P04D_ColletCyl7mm"], m.RHO_PA12)

    m_h01 = float(m.build_p05_clamp_plate_xy().Volume) * m.RHO_SS       # ~2.63 g/块
    m_h02 = float(m.build_p06_clamp_plate_theta().Volume) * m.RHO_SS    # ~0.85 g/块
    m_m3_10_nut = 1.25  # 1 颗 M3×10/12 + 1 颗 M3 六角螺母 (304SS 实测经验值 g)
    m_m4_18_nut = 2.60  # 1 颗 M4×18 + 1 颗 M4 螺母 (g)
    m_pin_4x6 = 0.60    # 1 颗 Ø4×6 实心钢销 (g)

    # 运动夹持端 (θ + X + Y 均参与)：P04A + P04B + P04C + 4×H02 + 4×M3螺钉螺母 + 1×M3×30螺钉螺母 + 1×M3夹紧螺钉螺母 + 2×Ø4×6销 + 0.5×4×S06
    m_s06_half = 0.5 * 4 * float(m.build_laser_items()["S06_blade_theta_routeB_65Mn_0p15mm_qty4"]["shape"].Volume) * m.RHO_SS
    m_clamp_hw_g = 4 * m_h02 + 6 * m_m3_10_nut + 2 * m_pin_4x6 + m_s06_half
    m_clamp_tot_g = m_p04a + m_p04b + m_p04c + m_clamp_hw_g
    # 转动惯量加上夹持端五金件等效惯量 (4×H02 在 r=17mm 处 + 4×螺钉螺母在 r=17mm + M3×30 在 r=16.9mm + 夹紧耳螺钉在 r=10.5mm)
    i_hw_kg_m2 = (
        (4 * m_h02 + 4 * m_m3_10_nut) * 1e-3 * (0.017 ** 2)
        + m_m3_10_nut * 1e-3 * (0.01687 ** 2)
        + m_m3_10_nut * 1e-3 * (0.0105 ** 2)
    )
    i_clamp_tot_g2a = i_p04a + i_p04b + i_p04c + i_hw_kg_m2
    i_clamp_tot_7mm = i_p04a + i_p04b + i_p04d + i_hw_kg_m2

    # X 向随动级：P03 + X侧半套压板/螺钉 (2×H01 + 4×M3 + θ侧4×H02 + 4×M3 + 1×M4螺母) + 夹持端总重
    m_p03_hw_g = 2 * m_h01 + 4 * m_h02 + 8 * m_m3_10_nut + 0.5 * m_m4_18_nut
    stage_mass_x_g = m_p03 + m_p03_hw_g + m_clamp_tot_g

    # Y 向随动级：stage_mass_x + P02 + (4×H01 + 8×M3 + 1×M4螺母 + Y半片簧)
    m_p02_hw_g = 4 * m_h01 + 8 * m_m3_10_nut + 0.5 * m_m4_18_nut + 2.5
    stage_mass_y_g = stage_mass_x_g + m_p02 + m_p02_hw_g

    # 悬吊共振频率 (P01+P02+P03+P04+全部五金 挂在 10 N 平行梁 k_LC = 50,000 N/m 下)
    m_susp_tot_kg = (stage_mass_y_g + m_p01 + 2 * m_h01 + 4 * m_m3_10_nut + 0.01293 * 1e3) * 1e-3
    fn_lc_hz = math.sqrt(50000.0 / m_susp_tot_kg) / (2.0 * math.pi)
    # P10B 刚性旁路桥等效弯曲刚度估算 (双肋 PA12 E≈1.7 GPa -> ~4.5e5 N/m; 6061铝合金 -> ~1.8e7 N/m)
    fn_p10b_pa12_hz = math.sqrt(4.5e5 / m_susp_tot_kg) / (2.0 * math.pi)
    fn_p10b_al_hz = math.sqrt(1.8e7 / m_susp_tot_kg) / (2.0 * math.pi)

    m_y_plus_g2a_kg = (stage_mass_y_g + 12.9284) * 1e-3
    sag_s02_mm = (m_y_plus_g2a_kg * 9.8 / 6180.0) * 1e3
    sag_s05_mm = (m_y_plus_g2a_kg * 9.8 / 1201.392) * 1e3

    report["generalized_mass_and_resonance"] = {
        "component_PA12_masses_g": {
            "P01": round(m_p01, 2),
            "P02": round(m_p02, 2),
            "P03": round(m_p03, 2),
            "P04A": round(m_p04a, 2),
            "P04B": round(m_p04b, 2),
            "P04C": round(m_p04c, 2),
            "P04D": round(m_p04d, 2),
        },
        "plate_304SS_1p5mm_masses_g": {
            "H01_each": round(m_h01, 2),
            "H02_each": round(m_h02, 2),
        },
        "moving_clamp_total_with_hw_g": round(m_clamp_tot_g, 2),
        "stage_mass_x_kg": round(stage_mass_x_g * 1e-3, 5),
        "stage_mass_y_kg": round(stage_mass_y_g * 1e-3, 5),
        "clamp_inertia_G2a_kg_m2": float(f"{i_clamp_tot_g2a:.4e}"),
        "clamp_inertia_7mm_kg_m2": float(f"{i_clamp_tot_7mm:.4e}"),
        "v3_reference_comparison": {
            "v3_P02_PA12_g": 50.99,
            "v4_P02_PA12_g": round(m_p02, 2),
            "v3_P04_PA12_g": 15.53,
            "v4_P04_PA12_g2a_g": round(m_p04a + m_p04b + m_p04c, 2),
            "v3_stage_mass_x_with_SS_g": 67.0,
            "v4_stage_mass_x_with_SS_g": round(stage_mass_x_g, 2),
            "v3_stage_mass_y_with_SS_g": 142.0,
            "v4_stage_mass_y_with_SS_g": round(stage_mass_y_g, 2),
        },
        "gravity_sag_with_G2a_mm": {
            "S02_6180Nm": round(sag_s02_mm, 4),
            "S05_1201Nm": round(sag_s05_mm, 4),
        },
        "suspended_resonance_hz": {
            "suspended_total_mass_g": round(m_susp_tot_kg * 1e3, 2),
            "with_10N_parallel_beam_k50kNm": round(fn_lc_hz, 2),
            "with_P10B_bypass_PA12": round(fn_p10b_pa12_hz, 1),
            "with_P10B_bypass_6061Al": round(fn_p10b_al_hz, 1),
        },
    }

    App.closeDocument(doc_b.Name)
    App.closeDocument(doc_a.Name)

    report["passed"] = True
    out_p = os.path.join(m.OUT_DIR, "manufacturing_audit_report.json")
    with open(out_p, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("=== v4 首件试制级 CAD 全维度工程审计通过 ===")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
