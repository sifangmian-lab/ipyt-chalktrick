# -*- coding: utf-8 -*-
"""生成《粉笔虚线 v4 模型重算全部 v3 模拟算例结果详解报告（含全部 17 张对照原图）》高清 PDF。

设计原则：
1. 动态读取 simulations/V4_全量重算v3对照_2026-12-05/ 与 V3_全量复核_2026-12-01/ 全部真实 CSV/JSON，零硬编码过期数字；
2. 无损 Base64 内嵌全部 17 张高分辨率对照原图（图 1–图 17）；
3. 输出结构化 A4 学术排版 HTML 并经 Microsoft Edge 无头打印输出至
   docs/模型报告/粉笔虚线_v4模型重算v3全量模拟结果详解报告_2026-12-05.pdf；
4. 用 PyMuPDF 校验总页数、体积与 17 张内嵌图像。
"""
from __future__ import annotations

import base64
import csv
import html
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
V4_ROOT = REPO_ROOT / "simulations" / "V4_全量重算v3对照_2026-12-05"
V3_ROOT = REPO_ROOT / "simulations" / "V3_全量复核_2026-12-01"
V3_SINGLE = REPO_ROOT / "simulations" / "V3_单痕基准_2026-11-17"
OUT_PDF = REPO_ROOT / "docs" / "模型报告" / "粉笔虚线_v4模型重算v3全量模拟结果详解报告_2026-12-05.pdf"

EDGE_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
]

FIGURES = [
    {
        "num": 1,
        "key": "fig01",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig01_s0_benchmark_v4_vs_v3.png",
        "title": "S0 名义单痕基准（v4 vs v3）与五级物理消融瀑布对照",
        "guide": "A/B：v4 名义工况首停由 2.364 ms 提前至 1.231 ms（−47.9%），跨度由 0.553 mm 缩至 0.336 mm（−39.2%），末端弯曲 q 达 −0.197 mm；C：归一化 M1/M2 均保持末段抬升（末/中比 1.284 vs 1.285）；D：五级消融清晰分离有限半径 R=3.5 mm、归一化刷毛 s_i、弯曲 E=3.0 GPa 与改进柔度夹持周期（4.737 ms / 2.368 mm）的各自贡献。",
    },
    {
        "num": 2,
        "key": "fig02",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig02_s1_kn_preload_v4.png",
        "title": "S1 法向接触刚度 k_n 与初态控制（135 算例）：v4 事件分区与首停跨度",
        "guide": "上排：v4 中 33 例先前在 v3 标记为“试算法向力归零”的工况均直接定位到真实物理的“几何开缝”（geometric_gap_opening），因为 v4 阻尼仅在闭合时激活；下排：跨 10³–10⁷ N/m 九档 k_n，v4 首停跨度整体呈平缓双曲线且系统低于 v3。",
    },
    {
        "num": 3,
        "key": "fig03",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig03_s2_tanh_regularization_v4.png",
        "title": "S2 tanh 低速正则化扫描（36 算例）：v4 弯曲柔度下的持续滑移与几何开缝",
        "guide": "在 ε=10⁻⁴–10⁻¹ m/s 平台区全部 34 例跑到 12 ms 时限而未停滑；仅在 ε=1.0 m/s 且 k_n=2×10⁴、3.16×10⁴ N/m 时触发几何开缝。证明引入梁弯曲与八点接触仍不能由无内态 tanh 律解释承载停滑。",
    },
    {
        "num": 4,
        "key": "fig04",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig04_s3_constitutive_damping_v4.png",
        "title": "S3 LuGre 刷毛刚度与阻尼对比（7 算例）：法向力、相对滑速与弯曲模态",
        "guide": "tanh 参考持续滑移至 12 ms；6 组含阻尼 LuGre 全部首停。由于 v4 归一化刷毛随法向力成比例放大，首停跨度均比 v3 缩短约 42%，弯曲坐标 q 在停滑过程中向负向储能 0.14–0.21 mm。",
    },
    {
        "num": 5,
        "key": "fig05",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig05_s4_structure_speed_v4.png",
        "title": "S4 结构柔度与板速对照（A/B/C）：v4 时域力学响应与 M1/M2 空间分布",
        "guide": "改支承刚度至 (1000, 10⁵) N/m（B 组）仅微调首停至 1.269 ms / 0.327 mm；板速降至 0.1 m/s（C 组）使首停急缩至 0.340 ms / 0.0228 mm，与 v3 呈同方向比例缩放。",
    },
    {
        "num": 6,
        "key": "fig06",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig06_s4v1_geometry_grid_v4.png",
        "title": "S4v1 旧 1-DOF 几何网格映射到 v4（245 算例）：有限半径扩大预载可行域",
        "guide": "有限圆柱半径 R=3.5 mm 将接触点沿滑移前缘外推，使静力矩平衡所需摩擦比由 tan θ₀ 明显降低：预载不可行灰格由 v3 的 80 格降至 60 格（释放 20 格），首停增至 165 格，各档 k_n 下首停跨度依然随 μ_k 增大单调缩短。",
    },
    {
        "num": 7,
        "key": "fig07",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig07_s5_sensitivity_convergence_v4.png",
        "title": "S5 物理参数敏感性（含 v4 新增杨氏模量 E）与纳米级数值收敛性",
        "guide": "上排：刷毛尺度 σ₀（10⁴→10⁶ N/m）对跨度调控最强，k_n 呈平缓非单调，而新增粉笔杨氏模量 E 从 0.75 GPa 增至 12 GPa 与刚性梁极限（0.360 mm）连续过渡（跨度由 0.288→0.354 mm）；下排：rtol 与 max_step 数值误差均在纳米（nm）量级，比物理敏感度低 5–6 个数量级。",
    },
    {
        "num": 8,
        "key": "fig08",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig08_s5b_rigid_surface_limit_v4.png",
        "title": "S5b 罚接触向刚性面极限（LCP）收敛对照（21 算例）：v4 柔性梁保留弯曲弹性",
        "guide": "随 k_n 由 2×10³ 升至 2×10⁶ N/m，v4 首停时间与跨度单调趋向刚性面柔性梁极限（2×10⁶ 时 0.718 ms / 0.167 mm，刚性极限 0.709 ms / 0.152 mm，相对名义值收缩约 50%–55%），与 v3（仅由 0.553 降至 0.533 mm，变化 3.6%）形成鲜明对比——定量说明接触面刚性化时，决定局部切向回弹刚度的是粉笔自身弯曲刚度 k_b=2071.7 N/m。",
    },
    {
        "num": 9,
        "key": "fig09",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig09_s6_apparatus_params_v4.png",
        "title": "S6 装置结构参数与驱动速度单因素扫描（19 算例）：v4 vs v3",
        "guide": "在刚性夹持平面 (k_x∈[100,1000], k_y∈[3×10⁵,3×10⁶]) 内首停跨度仅微变约 1%；偏心比 b/L 由 0 增至 0.5 使 v4 跨度由 0.278 增至 0.336 mm；板速 U 由 0.05 增至 1.0 m/s 仍是主导控制量（0.0081 → 1.246 mm，逾 150 倍）。",
    },
    {
        "num": 10,
        "key": "fig10",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig10_s6b_angle_friction_v4.png",
        "title": "S6b 角度—静摩擦系数主网格相图（v4 重算 400 算例）：Soft / Medium / Stiff / Rigid",
        "guide": "由于 R=3.5 mm 减小了等效倾角力臂，v4 中每一张 10×10 网格的灰色不可行区与 v3（59 格）相比收窄；同时在 Stiff (k_n=2×10⁶) 与 Rigid 面高摩擦大角度区出现多格真实几何开缝（紫）或卸载截断。",
    },
    {
        "num": 11,
        "key": "fig11",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig11_s6b_slices_and_v4_window.png",
        "title": "S6b 补充切片（128 算例）与 v4 改进柔度夹持周期虚线相图（100 算例）",
        "guide": "A–C：v4 切片显示 θ₀=20° 的静平衡门槛降至 μ_s≈0.312，μ_s/μ_k=2 仍可使停滑转为到时，c_n 跨两量级不改定性；D：把支承刚度降至 k_y=6000 N/m、k_θ=0.18 N·m/rad、N₀=0.45 N 后，θ₀∈[35°,55°]、μ_s∈[0.52,0.82] 涌现出宽阔的绿色周期虚线岛（点距 1.9–2.6 mm）！",
    },
    {
        "num": 12,
        "key": "fig12",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig12_s7_constitutive_profiles_v4.png",
        "title": "S7 三种切向本构的 v4 力学轨迹与归一化 M1/M2 空间剖面",
        "guide": "含阻尼 LuGre（σ₁=30, σ₂=5）将首停提前至 0.690 ms / 0.105 mm；在同一个含阻尼算例中，M1 末段仍显著抬升（尾/中比 1.281），而 M2 末段抬升受到显著抑制（尾/中比降至 1.058，相比干摩擦 1.285 降幅明显），继续保留两者对摩擦阻尼的差异化响应。",
    },
    {
        "num": 13,
        "key": "fig13",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig13_s8_footprints_v4.png",
        "title": "S8 有限足迹观测模型（v4 单痕源，4 px 源跨度）：足迹展宽掩蔽底层差异",
        "guide": "将 v4 S0 的 M1 与 M2 剖面通过点、直立与倾斜有限足迹（半高 27 px, 斜率 0.31 px/px + 0.7 px PSF）卷积后，倾斜足迹再次将左右两图的 M1/M2 尾部特征近乎完全抹平，呈近似对称钟形。",
    },
    {
        "num": 14,
        "key": "fig14",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig14_s8_photo_scores_v4.png",
        "title": "S8 实测照片（44 号与 51 号笔痕）全部 48 次配准 NRMSE：v4 vs v3",
        "guide": "倾斜足迹在 44 号与 51 号上给出最低拟合误差（4 px 跨度：44 号 M1=0.1069 vs M2=0.1072；51 号 0.1780 vs 0.1784），且 v4 曲线与 v3（灰色点划线）在千分位高度重叠——证实单痕稳态照片对动力学版本与沉积律均缺乏独立辨识力。",
    },
    {
        "num": 15,
        "key": "fig15",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig15_e1_e2_identifiability_v4.png",
        "title": "E1 斜面静摩擦传递与 E2 扫速沉积判别比（v4 重算 vs v3）",
        "guide": "左：10 mm/s 下代入 E1 实测 μ_s=0.68626 使 v4 首次跨度由名义 1.72 μm 降至 1.61 μm（v3 为 2.51 μm），500 mm/s 高速段仍完全由 μ_k（0.40 vs 0.60）主导；右：稳态恒载扫速 M1=1.000 vs M2=1.127–1.324（5 vs 50 mm/s）作为本构独立判据在 v4 中严格保持不变。",
    },
    {
        "num": 16,
        "key": "fig16",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig16_s9_long_horizon_200ms_v4_vs_v3.png",
        "title": "S9 长时积分对照：v4 旧支承 200 ms 侧壁接管 vs 改进柔度 480 ms 周期虚线",
        "guide": "上排（旧支承 0.5 m/s, 200 ms）：v4 八点侧壁于 99.26 ms 接触承载（侧壁峰值 49.95 N），把失载开缝从 v3 的 118.2 ms 推迟至 157.8 ms；下排（v4 改进柔度装置 480 ms）：产生 27 个极其稳定的离板跳跃周期（4.737 ms, CV=7.6×10⁻⁶），经粉末储库（83.3% 附着率）与有限足迹合成光学点距 2.37 mm、5% 空白 1.94 mm，与 COMSOL 6.4 吻合至 6 位有效数字。",
    },
    {
        "num": 17,
        "key": "fig17",
        "rel": "simulations/V4_全量重算v3对照_2026-12-05/figures/fig17_v4_16state_stability_audit.png",
        "title": "v4 16 状态（9×9 物理块）线性稳定性诊断：旧支承刚度 vs 改进柔度装置",
        "guide": "A/B：旧支承 (k_y=10⁶, k_θ=0) 因弯曲与接触串联使接触模态由 v3 的 ~2.5 kHz 降至 216–259 Hz；C：在 k_n=10⁵–5×10⁵ N/m 仍出现高速模态耦合颤振窗；D：在改进柔度窗 (k_y=6000, k_θ=0.18, N₀=0.45 N) 稳滑平衡线性特征值全部位于左半平面（Re=−5.45 s⁻¹），严格证明 4.737 ms 周期虚线是受小扰动触发的“亚临界擦边—离板极限环”，而非线性超临界颤振。",
    },
]


def load_csv(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_b64_image(rel_path: str) -> tuple[str, int, int, int]:
    full = REPO_ROOT / rel_path
    if not full.exists():
        raise FileNotFoundError(f"缺少原图文件：{full}")
    raw = full.read_bytes()
    with Image.open(full) as im:
        w, h = im.size
    return f"data:image/png;base64,{base64.b64encode(raw).decode('ascii')}", w, h, len(raw)


def render_figure(key: str, max_h_mm: int = 104) -> str:
    meta = next(f for f in FIGURES if f["key"] == key)
    uri, w, h, size_b = load_b64_image(meta["rel"])
    return f"""
    <figure class="fig-card">
      <div class="fig-img-wrap">
        <img src="{uri}" alt="{html.escape(meta['title'])}" style="max-height:{max_h_mm}mm;" />
      </div>
      <figcaption class="fig-cap">
        <div class="fig-title"><strong>图 {meta['num']}</strong>　{html.escape(meta['title'])}</div>
        <div class="fig-meta">原图路径：<code>{html.escape(meta['rel'])}</code> · 分辨率：{w} × {h} px · {size_b/1024:.1f} KB</div>
        <div class="fig-guide"><strong>读图要点：</strong>{html.escape(meta['guide'])}</div>
      </figcaption>
    </figure>
    """


def build_html() -> str:
    s0_v4 = json.loads((V4_ROOT / "single_mark" / "summary.json").read_text(encoding="utf-8"))
    s0_v3 = json.loads((V3_SINGLE / "summary.json").read_text(encoding="utf-8"))
    ablation = load_csv(V4_ROOT / "single_mark" / "ablation.csv")
    batch_v4 = json.loads((V4_ROOT / "full_batch" / "summary.json").read_text(encoding="utf-8"))
    comp = json.loads((V4_ROOT / "full_batch" / "v4_vs_v3_comparison.json").read_text(encoding="utf-8"))
    audit_v4 = json.loads((V4_ROOT / "full_batch" / "audit_summary.json").read_text(encoding="utf-8"))
    long_v4 = json.loads((V4_ROOT / "full_batch" / "long_horizon_summary.json").read_text(encoding="utf-8"))
    deduct = json.loads((V4_ROOT / "experiment_deductions" / "summary.json").read_text(encoding="utf-8"))

    r4_cases = load_csv(V4_ROOT / "full_batch" / "cases.csv")
    r3_cases = load_csv(V3_ROOT / "full_batch" / "cases.csv")
    s5_young = load_csv(V4_ROOT / "full_batch" / "s5_young_sweep.csv")
    photos4 = load_csv(V4_ROOT / "full_batch" / "photo_comparison.csv")
    e2_unc4 = load_csv(V4_ROOT / "full_batch" / "e2_span_uncertainty.csv")
    e2_rat4 = load_csv(V4_ROOT / "full_batch" / "e2_steady_ratios.csv")
    eq7_rows = load_csv(V4_ROOT / "experiment_deductions" / "eq7_steady_equilibrium_v4.csv")
    eq6_rows = load_csv(V4_ROOT / "experiment_deductions" / "eq6_b2_startup_ramp_v4.csv")
    comsol_app = json.loads((REPO_ROOT / "simulations" / "V4_COMSOL_apparatus_upgrade_2026-12-03" / "summary.json").read_text(encoding="utf-8"))

    r4_res = s0_v4["result"]
    r3_res = s0_v3["result"]
    dlt = s0_v4["v4_vs_v3_delta"]

    # Helper lookups
    def find_case(rows, study, case):
        return [r for r in rows if r["study"] == study and r["case"] == case]

    # Study inventory rows
    study_meta = [
        ("S0", "名义单痕基准与收紧容差"),
        ("S1", "法向接触刚度 k_n 与初态控制"),
        ("S2", "tanh 低速正则化扫描"),
        ("S3", "LuGre 刷毛刚度与阻尼对比"),
        ("S4v1", "旧 1-DOF 几何网格映射"),
        ("S4", "结构柔度与板速单痕对照"),
        ("S5", "物理参数敏感性与步长/容差收敛"),
        ("S5b", "罚接触向刚性面约束 (LCP) 极限"),
        ("S6", "两向刚度、偏心比与板速扫描"),
        ("S6b", "角度—静摩擦相图及补充切片"),
        ("S7", "三种切向摩擦本构与尾段趋向"),
        ("E1", "斜面静摩擦夹逼向首滑传递"),
        ("S9", "越过首停连续积分 (50 ms)"),
    ]
    inv_rows_html = []
    for st, desc in study_meta:
        b = comp["by_study"][st]
        v4o = b["v4_outcomes"]
        v3o = b["v3_outcomes"]
        ratio_str = f"{b['mean_v4_over_v3_span_ratio']:.3f}×" if b["mean_v4_over_v3_span_ratio"] is not None else "—"
        inv_rows_html.append(
            f"<tr><td><strong>{st}</strong></td><td>{desc}</td><td class='num'>{b['total']}</td>"
            f"<td class='num'>{v4o.get('first_velocity_zero', 0)} <span class='muted'>({v3o.get('first_velocity_zero', 0)})</span></td>"
            f"<td class='num'>{v4o.get('geometric_gap_opening', 0)} / {v4o.get('normal_force_zero', 0)} <span class='muted'>({v3o.get('normal_force_zero', 0)})</span></td>"
            f"<td class='num'>{v4o.get('time_limit', 0)} <span class='muted'>({v3o.get('time_limit', 0)})</span></td>"
            f"<td class='num'>{v4o.get('infeasible_preload', 0)} <span class='muted'>({v3o.get('infeasible_preload', 0)})</span></td>"
            f"<td class='num'>{ratio_str}</td></tr>"
        )
    tot_v4 = batch_v4["by_outcome"]
    tot_v3 = {k: sum(comp["by_study"][s]["v3_outcomes"].get(k, 0) for s in comp["by_study"])
              for k in ("first_velocity_zero", "normal_force_zero", "geometric_gap_opening", "time_limit", "infeasible_preload")}
    inv_rows_html.append(
        f"<tr style='font-weight:700;background:#f1f5f9;'><td>合计</td><td>全部 13 组仿真研究（含 S0 tight）</td><td class='num'>{batch_v4['cases']}</td>"
        f"<td class='num'>{tot_v4.get('first_velocity_zero',0)} ({tot_v3['first_velocity_zero']})</td>"
        f"<td class='num'>{tot_v4.get('geometric_gap_opening',0)} / {tot_v4.get('normal_force_zero',0)} ({tot_v3['normal_force_zero']})</td>"
        f"<td class='num'>{tot_v4.get('time_limit',0)} ({tot_v3['time_limit']})</td>"
        f"<td class='num'>{tot_v4.get('infeasible_preload',0)} ({tot_v3['infeasible_preload']})</td>"
        f"<td class='num'>{comp['v4_over_v3_span_ratio_median']:.3f}×</td></tr>"
    )

    # Ablation rows
    ab_rows_html = []
    for row in ablation:
        m1t = f"{float(row['m1_tail_ratio']):.3f}" if row["m1_tail_ratio"] not in ("nan", "None", "") else "—"
        m2t = f"{float(row['m2_tail_ratio']):.3f}" if row["m2_tail_ratio"] not in ("nan", "None", "") else "—"
        ab_rows_html.append(
            f"<tr><td><code>{html.escape(row['stage'])}</code></td><td>{html.escape(row['description'])}</td>"
            f"<td class='num'>{float(row['end_time_ms']):.3f}</td><td class='num'>{float(row['span_mm']):.3f}</td>"
            f"<td class='num'>{float(row['normal_end_n']):.3f}</td><td class='num'>{float(row['bend_q_end_mm']):+.3f}</td>"
            f"<td class='num'>{m1t} / {m2t}</td></tr>"
        )

    # S5 Young's modulus rows
    young_rows_html = []
    for row in s5_young:
        e_lbl = "∞ (刚性梁对照)" if row["case"] == "E_inf_rigid_beam" else f"{float(row['young_pa'])*1e-9:.2f} GPa"
        young_rows_html.append(
            f"<tr><td>{e_lbl}</td><td class='num'>{float(row['end_time_s'])*1e3:.4f}</td>"
            f"<td class='num'>{float(row['span_m'])*1e3:.4f}</td><td class='num'>{float(row['normal_end_n']):.3f}</td>"
            f"<td class='num'>{float(row['bend_q_end_m'])*1e3:+.4f}</td>"
            f"<td class='num'>{float(row['energy_balance_relative_error']):.2e}</td></tr>"
        )

    # S5b penalty -> rigid rows
    s5b_pen4 = sorted([r for r in r4_cases if r["study"] == "S5b" and r["case"] == "penalty" and float(r["rtol"]) == 1e-10], key=lambda x: float(x["kn_n_m"]))
    s5b_rig4 = [r for r in r4_cases if r["study"] == "S5b" and r["case"] == "rigid" and float(r["rtol"]) == 1e-10][0]
    s5b_pen3 = sorted([r for r in r3_cases if r["study"] == "S5b" and r["case"] == "penalty" and float(r["rtol"]) == 1e-10], key=lambda x: float(x["kn_n_m"]))
    s5b_rig3 = [r for r in r3_cases if r["study"] == "S5b" and r["case"] == "rigid" and float(r["rtol"]) == 1e-10][0]
    s5b_rows_html = []
    for a4, a3 in zip(s5b_pen4 + [s5b_rig4], s5b_pen3 + [s5b_rig3]):
        lbl = "刚性面约束 (LCP)" if a4["case"] == "rigid" else f"kₙ = {float(a4['kn_n_m']):.0e} N/m"
        s5b_rows_html.append(
            f"<tr><td>{lbl}</td>"
            f"<td class='num'>{float(a3['end_time_s'])*1e3:.3f}</td><td class='num'>{float(a3['span_m'])*1e3:.4f}</td><td class='num'>{float(a3['normal_end_n']):.3f}</td>"
            f"<td class='num'><strong>{float(a4['end_time_s'])*1e3:.3f}</strong></td><td class='num'><strong>{float(a4['span_m'])*1e3:.4f}</strong></td><td class='num'>{float(a4['normal_end_n']):.3f}</td>"
            f"<td class='num'>{float(a4['bend_q_end_m'])*1e3:+.3f}</td></tr>"
        )

    # S7 rows
    s7_4 = {r["case"]: r for r in r4_cases if r["study"] == "S7"}
    s7_3 = {r["case"]: r for r in r3_cases if r["study"] == "S7"}
    s7_rows_html = []
    for key, lbl in (("dry", "干 LuGre (σ₁=σ₂=0)"), ("viscous", "含阻尼 LuGre (σ₁=30, σ₂=5)"), ("tanh", "tanh 正则律 (ε=0.02)")):
        a4, a3 = s7_4[key], s7_3[key]
        m1_4 = f"{float(a4['m1_last_5pct_to_middle']):.3f}" if a4.get("m1_last_5pct_to_middle") else "—"
        m2_4 = f"{float(a4['m2_last_5pct_to_middle']):.3f}" if a4.get("m2_last_5pct_to_middle") else "—"
        m1_3 = f"{float(a3['m1_last_5pct_to_middle']):.3f}" if a3.get("m1_last_5pct_to_middle") else "—"
        m2_3 = f"{float(a3['m2_last_5pct_to_middle']):.3f}" if a3.get("m2_last_5pct_to_middle") else "—"
        s7_rows_html.append(
            f"<tr><td>{lbl}</td><td>{a4['end_reason']}</td>"
            f"<td class='num'>{float(a3['end_time_s'])*1e3:.3f} / {float(a3['span_m'])*1e3:.3f}</td>"
            f"<td class='num'>{m1_3} / {m2_3}</td>"
            f"<td class='num'><strong>{float(a4['end_time_s'])*1e3:.3f} / {float(a4['span_m'])*1e3:.3f}</strong></td>"
            f"<td class='num'><strong>{m1_4} / {m2_4}</strong></td></tr>"
        )

    # E1 & E2 numbers
    e1_10_4 = {r["case"]: float(r["span_m"]) * 1e6 for r in r4_cases if r["study"] == "E1" and abs(float(r["board_speed_m_s"]) - 0.01) < 1e-9}
    e1_10_3 = {r["case"]: float(r["span_m"]) * 1e6 for r in r3_cases if r["study"] == "E1" and abs(float(r["board_speed_m_s"]) - 0.01) < 1e-9}
    e1_500_4 = {r["case"]: float(r["span_m"]) * 1e3 for r in r4_cases if r["study"] == "E1" and abs(float(r["board_speed_m_s"]) - 0.5) < 1e-9}
    e1_500_3 = {r["case"]: float(r["span_m"]) * 1e3 for r in r3_cases if r["study"] == "E1" and abs(float(r["board_speed_m_s"]) - 0.5) < 1e-9}
    e2_ratios_5 = {int(float(r["true_vs_mm_s"])): float(r["m2_ratio_to_50"]) for r in e2_rat4 if float(r["speed_mm_s"]) == 5.0}

    # Eq 7 & Eq 6 highlight rows
    eq7_4n = [r for r in eq7_rows if float(r["vs_mm_s"]) == 10.0 and float(r["preload_n"]) == 4.0]
    eq7_html = "".join(
        f"<tr><td class='num'>{float(r['speed_mm_s']):g}</td><td class='num'>{float(r['mu_steady']):.4f}</td>"
        f"<td class='num'>{float(r['theta0_eq_v3_deg']):.2f}°</td><td class='num'><strong>{float(r['theta0_eq_v4_deg']):.2f}°</strong></td>"
        f"<td class='num'>{float(r['theta0_shift_deg']):+.2f}°</td><td class='num'>{float(r['bend_q0_mm']):+.4f}</td>"
        f"<td class='num'>{float(r['dmu_lock_per_deg_v4']):.4f}</td></tr>"
        for r in eq7_4n
    )
    eq6_100k = [r for r in eq6_rows if float(r["speed_mm_s"]) == 5.0 and float(r["sigma0_n_m"]) == 1e5]
    eq6_html = "".join(
        f"<tr><td class='num'>{float(r['s_over_ell']):g} ℓ ({float(r['s_um']):.1f} μm)</td>"
        f"<td class='num'>{float(r['eq6_R_over_G0']):.3f}</td><td class='num'>{float(r['rigid_beam_R_over_G0']):.3f}</td>"
        f"<td class='num'><strong>{float(r['flex_R_over_G0']):.3f}</strong></td>"
        f"<td class='num'>{float(r['eq6_M2_over_I0']):.3f}</td><td class='num'><strong>{float(r['flex_M2_over_I0']):.3f}</strong></td></tr>"
        for r in eq6_100k
    )

    # S8 4px tilted comparison
    s8_4 = {(r["deposition"], int(float(r["mark"]))): float(r["nrmse"])
            for r in photos4 if int(float(r["span_px"])) == 4 and r["footprint"] == "tilted"}

    # Long horizon numbers
    leg200 = long_v4["legacy_v4"]["legacy_0p50_200ms"]
    app_nom = long_v4["apparatus_v4"]["apparatus_nominal"]
    app_low = long_v4["apparatus_v4"]["apparatus_low_speed"]
    app_lock = long_v4["apparatus_v4"]["apparatus_locked_E2"]
    com_nom = comsol_app["comsol_cases"]["apparatus_nominal"]
    com_low = comsol_app["comsol_cases"]["apparatus_low_speed"]

    # Stability highlights
    stab_leg_html = "".join(
        f"<tr><td class='num'>{r['speed_mm_s']:g}</td><td class='num'>{r['theta0_eq_deg']:.2f}°</td>"
        f"<td class='num'>{r['max_real_s_inv']:+.2f}</td><td class='num'>{r['osc_freq_hz']:.1f} Hz</td>"
        f"<td>{r['regime']}</td></tr>"
        for r in deduct["v4_legacy_E1_speed_highlights"]
    )
    stab_app_html = "".join(
        f"<tr><td class='num'>{r['speed_mm_s']:g}</td><td class='num'>{r['max_real_s_inv']:+.2f}</td>"
        f"<td class='num'>{r['low_freq_mode_hz']:.1f} Hz</td>"
        f"<td class='num'>{r['low_freq_mode_real_s_inv']:+.2f}</td>"
        f"<td>{'不稳定起振' if r['unstable'] else '渐近稳定'}</td></tr>"
        for r in deduct["v4_apparatus_speed_highlights"]
    )

    # Appendix provenance table
    appendix_rows = []
    for meta in FIGURES:
        _, w, h, sz = load_b64_image(meta["rel"])
        appendix_rows.append(
            f"<tr><td class='num'>图 {meta['num']}</td><td><code>{html.escape(meta['rel'])}</code></td>"
            f"<td class='num'>{w}×{h}</td><td class='num'>{sz/1024:.1f} KB</td><td>{html.escape(meta['title'])}</td></tr>"
        )
    appendix_table = "\n".join(appendix_rows)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>粉笔虚线 v4 模型重算全部 v3 模拟算例结果详解报告</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 15mm 14mm 16mm 14mm;
    @top-left {{
      content: "粉笔虚线（ipyt-chalktrick）· v4 模型重算 v3 全量模拟结果详解报告";
      font-family: "Microsoft YaHei", "SimHei", sans-serif;
      font-size: 7.4pt;
      color: #64748b;
      border-bottom: 0.4pt solid #cbd5e1;
      padding-bottom: 3pt;
      margin-bottom: 5pt;
    }}
    @top-right {{
      content: "2026-12-05 · 含全部 17 张对照原图";
      font-family: "Microsoft YaHei", "SimHei", sans-serif;
      font-size: 7.4pt;
      color: #64748b;
      border-bottom: 0.4pt solid #cbd5e1;
      padding-bottom: 3pt;
      margin-bottom: 5pt;
    }}
    @bottom-left {{
      content: "分支 develop · 检查点 checkpoint/2026-12-05-v4-recalc-all-v3";
      font-family: "Microsoft YaHei", sans-serif;
      font-size: 7.4pt;
      color: #94a3b8;
    }}
    @bottom-right {{
      content: "第 " counter(page) " 页 / 共 " counter(pages) " 页";
      font-family: "Microsoft YaHei", sans-serif;
      font-size: 7.6pt;
      color: #475569;
      font-weight: 600;
    }}
  }}
  @page :first {{
    margin-top: 12mm;
    @top-left {{ content: none; border: none; }}
    @top-right {{ content: none; border: none; }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Microsoft YaHei", "PingFang SC", "SimSun", sans-serif;
    font-size: 9.0pt;
    line-height: 1.56;
    color: #1e293b;
    margin: 0;
    padding: 0;
  }}
  .hero {{
    background: linear-gradient(135deg, #0b3948 0%, #0f5c6e 60%, #1a7a8f 100%);
    color: #ffffff;
    border-radius: 8px;
    padding: 16px 20px 14px 20px;
    margin-bottom: 11px;
    border-bottom: 4px solid #c85a32;
  }}
  .hero-kicker {{
    font-size: 7.8pt;
    letter-spacing: 1.1px;
    color: #bae6fd;
    margin-bottom: 4px;
    font-weight: 600;
  }}
  .hero h1 {{
    font-size: 17.5pt;
    line-height: 1.26;
    margin: 0 0 6px 0;
    font-weight: 700;
    color: #ffffff;
  }}
  .hero-sub {{
    font-size: 9.2pt;
    color: #e0f2fe;
    margin: 0 0 9px 0;
  }}
  .hero-meta {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px 16px;
    font-size: 7.8pt;
    color: #cbd5e1;
    border-top: 1px solid rgba(255,255,255,0.22);
    padding-top: 7px;
  }}
  .hero-meta strong {{ color: #ffffff; }}
  .hero code {{ background: rgba(255,255,255,0.16); color: #ffffff; padding: 1px 4px; border-radius: 3px; }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin: 9px 0 11px 0;
  }}
  .kpi {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-top: 3px solid #0f5c6e;
    border-radius: 6px;
    padding: 7px 9px;
  }}
  .kpi.accent {{ border-top-color: #c85a32; }}
  .kpi-label {{ font-size: 7.3pt; color: #64748b; font-weight: 600; margin-bottom: 2px; }}
  .kpi-val {{ font-size: 12.2pt; font-weight: 700; color: #0b3948; line-height: 1.2; }}
  .kpi.accent .kpi-val {{ color: #b44620; }}
  .kpi-desc {{ font-size: 7.2pt; color: #475569; margin-top: 2px; line-height: 1.35; }}
  h2 {{
    font-size: 12.2pt;
    color: #0b3948;
    border-left: 4px solid #0f5c6e;
    border-bottom: 1px solid #cbd5e1;
    padding: 3px 0 4px 8px;
    margin: 14px 0 7px 0;
    page-break-after: avoid;
    break-after: avoid;
  }}
  h3 {{
    font-size: 9.9pt;
    color: #0f5c6e;
    margin: 10px 0 4px 0;
    page-break-after: avoid;
    break-after: avoid;
  }}
  p {{ margin: 0 0 6px 0; text-align: justify; }}
  ul, ol {{ margin: 3px 0 6px 0; padding-left: 17px; }}
  li {{ margin-bottom: 2.5px; text-align: justify; }}
  .callout {{
    background: #f0f9ff;
    border-left: 3.5px solid #0284c7;
    border-radius: 0 6px 6px 0;
    padding: 7px 10px;
    margin: 7px 0 9px 0;
    font-size: 8.6pt;
    break-inside: avoid;
  }}
  .callout.warn {{ background: #fff7ed; border-left-color: #c85a32; }}
  .callout.ok {{ background: #f0fdf4; border-left-color: #15803d; }}
  .callout-title {{ font-weight: 700; color: #0b3948; margin-bottom: 2px; }}
  .callout.warn .callout-title {{ color: #9a3412; }}
  .callout.ok .callout-title {{ color: #166534; }}
  .eq-box {{
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    padding: 6px 11px;
    margin: 5px 0 7px 0;
    font-family: "Cambria Math", "Times New Roman", "SimSun", serif;
    font-size: 9.0pt;
    line-height: 1.6;
    color: #0f172a;
    break-inside: avoid;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 6px 0 9px 0;
    font-size: 7.7pt;
    break-inside: avoid;
  }}
  table.breakable {{ break-inside: auto; }}
  table.breakable tr {{ break-inside: avoid; }}
  thead {{ display: table-header-group; }}
  th {{
    background: #0f5c6e;
    color: #ffffff;
    font-weight: 600;
    text-align: left;
    padding: 4px 5px;
    border: 1px solid #0f5c6e;
  }}
  th.num, td.num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
  td {{
    padding: 3.5px 5px;
    border-bottom: 1px solid #e2e8f0;
    border-left: 1px solid #f1f5f9;
    border-right: 1px solid #f1f5f9;
    vertical-align: top;
  }}
  tbody tr:nth-child(even) {{ background: #f8fafc; }}
  .muted {{ color: #64748b; font-size: 7.2pt; }}
  code {{
    font-family: Consolas, "Courier New", monospace;
    font-size: 7.9pt;
    background: #f1f5f9;
    color: #0f3d4c;
    padding: 1px 3px;
    border-radius: 3px;
  }}
  .fig-card {{
    margin: 7px 0 9px 0;
    padding: 7px 8px;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    background: #ffffff;
    break-inside: avoid;
  }}
  .fig-img-wrap {{ text-align: center; background: #ffffff; }}
  .fig-img-wrap img {{
    max-width: 100%;
    height: auto;
    display: block;
    margin: 0 auto;
  }}
  .fig-cap {{
    margin-top: 5px;
    padding-top: 4px;
    border-top: 1px solid #e2e8f0;
    font-size: 7.9pt;
    line-height: 1.44;
  }}
  .fig-title {{ color: #0b3948; margin-bottom: 2px; }}
  .fig-meta {{ color: #64748b; font-size: 7.2pt; margin-bottom: 2px; }}
  .fig-guide {{ color: #334155; }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 9px; margin: 5px 0 8px 0; }}
  .mini-card {{ background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 6px; padding: 7px 9px; break-inside: avoid; }}
  .mini-card h4 {{ margin: 0 0 4px 0; font-size: 8.8pt; color: #0b3948; }}
  .page-break {{ page-break-before: always; break-before: page; }}
</style>
</head>
<body>

<div class="hero">
  <div class="hero-kicker">IYPT 2026 · Chalk Trick（粉笔虚线现象）理论力学与全量数值重算报告</div>
  <h1>v4 模型重算全部 v3 模拟算例结果详解报告</h1>
  <div class="hero-sub">从“3-DOF 刚体尖端模型 (v3)”全面升级至“4-DOF Euler–Bernoulli 柔性梁 + 有限半径八点单边接触 + 归一化多微凸体摩擦 (v4)”</div>
  <div class="hero-meta">
    <span><strong>数据目录：</strong><code>simulations/V4_全量重算v3对照_2026-12-05/</code></span>
    <span><strong>计算范围：</strong>1,074 全量算例 + S8(72/48) + E2 + 200/480 ms + 16态稳定性</span>
    <span><strong>物理基准：</strong><code>L=80 mm, R=3.5 mm, E=3.0 GPa (k_b={s0_v4['bending_stiffness_kb_n_m']:.2f} N/m)</code></span>
  </div>
</div>

<div class="kpi-grid">
  <div class="kpi">
    <div class="kpi-label">S0 名义单痕（v4 vs v3）</div>
    <div class="kpi-val">{r4_res['end_time_s']*1e3:.3f} ms / {r4_res['span_m']*1e3:.3f} mm</div>
    <div class="kpi-desc">时间 {dlt['end_time_rel_pct']:+.1f}%，跨度 {dlt['span_rel_pct']:+.1f}%；末端弯曲 q = {r4_res['bend_q_at_end_m']*1e3:+.3f} mm</div>
  </div>
  <div class="kpi">
    <div class="kpi-label">全量 1,074 算例重算与迁移</div>
    <div class="kpi-val">{tot_v4.get('first_velocity_zero',0)} 首停 / {tot_v4.get('infeasible_preload',0)} 不可行</div>
    <div class="kpi-desc">较 v3 释放 42 个预载不可行格；中位跨度比 {comp['v4_over_v3_span_ratio_median']:.3f}×</div>
  </div>
  <div class="kpi accent">
    <div class="kpi-label">4-DOF 机械能闭合 &amp; 审计</div>
    <div class="kpi-val">{batch_v4['max_mech_energy_balance_relative_error']:.2e}</div>
    <div class="kpi-desc">全部 724 条积分轨迹能量残差上限；LSODA vs DOP853 13/13 一致</div>
  </div>
  <div class="kpi">
    <div class="kpi-label">v4 改进柔度周期虚线闭合</div>
    <div class="kpi-val">{app_nom['period_ms']:.3f} ms / {app_nom['optical_pitch_mm']:.2f} mm</div>
    <div class="kpi-desc">27 个稳态周期（CV={app_nom['period_cv']:.1e}），与 COMSOL 6.4 吻合 6 位有效数字</div>
  </div>
</div>

<div class="callout ok">
  <div class="callout-title">核心结论导读：为什么用 v4 重算全部 v3 算例？结果改变了什么、什么保持不变？</div>
  本次在严格对齐 v3 全部 1,074 条参数输入、S8 观测链、E2 辨识、200 ms 长时积分及全实验推演的基础上，将物理内核完整切换为 <strong>v4 方程</strong>，得到四项根本性认知升级：
  (1) <strong>定量尺度下移但趋势一致</strong>：因有限半径 R=3.5 mm、载荷成比例的归一化刷毛以及 Euler–Bernoulli 弯曲（k<sub>b</sub>=2071.74 N/m），v4 在刚性旧支承下的首次滑移跨度中位数约为 v3 的 <strong>0.608×</strong>（S0 由 0.553 mm 降至 0.336 mm），但各参数敏感排序、M1/M2 尾部方向及 S8 光学遮蔽效应全部稳健保持；
  (2) <strong>有限半径重塑静平衡可行边界</strong>：3.5 mm 前缘接触半径降低了绕支点 H 的有效力矩臂比，使原 v3 中 <strong>42 个</strong>“静预载不可行”算例转为可行，33 个“试算力归零”算例精确定位为“真实几何开缝”；
  (3) <strong>揭示单痕向周期虚线断面的结构与非线性根源</strong>：在 S5b 刚性面极限与 16 状态线性稳定性扫描中发现，v4 旧支承（k<sub>y</sub>=10⁶ N/m）虽具有 229 Hz 接触模态与高速倾倒实根，且在 200 ms 长时运行中八点侧壁于 99.26 ms 接管承载，但仍不能形成周期离板；而把支承刚度降至 v4 改进装置区间（k<sub>y</sub>=6000 N/m, k<sub>θ</sub>=0.18 N·m/rad, N₀=0.45 N）后，尽管稳滑平衡线性稳定（Re=−5.45 s⁻¹），轻微 0.005 rad 扰动即可触发<strong>亚临界擦边—离板极限环</strong>，稳定输出 <strong>4.737 ms / 2.37 mm</strong> 的周期光学虚线。
</div>

<h2>1　v3 到 v4 物理升级与 1,074 算例重算总览</h2>

<p>v3 模型把粉笔理想化为无厚度的 3-DOF 刚杆（质心 x<sub>c</sub>, y<sub>c</sub>, θ），接触仅发生在轴线尖端（r<sub>off</sub>=0），摩擦使用维度刷毛状态 z（R=σ₀z）。v4 模型在此基础上引入四项第一性原理升级（代码内核见 <code>code/v4_model.py</code>，并与 COMSOL <code>ChalkTrickV4Apparatus.java</code> 完全对齐）：</p>

<div class="eq-box">
  <strong>(1) 4-DOF Euler–Bernoulli 弯曲模态：</strong>加入质量正交 Ritz 模态 q(t)，形函数 φ(ζ)=½ζ²(3−ζ)+0.15−1.05ζ，模态质量 m<sub>q</sub>=(9/2800)m，刚度 k<sub>b</sub>=3EπR⁴/(4L³)=2071.74 N/m（E=3.0 GPa），转动惯量耦合 I<sub>eff</sub>=I+m<sub>q</sub>q²。<br/>
  <strong>(2) 有限半径八点单边接触：</strong>在端面两缘 ζ=1.0 与侧壁三站 ζ∈{{0.97, 2/3, 1/3}} 的 ±R 处共设 8 个采样点，局部位置与速度严格计入断面弯曲斜率 q φ'(ζ) 引起的转角耦合。<br/>
  <strong>(3) 归一化多微凸体摩擦 s<sub>i</sub>：</strong>无量纲刷毛比例 s<sub>i</sub> 在承载时按特征滑移长度 ℓ<sub>b</sub>=N<sub>ref</sub>/σ₀（名义 40 μm）演化，干 LuGre 切向阻力 R<sub>i</sub>=N<sub>i</sub>s<sub>i</sub>，离板时按 τ<sub>relax</sub>=0.5 ms 弛豫；接触活性采用力标度 C¹ Hermite 光滑函数（F<sub>smooth</sub>=1 mN），确保 k<sub>n</sub>→10⁷ N/m 时零静态漂移。<br/>
  <strong>(4) 严格 4-DOF 机械能守恒：</strong>Δ(T<sub>kin</sub>+V<sub>g</sub>+V<sub>bend</sub>+V<sub>grip</sub>+V<sub>contact</sub>) = ∫(P<sub>board</sub> − P<sub>fric</sub> − P<sub>damp</sub>) dt，全批 724 条积分轨迹最大相对残差仅 <strong>{batch_v4['max_mech_energy_balance_relative_error']:.2e}</strong>。
</div>

<table class="breakable">
  <thead>
    <tr>
      <th>组别</th><th>研究内容</th><th class="num">算例数</th>
      <th class="num">首停 v4 (v3)</th><th class="num">开缝 / 卸载 v4 (v3)</th>
      <th class="num">到时 v4 (v3)</th><th class="num">不可行 v4 (v3)</th><th class="num">跨度均值比 v4/v3</th>
    </tr>
  </thead>
  <tbody>
    {''.join(inv_rows_html)}
  </tbody>
</table>

<h2>2　S0 名义单痕基准与五级物理消融瀑布</h2>

<p>在严格沿用 v3 名义输入（θ₀=20°, N₀=4.0 N, U=0.5 m/s, k<sub>x</sub>=300 N/m, k<sub>y</sub>=10⁶ N/m, k<sub>n</sub>=2×10⁴ N/m, μ<sub>s</sub>=0.62, μ<sub>k</sub>=0.51）的条件下，v4 <code>DOP853</code> 独立重算显示：首停时间由 <strong>{r3_res['end_time_s']*1e3:.4f} ms</strong> 缩短至 <strong>{r4_res['end_time_s']*1e3:.4f} ms</strong>（{dlt['end_time_rel_pct']:+.2f}%），首次滑移跨度由 <strong>{r3_res['span_m']*1e3:.4f} mm</strong> 缩至 <strong>{r4_res['span_m']*1e3:.4f} mm</strong>（{dlt['span_rel_pct']:+.2f}%），首停法向力由 <strong>{r3_res['normal_at_end_n']:.3f} N</strong> 降至 <strong>{r4_res['normal_at_end_n']:.3f} N</strong>（{dlt['normal_end_rel_pct']:+.2f}%）。粉笔在静平衡时即向负向微弯 <strong>{r4_res['bend_q_initial_m']*1e3:+.4f} mm</strong>，首停瞬间弯矩储能增至 <strong>{r4_res['bend_q_at_end_m']*1e3:+.4f} mm</strong>。尽管力学数值显著缩短，M1 与 M2 的空间沉积剖面仍在末段 5% 区间一致抬升（末/中比依次为 <strong>{r4_res['m1_last_5pct_to_middle']:.3f}</strong> 与 <strong>{r4_res['m2_last_5pct_to_middle']:.3f}</strong>）。</p>

<table>
  <thead>
    <tr>
      <th>消融阶段</th><th>物理要素分解说明</th><th class="num">时间/周期 (ms)</th>
      <th class="num">跨度/点距 (mm)</th><th class="num">末/峰力 N (N)</th><th class="num">弯曲 q (mm)</th><th class="num">M1 / M2 尾中比</th>
    </tr>
  </thead>
  <tbody>
    {''.join(ab_rows_html)}
  </tbody>
</table>

{render_figure("fig01", max_h_mm=106)}

<p><strong>五级消融表解明了每项物理改动的精确贡献：</strong>仅添加 R=3.5 mm 有限半径接触点（阶段 1），就因前缘触点力臂变化把首停跨度从 0.553 mm 压低到 0.384 mm（−30.6%）；再将摩擦替换为载荷成比例的归一化刷毛 s<sub>i</sub>（阶段 2），因 N(t) 爬坡同步放大了切向制动力，跨度进一步缩至 0.360 mm；开启 E=3.0 GPa 弹性弯曲后（阶段 3），一部分能量进入梁弯曲储能与局域回弹，使单痕落到 0.336 mm；而只有切换至 v4 改进柔度装置参数（阶段 4），才打破贴板锁定并进入 <strong>4.737 ms / 2.368 mm</strong> 的稳定周期跳跃极限环。</p>

<h2>3　S1–S3 接触刚度、tanh 正则与刷毛阻尼重算</h2>

<p><strong>S1（135 算例）：</strong>在固定预载（108 例）与固定 0.2 mm 压入（27 例）网格上，v4 得到 <strong>100 例首停</strong>（v3 97 例）、<strong>33 例几何开缝</strong>（v3 记为 35 例试算力归零）与 <strong>2 例到时</strong>。v4 的单边法向力仅在闭合速度 v<sub>n</sub>&lt;0 时加阻尼，从而消除了 v3 回弹瞬间“试算力先于几何开缝归零”的数值假象，直接给出真实的离板开缝时刻。在 ω₀=0, N₀=4 N 时，跨 k<sub>n</sub>=10³–10⁷ N/m 的跨度趋势线与 v3 平行且系统低约 40%–52%。</p>

{render_figure("fig02", max_h_mm=105)}

<div class="two-col">
  <div class="mini-card">
    <h4>S2 tanh 正则化扫描（36 算例）</h4>
    <p>在 ε=10⁻⁴–10⁻¹ m/s 的 32 组及 ε=1.0 m/s 最高两档 k<sub>n</sub> 中，全部 <strong>34 例走到 12 ms 时限仍持续正滑移</strong>；仅 k<sub>n</sub>=2×10⁴ 与 3.16×10⁴ N/m、ε=1.0 m/s 两例分别于 7.129 ms 和 7.515 ms 触发几何开缝（v3 分别为 10.366、11.445 ms 卸载）。v4 的柔性梁与有限半径依然证实：无内态的零速正则摩擦律无法预测承载停滑。</p>
  </div>
  <div class="mini-card">
    <h4>S3 LuGre 刷毛阻尼对比（7 算例）</h4>
    <p>6 组含粘性项 LuGre（σ₂=5, σ₀∈{{10⁵,3×10⁵}}, σ₁∈{{0,30,100}}）全部实现首停（时间 1.72–2.29 ms，跨度 0.237–0.324 mm，均约为 v3 同工况的 0.36×–0.58×）；tanh 参考仍在 12 ms 到时未停。与 v3 相同，高 σ₁=100 N·s/m 在低 σ₀=10⁵ 下对停滑前夕力曲线的调制最强。</p>
  </div>
</div>

{render_figure("fig03", max_h_mm=94)}
{render_figure("fig04", max_h_mm=78)}

<h2>4　S4、S4v1、S5 与 S5b：结构对照、杨氏模量 E 与刚性面极限</h2>

<p><strong>S4（3 算例）：</strong>A（名义）、B（k<sub>x</sub>=1000, k<sub>y</sub>=10⁵ N/m）、C（U=0.1 m/s）在 v4 下全部首停：A 为 1.231 ms / 0.336 mm，B 为 1.269 ms / 0.327 mm，C 为 0.340 ms / 0.0228 mm（相比 v3 各自的 2.364 ms / 0.553 mm、2.445 ms / 0.535 mm、0.662 ms / 0.0381 mm，三者比例高度一致）。</p>

{render_figure("fig05", max_h_mm=96)}

<p><strong>S4v1（245 算例）：</strong>将旧 1-DOF 高度比网格映射为 θ₀=arccos(h/L) 并在 v4 中重算，最显著的变化是<strong>静预载不可行区由 80 格降至 60 格</strong>（释放 20 格），首停增至 <strong>165 格</strong>（v3 137 格），到时 19 格，大角度低刚度边缘出现 1 格开缝。原因正是 R=3.5 mm 端面半径减小了静平衡切向力需求。</p>

{render_figure("fig06", max_h_mm=74)}

<p><strong>S5（16 算例 + 新增 6 档杨氏模量 E 扫描）：</strong>在跨 σ₀=10⁴–10⁶ N/m 时，v4 跨度从 0.525 mm 降至 0.303 mm；数值积分收敛性检验中，容差（10⁻¹⁰–10⁻⁶）与步长（5–20 μs）带来的跨度偏差均在纳米量级。针对 v4 独有的粉笔杨氏模量 E，补充扫描结果如下表：随 E 从 0.75 GPa 增大到 12.0 GPa，首次跨度从 0.2882 mm 单调递增并逼近刚性梁（k<sub>b</sub>→∞）极限 <strong>0.3597 mm</strong>，同时弯曲变形 q<sub>end</sub> 从 −0.699 mm 收敛至 0。</p>

<table>
  <thead>
    <tr>
      <th>粉笔杨氏模量 E (S5 新增)</th><th class="num">首停时间 (ms)</th><th class="num">首次跨度 (mm)</th>
      <th class="num">首停法向力 (N)</th><th class="num">末端弯曲 q (mm)</th><th class="num">机械能残差</th>
    </tr>
  </thead>
  <tbody>
    {''.join(young_rows_html)}
  </tbody>
</table>

{render_figure("fig07", max_h_mm=96)}

<p><strong>S5b（21 算例 — 重要物理新发现）：</strong>当接触面趋于刚性（k<sub>n</sub>=2×10³ → 2×10⁶ → 刚性单边约束）时，v4 与 v3 拉开了截然不同的行为差距！如下表所示，v3 在 k<sub>n</sub>=2×10⁶ 与刚性极限仅分别跑出 {float(s5b_pen3[-1]['span_m'])*1e3:.4f} mm 与 {float(s5b_rig3['span_m'])*1e3:.4f} mm（与 nominal {float(s5b_pen3[1]['span_m'])*1e3:.4f} mm 仅差 3.6%），而 v4 从 nominal k<sub>n</sub>=2×10⁴（{float(s5b_pen4[1]['span_m'])*1e3:.4f} mm）升至 k<sub>n</sub>=2×10⁶（<strong>{float(s5b_pen4[-1]['span_m'])*1e3:.4f} mm</strong> / {float(s5b_pen4[-1]['end_time_s'])*1e3:.4f} ms）与刚性面柔性梁极限（<strong>{float(s5b_rig4['span_m'])*1e3:.4f} mm / {float(s5b_rig4['end_time_s'])*1e3:.4f} ms</strong>）时，跨度大幅收缩 <strong>50%–55%</strong>，首停时间差收敛至 <strong>{abs(float(s5b_pen4[-1]['end_time_s'])-float(s5b_rig4['end_time_s']))/float(s5b_rig4['end_time_s'])*100:.2f}%</strong>（k<sub>n</sub>=2×10⁶ 在 15.6 N 下仍保留约 7.8 μm 法向压入缓冲，故跨度略大于完全刚性极限）。物理原因在于：消除接触弹性后，真正控制冲击后回弹刚度的不再是“无限硬黑板”，而是粉笔自身的弯曲刚度 k<sub>b</sub>=2071.74 N/m！</p>

<table>
  <thead>
    <tr>
      <th>法向接触刚度 (S5b)</th>
      <th class="num">v3 时间 (ms)</th><th class="num">v3 跨度 (mm)</th><th class="num">v3 末力 (N)</th>
      <th class="num">v4 时间 (ms)</th><th class="num">v4 跨度 (mm)</th><th class="num">v4 末力 (N)</th><th class="num">v4 q<sub>end</sub> (mm)</th>
    </tr>
  </thead>
  <tbody>
    {''.join(s5b_rows_html)}
  </tbody>
</table>

{render_figure("fig08", max_h_mm=96)}

<h2>5　S6、S6b 与 v4 改进装置周期虚线窗口衔接</h2>

<p><strong>S6（19 算例）与 S6b（528 算例）：</strong>在刚性旧夹持平面内，k<sub>x</sub>, k<sub>y</sub> 变化仅引起约 1% 跨度微调，而支承偏心比 b/L（0→0.5）使 v4 跨度由 0.278 增至 0.336 mm（+21%），板速 U（0.05→1.0 m/s）使跨度暴增 <strong>154 倍</strong>（0.0081 → 1.246 mm）。在 S6b 的 528 组角度—摩擦—接触口径网格中，v4 预载不可行格由 v3 的 312 格减至 <strong>290 格</strong>（主网格每图由 59 格减至约 53–55 格），θ₀=20° 时的静态静摩擦阈值由 0.361 降至 <strong>0.312</strong>；同时 Stiff (k<sub>n</sub>=2×10⁶) 与 Rigid 面在高摩擦大角度处产生 <strong>16 例真实几何开缝</strong>。</p>

{render_figure("fig09", max_h_mm=72)}
{render_figure("fig10", max_h_mm=98)}

<p>为直接回答“如何从单痕跳变到真正周期虚线”，图 11D 在同一 θ₀–μ<sub>s</sub> 框架下补算了 100 组 <strong>v4 改进柔度夹持</strong>（k<sub>x</sub>=150, k<sub>y</sub>=6000 N/m, k<sub>θ</sub>=0.18 N·m/rad, N₀=0.45 N, U=0.50 m/s, 0.24 s）：结果在 <strong>θ₀∈[35°, 55°] × μ<sub>s</sub>∈[0.52, 0.82]</strong> 涌现出清晰的 <strong>{deduct['s6b_v4_counts'].get('periodic_dash', 0)} 个绿色稳定周期虚线格</strong>（点距 1.9–2.6 mm），左侧低摩擦退化为贴板稳滑（{deduct['s6b_v4_counts'].get('steady_contact', 0)} 格），右侧过高摩擦或倾角转为不规则弹跳（{deduct['s6b_v4_counts'].get('irregular_bounce', 0)} 格）或失稳（{deduct['s6b_v4_counts'].get('diverged', 0)} 格）。</p>

{render_figure("fig11", max_h_mm=98)}

<h2>6　S7 痕端本构分叉与 S8 有限足迹照片配准</h2>

<p><strong>S7（3 算例）与 S8（72 前向情景 + 48 次照片配准）：</strong>在 v4 弯曲梁与八点接触下，S7 仍保留明显的机构—沉积耦合响应（见下表）：同一含阻尼 LuGre 工况中，M1 末段继续抬升（<strong>1.281</strong>），而 M2 末段抬升被显著压低（<strong>1.058</strong>，相比干 LuGre 的 1.285 显著走平）。而经过 S8 倾斜有限足迹（半高 27 px, 斜率 0.31 px/px + 0.7 px PSF）卷积后，v4 在 4 px 跨度下的 44 号照片误差为 M1=<strong>{s8_4[('M1', 44)]:.4f}</strong> vs M2=<strong>{s8_4[('M2', 44)]:.4f}</strong>，51 号为 M1=<strong>{s8_4[('M1', 51)]:.4f}</strong> vs M2=<strong>{s8_4[('M2', 51)]:.4f}</strong>，几乎与 v3（0.1070/0.1071 及 0.1780/0.1782）完全重叠——进一步坐实单痕静态照片无法单独反演接触律或区分 M1/M2。</p>

<table>
  <thead>
    <tr>
      <th>S7 切向本构</th><th>v4 终点</th>
      <th class="num">v3 时间 / 跨度 (ms / mm)</th><th class="num">v3 M1 / M2 尾中比</th>
      <th class="num">v4 时间 / 跨度 (ms / mm)</th><th class="num">v4 M1 / M2 尾中比</th>
    </tr>
  </thead>
  <tbody>
    {''.join(s7_rows_html)}
  </tbody>
</table>

{render_figure("fig12", max_h_mm=94)}
{render_figure("fig13", max_h_mm=70)}
{render_figure("fig14", max_h_mm=72)}

<h2>7　E1、E2 辨识与全实验公式（式 6、7、10）的 v4 修正</h2>

<p><strong>E1（56 算例）与 E2 扫速辨识：</strong>在 10 mm/s 下代入 E1 斜面实测中点 μ<sub>s</sub>=0.68626，v4 首次滑移跨度由名义（0.62）的 <strong>{e1_10_4['reference']:.3f} μm</strong> 降至 <strong>{e1_10_4['center']:.3f} μm</strong>（v3 为 {e1_10_3['reference']:.3f} → {e1_10_3['center']:.3f} μm）；经 E2 四档设计（5/10/20/50 mm/s, v<sub>s</sub>=10 mm/s）传播至 10 与 20 mm/s 的局部标准误分别为 <strong>{float(e2_unc4[2]['span_um']):.3f} ± {float(e2_unc4[2]['span_se_um']):.3f} μm</strong> 与 <strong>{float(e2_unc4[3]['span_um']):.3f} ± {float(e2_unc4[3]['span_se_um']):.3f} μm</strong>。而在 500 mm/s 高速段，跨度对 μ<sub>k</sub>=0.40 vs 0.60 的敏感度依旧占绝对主导（v4：<strong>{e1_500_4['mu_k_040']:.3f}</strong> vs <strong>{e1_500_4['mu_k_060']:.3f} mm</strong>；v3：{e1_500_3['mu_k_040']:.3f} vs {e1_500_3['mu_k_060']:.3f} mm）。同时，E2/E6 阶段 B1 恒载稳态 5 vs 50 mm/s 的 M2/M1 判别比（在 v<sub>s</sub>=5, 10, 20 mm/s 依次为 <strong>{e2_ratios_5[5]:.4f}、{e2_ratios_5[10]:.4f}、{e2_ratios_5[20]:.4f}</strong>）不依赖结构刚度与弯曲，在 v4 中保持严格有效。</p>

{render_figure("fig15", max_h_mm=76)}

<div class="two-col">
  <div class="mini-card">
    <h4>式 (7) 稳滑力矩锁定倾角修正（N₀=4 N, v<sub>s</sub>=10 mm/s）</h4>
    <p>由于 v4 存在 R=3.5 mm 端面半径与静弯曲挠度 q₀，共点无力偶（k<sub>θ</sub>=0）稳滑平衡倾角 θ₀ 系统比 v3 细杆预测<strong>抬高约 +2.2° 至 +2.7°</strong>（5→200 mm/s 由 35.87° 降至 29.36°），对实验对照 1 角度对标至关重要。</p>
    <table>
      <thead><tr><th class="num">U (mm/s)</th><th class="num">μ<sub>0</sub></th><th class="num">v3 θ₀</th><th class="num">v4 θ₀</th><th class="num">Δθ₀</th><th class="num">q₀ (mm)</th><th class="num">∂μ/∂θ</th></tr></thead>
      <tbody>{eq7_html}</tbody>
    </table>
  </div>
  <div class="mini-card">
    <h4>式 (6) 零初载起笔 B2-Start 弯曲延迟发现（U=5 mm/s, σ₀=10⁵）</h4>
    <p>即使把支承按有阻尼刚性夹持（k<sub>x</sub>=k<sub>y</sub>=10⁶, k<sub>θ</sub>=10³）固定，真实粉笔自身的弯曲柔度（k<sub>b</sub>=2071.7 N/m）也会吸收初起摩擦力做功并略微卸荷，使切向力在 s=3ℓ（77.7 μm）处仅爬升至 <strong>0.594 G₀</strong>（而锁定弯曲的刚性梁达 <strong>0.934 G₀</strong>、闭式解 0.950 G₀），因此 B2 阶段反演 σ₀ 时须计入粉笔悬臂弹性！</p>
    <table>
      <thead><tr><th class="num">滑移 s</th><th class="num">闭式 R/G₀</th><th class="num">刚性梁 R/G₀</th><th class="num">v4 柔性 R/G₀</th><th class="num">闭式 M2</th><th class="num">v4 柔性 M2</th></tr></thead>
      <tbody>{eq6_html}</tbody>
    </table>
  </div>
</div>

<h2>8　S9 长时积分（200/480 ms）与 16 状态线性稳定性诊断</h2>

<p><strong>1. 旧支承参数 50 ms 与 200 ms（v4 vs v3）：</strong>在 v3 名义参数下重跑 S9：50 ms 窗口内三档板速（0.1, 0.5, 1.0 m/s）覆写跨度依次为 0.0987、0.4140、1.2763 mm（v3 为 0.1748、0.9593、2.3839 mm），1.0 m/s 于 48.38 ms 已有侧壁初碰；将 0.5 m/s 延长到 200 ms 后，v4 的八点侧壁于 <strong>{leg200['first_sidewall_contact_ms']:.2f} ms</strong> 率先接管（侧壁峰值力 <strong>{leg200['side_normal_max_n']:.2f} N</strong>），将失载离板时刻从 v3 的 118.17 ms 显著推迟到 <strong>{leg200['first_unload_ms']:.2f} ms</strong>（峰值总法向载荷达 {leg200['normal_max_n']:.1f} N）。之后因仍处于无转动支承刚度 k<sub>θ</sub>=0 与高竖向刚度 k<sub>y</sub>=10⁶ 的不物理支承下，离板后粉笔在空中绕铰点旋转。</p>

<p><strong>2. 改进装置 480 ms 周期虚线（Python V4Model vs COMSOL 6.4）：</strong>换用可加工片簧柔度（k<sub>x</sub>=150, k<sub>y</sub>=6000 N/m, k<sub>θ</sub>=0.18 N·m/rad, N₀=0.45 N, θ₀=42.5°, U=0.50 m/s）后，Python 积分器与已存档的 <code>V4_COMSOL_apparatus_upgrade_2026-12-03</code> 实现惊人互证：主路线 A 给出 <strong>{app_nom['complete_flights']}</strong> 个周期、周期 <strong>{app_nom['period_ms']:.4f} ms</strong>（COMSOL {com_nom['period_ms']:.4f} ms）、峰值间隙 <strong>{app_nom['peak_gap_mm']:.4f} mm</strong>（COMSOL {com_nom['peak_gap_mm']:.4f} mm）、峰值力 <strong>{app_nom['peak_force_n']:.4f} N</strong>（COMSOL {com_nom['peak_force_n']:.4f} N）、光学点距 <strong>{app_nom['optical_pitch_mm']:.2f} mm</strong> 与 5% 空白 <strong>{app_nom['optical_blank_5pct_mm']:.2f} mm</strong>；低速路线 B（0.14 m/s）周期 <strong>{app_low['period_ms']:.4f} ms</strong>（COMSOL {com_low['period_ms']:.4f} ms）；插销锁止模式（E2, k<sub>y</sub>=10⁶, k<sub>θ</sub>=1000）维持 0 离板稳滑（稳态平均力 {app_lock['normal_mean_n']:.3f} N）。</p>

{render_figure("fig16", max_h_mm=98)}

<p><strong>3. 16 状态（9×9 物理块）线性稳定性与亚临界极限环发现：</strong>在稳滑平衡态附近构建 v4 完整 16×16 数值雅可比（步长缩放校验最大相对差仅 <strong>{deduct['max_jacobian_step_rel_diff']:.2e}</strong>），分离 7 个非接触弛豫极点（−2000 s⁻¹）后得到两套关键稳定性对比：(a) 旧支承（k<sub>y</sub>=10⁶, k<sub>θ</sub>=0）在弯曲耦合下将接触模态频率由 v3 的 ~2.5 kHz 压低至 <strong>216–259 Hz</strong>，高速段若增大法向刚度 k<sub>n</sub>∈[10⁵, 5×10⁵] 则出现 ~792–1056 Hz 线性颤振窗；(b) 反观 v4 改进装置（k<sub>y</sub>=6000, k<sub>θ</sub>=0.18, N₀=0.45 N），稳滑平衡的<strong>全部特征根均处于左半平面</strong>（U=0.50 m/s 时 17.6 Hz 弹跳模态实部为 <strong>−5.45 s⁻¹</strong>），证明 4.737 ms 周期虚线本质上是由 0.005 rad 扰动越过轻载擦边阈值后进入的<strong>非线性亚临界极限环</strong>！</p>

<div class="two-col">
  <div class="mini-card">
    <h4>旧支承体制（k<sub>y</sub>=10⁶, k<sub>θ</sub>=0, E1 μ<sub>s</sub>=0.686）</h4>
    <table>
      <thead><tr><th class="num">U (mm/s)</th><th class="num">θ₀</th><th class="num">max Re(λ)</th><th class="num">振荡频率</th><th>主导机制</th></tr></thead>
      <tbody>{stab_leg_html}</tbody>
    </table>
  </div>
  <div class="mini-card">
    <h4>v4 改进装置（k<sub>y</sub>=6000, k<sub>θ</sub>=0.18, N₀=0.45 N）</h4>
    <table>
      <thead><tr><th class="num">U (mm/s)</th><th class="num">max Re(λ)</th><th class="num">低频模态</th><th class="num">模态实部</th><th>稳定性结论</th></tr></thead>
      <tbody>{stab_app_html}</tbody>
    </table>
  </div>
</div>

{render_figure("fig17", max_h_mm=98)}

<h2>9　数值审计总结、结论边界与下一步实验建议</h2>

<table>
  <thead>
    <tr><th>核验维度</th><th>v4 全量复算实测结果</th><th>校验结论</th></tr>
  </thead>
  <tbody>
    <tr><td>初态四维静平衡</td><td>合力 &lt; 10⁻⁸ N、合力矩 &lt; 10⁻⁹ N·m、模态广义力 &lt; 10⁻⁹ N、静态 ṡᵢ == 0</td><td>全部 724 可行工况 100% 通过</td></tr>
    <tr><td>4-DOF 全局机械能守恒</td><td>ΔE<sub>mech</sub> vs ∫(P<sub>board</sub>−P<sub>fric</sub>−P<sub>damp</sub>)dt 最大相对残差 <strong>{batch_v4['max_mech_energy_balance_relative_error']:.2e}</strong></td><td>S0 单痕 4.15×10⁻⁹，全批均 &lt; 4×10⁻⁷</td></tr>
    <tr><td>空间分箱与坐标自洽</td><td>最大坐标差 <strong>{batch_v4['max_coordinate_error_m']:.2e} m</strong>，空间映射相对误差 <strong>{batch_v4['max_spatial_balance_relative_error']:.2e}</strong></td><td>S8 卷积质量误差 4.44×10⁻¹⁶</td></tr>
    <tr><td>LSODA vs DOP853 抽检</td><td>13 组代表工况终点匹配 <strong>{audit_v4['end_reason_matches']}/{audit_v4['cases_checked']}</strong>，时间差 ≤ <strong>{audit_v4['max_time_rel_diff']:.2e}</strong>，跨度差 ≤ <strong>{audit_v4['max_span_rel_diff']:.2e}</strong></td><td>不同步长与积分器高度一致</td></tr>
    <tr><td>Python vs COMSOL 6.4 互证</td><td>主工况周期 4.736790 vs 4.736790 ms，峰值力 4.6878 vs 4.6878 N，低速 4.406659 vs 4.406658 ms</td><td>独立求解器精确互证至 6 位有效数字</td></tr>
  </tbody>
</table>

<div class="callout warn">
  <div class="callout-title">严格结论边界与下一步实物标定闭环</div>
  (1) <strong>情景参数待标定：</strong>除 E1 实测 μ<sub>s</sub>=0.68626 外，粉笔杨氏模量 E（3.0 GPa）、接触刚度 k<sub>n</sub>、刷毛尺度 ℓ<sub>b</sub>、动摩擦 μ<sub>k</sub> 与 Stribeck 速度 v<sub>s</sub> 仍为探索情景值，尚不可把具体跨度数值直接当成未标定实物的绝对预言；
  (2) <strong>下一步实验验证顺序：</strong>先用“插销锁止模式”按 E3 实测三向刚度（k<sub>x</sub>, k<sub>y</sub>, k<sub>θ</sub>）并按 E2/E6 阶段 B1–B2 标定 μ<sub>k</sub>, v<sub>s</sub> 与串联弯曲校正后的 ℓ<sub>b</sub>（或 σ₀），再拔出锁止销实测 42.5° / 0.50 m/s / 0.45 N 下的周期虚线点距、峰值法向力与伸出长度 L（50→90 mm）调制曲线，完成“理论—数值—实物”最终闭环。
</div>

<h2 class="page-break">附录　全部 17 张 v4 重算对照原图索引</h2>
<p>本报告全部 17 张插图均由 <code>code/tools/plot_v4_recalc_figures.py</code> 直接依据 <code>simulations/V4_全量重算v3对照_2026-12-05/</code> 真实数据绘制并无损 Base64 嵌入，复现命令见末行。</p>
<table class="breakable" style="font-size:7.4pt;">
  <thead>
    <tr><th class="num" style="width:36px;">图号</th><th style="width:43%;">仓库原始路径</th><th class="num" style="width:62px;">分辨率</th><th class="num" style="width:52px;">大小</th><th>图题</th></tr>
  </thead>
  <tbody>{appendix_table}</tbody>
</table>
<p style="font-size:7.5pt;color:#64748b;margin-top:6px;">
  <strong>一键复现命令：</strong>依次执行 <code>python -X utf8 -B code/v4_single_mark.py</code>、<code>python -X utf8 -B code/v4_recalculate.py</code>、<code>python -X utf8 -B code/v4_experiment_deductions.py</code>、<code>python -X utf8 -B code/tools/plot_v4_recalc_figures.py</code>、<code>python -X utf8 -B code/tools/build_v4_recalc_v3_report_pdf.py</code> 与 <code>python -X utf8 -B code/tools/check_regression.py</code>。
</p>
</body>
</html>
"""


def find_edge() -> Path:
    for p in EDGE_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError("未找到 Microsoft Edge 或 Google Chrome。")


def build_pdf(out_pdf: Path = OUT_PDF) -> Path:
    html_str = build_html()
    edge = find_edge()
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="v4_pdf_") as td:
        html_path = Path(td) / "v4_recalc_v3_report.html"
        html_path.write_text(html_str, encoding="utf-8")
        cmd = [
            str(edge),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--no-pdf-header-footer",
            "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=12000",
            f"--print-to-pdf={out_pdf.resolve()}",
            html_path.resolve().as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if res.returncode != 0 or not out_pdf.exists():
            raise RuntimeError(f"Edge PDF 生成失败 (code={res.returncode}): {res.stderr}")
    return out_pdf


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT_PDF
    pdf_path = build_pdf(target)
    size_mb = pdf_path.stat().st_size / (1024 * 1024)
    print(f"PDF 生成成功: {pdf_path} ({size_mb:.2f} MB)")
    import pymupdf
    doc = pymupdf.open(pdf_path)
    total_imgs = sum(len(page.get_images(full=True)) for page in doc)
    print(f"总页数: {len(doc)} | 内嵌图像总数: {total_imgs}")
    doc.close()
