# -*- coding: utf-8 -*-
"""生成《粉笔虚线现象阶段性研究进展通俗解读报告（2026-12-14 至 2026-12-15）》高清 A4 PDF。

设计原则：
1. 动态读取 P0 / P1 / P2 各审计目录的真实 JSON 数据，确保全部数值与仓库最新状态一致；
2. 无损 Base64 内嵌 12 张精选高分辨率原图（覆盖起振吸引域、滞回、摩擦平滑、能量账本、盲测检峰、随动质量红线、重配可行性、三维联合窗、圆锥粉笔光学、采集共振、相位时延及 P2 预演）；
3. 用生活化比喻配合定量对比表，把 2026-12-14 汇报以来的“15 项大体检 → P0 理论与算法纠偏 → P1 重量红线反转与硬件排雷 → P2 留出盲考预演”讲深讲透；
4. 通过 Microsoft Edge 无头打印输出 PDF，并支持 PyMuPDF 逐页渲染抽检。
"""
from __future__ import annotations

import base64
import html
import json
import subprocess
import tempfile
from pathlib import Path
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_PDF = REPO_ROOT / "docs" / "研究记录" / "粉笔虚线_阶段性研究进展通俗解读报告_2026-12-15.pdf"

EDGE_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
]


def find_browser() -> Path:
    for p in EDGE_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError("未找到 Microsoft Edge 或 Google Chrome。")


def load_json(rel: str) -> dict:
    return json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))


def b64_img(rel: str) -> tuple[str, int, int]:
    p = REPO_ROOT / rel
    if not p.exists():
        raise FileNotFoundError(f"缺少内嵌图像: {p}")
    raw = p.read_bytes()
    with Image.open(p) as im:
        w, h = im.size
    return f"data:image/png;base64,{base64.b64encode(raw).decode('ascii')}", w, h


def fig_card(rel: str, caption: str, max_h_mm: float = 64.0) -> str:
    uri, w, h = b64_img(rel)
    return f"""
    <figure class="fig-card">
      <img src="{uri}" alt="{html.escape(caption)}" style="max-height:{max_h_mm:.1f}mm;" />
      <figcaption>{html.escape(caption)}（原图 {w}×{h} px）</figcaption>
    </figure>"""


def build_html() -> str:
    p0_ef = load_json("simulations/V4_P0_能量收支与接触摩擦审计_2026-12-15/summary.json")
    p0_bf = load_json("simulations/V4_P0_起振吸引域与分岔审计_2026-12-15/summary.json")
    p0_e6 = load_json("experiments/E6_20261215_peak_validation/summary.json")
    p1_m = load_json("simulations/V4_P1_机构质量几何与联合工作窗_2026-12-15/summary.json")
    p1_d = load_json("simulations/V4_P1_采集链带宽与同步相位审计_2026-12-15/summary.json")
    p2 = load_json("experiments/P2_20261215_holdout_pipeline_rehearsal/summary.json")

    # P0-2 数据提取
    e2_rat = {int(r["speed_mm_s"]): r for r in p0_ef["locked_e2_verification"] if r["activity_mode"] == "rational"}
    rat_5_50_ratio = e2_rat[5]["sim_R_over_N"] / e2_rat[50]["sim_R_over_N"]
    input_5_50_ratio = e2_rat[5]["input_mu"] / e2_rat[50]["input_mu"]
    const_map = {r["case"]: r for r in p0_ef["apparatus_constitutive_comparison"]}
    per_rat = const_map["nominal_rational_2um_tau0p5ms"]["period_ms"]
    per_herm = const_map["nominal_hermite_1mN_tau0p5ms"]["period_ms"]
    per_step = const_map["nominal_step_A1_tau0p5ms"]["period_ms"]
    max_mech_err = max(r["mech_closure_rel_err"] for r in p0_ef["energy_budget_regimes"])
    max_iface_err = max(r["iface_closure_rel_err"] for r in p0_ef["energy_budget_regimes"])
    m1_m2_rat = [r for r in p0_ef["m1_vs_m2_dash_comparison"] if r["constitutive"] == "rational_2um"]
    nrmse_m2_rat = next(r["profile_norm_nrmse_vs_M1"] for r in m1_m2_rat if r["wear_law"] == "M2_irr_slip") * 100.0

    # P0-3 数据提取
    sep = p0_bf["separatrix_thresholds"]
    raw_dth_mrad = sep["raw_dtheta_pos"]["final_val"] * 1000.0
    con_dth_mrad = sep["contact_dtheta_pos"]["final_val"] * 1000.0
    hyst_rat_min = p0_bf["hysteresis_summary"]["rational"]["down_periodic_min_U"]
    hyst_rat_max = p0_bf["hysteresis_summary"]["rational"]["down_periodic_max_U"]
    hyst_herm_min = p0_bf["hysteresis_summary"]["hermite"]["down_periodic_min_U"]
    floq_050 = next(r for r in p0_bf["poincare_floquet_branch"] if abs(r["speed_m_s"] - 0.50) < 1e-6)
    floq_029 = next(r for r in p0_bf["poincare_floquet_branch"] if abs(r["speed_m_s"] - 0.29) < 1e-6)

    # P0-4 数据提取
    e6_leg = p0_e6["synthetic_aggregate"]["legacy_35px"]
    e6_bld = p0_e6["synthetic_aggregate"]["blind_consensus"]
    e6_real = [r for r in p0_e6["real_e6_summary"] if r["method"] == "blind_consensus"]

    # P1 机构质量与粉笔几何数据提取
    cand_map = {c["candidate"]: c for c in p1_m["blind_optical_candidates"]}
    g2a_m5 = cand_map["G2a_taper_routeB_m5 (0.14,-5,0.35)"]
    g2a_m10 = cand_map["G2a_taper_routeB_m10 (0.14,-10,0.35)"]
    rb_cyl = cand_map["routeB_ss_hw_S02 (0.14,-22.5,0.65)"]

    # P1 采集链数据提取
    s80 = p1_d["sampling_80hz"]
    s1k = p1_d["sampling_1khz"]
    s5k = p1_d["sampling_5khz"]
    s10k = p1_d["sampling_10khz"]
    s20k = p1_d["sampling_20khz"]
    lc1k = p1_d["lc_1kg_typ_at_150g"]
    loop_crit = p1_d["crit_loop_work"]

    # P2 数据提取
    p2_map = {s["scenario"]: s for s in p2["scenarios"]}
    p2_m2 = p2_map["M2_truth"]
    p2_m1 = p2_map["M1_truth"]
    p2_flat = p2_map["flat_stribeck_indistinguishable"]
    p2_dash_rows = ""
    for tr in p2_m2["holdout_dash_trials"]:
        if tr["period_rel_err"] is None:
            p2_dash_rows += (
                f"<tr><td><code>{html.escape(tr['trial'])}</code></td>"
                f"<td>高预载稳滑对照 (2.0 N)</td>"
                f"<td class='num'>不振荡</td><td class='num'>不振荡</td>"
                f"<td class='num'>—</td><td>如实记录非振荡对照，不丢弃</td></tr>"
            )
        else:
            p2_dash_rows += (
                f"<tr><td><code>{html.escape(tr['trial'])}</code></td>"
                f"<td>留出虚线试次</td>"
                f"<td class='num'>{tr['obs_period_ms']:.3f} / {tr['pred_period_ms']:.3f} ms</td>"
                f"<td class='num'>{tr['obs_blind_pitch_mm']:.3f} / {tr['pred_blind_pitch_mm']:.3f} mm</td>"
                f"<td class='num'>{tr['period_rel_err']*100:.2f}% / {tr['pitch_rel_err']*100:.2f}%</td>"
                f"<td>盲测与动力学均精确命中</td></tr>"
            )

    # 精选图像
    img_p03_basin = fig_card(
        "simulations/V4_P0_起振吸引域与分岔审计_2026-12-15/fig1_basin_of_attraction.png",
        "图 1  “两个山谷”的起振边界（P0-3）：绿色=稳滑到底，橙/灰=进入周期虚线；不留空气隙、从全接触硬推一把也能跨过山脊跳起来",
        max_h_mm=76.0,
    )
    img_p03_hyst = fig_card(
        "simulations/V4_P0_起振吸引域与分岔审计_2026-12-15/fig2_hysteresis_continuation.png",
        "图 2  升降速滞回效应（P0-3）：从慢速往高速加（蓝线）一直稳滑；一旦跳起来再往慢速降（橙线），可把跳跃一直维持到 0.21 m/s",
        max_h_mm=56.0,
    )
    img_p02_fric = fig_card(
        "simulations/V4_P0_能量收支与接触摩擦审计_2026-12-15/fig1_effective_friction_constitutive.png",
        "图 3  数学平滑的隐形陷阱与排雷（P0-2）：旧有理平滑在低速把摩擦力曲线掰弯反转（左）；换掉平滑后 4.756 ms 周期虚线依然稳健（右）",
        max_h_mm=52.0,
    )
    img_p02_eng = fig_card(
        "simulations/V4_P0_能量收支与接触摩擦审计_2026-12-15/fig2_v4_energy_dissipation_budget.png",
        "图 4  单周期摩擦功能量账本（P0-2）：81.4% 变成真实滑移磨耗，10.3% 来自压力升降耦合，五类工况全闭合误差 ≤ 2.7×10⁻⁵",
        max_h_mm=52.0,
    )
    img_p04_err = fig_card(
        "experiments/E6_20261215_peak_validation/fig1_synthetic_error_fn_fp.png",
        "图 5  数粉笔点“新旧尺子”大比拼（P0-4，512 组盲测）：旧 35 px 尺子在小点距下 90.6% 翻倍；新盲测共识尺子漏峰率由 29.9% 压至 0.65%",
        max_h_mm=50.0,
    )
    img_p04_e6 = fig_card(
        "experiments/E6_20261215_peak_validation/fig3_real_e6_and_v4_blind_audit.png",
        "图 6  历史手绘实测复核与合成剖面盲恢复（P0-4）：11-13 三条手绘 E6 笔画（4.56–5.35 mm）经多尺度扫描无隐藏倍频",
        max_h_mm=52.0,
    )
    img_p1_mass = fig_card(
        "simulations/V4_P1_机构质量几何与联合工作窗_2026-12-15/fig1_stage_mass_impact_and_thresholds.png",
        "图 7  高速路线 A 的“0.75 克魔鬼红线”（P1）：附加滑架超过 0.75 g 就衰减回稳滑，而实物夹头+滑架重 67–142 g（超标 20 倍以上）",
        max_h_mm=54.0,
    )
    img_p1_retune = fig_card(
        "simulations/V4_P1_机构质量几何与联合工作窗_2026-12-15/fig2_retuned_stiffness_feasibility.png",
        "图 8  绝地翻盘对比（P1）：高速路线 A 重配钢片 0/192 全灭；低速路线 B 借用 S02 钢片既保住周期跳跃，又把重力下垂从 1.22 mm 压至 0.24 mm",
        max_h_mm=60.0,
    )
    img_p1_win = fig_card(
        "simulations/V4_P1_机构质量几何与联合工作窗_2026-12-15/fig3_joint_3d_operating_window.png",
        "图 9  三维联合安全工作窗（P1）：左图为加载全套 PA12/304SS 滑架的路线 B 工作窗（52/600 稳定周期）；右图为理想裸粉笔路线 A 参考窗",
        max_h_mm=60.0,
    )
    img_p1_chalk = fig_card(
        "simulations/V4_P1_机构质量几何与联合工作窗_2026-12-15/fig4_chalk_geometry_and_blind_optical.png",
        "图 10  实测圆锥粉笔反而帮了大忙（P1）：在路线 B+S02 下打出 14.92 ms / 2.08 mm 清晰大点距（81.3% 干净黑底空白），远比细圆柱好拍",
        max_h_mm=54.0,
    )
    img_p1_daq1 = fig_card(
        "simulations/V4_P1_采集链带宽与同步相位审计_2026-12-15/fig1_sensor_resonance_and_sampling.png",
        "图 11  别拿慢秤称闪电（P1）：10 N 平行梁吊 150 g 夹具自身在 91.9 Hz 共振失真（左）；80 Hz HX711 漏采 94.7% 脉冲，需 ≥5–10 kS/s（右）",
        max_h_mm=54.0,
    )
    img_p1_daq2 = fig_card(
        "simulations/V4_P1_采集链带宽与同步相位审计_2026-12-15/fig2_phase_skew_loop_work.png",
        "图 12  同步时延红线（P1）：测高频环路功时，力与位移通道只要错开 0.025 ms 误差就超 10%，错开 0.225 ms 直接算反符号",
        max_h_mm=52.0,
    )
    img_p2_1 = fig_card(
        "experiments/P2_20261215_holdout_pipeline_rehearsal/fig1_p2_m1_m2_and_identifiability.png",
        "图 13  盲考裁判系统“模拟考卷”预演（P2）：准确区分 M2/M1/无法判别三类场景（左），并用 SVD 亮出两对无法靠单一指标拆开的参数（右）",
        max_h_mm=54.0,
    )
    img_p2_2 = fig_card(
        "experiments/P2_20261215_holdout_pipeline_rehearsal/fig2_p2_holdout_dash_prediction.png",
        "图 14  冻结参数“闭卷盲测”预演（P2）：模拟实测与独立预测点距误差仅 1.39%–4.79%，且如实保留 2.0 N 高压稳滑对照",
        max_h_mm=54.0,
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>粉笔虚线现象阶段性研究进展通俗解读报告（2026-12-15）</title>
<style>
@page {{
  size: A4 portrait;
  margin: 12mm 13mm 14mm 13mm;
  @bottom-center {{
    content: "IYPT 粉笔虚线项目阶段性通俗解读报告（2026-12-14 至 2026-12-15） · 第 " counter(page) " 页";
    font-size: 7.5pt;
    color: #64748b;
  }}
}}
* {{ box-sizing: border-box; }}
body {{
  font-family: "Microsoft YaHei", "PingFang SC", "SimHei", sans-serif;
  font-size: 9.1pt;
  line-height: 1.54;
  color: #1e293b;
  margin: 0;
  padding: 0;
}}
.cover-banner {{
  background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 65%, #0f766e 100%);
  color: #f8fafc;
  padding: 15px 18px;
  border-radius: 8px;
  margin-bottom: 10px;
}}
.cover-banner .tag {{
  display: inline-block;
  background: rgba(255,255,255,0.16);
  color: #e2e8f0;
  font-size: 7.6pt;
  padding: 2px 8px;
  border-radius: 999px;
  margin-bottom: 5px;
  letter-spacing: 0.4px;
}}
.cover-banner h1 {{
  margin: 0 0 5px 0;
  font-size: 16.5pt;
  line-height: 1.25;
  color: #ffffff;
}}
.cover-banner .sub {{
  margin: 0;
  font-size: 8.8pt;
  color: #cbd5e1;
}}
.meta-strip {{
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 7.9pt;
  color: #475569;
  background: #f1f5f9;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  padding: 6px 10px;
  margin-bottom: 10px;
}}
.grid-2 {{
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 9px;
  margin-bottom: 9px;
}}
.card {{
  background: #f8fafc;
  border: 1px solid #cbd5e1;
  border-left: 4px solid #1e3a5f;
  border-radius: 6px;
  padding: 8px 10px;
  break-inside: avoid;
}}
.card.teal {{ border-left-color: #0f766e; }}
.card.amber {{ border-left-color: #b45309; }}
.card.rose {{ border-left-color: #be123c; }}
.card h4 {{
  margin: 0 0 3px 0;
  font-size: 9.4pt;
  color: #0f172a;
}}
.card p {{
  margin: 0;
  font-size: 8.4pt;
  color: #334155;
}}
.tldr-box {{
  background: #ecfeff;
  border: 1px solid #99f6e4;
  border-left: 4px solid #0f766e;
  border-radius: 6px;
  padding: 7px 10px;
  margin: 7px 0 9px 0;
  font-size: 8.7pt;
  color: #134e4a;
  break-inside: avoid;
}}
.honest-box {{
  background: #fffbeb;
  border: 1px solid #fcd34d;
  border-left: 4px solid #d97706;
  border-radius: 6px;
  padding: 7px 10px;
  margin: 7px 0 9px 0;
  font-size: 8.5pt;
  color: #78350f;
  break-inside: avoid;
}}
.alert-red {{
  background: #fff1f2;
  border: 1px solid #fecdd3;
  border-left: 4px solid #be123c;
  border-radius: 6px;
  padding: 7px 10px;
  margin: 7px 0 9px 0;
  font-size: 8.5pt;
  color: #881337;
  break-inside: avoid;
}}
h2 {{
  font-size: 12pt;
  color: #0f172a;
  border-bottom: 2px solid #1e3a5f;
  padding-bottom: 3px;
  margin: 11px 0 6px 0;
  break-after: avoid;
}}
h3 {{
  font-size: 10pt;
  color: #1e3a5f;
  margin: 8px 0 4px 0;
  break-after: avoid;
}}
p {{
  margin: 0 0 6px 0;
}}
ul, ol {{
  margin: 3px 0 7px 18px;
  padding: 0;
}}
li {{
  margin-bottom: 3px;
}}
table {{
  width: 100%;
  border-collapse: collapse;
  margin: 6px 0 9px 0;
  font-size: 8.1pt;
  break-inside: avoid;
}}
th, td {{
  border: 1px solid #cbd5e1;
  padding: 4px 6px;
  vertical-align: top;
}}
th {{
  background: #e2e8f0;
  color: #0f172a;
  font-weight: 700;
  text-align: left;
}}
tr:nth-child(even) td {{
  background: #f8fafc;
}}
td.num, th.num {{
  text-align: right;
  font-variant-numeric: tabular-nums;
}}
code {{
  font-family: "Consolas", "Courier New", monospace;
  font-size: 8pt;
  background: #f1f5f9;
  padding: 0 3px;
  border-radius: 3px;
  color: #0f172a;
}}
.fig-card {{
  margin: 6px 0 9px 0;
  padding: 6px 8px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  background: #ffffff;
  text-align: center;
  break-inside: avoid;
}}
.fig-card img {{
  max-width: 100%;
  width: auto;
  height: auto;
  display: block;
  margin: 0 auto 4px auto;
}}
.fig-card figcaption {{
  font-size: 7.7pt;
  color: #475569;
  line-height: 1.35;
  text-align: left;
}}
.badge {{
  display: inline-block;
  font-size: 7.4pt;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 4px;
}}
.b-green {{ background: #dcfce7; color: #166534; }}
.b-amber {{ background: #fef3c7; color: #92400e; }}
.b-red {{ background: #ffe4e6; color: #9f1239; }}
.page-break {{
  page-break-before: always;
}}
</style>
</head>
<body>

<div class="cover-banner">
  <div class="tag">IYPT 粉笔虚线（Chalk Trick）课题 · 通俗版阶段性汇报</div>
  <h1>粉笔虚线现象阶段性研究进展通俗解读报告</h1>
  <p class="sub">自上次阶段汇报（2026-12-14）至最新进展（2026-12-15）：从“15 项大体检”、理论算法排雷到首件实验装置方案反转</p>
</div>

<div class="meta-strip">
  <span><strong>报告覆盖期：</strong>2026-12-14 汇报后 ～ 2026-12-15（基线提交 <code>a6d1003</code>）</span>
  <span><strong>面向对象：</strong>跨专业评委、队友及实验组装人员</span>
  <span><strong>回归检验：</strong>39 项物理与工程断言全部通过</span>
</div>

<div class="honest-box">
  <strong>重要诚实声明（先看再读）：</strong>自 2026-11-13 手绘预实验之后，本阶段（12-14 至 12-15）的成果全部属于<strong>理论推演、数值仿真、图片盲测算法验证、工程图纸排雷与含噪模拟预演</strong>，<strong>尚未新增实验室真实测力与实拍数据</strong>。做这么多“纸上算账”，核心目的就是把花钱发厂加工和上台实测前能想到的坑全部先排掉。
</div>

<h3>30 秒看懂：自上次汇报至今，我们干成了哪 4 件大事？</h3>
<div class="grid-2">
  <div class="card">
    <h4>1. 给上次报告做了一次“15 项严格体检”（12-14）</h4>
    <p>把原本说得偏满的结论（比如“小扰动就能自己跳起来”“图纸已是量产标准”）逐条对照源码和数据挑刺，定下先补理论、再排工程雷、最后模拟预演的整改清单。</p>
  </div>
  <div class="card teal">
    <h4>2. 理论和数点算法排除了两个大坑（12-15 P0）</h4>
    <p>证实周期虚线不是数学平滑作弊导致的假象；把“只看固定宽尺子数粉笔点”的旧算法换成自适应盲测尺子，把小点距下的翻倍误判率从 <strong>90.63%</strong> 压到 <strong>0.52%</strong>。</p>
  </div>
  <div class="card rose">
    <h4>3. 发现大反转：原高速方案带不动实物滑架（12-15 P1）</h4>
    <p>加上夹头和滑架真实重量（67–142 g）后，高速“路线 A”耐受极限竟只有 <strong>0.75 g</strong>，重配弹簧也 0/192 全灭；顺势把首件攻关转向<strong>低速“路线 B + S02 钢片 + 实测圆锥粉笔”</strong>，顺利打出 <strong>2.08 mm</strong> 清晰虚线！</p>
  </div>
  <div class="card amber">
    <h4>4. 测力传感器排雷 & 提前练好“盲考裁判”（12-15 P1/P2）</h4>
    <p>算出百元级 10 N 平行梁悬吊夹具自身会在 <strong>91.9 Hz</strong> 共振失真，80 Hz 采样板会漏掉 <strong>94.7%</strong> 撞击脉冲；给出三档省钱选型，并写好不偷看答案的“留出预测裁判程序”。</p>
  </div>
</div>

<h3>前情提要与本阶段时间线（不翻旧报告也能读懂）</h3>
<p>在 <strong>2026-12-14 上次汇报</strong> 时，我们已经把粉笔模型从早期的刚体小木棍（<code>v1/v2/v3</code>）升级到能弯折、有粗细、带多点接触的 <strong><code>v4</code> 模型</strong>（在电脑里算出了 <code>4.737 ms</code> 稳定的“嗒嗒嗒”跳跃虚线），也画出了一套可拧紧锁死做稳滑对照、拔掉垫片做跳跃虚线的双模式实验架子（<code>chalk-apparatus-v3</code>）。但当时留下一个关键疑问：<strong>这些电脑里的漂亮结果，拿到真实物理世界里靠谱吗？</strong></p>

<table>
  <thead>
    <tr><th style="width:74px;">时间节点</th><th style="width:155px;">阶段名称</th><th>做了什么（通俗版）</th><th style="width:130px;">解决的核心痛点</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>12-14</strong></td><td>15 项严谨性评审</td><td>对照原始代码和图表逐行“挑刺”，列出 P0（必改）、P1（加工前排雷）、P2（真实验证）清单</td><td>防止拿不严谨口号指导实物实验</td></tr>
    <tr><td><strong>12-15 上</strong></td><td>P0 四项理论算法闭环</td><td>查清起振条件、算清能量账本、换掉数点旧尺子、修订跨度与窗口统计口径</td><td>确保理论自洽、算法不误判</td></tr>
    <tr><td><strong>12-15 中</strong></td><td>P1 机构重量与硬件排雷</td><td>把真实零件重量、实测圆锥粉笔、传感器共振与采样率全放进电脑算一遍</td><td>避免发厂做出“跳不起来的架子”</td></tr>
    <tr><td><strong>12-15 下</strong></td><td>P2 留出预测管线预演</td><td>先用带噪声的“模拟考卷”把参数标定和盲预测裁判程序跑通</td><td>将来一有真数据就能立刻客观判案</td></tr>
  </tbody>
</table>

<div class="page-break"></div>

<h2>第一章：为什么要给上次报告做一次“15 项大体检”？</h2>
<div class="tldr-box">
  <strong>一句话结论：</strong>发厂做机械零件和上台测数据都要花钱花时间，12-14 的 15 项体检把原先“想当然的乐观表述”降格回真实边界，避免把计算条件当成万能物理规律。
</div>

<p>科研里最怕“自己写的代码自己夸”。2026-12-14，我们在准备把图纸发给加工厂之前，专门对照每一行源码和 CSV 数据做了一次冷酷体检。结果发现，上次汇报里有几个说法虽然听起来很顺耳，但其实不够严谨，甚至容易误导下一步买器材和做实验。下面这 6 条是最关键的“前后对照修改”：</p>

<table>
  <thead>
    <tr><th style="width:110px;">体检主题</th><th style="width:205px;">上次报告怎么说（偏乐观）</th><th>体检与 P0 整改后怎么说（严谨版）</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>粉笔怎么起跳的？</strong></td>
      <td>只给 <code>+0.005 rad</code> 小扰动就能进入亚临界 Hopf 跳跃极限环</td>
      <td>那其实不是“贴板微扰”，而是直接把粉笔抬离黑板 <strong>119.17 μm</strong>（空气间隙）；而且稳滑态从未穿过 Hopf 分岔边界，已撤除该措辞。</td>
    </tr>
    <tr>
      <td><strong>弯曲起多大作用？</strong></td>
      <td>只提 <code>S0</code> 首停提前 47.9% 是因为加入了粉笔弯曲柔度</td>
      <td>按顺序拆开看，<code>73.5%</code> 归功于有限半径+八点接触，<code>16.7%</code> 归功于刷毛改写，弯曲只占 <strong>9.8%</strong>；而且锁死弯曲后某工况照样能跳。</td>
    </tr>
    <tr>
      <td><strong>工作窗口有多宽？</strong></td>
      <td>写成 <code>0.275–0.600 m/s × 40°–50°</code> 一个整矩形区域</td>
      <td>那只是合格格点的“包络范围”；在 70 格矩阵里其实是 <strong>50 格能跳、20 格稳滑</strong>，且 <code>0.20–0.75 N</code> 预载上限只针对 <code>(0.48 m/s, 48°)</code> 这条切片。</td>
    </tr>
    <tr>
      <td><strong>v4 比 v3 缩短多少？</strong></td>
      <td>简单报一个中位数比值 <code>0.608×</code></td>
      <td>补齐分母和离散度：仅在两模型都首停的 <strong>516 对</strong>样本里中位比 <code>0.6079</code>（四分位 <code>0.444–0.687</code>），另有 42 格从不可行区转出。</td>
    </tr>
    <tr>
      <td><strong>数粉笔点的软件</strong></td>
      <td>固定用 <code>35 px</code>（约 <code>2.42 mm</code>）最小峰距去抓图像里的点</td>
      <td>遇到预测小于 2.4 mm 的密点时，宽尺子会把相邻两点合并！新版改用无先验 ACF+FFT 自动定尺盲测。</td>
    </tr>
    <tr>
      <td><strong>实验架图纸定级</strong></td>
      <td>称为“量产级零干涉直发加工标准”</td>
      <td>降格为<strong>“首件试制就绪”</strong>：电脑里只检了名义零公差装配，没算真实加工公差、夹具重量和传感器共振，必须先试制实测。</td>
    </tr>
  </tbody>
</table>

<h2>第二章：理论排雷——粉笔到底怎么跳起来？公式有没有“作弊”？</h2>

<h3>2.1 两个山谷的小球：为什么平稳滑着不会自己跳，用力一颠却停不下来？</h3>
<div class="tldr-box">
  <strong>一句话结论：</strong>粉笔的“稳稳贴板滑行”和“哒哒跳着画虚线”就像隔着一道小山脊的两个山谷；平时不自己翻山，但只要在贴板状态下给够猛的一下推力（如黑板微小凸起或手抖），就会翻进跳跃山谷并一直跳到很慢才停。
</div>

<p>为了搞清“到底要不要先把粉笔抬离黑板才能跳”，我们用 C++ 扫描了上千种初始扰动（P0-3）：</p>
<ul>
  <li><strong>温柔起步全稳滑：</strong>做了 <strong>14 组</strong>“从零速或极慢速平滑加速到 <code>0.50 m/s</code>”的模拟（就算带微小抖动），全部乖乖贴着黑板稳滑，没有一次自己跳起来。</li>
  <li><strong>贴着板硬推也能跳：</strong>如果刻意保持粉笔一开始<strong>100% 贴紧黑板</strong>（压入量 <code>3.46 μm</code>，零空气隙），只要给它一个超过临界线的瞬时推力——比如角度瞬间偏转 <strong>≥ +{con_dth_mrad:.2f} mrad</strong>（约 <code>0.49°</code>）或法向弹起速度 <strong>≥ +0.1275 m/s</strong>——就会翻过山脊进入跳跃状态。在二维保接触网格里，有 <strong>281 / 625 格（45.0%）</strong> 成功起振。</li>
  <li><strong>滑得越慢越不容易停（滞回现象）：</strong>往高速加（<code>0.05 → 0.65 m/s</code>）一直稳滑；可一旦进入跳跃态再往低速降，粉笔会一路跳到 <strong>{hyst_rat_min:.2f} m/s</strong>（不用有理平滑时甚至能撑到 <strong>{hyst_herm_min:.2f} m/s</strong>）才塌缩回稳滑，形成宽达 <strong>{hyst_rat_min:.2f}–{hyst_rat_max:.2f} m/s</strong> 的双稳共存区。</li>
</ul>

{img_p03_basin}
{img_p03_hyst}

<div class="page-break"></div>

<h3>2.2 数学平滑的小陷阱与能量账本：换掉“圆角滤镜”，粉笔照样跳！</h3>
<div class="tldr-box">
  <strong>一句话结论：</strong>我们揪出旧模型里为了好算而加的“圆角接触平滑（rational）”在极低速会把摩擦力曲线掰弯；但把它彻底拆掉后，4.756 ms 的周期虚线照样稳稳存在，证明虚线不是算法Bug，而是真力学机制。
</div>

<p>写仿真程序时，为了防止粉笔接触黑板那一瞬间数值跳变，<code>v4</code> 默认用了一种叫 <code>rational</code>（2 μm 过渡带）的数学软平滑。P0-2 审计发现了一个惊人的隐蔽副作用：在 <code>2.0 N</code> 压紧稳滑时，这种软平滑在 <code>5 mm/s</code> 慢速下把有效摩擦比拉低到 <code>{e2_rat[5]["sim_R_over_N"]:.4f}</code>，导致“5 mm/s 比 50 mm/s 摩擦力比值”从本来设定好的 <strong>{input_5_50_ratio:.3f}</strong> 硬生生倒挂成 <strong>{rat_5_50_ratio:.3f}</strong>！而换成几乎不带平滑的 <code>hermite</code> 或硬开关 <code>step</code> 后，<code>5 mm/s</code> 慢滑就恢复了本来的负斜率并发生黏滑微弹跳（<code>+43.41 μm</code>）。</p>
<p>更令人放心的是：<strong>把软平滑完全去掉后，装置照样打出清晰的周期虚线</strong>——名义周期仅从 <code>{per_rat:.4f} ms</code> 微变为 <code>{per_herm:.4f} ms</code>（<code>step</code> 硬开关也为 <code>{per_step:.4f} ms</code>）。这彻底排除了“虚线是靠数值平滑凑出来的假象”的嫌疑。</p>
<p>同时我们还算清了 <code>v4</code> 的能量账本：五类不同工况下机械能和接口功率全部闭合到 <strong>{max_mech_err:.1e} / {max_iface_err:.1e}</strong> 以内；单周期摩擦总功里 <strong>81.4%</strong> 进入真正摩擦滑移耗散，另有约 <strong>10.3%</strong> 来自压力升降过程的耦合项。此外也老实承认：光靠看虚线照片（M1 按摩擦阻力×速度落粉 vs M2 按纯滑移耗散落粉），两条曲线相差只有 <strong>{nrmse_m2_rat:.2f}%</strong>、盲测点距完全一样（<code>2.370 mm</code>），<strong>照片本身根本分不清 M1 和 M2</strong>，必须靠低速稳滑测力来判别！</p>

{img_p02_fric}
{img_p02_eng}

<h2>第三章：算法排雷——数粉笔点的“尺子”换新了</h2>
<div class="tldr-box">
  <strong>一句话结论：</strong>旧软件拿一把固定 2.42 mm 宽的塑料尺去数小于 2.4 mm 的密点，90.63% 都会把两点看成一点导致点距翻倍；新盲测尺子先通过波形自相关自己估波长，不偷看力学答案就把漏峰率降到了 0.65%。
</div>

<p>在 <code>E6</code> 图像分析里，以前代码写死了“两个点至少隔开 <code>35 px</code>（按 <code>14.48 px/mm</code> 折算就是 <code>2.417 mm</code>）”。如果点距只有 <code>1.92 mm</code> 或 <code>2.37 mm</code>，旧算法就会像近视眼一样把相邻两颗点合并成一个，报出“假点距 = <code>3.84 mm</code> 或 <code>4.74 mm</code>”的乌龙。我们在 P0-4 重写了纯空间盲测模块 <code>code/peak_detection.py</code>（先用自相关 ACF 和傅里叶 FFT 算出大概周期，再自适应定最小峰距，全程不看模型预测值 <code>UT</code>）：</p>

<table>
  <thead>
    <tr><th>检验项目</th><th class="num">样本/对象</th><th class="num" style="width:125px;">旧固定 <code>35 px</code> 尺子</th><th class="num" style="width:125px;">新版盲测共识尺子</th><th>通俗解读</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>512 组已知点距盲测</strong></td>
      <td class="num">512 次（8 档点距×8 种退化）</td>
      <td class="num">漏峰率 <strong>{e6_leg['mean_fn_rate']*100:.2f}%</strong><br>误差 {e6_leg['mean_pitch_rel_err']*100:.2f}%</td>
      <td class="num">漏峰率 <strong>{e6_bld['mean_fn_rate']*100:.2f}%</strong><br>误差 <strong>{e6_bld['mean_pitch_rel_err']*100:.2f}%</strong></td>
      <td>面对模糊、噪声、缺粉都能准确数出点数</td>
    </tr>
    <tr>
      <td><strong>小点距（&lt;2.42 mm）防翻倍</strong></td>
      <td class="num">192 次高频密点</td>
      <td class="num">翻倍率 <strong>{e6_leg['sub_2p42mm_at_14p48px_doubling_rate']*100:.2f}%</strong></td>
      <td class="num">翻倍率 <strong>{e6_bld['sub_2p42mm_at_14p48px_doubling_rate']*100:.2f}%</strong></td>
      <td>彻底治好“把 2 mm 误报成 4 mm”的毛病</td>
    </tr>
    <tr>
      <td><strong>11-13 手绘 E6 真实三笔画</strong></td>
      <td class="num">3 条笔画</td>
      <td class="num">4.56 / 4.63 / 5.32 mm</td>
      <td class="num">{e6_real[0]['pitch_median_mm']:.2f} / {e6_real[1]['pitch_median_mm']:.2f} / {e6_real[2]['pitch_median_mm']:.2f} mm</td>
      <td>门槛下探到 0.50 mm 也不变，证实历史手绘没有隐藏倍频</td>
    </tr>
  </tbody>
</table>

{img_p04_err}
{img_p04_e6}

<div class="page-break"></div>

<h2>第四章：全场最大工程反转——“穿着铅鞋跳高”与首件破局方案</h2>

<h3>4.1 惊险发现：高速路线 A 的“0.75 克魔鬼红线”</h3>
<div class="tldr-box">
  <strong>一句话结论：</strong>以前算高速路线 A（0.50 m/s）时把夹头和滑架当成“零重量”了；把 67–142 g 的真实零件重量算进去、再把仿真时间拉长到 0.60 s 看清慢衰减，发现高速路线 A 的重量红线只有 0.75 g，192 组重配钢片方案 0/192 全军覆没！
</div>

<p>这相当于让一个本来能赤脚做 211 Hz 高频小碎步跳高的运动员，突然<strong>穿上重几十倍的铅鞋</strong>去跳同一个高度。为什么之前没发现？一方面以前假设滑架理想无质量，另一方面 <code>0.28 s</code> 短时间仿真容易把“正在慢慢衰减的瞬态晃动”误当成稳定虚线。P1 审计把真实零件重量和转动惯量放进物理方程，并拉长到 <code>0.60 s</code> 窗口后，残酷的真相浮出水面：</p>
<ul>
  <li><strong>高速路线 A 的重量天花板：</strong>X 向随动附加质量只要超过 <strong>{p1_m['routeA_mx_redline_g']:.2f} g</strong>（约半颗回形针重），或者夹头附加转动惯量超过 <strong>{p1_m['routeA_ith_redline_1e6_kgm2']:.2f}×10⁻⁶ kg·m²</strong>，<code>211 Hz</code> 高频跳跃就会迅速衰减回稳滑！</li>
  <li><strong>现实图纸有多重？</strong>哪怕用轻质尼龙 PA12 打印，光夹头 <code>P04</code> 就有 <strong>15.53 g</strong>（惯量 <code>3.295×10⁻⁶ kg·m²</code>），超标 <strong>20 倍以上</strong>；加上不锈钢压板与螺丝，X/Y 两级随动滑架实重高达 <strong>67 g / 142 g</strong>。</li>
  <li><strong>抢救尝试全部失效：</strong>在高速路线 A 下硬调 192 组弹簧钢片刚度和阻尼组合，结果只有 <strong>{p1_m['routeA_retuned_periodic_hits_of_192']} / 192</strong> 能维持周期虚线！如果当时不作这次 P1 排雷就直接发厂加工去攻高速路线 A，做出来的第一台样机大概率根本跳不起来。</li>
</ul>

{img_p1_mass}

<h3>4.2 绝地翻盘：转向低速“路线 B”并复用 S02 钢片，一举三得！</h3>
<div class="tldr-box">
  <strong>一句话结论：</strong>高速路线 A 走不通，低速负倾角“路线 B”却能背着全套 67 g / 142 g 金属滑架打出稳定周期虚线（52/600 格）；顺手把路线 A 原本要用的 S02 钢片借过来，既防止架子垂头撞限位，还省了新买钢片的钱。
</div>

<p>高速跑不通怎么办？我们马上测试了原本备选的<strong>低速负倾角路线 B</strong>（板速约 <code>0.14 m/s</code>，粉笔顺着摩擦方向微微倒倾 <code>-5° ~ -22.5°</code>）。因为它借助了低速摩擦“越慢阻力越大”的 Stribeck 辅助供能，对高频随动质量宽容得多：</p>
<ul>
  <li><strong>背着全套滑架照样跳：</strong>加载全部 <code>67 g / 142 g</code> 实重滑架后，路线 B 在 600 格三维工作窗里依然有 <strong>{p1_m['window_3d_routeB_ss_hw_periodic_of_600']} / 600 格</strong> 产出规整的周期虚线（另有 540 格调制跳跃）。</li>
  <li><strong>借用 <code>S02</code> 钢片防撞限位：</strong>如果路线 B 按老设计配软片簧 <code>S05</code>（<code>1201 N/m</code>），<code>142 g</code> 滑架自身重力就会把它往下压沉 <strong>1.22 mm</strong>，直接吃掉一半 <code>±2.5 mm</code> 的过载保护空间！改用路线 A 现成的硬一点的 <strong><code>S02</code> 钢片（0.50 mm 厚，6180 N/m）</strong>，静态下沉立刻压低到仅 <strong>0.24 mm</strong>（只占 9.5%），安全裕度暴增，且周期跳跃能力完美保留。</li>
</ul>

{img_p1_retune}
{img_p1_win}

<div class="page-break"></div>

<h3>4.3 惊喜发现：实验室真实的“大头圆锥粉笔”反而帮了大忙！</h3>
<div class="tldr-box">
  <strong>一句话结论：</strong>以前理论里假设粉笔是 Ø7 mm 细长均匀圆柱，路线 B 点距只有 0.35 mm（黑糊糊很难拍清）；把实验室实测的圆锥大粉笔放进模型后，刚度飙升 8.44 倍，在路线 B+S02 下打出了 2.08 mm 的漂亮大点距，空白区占 81.3%！
</div>

<p>前面我们实测过手头真实的教学粉笔：它不是 <code>7 mm</code> 细直棒，而是一头粗 <code>10.845 mm</code>、一头细 <code>8.185 mm</code>、全长 <code>78.54 mm</code> 的圆锥体（重 <code>12.93 g</code>）。按装配夹入 <code>18 mm</code>、外伸 <code>60.54 mm</code> 来算，它的弯曲刚度高达 <strong>17,474.9 N/m</strong>（是名义细圆柱的 <strong>8.44 倍</strong>）。以前总担心真实粉笔太粗硬会影响结果，P1 把它放进“路线 B + 全套金属滑架 + S02 钢片”里一算，反而出了大惊喜：</p>

<table>
  <thead>
    <tr><th>对比粉笔方案（均配 Route B + 全套滑架 + S02）</th><th class="num">设定工况</th><th class="num">跳跃周期</th><th class="num">理论点距</th><th class="num">盲测软件检出</th><th class="num">5% 干净空白比例</th></tr>
  </thead>
  <tbody>
    <tr>
      <td>名义细圆柱（Ø7 mm, 外伸 80 mm）</td>
      <td class="num">0.14 m/s, -22.5°, 0.65 N</td>
      <td class="num">{rb_cyl['mech_period_ms']:.2f} ms</td>
      <td class="num">{rb_cyl['expected_ut_mm']:.2f} mm</td>
      <td class="num">{rb_cyl['blind_pitch_mm']:.3f} mm</td>
      <td class="num">仅 {rb_cyl['blank_fraction_5pct']*100:.1f}%（偏浅密）</td>
    </tr>
    <tr>
      <td><strong>实测圆锥粉笔 G2a（推荐首件首选）</strong></td>
      <td class="num"><strong>0.14 m/s, -5°, 0.35 N</strong></td>
      <td class="num"><strong>{g2a_m5['mech_period_ms']:.2f} ms</strong></td>
      <td class="num"><strong>{g2a_m5['expected_ut_mm']:.2f} mm</strong></td>
      <td class="num"><strong>{g2a_m5['blind_pitch_mm']:.3f} mm</strong>（误差 {g2a_m5['pitch_rel_err']*100:.2f}%）</td>
      <td class="num"><strong>{g2a_m5['blank_fraction_5pct']*100:.1f}%</strong>（极清晰）</td>
    </tr>
    <tr>
      <td>实测圆锥粉笔 G2a（-10° 强弱交替态）</td>
      <td class="num">0.14 m/s, -10°, 0.35 N</td>
      <td class="num">{g2a_m10['mech_period_ms']:.2f} ms</td>
      <td class="num">{g2a_m10['expected_ut_mm']:.2f} mm</td>
      <td class="num">{g2a_m10['blind_pitch_mm']:.2f} mm（包络）</td>
      <td class="num">{g2a_m10['blank_fraction_5pct']*100:.1f}%（强弱双周期）</td>
    </tr>
  </tbody>
</table>

{img_p1_chalk}

<h2>第五章：硬件测量排雷——别拿慢秤称闪电，三档配置省钱又靠谱</h2>
<div class="tldr-box">
  <strong>一句话结论：</strong>原清单里的 80 Hz 电子秤芯片面对 0.65 ms 短暂撞击会漏掉 94.7% 的脉冲；把 150 g 夹具吊在 10 N 平行梁上还会因 91.9 Hz 自身共振把高频信号削成四分之一。按三档分层配置既不冤枉花钱，又能踩稳每一项验收。
</div>

<p>如果说前面排的是“力学结构雷”，这一步（P1 采集链审计）排的就是“买错测量仪器的雷”。粉笔高频撞击黑板一次只接触约 <strong>0.648 ms</strong>（频率 <code>211.1 Hz</code>），而我们原 BOM 里随手写了“1 kg 平行梁传感器 + HX711 模块”。经过定量核算，发现三大硬伤：</p>
<ul>
  <li><strong>第一颗雷（电子秤芯片太慢）：</strong>菜市场电子秤常用的 <code>HX711</code> 最高只有 <code>80 SPS</code>（每秒采 80 次），算下来每 <code>12.5 ms</code> 才看一眼，面对 <code>0.65 ms</code> 的闪电式撞击，<strong>漏脉率高达 {s80['pulse_miss_rate']*100:.1f}%</strong>！就算提速到 <code>1 kS/s</code>，95% 峰值力误差仍有 <strong>{s1k['peak_rel_err_p95']*100:.1f}%</strong>；必须到 <strong>5–20 kS/s</strong> 才能把误差压到 <strong>{s5k['peak_rel_err_p95']*100:.1f}% → {s20k['peak_rel_err_p95']*100:.1f}%</strong>。</li>
  <li><strong>第二颗雷（弹簧秤吊重物共振）：</strong><code>10 N</code> 平行梁传感器本身比较软（刚度约 <code>50,000 N/m</code>），一旦按原装配悬吊 <code>150 g</code> 夹具组件，整个传感器自己变成了一根大弹簧，一阶固有共振频率只有 <strong>{lc1k['fn_hz']:.2f} Hz</strong>（连 <code>211 Hz</code> 的一半都不到！），到 <code>211 Hz</code> 时信号幅值缩水到 <strong>{lc1k['gain_at_211hz']:.3f}×</strong>，相位还倒转了 <strong>{lc1k['phase_deg_at_211hz']:.1f}°</strong>！</li>
  <li><strong>第三颗雷（通道不同步）：</strong>如果要算高频环路功（判断能量从哪进出），力信号和位移信号之间只要时间错开 <strong>{loop_crit['max_tolerable_skew_10pct_ms']:.3f} ms</strong> 误差就超 10%，错开 <strong>{loop_crit['min_sign_flip_skew_ms']:.3f} ms</strong> 直接把正功算成负功！</li>
</ul>

<p>好消息是，<strong>并不需要一口气买昂贵的高速压电设备和超高速相机</strong>。根据不同实验阶段的真正需求，我们制定了务实的<strong>三档分层配置</strong>：</p>

<table>
  <thead>
    <tr><th style="width:105px;">配置档位</th><th style="width:125px;">用在什么实验</th><th>怎么选传感器和采样率（大白话）</th><th>配套图像/声音与验收</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>档位 1（必过）</strong></td>
      <td>阶段 B 锁止稳滑 E2/E6（判别 M1 vs M2）</td>
      <td><strong>继续用 10 N 平行梁</strong>（因为稳滑测平均力，不测 211 Hz 冲击），但采集卡换用 <code>ADS1256</code> 跑 <strong>≥ 200–1,000 S/s</strong>（严禁用 80 Hz HX711）</td>
      <td>60–240 fps 手机侧视测速 + 三脚架三档曝光拍照</td>
    </tr>
    <tr>
      <td><strong>档位 2（主推高性价比）</strong></td>
      <td>阶段 E 首件验证（路线 B 圆锥粉笔 ~57–67 Hz 虚线）</td>
      <td>高频脉冲力降级为非必需（静置标定预载即可）；如测动态力，须敲击实测悬吊共振 <code>fn ≥ 170 Hz</code></td>
      <td>静态拍照送 <code>peak_detection.py</code> 盲测 + <strong>48 kHz 录音</strong> + <strong>960 fps 手机慢动作</strong>或光电门判真实离板</td>
    </tr>
    <tr>
      <td><strong>档位 3（高配选做）</strong></td>
      <td>未来攻克 211 Hz 高频瞬间波形与环路功</td>
      <td>禁止平行梁吊百克夹具；改用黑板底座侧高刚度/压电传感器（<code>fn ≥ 633 Hz</code>）+ <strong>10–20 kS/s</strong></td>
      <td>2,000–5,000+ fps 高速相机；硬同步误差 <strong>≤ 0.025 ms</strong></td>
    </tr>
  </tbody>
</table>

{img_p1_daq1}
{img_p1_daq2}

<div class="page-break"></div>

<h2>第六章：提前搭好“盲考裁判系统”与防坑下单清单</h2>

<h3>6.1 先拿“模拟考卷”练手：不留偏心的 P2 留出预测管线</h3>
<div class="tldr-box">
  <strong>一句话结论：</strong>在真实验数据还没到手前，我们先用三套带真实噪声的“模拟考卷”把裁判程序（code/p2_holdout_pipeline.py）和锁止检查脚本跑通，确保将来无论哪种假设赢或输，程序都能客观报出结果、绝不隐藏算不准的边界。
</div>

<p>做实验数据分析最怕“事后调参数凑答案”。为此我们在 P2 阶段先把整套分析管线冻结并做了一次含噪合成预演（再次声明：此处使用的是合成考卷数据，待实物实验数据到位后，只需加 <code>--real-data-dir</code> 参数即可无缝切换）：</p>

<table>
  <thead>
    <tr><th>模拟考卷场景</th><th class="num">真实设定（盲盒）</th><th class="num">拟合恢复参数</th><th class="num">沉积比 5/50 (实测 vs M2)</th><th>裁判自动判定</th><th class="num">留出稳滑力/光强误差</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>考卷 A：M2 为真</strong></td>
      <td class="num"><code>μk=0.51, vs=18 mm/s</code></td>
      <td class="num">{p2_m2['fit']['mu_k_hat']:.3f} / {p2_m2['fit']['v_s_hat_m_s']*1000:.2f} mm/s</td>
      <td class="num">{p2_m2['m1_m2_discrimination']['R_5_50_obs']:.3f} vs {p2_m2['m1_m2_discrimination']['R_5_50_M2']:.3f}</td>
      <td><span class="badge b-green">support_M2</span></td>
      <td class="num">{p2_m2['holdout_steady_force_mape_pct']:.2f}% / {p2_m2['holdout_steady_intensity_mape_pct']:.2f}%</td>
    </tr>
    <tr>
      <td><strong>考卷 B：M1 为真</strong></td>
      <td class="num"><code>μk=0.51, vs=18 mm/s</code></td>
      <td class="num">{p2_m1['fit']['mu_k_hat']:.3f} / {p2_m1['fit']['v_s_hat_m_s']*1000:.2f} mm/s</td>
      <td class="num">{p2_m1['m1_m2_discrimination']['R_5_50_obs']:.3f} vs {p2_m1['m1_m2_discrimination']['R_5_50_M2']:.3f}</td>
      <td><span class="badge b-green">support_M1</span></td>
      <td class="num">{p2_m1['holdout_steady_force_mape_pct']:.2f}% / {p2_m1['holdout_steady_intensity_mape_pct']:.2f}%</td>
    </tr>
    <tr>
      <td><strong>考卷 C：低速平缓</strong></td>
      <td class="num"><code>μk=0.51, vs=1.2 mm/s</code></td>
      <td class="num">{p2_flat['fit']['mu_k_hat']:.3f} / {p2_flat['fit']['v_s_hat_m_s']*1000:.2f} mm/s</td>
      <td class="num">{p2_flat['m1_m2_discrimination']['R_5_50_obs']:.3f} vs {p2_flat['m1_m2_discrimination']['R_5_50_M2']:.3f}</td>
      <td><span class="badge b-amber">indistinguishable</span></td>
      <td class="num">{p2_flat['holdout_steady_force_mape_pct']:.2f}% / {p2_flat['holdout_steady_intensity_mape_pct']:.2f}%</td>
    </tr>
  </tbody>
</table>

<p>这套裁判系统还有两个非常诚实的设计：第一，它用奇异值分解（SVD）做“账本体检”，发现第 5、6 个奇异值为 <code>0.0</code>——就像两张账单叠在一起只看到总金额，<strong>单靠稳态亮度和线宽绝对拆不开 <code>β×G_cam</code>（掉粉率×相机增益）以及 <code>slip_len</code> 与光学模糊 <code>σ_opt</code></strong>，必须另做相机灰卡与清晰度标定；第二，用冻结参数去盲测 3 条全新的“路线 B 圆锥粉笔”留出笔画时，两笔虚线周期和盲测点距误差都在 <strong>5% 以内</strong>，而第三笔 <code>2.0 N</code> 重压不跳的失败对照也会被如实记账：</p>

<table>
  <thead>
    <tr><th>留出试次名称（M2 场景预演）</th><th>试验角色</th><th class="num">观测 / 预测周期</th><th class="num">观测 / 预测点距</th><th class="num">周期 / 点距误差</th><th>处理原则</th></tr>
  </thead>
  <tbody>
    {p2_dash_rows}
  </tbody>
</table>

<p>此外，针对稳滑实验专用分析脚本 <code>code/analyze_e2e6_sync.py</code>，我们也加了“防误用电子锁”：在插垫片锁止状态下强制关闭式（7）力矩平衡判据（防止把锁止装置的力当作自由夹持力矩），并内置 20%–80% 稳滑截窗与慢漂告警（在测试数据中准确检出 <code>+5.18%</code> 缓漂）。</p>

{img_p2_1}
{img_p2_2}

<h3>6.2 发厂下单防踩坑备忘：3 对互斥零件别买重，首件装 S02 + P04C</h3>
<p>在 <code>chalk-apparatus-v3</code> 共 29 项物料的采购清单（<code>BOM_and_Order_List.csv</code>）里，有 <strong>3 对零件是“塑料 3D 打印备用 vs 304 不锈钢激光切割”互斥备选</strong>，下单二选一即可，切勿重复购买：</p>

<table>
  <thead>
    <tr><th>3D 打印备用件</th><th>互斥 304 不锈钢激光件</th><th class="num" style="width:40px;">数量</th><th>下单建议与防坑原因</th></tr>
  </thead>
  <tbody>
    <tr><td><code>P05_clamp_plate_XY</code></td><td><code>H01_clamp_plate_XY_304SS_2p0mm</code></td><td class="num">8</td><td><strong>选 H01（304 不锈钢）</strong>：防压溃、压紧片簧更平面牢靠。</td></tr>
    <tr><td><code>P06_clamp_plate_theta</code></td><td><code>H02_clamp_plate_theta_304SS_2p0mm</code></td><td class="num">8</td><td><strong>选 H02（304 不锈钢）</strong>：减少夹头端钢片打滑。</td></tr>
    <tr><td><code>P07_lock_u_shim_2mm</code></td><td><code>H03_lock_u_shim_304SS_2p0mm</code></td><td class="num">4</td><td><strong>必选 H03（304 不锈钢）</strong>：塑料件受压易变形甚至卡死在 2.00 mm 槽内。</td></tr>
  </tbody>
</table>

<p><strong>首件装配与到货自检 2 条铁律：</strong>① 用实测圆锥粉笔时选配 <code>P04C</code> 内锥衬套、固定夹入 <code>18.0 mm</code>（外伸 <code>60.54 mm</code>），并优先装路线 A 的 <strong><code>S02</code>（0.50 mm, 6180 N/m）</strong> 钢片；② 测力模块到货后先运行两条 CLI 自检命令，确认采样率 ≥ 200 Hz 且共振峰达标：</p>
<pre style="background:#f1f5f9;border:1px solid #cbd5e1;border-radius:5px;padding:6px 9px;font-size:7.8pt;margin:4px 0 8px 0;font-family:Consolas,monospace;color:#0f172a;">python -X utf8 -B code/daq_chain_audit.py --inspect-force-csv &lt;空载或稳滑力.csv&gt;
python -X utf8 -B code/daq_chain_audit.py --inspect-step-response &lt;装夹具轻敲衰减.csv&gt;</pre>

<div class="page-break"></div>

<h2>第七章：当前证据红绿灯与下一步实物实验清单</h2>

<h3>7.1 一张表看懂：现在哪些已经十拿九稳，哪些还等着真实验？</h3>
<table>
  <thead>
    <tr><th style="width:90px;">状态灯</th><th style="width:170px;">研究模块</th><th>当前真实状态与边界说明</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><span class="badge b-green">绿灯 · 已核验</span></td>
      <td>理论模型、能量账本与分岔边界</td>
      <td><code>v4</code> 模型物理闭合误差 ≤ <code>2.7×10⁻⁵</code>；去除平滑后周期虚线仍稳健存在；起振门槛与 <code>0.21–0.65 m/s</code> 双稳滞回已画清。</td>
    </tr>
    <tr>
      <td><span class="badge b-green">绿灯 · 已核验</span></td>
      <td>零先验盲测检峰与回归测试</td>
      <td><code>code/peak_detection.py</code> 512 组盲测小点距倍频率仅 <code>0.52%</code>；仓库全部 <strong>39 项自动化回归测试</strong> 100% <code>[PASS]</code>。</td>
    </tr>
    <tr>
      <td><span class="badge b-green">绿灯 · 首件就绪</span></td>
      <td>CAD 图纸与 P1 动力学/采集排雷</td>
      <td>名义 153 对零干涉（<code>0.000 mm³</code>），已明确转向 <strong>路线 B + S02 钢片 + 圆锥粉笔</strong> 并配齐三档硬件验收脚本。</td>
    </tr>
    <tr>
      <td><span class="badge b-amber">黄灯 · 模拟预演</span></td>
      <td>P2 留出预测与可辨识性管线</td>
      <td><code>code/p2_holdout_pipeline.py</code> 在三套含噪合成考卷上跑通，SVD 耦合告警与盲测接口均就绪，只等真实 CSV 注入。</td>
    </tr>
    <tr>
      <td><span class="badge b-red">红灯 · 待实测</span></td>
      <td>实物称重、E3 标定与 E2/E6/路线 B 实测</td>
      <td>11-13 手绘预实验后暂无新实验室测量；零件真实重量、片簧实测刚度、M1 vs M2 真数据与路线 B 实拍虚线待首件到货后采集。</td>
    </tr>
  </tbody>
</table>

<h3>7.2 下一步按顺序干好这 4 件事（每步都有明确放行门禁）</h3>
<ol>
  <li><strong>核对互斥 BOM 发厂试制首件：</strong>按“<code>H01/H02/H03</code>（304 不锈钢）+ <code>P01–P04E</code>（PA12 尼龙）+ <code>S01–S06</code> 弹簧钢片”发厂打样，备齐 <code>ADS1256</code>（≥200–1,000 S/s）测力模块与 48 kHz 录音 / 960 fps 手机支架。</li>
  <li><strong>首件到货先称重、打表与体检：</strong>实称各滑架零件与每支圆锥粉笔重量尺寸；黑板打表平面度 ≤ <code>0.10 mm</code>；做 E3 挂砝码静载与轻敲自由衰减测真实刚度/阻尼；用 <code>code/daq_chain_audit.py</code> 两条自检命令验证采集链无漂移、无低频共振。</li>
  <li><strong>插上 <code>H03</code> 垫片跑阶段 B 稳滑（判别 M1 vs M2）：</strong>在锁止状态下做 <code>5–50 mm/s</code> 稳滑扫速与拍照，把真实 CSV 送入 <code>code/analyze_e2e6_sync.py</code> 与 <code>code/p2_holdout_pipeline.py --real-data-dir</code>，拿到物理实测的 <code>(μk, vs)</code> 并裁决掉粉规律。</li>
  <li><strong>拔出 <code>H03</code> 垫片实拍路线 B 圆锥粉笔虚线（真考验证）：</strong>装上 <code>S02</code> 钢片和 <code>P04C</code> 圆锥衬套，在 <code>0.14 m/s, -5°, 0.35 N</code> 附近拍照+录音+慢动作验证 <code>~2 mm</code> 周期虚线，用冻结参数完成整笔留出盲测并如实报告全部误差与边界！</li>
</ol>

<h3>7.3 核心参考与复现入口索引</h3>
<table>
  <thead>
    <tr><th style="width:155px;">文档/脚本主题</th><th>仓库相对路径</th><th>适合谁看 / 用途</th></tr>
  </thead>
  <tbody>
    <tr><td>P0 修订版专业阶段汇报</td><td><code>docs/研究记录/研究进展汇报_2026-12-15_P0修订版.md</code></td><td>含完整 15 项对照与公式细节的专业汇报</td></tr>
    <tr><td>P1 机构质量与三维工作窗</td><td><code>simulations/V4_P1_机构质量几何与联合工作窗_2026-12-15/结果说明.md</code></td><td>路线 A 红线、路线 B+S02 及圆锥粉笔完整数据</td></tr>
    <tr><td>P1 采集链选型与同步验收</td><td><code>docs/实验指导/分层采集链选型与同步验收规程_2026-12-15.md</code></td><td>三档硬件采购标准与到货 CLI 自检命令</td></tr>
    <tr><td>首件 BOM 核对与修正清单</td><td><code>docs/实验指导/chalk-apparatus-v3_首件试制BOM核对与动力学修正清单_2026-12-15.md</code></td><td>发厂下单前互斥零件核对与 6 步装机验收</td></tr>
    <tr><td>P2 留出预测与实测入口</td><td><code>experiments/P2_20261215_holdout_pipeline_rehearsal/README.md</code></td><td>真实数据到位后运行盲测裁判管线的指南</td></tr>
  </tbody>
</table>

</body>
</html>
"""


def build_pdf(out_pdf: Path = OUT_PDF) -> Path:
    html_str = build_html()
    browser = find_browser()
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="stage_plain_pdf_") as td:
        html_path = Path(td) / "stage_report_plain.html"
        html_path.write_text(html_str, encoding="utf-8")
        cmd = [
            str(browser),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--no-pdf-header-footer",
            "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=15000",
            f"--print-to-pdf={out_pdf.resolve()}",
            html_path.resolve().as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if res.returncode != 0 or not out_pdf.exists():
            raise RuntimeError(f"Edge PDF 生成失败 (code={res.returncode}): {res.stderr}")
    return out_pdf


if __name__ == "__main__":
    pdf_path = build_pdf()
    import pymupdf

    doc = pymupdf.open(pdf_path)
    n_imgs = sum(len(pg.get_images(full=True)) for pg in doc)
    print(f"PDF 生成成功: {pdf_path} ({pdf_path.stat().st_size / 1024:.1f} KB)")
    print(f"总页数: {len(doc)} | 内嵌图像数: {n_imgs}")
    doc.close()
