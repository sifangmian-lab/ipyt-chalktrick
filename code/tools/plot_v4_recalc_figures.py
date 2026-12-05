"""Generate all 17 high-resolution v4 vs v3 comparison figures in simulations/V4_全量重算v3对照_2026-12-05/figures/."""
from __future__ import annotations

import csv
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
import numpy as np

CODE_DIR = Path(__file__).resolve().parents[1]
ROOT = CODE_DIR.parent
sys.path.insert(0, str(CODE_DIR))

from v3_recalculate import ANGLES, CONTACTS, FRICTION  # noqa: E402

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

V4_DIR = ROOT / "simulations" / "V4_全量重算v3对照_2026-12-05"
V3_SINGLE = ROOT / "simulations" / "V3_单痕基准_2026-11-17"
V3_BATCH = ROOT / "simulations" / "V3_全量复核_2026-12-01" / "full_batch"
V3_DEDUCT = ROOT / "simulations" / "V3_全量复核_2026-12-01" / "experiment_deductions"
FIG_DIR = V4_DIR / "figures"

C_V4 = "#0f5c6e"
C_V4_ACC = "#c85a32"
C_V3 = "#64748b"
C_GREEN = "#1b8a5a"
C_BLUE = "#1d4ed8"
C_RED = "#b14848"
C_AMBER = "#d97706"


def load_csv(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def flt(val, default=np.nan):
    if val is None or val == "" or val == "None":
        return default
    return float(val)


def save_fig(fig, name: str) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / name, dpi=180)
    plt.close(fig)
    print(f"  [fig] saved {name}", flush=True)


# ----------------------------------------------------------------------
# Fig 1: S0 Single-mark benchmark + bending q(t) + 5-stage ablation
# ----------------------------------------------------------------------
def fig01_s0_benchmark():
    tr4 = load_csv(V4_DIR / "single_mark" / "trajectory.csv")
    pr4 = load_csv(V4_DIR / "single_mark" / "profile.csv")
    ab4 = load_csv(V4_DIR / "single_mark" / "ablation.csv")
    tr3 = load_csv(V3_SINGLE / "trajectory.csv")
    pr3 = load_csv(V3_SINGLE / "profile.csv")

    t4 = np.array([flt(r["time_s"]) * 1e3 for r in tr4])
    t3 = np.array([flt(r["time_s"]) * 1e3 for r in tr3])

    fig, axes = plt.subplots(2, 2, figsize=(11.5, 7.6), layout="constrained")
    fig.suptitle("图 1　S0 名义单痕基准：v4（4-DOF 柔性八点）vs v3（3-DOF 刚体尖端）及五级物理消融", fontsize=13, fontweight="bold")

    # (0,0) Forces
    ax = axes[0, 0]
    ax.plot(t4, [flt(r["normal_n"]) for r in tr4], color=C_V4, lw=2.0, label="v4 法向力 N(t)")
    ax.plot(t4, [-flt(r["tangential_force_n"]) for r in tr4], color=C_V4_ACC, lw=1.8, label="v4 切向阻力 |F_t|")
    ax.plot(t3, [flt(r["normal_n"]) for r in tr3], color=C_V4, lw=1.3, ls="--", alpha=0.65, label="v3 法向力 N(t)")
    ax.plot(t3, [-flt(r["tangential_force_n"]) for r in tr3], color=C_V4_ACC, lw=1.2, ls="--", alpha=0.65, label="v3 切向阻力 |F_t|")
    ax.set(xlabel="时间 (ms)", ylabel="接触力 (N)", title="A. 接触法向力与切向阻力时程")
    ax.legend(fontsize=8, frameon=False, ncol=2)

    # (0,1) Relative slip speed & bending q(t)
    ax = axes[0, 1]
    l1, = ax.plot(t4, [flt(r["relative_speed_m_s"]) for r in tr4], color=C_V4, lw=2.0, label="v4 前缘相对滑速 v_rel")
    l2, = ax.plot(t3, [flt(r["relative_speed_m_s"]) for r in tr3], color=C_V3, lw=1.5, ls="--", label="v3 尖端相对滑速 v_rel")
    ax.axhline(0.0, color="0.6", lw=0.8)
    ax2 = ax.twinx()
    l3, = ax2.plot(t4, [flt(r["bend_q_m"]) * 1e3 for r in tr4], color=C_V4_ACC, lw=1.8, label="v4 弯曲模态坐标 q(t) (mm)")
    ax.set(xlabel="时间 (ms)", ylabel="相对滑速 (m/s)", title="B. 首次停滑瞬态与 Euler–Bernoulli 弯曲响应")
    ax2.set_ylabel("弯曲坐标 q (mm)", color=C_V4_ACC)
    ax.legend(handles=[l1, l2, l3], fontsize=8, frameon=False, loc="center right")

    # (1,0) Normalized M1 & M2 spatial profiles
    ax = axes[1, 0]
    x4 = np.array([flt(r["xi_m"]) * 1e3 for r in pr4])
    m1_4 = np.array([flt(r["m1_density_n"]) for r in pr4])
    m2_4 = np.array([flt(r["m2_density_j_m"]) for r in pr4])
    x3 = np.array([flt(r["xi_m"]) * 1e3 for r in pr3])
    m1_3 = np.array([flt(r["m1_density_n"]) for r in pr3])
    m2_3 = np.array([flt(r["m2_density_j_m"]) for r in pr3])
    ax.plot(x4, m1_4 / m1_4[40:160].mean(), color=C_V4, lw=2.0, label="v4 M1 (N|v|)")
    ax.plot(x4, m2_4 / m2_4[40:160].mean(), color=C_V4_ACC, lw=1.8, label="v4 M2 (不可逆耗散)")
    ax.plot(x3, m1_3 / m1_3[40:160].mean(), color=C_V4, lw=1.2, ls="--", alpha=0.65, label="v3 M1")
    ax.plot(x3, m2_3 / m2_3[40:160].mean(), color=C_V4_ACC, lw=1.2, ls=":", alpha=0.75, label="v3 M2")
    ax.set(xlabel="板面滑移坐标 ξ (mm)", ylabel="相对中段归一化强度", title="C. M1 与 M2 空间沉积剖面（v4 末段抬升 ≈ 1.28）")
    ax.legend(fontsize=8, frameon=False, ncol=2)

    # (1,1) 5-stage ablation bar chart
    ax = axes[1, 1]
    labels = ["0.纯v3\n刚杆尖端", "1.+有限半径\nR=3.5mm", "2.+归一化\n刷毛s_i", "3.+弹性弯曲\n(l_b=40μm)", "3b.v4扫描\n(l_b=90μm)", "4.v4改进夹持\n稳态周期"]
    spans = [flt(r["span_mm"]) for r in ab4]
    times = [flt(r["end_time_ms"]) for r in ab4]
    x_pos = np.arange(len(labels))
    colors = [C_V3, "#3b82f6", "#0ea5e9", C_V4, "#14b8a6", C_V4_ACC]
    bars = ax.bar(x_pos, spans, width=0.58, color=colors, edgecolor="black", linewidth=0.5)
    for b, sp, tm in zip(bars, spans, times):
        ax.text(b.get_x() + b.get_width() / 2, sp + 0.04, f"{sp:.3f}mm\n({tm:.2f}ms)", ha="center", va="bottom", fontsize=7.5)
    ax.set_xticks(x_pos)
    ax.set_xticklabels(labels, fontsize=7.6)
    ax.set_ylim(0, max(spans) * 1.26)
    ax.set(ylabel="首次跨度 / 周期点距 (mm)", title="D. v3 → v4 物理要素逐步消融瀑布对照")

    for ax in axes.flat:
        ax.grid(alpha=0.22)
        ax.spines[["right", "top"]].set_visible(False)
    save_fig(fig, "fig01_s0_benchmark_v4_vs_v3.png")


# ----------------------------------------------------------------------
# Fig 2: S1 Contact stiffness & preload control (135 cases)
# ----------------------------------------------------------------------
def fig02_s1_kn_preload(r4, r3):
    s1_4 = [r for r in r4 if r["study"] == "S1"]
    s1_3 = [r for r in r3 if r["study"] == "S1"]
    cat_map = {"first_velocity_zero": 0, "normal_force_zero": 1, "time_limit": 2, "geometric_gap_opening": 3}
    cmap = ListedColormap([C_V4, C_RED, C_AMBER, "#7c3aed"])

    fig, axes = plt.subplots(2, 2, figsize=(11.5, 7.6), layout="constrained")
    fig.suptitle("图 2　S1 法向接触刚度 k_n 与初态控制（135 算例）：v4 事件分区与首停跨度", fontsize=13, fontweight="bold")

    kns = sorted({flt(r["kn_n_m"]) for r in s1_4})
    # (0,0) fixed preload map (omega=0,3,6 x preload=1,2,4,8)
    fp4 = [r for r in s1_4 if r["case"] == "fixed_preload"]
    combos = sorted({(flt(r["preload_n"]), flt(r["initial_omega"])) for r in fp4})
    grid = np.zeros((len(combos), len(kns)), dtype=int)
    for r in fp4:
        grid[combos.index((flt(r["preload_n"]), flt(r["initial_omega"]))), kns.index(flt(r["kn_n_m"]))] = cat_map.get(r["end_reason"], 2)
    ax = axes[0, 0]
    ax.imshow(grid, origin="lower", aspect="auto", cmap=cmap, vmin=-0.5, vmax=3.5)
    ax.set_xticks(range(len(kns)))
    ax.set_xticklabels([f"{k:.0e}" if k in (1e3, 1e4, 1e5, 1e6, 1e7) else "" for k in kns], fontsize=7.5)
    ax.set_yticks(range(len(combos)))
    ax.set_yticklabels([f"N0={c[0]:g},ω={c[1]:g}" for c in combos], fontsize=7)
    ax.set(xlabel="法向刚度 k_n (N/m)", ylabel="(预载 N, 初始角速度 rad/s)", title="A. 固定预载组（108 算例）v4 终点事件")

    # (0,1) fixed penetration map
    fx4 = [r for r in s1_4 if r["case"] == "fixed_penetration"]
    omegas = sorted({flt(r["initial_omega"]) for r in fx4})
    g2 = np.zeros((len(omegas), len(kns)), dtype=int)
    for r in fx4:
        g2[omegas.index(flt(r["initial_omega"])), kns.index(flt(r["kn_n_m"]))] = cat_map.get(r["end_reason"], 2)
    ax = axes[0, 1]
    ax.imshow(g2, origin="lower", aspect="auto", cmap=cmap, vmin=-0.5, vmax=3.5)
    ax.set_xticks(range(len(kns)))
    ax.set_xticklabels([f"{k:.0e}" if k in (1e3, 1e4, 1e5, 1e6, 1e7) else "" for k in kns], fontsize=7.5)
    ax.set_yticks(range(len(omegas)))
    ax.set_yticklabels([f"$\\omega_0$={w:g} rad/s" for w in omegas], fontsize=8)
    ax.set(xlabel="法向刚度 $k_n$ (N/m)", ylabel="初始角速度扰动", title="B. 固定压入 0.2 mm 组（27 算例）v4 终点事件")
    ax.legend([Patch(color=c) for c in (C_V4, C_RED, C_AMBER, "#7c3aed")],
              ["首停", "法向力归零", "到时 (12 ms)", "几何开缝"], loc="upper right", fontsize=7.5, frameon=True)

    # (1,0) First-stop span vs kn for fixed preload (omega=0, v4 vs v3)
    ax = axes[1, 0]
    for load, col in ((1.0, "#0284c7"), (2.0, C_GREEN), (4.0, C_V4), (8.0, C_V4_ACC)):
        sub4 = sorted([r for r in fp4 if flt(r["preload_n"]) == load and flt(r["initial_omega"]) == 0.0 and r["end_reason"] == "first_velocity_zero"], key=lambda x: flt(x["kn_n_m"]))
        sub3 = sorted([r for r in s1_3 if r["case"] == "fixed_preload" and flt(r["preload_n"]) == load and flt(r["initial_omega"]) == 0.0 and r["end_reason"] == "first_velocity_zero"], key=lambda x: flt(x["kn_n_m"]))
        if sub4:
            ax.loglog([flt(x["kn_n_m"]) for x in sub4], [flt(x["span_m"]) * 1e3 for x in sub4], "o-", color=col, lw=1.8, ms=4, label=f"v4 N0={load:g}N")
        if sub3 and load in (2.0, 4.0):
            ax.loglog([flt(x["kn_n_m"]) for x in sub3], [flt(x["span_m"]) * 1e3 for x in sub3], "--", color=col, lw=1.2, alpha=0.6, label=f"v3 N0={load:g}N")
    ax.set(xlabel="法向刚度 $k_n$ (N/m)", ylabel="首次滑移跨度 (mm)", title="C. 固定预载首停跨度 ($\\omega_0$=0, 实线 v4 vs 虚线 v3)")
    ax.legend(fontsize=7.3, frameon=False, ncol=2)

    # (1,1) Fixed penetration first-stop span vs kn
    ax = axes[1, 1]
    for w, col in ((0.0, C_V4), (3.0, C_GREEN), (6.0, C_V4_ACC)):
        sub4 = sorted([r for r in fx4 if flt(r["initial_omega"]) == w and r["end_reason"] == "first_velocity_zero"], key=lambda x: flt(x["kn_n_m"]))
        sub3 = sorted([r for r in s1_3 if r["case"] == "fixed_penetration" and flt(r["initial_omega"]) == w and r["end_reason"] == "first_velocity_zero"], key=lambda x: flt(x["kn_n_m"]))
        if sub4:
            ax.loglog([flt(x["kn_n_m"]) for x in sub4], [flt(x["span_m"]) * 1e3 for x in sub4], "o-", color=col, lw=1.8, ms=4, label=f"v4 $\\omega_0$={w:g}")
        if sub3 and w == 0.0:
            ax.loglog([flt(x["kn_n_m"]) for x in sub3], [flt(x["span_m"]) * 1e3 for x in sub3], "--", color=C_V3, lw=1.4, label="v3 $\\omega_0$=0")
    ax.set(xlabel="法向刚度 k_n (N/m)", ylabel="首次滑移跨度 (mm)", title="D. 固定压入 0.2 mm 首停跨度 vs k_n")
    ax.legend(fontsize=7.8, frameon=False)

    for ax in (axes[1, 0], axes[1, 1]):
        ax.grid(alpha=0.22, which="both")
        ax.spines[["right", "top"]].set_visible(False)
    save_fig(fig, "fig02_s1_kn_preload_v4.png")


# ----------------------------------------------------------------------
# Fig 3: S2 tanh regularization (36 cases)
# ----------------------------------------------------------------------
def fig03_s2_tanh(r4, r3):
    s2_4 = [r for r in r4 if r["study"] == "S2"]
    s2_3 = [r for r in r3 if r["study"] == "S2"]
    kns = sorted({flt(r["kn_n_m"]) for r in s2_4})
    cols = ["#0284c7", C_GREEN, C_V4, C_V4_ACC]

    fig, axes = plt.subplots(2, 2, figsize=(11.2, 7.2), layout="constrained")
    fig.suptitle("图 3　S2 tanh 低速正则化扫描（36 算例）：v4 弯曲柔度下的持续滑移与卸载转变", fontsize=13, fontweight="bold")
    for kn, col in zip(kns, cols):
        sub4 = sorted([r for r in s2_4 if flt(r["kn_n_m"]) == kn], key=lambda x: flt(x["tanh_speed_m_s"]))
        eps = [flt(r["tanh_speed_m_s"]) for r in sub4]
        axes[0, 0].semilogx(eps, [flt(r["end_time_s"]) * 1e3 for r in sub4], "o-", color=col, lw=1.7, ms=4, label=f"k_n={kn:.0f}")
        axes[0, 1].semilogx(eps, [flt(r["span_m"]) * 1e3 for r in sub4], "o-", color=col, lw=1.7, ms=4)
        axes[1, 0].semilogx(eps, [flt(r["relative_speed_final_m_s"]) for r in sub4], "o-", color=col, lw=1.7, ms=4)
        axes[1, 1].semilogx(eps, [flt(r["normal_end_n"]) for r in sub4], "o-", color=col, lw=1.7, ms=4)
        if abs(kn - 2e4) < 1.0:
            sub3 = sorted([r for r in s2_3 if flt(r["kn_n_m"]) == kn], key=lambda x: flt(x["tanh_speed_m_s"]))
            eps3 = [flt(r["tanh_speed_m_s"]) for r in sub3]
            axes[0, 0].semilogx(eps3, [flt(r["end_time_s"]) * 1e3 for r in sub3], "--", color=C_V3, lw=1.4, label="v3 (k_n=2e4)")
            axes[0, 1].semilogx(eps3, [flt(r["span_m"]) * 1e3 for r in sub3], "--", color=C_V3, lw=1.4)
            axes[1, 0].semilogx(eps3, [flt(r["relative_speed_final_m_s"]) for r in sub3], "--", color=C_V3, lw=1.4)
            axes[1, 1].semilogx(eps3, [flt(r["normal_end_n"]) for r in sub3], "--", color=C_V3, lw=1.4)

    axes[0, 0].set(xlabel="正则化速度 ε (m/s)", ylabel="终止时间 (ms)", title="A. 终止时间（12 ms 平台 vs 卸载提前截断）")
    axes[0, 1].set(xlabel="正则化速度 ε (m/s)", ylabel="覆盖宽度 (mm)", title="B. 覆盖滑移跨度（无一例出现首停）")
    axes[1, 0].set(xlabel="正则化速度 ε (m/s)", ylabel="末端相对滑速 (m/s)", title="C. 末端相对滑速（始终维持正滑移）")
    axes[1, 1].set(xlabel="正则化速度 ε (m/s)", ylabel="末端法向力 (N)", title="D. 末端法向力（高 ε 时法向卸载归零）")
    axes[0, 0].legend(fontsize=8, frameon=False, ncol=2)
    for ax in axes.flat:
        ax.grid(alpha=0.22, which="both")
        ax.spines[["right", "top"]].set_visible(False)
    save_fig(fig, "fig03_s2_tanh_regularization_v4.png")


# ----------------------------------------------------------------------
# Fig 4: S3 LuGre bristle stiffness & damping comparison (7 cases)
# ----------------------------------------------------------------------
def fig04_s3_constitutive():
    sys.path.insert(0, str(CODE_DIR))
    from v4_model import V4Model, V4Parameters, integrate_v4

    configs = [
        ("tanh (ε=0.02)", dict(tanh_speed_m_s=0.02, mu_k=0.35), C_V3, "--"),
        ("σ0=1e5, σ1=0", dict(sigma0_n_m=1e5, sigma1_ns_m=0, sigma2_ns_m=5, mu_k=0.35, mu_s=0.35 * 1.15), "#0284c7", "-"),
        ("σ0=1e5, σ1=30", dict(sigma0_n_m=1e5, sigma1_ns_m=30, sigma2_ns_m=5, mu_k=0.35, mu_s=0.35 * 1.15), C_GREEN, "-"),
        ("σ0=1e5, σ1=100", dict(sigma0_n_m=1e5, sigma1_ns_m=100, sigma2_ns_m=5, mu_k=0.35, mu_s=0.35 * 1.15), C_V4_ACC, "-"),
        ("σ0=3e5, σ1=0", dict(sigma0_n_m=3e5, sigma1_ns_m=0, sigma2_ns_m=5, mu_k=0.35, mu_s=0.35 * 1.15), "#7c3aed", "-."),
        ("σ0=3e5, σ1=30", dict(sigma0_n_m=3e5, sigma1_ns_m=30, sigma2_ns_m=5, mu_k=0.35, mu_s=0.35 * 1.15), C_AMBER, "-."),
        ("σ0=3e5, σ1=100", dict(sigma0_n_m=3e5, sigma1_ns_m=100, sigma2_ns_m=5, mu_k=0.35, mu_s=0.35 * 1.15), C_RED, "-."),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(12.2, 4.1), layout="constrained")
    fig.suptitle("图 4　S3 LuGre 刷毛刚度 $\\sigma_0$ 与阻尼 $\\sigma_1$ 对比（7 算例）：v4 法向力、相对滑速与弯曲模态", fontsize=12.5, fontweight="bold")
    for label, ch, col, ls in configs:
        m = V4Model(V4Parameters(**ch))
        sol, end, _ = integrate_v4(m, max_step=10e-6, rtol=1e-9, horizon=0.012)
        t = np.linspace(0.0, sol.t[-1], 1001)
        st = sol.sol(t)
        obs = m.sample_all(t, st)
        axes[0].plot(t * 1e3, obs["normal_tot"], color=col, ls=ls, lw=1.7, label=label)
        axes[1].plot(t * 1e3, obs["lead_v_slip"], color=col, ls=ls, lw=1.7)
        axes[2].plot(t * 1e3, st[3] * 1e3, color=col, ls=ls, lw=1.7)
    axes[0].set(xlabel="时间 (ms)", ylabel="法向力 N(t) (N)", title="A. 法向力历程")
    axes[1].set(xlabel="时间 (ms)", ylabel="相对滑速 v_rel (m/s)", title="B. 相对滑速（LuGre 均触发首停）")
    axes[2].set(xlabel="时间 (ms)", ylabel="弯曲模态 q (mm)", title="C. 粉笔弯曲响应 q(t)")
    axes[0].legend(fontsize=7.2, frameon=False)
    for ax in axes:
        ax.grid(alpha=0.22)
        ax.spines[["right", "top"]].set_visible(False)
    save_fig(fig, "fig04_s3_constitutive_damping_v4.png")


# ----------------------------------------------------------------------
# Fig 5: S4 structural & speed comparison + M1/M2 spatial density
# ----------------------------------------------------------------------
def fig05_s4_structure_speed(r4, r3):
    from v4_model import V4Model, V4Parameters, integrate_v4
    p4 = load_csv(V4_DIR / "full_batch" / "profiles.csv")

    fig, axes = plt.subplots(2, 2, figsize=(11.2, 7.2), layout="constrained")
    fig.suptitle("图 5　S4 结构柔度与板速对照（A 名义 / B 改两向刚度 / C 板速 0.1 m/s）：v4 时域与空间剖面", fontsize=12.5, fontweight="bold")

    configs = [("A", "A 名义 (0.5 m/s)", {}, C_V4), ("B", "B 改刚度 (kx=1000,ky=1e5)", dict(kx_n_m=1000, ky_n_m=1e5), C_GREEN), ("C", "C 低板速 (0.1 m/s)", dict(board_speed_m_s=0.1), C_V4_ACC)]
    for key, label, ch, col in configs:
        m = V4Model(V4Parameters(**ch))
        sol, _, _ = integrate_v4(m, max_step=10e-6, rtol=1e-9)
        t = np.linspace(0.0, sol.t[-1], 801)
        obs = m.sample_all(t, sol.sol(t))
        axes[0, 0].plot(t * 1e3, obs["normal_tot"], color=col, lw=1.9, label=label)
        axes[0, 1].plot(t * 1e3, obs["lead_v_slip"], color=col, lw=1.9, label=label)

        sub = [r for r in p4 if r["study"] == "S4" and r["case"] == key]
        xi = np.array([flt(r["xi_m"]) * 1e3 for r in sub])
        m1 = np.array([flt(r["m1_density_n"]) for r in sub])
        m2 = np.array([flt(r["m2_density_j_m"]) for r in sub])
        axes[1, 0].plot(xi, m1, color=col, lw=1.9, label=label)
        axes[1, 1].plot(xi, m2, color=col, lw=1.9, label=label)

    axes[0, 0].set(xlabel="时间 (ms)", ylabel="法向力 N(t) (N)", title="A. 法向载荷时域演化")
    axes[0, 1].set(xlabel="时间 (ms)", ylabel="相对滑速 v_rel (m/s)", title="B. 相对滑速（C 工况首停急剧缩短）")
    axes[1, 0].set(xlabel="板面坐标 ξ (mm)", ylabel="M1 空间密度 (N)", title="C. M1 (N|v| dt/dξ) 空间分布")
    axes[1, 1].set(xlabel="板面坐标 ξ (mm)", ylabel="M2 空间密度 (J/m)", title="D. M2 不可逆耗散空间分布")
    axes[0, 0].legend(fontsize=8, frameon=False)
    axes[1, 0].legend(fontsize=8, frameon=False)
    for ax in axes.flat:
        ax.grid(alpha=0.22)
        ax.spines[["right", "top"]].set_visible(False)
    save_fig(fig, "fig05_s4_structure_speed_v4.png")


# ----------------------------------------------------------------------
# Fig 6: S4v1 245-case geometry-friction-stiffness grid in v4
# ----------------------------------------------------------------------
def fig06_s4v1_grid(r4):
    s4v1 = [r for r in r4 if r["study"] == "S4v1"]
    kns = sorted({flt(r["kn_n_m"]) for r in s4v1})
    mus = sorted({flt(r["mu_k"]) for r in s4v1})
    angs = sorted({flt(r["angle_deg"]) for r in s4v1})
    cat = {"infeasible_preload": 0, "first_velocity_zero": 1, "time_limit": 2, "normal_force_zero": 3}
    cmap = ListedColormap(["#d5d9db", C_V4, "#e1ab59", C_RED])

    fig, axes = plt.subplots(1, 5, figsize=(13.8, 3.9), layout="constrained", sharey=True)
    fig.suptitle("图 6　S4v1 旧 1-DOF 几何网格映射到 v4（245 算例）：五档 k_n 下的有限半径预载可行区与首停跨度 (mm)", fontsize=12, fontweight="bold")
    for ax, kn in zip(axes, kns):
        sub = [r for r in s4v1 if flt(r["kn_n_m"]) == kn]
        z = np.zeros((len(angs), len(mus)), dtype=int)
        for r in sub:
            ia = angs.index(flt(r["angle_deg"]))
            im = mus.index(flt(r["mu_k"]))
            z[ia, im] = cat.get(r["end_reason"], 2)
            if r["end_reason"] == "first_velocity_zero":
                ax.text(im, ia, f"{flt(r['span_m'])*1e3:.2f}", ha="center", va="center", color="white", fontsize=6.0)
        ax.imshow(z, origin="lower", aspect="auto", cmap=cmap, vmin=-0.5, vmax=3.5)
        ax.set_xticks(range(len(mus)))
        ax.set_xticklabels([f"{m:.2f}" for m in mus], rotation=40, fontsize=6.8)
        ax.set(xlabel="动摩擦 μ_k", title=f"k_n = {kn:.0e}")
    axes[0].set_yticks(range(len(angs)))
    axes[0].set_yticklabels([f"{a:.1f}°" for a in angs], fontsize=7.5)
    axes[0].set_ylabel("初始倾角 $\\theta_0$ (deg)")
    fig.legend([Patch(color=c) for c in ("#d5d9db", C_V4, "#e1ab59", C_RED)],
               ["预载不可行", "首停 (格内数字=跨度 mm)", "到时 (12 ms)", "法向力归零"], loc="outside lower center", ncol=4, frameon=False, fontsize=8.5)
    save_fig(fig, "fig06_s4v1_geometry_grid_v4.png")


# ----------------------------------------------------------------------
# Fig 7: S5 Physical parameter sensitivity + Young's modulus E + solver convergence
# ----------------------------------------------------------------------
def fig07_s5_sensitivity(r4, r3):
    s5_4 = [r for r in r4 if r["study"] == "S5"]
    s5_3 = [r for r in r3 if r["study"] == "S5"]
    s5_e = load_csv(V4_DIR / "full_batch" / "s5_young_sweep.csv")

    fig, axes = plt.subplots(2, 3, figsize=(12.2, 7.0), layout="constrained")
    fig.suptitle("图 7　S5 物理参数敏感性（含 v4 杨氏模量 E）与数值积分收敛性检验", fontsize=13, fontweight="bold")

    # 1. kn
    sub4 = sorted([r for r in s5_4 if r["case"] == "kn_n_m"], key=lambda x: flt(x["kn_n_m"]))
    sub3 = sorted([r for r in s5_3 if r["case"] == "kn_n_m"], key=lambda x: flt(x["kn_n_m"]))
    axes[0, 0].semilogx([flt(r["kn_n_m"]) for r in sub4], [flt(r["span_m"]) * 1e3 for r in sub4], "o-", color=C_V4, lw=1.9, label="v4")
    axes[0, 0].semilogx([flt(r["kn_n_m"]) for r in sub3], [flt(r["span_m"]) * 1e3 for r in sub3], "--", color=C_V3, lw=1.5, label="v3")
    axes[0, 0].set(xlabel="k_n (N/m)", ylabel="首次跨度 (mm)", title="A. 法向接触刚度 k_n")
    axes[0, 0].legend(fontsize=8, frameon=False)

    # 2. sigma0
    sub4 = sorted([r for r in s5_4 if r["case"] == "sigma0_n_m"], key=lambda x: flt(x["sigma0_n_m"]))
    sub3 = sorted([r for r in s5_3 if r["case"] == "sigma0_n_m"], key=lambda x: flt(x["sigma0_n_m"]))
    axes[0, 1].semilogx([flt(r["sigma0_n_m"]) for r in sub4], [flt(r["span_m"]) * 1e3 for r in sub4], "o-", color=C_V4_ACC, lw=1.9, label="v4")
    axes[0, 1].semilogx([flt(r["sigma0_n_m"]) for r in sub3], [flt(r["span_m"]) * 1e3 for r in sub3], "--", color=C_V3, lw=1.5, label="v3")
    axes[0, 1].set(xlabel="等效 $\\sigma_0$ (N/m, $l_b=4/\\sigma_0$)", ylabel="首次跨度 (mm)", title="B. 刷毛刚度/特征尺度")
    axes[0, 1].legend(fontsize=8, frameon=False)

    # 3. Young's modulus E (new in v4)
    es = [flt(r["young_pa"]) * 1e-9 for r in s5_e if r["case"] != "E_inf_rigid_beam"]
    sp_e = [flt(r["span_m"]) * 1e3 for r in s5_e if r["case"] != "E_inf_rigid_beam"]
    sp_rig = [flt(r["span_m"]) * 1e3 for r in s5_e if r["case"] == "E_inf_rigid_beam"][0]
    axes[0, 2].semilogx(es, sp_e, "o-", color=C_GREEN, lw=1.9, label="v4 柔性梁")
    axes[0, 2].axhline(sp_rig, color=C_V3, ls="--", lw=1.4, label=f"刚性梁极限 ({sp_rig:.4f} mm)")
    axes[0, 2].set(xlabel="粉笔杨氏模量 E (GPa)", ylabel="首次跨度 (mm)", title="C. v4 新增：杨氏模量 E 敏感性")
    axes[0, 2].legend(fontsize=8, frameon=False)

    # 4. cn
    sub4 = sorted([r for r in s5_4 if r["case"] == "cn_ns_m"], key=lambda x: flt(x["cn_ns_m"]))
    axes[1, 0].semilogx([flt(r["cn_ns_m"]) for r in sub4], [flt(r["span_m"]) * 1e3 for r in sub4], "o-", color=C_V4, lw=1.9)
    axes[1, 0].set(xlabel="法向阻尼 c_n (N·s/m)", ylabel="首次跨度 (mm)", title="D. 法向接触阻尼 c_n")

    # 5. rtol convergence (nm relative to tightest)
    s0_tight = [r for r in r4 if r["study"] == "S0" and r["case"] == "tight"][0]
    ref_span = flt(s0_tight["span_m"])
    sub4 = sorted([r for r in s5_4 if r["case"] == "rtol"], key=lambda x: flt(x["rtol"]))
    axes[1, 1].semilogx([flt(r["rtol"]) for r in sub4], [(flt(r["span_m"]) - ref_span) * 1e9 for r in sub4], "s-", color=C_BLUE, lw=1.8)
    axes[1, 1].axhline(0, color="0.5", lw=0.8)
    axes[1, 1].set(xlabel="相对容差 rtol", ylabel="相对最密基准跨度差 (nm)", title="E. 积分容差收敛 (纳米级)")

    # 6. max_step convergence (nm)
    sub4 = sorted([r for r in s5_4 if r["case"] == "max_step"], key=lambda x: flt(x["max_step"]))
    axes[1, 2].plot([flt(r["max_step"]) * 1e6 for r in sub4], [(flt(r["span_m"]) - ref_span) * 1e9 for r in sub4], "s-", color=C_BLUE, lw=1.8)
    axes[1, 2].axhline(0, color="0.5", lw=0.8)
    axes[1, 2].set(xlabel="最大步长 max_step (μs)", ylabel="相对最密基准跨度差 (nm)", title="F. 步长收敛 (远小于物理参数影响)")

    for ax in axes.flat:
        ax.grid(alpha=0.22)
        ax.spines[["right", "top"]].set_visible(False)
    save_fig(fig, "fig07_s5_sensitivity_convergence_v4.png")


# ----------------------------------------------------------------------
# Fig 8: S5b Penalty to Rigid-Surface (LCP) Convergence (21 cases)
# ----------------------------------------------------------------------
def fig08_s5b_rigid_limit(r4, r3):
    s5b_4 = [r for r in r4 if r["study"] == "S5b"]
    s5b_3 = [r for r in r3 if r["study"] == "S5b"]

    fig, axes = plt.subplots(2, 2, figsize=(11.2, 7.0), layout="constrained")
    fig.suptitle("图 8　S5b 罚接触向刚性面约束极限收敛对照（21 算例）：v4 柔性梁保留弯曲弹性", fontsize=12.5, fontweight="bold")

    pen4 = sorted([r for r in s5b_4 if r["case"] == "penalty" and flt(r["rtol"]) == 1e-10], key=lambda x: flt(x["kn_n_m"]))
    pen3 = sorted([r for r in s5b_3 if r["case"] == "penalty" and flt(r["rtol"]) == 1e-10], key=lambda x: flt(x["kn_n_m"]))
    rig4 = [r for r in s5b_4 if r["case"] == "rigid" and flt(r["rtol"]) == 1e-10][0]
    rig3 = [r for r in s5b_3 if r["case"] == "rigid" and flt(r["rtol"]) == 1e-10][0]

    kns4 = [flt(r["kn_n_m"]) for r in pen4]
    kns3 = [flt(r["kn_n_m"]) for r in pen3]
    axes[0, 0].semilogx(kns4, [flt(r["span_m"]) * 1e3 for r in pen4], "o-", color=C_V4, lw=1.9, label="v4 罚接触")
    axes[0, 0].axhline(flt(rig4["span_m"]) * 1e3, color=C_V4, ls=":", lw=1.6, label=f"v4 刚性面极限 ({flt(rig4['span_m'])*1e3:.4f} mm)")
    axes[0, 0].semilogx(kns3, [flt(r["span_m"]) * 1e3 for r in pen3], "s--", color=C_V3, lw=1.3, label="v3 罚接触")
    axes[0, 0].axhline(flt(rig3["span_m"]) * 1e3, color=C_V3, ls="-.", lw=1.2, label=f"v3 刚性极限 ({flt(rig3['span_m'])*1e3:.4f} mm)")
    axes[0, 0].set(xlabel="法向刚度 k_n (N/m)", ylabel="首次滑移跨度 (mm)", title="A. 首停跨度收敛至刚性面极限")
    axes[0, 0].legend(fontsize=7.3, frameon=False)

    axes[0, 1].semilogx(kns4, [flt(r["end_time_s"]) * 1e3 for r in pen4], "o-", color=C_V4_ACC, lw=1.9, label="v4 首停时间")
    axes[0, 1].axhline(flt(rig4["end_time_s"]) * 1e3, color=C_V4_ACC, ls=":", lw=1.6, label=f"v4 刚性时间 ({flt(rig4['end_time_s'])*1e3:.4f} ms)")
    axes[0, 1].semilogx(kns3, [flt(r["end_time_s"]) * 1e3 for r in pen3], "s--", color=C_V3, lw=1.3, label="v3 首停时间")
    axes[0, 1].set(xlabel="法向刚度 k_n (N/m)", ylabel="首停时间 (ms)", title="B. 首停时刻收敛对比")
    axes[0, 1].legend(fontsize=7.5, frameon=False)

    d4 = sorted([r for r in s5b_4 if r["case"] == "damping"], key=lambda x: flt(x["cn_ns_m"]))
    axes[1, 0].semilogx([flt(r["cn_ns_m"]) for r in d4], [flt(r["normal_end_n"]) for r in d4], "o-", color=C_V4, lw=1.9, label="v4 k_n=2e6")
    axes[1, 0].axhline(flt(rig4["normal_end_n"]), color=C_V4_ACC, ls=":", lw=1.5, label="v4 刚性面末端法向力")
    axes[1, 0].set(xlabel="接触阻尼 c_n (N·s/m)", ylabel="末端法向力 (N)", title="C. 高刚度下法向阻尼影响极微")
    axes[1, 0].legend(fontsize=7.8, frameon=False)

    ky_p4 = sorted([r for r in s5b_4 if r["case"] == "vertical_stiffness" and r["rigid"] == "False"], key=lambda x: flt(x["ky_n_m"]))
    ky_r4 = sorted([r for r in s5b_4 if r["case"] == "vertical_stiffness" and r["rigid"] == "True"], key=lambda x: flt(x["ky_n_m"]))
    axes[1, 1].semilogx([flt(r["ky_n_m"]) for r in ky_p4], [flt(r["span_m"]) * 1e3 for r in ky_p4], "o-", color=C_V4, lw=1.8, label="v4 k_n=2e6 罚接触")
    axes[1, 1].semilogx([flt(r["ky_n_m"]) for r in ky_r4], [flt(r["span_m"]) * 1e3 for r in ky_r4], "s--", color=C_V4_ACC, lw=1.6, label="v4 刚性面约束")
    axes[1, 1].set(xlabel="竖向支承刚度 k_y (N/m)", ylabel="首次跨度 (mm)", title="D. 竖向支承刚度扫描下罚与刚性面高度贴合")
    axes[1, 1].legend(fontsize=7.8, frameon=False)

    for ax in axes.flat:
        ax.grid(alpha=0.22)
        ax.spines[["right", "top"]].set_visible(False)
    save_fig(fig, "fig08_s5b_rigid_surface_limit_v4.png")


# ----------------------------------------------------------------------
# Fig 9: S6 Structural parameters & speed (19 cases, v4 vs v3)
# ----------------------------------------------------------------------
def fig09_s6_params(r4, r3):
    s6_4 = [r for r in r4 if r["study"] == "S6"]
    s6_3 = [r for r in r3 if r["study"] == "S6"]

    fig, axes = plt.subplots(1, 3, figsize=(12.2, 4.0), layout="constrained")
    fig.suptitle("图 9　S6 装置结构参数与驱动速度单因素扫描（19 算例）：v4 vs v3", fontsize=12.5, fontweight="bold")

    # (0) kx x ky plane
    sp4 = [r for r in s6_4 if r["case"] == "spring_plane"]
    kxs = sorted({flt(r["kx_n_m"]) for r in sp4})
    kys = sorted({flt(r["ky_n_m"]) for r in sp4})
    grid = np.zeros((len(kys), len(kxs)))
    for r in sp4:
        grid[kys.index(flt(r["ky_n_m"])), kxs.index(flt(r["kx_n_m"]))] = flt(r["span_m"]) * 1e3
    im = axes[0].imshow(grid, origin="lower", aspect="auto", cmap="YlGnBu")
    for iy in range(len(kys)):
        for ix in range(len(kxs)):
            axes[0].text(ix, iy, f"{grid[iy, ix]:.3f}", ha="center", va="center", color="white" if grid[iy, ix] > grid.mean() else "black", fontsize=8)
    axes[0].set_xticks(range(len(kxs)))
    axes[0].set_xticklabels([f"{k:g}" for k in kxs])
    axes[0].set_yticks(range(len(kys)))
    axes[0].set_yticklabels([f"{k:.0e}" for k in kys])
    axes[0].set(xlabel="水平刚度 k_x (N/m)", ylabel="竖向刚度 k_y (N/m)", title="A. v4 刚度平面首次跨度 (mm)")

    # (1) b/L support arm ratio
    a4 = sorted([r for r in s6_4 if r["case"] == "support_arm"], key=lambda x: flt(x["support_arm_ratio"]))
    a3 = sorted([r for r in s6_3 if r["case"] == "support_arm"], key=lambda x: flt(x["support_arm_ratio"]))
    axes[1].plot([flt(r["support_arm_ratio"]) for r in a4], [flt(r["span_m"]) * 1e3 for r in a4], "o-", color=C_V4, lw=2.0, label="v4")
    axes[1].plot([flt(r["support_arm_ratio"]) for r in a3], [flt(r["span_m"]) * 1e3 for r in a3], "s--", color=C_V3, lw=1.5, label="v3")
    axes[1].set(xlabel="支承偏心比 b/L", ylabel="首次跨度 (mm)", title="B. 支承点偏心比 b/L（0=质心, 0.5=尾端）")
    axes[1].legend(fontsize=8, frameon=False)

    # (2) board speed U
    u4 = sorted([r for r in s6_4 if r["case"] == "board_speed"], key=lambda x: flt(x["board_speed_m_s"]))
    u3 = sorted([r for r in s6_3 if r["case"] == "board_speed"], key=lambda x: flt(x["board_speed_m_s"]))
    axes[2].loglog([flt(r["board_speed_m_s"]) for r in u4], [flt(r["span_m"]) * 1e3 for r in u4], "o-", color=C_V4_ACC, lw=2.0, label="v4")
    axes[2].loglog([flt(r["board_speed_m_s"]) for r in u3], [flt(r["span_m"]) * 1e3 for r in u3], "s--", color=C_V3, lw=1.5, label="v3")
    axes[2].set(xlabel="黑板驱动速度 U (m/s)", ylabel="首次跨度 (mm)", title="C. 板速 U 的超线性主导效应")
    axes[2].legend(fontsize=8, frameon=False)

    for ax in axes[1:]:
        ax.grid(alpha=0.22)
        ax.spines[["right", "top"]].set_visible(False)
    save_fig(fig, "fig09_s6_apparatus_params_v4.png")


# ----------------------------------------------------------------------
# Fig 10: S6b Angle-Friction Main Grid (400 cases)
# ----------------------------------------------------------------------
def fig10_s6b_angle_friction(r4):
    categories = {
        "infeasible_preload": "#d5d9db",
        "first_velocity_zero": "#25786f",
        "time_limit": "#e1ab59",
        "normal_force_zero": "#b14848",
        "geometric_gap_opening": "#74428a",
    }
    codes = list(categories)
    fig, axes = plt.subplots(2, 2, figsize=(10.2, 6.8), layout="constrained")
    fig.suptitle("图 10　S6b 角度—静摩擦系数主网格相图（v4 重算 400 算例）：有限半径 R=3.5 mm 扩大预载可行域", fontsize=12, fontweight="bold")
    titles = {"soft": "Soft ($k_n=2\\times 10^4$ N/m)", "medium": "Medium ($k_n=2\\times 10^5$ N/m)", "stiff": "Stiff ($k_n=2\\times 10^6$ N/m)", "rigid": "Rigid Surface ($k_n\\to\\infty$, E=3 GPa)"}
    for (name, _), ax in zip(CONTACTS, axes.flat):
        outcome = {(flt(r["angle_deg"]), flt(r["mu_s"])): r["end_reason"]
                   for r in r4 if r["study"] == "S6b" and r["case"] == name}
        z = [[codes.index(outcome[(ang, mu)]) for mu in FRICTION] for ang in ANGLES]
        ax.imshow(z, aspect="auto", origin="lower", interpolation="nearest", cmap=ListedColormap(list(categories.values())), vmin=-0.5, vmax=len(codes) - 0.5)
        ax.set(title=titles[name], xlabel="静摩擦系数 $\\mu_s$", ylabel="初始倾角 $\\theta_0$ (deg)",
               xticks=range(len(FRICTION)), xticklabels=[f"{x:g}" for x in FRICTION],
               yticks=range(0, len(ANGLES), 2), yticklabels=ANGLES[::2])
        ax.tick_params(axis="x", labelsize=7.5)
    labels = ["预载不可行 (灰)", "首次停滑 (青)", "到达时限 (黄)", "法向力归零 (红)", "几何开缝 (紫)"]
    fig.legend([Patch(color=c) for c in categories.values()], labels, loc="outside lower center", ncol=5, frameon=False, fontsize=8.5)
    save_fig(fig, "fig10_s6b_angle_friction_v4.png")


# ----------------------------------------------------------------------
# Fig 11: S6b Supplementary Slices + v4 Compliant-Grip Periodic-Dash Window
# ----------------------------------------------------------------------
def fig11_s6b_slices_and_v4_window(r4):
    s6b = [r for r in r4 if r["study"] == "S6b"]
    comp_rows = load_csv(V4_DIR / "experiment_deductions" / "s6b_v4_compliant_window.csv")
    cat = {"infeasible_preload": 0, "first_velocity_zero": 1, "time_limit": 2, "normal_force_zero": 3}
    cmap = ListedColormap(["#d5d9db", "#25786f", "#e1ab59", "#b14848"])

    fig, axes = plt.subplots(2, 2, figsize=(11.4, 7.2), layout="constrained")
    fig.suptitle("图 11　S6b 补充参数切片（v4 128 算例）与 v4 柔度夹持周期虚线相图（100 算例）", fontsize=12.5, fontweight="bold")

    # A: speed_friction slice
    sf = [r for r in s6b if r["case"] == "speed_friction"]
    us = sorted({flt(r["board_speed_m_s"]) for r in sf})
    mus = sorted({flt(r["mu_s"]) for r in sf})
    g1 = [[cat.get(next(r["end_reason"] for r in sf if flt(r["board_speed_m_s"]) == u and flt(r["mu_s"]) == m), 2) for m in mus] for u in us]
    axes[0, 0].imshow(g1, aspect="auto", origin="lower", cmap=cmap, vmin=-0.5, vmax=3.5)
    axes[0, 0].set_xticks(range(0, len(mus), 2))
    axes[0, 0].set_xticklabels([f"{mus[i]:g}" for i in range(0, len(mus), 2)], fontsize=7.5)
    axes[0, 0].set_yticks(range(len(us)))
    axes[0, 0].set_yticklabels([f"{u:g} m/s" for u in us])
    axes[0, 0].set(xlabel="静摩擦 $\\mu_s$ ($\\theta_0$=20°)", ylabel="板速 U", title="A. 板速—静摩擦边界（R=3.5mm 降可行域门槛至 ~0.35）")

    # B: ratio slice at theta=20
    rf = [r for r in s6b if r["case"].endswith("_ratio") and flt(r["angle_deg"]) == 20.0]
    cnames = ["soft_ratio", "medium_ratio", "stiff_ratio", "rigid_ratio"]
    ratios = sorted({round(flt(r["mu_s"]) / flt(r["mu_k"]), 2) for r in rf})
    g2 = [[cat.get(next(r["end_reason"] for r in rf if r["case"] == cn and round(flt(r["mu_s"]) / flt(r["mu_k"]), 2) == ra), 2) for ra in ratios] for cn in cnames]
    axes[0, 1].imshow(g2, aspect="auto", origin="lower", cmap=cmap, vmin=-0.5, vmax=3.5)
    axes[0, 1].set_xticks(range(len(ratios)))
    axes[0, 1].set_xticklabels([f"{ra:g}" for ra in ratios])
    axes[0, 1].set_yticks(range(len(cnames)))
    axes[0, 1].set_yticklabels(["Soft", "Medium", "Stiff", "Rigid"])
    axes[0, 1].set(xlabel="静动摩擦比 $\\mu_s/\\mu_k$ ($\\theta_0$=20°, $\\mu_s$=0.62)", ylabel="接触口径", title="B. 静动比对停滑/到时转变的影响")

    # C: damping slice (angle x cn at mu_s=0.62)
    df = [r for r in s6b if r["case"] == "damping" and abs(flt(r["mu_s"]) - 0.62) < 1e-6]
    angs_d = sorted({flt(r["angle_deg"]) for r in df})
    cns_d = sorted({flt(r["cn_ns_m"]) for r in df})
    g3 = [[cat.get(next(r["end_reason"] for r in df if flt(r["angle_deg"]) == a and flt(r["cn_ns_m"]) == c), 2) for c in cns_d] for a in angs_d]
    axes[1, 0].imshow(g3, aspect="auto", origin="lower", cmap=cmap, vmin=-0.5, vmax=3.5)
    axes[1, 0].set_xticks(range(len(cns_d)))
    axes[1, 0].set_xticklabels([f"{c:g}" for c in cns_d])
    axes[1, 0].set_yticks(range(len(angs_d)))
    axes[1, 0].set_yticklabels([f"{a:g}°" for a in angs_d])
    axes[1, 0].set(xlabel="法向阻尼 $c_n$ (N·s/m, $k_n=2\\times 10^6$)", ylabel="初始倾角 $\\theta_0$", title="C. 法向阻尼跨两量级对事件图极弱")

    # D: v4 compliant-grip 10x10 periodic dash phase map
    c_angs = sorted({flt(r["angle_deg"]) for r in comp_rows})
    c_mus = sorted({flt(r["mu_s"]) for r in comp_rows})
    ccat = {"steady_contact": 0, "periodic_dash": 1, "irregular_bounce": 2, "diverged": 3}
    ccmap = ListedColormap(["#d5d9db", C_GREEN, C_AMBER, C_RED])
    g4 = np.zeros((len(c_angs), len(c_mus)), dtype=int)
    ax = axes[1, 1]
    for r in comp_rows:
        ia = c_angs.index(flt(r["angle_deg"]))
        im = c_mus.index(flt(r["mu_s"]))
        g4[ia, im] = ccat[r["status"]]
        if r["status"] == "periodic_dash":
            ax.text(im, ia, f"{flt(r['pitch_mm']):.2f}", ha="center", va="center", color="white", fontsize=6.5)
    ax.imshow(g4, aspect="auto", origin="lower", cmap=ccmap, vmin=-0.5, vmax=3.5)
    ax.set_xticks(range(len(c_mus)))
    ax.set_xticklabels([f"{m:.2f}" for m in c_mus], rotation=35, fontsize=7)
    ax.set_yticks(range(len(c_angs)))
    ax.set_yticklabels([f"{a:g}°" for a in c_angs], fontsize=7.5)
    ax.set(xlabel="静摩擦 $\\mu_s$ (U=0.50 m/s, $N_0$=0.45 N)", ylabel="倾角 $\\theta_0$ (deg)", title="D. v4 改进柔度夹持 ($k_y=6000, k_\\theta=0.18$) 周期虚线岛 (mm)")
    ax.legend([Patch(color=c) for c in ("#d5d9db", C_GREEN, C_AMBER, C_RED)],
              ["贴板稳滑", "周期虚线", "不规则弹跳", "失稳发散"], loc="upper left", fontsize=7.2, frameon=True)

    save_fig(fig, "fig11_s6b_slices_and_v4_window.png")


# ----------------------------------------------------------------------
# Fig 12: S7 Constitutive Comparison & M1/M2 Tail Trends (3 cases)
# ----------------------------------------------------------------------
def fig12_s7_constitutive():
    from v4_model import V4Model, V4Parameters, integrate_v4
    p4 = load_csv(V4_DIR / "full_batch" / "profiles.csv")

    fig, axes = plt.subplots(2, 2, figsize=(11.0, 6.8), layout="constrained")
    fig.suptitle("图 12　S7 三种切向摩擦本构的 v4 力学轨迹与归一化 M1/M2 空间剖面", fontsize=12.5, fontweight="bold")
    confs = [("dry", "干 LuGre ($\\sigma_1=\\sigma_2=0$)", {}, C_V4, "-"),
             ("viscous", "含阻尼 LuGre ($\\sigma_1=30, \\sigma_2=5$)", dict(sigma1_ns_m=30, sigma2_ns_m=5), C_V4_ACC, "-"),
             ("tanh", "tanh 正则律 ($\\varepsilon=0.02$)", dict(tanh_speed_m_s=0.02), C_V3, "--")]
    for key, label, ch, col, ls in confs:
        m = V4Model(V4Parameters(**ch))
        sol, _, _ = integrate_v4(m, max_step=10e-6, rtol=1e-9)
        t = np.linspace(0.0, sol.t[-1], 801)
        obs = m.sample_all(t, sol.sol(t))
        axes[0, 0].plot(t * 1e3, obs["normal_tot"], color=col, ls=ls, lw=1.8, label=label)
        axes[0, 1].plot(t * 1e3, obs["lead_v_slip"], color=col, ls=ls, lw=1.8, label=label)

        sub = [r for r in p4 if r["study"] == "S7" and r["case"] == key]
        xi = np.array([flt(r["xi_m"]) * 1e3 for r in sub])
        m1 = np.array([flt(r["m1_density_n"]) for r in sub])
        m2 = np.array([flt(r["m2_density_j_m"]) for r in sub])
        axes[1, 0].plot(xi, m1 / m1[40:160].mean(), color=col, ls=ls, lw=1.8, label=label)
        axes[1, 1].plot(xi, m2 / m2[40:160].mean(), color=col, ls=ls, lw=1.8, label=label)

    axes[0, 0].set(xlabel="时间 (ms)", ylabel="法向力 (N)", title="A. 法向力历程")
    axes[0, 1].set(xlabel="时间 (ms)", ylabel="相对滑速 (m/s)", title="B. 相对滑速（含阻尼大幅提前首停）")
    axes[1, 0].set(xlabel="板面坐标 ξ (mm)", ylabel="M1 归一化密度", title="C. M1 剖面（含阻尼末段仍抬升 1.281）")
    axes[1, 1].set(xlabel="板面坐标 ξ (mm)", ylabel="M2 归一化密度", title="D. M2 剖面（含阻尼末段抬升被显著压低至 1.058）")
    axes[0, 0].legend(fontsize=7.8, frameon=False)
    for ax in axes.flat:
        ax.grid(alpha=0.22)
        ax.spines[["right", "top"]].set_visible(False)
    save_fig(fig, "fig12_s7_constitutive_profiles_v4.png")


# ----------------------------------------------------------------------
# Fig 13 & 14: S8 Finite Footprints & Photo Comparison (72 scenarios, 48 fits)
# ----------------------------------------------------------------------
def fig13_s8_footprints():
    fp = load_csv(V4_DIR / "full_batch" / "footprints.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 3.9), layout="constrained")
    fig.suptitle("图 13　S8 有限足迹观测模型（v4 单痕源，4 px 源跨度）：足迹几何展宽抹平 M1/M2 差异", fontsize=12, fontweight="bold")
    for (src, ax) in zip(("M1", "M2"), axes):
        for fname, lbl, col, ls in (("point", "点足迹", C_BLUE, ":"), ("upright", "直立足迹", C_AMBER, "--"), ("tilted", "倾斜足迹 (0.31 px/px)", C_V4, "-")):
            sub = [r for r in fp if r["deposition"] == src and int(flt(r["span_px"])) == 4 and r["footprint"] == fname and r["camera"] == "linear"]
            x = np.array([flt(r["x_px"]) for r in sub])
            y = np.array([flt(r["projected_intensity"]) for r in sub])
            ax.plot(x, y / y.max(), color=col, ls=ls, lw=1.9, label=lbl)
        ax.set(xlabel="像素位置 (px)", ylabel="归一化投影强度", title=f"{src} 源 (v4 S0, 4 px 跨度)")
        ax.legend(fontsize=8, frameon=False)
        ax.grid(alpha=0.22)
        ax.spines[["right", "top"]].set_visible(False)
    save_fig(fig, "fig13_s8_footprints_v4.png")


def fig14_s8_photo_scores():
    sc4 = load_csv(V4_DIR / "full_batch" / "photo_comparison.csv")
    sc3 = load_csv(V3_BATCH / "photo_comparison.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.0), layout="constrained")
    fig.suptitle("图 14　S8 实测照片（44 号与 51 号笔痕）全部 48 次配准 NRMSE：v4 vs v3", fontsize=12, fontweight="bold")
    for mark, ax in zip((44, 51), axes):
        for fname, ls in (("point", ":"), ("upright", "--"), ("tilted", "-")):
            for src, col, mkr in (("M1", C_V4, "o"), ("M2", C_V4_ACC, "x")):
                sub4 = sorted([r for r in sc4 if int(flt(r["mark"])) == mark and r["footprint"] == fname and r["deposition"] == src], key=lambda x: flt(x["span_px"]))
                ax.plot([flt(r["span_px"]) for r in sub4], [flt(r["nrmse"]) for r in sub4], color=col, ls=ls, marker=mkr, ms=5, lw=1.6, label=f"v4 {src}-{fname}")
        # Overlay v3 tilted M2 for direct check
        sub3 = sorted([r for r in sc3 if int(flt(r["mark"])) == mark and r["footprint"] == "tilted" and r["deposition"] == "M2"], key=lambda x: flt(x["span_px"]))
        ax.plot([flt(r["span_px"]) for r in sub3], [flt(r["nrmse"]) for r in sub3], color=C_V3, ls="-.", marker="s", ms=4, lw=1.3, label="v3 M2-tilted")
        ax.set(xlabel="假定源跨度 (px)", ylabel="归一化均方根误差 (NRMSE)", title=f"实拍 {mark} 号笔痕配准误差")
        ax.set_xticks([2, 4, 8, 16])
        ax.grid(alpha=0.22)
        ax.spines[["right", "top"]].set_visible(False)
    axes[0].legend(fontsize=6.8, frameon=False, ncol=2)
    save_fig(fig, "fig14_s8_photo_scores_v4.png")


# ----------------------------------------------------------------------
# Fig 15: E1 & E2 Static friction propagation, steady ratios & uncertainty
# ----------------------------------------------------------------------
def fig15_e1_e2(r4, r3):
    e1_4 = [r for r in r4 if r["study"] == "E1"]
    e1_3 = [r for r in r3 if r["study"] == "E1"]
    rat4 = load_csv(V4_DIR / "full_batch" / "e2_steady_ratios.csv")
    unc4 = load_csv(V4_DIR / "full_batch" / "e2_span_uncertainty.csv")

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.3), layout="constrained")
    fig.suptitle("图 15　E1 斜面静摩擦传递与 E2 扫速沉积判别比（v4 重算 vs v3）", fontsize=12.5, fontweight="bold")

    ax = axes[0]
    for case, lbl, col, ls in (
        ("reference", "v4 名义 (μ_s=0.62)", C_V3, "--"),
        ("center", "v4 E1 中点 (μ_s=0.686)", C_V4, "-"),
        ("mu_k_040", "v4 E1+低动摩擦 (μ_k=0.40)", C_GREEN, "-"),
        ("mu_k_060", "v4 E1+高动摩擦 (μ_k=0.60)", C_V4_ACC, "-"),
    ):
        sub4 = sorted([r for r in e1_4 if r["case"] == case], key=lambda x: flt(x["board_speed_m_s"]))
        ax.loglog([flt(r["board_speed_m_s"]) * 1e3 for r in sub4], [flt(r["span_m"]) * 1e3 for r in sub4], marker="o", color=col, ls=ls, lw=1.8, ms=4, label=lbl)
    sub3_c = sorted([r for r in e1_3 if r["case"] == "center"], key=lambda x: flt(x["board_speed_m_s"]))
    ax.loglog([flt(r["board_speed_m_s"]) * 1e3 for r in sub3_c], [flt(r["span_m"]) * 1e3 for r in sub3_c], "s:", color="black", lw=1.3, ms=3.5, label="v3 E1 中点")
    ax.set(xlabel="板速 U (mm/s)", ylabel="首次滑移跨度 (mm)", title="A. E1 首滑跨度速度响应（10 mm/s 下 v4 降幅与不确定度）")
    ax.legend(fontsize=7.6, frameon=False)

    ax = axes[1]
    for vs_val, col in ((5, C_GREEN), (10, C_V4), (20, C_V4_ACC)):
        sub = sorted([r for r in rat4 if int(flt(r["true_vs_mm_s"])) == vs_val], key=lambda x: flt(x["speed_mm_s"]))
        ax.semilogx([flt(r["speed_mm_s"]) for r in sub], [flt(r["m2_ratio_to_50"]) for r in sub], "o-", color=col, lw=1.9, label=f"M2 (v_s={vs_val} mm/s)")
    ax.axhline(1.0, color="black", ls="--", lw=1.4, label="M1 恒比值 (1.000)")
    ax.set(xlabel="稳态扫速 U (mm/s)", ylabel="相对 50 mm/s 的单位行程沉积比", title="B. E2/E6 阶段 B1 M1 vs M2 稳态扫速判别曲线")
    ax.legend(fontsize=8, frameon=False)

    for ax in axes:
        ax.grid(alpha=0.22, which="both")
        ax.spines[["right", "top"]].set_visible(False)
    save_fig(fig, "fig15_e1_e2_identifiability_v4.png")


# ----------------------------------------------------------------------
# Fig 16: S9 Long-horizon 200 ms sidewall arrest vs 480 ms v4 periodic dashes
# ----------------------------------------------------------------------
def fig16_s9_long_horizon():
    leg = load_csv(V4_DIR / "full_batch" / "s9_long_horizon_v4_legacy.csv")
    app = load_csv(V4_DIR / "full_batch" / "s9_480ms_v4_apparatus.csv")
    opt = load_csv(V4_DIR / "full_batch" / "s9_480ms_optical_nominal.csv")

    fig, axes = plt.subplots(2, 2, figsize=(11.6, 7.2), layout="constrained")
    fig.suptitle("图 16　S9 长时积分对照：v4 旧支承 200 ms 侧壁推迟离板 vs 改进柔度 480 ms 周期光学虚线", fontsize=12.3, fontweight="bold")

    # A & B: legacy 0.50 m/s 200 ms (tip normal, sidewall normal, theta)
    sub200 = [r for r in leg if r["case"] == "legacy_0p50_200ms"]
    t200 = np.array([flt(r["time_s"]) * 1e3 for r in sub200])
    n_tot = np.array([flt(r["normal_n"]) for r in sub200])
    n_side = np.array([flt(r["side_normal_n"]) for r in sub200])
    th_deg = np.array([flt(r["theta_deg"]) for r in sub200])

    axes[0, 0].plot(t200, n_tot, color=C_V4, lw=1.7, label="总法向力 N_tot (N)")
    axes[0, 0].plot(t200, n_side, color=C_V4_ACC, lw=1.5, label="侧壁接触力 N_side (N)")
    axes[0, 0].set(xlabel="时间 (ms)", ylabel="法向接触力 (N)", title="A. 旧支承参数 v4 重算 (0.5 m/s, 200 ms)：侧壁接管卸载")
    axes[0, 0].legend(fontsize=8, frameon=False)

    axes[0, 1].plot(t200, th_deg, color=C_V4, lw=1.8, label="v4 倾角 θ(t)")
    axes[0, 1].axhline(-90.0, color=C_RED, ls="--", lw=1.2, label="水平线 θ = −90° (v3 于 143.7 ms 越过)")
    axes[0, 1].axvline(99.26, color=C_V4_ACC, ls=":", lw=1.2, label="侧壁接触开始 (99.3 ms)")
    axes[0, 1].axvline(157.78, color="0.4", ls="-.", lw=1.2, label="离板卸载 (157.8 ms)")
    axes[0, 1].set(xlabel="时间 (ms)", ylabel="粉笔倾角 θ (deg)", title="B. v4 倾角演化：侧壁承载推迟离板至 157.8 ms")
    axes[0, 1].legend(fontsize=7.3, frameon=False)

    # C: v4 apparatus steady periodic cycles (350-380 ms)
    sub_app = [r for r in app if r["case"] == "apparatus_nominal"]
    t_a = np.array([flt(r["time_s"]) * 1e3 - 350.0 for r in sub_app])
    ax = axes[1, 0]
    l1, = ax.plot(t_a, [flt(r["gap_min_m"]) * 1e3 for r in sub_app], color=C_V4, lw=1.8, label="最小间隙 (mm)")
    ax.axhline(0, color="0.6", lw=0.8)
    ax2 = ax.twinx()
    l2, = ax2.plot(t_a, [flt(r["normal_n"]) for r in sub_app], color=C_V4_ACC, lw=1.5, label="法向脉冲力 (N)")
    ax.set(xlabel="稳态窗口相对时间 t − 350 (ms)", ylabel="全点最小间隙 (mm)", title="C. v4 改进装置稳态周期离板—撞击（T=4.737 ms, 峰值 4.69 N）")
    ax2.set_ylabel("法向力 (N)", color=C_V4_ACC)
    ax.legend(handles=[l1, l2], fontsize=8, frameon=False, loc="upper right")

    # D: Optical dash trace from powder reservoir + finite footprint
    bx = np.array([flt(r["board_mm"]) for r in opt])
    bi = np.array([flt(r["norm_intensity"]) for r in opt])
    sel = bx <= 25.0
    axes[1, 1].plot(bx[sel], bi[sel], color=C_GREEN, lw=1.6)
    axes[1, 1].axhline(0.05, color="0.5", ls="--", lw=0.9, label="5% 相对亮度空白线 (空白≈1.94 mm)")
    axes[1, 1].set(xlabel="板面位置 (mm)", ylabel="归一化光学亮度", title="D. 粉末储库+有限足迹合成虚线剖面（光学点距 ≈ 2.37 mm）")
    axes[1, 1].legend(fontsize=8, frameon=False)

    for ax in axes.flat:
        ax.grid(alpha=0.22)
        ax.spines[["right", "top"]].set_visible(False)
    save_fig(fig, "fig16_s9_long_horizon_200ms_v4_vs_v3.png")


# ----------------------------------------------------------------------
# Fig 17: 16-state v4 linear stability eigenvalue audit (vs v3 7x7)
# ----------------------------------------------------------------------
def fig17_stability():
    sp4 = load_csv(V4_DIR / "experiment_deductions" / "eq14_speed_eigenvalues_v4.csv")
    pr4 = load_csv(V4_DIR / "experiment_deductions" / "eq14_param_stability_v4.csv")
    sp3 = load_csv(V3_DEDUCT / "eq14_speed_eigenvalues.csv")

    fig, axes = plt.subplots(2, 2, figsize=(11.4, 7.2), layout="constrained")
    fig.suptitle("图 17　v4 16 状态（9×9 物理块）线性稳定性诊断：旧支承刚度 vs 改进柔度装置", fontsize=12.5, fontweight="bold")

    # A: Max Re(lambda) vs speed
    for pset, lbl, col, ls in (
        ("v4_legacy_E1_mu0686", "v4 旧支承 (k_y=1e6, E1)", C_V4, "-"),
        ("v4_apparatus_compliant", "v4 改进柔度 (k_y=6000, k_θ=0.18)", C_V4_ACC, "-"),
    ):
        sub = [r for r in sp4 if r["param_set"] == pset]
        axes[0, 0].semilogx([flt(r["speed_mm_s"]) for r in sub], [flt(r["max_real_s_inv"]) for r in sub], marker="o", color=col, ls=ls, lw=1.8, ms=4, label=lbl)
    sub3 = [r for r in sp3 if r["param_set"] == "E1_center_mu0686"]
    axes[0, 0].semilogx([flt(r["speed_mm_s"]) for r in sub3], [flt(r["max_real_s_inv"]) for r in sub3], "--", color=C_V3, lw=1.4, label="v3 旧支承 7×7 (E1)")
    axes[0, 0].axhline(0, color="0.5", ls=":", lw=1.0)
    axes[0, 0].set(xlabel="板速 U (mm/s)", ylabel="最大增长率 $\\mathrm{Re}(\\lambda)$ ($\\mathrm{s}^{-1}$)", title="A. 主导特征根实部 vs 板速")
    axes[0, 0].legend(fontsize=7.5, frameon=False)

    # B: Oscillatory frequencies
    for pset, key_f, lbl, col in (
        ("v4_legacy_E1_mu0686", "osc_freq_hz", "v4 旧支承柔性接触模态 (~229 Hz)", C_V4),
        ("v4_apparatus_compliant", "low_freq_mode_hz", "v4 改进装置软支承模态 (242→17.6 Hz)", C_V4_ACC),
    ):
        sub = [r for r in sp4 if r["param_set"] == pset and flt(r[key_f]) > 0]
        axes[0, 1].semilogx([flt(r["speed_mm_s"]) for r in sub], [flt(r[key_f]) for r in sub], "o-", color=col, lw=1.8, ms=4, label=lbl)
    axes[0, 1].set(xlabel="板速 U (mm/s)", ylabel="模态频率 f (Hz)", title="B. 主导模态频率对比（弯曲软化与软支承）")
    axes[0, 1].legend(fontsize=7.6, frameon=False)

    # C: High-speed 500 mm/s kn & cn stability in v4 legacy
    for cn, col in ((0.1, C_GREEN), (1.0, C_BLUE), (10.0, C_V4_ACC)):
        sub = sorted([r for r in pr4 if r["scan"] == "legacy_kn_cn" and flt(r["speed_mm_s"]) == 500.0 and flt(r["cn_ns_m"]) == cn], key=lambda x: flt(x["kn_n_m"]))
        axes[1, 0].semilogx([flt(r["kn_n_m"]) for r in sub], [flt(r["osc_real_s_inv"]) for r in sub], "o-", color=col, lw=1.7, label=f"osc Re ($c_n$={cn:g})")
    axes[1, 0].axhline(0, color="0.5", ls=":", lw=1.0)
    axes[1, 0].set(xlabel="法向刚度 $k_n$ (N/m)", ylabel="高频模态增长率 ($\\mathrm{s}^{-1}$)", title="C. 高速 (500 mm/s) 下 $k_n$ 与 $c_n$ 对颤振窗口的控制")
    axes[1, 0].legend(fontsize=8, frameon=False)

    # D: Apparatus ky x kt linear stability vs nonlinear periodic-dash window
    app_grid = [r for r in pr4 if r["scan"] == "apparatus_ky_kt"]
    kts = sorted({flt(r["kt_n_m_rad"]) for r in app_grid})
    for kt, col in zip(kts, (C_GREEN, C_V4, C_AMBER, C_RED)):
        sub = sorted([r for r in app_grid if flt(r["kt_n_m_rad"]) == kt], key=lambda x: flt(x["ky_n_m"]))
        axes[1, 1].semilogx([flt(r["ky_n_m"]) for r in sub], [flt(r["max_real_s_inv"]) for r in sub], "o-", color=col, lw=1.8, label=f"$k_\\theta$={kt:g} N·m/rad")
    axes[1, 1].axhline(0, color="0.5", ls=":", lw=1.0)
    axes[1, 1].axvspan(4000, 10000, color=C_GREEN, alpha=0.14, label="v4 亚临界周期虚线设计窗")
    axes[1, 1].set(xlabel="法向支承刚度 $k_y$ (N/m)", ylabel="主导增长率 $\\mathrm{Re}(\\lambda)$ ($\\mathrm{s}^{-1}$)", title="D. 周期虚线窗线性稳定（实为有限扰动亚临界极限环）")
    axes[1, 1].legend(fontsize=7.3, frameon=False)

    for ax in axes.flat:
        ax.grid(alpha=0.22)
        ax.spines[["right", "top"]].set_visible(False)
    save_fig(fig, "fig17_v4_16state_stability_audit.png")


def main() -> None:
    print("Loading v4 & v3 full batch tables ...", flush=True)
    r4 = load_csv(V4_DIR / "full_batch" / "cases.csv")
    r3 = load_csv(V3_BATCH / "cases.csv")

    fig01_s0_benchmark()
    fig02_s1_kn_preload(r4, r3)
    fig03_s2_tanh(r4, r3)
    fig04_s3_constitutive()
    fig05_s4_structure_speed(r4, r3)
    fig06_s4v1_grid(r4)
    fig07_s5_sensitivity(r4, r3)
    fig08_s5b_rigid_limit(r4, r3)
    fig09_s6_params(r4, r3)
    fig10_s6b_angle_friction(r4)
    fig11_s6b_slices_and_v4_window(r4)
    fig12_s7_constitutive()
    fig13_s8_footprints()
    fig14_s8_photo_scores()
    fig15_e1_e2(r4, r3)
    fig16_s9_long_horizon()
    fig17_stability()
    print("All 17 figures generated successfully.", flush=True)


if __name__ == "__main__":
    main()
