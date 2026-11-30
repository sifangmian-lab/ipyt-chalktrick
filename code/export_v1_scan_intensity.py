# -*- coding: utf-8 -*-
"""Export spatial and temporal intensity curves for the archived v1 S1/S2 grid.

Run from any directory:
    python code/export_v1_scan_intensity.py

The original equations, scan tables and deposit_profile.py remain unchanged.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import zipfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.integrate import solve_ivp

CODE = Path(__file__).resolve().parent
ROOT = CODE.parent
sys.path.insert(0, str(CODE))
from deposit_profile import deposit_profile, profile_integral, total_deposit


def load_model(name, filename):
    spec = importlib.util.spec_from_file_location(name, CODE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


S1 = load_model("v1_s1_export", "仿真S1_kc刚性极限收敛扫描.py")
S2 = load_model("v1_s2_export", "仿真S2_ε灵敏度扫描.py")
plt.rcParams.update({"font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False, "svg.fonttype": "none",
                     "font.family": ["Microsoft YaHei", "DejaVu Sans"]})
SOURCES = [
    ("S1_fixed_N0", ROOT / "simulations/S1_kc刚性极限收敛扫描/fixed_N0/S1_kc扫描_结果表.csv"),
    ("S1_fixed_delta0", ROOT / "simulations/S1_kc刚性极限收敛扫描/fixed_delta0/S1_kc扫描_结果表.csv"),
    ("S2_epsilon", ROOT / "simulations/S2_ε灵敏度扫描/S2_ε扫描_结果表.csv"),
]
NBINS = 400
SIGMA_BINS = 2.0


def read_cases():
    cases = []
    for series, path in SOURCES:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for index, row in enumerate(csv.DictReader(handle), 1):
                cases.append(dict(case_id=f"{series}_{index:03d}", series=series,
                                  kc=float(row["kc"]), eps=float(row.get("eps", S1.EPS)),
                                  N0=float(row["N0"]), omega0=float(row["omega0"]),
                                  source=row, source_csv=str(path.relative_to(ROOT))))
    return cases


def quantities(sol, t, case):
    th, w = sol.sol(t)
    normal = case["kc"] * np.maximum(S2.delta(th), 0.0)
    velocity = S2.V_BOARD - S2.L * np.cos(th) * w
    q = S2.MU_DEFAULT * normal * np.abs(velocity)
    # Exact primitive of v_rel: avoids time-quadrature drift of the board coordinate.
    xi = S2.V_BOARD * t - S2.L * (np.sin(th) - np.sin(sol.y[0, 0]))
    return th, w, normal, velocity, q, xi


def simulate(case):
    theta0, _, note = S1.initial_state(case["kc"], case["N0"])
    if theta0 is None:
        return dict(status="invalid_geometry", note=note)

    def flip_event(t, y):
        return S2.V_BOARD - S2.L * np.cos(y[0]) * y[1]

    flip_event.direction = 0
    flip_event.terminal = False
    sol = solve_ivp(S2.make_rhs(case["kc"], S2.MU_DEFAULT, case["eps"]),
                    (0.0, S2.T_MAX), [theta0, case["omega0"]], method="DOP853",
                    rtol=1e-11, atol=1e-12, dense_output=True,
                    events=[S2._sep_event, flip_event],
                    max_step=min(5e-5, 0.05 * 2 * np.pi /
                                 S2.contact_omega(case["kc"], theta0)))
    if not sol.success or not len(sol.t_events[0]):
        raise RuntimeError(f"{case['case_id']}: integration or separation failed: {sol.message}")
    end = float(sol.t_events[0][0])
    flips = sol.t_events[1]
    # Resolve both short transients and near-zero-speed dwelling. Equal-distance
    # samples prevent the midpoint histogram from undersampling fast passages.
    seed_t = np.unique(np.r_[np.linspace(0.0, end, 32001), sol.t, flips])
    seed_x = quantities(sol, seed_t, case)[-1]
    arc = np.r_[0.0, np.cumsum(np.abs(np.diff(seed_x))) ]
    distance_t = np.interp(np.linspace(0.0, arc[-1], NBINS * 64 + 1), arc, seed_t)
    t = np.unique(np.r_[seed_t, distance_t])
    th, w, normal, velocity, q, xi = quantities(sol, t, case)
    energy = total_deposit(t, q)
    xc, raw = deposit_profile(t, q, xi=xi, nbins=NBINS, sigma_bins=0.0)
    _, smooth = deposit_profile(t, q, xi=xi, nbins=NBINS, sigma_bins=SIGMA_BINS)
    raw_error = abs(profile_integral(xc, raw) / energy - 1.0)
    # Edge padding in Gaussian smoothing can change area; explicitly preserve it.
    smooth_scale = energy / profile_integral(xc, smooth)
    smooth *= smooth_scale
    smooth_error = abs(profile_integral(xc, smooth) / energy - 1.0)

    store_t = np.unique(np.r_[np.linspace(0.0, end, 4001), sol.t, flips])
    store = quantities(sol, store_t, case)
    old = case["source"]
    time_diff = abs(end * 1e3 / float(old["t_star_ms"]) - 1.0)
    energy_diff = abs(energy / float(old["I_2nd"]) - 1.0)
    # Compare the same 4001-point quadrature used in the archived summary tables.
    legacy_t = np.linspace(0.0, end, 4001)
    legacy_energy = total_deposit(legacy_t, quantities(sol, legacy_t, case)[4])
    legacy_diff = abs(legacy_energy / float(old["I_2nd"]) - 1.0)
    assert raw_error < 1e-9 and smooth_error < 1e-9, case["case_id"]
    assert time_diff < 1e-5 and legacy_diff < 1e-5, (case["case_id"], time_diff, legacy_diff)
    assert energy_diff < 0.01, (case["case_id"], energy_diff)
    assert np.isfinite(smooth).all() and (smooth >= 0).all()
    span = float(np.ptp(xi))
    return dict(status="ok", note="", t=store_t, th=store[0], w=store[1],
                N=store[2], v_rel=store[3], q=store[4], xi=store[5],
                xc=xc, raw=raw, intensity=smooth,
                t_star_ms=end * 1e3,
                t_flip_ms=(float(flips[0]) * 1e3 if len(flips) else None),
                flip=bool(len(flips)), I_2nd_J=energy,
                I_2nd_archived_J=float(old["I_2nd"]),
                ell_mm=float(np.sum(np.abs(np.diff(xi))) * 1e3),
                xi_min_mm=float(xi.min() * 1e3), xi_max_mm=float(xi.max() * 1e3),
                xi_end_mm=float(xi[-1] * 1e3), span_mm=span * 1e3,
                I_peak_J_per_m=float(smooth.max()),
                I_peak_over_muN0=float(smooth.max() / (S2.MU_DEFAULT * case["N0"])),
                peak_xi_mm=float(xc[np.argmax(smooth)] * 1e3),
                raw_conservation_error=raw_error, smooth_conservation_error=smooth_error,
                smoothing_area_scale=smooth_scale,
                archived_t_relative_difference=time_diff,
                archived_I_relative_difference=energy_diff,
                archived_4001_I_relative_difference=legacy_diff,
                integration_points=len(t), trajectory_points=len(store_t))


def style_axes(axes):
    for ax in np.asarray(axes).flat:
        ax.grid(alpha=0.18)
        ax.set_axisbelow(True)
        ax.ticklabel_format(axis="both", style="plain", useOffset=False)


def save_figure(fig, target, vector=True):
    fig.savefig(target.with_suffix(".png"), dpi=160, facecolor="white")
    if vector:
        fig.savefig(target.with_suffix(".svg"), facecolor="white")
    plt.close(fig)


def case_plot(case, r, path):
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    style_axes(ax)
    ax[0].plot(r["xc"] * 1e3, r["intensity"], color="#2563a6", lw=1.8)
    ax[0].set(xlabel="板面坐标 ξ / mm", ylabel="空间强度 I(ξ) / (J/m)",
              title="空间强度（含回划叠加）", ylim=(0, None))
    ax[1].plot(r["t"] * 1e3, r["q"], color="#c46531", lw=1.8)
    ax[1].set(xlabel="时间 t / ms", ylabel="沉积率 q(t) / (J/s)",
              title="时间沉积率", ylim=(0, None))
    if r["flip"]:
        ax[1].axvline(r["t_flip_ms"], ls="--", lw=1, color="#555555", label="相对速度换向")
        ax[1].legend(fontsize=9)
    fig.suptitle(f"{case['case_id']}  |  kc={case['kc']:.6g} N/m, ε={case['eps']:g} m/s\n"
                 f"N₀={case['N0']:.6g} N, ω₀={case['omega0']:g} rad/s", fontsize=11)
    fig.text(0.5, 0.015, f"v1 N下降段  ·  t*={r['t_star_ms']:.5g} ms  ·  "
             f"∫I dξ=∫q dt={r['I_2nd_J']:.6g} J  ·  非光学灰度标定", ha="center", fontsize=9)
    fig.tight_layout(rect=(0, 0.04, 1, 0.88))
    save_figure(fig, path, vector=False)


def family_plot(cases, results, path, epsilon=False):
    available = [(c, results[c["case_id"]]) for c in cases if results[c["case_id"]]["status"] == "ok"]
    if not available:
        return
    fig, ax = plt.subplots(2, 2, figsize=(12, 8.4))
    style_axes(ax)
    colors = plt.cm.viridis(np.linspace(0.05, 0.92, len(available)))
    for (c, r), color in zip(available, colors):
        label = f"ε={c['eps']:g}" if epsilon else f"kc={c['kc']:.3g}"
        ax[0, 0].plot(r["xc"] * 1e3, r["intensity"], color=color, lw=1.5, label=label)
        ax[0, 1].plot(r["t"] * 1e3, r["q"], color=color, lw=1.5)
        u = (r["xc"] * 1e3 - r["xi_min_mm"]) / r["span_mm"]
        ax[1, 0].plot(u, r["intensity"] / r["intensity"].max(), color=color, lw=1.5)
        ax[1, 1].plot(r["t"] * 1e3 / r["t_star_ms"], r["q"] / r["q"].max(), color=color, lw=1.5)
    ax[0, 0].set(xlabel="板面坐标 ξ / mm", ylabel="I(ξ) / (J/m)", title="空间强度：原始尺度")
    ax[0, 1].set(xlabel="时间 t / ms", ylabel="q(t) / (J/s)", title="沉积率：原始尺度")
    ax[1, 0].set(xlabel="(ξ − ξmin) / (ξmax − ξmin)", ylabel="I / Imax", title="空间形状：各曲线独立归一化", ylim=(0, 1.08))
    ax[1, 1].set(xlabel="t / t*", ylabel="q / qmax", title="时间形状：各曲线独立归一化", ylim=(0, 1.08))
    first = available[0][0]
    if first["series"] == "S1_fixed_delta0":
        ax[0, 0].set_yscale("log")
        ax[0, 1].set_yscale("log")
        title = f"S1：固定 δ₀=0.2 mm，ω₀={first['omega0']:g} rad/s，ε=0.02 m/s（上排纵轴为对数）"
    elif epsilon:
        title = f"S2：ε 扫描，kc={first['kc']:.6g} N/m，N₀=4 N，ω₀=0"
    else:
        title = f"S1：kc 扫描，N₀={first['N0']:g} N，ω₀={first['omega0']:g} rad/s，ε=0.02 m/s"
    handles, labels = ax[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.935), ncol=5, fontsize=9, frameon=False)
    fig.suptitle(title, fontsize=12, y=0.99)
    invalid = len(cases) - len(available)
    footer = "v1 固定铰轴 N下降段；μ=0.35，v=0.5 m/s；I 使用 q·dt 守恒分箱，含回划叠加。"
    if invalid:
        footer += f" {invalid} 组几何不可达，见汇总表。"
    fig.text(0.5, 0.012, footer, ha="center", fontsize=9)
    fig.tight_layout(rect=(0, 0.035, 1, 0.875))
    save_figure(fig, path)


def overview(cases, results, out):
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.3))
    style_axes(axes)
    for row, series in enumerate(("S1_fixed_N0", "S1_fixed_delta0")):
        chosen = [c for c in cases if c["series"] == series and c["omega0"] == 0
                  and (series != "S1_fixed_N0" or c["N0"] == 4)]
        colors = plt.cm.viridis(np.linspace(0.05, 0.92, len(chosen)))
        for c, color in zip(chosen, colors):
            r = results[c["case_id"]]
            axes[row, 0].plot(r["xc"] * 1e3, r["intensity"], color=color, lw=1.6, label=f"kc={c['kc']:.3g}")
            u = (r["xc"] * 1e3 - r["xi_min_mm"]) / r["span_mm"]
            axes[row, 1].plot(u, r["intensity"] / r["intensity"].max(), color=color, lw=1.6)
        mode_label = "固定 N₀=4 N" if row == 0 else "固定 δ₀=0.2 mm（N₀ 随 kc 变化）"
        axes[row, 0].set(xlabel="板面坐标 ξ / mm", ylabel="I(ξ) / (J/m)", title=mode_label)
        axes[row, 1].set(xlabel="归一化空间坐标 (ξ−ξmin)/(ξmax−ξmin)", ylabel="I / Imax", title=mode_label + "：形状对比", ylim=(0, 1.08))
        if row == 1:
            axes[row, 0].set_yscale("log")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.94), ncol=5, frameon=False)
    fig.suptitle("v1 · kc 扫描的划痕空间强度曲线", fontsize=15, y=0.995)
    fig.text(0.5, 0.012, "ω₀=0，ε=0.02 m/s，μ=0.35，v=0.5 m/s；左下纵轴为对数；右列逐曲线归一化。", ha="center", fontsize=10)
    fig.tight_layout(rect=(0, 0.035, 1, 0.865))
    save_figure(fig, out / "overview_kc")

    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.3))
    style_axes(axes)
    for ax, kc in zip(axes.flat, S2.KC_SCAN):
        chosen = [c for c in cases if c["series"] == "S2_epsilon" and c["kc"] == kc]
        for c, color in zip(chosen, plt.cm.plasma(np.linspace(0.05, 0.88, len(chosen)))):
            r = results[c["case_id"]]
            ax.plot(r["xc"] * 1e3, r["intensity"], color=color,
                    lw=2.3 if c["eps"] == S2.EPS_NOM else 1.3,
                    label=f"ε={c['eps']:g}")
        ax.set(xlabel="板面坐标 ξ / mm", ylabel="I(ξ) / (J/m)", title=f"kc={kc:.6g} N/m", ylim=(0, None))
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.94), ncol=5, frameon=False)
    fig.suptitle("v1 · ε 扫描的划痕空间强度曲线（全部 36 组）", fontsize=15, y=0.995)
    fig.text(0.5, 0.012, "N₀=4 N，ω₀=0，μ=0.35，v=0.5 m/s；ε 的单位为 m/s；加粗线为 ε=0.02。", ha="center", fontsize=10)
    fig.tight_layout(rect=(0, 0.035, 1, 0.865))
    save_figure(fig, out / "overview_epsilon")


def write_csv(path, rows, fieldnames):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def replot(out, individual=True):
    """Rebuild figures from exported data without integrating the model again."""
    cases = read_cases()
    results = {}
    with (out / "condition_summary.csv").open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            r = dict(row)
            for key in ("xi_min_mm", "span_mm", "t_star_ms", "I_2nd_J", "t_flip_ms"):
                r[key] = float(row[key]) if row.get(key) else None
            r["flip"] = row.get("flip") == "True"
            if row["status"] == "ok":
                with gzip.open(out / row["trajectory_file"], "rt", encoding="utf-8-sig") as stream:
                    values = np.loadtxt(stream, delimiter=",", skiprows=1)
                r["t"], r["th"], r["w"], r["N"], r["v_rel"], r["q"], r["xi"] = values.T
                r["t"] *= 1e-3
                r["xi"] *= 1e-3
            results[row["case_id"]] = r
    with (out / "spatial_profiles.csv").open(encoding="utf-8-sig", newline="") as handle:
        bins = {}
        for row in csv.DictReader(handle):
            bins.setdefault(row["case_id"], []).append([float(row["xi_mm"]) * 1e-3,
                                                       float(row["I_J_per_m"])])
        for case_id, values in bins.items():
            results[case_id]["xc"], results[case_id]["intensity"] = np.asarray(values).T
    if individual:
        for index, c in enumerate(cases, 1):
            if results[c["case_id"]]["status"] == "ok":
                case_plot(c, results[c["case_id"]], out / "conditions" / c["case_id"])
            if index % 36 == 0:
                print(f"Replotted {index}/{len(cases)}", flush=True)
    for N0 in S1.N0_LIST:
        for omega in S1.OM_LIST:
            group = [c for c in cases if c["series"] == "S1_fixed_N0" and c["N0"] == N0 and c["omega0"] == omega]
            family_plot(group, results, out / "families" / f"S1_fixed_N0_N{N0:g}_w{omega:g}")
    for omega in S1.OM_LIST:
        group = [c for c in cases if c["series"] == "S1_fixed_delta0" and c["omega0"] == omega]
        family_plot(group, results, out / "families" / f"S1_fixed_delta0_w{omega:g}")
    for kc in S2.KC_SCAN:
        group = [c for c in cases if c["series"] == "S2_epsilon" and c["kc"] == kc]
        family_plot(group, results, out / "families" / f"S2_kc{kc:.6g}", epsilon=True)
    overview(cases, results, out)


def build(out, individual=True):
    out.mkdir(parents=True, exist_ok=True)
    for sub in ("families", "conditions", "trajectories", "source_tables"):
        (out / sub).mkdir(exist_ok=True)
    cases = read_cases()
    results, summaries, provenance = {}, [], {}
    for series, path in SOURCES:
        shutil.copy2(path, out / "source_tables" / f"{series}.csv")
        provenance[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    spatial_header = ["case_id", "series", "kc_N_per_m", "epsilon_m_per_s", "N0_N", "omega0_rad_per_s",
                      "xi_mm", "I_raw_J_per_m", "I_J_per_m", "I_over_peak", "xi_normalized"]
    with (out / "spatial_profiles.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(spatial_header)
        for index, c in enumerate(cases, 1):
            r = results[c["case_id"]] = simulate(c)
            summary = {k: v for k, v in c.items() if k != "source"}
            summary.update({k: v for k, v in r.items() if not isinstance(v, np.ndarray)})
            if r["status"] == "ok":
                metadata = [c["case_id"], c["series"], c["kc"], c["eps"], c["N0"], c["omega0"]]
                u = (r["xc"] * 1e3 - r["xi_min_mm"]) / r["span_mm"]
                writer.writerows(metadata + list(values) for values in zip(
                    r["xc"] * 1e3, r["raw"], r["intensity"], r["intensity"] / r["intensity"].max(), u))
                trajectory = out / "trajectories" / (c["case_id"] + ".csv.gz")
                with gzip.open(trajectory, "wt", encoding="utf-8-sig", newline="") as tr:
                    tw = csv.writer(tr)
                    tw.writerow(["t_ms", "theta_rad", "omega_rad_per_s", "N_N", "v_rel_m_per_s", "q_J_per_s", "xi_mm"])
                    tw.writerows(zip(r["t"] * 1e3, r["th"], r["w"], r["N"], r["v_rel"], r["q"], r["xi"] * 1e3))
                summary["trajectory_file"] = trajectory.relative_to(out).as_posix()
                summary["figure_file"] = f"conditions/{c['case_id']}.png" if individual else ""
                if individual:
                    case_plot(c, r, out / "conditions" / c["case_id"])
            summaries.append(summary)
            if index % 12 == 0 or index == len(cases):
                print(f"[{index}/{len(cases)}] simulated, checked and exported", flush=True)

    keys = list(dict.fromkeys(k for row in summaries for k in row))
    write_csv(out / "condition_summary.csv", summaries, keys)
    for N0 in S1.N0_LIST:
        for omega in S1.OM_LIST:
            group = [c for c in cases if c["series"] == "S1_fixed_N0" and c["N0"] == N0 and c["omega0"] == omega]
            family_plot(group, results, out / "families" / f"S1_fixed_N0_N{N0:g}_w{omega:g}")
    for omega in S1.OM_LIST:
        group = [c for c in cases if c["series"] == "S1_fixed_delta0" and c["omega0"] == omega]
        family_plot(group, results, out / "families" / f"S1_fixed_delta0_w{omega:g}")
    for kc in S2.KC_SCAN:
        group = [c for c in cases if c["series"] == "S2_epsilon" and c["kc"] == kc]
        family_plot(group, results, out / "families" / f"S2_kc{kc:.6g}", epsilon=True)
    overview(cases, results, out)
    good = [r for r in summaries if r["status"] == "ok"]
    report = dict(total_conditions=len(cases), valid_conditions=len(good),
                  invalid_conditions=[r["case_id"] for r in summaries if r["status"] != "ok"],
                  valid_by_series={s: sum(r["series"] == s for r in good) for s, _ in SOURCES},
                  nbins=NBINS, sigma_bins=2.0, rtol=1e-11, atol=1e-12,
                  max_raw_conservation_error=max(r["raw_conservation_error"] for r in good),
                  max_smoothed_conservation_error=max(r["smooth_conservation_error"] for r in good),
                  max_archived_t_relative_difference=max(r["archived_t_relative_difference"] for r in good),
                  max_archived_I_relative_difference=max(r["archived_I_relative_difference"] for r in good),
                  max_archived_4001_I_relative_difference=max(r["archived_4001_I_relative_difference"] for r in good),
                  sources_sha256=provenance)
    (out / "verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "结果说明.md").write_text(make_readme(report), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    return cases, results, report


def make_readme(report):
    return f"""# v1：kc 与 ε 扫描的逐条件划痕强度曲线

生成日期：2026-11-03。保留原 S1/S2 参数和扫描网格，仅补算轨迹与守恒后处理。

## 覆盖范围

| 扫描 | 原表工况 | 有效曲线 | 参数 |
|---|---:|---:|---|
| S1 fixed_N0 | 108 | 105 | kc=10³…10⁷ N/m（9点），N₀=1/2/4/8 N，ω₀=0/3/6 rad/s，ε=0.02 m/s |
| S1 fixed_delta0 | 27 | 27 | 同一kc网格，δ₀=0.2 mm，N₀=kc·δ₀，ω₀=0/3/6 rad/s，ε=0.02 m/s |
| S2 ε扫描 | 36 | 36 | kc=1000/10000/20000/31622.78 N/m，ε=0.0001/0.001/0.003/0.01/0.02/0.05/0.1/0.3/1 m/s；N₀=4 N，ω₀=0 |

共171个表内条件、168条有效曲线（不同扫描中相同物理条件保留各自记录）。
其余3组均为 fixed_N0 的 kc=1000 N/m、N₀=8 N、ω₀=0/3/6，要求δ₀=8 mm，超过L−h=5 mm，几何不可达。汇总表保留原因，没有虚构曲线。
S1/S2分别按原扫描覆盖，不新增全kc×全ε×全初值的联合网格。
共同参数：L=80 mm，h=75 mm，r=3.5 mm，ρ=2300 kg/m³，μ=0.35，v=0.5 m/s。

## 先看哪些文件

- `overview_kc.png` / `.svg`：ω₀=0时两种kc扫描口径的空间强度与归一化形状。
- `overview_epsilon.png` / `.svg`：四个kc下全部36组ε空间强度曲线。
- `families/`：19组完整对比图（12组固定N₀、3组固定δ₀、4组ε扫描），每张均有I(ξ)、q(t)及两者独立归一化曲线，提供PNG与SVG。
- `conditions/`：168张单工况双联图，左为空间I(ξ)，右为时间q(t)，标题列全参数与case_id。
- `condition_summary.csv`：171个条件的参数、有效性、分离/翻转时间、总沉积量、痕迹范围、峰值、文件路径和校验结果。
- `spatial_profiles.csv`：长表，共168×400=67200行；按case_id筛选得到每个工况的完整空间曲线，含未平滑和守恒平滑强度。
- `trajectories/<case_id>.csv.gz`：每个条件的时间数据，含t、θ、ω、N、v_rel、q、ξ。为标准gzip压缩CSV，解压后可用Excel等软件打开；采样包含4001个等间隔时刻、求解器步点及换向时刻。
- `source_tables/`：本次读取的原始扫描表副本；`verification.json`记录校验与SHA256。

## 强度定义和坐标

沿用v1历史代理定义：q(t)=μN(t)|v_rel(t)|，单位J/s；ξ(t)=∫v_rel dt，单位m。
I(ξ)=Σq(t)/|v_rel(t)|，其中对到达同一板面位置的各次通过累加，单位J/m。
单次通过且v_rel非零时，该空间强度退化为μN；回划区域可叠加出峰。
q沿用历史定义，因此不额外乘|tanh(v_rel/ε)|；尤其大ε时，q不等于正则化摩擦力的实际耗散功率。
ξ=0为交接起点，保留正负方向，回划可到负坐标。几何原函数ξ=v·t−L(sinθ−sinθ₀)用于避免坐标积分漂移。
图中I/Imax、q/qmax分别对每条曲线独立归一化，只比较形状；绝对量见原尺度图与CSV。
固定δ₀时N₀随kc变化，原尺度纵轴使用对数，不应解读为仅改变刚度而载荷不变。

## 数值处理与核验

沿用S1/S2的DOP853和δ=0负向分离事件，rtol=1e-11、atol=1e-12。补充v_rel=0事件定位换向。
空间采样包含至少32001个均匀时刻、求解器步点和按路径长度补充的采样，避免长时近零滑速段使快速通过区欠采样。
统一调用`code/deposit_profile.py`，权重q·dt、400个空间箱；同时导出原分箱和σ=2箱的高斯平滑结果。
平滑后乘显式面积修正系数（见smoothing_area_scale），保持∫I dξ=∫q dt。守恒用ΣI·Δξ计算，不能对箱中心直接用梯形法漏掉端部半箱。

- 原分箱最大守恒相对误差：{report['max_raw_conservation_error']:.3g}。
- 平滑后最大守恒相对误差：{report['max_smoothed_conservation_error']:.3g}。
- 对原表分离时间最大相对差：{report['max_archived_t_relative_difference']:.3g}。
- 同原表4001点积分时，总沉积量最大相对差：{report['max_archived_4001_I_relative_difference']:.3g}。
- 加密时间/路径采样后的总沉积量相对原表最大变化：{report['max_archived_I_relative_difference']:.3%}；这是后处理积分分辨率变化，原表与模型未改写。

本批I(ξ)是数值代理强度，没有标定为图像灰度或真实粉末质量。空间峰形还取决于分箱和平滑宽度，不以某个离散峰高作为严格收敛的物理预言。
v1仅覆盖固定铰轴、轴向冻结、罚弹簧接触的N下降段，含过零后的回划；它不是完整周期或实验验证。

## 复现

在仓库根目录运行`python code/export_v1_scan_intensity.py`。
可用`--outdir 路径`指定新目录，`--no-individual`跳过168张单工况图，`--zip 路径.zip`额外打包。
依赖NumPy、SciPy、Matplotlib。原S1/S2源码及deposit_profile.py不作修改。
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", type=Path, default=ROOT / "simulations/V1_kc_epsilon_intensity_2026-11-03")
    parser.add_argument("--no-individual", action="store_true")
    parser.add_argument("--plots-only", action="store_true", help="replot previously exported data")
    parser.add_argument("--zip", type=Path, default=None)
    args = parser.parse_args()
    if args.plots_only:
        replot(args.outdir, individual=not args.no_individual)
    else:
        build(args.outdir, individual=not args.no_individual)
    if args.zip:
        args.zip.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(args.zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for path in sorted(args.outdir.rglob("*")):
                if path.is_file():
                    archive.write(path, str(Path(args.outdir.name) / path.relative_to(args.outdir)))
            archive.write(Path(__file__), f"{args.outdir.name}/export_v1_scan_intensity.py")
        print(f"Archive: {args.zip} ({args.zip.stat().st_size / 1024**2:.1f} MiB)", flush=True)


if __name__ == "__main__":
    main()
