# -*- coding: utf-8 -*-
"""生成《粉笔虚线 v3 全量计算与复核结果解读报告（含全部输出结果原图）》高清 PDF。

设计原则：
1. 严格读取 2026-11-17 归档与 2026-12-01 独立复核的全部真实数据与 17 张输出结果原图；
2. 所有原图以原始无损 PNG Base64 内嵌，不重绘、不裁切、不失真；
3. 生成自包含 HTML 后通过系统 Microsoft Edge 无头打印输出 A4 学术排版的矢量文字 + 高清原图 PDF；
4. 自动校验 PDF 页数、文件体积与全部 17 张原图存在性。
"""

from __future__ import annotations

import base64
import html
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_PDF = REPO_ROOT / "docs" / "模型报告" / "粉笔虚线_v3全量计算与复核结果解读报告_2026-12-01.pdf"

EDGE_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
]

# 全部 17 张 v3 输出结果原图清单（顺序与报告正文图 1–图 17 一一对应）
FIGURES = [
    {
        "num": 1,
        "key": "benchmark",
        "rel": "simulations/V3_全量复核_2026-12-01/single_mark/benchmark.png",
        "origin_note": "与 V3_单痕基准_2026-11-17/benchmark.png 逐字节一致（SHA-256: 25fcc3668a）",
        "title": "S0 名义单痕基准：接触力、相对滑速、尖端压入高度与 M1/M2 空间沉积代理",
        "guide": "左上：法向力由 4.000 N 单调升至 7.652 N，切向摩擦幅值由 1.443 N 升至约 3.41 N；右上：相对板面滑速于 2.364 ms 首次过零（非卸载截断）；左下：尖端始终压入板面以下（−0.200 mm → −0.380 mm），无几何开缝；右下：以中段 20%–80% 均值归一化后，M1 与 M2 均在首停末端显著抬升（末段/中段比分别为 1.538 与 1.326）。",
    },
    {
        "num": 2,
        "key": "scan1",
        "rel": "docs/模型报告/v3全量计算图/scan1.png",
        "origin_note": "S1 扫描原图（135 算例：固定预载 108 条 + 固定压入 27 条）",
        "title": "S1 法向接触刚度与初态控制：事件分区（上排）与首停跨度（下排）",
        "guide": "上左：固定预载组在高 kₙ 与非零初始角速度扰动（3、6 rad/s）下由首停（深蓝）转为法向力归零（红棕），预载越低越易先卸载；上右：固定压入 0.2 mm 组随 kₙ 增大同步抬高初始载荷，仅在 kₙ≤3.16×10³ N/m 出现到时或卸载；下排曲线仅绘已触发首停的点，卸载点不可误读为零跨度。",
    },
    {
        "num": 3,
        "key": "scan2",
        "rel": "docs/模型报告/v3全量计算图/scan2.png",
        "origin_note": "S2 扫描原图（36 算例：4 档 kₙ × 9 档 tanh 正则化速度 ε）",
        "title": "S2 tanh 低速正则化扫描：终止时间、覆盖宽度、末端滑速与末端法向力",
        "guide": "在 ε = 10⁻⁴–10⁻¹ m/s 平台区，四档刚度全部运行至 12 ms 时限（方块）且末端滑速维持 0.65–0.76 m/s（无一例首停）；当 ε 增至 1 m/s 时低速阻力严重衰减，kₙ = 20,000 与 31,623 N/m 两例在 10.366、11.445 ms 先触发法向力归零（三角）。说明无内态 tanh 律不能预测承载停滑。",
    },
    {
        "num": 4,
        "key": "scan3",
        "rel": "docs/模型报告/v3全量计算图/scan3.png",
        "origin_note": "S3 对比原图（6 组 LuGre 组合 + 1 组 tanh 参考）",
        "title": "S3 LuGre 鬃毛刚度 σ₀ 与阻尼 σ₁ 对比：法向力与相对滑速时域历程",
        "guide": "虚线 tanh 持续滑移至 12 ms 且滑速缓慢爬升；6 组 LuGre 均在 3.39–4.59 ms 触发首停。其中 σ₀ = 1×10⁵ N/m、σ₁ = 100 N·s/m（深棕线）在约 2.5–3.6 ms 出现明显的速度回弹与法向力骤降，跨度扩大至 0.652 mm，说明 σ₁ 对停滑的影响强烈依赖 σ₀。",
    },
    {
        "num": 5,
        "key": "scan4",
        "rel": "docs/模型报告/v3全量计算图/scan4.png",
        "origin_note": "S4 对照原图（A 名义 / B 改两向刚度 / C 板速 0.1 m/s）",
        "title": "S4 结构柔度与板速对照：时域力学响应（上排）与 M1/M2 空间沉积密度（下排）",
        "guide": "将 (kₓ, kᵧ) 由 (300, 10⁶) 改为 (1000, 10⁵) N/m（工况 B）仅使首停由 2.364 ms / 0.553 mm 略移至 2.445 ms / 0.535 mm；而将板速由 0.5 降至 0.1 m/s（工况 C）使首停急剧缩短至 0.662 ms / 0.0381 mm（约缩减 14.5 倍），且下右图 M2 末端因接近停滑前弹性回吐呈现小钩状回折。",
    },
    {
        "num": 6,
        "key": "scan5",
        "rel": "docs/模型报告/v3全量计算图/scan5.png",
        "origin_note": "S4v1 映射原图（245 算例：5 档 kₙ × 7 档倾角 × 7 档动摩擦系数）",
        "title": "S4v1 旧 1-DOF 几何网格映射到 v3：五档法向刚度下的事件分区与首停跨度",
        "guide": "浅灰区（80 格）为静态预载不可行区，沿 μₖ 与 tan θ₀ 形成清晰斜边界；浅橙区（28 格）紧贴边界外侧，因初始倾角接近自锁临界而延至时限未停；深蓝格内数值为首次滑移跨度（mm），在同一倾角下随 μₖ 增大单调缩短，跨五档 kₙ 的格局高度一致。",
    },
    {
        "num": 7,
        "key": "scan6",
        "rel": "docs/模型报告/v3全量计算图/scan6.png",
        "origin_note": "S5 扫描原图（16 算例：物理参数单因素 + 步长/容差数值收敛）",
        "title": "S5 物理参数敏感性（上排）与数值积分精度检验（下排）",
        "guide": "上排显示 σ₀ 从 10⁴ 增至 10⁶ N/m 使跨度由 1.031 降至 0.484 mm（降幅 53%），kₙ 呈非单调峰值（2×10⁴ N/m 处 0.553 mm），cₙ 在 0.1–10 N·s/m 仅变 7 μm；下排以 nm 计量相对 DOP853 基准的偏差，容差 10⁻¹⁰–10⁻⁶ 最大差仅 −0.34 nm，步长 5–20 μs 差小于 0.008 nm，证明数值误差比物理参数敏感度低 5–6 个量级。",
    },
    {
        "num": 8,
        "key": "scan7",
        "rel": "docs/模型报告/v3全量计算图/scan7.png",
        "origin_note": "S5b 接触极限原图（21 算例：罚接触收敛至刚性约束对比）",
        "title": "S5b 罚接触向刚性单边约束（LCP 极限）的收敛对照",
        "guide": "上排：随 kₙ 升至 2×10⁶ N/m，罚接触首停跨度（0.5335 mm）与时间（1.971 ms）趋近刚性虚线（0.5330 mm、1.976 ms），相对差仅 0.10% 与 0.27%，但在中等刚度 2×10⁴ N/m 存在非单调抬升；下左：高刚度下 cₙ 对首停法向力影响 <0.5%；下右：竖向刚度 kᵧ = 10⁵–3×10⁶ N/m 全程高刚度罚接触与刚性约束高度贴合。",
    },
    {
        "num": 9,
        "key": "scan8",
        "rel": "docs/模型报告/v3全量计算图/scan8.png",
        "origin_note": "S6 参数扫描原图（19 算例：3×3 刚度平面 + 5 档 b/L + 5 档板速）",
        "title": "S6 装置结构参数与驱动速度单因素扫描（刚度平面、偏心比 b/L、板速 U）",
        "guide": "左图：在 kₓ ∈ [100, 1000]、kᵧ ∈ [3×10⁵, 3×10⁶] N/m 范围内，首停跨度仅在 0.548–0.555 mm 微幅变动（1.3%）；中图：支承点偏心比 b/L 由 0（质心夹持）增至 0.5（尾端夹持）时跨度由 0.404 增至 0.553 mm（+37%）；右图：板速 U 由 0.05 增至 1.0 m/s 使跨度呈超线性暴增（0.0165 → 1.892 mm，逾 114 倍）。",
    },
    {
        "num": 10,
        "key": "angle_friction",
        "rel": "simulations/V3_全量复核_2026-12-01/full_batch/angle_friction.png",
        "origin_note": "与 V3_全量复算_2026-11-17/angle_friction.png 逐字节一致（SHA-256: baf556640e）",
        "title": "S6b 角度—静摩擦系数主网格相图（Soft / Medium / Stiff / Rigid 四档接触口径）",
        "guide": "四张 10×10 网格中，左上 59 格（灰）为静平衡不可行区，右下 32 格（深青）在四种口径下均稳定为首停，两者之间为窄带到时区（浅橙）。仅在 Stiff（kₙ=2×10⁶）的 θ₀=40°–45°、μₛ=1.0 与 Rigid 的 θ₀=45°、μₛ=1.0 出现法向力归零（暗红），全程无几何开缝终点。",
    },
    {
        "num": 11,
        "key": "scan10",
        "rel": "docs/模型报告/v3全量计算图/scan10.png",
        "origin_note": "S6b 补充切片原图（板速 51 条 + 静动比 32 条 + 法向阻尼 45 条）",
        "title": "S6b 补充参数切片：板速—静摩擦、静动摩擦比 μₛ/μₖ 与法向阻尼 cₙ",
        "guide": "上排（θ₀=20°）：μₛ≤0.35 均预载不可行；紧邻阈值 μₛ=0.37–0.40 在低板速 0.1–0.2 m/s 触发法向力归零（暗红），μₛ≥0.50 三档板速皆首停；中排：θ₀=35° 静平衡不可行，θ₀=20° 在 μₛ/μₖ=1–1.5 全部首停、μₛ/μₖ=2 转为到时，跨四种接触口径一致；下排：cₙ 在 1–100 N·s/m 跨越两量级不改变任何一格事件类别。",
    },
    {
        "num": 12,
        "key": "scan11",
        "rel": "docs/模型报告/v3全量计算图/scan11.png",
        "origin_note": "S7 本构对比原图（干 LuGre / 含阻尼 LuGre / tanh 名义工况）",
        "title": "S7 三种切向摩擦本构的力学轨迹（上排）与归一化 M1/M2 空间沉积剖面（下排）",
        "guide": "含阻尼 LuGre（σ₁=30, σ₂=5）使首停提前至 0.903 ms、跨度缩至 0.119 mm；最关键的是下排对比——同一含阻尼算例中 M1 末端抬升（末/中比 1.477），而 M2 末端显著下降（末/中比 0.618），形成相反的定性趋势；tanh 则在 12 ms 内呈持续振荡而不停滑。",
    },
    {
        "num": 13,
        "key": "footprints",
        "rel": "simulations/V3_全量复核_2026-12-01/full_batch/footprints.png",
        "origin_note": "与 V3_全量复算_2026-11-17/footprints.png 逐字节一致（SHA-256: 53dabdbfb0）",
        "title": "S8 有限足迹观测模型：4 px 源跨度下点、直立与倾斜足迹的光学投影对比",
        "guide": "左为 M1 源、右为 M2 源。点足迹（蓝）与直立足迹（橙）仍保留窄峰与略微不对称，而倾斜有限足迹（绿，半高 27 px、斜率 0.31 px/px + 0.7 px 光学模糊）将 4 px 源大幅展宽至约 ±12 px 近似对称钟形，把左、右两图的底层沉积机制差异几乎完全抹平。",
    },
    {
        "num": 14,
        "key": "photo_scores",
        "rel": "docs/模型报告/v3全量计算图/photo_scores.png",
        "origin_note": "S8 照片配准原图（48 次配准：2 笔痕 × 2 代理 × 4 源跨度 × 3 足迹）",
        "title": "S8 实测照片（44 号与 51 号笔痕）全部 48 次配准的归一化均方根误差",
        "guide": "实线（倾斜足迹）在两幅图中均给出最低误差，远优于直立（虚线）与点足迹（点线），说明足迹几何展宽是解释实拍宽度的首要因素；但同一足迹下的 M1（蓝圆）与 M2（红叉）曲线几乎完全重叠（4 px 倾斜足迹：44 号 0.1070 vs 0.1071，51 号 0.1780 vs 0.1782），证实单痕照片对沉积机制缺乏判别力。",
    },
    {
        "num": 15,
        "key": "friction",
        "rel": "docs/模型报告/v3全量计算图/friction.png",
        "origin_note": "E1/E2 综合原图（56 组首次滑移 + 稳态扫速 M1/M2 比值）",
        "title": "E1 斜面静摩擦阈值向首次滑移的传递（左）与 E2 稳态扫速沉积判别比（右）",
        "guide": "左图（双对数）：10 mm/s 以下 E1 中点（μₛ=0.686）可分辨于名义 μₛ=0.62，但在 50–500 mm/s 两条曲线重合，跨度差异几乎完全由动摩擦 μₖ（0.40 vs 0.60）主导；右图：恒载稳态下以 50 mm/s 归一，M1 恒为 1.000（黑虚线），而 M2 在 5 mm/s 明显抬升至 1.127–1.324，构成 E2/E6 阶段 B1 的直接实验判别依据。",
    },
    {
        "num": 16,
        "key": "post_stop",
        "rel": "simulations/V3_全量复核_2026-12-01/full_batch/post_stop.png",
        "origin_note": "与 V3_全量复算_2026-11-17/post_stop.png 逐字节一致（SHA-256: 01b797069a）",
        "title": "S9 首停后连续接触积分（50 ms）：三档板速下的相对速度往返与法向力爬升",
        "guide": "上排：越过首停后三档板速均在零线附近发生高频往返微滑（50 ms 内速度向下过零 57、26、28 次），而非长间隔间歇跳跃；下排：法向力全程维持正值且叠加波动持续爬升（50 ms 末达 ~7.5、~25.5、~55.5 N），因实验室坐标系中固定锚点 H 随板拖行不断拉紧水平弹簧并经倾角向法向楔紧增载。",
    },
    {
        "num": 17,
        "key": "stability_overview",
        "rel": "simulations/V3_全量复核_2026-12-01/experiment_deductions/stability_overview.png",
        "origin_note": "2026-12-01 全量复核新增原图（v3_experiment_deductions.py 输出，SHA-256: 782fb38fc6）",
        "title": "2026-12-01 新增：3-DOF + 干 LuGre 7×7 线性稳定性诊断（式 14–16）",
        "guide": "左上：低速 Stribeck 区（5–20 mm/s）存在极强失稳（峰值 10 mm/s，E1 中点达 +2106 s⁻¹），高速平台回落至 +9.5–+19.3 s⁻¹；右上：主导振荡模态频率稳定在 2.41–2.65 kHz；左下：线性模态空间间距 λ=U/f 随速度线性增长；右下（500 mm/s）：揭示 kₙ≤2×10⁴ 为实根静态发散，kₙ=1–5×10⁵ 且 cₙ≤1 进入纯振荡颤振窗（+14 至 +113 s⁻¹），cₙ=10 或 kₙ=2×10⁶ 全部稳定。",
    },
]


def load_b64_image(rel_path: str) -> tuple[str, int, int, int]:
    full = REPO_ROOT / rel_path
    if not full.exists():
        raise FileNotFoundError(f"缺少原图文件：{full}")
    raw = full.read_bytes()
    with Image.open(full) as im:
        w, h = im.size
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:image/png;base64,{b64}", w, h, len(raw)


def render_figure(key: str, max_h_mm: int = 112) -> str:
    meta = next(f for f in FIGURES if f["key"] == key)
    uri, w, h, size_b = load_b64_image(meta["rel"])
    return f"""
    <figure class="fig-card">
      <div class="fig-img-wrap">
        <img src="{uri}" alt="{html.escape(meta['title'])}" style="max-height:{max_h_mm}mm;" />
      </div>
      <figcaption class="fig-cap">
        <div class="fig-title"><strong>图 {meta['num']}</strong>　{html.escape(meta['title'])}</div>
        <div class="fig-meta">原图路径：<code>{html.escape(meta['rel'])}</code> · 原始分辨率：{w} × {h} px · 文件大小：{size_b/1024:.1f} KB · {html.escape(meta['origin_note'])}</div>
        <div class="fig-guide"><strong>读图要点：</strong>{html.escape(meta['guide'])}</div>
      </figcaption>
    </figure>
    """


def build_html() -> str:
    # 校验全部 17 张图加载无误并生成附录索引表
    appendix_rows = []
    for meta in FIGURES:
        _, w, h, size_b = load_b64_image(meta["rel"])
        appendix_rows.append(
            f"<tr>"
            f"<td class='num'>图 {meta['num']}</td>"
            f"<td><code>{html.escape(meta['rel'])}</code></td>"
            f"<td class='num'>{w}×{h}</td>"
            f"<td class='num'>{size_b/1024:.1f} KB</td>"
            f"<td>{html.escape(meta['title'])}</td>"
            f"</tr>"
        )
    appendix_table = "\n".join(appendix_rows)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>粉笔虚线 v3 全量计算与复核结果解读报告（含全部输出结果原图）</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 16mm 14mm 17mm 14mm;
    @top-left {{
      content: "粉笔虚线（ipyt-chalktrick）· v3 全量计算与复核结果解读报告";
      font-family: "Microsoft YaHei", "SimHei", sans-serif;
      font-size: 7.5pt;
      color: #64748b;
      border-bottom: 0.4pt solid #cbd5e1;
      padding-bottom: 3pt;
      margin-bottom: 5pt;
    }}
    @top-right {{
      content: "2026-12-01 · 含全部 17 张输出结果原图";
      font-family: "Microsoft YaHei", "SimHei", sans-serif;
      font-size: 7.5pt;
      color: #64748b;
      border-bottom: 0.4pt solid #cbd5e1;
      padding-bottom: 3pt;
      margin-bottom: 5pt;
    }}
    @bottom-left {{
      content: "分支 develop · 检查点 checkpoint/2026-12-01-v3-full-audit";
      font-family: "Microsoft YaHei", sans-serif;
      font-size: 7.5pt;
      color: #94a3b8;
    }}
    @bottom-right {{
      content: "第 " counter(page) " 页 / 共 " counter(pages) " 页";
      font-family: "Microsoft YaHei", sans-serif;
      font-size: 7.8pt;
      color: #475569;
      font-weight: 600;
    }}
  }}
  @page :first {{
    margin-top: 12mm;
    @top-left {{ content: none; border: none; }}
    @top-right {{ content: none; border: none; }}
  }}

  * {{
    box-sizing: border-box;
  }}
  body {{
    font-family: "Microsoft YaHei", "PingFang SC", "SimSun", sans-serif;
    font-size: 9.2pt;
    line-height: 1.58;
    color: #1e293b;
    margin: 0;
    padding: 0;
  }}

  /* 封面抬头横幅 */
  .hero {{
    background: linear-gradient(135deg, #0f3d4c 0%, #175d73 60%, #1f768f 100%);
    color: #ffffff;
    border-radius: 8px;
    padding: 18px 22px 16px 22px;
    margin-bottom: 12px;
    border-bottom: 4px solid #c85a32;
  }}
  .hero-kicker {{
    font-size: 8pt;
    letter-spacing: 1.2px;
    text-transform: uppercase;
    color: #bae6fd;
    margin-bottom: 5px;
    font-weight: 600;
  }}
  .hero h1 {{
    font-size: 18.5pt;
    line-height: 1.26;
    margin: 0 0 6px 0;
    font-weight: 700;
    color: #ffffff;
    border: none;
    padding: 0;
  }}
  .hero-sub {{
    font-size: 9.5pt;
    color: #e0f2fe;
    margin: 0 0 10px 0;
  }}
  .hero-meta {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px 18px;
    font-size: 8pt;
    color: #cbd5e1;
    border-top: 1px solid rgba(255,255,255,0.2);
    padding-top: 8px;
  }}
  .hero-meta strong {{
    color: #ffffff;
  }}
  .hero code {{
    background: rgba(255, 255, 255, 0.16);
    color: #ffffff;
    padding: 1px 4px;
    border-radius: 3px;
  }}

  /* 关键指标卡 */
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin: 10px 0 12px 0;
  }}
  .kpi {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-top: 3px solid #175d73;
    border-radius: 6px;
    padding: 8px 10px;
  }}
  .kpi.accent {{
    border-top-color: #c85a32;
  }}
  .kpi-label {{
    font-size: 7.4pt;
    color: #64748b;
    font-weight: 600;
    margin-bottom: 2px;
  }}
  .kpi-val {{
    font-size: 13pt;
    font-weight: 700;
    color: #0f3d4c;
    line-height: 1.2;
  }}
  .kpi.accent .kpi-val {{
    color: #b44620;
  }}
  .kpi-desc {{
    font-size: 7.3pt;
    color: #475569;
    margin-top: 2px;
    line-height: 1.35;
  }}

  /* 标题体系 */
  h2 {{
    font-size: 12.6pt;
    color: #0f3d4c;
    border-left: 4px solid #175d73;
    border-bottom: 1px solid #cbd5e1;
    padding: 3px 0 4px 9px;
    margin: 16px 0 8px 0;
    page-break-after: avoid;
    break-after: avoid;
  }}
  h3 {{
    font-size: 10.2pt;
    color: #175d73;
    margin: 11px 0 5px 0;
    page-break-after: avoid;
    break-after: avoid;
  }}
  p {{
    margin: 0 0 6.5px 0;
    text-align: justify;
  }}
  ul, ol {{
    margin: 4px 0 7px 0;
    padding-left: 18px;
  }}
  li {{
    margin-bottom: 3px;
    text-align: justify;
  }}

  /* 提示框与公式块 */
  .callout {{
    background: #f0f9ff;
    border-left: 3.5px solid #0284c7;
    border-radius: 0 6px 6px 0;
    padding: 8px 11px;
    margin: 8px 0 10px 0;
    font-size: 8.8pt;
    break-inside: avoid;
  }}
  .callout.warn {{
    background: #fff7ed;
    border-left-color: #c85a32;
  }}
  .callout.ok {{
    background: #f0fdf4;
    border-left-color: #15803d;
  }}
  .callout-title {{
    font-weight: 700;
    color: #0f3d4c;
    margin-bottom: 3px;
  }}
  .callout.warn .callout-title {{
    color: #9a3412;
  }}
  .callout.ok .callout-title {{
    color: #166534;
  }}

  .eq-box {{
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    padding: 7px 12px;
    margin: 6px 0 8px 0;
    font-family: "Cambria Math", "Times New Roman", "SimSun", serif;
    font-size: 9.4pt;
    line-height: 1.65;
    color: #0f172a;
    break-inside: avoid;
  }}
  .eq-row {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 10px;
  }}
  .eq-num {{
    color: #64748b;
    font-family: "Microsoft YaHei", sans-serif;
    font-size: 8pt;
    white-space: nowrap;
  }}

  /* 表格样式 */
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 6px 0 10px 0;
    font-size: 8.1pt;
    line-height: 1.42;
    break-inside: avoid;
  }}
  table.breakable {{
    break-inside: auto;
  }}
  table.breakable tr {{
    break-inside: avoid;
  }}
  thead th {{
    background: #0f3d4c;
    color: #ffffff;
    font-weight: 600;
    text-align: left;
    padding: 5px 6px;
    border: 0.6pt solid #0f3d4c;
  }}
  thead th.num {{
    text-align: right;
  }}
  tbody td {{
    padding: 4.2px 6px;
    border-bottom: 0.5pt solid #cbd5e1;
    border-left: 0.4pt solid #e2e8f0;
    border-right: 0.4pt solid #e2e8f0;
    vertical-align: top;
  }}
  tbody tr:nth-child(even) {{
    background: #f8fafc;
  }}
  tbody tr.total-row {{
    background: #e0f2fe !important;
    font-weight: 700;
    border-top: 1pt solid #0f3d4c;
    border-bottom: 1pt solid #0f3d4c;
  }}
  td.num {{
    text-align: right;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }}
  td.center {{
    text-align: center;
  }}

  /* 图片卡片 */
  .fig-card {{
    margin: 8px 0 11px 0;
    padding: 8px 9px 7px 9px;
    background: #ffffff;
    border: 0.8pt solid #cbd5e1;
    border-radius: 6px;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  .fig-img-wrap {{
    text-align: center;
    background: #ffffff;
    padding: 2px 0 4px 0;
  }}
  .fig-img-wrap img {{
    max-width: 100%;
    width: auto;
    height: auto;
    display: block;
    margin: 0 auto;
    object-fit: contain;
  }}
  .fig-cap {{
    border-top: 0.5pt solid #e2e8f0;
    padding-top: 5px;
    margin-top: 3px;
  }}
  .fig-title {{
    font-size: 8.6pt;
    color: #0f3d4c;
    margin-bottom: 2px;
  }}
  .fig-meta {{
    font-size: 7.2pt;
    color: #64748b;
    margin-bottom: 3px;
    overflow-wrap: break-word;
  }}
  .fig-guide {{
    font-size: 8pt;
    color: #334155;
    line-height: 1.46;
    text-align: justify;
  }}

  code {{
    font-family: "Consolas", "Courier New", monospace;
    font-size: 7.8pt;
    background: #f1f5f9;
    padding: 0.5px 3px;
    border-radius: 3px;
    color: #0f3d4c;
  }}

  .two-col {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
    margin: 6px 0 8px 0;
    break-inside: avoid;
  }}
  .mini-card {{
    background: #f8fafc;
    border: 0.7pt solid #cbd5e1;
    border-radius: 6px;
    padding: 8px 10px;
    font-size: 8.4pt;
  }}
  .mini-card h4 {{
    margin: 0 0 4px 0;
    font-size: 9pt;
    color: #0f3d4c;
  }}

  .page-break {{
    page-break-before: always;
    break-before: page;
  }}
  .badge {{
    display: inline-block;
    padding: 1.5px 5px;
    border-radius: 3px;
    font-size: 7.2pt;
    font-weight: 600;
    vertical-align: middle;
    white-space: nowrap;
  }}
  .badge-blue {{ background: #e0f2fe; color: #0369a1; }}
  .badge-green {{ background: #dcfce7; color: #15803d; }}
  .badge-orange {{ background: #ffedd5; color: #c2410c; }}
  .badge-gray {{ background: #e2e8f0; color: #475569; }}
</style>
</head>
<body>

<!-- ==================== 封面抬头与执行摘要 ==================== -->
<div class="hero">
  <div class="hero-kicker">IYPT Chalk Trick · Mechanical Modeling, Full-Batch Simulation &amp; Audit Report</div>
  <h1>粉笔虚线 v3 全量计算与复核结果解读报告</h1>
  <div class="hero-sub">偏心双正交弹簧 3-DOF 刚体动力学、干 LuGre 摩擦内态、M1/M2 沉积代理、S8 有限足迹成像与全实验推演（收录全部 17 张输出结果原图）</div>
  <div class="hero-meta">
    <span><strong>报告日期：</strong>2026-12-01</span>
    <span><strong>数据基线：</strong>2026-11-17 全量归档 &amp; 2026-12-01 独立全量复核（逐字节一致）</span>
    <span><strong>计算规模：</strong>1,074 动力学算例 + 72 成像情景 + 48 照片配准 + 214 组全实验推演</span>
    <span><strong>代码分支：</strong><code>develop</code>（<code>6b2c4ea</code>）</span>
  </div>
</div>

<div class="kpi-grid">
  <div class="kpi">
    <div class="kpi-label">名义单痕首停（S0 基准）</div>
    <div class="kpi-val">2.364 ms / 0.553 mm</div>
    <div class="kpi-desc">法向力由 4.000 N 升至 <strong>7.652 N</strong>，压入增至 0.380 mm，属承载中停滑而非卸载分离。</div>
  </div>
  <div class="kpi">
    <div class="kpi-label">全量批算复现性</div>
    <div class="kpi-val">1,074 / 1,074（100%）</div>
    <div class="kpi-desc">11 份 CSV + 2 份 JSON 与 11-17 归档 SHA-256 逐字节一致；682 积分 + 392 预载不可行。</div>
  </div>
  <div class="kpi accent">
    <div class="kpi-label">独立物理与数值审计</div>
    <div class="kpi-val">≤ 7.96 × 10⁻⁹</div>
    <div class="kpi-desc">3-DOF 全局能量守恒相对残差；LSODA vs DOP853 抽检 13/13 事件一致；回归 27/27 通过。</div>
  </div>
  <div class="kpi accent">
    <div class="kpi-label">输出结果原图全收录</div>
    <div class="kpi-val">17 / 17 张原图</div>
    <div class="kpi-desc">无损内嵌 S0–S9、S4v1、S5b、S6b、S8、E1/E2 及 12-01 新增 3-DOF 稳定性诊断全部原图。</div>
  </div>
</div>

<div class="callout">
  <div class="callout-title">执行摘要：五条核心物理与实验结论</div>
  <ol>
    <li><strong>承载中停滑，而非几何离面：</strong>在名义偏心双弹簧夹持与 0.5 m/s 板速下，粉笔尖端于 2.364 ms（滑移 0.553 mm）率先触发相对速度过零；此时法向力不降反升至 7.652 N（压入 0.380 mm）。即便将积分延至 50 ms（S9），三档板速均只出现接触内高频往返黏滑（26–57 次速度向下过零）而法向力全程为正。</li>
    <li><strong>静态预载筛选支配角度—摩擦相图：</strong>绕连接点 H 的力矩平衡要求初始切向力 |F<sub>x0</sub>| = [N<sub>0</sub> − mgb/(a+b)] tan θ<sub>0</sub> ≤ μ<sub>s</sub> N<sub>0</sub>。全量 1,074 条记录中有 392 条（含 S6b 主网格 59%）因无法建立静平衡在积分前即被排除；跨入可达区后，事件以首停为主（520 条），法向力归零（43 条）集中于高刚度叠加角速度扰动或大角度临界区。</li>
    <li><strong>M1 与 M2 在力学端可分叉，但在单痕照片端被有限足迹掩盖：</strong>名义干 LuGre 下 M1 与 M2 均预测末段沉积抬升（末/中段比 1.538 vs 1.326），含阻尼 LuGre（S7）则出现反向分叉（M1 = 1.477 上升，M2 = 0.618 下降）。但 S8 成像表明，倾斜有限足迹（半高 27 px、斜率 0.31 px/px）将 4 px 源展宽并抹平机制差异，44 号与 51 号照片配准的 NRMSE 仅差 0.0001–0.0002。</li>
    <li><strong>区分沉积机制的最强实验窗口在 E2 受控扫速：</strong>固定载荷与行程的稳态滑动中，以 50 mm/s 归一化，M1 恒为 1.000，而 M2（不可逆耗散）在 5 mm/s 处因 Stribeck 摩擦抬升给出 <strong>1.1271–1.3238</strong> 的显著比值（对应 v<sub>s</sub> = 5–20 mm/s）。同时包含 5、10 mm/s 低速档的四档设计可将 v<sub>s</sub>=10 mm/s 的局部标准误压低至 0.457 mm/s。</li>
    <li><strong>2026-12-01 3-DOF 线性特征值诊断揭示三类失稳机制与实验修正：</strong>① 5–20 mm/s 存在极强 Stribeck 失稳（Re(λ) = +657 至 +2106 s⁻¹），故 E2 稳态扫速须采用刚性定角或加阻尼夹具；② 名义软接触（k<sub>n</sub> = 2×10⁴ N/m）高速段出现纯实根静态倾倒发散（+9.5 至 +19.3 s⁻¹）；③ 中硬接触（k<sub>n</sub> = 1–5×10⁵ N/m、c<sub>n</sub> ≤ 1 N·s/m）在 500 mm/s 出现 2.43–2.51 kHz 纯振荡颤振窗，且因 ωτ ≈ 0.62 不可忽略，实验对照 4 高频段必须直接使用实测切向力做环路积分 ∮(−r)du<sub>T</sub>。</li>
  </ol>
</div>

<!-- ==================== 第 1 章 ==================== -->
<h2>1　计算体系总览、物理模型与计数口径</h2>

<p>v3 研究的核心问题是：<strong>给定粉笔的支承刚度、偏心夹持位置、静法向预载与黑板驱动速度，能否从三自由度尖端接触动力学正向预测黑板上留下的一条笔痕及其照片亮度剖面？</strong> 与早期单自由度自由轴模型（v1）及同点无偏心近似（v2）相比，v3 首次把“静平衡预载约束 → 偏心双弹簧 3-DOF 刚体动力学 → LuGre 摩擦内态演化 → M1/M2 候选沉积代理 → S8 有限足迹成像 → E1/E2 辨识与全实验稳定性推演”完整闭环。</p>

<h3>1.1　v3 偏心双正交弹簧 3-DOF 模型核心方程</h3>

<p>将粉笔建模为均匀刚杆（长 L = 80 mm、半径 r = 3.5 mm、密度 ρ = 2300 kg/m³，质量 m = 7.081 g，质心转动惯量 I = 3.777×10⁻⁶ kg·m²）。广义坐标为质心位置 (x, y) 与杆轴相对向下法线的倾角 θ（顺时针为正），单位方向向量 <b>e</b> = (sin θ, −cos θ)。尖端 T = C + a<b>e</b>，水平与竖直两根正交弹簧的共同连接点 H = C − b<b>e</b>（名义 a = b = L/2 = 40 mm）。黑板于 t = 0⁺ 从静止阶跃至沿 −x 方向匀速 U 运动。</p>

<div class="eq-box">
  <div class="eq-row"><span><strong>① 静平衡可达条件（绕 H 取矩）：</strong>F<sub>x0</sub> = −[N<sub>0</sub> − mgb/(a+b)] tan θ<sub>0</sub>，静平衡存在当且仅当 |F<sub>x0</sub>| ≤ μ<sub>s</sub> N<sub>0</sub></span><span class="eq-num">(1)</span></div>
  <div class="eq-row"><span><strong>② 单边法向接触与刚性极限：</strong>压入 δ = −y<sub>T</sub>；罚接触 N = max(0, k<sub>n</sub>δ + c<sub>n</sub>δ̇)·<b>1</b><sub>δ&gt;0</sub>；刚性约束由 ÿ<sub>T</sub> = 0 联立反解 N</span><span class="eq-num">(2)</span></div>
  <div class="eq-row"><span><strong>③ LuGre 切向摩擦内态：</strong>G(N, v) = N[μ<sub>k</sub> + (μ<sub>s</sub> − μ<sub>k</sub>)e<sup>−(v/v<sub>s</sub>)²</sup>]， ż = v − |v|σ<sub>0</sub>z/G， R = σ<sub>0</sub>z + σ<sub>1</sub>ż + σ<sub>2</sub>v</span><span class="eq-num">(3)</span></div>
  <div class="eq-row"><span><strong>④ 两种候选沉积代理：</strong>M1（载荷—滑移）q<sub>1</sub> = N|v|；M2（不可逆摩擦耗散）P<sub>irr</sub> = Rv − d(½σ<sub>0</sub>z²)/dt = (σ<sub>0</sub>z)²|v|/G（干 LuGre）</span><span class="eq-num">(4)</span></div>
</div>

<div class="two-col">
  <div class="mini-card">
    <h4>表 1-1　v3 名义基准参数（标定前情景设定）</h4>
    <table style="margin:3px 0 0 0; font-size:7.6pt;">
      <thead><tr><th>参数类别</th><th>符号与名义值</th></tr></thead>
      <tbody>
        <tr><td>刚杆几何与惯性</td><td>L = 80 mm, r = 3.5 mm, ρ = 2300 kg/m³, m = 7.081 g</td></tr>
        <tr><td>夹持偏心与初态</td><td>a = b = 40 mm (b/L = 0.5), θ₀ = 20°, N₀ = 4.0 N</td></tr>
        <tr><td>正交支承与驱动</td><td>kₓ = 300 N/m, kᵧ = 10⁶ N/m, U = 0.5 m/s（阶跃）</td></tr>
        <tr><td>法向罚接触</td><td>kₙ = 2×10⁴ N/m, cₙ = 1.0 N·s/m（初始压入 0.200 mm）</td></tr>
        <tr><td>干 LuGre 摩擦</td><td>μₛ = 0.62, μₖ = 0.51, vₛ = 10 mm/s, σ₀ = 10⁵ N/m, σ₁=σ₂=0</td></tr>
      </tbody>
    </table>
  </div>
  <div class="mini-card">
    <h4>物理口径与事件终点约定</h4>
    <ul style="margin:2px 0 0 0; padding-left:15px; font-size:7.8pt; line-height:1.48;">
      <li><strong>首停（<code>first_velocity_zero</code>）：</strong>相对板面滑速 v = ẋ<sub>T</sub> + U 首次自正侧过零，此时切向粘滑转换但法向力仍为正。</li>
      <li><strong>法向力归零（<code>normal_force_zero</code>）：</strong>未截断试算法向力 k<sub>n</sub>δ + c<sub>n</sub>δ̇ 首次过零，可在几何开缝 δ=0 之前发生。</li>
      <li><strong>几何开缝（<code>geometric_gap_opening</code>）：</strong>δ = −y<sub>T</sub> 归零；本批 1,074 算例中 0 例先于力归零触发。</li>
      <li><strong>到时（<code>time_limit</code>）：</strong>观察窗（通常 12 ms，S9 为 50 ms）内未先触发上述终止事件。</li>
    </ul>
  </div>
</div>

<h3>1.2　全量 1,074 条动力学算例与扩展模块计数总表</h3>

<table class="breakable" style="font-size:7.35pt; line-height:1.28;">
  <thead>
    <tr>
      <th>组别</th>
      <th>核心研究问题与扫描范围</th>
      <th class="num">总记录数</th>
      <th class="num">首停终止</th>
      <th class="num">法向力归零</th>
      <th class="num">到达时限</th>
      <th class="num">预载不可行</th>
      <th class="center">对应原图</th>
    </tr>
  </thead>
  <tbody>
    <tr><td><strong>S0</strong></td><td>名义基准单痕与收紧容差对照（另含 DOP853 三档步长复核）</td><td class="num">2</td><td class="num">2</td><td class="num">0</td><td class="num">0</td><td class="num">0</td><td class="center">图 1</td></tr>
    <tr><td><strong>S1</strong></td><td>法向刚度 kₙ ∈ [10³, 10⁷] N/m × 固定预载 / 固定压入 × ω₀ 扰动</td><td class="num">135</td><td class="num">97</td><td class="num">35</td><td class="num">3</td><td class="num">0</td><td class="center">图 2</td></tr>
    <tr><td><strong>S2</strong></td><td>tanh 低速正则化扫描（μₖ=0.35, 4 档 kₙ × 9 档 ε）</td><td class="num">36</td><td class="num">0</td><td class="num">2</td><td class="num">34</td><td class="num">0</td><td class="center">图 3</td></tr>
    <tr><td><strong>S3</strong></td><td>LuGre 摩擦内态刚度 σ₀ 与鬃毛阻尼 σ₁ 组合 + tanh 对照</td><td class="num">7</td><td class="num">6</td><td class="num">0</td><td class="num">1</td><td class="num">0</td><td class="center">图 4</td></tr>
    <tr><td><strong>S4</strong></td><td>装置可实现对照（A 名义 / B 改两向刚度 / C 板速 0.1 m/s）</td><td class="num">3</td><td class="num">3</td><td class="num">0</td><td class="num">0</td><td class="num">0</td><td class="center">图 5</td></tr>
    <tr><td><strong>S4v1</strong></td><td>旧 v1 几何—摩擦网格映射到 v3（5 档 kₙ × 7 倾角 × 7 μₖ）</td><td class="num">245</td><td class="num">137</td><td class="num">0</td><td class="num">28</td><td class="num">80</td><td class="center">图 6</td></tr>
    <tr><td><strong>S5</strong></td><td>物理参数（kₙ, cₙ, σ₀）与数值步长/容差独立灵敏度扫描</td><td class="num">16</td><td class="num">16</td><td class="num">0</td><td class="num">0</td><td class="num">0</td><td class="center">图 7</td></tr>
    <tr><td><strong>S5b</strong></td><td>罚接触向刚性单边接触极限（LCP）收敛与 kᵧ 联配扫描</td><td class="num">21</td><td class="num">21</td><td class="num">0</td><td class="num">0</td><td class="num">0</td><td class="center">图 8</td></tr>
    <tr><td><strong>S6</strong></td><td>两向刚度平面（3×3）、连接点偏心比 b/L 与板速 U 扫描</td><td class="num">19</td><td class="num">19</td><td class="num">0</td><td class="num">0</td><td class="num">0</td><td class="center">图 9</td></tr>
    <tr><td><strong>S6b</strong></td><td>角度—静摩擦 10×10×4 主网格 + 板速 / μₛ/μₖ / cₙ 三组切片</td><td class="num">528</td><td class="num">161</td><td class="num">6</td><td class="num">49</td><td class="num">312</td><td class="center">图 10, 11</td></tr>
    <tr><td><strong>S7</strong></td><td>名义结构下干 LuGre / 含阻尼 LuGre / tanh 沉积剖面对比</td><td class="num">3</td><td class="num">2</td><td class="num">0</td><td class="num">1</td><td class="num">0</td><td class="center">图 12</td></tr>
    <tr><td><strong>E1</strong></td><td>斜面静摩擦夹逼区间 × 7 档板速（5–500 mm/s）× μₖ/vₛ 替代</td><td class="num">56</td><td class="num">56</td><td class="num">0</td><td class="num">0</td><td class="num">0</td><td class="center">图 15</td></tr>
    <tr><td><strong>S9</strong></td><td>越过首停连续接触积分至 50 ms（0.1 / 0.5 / 1.0 m/s）</td><td class="num">3</td><td class="num">0</td><td class="num">0</td><td class="num">3</td><td class="num">0</td><td class="center">图 16</td></tr>
    <tr class="total-row">
      <td><strong>批算合计</strong></td>
      <td>进入积分 682 条（63.5%）；静预载筛选排除 392 条（36.5%）</td>
      <td class="num">1,074</td><td class="num">520</td><td class="num">43</td><td class="num">119</td><td class="num">392</td><td class="center">14 张图</td>
    </tr>
    <tr>
      <td><strong>S8 / E2</strong></td>
      <td>有限足迹正向成像 72 情景 + 照片配准 48 次；E2 3 方案 + 3,000 次合成回收</td>
      <td class="num" colspan="5" style="text-align:left;">独立计量：72 成像情景 + 48 配准 + 3 套扫速设计 + 1,000×3 合成回归</td>
      <td class="center">图 13–15</td>
    </tr>
    <tr>
      <td><strong>12-01 扩展</strong></td>
      <td>式（7）稳滑角 36 组 + 式（6）起笔 30 组 + 式（10）移相 30 组 + 式（14）特征值 118 组</td>
      <td class="num" colspan="5" style="text-align:left;">独立计量：214 组实验推演与 7×7 线性稳定性扫描 + 5 组全局能量审计</td>
      <td class="center">图 17</td>
    </tr>
  </tbody>
</table>

<!-- ==================== 第 2 章 ==================== -->
<h2>2　S0 名义单痕基准：承载中停滑与沉积代理机制</h2>

<p>名义单痕基准（θ₀ = 20°、N₀ = 4.000 N、U = 0.5 m/s、干 LuGre）是理解整个 v3 物理图像的核心锚点。静止时刻，为平衡法向载荷 4.000 N 与重力对偏心支承点 H 产生的力矩，尖端必须承受 −1.443 N 的切向静摩擦（低于静摩擦容量 μₛN₀ = 2.480 N），对应两向弹簧初力 (+1.443, −3.931) N 与 LuGre 初态 z₀ = 14.43 μm。初态合力残差仅 2.38×10⁻¹⁴ N，合力矩残差 3.25×10⁻¹⁶ N·m。</p>

<p>板面突然以 0.5 m/s 沿 −x 方向抽动后，尖端起初相对板面沿 +x 滑动（v = +0.5 m/s）。由于连接点 H 位于尖端斜上方且竖向刚度极大（kᵧ = 10⁶ N/m），摩擦力牵引粉笔绕 H 逆时针偏转并压缩板面接触弹簧，形成典型的<strong>几何楔紧增载效应</strong>：法向力由 4.000 N 持续攀升至 <strong>7.652 N</strong>，尖端压入深度由 0.200 mm 加深至 <strong>0.380 mm</strong>。不断增大的摩擦阻力迅速刹停尖端，相对滑速在 <strong>t<sub>stop</sub> = 2.363553 ms</strong> 首次降至零，累计单向滑移跨度 <strong>0.552922 mm</strong>。</p>

{render_figure("benchmark", max_h_mm=90)}

<h3>2.1　为何“速度降为零”时空间沉积代理反而升高？</h3>

<p>这一结果直击实验解释中最容易混淆的“时域 vs 空域”概念：在时间轴上，当 v(t) → 0 时，瞬时沉积速率 q₁(t) = N|v| 与 P<sub>irr</sub>(t) = R²|v|/(Nμ) 确实同步趋零；但黑板照片记录的是<strong>单位空间位移</strong>上的沉积密度 dQ/dξ = q(t)/|v(t)|。在单向滑动中，速度因子 |v| 恰好约去：</p>
<ul>
  <li><strong>M1（载荷—滑移型）：</strong>dQ₁/dξ = N(ξ)，总积分 <strong>2.6585 mJ</strong>（等效 N·m）。由于法向力随行程单调增至 7.652 N，末端 5% 区间均值与中段 20%–80% 均值之比高达 <strong>1.538</strong>。</li>
  <li><strong>M2（不可逆耗散型）：</strong>dQ₂/dξ = R²/(Nμ)，总不可逆耗散 <strong>1.2570 mJ</strong>（来自 1.3046 mJ 总切向摩擦功扣除 0.0476 mJ LuGre 鬃毛弹性储能增量）。起步初期因鬃毛弹性加载把部分功存为弹性能，M2 起笔处显著偏低（约 0.48× 中段均值），随后随载荷增长抬升至末/中比 <strong>1.326</strong>，并在临停前因弹性回吐微幅下勾。</li>
</ul>

<div class="callout ok">
  <div class="callout-title">物理启示：单痕末端“变深还是变浅”取决于终止事件类型</div>
  在承载中停滑（v → 0 而 N 持续上升）情形下，M1 与干 LuGre 的 M2 均预测单痕末段在板面空间密度上呈<strong>增厚/变深趋势</strong>，且无几何脱离发生。若实拍笔痕末端呈现缓慢淡出，则必然来自下列因素之一：法向卸载先于停滑、含强鬃毛阻尼的耗散衰减（见 S7），或有限足迹的光学平滑（见 S8）。
</div>

<!-- ==================== 第 3 章 ==================== -->
<h2>3　S1–S3 机制与摩擦本构敏感性：何时先停滑、何时先卸载</h2>

<h3>3.1　S1：法向接触刚度与初态控制口径（135 条算例）</h3>

<p>S1 在五个数量级（kₙ = 10³–10⁷ N/m，共 9 档）上检验接触刚度如何改变终点事件，并刻意区隔两种实验/数值控制口径：① <strong>固定预载（108 条）</strong>，N₀ ∈ {{1, 2, 4, 8}} N，初始压入 δ₀ = N₀/kₙ 随刚度反比缩小；② <strong>固定初始压入（27 条）</strong>，δ₀ = 0.200 mm，初始预载 N₀ = kₙδ₀ 由 0.2 N 飙升至 2,000 N。两组均叠加 ω₀ ∈ {{0, 3, 6}} rad/s 的初始角速度扰动（质心初速为零）。</p>

<p>结果显示：在<strong>固定预载</strong>口径下，无角速度扰动（ω₀ = 0）时所有载荷与刚度均稳定首停；一旦引入逆向抬升方向的初始角速度（3 或 6 rad/s），高刚度 kₙ 对应的初始压入 δ₀ = N₀/kₙ 极小（例如 1 N、10⁵ N/m 时仅 10 μm），轻微回弹即可令试算法向力率先归零——共 <strong>34 条先卸载、74 条首停</strong>。相反，在<strong>固定压入 0.2 mm</strong> 口径下，kₙ ≥ 10⁴ N/m 时法向预载同步放大至 2–2,000 N，强烈压制回弹（23 条首停、仅 1 条卸载、3 条在极软刚度下到时）。这说明讨论刚度敏感性时必须明确固定载荷还是固定压入，否则高载荷端的收敛会掩盖低预载卸载风险。</p>

{render_figure("scan1", max_h_mm=106)}

<h3>3.2　S2：tanh 低速正则化扫描（36 条算例）</h3>

<p>为检验常规数值模拟中广泛使用的无内态粘性平滑律 R = μₖ N tanh(v/ε) 是否适用于粉笔虚线，S2 在 μₖ = 0.35 下交叉扫描 4 档 kₙ（1,000–31,623 N/m）与 9 档正则化速度 ε（10⁻⁴–1 m/s）。由于 tanh 律在 v = 0 处阻力必然归零，且缺乏维持零速静摩擦的内态变量，<strong>36 条算例中无一例出现相对速度过零（0/36 首停）</strong>：34 条一直滑至 12 ms 时限，仅 2 条在 ε = 1 m/s（低速摩擦斜率极度软化）时分别于 10.366 ms 与 11.445 ms 先触发法向力归零。因此，tanh 律在 v3 框架下仅能充当反面参照，不可用于停滑与痕端预言。</p>

{render_figure("scan2", max_h_mm=98)}

<h3>3.3　S3：引入 LuGre 摩擦内态与鬃毛阻尼（7 条算例）</h3>

<p>在同一低动摩擦基准（μₖ = 0.35, μₛ = 1.15μₖ, σ₂ = 5 N·s/m）下，将 tanh 替换为 6 组 LuGre 组合（σ₀ ∈ {{10⁵, 3×10⁵}} N/m × σ₁ ∈ {{0, 30, 100}} N·s/m），<strong>全部 6 组均在 3.39–4.59 ms 恢复首停</strong>，而 ε = 0.02 m/s 的 tanh 参考持续加速滑移至 12 ms 到时。按 σ₁ = 0, 30, 100 顺序，σ₀ = 10⁵ N/m 的首停跨度为 <strong>0.428、0.401、0.652 mm</strong>，σ₀ = 3×10⁵ N/m 为 <strong>0.422、0.415、0.433 mm</strong>。可见在较软鬃毛（10⁵ N/m）叠加高阻尼（100 N·s/m）时，2.5–3.6 ms 出现显著法向力跌落与二次滑移回弹，证明 σ₀ 与 σ₁ 存在强耦合，实验上无法靠单一跨度同时反演两者，必须借助同步力—速度时域波形。</p>

{render_figure("scan3", max_h_mm=78)}

<!-- ==================== 第 4 章 ==================== -->
<h2>4　S4–S6b 装置结构、接触极限与角度—摩擦相图</h2>

<h3>4.1　S4 装置对照与 S4v1 旧几何网格映射</h3>

<p><strong>S4（3 条）</strong>考察三种实验室易调控的变动：工况 A（名义）首停 2.364 ms / 0.553 mm；工况 B 同时把 (kₓ, kᵧ) 调整为 (1000, 10⁵) N/m，首停仅小幅变为 2.445 ms / 0.535 mm（跨度 −3.2%）；工况 C 仅把板速由 0.5 降至 0.1 m/s，首停骤缩至 0.662 ms / <strong>0.0381 mm</strong>（约 1/14.5），空间沉积曲线也随之急剧浓缩。这确立了板速是单痕尺度的首要外控量。</p>

{render_figure("scan4", max_h_mm=96)}

<p><strong>S4v1（245 条）</strong>将早期 v1 模型的 7×7×5（高度比 h/L × 摩擦系数 × 法向刚度）网格通过 θ₀ = arccos(h/L) 与 μₛ/μₖ = 0.62/0.51 映射进 v3 方程。结果 <strong>80 条预载不可行、137 条首停、28 条到时、0 条卸载</strong>。图 6 清晰展示：无论法向刚度从 5,000 变到 100,000 N/m，由式（1）决定的静态可达斜边界纹丝不动，且首停跨度主要受倾角与动摩擦系数控制（0.10–2.89 mm），对 kₙ 的依赖退居次位。这说明任何跨模型版本对照，都必须先限定双版本共同可达的静平衡子域。</p>

{render_figure("scan5", max_h_mm=104)}

<h3>4.2　S5 精度分离与 S5b 罚接触向刚性接触的收敛极限</h3>

<p><strong>S5（16 条）</strong>严格区分了“物理参数不确定度”与“数值积分误差”。在全部 16 条首停算例中，将相对容差由 10⁻¹⁰ 放宽至 10⁻⁶，相对独立 DOP853 基准的跨度误差最大仅 <strong>−0.34 nm</strong>；将最大步长由 5 μs 放宽至 20 μs，偏差仅 <strong>−0.008 nm</strong>。相比之下，LuGre 刚度 σ₀ 从 10⁴ 增至 10⁶ N/m 使跨度由 <strong>1.031 mm 降至 0.484 mm</strong>（变动 547,000 nm），cₙ 从 0.1 到 10 N·s/m 变动约 7,000 nm。换言之，当前 v3 求解器的数值误差比物理标定误差小 5–6 个量级，后续误差预算的核心完全在实验参数标定。</p>

{render_figure("scan6", max_h_mm=95)}

<p><strong>S5b（21 条）</strong>通过建立独立刚性单边接触分支（在贴板阶段强制 ÿ<sub>T</sub> = 0，直接联立质心平动与转动方程反解约束反力 N = −A/[1/m + (a sin θ)²/I]），检验罚接触随 kₙ → ∞ 是否存在自洽刚性极限：</p>

<table>
  <thead>
    <tr>
      <th>法向接触模型与刚度</th>
      <th class="num">首停时间 (ms)</th>
      <th class="num">首次滑移跨度 (mm)</th>
      <th class="num">首停法向力 (N)</th>
      <th class="num">相对刚性极限跨度差</th>
      <th>物理与数值说明</th>
    </tr>
  </thead>
  <tbody>
    <tr><td>罚接触 kₙ = 2×10³ N/m</td><td class="num">2.019</td><td class="num">0.5184</td><td class="num">4.645</td><td class="num">−2.74%</td><td>极软接触，压入 2.0 mm，增载幅度弱</td></tr>
    <tr><td>罚接触 kₙ = 2×10⁴ N/m（名义）</td><td class="num">2.364</td><td class="num">0.5529</td><td class="num">7.652</td><td class="num">+3.73%</td><td>与刚杆转动惯量耦合呈非单调峰值</td></tr>
    <tr><td>罚接触 kₙ = 2×10⁵ N/m</td><td class="num">1.901</td><td class="num">0.5445</td><td class="num">7.080</td><td class="num">+2.16%</td><td>过渡区，首停时间略短于刚性极限</td></tr>
    <tr><td>罚接触 kₙ = 2×10⁶ N/m</td><td class="num">1.971</td><td class="num">0.5335</td><td class="num">7.089</td><td class="num">+0.10%</td><td>已与刚性单边约束高度重合</td></tr>
    <tr class="total-row"><td>刚性单边约束（LCP 极限）</td><td class="num">1.976</td><td class="num">0.5330</td><td class="num">7.129</td><td class="num">0.00%</td><td>约束加速度残差 4.15×10⁻¹¹，无罚刚度参数</td></tr>
  </tbody>
</table>

{render_figure("scan7", max_h_mm=94)}

<h3>4.3　S6 单因素参数扫描与 S6b 角度—摩擦可达相图</h3>

<p><strong>S6（19 条）</strong>单独隔离了弹簧刚度、夹持偏心与驱动板速的影响：① 在 3×3 刚度平面（kₓ = 100–1000 N/m，kᵧ = 3×10⁵–3×10⁶ N/m）上，首停跨度仅在 <strong>0.548–0.555 mm</strong> 间窄幅波动，说明在硬竖向支承区单痕跨度对两向刚度不敏感；② 偏心比 b/L 由 0（质心夹持）增至 0.5（尾端夹持），同时改变了旋转力臂与静平衡初力，跨度单调扩大 <strong>37%</strong>（0.404 → 0.553 mm）；③ 板速 U 从 0.05 升至 1.0 m/s，跨度由 <strong>0.0165 mm 跃升至 1.892 mm</strong>（超线性增长）。因此实验装置必须精确记录夹持点位置 b/L 与真实匀速段板速。</p>

{render_figure("scan8", max_h_mm=78)}

<p><strong>S6b（528 条）</strong>是全量计算中规模最大的参数相图研究，包含 4 档接触口径（Soft 2×10⁴、Medium 2×10⁵、Stiff 2×10⁶、Rigid）× 10 档倾角（5°–55°）× 10 档静摩擦系数（0.15–1.00）的主网格（400 条），以及板速（51 条）、静动比（32 条）、法向阻尼（45 条）三组补充切片：</p>
<ul>
  <li><strong>主网格结构高度稳健：</strong>每张 100 点主图中，<strong>59 点在积分前被静平衡公式排除</strong>，<strong>32 点在全部四种接触口径下皆为首停</strong>，两者之间隔着一条窄带“到时区”。仅在高刚度（Stiff / Rigid）的极高倾角与高摩擦角隅（θ₀ = 40°–45°, μₛ = 1.0）出现 3 点法向力归零，未见几何开缝。</li>
  <li><strong>切片揭示边界的物理归属：</strong>在 θ₀ = 20° 的板速切片中，静平衡门槛为 μₛ ≈ 0.361；紧贴门槛右侧的 μₛ = 0.37–0.40 在低板速（0.1–0.2 m/s）出现 3 点法向力归零（因滑移制动不足以压住抬升力矩），而 μₛ ≥ 0.50 在三档板速下全部首停。静动比 μₛ/μₖ 增至 2.0 时动摩擦过低而转入到时区；法向阻尼 cₙ 跨越 1–100 N·s/m 完全不改变事件分类。</li>
</ul>

{render_figure("angle_friction", max_h_mm=96)}
{render_figure("scan10", max_h_mm=104)}

<!-- ==================== 第 5 章 ==================== -->
<h2>5　S7–S8 痕端沉积趋势与有限足迹光学成像</h2>

<h3>5.1　S7：摩擦本构决定痕端沉积趋势的定性符号</h3>

<p>S7 在完全相同的名义机械结构下，对比干 LuGre、含阻尼 LuGre（σ₁ = 30, σ₂ = 5 N·s/m）与 tanh（ε = 0.02 m/s）三种切向本构，并同时提取 M1 与 M2 的空间沉积剖面：</p>

<table>
  <thead>
    <tr>
      <th>切向摩擦本构</th>
      <th>事件终点</th>
      <th class="num">首停跨度 (mm)</th>
      <th class="num">M1 末段/中段比</th>
      <th class="num">M2 末段/中段比</th>
      <th>核心判别意义</th>
    </tr>
  </thead>
  <tbody>
    <tr><td><strong>干 LuGre（σ₁=σ₂=0）</strong></td><td>2.364 ms 首停</td><td class="num">0.553</td><td class="num"><strong>1.538</strong>（抬升）</td><td class="num"><strong>1.326</strong>（抬升）</td><td>M1、M2 同向抬升，差异主要在起笔区</td></tr>
    <tr><td><strong>含阻尼 LuGre（σ₁=30, σ₂=5）</strong></td><td>0.903 ms 首停</td><td class="num">0.119</td><td class="num"><strong>1.477</strong>（抬升）</td><td class="num"><strong>0.618</strong>（下降）</td><td><strong>定性反向分叉：</strong>若独立标定阻尼，可区分 M1/M2</td></tr>
    <tr><td><strong>tanh（ε = 0.02 m/s）</strong></td><td>12.0 ms 到时</td><td class="num">0.647（覆盖）</td><td class="num">—（振荡）</td><td class="num">—（振荡）</td><td>不出现首停，后段反复振荡形成多峰伪影</td></tr>
  </tbody>
</table>

{render_figure("scan11", max_h_mm=96)}

<h3>5.2　S8：有限足迹与实测照片配准（72 情景 + 48 次配准）</h3>

<p>即使力学端给出了高分辨率的 M1/M2 空间分布，相机拍到的依然是“粉笔有限接触足迹卷积 + 光学点扩散模糊 + 相机灰度响应”后的结果。S8 将名义单痕的 M1 与 M2 分别映射到 4 档假定源跨度（2、4、8、16 px），与点足迹、直立足迹和倾斜足迹（半高 27 px、横向高斯宽 1.5 px、倾斜斜率 0.31 px/px）卷积，再施加 0.7 px 光学模糊及线性/饱和/截顶三种相机响应，形成 <strong>72 个前向情景</strong>；并将 24 组线性投影与实测 44 号、51 号笔痕在 ±30 px 窗口内做平移（步长 0.25 px）+ 非负增益最优配准（共 <strong>48 次照片对照</strong>）。</p>

{render_figure("footprints", max_h_mm=72)}
{render_figure("photo_scores", max_h_mm=74)}

<div class="callout warn">
  <div class="callout-title">关键否定性结论：单痕照片难以独立分辨 M1 与 M2</div>
  在 4 px 源跨度、倾斜足迹下，44 号笔痕对 M1 与 M2 的归一化均方根误差（NRMSE）分别为 <strong>0.1070</strong> 与 <strong>0.1071</strong>，51 号笔痕分别为 <strong>0.1780</strong> 与 <strong>0.1782</strong>——两条曲线在图 14 中几乎完全重合。有限斜足迹把窄源大幅展宽，充当了强低通滤波器；若仅凭单痕照片的灰度轮廓做反演，足迹几何、源跨度与相机增益会吸收掉沉积机制差异。因此，辨别沉积律必须跳出“单痕形状拟合”，转向受控载荷下的跨速度总量比较（即 E2）。
</div>

<!-- ==================== 第 6 章 ==================== -->
<h2>6　E1–E2 参数可辨识性与沉积机制实验判别</h2>

<h3>6.1　E1：斜面静摩擦夹逼向首次滑移的传递（56 条算例）</h3>

<p>基于 2026-10-29 斜面初测（板长 60.0 cm，最高不滑高度 33.9 cm、最低起滑高度 34.0 cm），在同条件夹逼假设下得静摩擦区间 <strong>μₛ ∈ [0.68477, 0.68775]</strong>，中点 <strong>0.68626</strong>。将其代入 v3 动力学并跨 7 档板速（5–500 mm/s）× 8 组摩擦配置共算 56 条（56/56 首停）：</p>
<ul>
  <li><strong>低速段（10 mm/s）：</strong>用 E1 中点替换名义 μₛ = 0.62，首次滑移跨度由 <strong>2.640 μm</strong> 降至 <strong>2.511 μm</strong>（E1 上下界 2.508–2.513 μm）；若待标定的 μₖ 在 0.40–0.60 变动则跨度为 2.810–2.354 μm，vₛ 在 5–20 mm/s 变动为 2.865–2.316 μm——待标定动参数的不确定度远大于 E1 夹逼宽度。</li>
  <li><strong>高速段（500 mm/s）：</strong>E1 中点与名义 μₛ 均给出 <strong>0.553 mm</strong>（几乎无差），但 μₖ = 0.40 时跨度飙升至 <strong>2.359 mm</strong>，μₖ = 0.60 时骤降至 <strong>0.342 mm</strong>。这表明斜面实验只能锁住低速起滑阈值，高速单痕长度完全由动摩擦平台 μₖ 主宰。</li>
</ul>

<h3>6.2　E2：稳态扫速实验设计、1,000 次合成回收与 M1/M2 判别比</h3>

<p>在固定 E1 中点 μₛ = 0.68626、每档重复 3 次、单次摩擦系数测量标准差 0.01 的情景下，E2 用 Fisher 信息/局部协方差与每组 1,000 次蒙特卡洛合成回归比较三套扫速方案，并计算恒载稳态下 M2 相对 M1 的跨速度沉积比：</p>

<div class="two-col">
  <div class="mini-card">
    <h4>表 6-1　E2 三套扫速方案对特征速度 vₛ 的局部标准误（mm/s）</h4>
    <table style="margin:3px 0 0 0; font-size:7.6pt;">
      <thead><tr><th>扫速设计（mm/s）</th><th class="num">vₛ=5</th><th class="num">vₛ=10</th><th class="num">vₛ=20</th></tr></thead>
      <tbody>
        <tr><td>5, 10, 20, 50, 100, 200（6 档）</td><td class="num">0.233</td><td class="num">0.421</td><td class="num">0.839</td></tr>
        <tr><td><strong>5, 10, 20, 50（4 档推荐）</strong></td><td class="num"><strong>0.243</strong></td><td class="num"><strong>0.457</strong></td><td class="num"><strong>0.952</strong></td></tr>
        <tr><td>20, 50, 100, 200（缺低速）</td><td class="num" style="color:#b44620;">~52,515</td><td class="num">2.570</td><td class="num">0.954</td></tr>
      </tbody>
    </table>
    <p style="margin:4px 0 0 0; font-size:7.5pt; color:#475569;">缺 5、10 mm/s 低速档时，指数项 exp[−(U/vₛ)²] 衰减殆尽，vₛ=5 mm/s 完全丧失辨识能力；四档低速设计即可取得接近六档的精度。</p>
  </div>
  <div class="mini-card">
    <h4>表 6-2　四档设计 1,000 次合成回收与跨度误差传播</h4>
    <table style="margin:3px 0 0 0; font-size:7.5pt;">
      <thead><tr><th>真值 vₛ</th><th class="num">回收中位数 (95% 分位)</th><th class="num">10 mm/s 跨度 (μm)</th><th class="num">5/50 沉积比 (M2)</th></tr></thead>
      <tbody>
        <tr><td>5 mm/s</td><td class="num">5.005 (4.566–5.480)</td><td class="num">2.865 ± 0.021</td><td class="num"><strong>1.1271</strong></td></tr>
        <tr><td>10 mm/s</td><td class="num">9.990 (9.116–10.872)</td><td class="num">2.511 ± 0.018</td><td class="num"><strong>1.2692</strong></td></tr>
        <tr><td>20 mm/s</td><td class="num">19.997 (18.170–21.984)</td><td class="num">2.316 ± 0.006</td><td class="num"><strong>1.3238</strong></td></tr>
      </tbody>
    </table>
    <p style="margin:4px 0 0 0; font-size:7.5pt; color:#475569;">注：20 mm/s 板速下传播跨度依次为 6.054±0.057、5.872±0.051、5.119±0.038 μm；M1 的 5/50 稳态沉积比恒为 <strong>1.0000</strong>。</p>
  </div>
</div>

{render_figure("friction", max_h_mm=84)}

<!-- ==================== 第 7 章 ==================== -->
<h2>7　S9 首停后连续接触与 2026-12-01 全实验推演及稳定性诊断</h2>

<h3>7.1　S9：越过首停积分至 50 ms 能否自然产生空白段？（3 条算例）</h3>

<p>S9 在首停瞬间完整保留全部 7 个状态变量（含 LuGre 鬃毛内态 z），允许相对速度 v 反向穿过零点并持续积分至 50 ms（或在首次法向失去接触时停止）。结果显示三档板速均运行至 50 ms 且全程保持正法向力，但运动形态已从单向滑移转为高频接触内往返黏滑：</p>

<table>
  <thead>
    <tr>
      <th class="num">板速 U (m/s)</th>
      <th class="num">首次跨度 (mm)</th>
      <th class="num">50 ms 覆盖宽度 (mm)</th>
      <th class="num">累计往返路程 (mm)</th>
      <th class="num">全程最小法向力 (N)</th>
      <th class="num">50 ms 末法向力 (N)</th>
      <th class="num" style="white-space:nowrap;">向下过零次数</th>
    </tr>
  </thead>
  <tbody>
    <tr><td class="num">0.1</td><td class="num">0.0381</td><td class="num">0.1748</td><td class="num">0.2427</td><td class="num">3.713</td><td class="num">~7.5</td><td class="num">57</td></tr>
    <tr><td class="num">0.5</td><td class="num">0.5529</td><td class="num">0.9593</td><td class="num">1.1073</td><td class="num">2.705</td><td class="num">~25.5</td><td class="num">26</td></tr>
    <tr><td class="num">1.0</td><td class="num">1.8915</td><td class="num">2.3839</td><td class="num">2.5474</td><td class="num">3.357</td><td class="num">~55.5</td><td class="num">28</td></tr>
  </tbody>
</table>

<p><strong>物理机制解读：</strong>图 16 下排最引人注目的现象是法向力在 50 ms 内伴随脉动持续攀升（1.0 m/s 末达 55 N 以上）。原因在于当前 v3 边界条件把弹簧锚点固定在实验室坐标系，黑板持续沿 −x 拖行导致水平弹簧不断拉长，经倾斜刚杆不断向板面方向楔紧增压，从而把尖端牢牢压在板面上只做微幅往返。这明确指出：<strong>单靠固定锚点下的单次接触动力学尚不能自然复现 4–5 mm 间距的宏观周期虚线</strong>；真实周期虚线的空白段形成，需要进一步引入手部随动/周期释放、离面—撞击—再接触边界或失稳极限环。</p>

{render_figure("post_stop", max_h_mm=90)}

<h3>7.2　2026-12-01 全实验推演与 3-DOF 7×7 线性稳定性诊断（式 6、7、10、14–16）</h3>

<p>在 2026-12-01 全量复核中，新增 <code>code/v3_experiment_deductions.py</code> 补齐了对照全项目实验体系（E1–E8 与四项同步对照）的 214 组定量推演，特别是对完整 3-DOF + 干 LuGre 的 7×7 线性化雅可比矩阵做了全速与参数特征值扫描（解析矩阵与 <code>Benchmark.rhs</code> 数值雅可比最大相对偏差仅 <strong>1.006×10⁻⁹</strong>）：</p>

<ol>
  <li><strong>对照 1（式 7 稳滑平衡倾角锁定律，36 组）：</strong>在 N₀ = 4 N、E1 中点 μₛ = 0.686、μₖ = 0.51、vₛ = 10 mm/s 下，共点无力偶夹持的稳滑平衡角 θ₀ 随板速由 <strong>33.14°（5 mm/s）</strong> 降至 <strong>30.11°（10 mm/s）</strong>、<strong>27.37°（20 mm/s）</strong> 与 <strong>27.22°（50–200 mm/s）</strong>。倾角对锁定摩擦系数的灵敏度 ∂μ<sub>lock</sub>/∂θ₀ ≈ 0.0219–0.0247 /deg，要求侧视视频测角误差 <strong>≤ 0.4°</strong> 才能使角度引入的摩擦误差不超过 0.01。</li>
  <li><strong>阶段 B2-Start（式 6 零初载起笔 s² 爬坡，30 组）：</strong>在 σ₀ = 10⁵ N/m、N₀ = 4 N 下，特征滑移长度 ℓ = G₀/σ₀ 仅 <strong>25.9 μm（5 mm/s）</strong> 与 <strong>20.5 μm（20 mm/s）</strong>，弛豫时间 τ 为 <strong>5.18 ms</strong> 与 <strong>1.03 ms</strong>。由于 25 μm 小于常规光学拍摄像素（约 69 μm/px），难以仅凭照片分辨起笔 s² 爬坡，因此 B2-Start 必须优先使用 <strong>≥ 2–5 kS/s 高频切向力曲线 R(t)</strong> 反演 σ₀，且须用定角刚性夹具防止零初切向力起步时粉笔回转卸载。</li>
  <li><strong>对照 2（式 10 接触记忆全通移相，30 组）：</strong>5–20 mm/s、50–200 Hz 调制下相位滞后可达 <strong>−35.7° 至 −162.5°</strong>，但对应板面峰位后移上界为 2ℓ₀ ≈ <strong>40.8 μm</strong>，同样小于常规单像素尺度，建议与力—速度相频曲线同步测量。</li>
  <li><strong>对照 3 &amp; 4（式 14–16 完整 3-DOF 线性特征值诊断，118 组）：</strong>图 17 揭示了四大截然不同的动力学稳定/失稳区（见下表）。</li>
</ol>

<table>
  <thead>
    <tr>
      <th>工况区间（E1 中点 μₛ=0.686, μₖ=0.51, vₛ=10 mm/s）</th>
      <th>主导特征根 λ</th>
      <th>失稳物理类型</th>
      <th>对实验方案与对照 4 的直接指导</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>低速 Stribeck 区</strong><br/>U = 5, 10, 20 mm/s；kₙ = 2×10⁴, cₙ = 1</td>
      <td>Re(λ) = <strong>+657 至 +2106 s⁻¹</strong><br/>（实根主导；5 mm/s 另含 2598 Hz 弱颤振 +0.072 s⁻¹）</td>
      <td><span class="badge badge-orange">机制 A 强失稳</span></td>
      <td>无阻尼共点弹簧夹持在 5–20 mm/s 必然黏滑（kₓ 增至 5×10⁴ 仍失稳）；<strong>E2 稳态扫速须用刚性定角或加结构阻尼</strong>，共点弹簧 5–20 mm/s 可直接作机制 A 窗口。</td>
    </tr>
    <tr>
      <td><strong>名义软接触高速区</strong><br/>U = 50–1000 mm/s；kₙ = 2×10⁴, cₙ = 1</td>
      <td>λ₁ = <strong>+9.46 至 +19.25 s⁻¹</strong><br/>（纯实根；2417 Hz 振荡模态衰减 −7.71 s⁻¹）</td>
      <td><span class="badge badge-gray">几何静态发散</span></td>
      <td>软法向接触下共点无力偶夹持呈现类倒立摆倾倒发散；仅当降阻尼至 cₙ = 0.1 时 2416 Hz 模态才转为 +4.56 s⁻¹ 颤振。</td>
    </tr>
    <tr>
      <td><strong>中硬接触高速颤振窗</strong><br/>U = 500 mm/s；kₙ = 1–5×10⁵, cₙ ≤ 1</td>
      <td>kₙ=2×10⁵, cₙ=1: <strong>+39.85 ± 15365i</strong> (2445 Hz)<br/>kₙ=5×10⁵, cₙ=1: <strong>+90.45 ± 15771i</strong> (2510 Hz)</td>
      <td><span class="badge badge-blue">纯机制 B 颤振</span></td>
      <td>静态发散消失，转为纯振荡起振；但在 2.4–2.5 kHz 下 <strong>ωτ ≈ 0.62–0.64</strong>，精确环路功 W<sub>r</sub>=∮(−r)du<sub>T</sub> &gt; 0 而忽略 τ 的式 (15) 近似 W<sub>kn</sub>=μ₀kₙ∮h<sub>T</sub>du<sub>T</sub> &lt; 0！<strong>高频对照 4 须直接用实测切向力做环路积分。</strong></td>
    </tr>
    <tr>
      <td><strong>高阻尼或超硬接触高速区</strong><br/>U = 500 mm/s；cₙ = 10 或 kₙ = 2×10⁶</td>
      <td>全部 7 个特征根<br/>Re(λ) <strong>≤ −1.68 s⁻¹</strong></td>
      <td><span class="badge badge-green">完全线性稳定</span></td>
      <td>稳滑平衡渐近稳定，小扰动不自激起振；若要出现虚线，须依赖大扰动亚临界跳变或非平坦摩擦律。</td>
    </tr>
  </tbody>
</table>

{render_figure("stability_overview", max_h_mm=104)}

<!-- ==================== 第 8 章 ==================== -->
<h2>8　2026-12-01 全量独立审计、结论边界与实验路线</h2>

<h3>8.1　四重独立核验结果</h3>

<p>为确保全部 v3 计算结论无实现 bug、无积分失真、无历史篡改，2026-12-01 在独立目录 <code>simulations/V3_全量复核_2026-12-01/</code> 完成完整重算与独立审计（<code>code/tools/audit_v3_recalc.py</code>），四重检验全部通过：</p>

<ul>
  <li><strong>逐字节复现校验（100%）：</strong>独立重跑得到的单痕 <code>summary.json</code> / <code>trajectory.csv</code>（4,001 行）/ <code>profile.csv</code>（200 行）与全量 <code>summary.json</code> / 9 份 CSV（含 1,074 条 <code>cases.csv</code>、12,400 行 <code>profiles.csv</code>、2,628 行 <code>footprints.csv</code>、48 行 <code>photo_comparison.csv</code> 及 4 份 E2 表）与 2026-11-17 历史归档 <strong>SHA-256 逐字节完全一致</strong>（最大绝对差与相对差均为 0）。</li>
  <li><strong>第一性原理方程校验：</strong>脱离原脚本用中心有限差分独立重算 Euler–Lagrange 方程，覆盖罚接触干/黏性 LuGre、tanh、偏心夹持与刚性接触 5 类配置，与 <code>Benchmark.rhs</code> 最大相对误差 <strong>4.05×10⁻⁸</strong>，刚性接触加速度约束 ÿ<sub>T</sub> = 0 残差 <strong>4.15×10⁻¹¹</strong>。</li>
  <li><strong>跨积分器抽检（LSODA vs DOP853）：</strong>抽取覆盖 S0、S1、S2、S4、S5b、S6b、S7、E1、S9 的 13 组代表工况，用高阶 <code>DOP853</code>（<code>rtol=1e-10, atol=1e-12, max_step=5 μs</code>）独立积分：终点事件 <strong>13/13 完全一致</strong>，首停/卸载时间相对差 <strong>≤ 1.76×10⁻⁷</strong>，首停/卸载跨度相对差 <strong>≤ 4.43×10⁻⁸</strong>（50 ms 多重回划 S9 为 3.77×10⁻⁶）。批算自身最大几何—速度坐标差 4.82×10⁻¹⁰ m，空间分箱守恒误差 1.69×10⁻¹⁴，足迹/模糊守恒误差 4.44×10⁻¹⁶；唯一接近千分之一量级的检验项是 S1 极硬快速卸载（kₙ=10⁷ N/m）的瞬时功率直接积分口径差（0.094%），首停类算例均 ≤ 3.09×10⁻⁵。</li>
  <li><strong>完整 3-DOF 全局能量守恒审计（见表 8-1）：</strong>检验 Δ(T + V<sub>g</sub> + V<sub>spring</sub> + V<sub>normal</sub> + E<sub>z</sub>) = W<sub>board</sub> − D<sub>c<sub>n</sub></sub> − D<sub>irr</sub>，五组代表轨迹相对误差全部低于 <strong>8.0×10⁻⁹</strong>；同时 <code>check_regression.py</code>（含新增 5 项 v3 断言共 <strong>27/27</strong>）与 <code>check_observation_model.py</code> 全部通过。</li>
</ul>

<table>
  <thead>
    <tr>
      <th>审计轨迹</th>
      <th>终点与时长</th>
      <th class="num">ΔE<sub>tot</sub> (mJ)</th>
      <th class="num">黑板输入功 W<sub>board</sub> (mJ)</th>
      <th class="num">法向阻尼耗散 D<sub>cn</sub> (mJ)</th>
      <th class="num">切向不可逆耗散 D<sub>irr</sub> (mJ)</th>
      <th class="num" style="white-space:nowrap;">全局相对残差</th>
    </tr>
  </thead>
  <tbody>
    <tr><td><code>S0_nominal_penalty</code></td><td>首停 2.364 ms</td><td class="num">1.889179</td><td class="num">3.162107</td><td class="num">0.015962</td><td class="num">1.256966</td><td class="num"><strong>7.96 × 10⁻⁹</strong></td></tr>
    <tr><td><code>S5b_nominal_rigid</code></td><td>首停 1.976 ms</td><td class="num">1.628934</td><td class="num">3.235948</td><td class="num">0.000000</td><td class="num">1.607014</td><td class="num"><strong>3.83 × 10⁻⁹</strong></td></tr>
    <tr><td><code>S9_010_50ms</code> (0.1 m/s)</td><td>到时 50.0 ms</td><td class="num">10.132356</td><td class="num">10.450075</td><td class="num">0.013121</td><td class="num">0.304597</td><td class="num"><strong>2.02 × 10⁻⁹</strong></td></tr>
    <tr><td><code>S9_050_50ms</code> (0.5 m/s)</td><td>到时 50.0 ms</td><td class="num">112.147175</td><td class="num">115.158346</td><td class="num">0.253754</td><td class="num">2.757417</td><td class="num"><strong>2.14 × 10⁻⁹</strong></td></tr>
    <tr><td><code>S9_100_50ms</code> (1.0 m/s)</td><td>到时 50.0 ms</td><td class="num">364.338274</td><td class="num">372.643150</td><td class="num">0.535463</td><td class="num">7.769411</td><td class="num"><strong>2.96 × 10⁻⁹</strong></td></tr>
  </tbody>
</table>

<h3>8.2　当前结论边界与面向实验室的下一步行动</h3>

<div class="two-col">
  <div class="mini-card" style="border-top:3px solid #c85a32;">
    <h4>严格结论边界（切勿越界外推）</h4>
    <ul style="margin:3px 0 0 0; padding-left:15px; font-size:7.9pt;">
      <li><strong>情景参数而非装置实测值：</strong>除 E1 斜面夹逼区间外，kₓ, kᵧ, kₙ, cₙ, σ₀, μₖ, vₛ 与偏心比 b/L 均为标定前情景设定，不可将名义 0.553 mm 等数值直接当作实测预言。</li>
      <li><strong>单痕向多周期的物理缺口：</strong>S9 显示固定锚点下仅发生接触内微振而不离面；真实 4–5 mm 周期虚线的离面、再撞击与非线性稳定极限环仍待阶段 E 闭合。</li>
      <li><strong>光学标定尚待补齐：</strong>S8 照片对比允许平移与增益微调，且 44 号曾参与足迹几何设定；绝对沉积质量换算系数 κ, β 与相机线性区间尚未独立标定。</li>
    </ul>
  </div>
  <div class="mini-card" style="border-top:3px solid #15803d;">
    <h4>下一步实验执行路线（衔接 12-01 E2/E6 手册）</h4>
    <ul style="margin:3px 0 0 0; padding-left:15px; font-size:7.9pt;">
      <li><strong>阶段 A（标定与光学定型）：</strong>实测夹持几何 (L, a, b, m)、两向刚度 (kₓ, kᵧ) 与板速曲线；锁死三脚架与手动曝光、原位先拍空板再划线（CV ≤ 5%）。</li>
      <li><strong>阶段 B1（E2/E6 同步扫速）：</strong>按 5/10/20/50 mm/s × 2/4 N 采集稳态摩擦与单位行程沉积量，检验对照 1（测角 ≤ 0.4°）并直接判别 M1（=1.00）vs M2（情景 1.13–1.32）。</li>
      <li><strong>阶段 B2 与 C–E（瞬态与周期）：</strong>用 ≥2–5 kS/s 高频切向力曲线约束 σ₀；进入高频颤振与完整虚线周期实验时，直接对实测切向力做环路功积分 ∮(−r)du<sub>T</sub> 验证机制 A/B。</li>
    </ul>
  </div>
</div>

<!-- ==================== 附录 ==================== -->
<h2 class="page-break">附录　全部 17 张输出结果原图索引与溯源清单</h2>

<p>本报告内嵌的全部 17 张图片均直接读取自仓库内原始 PNG 输出文件，未经过重绘、裁切或有损压缩。下表给出每张原图的精确仓库路径、原始像素分辨率与对应研究内容，便于回溯核查与复现：</p>

<table class="breakable" style="font-size:7.5pt;">
  <thead>
    <tr>
      <th class="num" style="width:38px;">图号</th>
      <th style="width:43%;">仓库原始路径</th>
      <th class="num" style="width:60px;">像素尺寸</th>
      <th class="num" style="width:52px;">文件大小</th>
      <th>图题与对应研究模块</th>
    </tr>
  </thead>
  <tbody>
    {appendix_table}
  </tbody>
</table>

<p style="font-size:7.6pt; color:#64748b; margin-top:6px;">
  <strong>复现入口：</strong>在仓库根目录依次执行 <code>python -B code/v3_single_mark.py</code>、<code>python -B code/v3_recalculate.py</code>、<code>python -B code/tools/audit_v3_recalc.py</code>、<code>python -B code/v3_experiment_deductions.py</code> 与 <code>python -B code/tools/check_regression.py</code>；本 PDF 由 <code>python -B code/tools/build_v3_full_report_pdf.py</code> 一键重建。
</p>

</body>
</html>
"""


def find_edge() -> Path:
    for p in EDGE_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError("未找到 Microsoft Edge 或 Google Chrome，无法执行无头 PDF 打印。")


def build_pdf(out_pdf: Path = OUT_PDF) -> Path:
    html_str = build_html()
    edge = find_edge()
    out_pdf.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="v3_pdf_") as td:
        html_path = Path(td) / "v3_full_report.html"
        html_path.write_text(html_str, encoding="utf-8")
        file_url = html_path.resolve().as_uri()

        cmd = [
            str(edge),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--no-pdf-header-footer",
            "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=10000",
            f"--print-to-pdf={out_pdf.resolve()}",
            file_url,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if res.returncode != 0 or not out_pdf.exists():
            raise RuntimeError(
                f"Edge PDF 生成失败 (code={res.returncode})\nSTDOUT: {res.stdout}\nSTDERR: {res.stderr}"
            )

    return out_pdf


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT_PDF
    pdf_path = build_pdf(target)
    size_mb = pdf_path.stat().st_size / (1024 * 1024)
    print(f"PDF 生成成功: {pdf_path} ({size_mb:.2f} MB)")
    try:
        import pymupdf
        doc = pymupdf.open(pdf_path)
        print(f"总页数: {len(doc)}")
        total_imgs = sum(len(page.get_images(full=True)) for page in doc)
        print(f"PDF 内嵌图像对象数: {total_imgs}")
        doc.close()
    except Exception as exc:
        print(f"PyMuPDF 检查跳过: {exc}")
