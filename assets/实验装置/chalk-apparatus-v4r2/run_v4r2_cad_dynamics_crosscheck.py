# -*- coding: utf-8 -*-
"""
chalk-apparatus-v4r2 CAD 真实广义质量矩阵 × SUS301-EH 刚度 × v4_model.py 动力学闭环复核脚本
=======================================================================================
直接读取 dfm_audit_report.json 中经 FreeCAD 精确核算的五工艺真实广义质量矩阵与刚度：
  - stage_mass_x_kg, stage_mass_y_kg, clamp_inertia_G2a_kg_m2, clamp_inertia_7mm_kg_m2
  - kx_n_m, ky_n_m, kt_n_m_rad (SUS301-EH, E=197 GPa)
代入 code/v4_model.py (4-DOF 柔性梁 + 八点单边接触) 与 code/peak_detection.py (零 UT 先验盲测)，
验证首件落地配置（Route B + S02 + G2a）的周期稳定性、盲测点距、5% 可见空白与能量闭合精度。
"""
from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np

CAD_DIR = Path(__file__).resolve().parent
REPO_ROOT = CAD_DIR.parents[2]
CODE_DIR = REPO_ROOT / "code"
sys.path.insert(0, str(CODE_DIR))
sys.path.insert(0, str(CODE_DIR / "tools"))

from v4_model import V4Model, integrate_v4  # noqa: E402
from v4_p1_apparatus_mass_audit import (  # noqa: E402
    extract_stats,
    make_base_route_b,
    render_blind_optical,
)


def main() -> None:
    audit_path = CAD_DIR / "dfm_audit_report.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    gm = audit["generalized_mass_and_resonance"]
    stiff = audit["stiffness"]["route_B_S02_primary"]

    mx = float(gm["stage_mass_x_kg"])
    my = float(gm["stage_mass_y_kg"])
    ith_g2a = float(gm["clamp_inertia_G2a_kg_m2"])
    ith_7mm = float(gm["clamp_inertia_7mm_kg_m2"])
    kx = float(stiff["kx_N_per_m"])
    ky = float(stiff["ky_N_per_m"])
    kt = float(stiff["ktheta_Nm_per_rad"])

    cases = [
        (
            "G2a_routeB_S02_m5deg_primary",
            "v4r2 首件主推工况：G2a圆锥 + SUS301-EH 路线B(S04/S06) + S02 (U=0.14 m/s, θ=-5°, N0=0.35 N)",
            make_base_route_b(
                length_m=0.06054,
                radius_m=0.0040925,
                mass_override_kg=0.0129284,
                inertia_override_kg_m2=6.5848e-6,
                kb_override_n_m=17474.91,
                mode_mass_override_kg=2.9941e-5,
                stage_mass_x_kg=mx,
                stage_mass_y_kg=my,
                clamp_inertia_kg_m2=ith_g2a,
                kx_n_m=kx,
                ky_n_m=ky,
                kt_n_m_rad=kt,
                angle_deg=-5.0,
                board_speed_m_s=0.14,
                preload_n=0.35,
                theta_kick_rad=0.008,
            ),
            0.60,
            0.35,
        ),
        (
            "G2a_routeB_S02_m10deg_check",
            "v4r2 G2a圆锥大点距对照：U=0.14 m/s, θ=-10°, N0=0.35 N",
            make_base_route_b(
                length_m=0.06054,
                radius_m=0.0040925,
                mass_override_kg=0.0129284,
                inertia_override_kg_m2=6.5848e-6,
                kb_override_n_m=17474.91,
                mode_mass_override_kg=2.9941e-5,
                stage_mass_x_kg=mx,
                stage_mass_y_kg=my,
                clamp_inertia_kg_m2=ith_g2a,
                kx_n_m=kx,
                ky_n_m=ky,
                kt_n_m_rad=kt,
                angle_deg=-10.0,
                board_speed_m_s=0.14,
                preload_n=0.35,
                theta_kick_rad=0.008,
            ),
            0.60,
            0.35,
        ),
        (
            "Cyl7mm_routeB_S02_m22p5deg",
            "v4r2 Ø7mm标准圆柱对照：U=0.14 m/s, θ=-22.5°, N0=0.65 N",
            make_base_route_b(
                length_m=0.080,
                radius_m=0.0035,
                stage_mass_x_kg=mx,
                stage_mass_y_kg=my,
                clamp_inertia_kg_m2=ith_7mm,
                kx_n_m=kx,
                ky_n_m=ky,
                kt_n_m_rad=kt,
                angle_deg=-22.5,
                board_speed_m_s=0.14,
                preload_n=0.65,
                theta_kick_rad=0.008,
            ),
            0.60,
            0.35,
        ),
    ]

    results = []
    for cid, desc, vp, horizon, settled in cases:
        m = V4Model(vp)
        sol, _, _ = integrate_v4(
            m, max_step=8e-6, rtol=1e-7, horizon=horizon,
            stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
        )
        t = np.arange(0.0, horizon + 1e-12, 1e-5)
        bud = m.interface_energy_budget(t, sol.sol(t))
        st = extract_stats(t, bud["obs"], settled_from=settled)
        _, _, _, opt = render_blind_optical(vp, horizon, settled)
        ut_mm = vp.board_speed_m_s * st["period_ms"]
        bp = opt["blind_pitch_mm"]
        rel_err = abs(bp - ut_mm) / ut_mm if (bp is not None and ut_mm > 0) else None
        results.append({
            "case_id": cid,
            "description": desc,
            "status": st["status"],
            "cycles": st["cycles"],
            "period_ms": round(st["period_ms"], 4),
            "period_cv": round(st["period_cv"], 4),
            "max_gap_um": round(st["max_gap_um"], 2),
            "max_normal_n": round(st["max_normal_n"], 3),
            "expected_ut_mm": round(ut_mm, 4),
            "blind_pitch_mm": round(bp, 4) if bp is not None else None,
            "acf_pitch_mm": round(opt["acf_pitch_mm"], 4) if opt["acf_pitch_mm"] is not None else None,
            "pitch_rel_err": round(rel_err, 4) if rel_err is not None else None,
            "blank_fraction_5pct": round(opt["blank_fraction_5pct"], 4),
            "visible_blank": opt["visible_blank"],
            "mech_closure_rel_err": float(f"{bud['mech_closure_rel_err']:.3e}"),
            "iface_closure_rel_err": float(f"{bud['iface_closure_rel_err']:.3e}"),
        })

    primary = results[0]
    passed = (
        primary["status"] == 2
        and primary["visible_blank"]
        and primary["blank_fraction_5pct"] > 0.50
        and all(r["status"] == 2 and (r["pitch_rel_err"] or 1.0) < 0.05 for r in results)
        and all(r["mech_closure_rel_err"] < 1e-4 and r["iface_closure_rel_err"] < 1e-4 for r in results)
    )
    out = {
        "cad_mass_and_stiffness_inputs": {
            "stage_mass_x_kg": mx,
            "stage_mass_y_kg": my,
            "clamp_inertia_G2a_kg_m2": ith_g2a,
            "clamp_inertia_7mm_kg_m2": ith_7mm,
            "kx_n_m": kx,
            "ky_n_m": ky,
            "kt_n_m_rad": kt,
        },
        "cases": results,
        "passed": bool(passed),
    }
    out_p = CAD_DIR / "v4r2_dynamics_crosscheck.json"
    out_p.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
