# -*- coding: utf-8 -*-
"""回归测试：确认 v1 基准、v2 基线与 I(ξ) 后处理没有被静默改坏。

用法（在本机 Anaconda Python 下）：
    python code/tools/check_regression.py
通过时退出码 0；任一断言失败退出码 1。

基准值来源：
  · v1 名义工况：t* = 1.292 ms, I_2nd = 1.75e-4 J（模型报告/本次复算）
  · v2 基线 A（2026-10-25 A2 预载修正后）：N 涨落 0.25%、I_c/I_plateau ≈ 1.002、
    ∫I dξ/I_2nd ≈ 1、ξ_end ≈ 0.442 mm
  · v2 刚性接触（LCP 极限）：t_stop ≈ 1.550 ms、约束残差 <1e-9、N(0)=N0
  · v2 S6b（2026-10-25）：单事件停止边界 μ_s≈0.205（θ0=20°, k_n=2e4, v=0.5）；
    近刚性罚接触（k_n=2e6）在 θ0=30°、μ_s=0.50 处停止前脱离，而 θ0=20°、μ_s=0.62
    仍为“N变化+截断”；刚性接触 θ0=40° 立即脱离、θ0=30° 停止后强振铃。
"""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path
import sys

import numpy as np
from scipy.integrate import solve_ivp

ROOT = Path(__file__).resolve().parents[2]
CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE)
import v2_model as vm                      # noqa: E402
from deposit_profile import (deposit_profile, profile_integral,  # noqa: E402
                             total_deposit, trace_coordinate)

FAIL = []
MUS_RATIO = vm.DEFAULT["mu_s"] / vm.DEFAULT["mu_k"]


def check(name, cond, detail=""):
    ok = bool(cond)
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))
    if not ok:
        FAIL.append(name)


# ---------------- 1. I(ξ) 后处理自检 ----------------
def test_deposit_profile():
    t = np.linspace(0.0, 1e-3, 4001)
    v = 0.5
    xi = trace_coordinate(t, np.full_like(t, v))
    q = np.full_like(t, 0.7)
    xc, I = deposit_profile(t, q, xi=xi, nbins=200, sigma_bins=0.0)
    check("deposit_profile 常速强度 I=q/v", abs(np.median(I) - q[0] / v) < 1e-6,
          f"I_med={np.median(I):.6f}")
    err = abs(profile_integral(xc, I) - total_deposit(t, q)) / total_deposit(t, q)
    check("deposit_profile 守恒 ∫I dξ=I2nd", err < 1e-6, f"rel_err={err:.2e}")


# ---------------- 2. v1 名义工况回归 ----------------
def test_v1_nominal():
    L, h = 0.08, 0.075
    rr, rho, g = 3.5e-3, 2300.0, 9.8
    m = rho * np.pi * rr ** 2 * L
    I_O = m * L ** 2 / 3.0
    mu, kc, v, eps = 0.35, 2.0e4, 0.5, 0.02

    def rhs(t, y):
        th, w = y
        d = L * np.cos(th) - h
        if d <= 0.0:
            return [w, -(m * g * L / 2.0) * np.sin(th) / I_O]
        N = kc * d
        v_rel = v - L * np.cos(th) * w
        tau = (m * g * L / 2.0) * np.sin(th) - N * (
            L * np.sin(th) + mu * h * np.tanh(v_rel / eps))
        return [w, -tau / I_O]

    def ev(t, y):
        return L * np.cos(y[0]) - h
    ev.terminal, ev.direction = True, -1
    th0 = np.arccos((h + 4.0 / kc) / L)
    sol = solve_ivp(rhs, (0, 0.05), [th0, 0.0], method="DOP853",
                    rtol=1e-10, atol=1e-12, events=ev, dense_output=True)
    t_star = sol.t_events[0][0]
    tt = np.linspace(0, t_star, 4001)
    th, w = sol.sol(tt)
    N = kc * np.clip(L * np.cos(th) - h, 0, None)
    I2 = mu * np.trapezoid(N * np.abs(v - L * np.cos(th) * w), tt)
    check("v1 t* 回归 1.292 ms", abs(t_star * 1e3 - 1.292) < 0.01,
          f"{t_star*1e3:.4f} ms")
    check("v1 I2nd 回归 1.75e-4 J", abs(I2 / 1.7497e-4 - 1.0) < 0.01,
          f"{I2:.4e} J")


# ---------------- 3. v2 基线回归（2026-10-25 A2 预载修正） ----------------
def test_v2_baseline():
    p = dict(vm.DEFAULT, friction="lugre_springslider", sigma1=0.0, sigma2=0.0)
    info, tr = vm.simulate(p, t_max=0.004)
    xc, I, met = vm.dash_profile(tr, nbins=120, sigma_bins=1.0)
    check("v2 基线：N 平台（相对涨落 <2%）", info["N_rel_std"] < 0.02,
          f"Nrel={info['N_rel_std']*100:.2f}%")
    check("v2 基线：有限强度截断（I_c/I_p > 0.95）",
          met["cutoff_ratio"] > 0.95, f"Ic/Ip={met['cutoff_ratio']:.3f}")
    check("v2 基线：强度守恒", abs(met["I_conservation"] - 1.0) < 1e-3,
          f"∫/I2={met['I_conservation']:.5f}")
    check("v2 基线：划痕长度 0.40–0.50 mm",
          0.40 < info["xi_end_mm"] < 0.50, f"ξ={info['xi_end_mm']:.3f} mm")
    check("v2 基线：t_stop ≈ 1.816 ms",
          abs(info["t_stop_ms"] - 1.816) < 0.005,
          f"t_stop={info['t_stop_ms']:.4f} ms")


# ---------------- 4. v2 刚性接触（LCP 极限）回归 ----------------
def test_v2_rigid():
    p = dict(vm.DEFAULT, contact="rigid")
    info, tr = vm.simulate(p, t_max=0.004)
    xc, I, met = vm.dash_profile(tr, nbins=120, sigma_bins=1.0)
    check("刚性接触：初始 N(0)=N0", abs(info["n0_check"] - p["n0"]) < 1e-6,
          f"N(0)={info['n0_check']:.6f} N")
    check("刚性接触：约束加速度残差 <1e-9",
          info["constraint_residual_max"] < 1e-9,
          f"max|Cdd|={info['constraint_residual_max']:.1e}")
    check("刚性接触：无释放事件（基线）", info["release_events"] == 0,
          f"events={info['release_events']}")
    check("刚性接触：N ≥ 0", info["N_min"] >= 0.0,
          f"Nmin={info['N_min']:.3f} N")
    check("刚性接触：t_stop ≈ 1.550 ms",
          abs(info["t_stop_ms"] - 1.550) < 0.005,
          f"t_stop={info['t_stop_ms']:.4f} ms")
    check("刚性接触：平台+截断（I_c/I_p > 0.95）",
          met["cutoff_ratio"] > 0.95, f"Ic/Ip={met['cutoff_ratio']:.3f}")
    check("刚性接触：强度守恒", abs(met["I_conservation"] - 1.0) < 1e-3,
          f"∫/I2={met['I_conservation']:.5f}")


# ---------------- 5. v2 S6b 角度—摩擦平面回归 ----------------
def test_v2_s6b():
    # 5.1 单事件停止边界：μ_s=0.20 连续滑移，μ_s=0.22 在 25 ms 内停止
    p = dict(vm.DEFAULT, theta0_deg=20.0, mu_s=0.20,
             mu_k=0.20 / MUS_RATIO)
    info, tr = vm.simulate(p, t_max=0.025)
    stopped = info["i_stop"] < len(tr["tt"]) - 1
    check("S6b 连续滑移边界：μ_s=0.20 在 25 ms 内不停止",
          (not stopped) and info["v_rel_min"] > 1e-3,
          f"t_stop={info['t_stop_ms']:.3f} ms, vmin={info['v_rel_min']:.4f}")
    p = dict(vm.DEFAULT, theta0_deg=20.0, mu_s=0.22,
             mu_k=0.22 / MUS_RATIO)
    info, tr = vm.simulate(p, t_max=0.025)
    stopped = info["i_stop"] < len(tr["tt"]) - 1
    check("S6b 停止边界：μ_s=0.22 在 25 ms 内停止（t≈6 ms）",
          stopped and 5.5 < info["t_stop_ms"] < 7.5,
          f"t_stop={info['t_stop_ms']:.3f} ms")

    # 5.2 近刚性罚接触（k_n=2e6）：θ0=30°, μ_s=0.50 停止前脱离
    p = dict(vm.DEFAULT, theta0_deg=30.0, mu_s=0.50,
             mu_k=0.50 / MUS_RATIO, kn=2e6)
    info, tr = vm.simulate(p, t_max=0.006)
    check("S6b 近刚性接触脱离：θ0=30°, μ_s=0.50",
          info["touch_end"] and info["t_end_ms"] < 2.0,
          f"t_end={info['t_end_ms']:.3f} ms, touch_end={info['touch_end']}")

    # 5.3 近刚性罚接触（k_n=2e6）：θ0=20°, μ_s=0.62 仍为“N变化+截断”
    p = dict(vm.DEFAULT, theta0_deg=20.0, mu_s=0.62,
             mu_k=0.62 / MUS_RATIO, kn=2e6)
    info, tr = vm.simulate(p, t_max=0.006)
    xc, I, met = vm.dash_profile(tr, nbins=120, sigma_bins=1.0)
    check("S6b 近刚性接触未脱离：θ0=20°, μ_s=0.62",
          (not info["touch_end"]) and 1.8 < info["t_stop_ms"] < 2.2
          and 0.12 < info["N_rel_std"] < 0.22,
          f"t_stop={info['t_stop_ms']:.3f} ms, Nrel={info['N_rel_std']*100:.1f}%")

    # 5.4 刚性接触：θ0=40° 在 0.1 ms 内接触释放
    p = dict(vm.DEFAULT, theta0_deg=40.0, contact="rigid")
    info, tr = vm.simulate(p, t_max=0.004)
    check("S6b 刚性接触大角度脱离：θ0=40°",
          info["touch_end"] and info["t_end_ms"] < 0.1,
          f"t_end={info['t_end_ms']:.4f} ms")

    # 5.5 刚性接触：θ0=30° 停止后强振铃（N 最大 >10 N、t_stop<1 ms）
    p = dict(vm.DEFAULT, theta0_deg=30.0, contact="rigid")
    info, tr = vm.simulate(p, t_max=0.004)
    vr = tr["v_rel"]
    i = info["i_stop"]
    dt = tr["tt"][1] - tr["tt"][0]
    j1 = min(len(vr), i + max(5, int(0.3e-3 / dt)))
    post = float(np.max(np.abs(vr[i:j1]))) if i < len(vr) - 1 else np.nan
    check("S6b 刚性接触停止后颤振：θ0=30°",
          info["N_max"] > 10.0 and info["t_stop_ms"] < 1.0
          and post > 0.1,
          f"Nmax={info['N_max']:.1f} N, t_stop={info['t_stop_ms']:.3f} ms, "
          f"post|v|={post:.3f} m/s")


# ---------------- 6. v3 偏心双正交弹簧模型回归（2026-12-01 新增） ----------------
def test_v3_benchmark():
    import v3_single_mark as v3
    import v3_experiment_deductions as v3exp

    # 6.1 静平衡与名义单痕（DOP853）
    p = v3.Parameters()
    model = v3.Benchmark(p)
    f0, tau0, zdot0 = model.loads(model.initial, 0.0)
    check("v3 初态静平衡（合力/合力矩/ż）",
          np.max(np.abs(f0)) < 1e-10 and abs(tau0) < 1e-11 and zdot0 == 0.0,
          f"|F|={np.max(np.abs(f0)):.2e}, |τ|={abs(tau0):.2e}")

    sol, end, events = v3.integrate(model, max_step=10e-6)
    summary, _, _ = v3.analyze(model, sol, end, events)
    check("v3 名义单痕首停 2.364 ms / 0.553 mm / 7.652 N",
          end == "first_velocity_zero"
          and abs(summary["end_time_s"] * 1e3 - 2.363553) < 1e-3
          and abs(summary["span_m"] * 1e3 - 0.552922) < 1e-3
          and abs(summary["normal_at_end_n"] - 7.651790) < 1e-3,
          f"t={summary['end_time_s']*1e3:.4f} ms, span={summary['span_m']*1e3:.4f} mm, N={summary['normal_at_end_n']:.3f} N")
    check("v3 名义单痕能量与空间分箱守恒",
          summary["energy_balance_relative_error"] < 1e-5
          and summary["spatial_mapping_relative_error"] < 1e-10
          and summary["coordinate_error_m"] < 1e-9,
          f"E_err={summary['energy_balance_relative_error']:.2e}, map_err={summary['spatial_mapping_relative_error']:.2e}")

    # 6.2 v3 刚性接触基准
    p_rig = v3.Parameters(rigid=True)
    m_rig = v3.Benchmark(p_rig)
    sol_r, end_r, ev_r = v3.integrate(m_rig, max_step=10e-6)
    sum_r, _, _ = v3.analyze(m_rig, sol_r, end_r, ev_r)
    check("v3 刚性接触首停 1.976 ms / 0.533 mm / 7.129 N",
          end_r == "first_velocity_zero"
          and abs(sum_r["end_time_s"] * 1e3 - 1.976) < 0.002
          and abs(sum_r["span_m"] * 1e3 - 0.533) < 0.002
          and abs(sum_r["normal_at_end_n"] - 7.129) < 0.005,
          f"t={sum_r['end_time_s']*1e3:.4f} ms, span={sum_r['span_m']*1e3:.4f} mm, N={sum_r['normal_at_end_n']:.3f} N")

    # 6.3 v3 稳滑平衡与式（14）7x7 线性化雅可比自洽
    _, m_eq, th0, mu0, dmu = v3exp.steady_equilibrium_params(p)
    A = v3exp.analytical_jacobian_eq14(m_eq, th0, mu0, dmu)
    J = v3exp.numerical_jacobian(m_eq)
    j_err = float(np.max(np.abs(A - J)) / max(np.max(np.abs(A)), 1.0))
    check("v3 式(14)解析与数值 7x7 雅可比一致", j_err < 1e-7, f"rel_err={j_err:.2e}")


# ---------------- 7. v4 4-DOF 柔性八点接触模型回归（2026-12-05 新增） ----------------
def test_v4_benchmark():
    import v4_model as v4
    import v4_single_mark as v4sm

    # 7.1 四维静平衡与名义单痕（DOP853）
    p = v4.V4Parameters()
    model = v4.V4Model(p)
    f0, tau0, modal0, sdot0 = model.loads(model.initial, 0.0)
    check("v4 初态四维静平衡（合力/合力矩/模态力/ṡ）",
          np.max(np.abs(f0)) < 1e-10 and abs(tau0) < 1e-11
          and abs(modal0) < 1e-11 and np.max(np.abs(sdot0)) < 1e-12,
          f"|F|={np.max(np.abs(f0)):.2e}, |τ|={abs(tau0):.2e}, |Q|={abs(modal0):.2e}")

    sol, end, events = v4.integrate_v4(model, max_step=10e-6, rtol=1e-10, method="DOP853")
    summary, _, _ = v4sm.analyze_v4_trace(model, sol, end, events)
    check("v4 名义单痕首停 1.231 ms / 0.336 mm / 6.033 N",
          end == "first_velocity_zero"
          and abs(summary["end_time_s"] * 1e3 - 1.2315) < 0.002
          and abs(summary["span_m"] * 1e3 - 0.3361) < 0.002
          and abs(summary["normal_at_end_n"] - 6.0329) < 0.01,
          f"t={summary['end_time_s']*1e3:.4f} ms, span={summary['span_m']*1e3:.4f} mm, N={summary['normal_at_end_n']:.3f} N")
    check("v4 4-DOF 机械能闭合与空间分箱守恒",
          summary["mech_energy_balance_relative_error"] < 1e-6
          and summary["spatial_mapping_relative_error"] < 1e-10
          and summary["coordinate_error_m"] < 1e-9,
          f"E_err={summary['mech_energy_balance_relative_error']:.2e}, map_err={summary['spatial_mapping_relative_error']:.2e}")

    # 7.2 v4 刚性面柔性梁基准（k_n -> ∞）
    p_rig = v4.V4Parameters(rigid=True)
    m_rig = v4.V4Model(p_rig)
    sol_r, end_r, ev_r = v4.integrate_v4(m_rig, max_step=10e-6, rtol=1e-10, method="DOP853")
    sum_r, _, _ = v4sm.analyze_v4_trace(m_rig, sol_r, end_r, ev_r)
    check("v4 刚性面柔性梁极限首停 0.709 ms / 0.152 mm / 16.18 N",
          end_r == "first_velocity_zero"
          and abs(sum_r["end_time_s"] * 1e3 - 0.7094) < 0.002
          and abs(sum_r["span_m"] * 1e3 - 0.1518) < 0.002
          and abs(sum_r["normal_at_end_n"] - 16.178) < 0.02,
          f"t={sum_r['end_time_s']*1e3:.4f} ms, span={sum_r['span_m']*1e3:.4f} mm, N={sum_r['normal_at_end_n']:.3f} N")


# ---------------- 8. P0 严谨性整改专项回归（2026-12-15 新增） ----------------
def test_v4_p0_audits():
    import peak_detection as pd_mod
    import v4_model as v4
    from v4_p0_bifurcation_audit import poincare_return, project_to_sigma
    from v4_p0_energy_friction_audit import (
        analytical_mu_eff,
        app_nominal_params,
        extract_periodic_stats,
        locked_e2_params,
    )
    from validate_e6_peak_detection import generate_synthetic_profile

    # 8.1 有效摩擦本构反转（rational）vs 保持平台（hermite / step）
    ratios_rat = {}
    for u_mm in (5.0, 50.0):
        vp = locked_e2_params(board_speed_m_s=u_mm * 1e-3, activity_mode="rational", theta_kick_rad=0.0)
        m = v4.V4Model(vp)
        sol, _, _ = v4.integrate_v4(
            m, max_step=10e-6, rtol=1e-7, horizon=0.12,
            stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
        )
        t = np.linspace(0.08, 0.12, 401)
        obs = m.sample_all(t, sol.sol(t))
        r_over_n = float(obs["resistance_tot"].mean() / obs["normal_tot"].mean())
        _, _, mu_ana = analytical_mu_eff(u_mm * 1e-3, vp.preload_n, vp.kn_n_m, vp.slip_len_m, vp.air_relax_s, "rational")
        ratios_rat[u_mm] = (r_over_n, mu_ana)

    inv_ratio = ratios_rat[5.0][0] / ratios_rat[50.0][0]
    check("P0-2 锁止 E2 rational 有效摩擦吻合解析且 5/50 反转为 ~0.390",
          abs(ratios_rat[5.0][0] - ratios_rat[5.0][1]) < 1e-6
          and abs(ratios_rat[50.0][0] - ratios_rat[50.0][1]) < 1e-6
          and abs(inv_ratio - 0.3901) < 0.002,
          f"mu5={ratios_rat[5.0][0]:.4f}, mu50={ratios_rat[50.0][0]:.4f}, ratio={inv_ratio:.4f}")

    vp_st = locked_e2_params(board_speed_m_s=0.05, activity_mode="step", theta_kick_rad=0.0)
    m_st = v4.V4Model(vp_st)
    sol_st, _, _ = v4.integrate_v4(
        m_st, max_step=10e-6, rtol=1e-7, horizon=0.12,
        stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
    )
    t_st = np.linspace(0.08, 0.12, 401)
    obs_st = m_st.sample_all(t_st, sol_st.sol(t_st))
    mu_step_50 = float(obs_st["resistance_tot"].mean() / obs_st["normal_tot"].mean())
    check("P0-2 step(A=1) 50 mm/s 精确恢复输入 μ=0.510",
          abs(mu_step_50 - 0.51) < 1e-6, f"R/N={mu_step_50:.6f}")

    # 8.2 四项接口能量闭合（变载 S0 与名义周期单循环）
    m_s0 = v4.V4Model(v4.V4Parameters())
    sol_s0, _, _ = v4.integrate_v4(m_s0, max_step=8e-6, rtol=1e-9, method="DOP853")
    t_s0 = np.linspace(0.0, sol_s0.t[-1], 2001)
    b_s0 = m_s0.interface_energy_budget(t_s0, sol_s0.sol(t_s0))
    check("P0-2 S0 变载四项接口与机械能闭合 (<1e-5)",
          b_s0["iface_closure_rel_err"] < 1e-5 and b_s0["mech_closure_rel_err"] < 1e-5,
          f"iface={b_s0['iface_closure_rel_err']:.2e}, mech={b_s0['mech_closure_rel_err']:.2e}")

    vp_app = app_nominal_params(activity_mode="rational", theta_kick_rad=0.005)
    m_app = v4.V4Model(vp_app)
    sol_app, _, _ = v4.integrate_v4(
        m_app, max_step=8e-6, rtol=1e-8, horizon=0.42,
        stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
    )
    t_app = np.arange(0.0, 0.42 + 1e-12, 1e-5)
    obs_app = m_app.sample_all(t_app, sol_app.sol(t_app))
    st_app = extract_periodic_stats(t_app, obs_app, settled_from=0.35)
    lo = st_app["liftoff_times"]
    t_cyc = np.linspace(float(lo[1]), float(lo[2]), 3001)
    b_cyc = m_app.interface_energy_budget(t_cyc, sol_app.sol(t_cyc))
    check("P0-2 装置名义单周期四项接口能量闭合 (<1e-4)",
          b_cyc["iface_closure_rel_err"] < 1e-4 and b_cyc["mech_closure_rel_err"] < 1e-4,
          f"iface={b_cyc['iface_closure_rel_err']:.2e}, mech={b_cyc['mech_closure_rel_err']:.2e}")

    # 8.3 名义周期轨道庞加莱返回与 Floquet 稳定性
    x_star = project_to_sigma(m_app, sol_app.sol(float(lo[-1])))
    t_guess = float(st_app["period_ms"]) * 1e-3
    for _ in range(2):
        x_next, t_hit, _ = poincare_return(m_app, x_star, t_guess)
        x_star = project_to_sigma(m_app, x_next)
        t_guess = t_hit
    x_chk, t_chk, _ = poincare_return(m_app, x_star, t_guess)
    reduced_idx = [0] + list(range(2, 16))
    ret_err = float(np.linalg.norm(x_chk[reduced_idx] - x_star[reduced_idx]))
    eps_vec = np.array([1e-6, 1e-6, 1e-8, 1e-5, 1e-5, 1e-4, 1e-5] + [1e-6] * 8)
    dp = np.zeros((15, 15))
    for col, idx in enumerate(reduced_idx):
        h = eps_vec[col]
        xp = x_star.copy(); xp[idx] += h; xp = project_to_sigma(m_app, xp)
        xm = x_star.copy(); xm[idx] -= h; xm = project_to_sigma(m_app, xm)
        rp, _, _ = poincare_return(m_app, xp, t_guess)
        rm, _, _ = poincare_return(m_app, xm, t_guess)
        dp[:, col] = (rp[reduced_idx] - rm[reduced_idx]) / (2.0 * h)
    rho_max = float(np.max(np.abs(np.linalg.eigvals(dp))))
    check("P0-3 名义周期轨道稳定 (T≈4.737 ms, 返回误差<1e-4, |ρ_max|<1)",
          abs(t_chk * 1e3 - 4.7368) < 0.002 and ret_err < 1e-4 and rho_max < 1.0,
          f"T={t_chk*1e3:.4f} ms, ret_err={ret_err:.2e}, |ρ_max|={rho_max:.4f}")

    # 8.4 E6 盲测检峰模块恢复已知点距 (<2% 误差且无倍频)
    errs = []
    dbls = []
    for pitch in (1.92, 2.37):
        x_m, y_m, _ = generate_synthetic_profile(pitch, 14.479, "clean", seed=7)
        res = pd_mod.blind_pitch_analysis(x_m, y_m)
        errs.append(abs(res["pitch_median_mm"] - pitch) / pitch)
        dbls.append(res["period_doubling_flag"])
    check("P0-4 盲测检峰精确恢复 1.92 / 2.37 mm (<2% 误差, 无倍频)",
          all(e < 0.02 for e in errs) and not any(dbls),
          f"rel_errs={[round(e, 4) for e in errs]}, doubling={dbls}")


def test_v4_p1_p2_audits():
    """9. P1 机构质量/几何/采集链/锁止分离 与 P2 留出管线回归断言"""
    import analyze_e2e6_sync as sync_mod
    import daq_chain_audit as daq_mod
    import p2_holdout_pipeline as p2_mod
    import v4_p1_apparatus_mass_audit as p1_mod
    import v4_model as v4

    # 9.1 V4Model 含全套随动质量 + 实测锥形粉笔覆盖：机械能与接口能量闭合 + C++/Python 周期一致
    vp_g2a = p1_mod.make_base_route_b(
        length_m=0.06054,
        radius_m=0.0040925,
        mass_override_kg=0.0129284,
        inertia_override_kg_m2=6.5848e-6,
        kb_override_n_m=17474.91,
        mode_mass_override_kg=2.9941e-5,
        stage_mass_x_kg=0.067,
        stage_mass_y_kg=0.142,
        clamp_inertia_kg_m2=4.5e-6,
        ky_n_m=6180.0,
        angle_deg=-10.0,
        board_speed_m_s=0.14,
        preload_n=0.35,
        theta_kick_rad=0.008,
    )
    m_g2a = v4.V4Model(vp_g2a)
    sol_g2a, _, _ = v4.integrate_v4(
        m_g2a, max_step=8e-6, rtol=1e-7, horizon=0.60,
        stop_at_velocity_zero=False, stop_at_force_zero=False, stop_at_gap_opening=False,
    )
    t_g2a = np.arange(0.0, 0.60 + 1e-12, 1e-5)
    bud_g2a = m_g2a.interface_energy_budget(t_g2a, sol_g2a.sol(t_g2a))
    st_g2a = p1_mod.extract_stats(t_g2a, bud_g2a["obs"], settled_from=0.35)
    cpp_g2a_path = ROOT / "simulations" / "V4_P1_机构质量几何与联合工作窗_2026-12-15" / "cpp_python_crosscheck.csv"
    with cpp_g2a_path.open(encoding="utf-8-sig", newline="") as f:
        xrows = list(csv.DictReader(f))
    cpp_row = next(r for r in xrows if r["case_id"] == "G2a_taper_routeB_ss_hw_S02")
    rel_cpp_py = abs(st_g2a["period_ms"] - float(cpp_row["cpp_period_ms"])) / float(cpp_row["cpp_period_ms"])
    check(
        "P1 含随动质量+锥台粉笔能量闭合(<1e-4)且与C++周期吻合(<1e-3)",
        bud_g2a["mech_closure_rel_err"] < 1e-4
        and bud_g2a["iface_closure_rel_err"] < 1e-4
        and rel_cpp_py < 1e-3
        and st_g2a["status"] == 2,
        f"mech={bud_g2a['mech_closure_rel_err']:.2e}, iface={bud_g2a['iface_closure_rel_err']:.2e}, relT={rel_cpp_py:.2e}",
    )

    # 9.2 采集链共振与环路功相移审计自检
    res_rows = daq_mod.audit_sensor_resonance()
    lc150 = next(r for r in res_rows if "LC_1kg_typ" in r["sensor_config"] and r["suspended_mass_g"] == 150.0)
    trace = daq_mod.load_nominal_settled()
    _, crit = daq_mod.audit_phase_skew_and_filtering(trace)
    check(
        "P1 采集链共振(<211 Hz)与环路功临界相移红线(<0.30 ms)检出",
        (not lc150["usable_for_211hz_force"])
        and lc150["fn_hz"] < 120.0
        and 0.0 < crit["max_tolerable_skew_10pct_ms"] <= 0.05
        and crit["min_sign_flip_skew_ms"] is not None
        and crit["min_sign_flip_skew_ms"] < 0.30,
        f"fn_150g={lc150['fn_hz']} Hz, skew_10pct={crit['max_tolerable_skew_10pct_ms']} ms, flip={crit['min_sign_flip_skew_ms']} ms",
    )

    # 9.3 锁止扫速分析脚本拦截式(7)并检出法向力缓漂
    sync_out = sync_mod.run_self_test()
    lk = sync_out["locked_20_80"]
    check(
        "P1 锁止 E2 分析禁用式(7)并检出法向力漂移 (1.828->1.923 N)",
        (not lk["eq7_applicable"])
        and (lk["mu_lock"] is None)
        and lk["drift_warning"]
        and abs(sync_out["mean_normal_50_100ms_n"] - 1.8279) < 0.01
        and abs(sync_out["mean_normal_150_200ms_n"] - 1.9227) < 0.01,
        f"eq7={lk['eq7_applicable']}, N50_100={sync_out['mean_normal_50_100ms_n']}, N150_200={sync_out['mean_normal_150_200ms_n']}",
    )

    # 9.4 P2 留出管线三场景判定与归档留出预测误差验证
    verdicts = {}
    for sc, mk, vs, law, seed in (
        ("M2_truth", 0.51, 0.018, "M2", 101),
        ("M1_truth", 0.51, 0.018, "M1", 202),
        ("flat_stribeck_indistinguishable", 0.51, 0.0012, "M2", 303),
    ):
        cal_r, hold_r = p2_mod.generate_synthetic_steady_dataset(
            scenario=sc, true_mu_k=mk, true_v_s=vs, true_law=law, seed=seed
        )
        assert {r["ChalkID"] for r in cal_r}.isdisjoint({r["ChalkID"] for r in hold_r})
        verdicts[sc] = p2_mod.discriminate_m1_m2(cal_r)["verdict"]
    p2_sum_path = ROOT / "experiments" / "P2_20261215_holdout_pipeline_rehearsal" / "summary.json"
    p2_sum = json.loads(p2_sum_path.read_text(encoding="utf-8"))
    dash_trials = p2_sum["scenarios"][0]["holdout_dash_trials"]
    check(
        "P2 管线准确分辨 M2/M1/不可区分 且虚线留出点距误差<6%",
        verdicts["M2_truth"] == "support_M2"
        and verdicts["M1_truth"] == "support_M1"
        and verdicts["flat_stribeck_indistinguishable"] == "indistinguishable"
        and all(t["pitch_rel_err"] < 0.06 for t in dash_trials[:2])
        and dash_trials[2]["status_note"] == "non_oscillating_control_recorded",
        f"verdicts={verdicts}, pitch_errs={[t['pitch_rel_err'] for t in dash_trials[:2]]}",
    )


# ---------------- 10. chalk-apparatus-v4 CAD 工程审计与动力学联动回归 ----------------
def test_cad_v4_audit():
    cad_dir = ROOT / "assets" / "实验装置" / "chalk-apparatus-v4"
    audit = json.loads((cad_dir / "manufacturing_audit_report.json").read_text(encoding="utf-8"))
    dyn = json.loads((cad_dir / "v4_dynamics_crosscheck.json").read_text(encoding="utf-8"))

    gm = audit["generalized_mass_and_resonance"]
    vc = gm["v3_reference_comparison"]
    asm_ok = all(v["hits"] == 0 for v in audit["assembly_checks"].values())
    sweep_ok = (
        len(audit["angle_sweep_checks"]) == 11
        and audit["angle_sweep_checks"][0]["theta_deg"] == -30.0
        and audit["angle_sweep_checks"][-1]["theta_deg"] == 55.0
        and all(s["arc_screw_in_slot_clear"] and s["max_interference_mm3"] < 1e-3 for s in audit["angle_sweep_checks"])
    )
    wrench_ok = len(audit["wrench_accessibility_checks"]) == 14 and all(w["clear"] for w in audit["wrench_accessibility_checks"])
    check(
        "CAD v4 全维度审计(13+3件/9 DXF/6态零干涉/11档-30~+55°/14扳手无阻/减重与下沉)",
        audit["passed"]
        and len(audit["parts_3d_primary_checks"]) == 13
        and len(audit["parts_3d_backup_checks"]) == 3
        and len(audit["laser_dxf_checks"]) == 9
        and asm_ok
        and sweep_ok
        and wrench_ok
        and vc["v4_P02_PA12_g"] < 35.0
        and gm["stage_mass_y_kg"] < 0.125
        and gm["gravity_sag_with_G2a_mm"]["S02_6180Nm"] < 0.25,
        f"P02={vc['v4_P02_PA12_g']}g, my={gm['stage_mass_y_kg']}kg, sag_S02={gm['gravity_sag_with_G2a_mm']['S02_6180Nm']}mm",
    )

    c0 = dyn["cases"][0]
    check(
        "CAD v4 真实广义质量×v4_model 动力学闭环 (G2a@-5°周期虚线/盲测<5%/闭合<1e-4)",
        dyn["passed"]
        and c0["case_id"] == "G2a_routeB_S02_m5deg_primary"
        and c0["status"] == 2
        and c0["pitch_rel_err"] < 0.05
        and c0["blank_fraction_5pct"] > 0.70
        and all(c["mech_closure_rel_err"] < 1e-4 and c["iface_closure_rel_err"] < 1e-4 for c in dyn["cases"]),
        f"pitch={c0['blind_pitch_mm']}mm (err={c0['pitch_rel_err']}), blank={c0['blank_fraction_5pct']}",
    )


# ---------------- 11. chalk-apparatus-v4r2 DFM 可加工性定型与五工艺动力学闭环回归 ----------------
def test_cad_v4r2_dfm_audit():
    cad_dir = ROOT / "assets" / "实验装置" / "chalk-apparatus-v4r2"
    base_dfm = json.loads((cad_dir / "v4_pre_dfm_baseline_findings.json").read_text(encoding="utf-8"))
    audit = json.loads((cad_dir / "dfm_audit_report.json").read_text(encoding="utf-8"))
    dyn = json.loads((cad_dir / "v4r2_dynamics_crosscheck.json").read_text(encoding="utf-8"))

    vpg = audit["vendor_process_groups"]
    gm = audit["generalized_mass_and_resonance"]
    asm_ok = all(v["hits"] == 0 for v in audit["assembly_checks"].values())
    dfm_ok = len(audit["dfm_12_remediation_checks"]) == 12 and all(d["passed"] for d in audit["dfm_12_remediation_checks"])
    sweep_ok = (
        len(audit["angle_sweep_checks"]) == 11
        and all(s["arc_screw_in_slot_clear"] and s["max_interference_mm3"] < 1e-3 for s in audit["angle_sweep_checks"])
    )
    wrench_ok = len(audit["wrench_accessibility_checks"]) == 16 and all(w["clear"] for w in audit["wrench_accessibility_checks"])
    bom_ok = len(audit["fastener_bom_closure_checks"]) == 13 and all(j["in_bom"] for j in audit["fastener_bom_closure_checks"])

    check(
        "CAD v4r2 DFM 定型(v4 12缺陷清零/5工艺13+3件/9 DXF/6态零干涉/16扳手/13紧固件闭环)",
        base_dfm["defect_count"] == 12
        and audit["passed"]
        and audit["critical_defects"] == 0
        and audit["high_defects"] == 0
        and dfm_ok
        and len(vpg["01_cnc_6061_al"]) == 5
        and len(vpg["02_mjf_pa12"]) == 5
        and len(vpg["03_sla_tough_resin"]) == 3
        and len(vpg["optional_3d_backup"]) == 3
        and len(audit["laser_etch_dxf_checks"]) == 9
        and asm_ok
        and sweep_ok
        and wrench_ok
        and bom_ok
        and gm["stage_mass_y_kg"] < 0.120
        and gm["gravity_sag_with_G2a_mm"]["S02_primary"] < 0.22
        and gm["suspended_resonance_hz"]["with_P10B_bypass_6061Al"] > 1200.0,
        f"my={gm['stage_mass_y_kg']}kg, sag={gm['gravity_sag_with_G2a_mm']['S02_primary']}mm, fn_bypass={gm['suspended_resonance_hz']['with_P10B_bypass_6061Al']}Hz",
    )

    c0 = dyn["cases"][0]
    check(
        "CAD v4r2 五工艺广义质量×SUS301-EH刚度动力学闭环 (3工况status=2/盲测<2%/闭合<1e-4)",
        dyn["passed"]
        and c0["case_id"] == "G2a_routeB_S02_m5deg_primary"
        and all(c["status"] == 2 and c["visible_blank"] and c["pitch_rel_err"] < 0.02 for c in dyn["cases"])
        and all(c["mech_closure_rel_err"] < 1e-4 and c["iface_closure_rel_err"] < 1e-4 for c in dyn["cases"]),
        f"m5_pitch={c0['blind_pitch_mm']}mm (err={c0['pitch_rel_err']}), blank={c0['blank_fraction_5pct']}",
    )


# ---------------- 12. chalk-apparatus-v4r3 14处热熔螺母改模审计与动力学闭环回归 ----------------
def test_cad_v4r3_heatset_audit():
    cad_dir = ROOT / "assets" / "实验装置" / "chalk-apparatus-v4r3"
    audit = json.loads((cad_dir / "dfm_audit_report.json").read_text(encoding="utf-8"))
    dyn = json.loads((cad_dir / "v4r3_dynamics_crosscheck.json").read_text(encoding="utf-8"))

    vpg = audit["vendor_process_groups"]
    hs = audit["heatset_insert_14_checks"]
    gm = audit["generalized_mass_and_resonance"]
    asm_ok = all(v["hits"] == 0 for v in audit["assembly_checks"].values())
    dfm_ok = len(audit["dfm_12_remediation_checks"]) == 12 and all(d["passed"] for d in audit["dfm_12_remediation_checks"])
    hs_ok = (
        len(hs) == 4
        and sum(v["qty"] for v in hs.values()) == 14
        and all(v["passed"] for v in hs.values())
    )
    sweep_ok = (
        len(audit["angle_sweep_checks"]) == 11
        and all(s["arc_screw_in_slot_clear"] and s["max_interference_mm3"] < 1e-3 for s in audit["angle_sweep_checks"])
    )
    wrench_ok = len(audit["wrench_accessibility_checks"]) == 16 and all(w["clear"] for w in audit["wrench_accessibility_checks"])
    bom_ok = len(audit["fastener_bom_closure_checks"]) == 15 and all(j["in_bom"] for j in audit["fastener_bom_closure_checks"])

    check(
        "CAD v4r3 热熔螺母改模(14处M3×6×OD4.2/M4×8×OD5.3全通/5+5+3+3件/9 DXF/6态零干涉/16扳手/15闭环)",
        audit["passed"]
        and audit["critical_defects"] == 0
        and audit["high_defects"] == 0
        and dfm_ok
        and hs_ok
        and len(vpg["01_heatset_petg_pa12"]) == 5
        and len(vpg["02_mjf_pa12"]) == 5
        and len(vpg["03_sla_tough_resin"]) == 3
        and len(vpg["optional_3d_backup"]) == 3
        and len(audit["laser_etch_dxf_checks"]) == 9
        and asm_ok
        and sweep_ok
        and wrench_ok
        and bom_ok
        and gm["stage_mass_y_kg"] < 0.120
        and gm["gravity_sag_with_G2a_mm"]["S02_primary"] < 0.22
        and gm["suspended_resonance_hz"]["with_P10B_bypass_PETG"] > 220.0,
        f"inserts=14, P09_wall={hs['P09_4x_M3x6_OD4p2']['min_edge_wall_mm']}mm, P10B_wall={hs['P10B_2x_M4x8_OD5p3']['min_edge_wall_mm']}mm",
    )

    c0 = dyn["cases"][0]
    check(
        "CAD v4r3 真实广义质量×SUS301-EH刚度动力学闭环 (3工况status=2/盲测<2%/闭合<1e-4)",
        dyn["passed"]
        and c0["case_id"] == "G2a_routeB_S02_m5deg_primary"
        and all(c["status"] == 2 and c["visible_blank"] and c["pitch_rel_err"] < 0.02 for c in dyn["cases"])
        and all(c["mech_closure_rel_err"] < 1e-4 and c["iface_closure_rel_err"] < 1e-4 for c in dyn["cases"]),
        f"m5_pitch={c0['blind_pitch_mm']}mm (err={c0['pitch_rel_err']}), blank={c0['blank_fraction_5pct']}",
    )


# ---------------- 13. chalk-apparatus-v4r4 发厂就绪级 (严格R12 DXF + COMSOL校准 + 3D修复) 回归 ----------------
def test_cad_v4r4_vendor_ready_audit():
    cad_dir = ROOT / "assets" / "实验装置" / "chalk-apparatus-v4r4"
    audit = json.loads((cad_dir / "dfm_audit_report.json").read_text(encoding="utf-8"))
    dyn = json.loads((cad_dir / "v4r4_dynamics_crosscheck.json").read_text(encoding="utf-8"))
    pkg_dir = cad_dir / "vendor_packages"

    vpg = audit["vendor_process_groups"]
    hs = audit["heatset_insert_14_checks"]
    rem = audit["v4r4_cad_remediation_checks"]
    coax = audit["coaxiality_and_bolt_head_checks"]
    corr = audit["h03_extraction_corridor_checks"]
    cs = audit["comsol_spring_verification"]
    dxfs = audit["laser_etch_dxf_checks"]

    dxf_ok = (
        len(dxfs) == 9
        and all(
            d["strict_r12_no_insunits"]
            and d["has_ltype_layer0_blocks"]
            and d["crlf_only"]
            and d["closed"]
            and d["vol_rel_err"] < 1e-6
            and d["freecad_import_dxf_rel_err"] < 1e-6
            for d in dxfs
        )
    )
    cs_ok = (
        len(cs) == 6
        and all(abs(v["error_pct"]) < 1.0 for v in cs.values())
        and all(abs(cs[k]["error_pct"]) < 0.5 for k in ("S02", "S04", "S06"))
    )
    hs_ok = len(hs) == 4 and sum(v["qty"] for v in hs.values()) == 14 and all(v["passed"] for v in hs.values())
    rem_ok = all(v["passed"] for v in rem.values()) and not rem["P02_floating_fins_eliminated"]["any_fin_present"]
    coax_ok = all(v["m3_misaligned"] == 0 and v["m4_misaligned"] == 0 and v["head_and_hexkey_hits"] == 0 for v in coax.values())
    corr_ok = len(corr) == 3 and all(v["clear"] and v["max_interference_mm3"] < 1e-3 for v in corr.values())
    asm_ok = all(v["hits"] == 0 for v in audit["assembly_checks"].values())
    zips_ok = (
        (pkg_dir / "chalk-apparatus-v4r4_发厂包_路线B首件金属件_直发版.zip").is_file()
        and (pkg_dir / "chalk-apparatus-v4r4_发厂包_全量金属件含路线A备用.zip").is_file()
    )

    import zipfile as _zf

    nested_specs = [
        ("chalk-apparatus-v4r4_排版总图_路线B首件金属件.dxf", "chalk-apparatus-v4r4_发厂包_路线B首件金属件_直发版.zip", 4, 48, 98),
        ("chalk-apparatus-v4r4_排版总图_全量金属件含路线A备用.dxf", "chalk-apparatus-v4r4_发厂包_全量金属件含路线A备用.zip", 6, 62, 142),
    ]
    nested_ok = True
    for dxf_name, zip_name, exp_frames, exp_parts, exp_holes in nested_specs:
        dxf_p = pkg_dir / dxf_name
        zip_p = pkg_dir / zip_name
        if not dxf_p.is_file() or not zip_p.is_file():
            nested_ok = False
            break
        raw_b = dxf_p.read_bytes()
        crlf_n = raw_b.count(b"\r\n")
        if crlf_n == 0 or raw_b.count(b"\n") != crlf_n or raw_b.count(b"\r") != crlf_n:
            nested_ok = False
            break
        lines = raw_b.decode("gbk").splitlines()
        if "$INSUNITS" in lines or "AC1009" not in lines or "ANSI_936" not in lines:
            nested_ok = False
            break
        n_fr = n_pt = n_hl = 0
        for idx in range(0, len(lines) - 3, 2):
            if lines[idx] == "0" and lines[idx + 1] == "POLYLINE" and lines[idx + 2] == "8":
                if lines[idx + 3] == "SHEET_FRAME":
                    n_fr += 1
                elif lines[idx + 3] == "CUT_OUTER":
                    n_pt += 1
            elif lines[idx] == "0" and lines[idx + 1] == "CIRCLE" and lines[idx + 2] == "8" and lines[idx + 3] == "CUT_HOLES":
                n_hl += 1
        with _zf.ZipFile(zip_p, "r") as zf_in:
            in_zip = dxf_name in zf_in.namelist()
        if (n_fr, n_pt, n_hl) != (exp_frames, exp_parts, exp_holes) or not in_zip:
            nested_ok = False
            break

    check(
        "CAD v4r4 发厂就绪级(9严格R12 DXF/COMSOL±0.5%/P02无飞边/P01深孔/0.80导唇/3轴拔插零撞/双排版总图&发厂包)",
        audit["passed"]
        and audit["critical_defects"] == 0
        and audit["high_defects"] == 0
        and len(vpg["01_heatset_petg_pa12"]) == 5
        and len(vpg["02_mjf_pa12"]) == 5
        and len(vpg["03_sla_tough_resin"]) == 3
        and len(vpg["optional_3d_backup"]) == 3
        and dxf_ok
        and cs_ok
        and hs_ok
        and rem_ok
        and coax_ok
        and corr_ok
        and asm_ok
        and zips_ok
        and nested_ok,
        f"S02/S04/S06_err={cs['S02']['error_pct']:+.2f}%/{cs['S04']['error_pct']:+.2f}%/{cs['S06']['error_pct']:+.2f}%, lip={rem['P03_P04A_cross_pad_lips']['min_measured_lip_mm']}mm, nested_ok={nested_ok}",
    )

    c0 = dyn["cases"][0]
    check(
        "CAD v4r4 真实广义质量×COMSOL校准刚度动力学闭环 (3工况status=2/首件盲测<2%/全<5%/闭合<1e-4)",
        dyn["passed"]
        and c0["case_id"] == "G2a_routeB_S02_m5deg_primary"
        and c0["pitch_rel_err"] < 0.02
        and all(c["status"] == 2 and c["visible_blank"] and c["pitch_rel_err"] < 0.05 for c in dyn["cases"])
        and all(c["mech_closure_rel_err"] < 1e-4 and c["iface_closure_rel_err"] < 1e-4 for c in dyn["cases"]),
        f"m5_pitch={c0['blind_pitch_mm']}mm (err={c0['pitch_rel_err']}), blank={c0['blank_fraction_5pct']}",
    )


def test_cad_v4r4_budget_100rmb_package():
    import zipfile as _zf
    import pymupdf

    bdir = ROOT / "assets" / "实验装置" / "chalk-apparatus-v4r4" / "budget_100rmb"
    guide_md = ROOT / "docs" / "实验指导" / "chalk-apparatus-v4r4_百元极限降本制作与下单方案_2026-12-28.md"
    dyn_p = bdir / "budget_100rmb_dynamics_crosscheck.json"
    pdf_p = bdir / "v4r4_百元版_片簧1比1裁剪冲孔纸模_A4实际大小打印.pdf"
    csv_p = bdir / "BOM_百元极限降本采购清单.csv"
    png1_p = bdir / "views_budget_01_diy_template_preview.png"
    png2_p = bdir / "views_budget_02_minimal_wire_edm_dxf.png"
    files_ok = all(p.is_file() and p.stat().st_size > 0 for p in (guide_md, dyn_p, pdf_p, csv_p, png1_p, png2_p))

    pdf_ok = False
    pdf_dim_txt = "missing"
    if pdf_p.is_file():
        doc = pymupdf.open(pdf_p)
        w_mm = doc[0].rect.width * 25.4 / 72.0
        h_mm = doc[0].rect.height * 25.4 / 72.0
        pdf_ok = doc.page_count == 1 and abs(w_mm - 297.0) <= 1.0 and abs(h_mm - 210.0) <= 1.0
        pdf_dim_txt = f"{w_mm:.1f}x{h_mm:.1f}mm({doc.page_count}p)"
        doc.close()

    dxf_specs = [
        ("v4r4_百元版_极简仅S06快走丝叠切_6片.dxf", 1, 6, 12),
        ("v4r4_百元版_精简三组片簧快走丝叠切_11片.dxf", 2, 11, 32),
    ]
    dxf_ok = True
    for dxf_name, exp_fr, exp_pt, exp_hl in dxf_specs:
        dp = bdir / dxf_name
        if not dp.is_file():
            dxf_ok = False
            break
        raw_b = dp.read_bytes()
        crlf_n = raw_b.count(b"\r\n")
        if crlf_n == 0 or raw_b.count(b"\n") != crlf_n or raw_b.count(b"\r") != crlf_n:
            dxf_ok = False
            break
        lines = raw_b.decode("gbk").splitlines()
        if "$INSUNITS" in lines or "AC1009" not in lines or "ANSI_936" not in lines:
            dxf_ok = False
            break
        n_fr = n_pt = n_hl = 0
        for idx in range(0, len(lines) - 3, 2):
            if lines[idx] == "0" and lines[idx + 1] == "POLYLINE" and lines[idx + 2] == "8":
                if lines[idx + 3] == "SHEET_FRAME":
                    n_fr += 1
                elif lines[idx + 3] == "CUT_OUTER":
                    n_pt += 1
            elif lines[idx] == "0" and lines[idx + 1] == "CIRCLE" and lines[idx + 2] == "8" and lines[idx + 3] == "CUT_HOLES":
                n_hl += 1
        if (n_fr, n_pt, n_hl) != (exp_fr, exp_pt, exp_hl):
            dxf_ok = False
            break

    zip_specs = [
        ("01_FDM自打包_PETG_含P05P06P07塑料压板垫片.zip", 12),
        ("02_嘉立创SLA外发精件包_仅3种4件_约35元.zip", 7),
        ("03_快走丝极简片簧发厂包_备选升级.zip", 9),
    ]
    zips_ok = True
    for zn, exp_cnt in zip_specs:
        zp = bdir / zn
        if not zp.is_file():
            zips_ok = False
            break
        with _zf.ZipFile(zp, "r") as zf_in:
            infos = [i for i in zf_in.infolist() if not i.is_dir()]
            if zf_in.testzip() is not None or len(infos) != exp_cnt or any(i.file_size <= 0 for i in infos):
                zips_ok = False
                break

    dyn = json.loads(dyn_p.read_text(encoding="utf-8"))
    primary_ids = {"TrackA_DIY_G2a_m5deg", "TrackB_S06EDM_G2a_m5deg", "TrackC_3BladeEDM_G2a_m5deg"}
    prim = [c for c in dyn["cases"] if c["case_id"] in primary_ids]
    dyn_ok = (
        bool(dyn["passed"])
        and len(prim) == 3
        and all(
            c["status"] == 2
            and c["visible_blank"]
            and c["blank_fraction_5pct"] > 0.50
            and c["pitch_rel_err"] is not None
            and c["pitch_rel_err"] < 0.05
            and c["mech_closure_rel_err"] < 1e-4
            and c["iface_closure_rel_err"] < 1e-4
            for c in prim
        )
    )
    ca = next(c for c in prim if c["case_id"] == "TrackA_DIY_G2a_m5deg")
    check(
        "CAD v4r4 百元极限降本包 (1:1纸模PDF/2极简R12 DXF/3直用ZIP/A-B-C三轨-5°动力学闭环)",
        files_ok and pdf_ok and dxf_ok and zips_ok and dyn_ok,
        f"pdf={pdf_dim_txt}, TrackA_pitch={ca['blind_pitch_mm']}mm(err={ca['pitch_rel_err']},b5={ca['blank_fraction_5pct']}), dxf={dxf_ok}, zips={zips_ok}",
    )


def test_cad_v4r4_plan_b_turnkey_pack():
    import zipfile as _zf
    import pymupdf

    pdir = ROOT / "assets" / "实验装置" / "chalk-apparatus-v4r4" / "plan_b"
    guide_md = ROOT / "docs" / "实验指导" / "chalk-apparatus-v4r4_PlanB完整发厂与个人实操手册_2026-12-28.md"
    dyn_p = pdir / "plan_b_dynamics_crosscheck.json"
    bom_p = pdir / "BOM_PlanB_采购与发厂总表.csv"
    dxf_p = pdir / "PlanB_S06片簧排版总图_SUS301EH全硬0p15MM_6片.dxf"
    tpl_pdf = pdir / "PlanB_直条裁剪与S06来料1比1检验纸模_A4实际大小.pdf"
    pdf_s06 = pdir / "S06加工工艺与验收说明单_可打印版.pdf"
    pdf_sla = pdir / "SLA下单参数与验收卡_可打印版.pdf"
    pdf_fdm = pdir / "FDM分盘打印与14热熔螺母验收卡_可打印版.pdf"
    png1 = pdir / "views_plan_b_01_diy_cut_and_inspect.png"
    png2 = pdir / "views_plan_b_02_workflow_and_packages.png"
    files_ok = all(
        p.is_file() and p.stat().st_size > 0
        for p in (guide_md, dyn_p, bom_p, dxf_p, tpl_pdf, pdf_s06, pdf_sla, pdf_fdm, png1, png2)
    )

    pdfs_ok = True
    tpl_dim = "missing"
    for pp, check_exact in ((tpl_pdf, True), (pdf_s06, False), (pdf_sla, False), (pdf_fdm, False)):
        if not pp.is_file():
            pdfs_ok = False
            break
        doc = pymupdf.open(pp)
        w_mm = doc[0].rect.width * 25.4 / 72.0
        h_mm = doc[0].rect.height * 25.4 / 72.0
        if doc.page_count != 1 or (check_exact and (abs(w_mm - 297.0) > 1.0 or abs(h_mm - 210.0) > 1.0)):
            pdfs_ok = False
        if check_exact:
            tpl_dim = f"{w_mm:.1f}x{h_mm:.1f}mm({doc.page_count}p)"
        doc.close()

    dxf_ok = False
    if dxf_p.is_file():
        raw_b = dxf_p.read_bytes()
        crlf_n = raw_b.count(b"\r\n")
        if crlf_n > 0 and raw_b.count(b"\n") == crlf_n and raw_b.count(b"\r") == crlf_n:
            lines = raw_b.decode("gbk").splitlines()
            if "$INSUNITS" not in lines and "AC1009" in lines and "ANSI_936" in lines:
                n_fr = n_pt = n_hl = 0
                for idx in range(0, len(lines) - 3, 2):
                    if lines[idx] == "0" and lines[idx + 1] == "POLYLINE" and lines[idx + 2] == "8":
                        if lines[idx + 3] == "SHEET_FRAME":
                            n_fr += 1
                        elif lines[idx + 3] == "CUT_OUTER":
                            n_pt += 1
                    elif lines[idx] == "0" and lines[idx + 1] == "CIRCLE" and lines[idx + 2] == "8" and lines[idx + 3] == "CUT_HOLES":
                        n_hl += 1
                dxf_ok = (n_fr, n_pt, n_hl) == (1, 6, 12)

    zip_specs = [
        ("01_直发快走丝微激光厂_仅S06片簧6片.zip", 5),
        ("02_直发嘉立创SLA_仅P04A_P04B_P04C共4件.zip", 8),
        ("03_FDM自打或代打_PETG_11种36件.zip", 13),
    ]
    zips_ok = True
    for zn, exp_cnt in zip_specs:
        zp = pdir / zn
        if not zp.is_file():
            zips_ok = False
            break
        with _zf.ZipFile(zp, "r") as zf_in:
            infos = [i for i in zf_in.infolist() if not i.is_dir()]
            if zf_in.testzip() is not None or len(infos) != exp_cnt or any(i.file_size <= 0 for i in infos):
                zips_ok = False
                break

    dyn = json.loads(dyn_p.read_text(encoding="utf-8"))
    core_ids = {"PlanB_12mm_G2a_m5deg", "PlanB_12mm_Cyl7mm_m22p5deg", "PlanB_12p7mm_Feeler_G2a_m5deg"}
    boundary_ids = {"PlanB_12mm_G2a_m10deg"}
    core_rows = [c for c in dyn["cases"] if c["case_id"] in core_ids]
    bnd_rows = [c for c in dyn["cases"] if c["case_id"] in boundary_ids]
    dyn_ok = (
        bool(dyn["passed"])
        and bool(dyn.get("boundary_note"))
        and len(core_rows) == 3
        and len(bnd_rows) == 1
        and all(
            c["status"] == 2
            and c["visible_blank"]
            and c["pitch_rel_err"] is not None
            and c["pitch_rel_err"] < 0.05
            and c["mech_closure_rel_err"] < 1e-4
            and c["iface_closure_rel_err"] < 1e-4
            and (not c["is_g2a"] or c["blank_fraction_5pct"] > 0.50)
            for c in core_rows
        )
        and all(
            c["status"] in (2, 3)
            and c["visible_blank"]
            and c["blank_fraction_5pct"] > 0.50
            and c["pitch_rel_err"] is not None
            and c["pitch_rel_err"] < 0.05
            and c["mech_closure_rel_err"] < 1e-4
            and c["iface_closure_rel_err"] < 1e-4
            for c in bnd_rows
        )
    )
    c0 = next(c for c in core_rows if c["case_id"] == "PlanB_12mm_G2a_m5deg")
    cb = bnd_rows[0]
    check(
        "CAD v4r4 Plan B 完整直发包 (S06严格R12/3直发ZIP/4份单页PDF含1:1纸模/3核心status=2+-10°边界说明)",
        files_ok and pdfs_ok and dxf_ok and zips_ok and dyn_ok,
        f"tpl={tpl_dim}, m5={c0['blind_pitch_mm']}mm(err={c0['pitch_rel_err']},b5={c0['blank_fraction_5pct']}), m10_CV={cb['period_cv']}, dxf={dxf_ok}, zips={zips_ok}",
    )


if __name__ == "__main__":
    print("=" * 68)
    print("回归测试：v1 / v2 / v3 / v4 基准、P0/P1/P2/CAD-v4 专项审计与 I(ξ) 后处理")
    print("=" * 68)
    test_deposit_profile()
    test_v1_nominal()
    test_v2_baseline()
    test_v2_rigid()
    test_v2_s6b()
    test_v3_benchmark()
    test_v4_benchmark()
    test_v4_p0_audits()
    test_v4_p1_p2_audits()
    test_cad_v4_audit()
    test_cad_v4r2_dfm_audit()
    test_cad_v4r3_heatset_audit()
    test_cad_v4r4_vendor_ready_audit()
    test_cad_v4r4_budget_100rmb_package()
    test_cad_v4r4_plan_b_turnkey_pack()
    print("-" * 68)
    if FAIL:
        print(f"结果：{len(FAIL)} 项失败 -> {FAIL}")
        sys.exit(1)
    print("结果：全部通过")
