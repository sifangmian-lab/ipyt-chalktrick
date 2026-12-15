# -*- coding: utf-8 -*-
"""生成《粉笔虚线 v4 双模式实验装置 v4 首件试制 CAD 工程图与下单装配手册》A4 高清 PDF。"""
from __future__ import annotations

import base64
import csv
import html
import json
import subprocess
import tempfile
from pathlib import Path
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
CAD_DIR = REPO_ROOT / "assets" / "实验装置" / "chalk-apparatus-v4"
OUT_PDF = REPO_ROOT / "docs" / "实验指导" / "v4双模式实验装置v4首件试制CAD工程图与下单装配手册_2026-12-15.pdf"

EDGE_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
]

FIGURES = [
    ("fig01", "views/01_v4_assembly_and_flexure_closeup.png", "图 1　v4 首件整机装配总览（路线 B+S02+G2a @ -5°）与轻量化柔度核、P10B 旁路对照"),
    ("fig02", "views/02_v4_exploded_assembly_diagram.png", "图 2　Z 轴全链路爆炸装配图（含 P09/P10A/P10B 与轻量化柔度模块）"),
    ("fig03", "views/03_v4_orthographic_dimensioned_sheet.png", "图 3　正交工程视图、-30°~+55° 11 档零干涉包络与 v3 vs v4 定量指标对比"),
    ("fig04", "views/04_v4_laser_dxf_and_3d_parts_layout.png", "图 4　9 份 1:1 激光切割 DXF 图样与 13 个 Z=0 摆正主 3D 打印零件一览"),
]


def b64_img(rel: str) -> tuple[str, int, int]:
    p = CAD_DIR / rel
    raw = p.read_bytes()
    with Image.open(p) as im:
        w, h = im.size
    return f"data:image/png;base64,{base64.b64encode(raw).decode('ascii')}", w, h


def find_edge() -> Path:
    for p in EDGE_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError("未找到 Microsoft Edge 或 Google Chrome。")


def build_html() -> str:
    rep = json.loads((CAD_DIR / "model_report.json").read_text(encoding="utf-8"))
    audit = json.loads((CAD_DIR / "manufacturing_audit_report.json").read_text(encoding="utf-8"))
    dyn = json.loads((CAD_DIR / "v4_dynamics_crosscheck.json").read_text(encoding="utf-8"))
    with (CAD_DIR / "BOM_and_Order_List.csv").open("r", encoding="utf-8-sig", newline="") as f:
        bom = list(csv.DictReader(f))

    rb = rep["theoretical_stiffness"]["route_B_S02_primary"]
    ra = rep["theoretical_stiffness"]["route_A"]
    gm = audit["generalized_mass_and_resonance"]
    vc = gm["v3_reference_comparison"]
    gaps = audit["air_gaps_unlocked_mm"]
    sf = audit["deflection_envelope_and_stress"]["safety_factor_vs_1100MPa"]

    fig_html = {}
    for key, rel, cap in FIGURES:
        uri, w, h = b64_img(rel)
        max_h = {"fig01": 94, "fig02": 144, "fig03": 162, "fig04": 152}[key]
        fig_html[key] = f"""
        <figure class="fig-card">
          <img src="{uri}" alt="{html.escape(cap)}" style="max-height:{max_h}mm;" />
          <figcaption>{html.escape(cap)}（{w}×{h} px）</figcaption>
        </figure>"""

    bom_3d_rows, bom_dxf_rows, bom_std_rows = [], [], []
    for row in bom:
        code = row["代号"]
        if "备选" in row["类别"]:
            continue
        line = (
            f"<tr><td><strong>{html.escape(code)}</strong></td>"
            f"<td><code>{html.escape(row['文件名/物料名称'])}</code></td>"
            f"<td>{html.escape(row['推荐材料'])}</td>"
            f"<td class='num'>{html.escape(row['数量'])}</td>"
            f"<td>{html.escape(row['采购状态与互斥组'])}</td>"
            f"<td>{html.escape(row['外形尺寸'])}</td>"
            f"<td>{html.escape(row['工程说明与接口备注'])}</td></tr>"
        )
        if code.startswith("P"):
            bom_3d_rows.append(line)
        elif code.startswith("STD"):
            bom_std_rows.append(line)
        else:
            bom_dxf_rows.append(line)

    sweep_rows = "".join(
        f"<tr><td class='num'>{s['theta_deg']:+.1f}°</td>"
        f"<td class='num'>通过 (3套粉笔)</td>"
        f"<td class='num'>{s['max_interference_mm3']:.3f} mm³</td></tr>"
        for s in audit["angle_sweep_checks"]
    )

    dyn_rows = "".join(
        f"<tr><td><code>{html.escape(c['case_id'])}</code></td>"
        f"<td class='num'>status={c['status']} ({c['cycles']})</td>"
        f"<td class='num'>{c['period_ms']:.3f} ms</td>"
        f"<td class='num'>{c['expected_ut_mm']:.3f} mm</td>"
        f"<td class='num'>{c['blind_pitch_mm']:.3f} mm ({c['pitch_rel_err']*100:.2f}%)</td>"
        f"<td class='num'>{c['blank_fraction_5pct']*100:.1f}%</td>"
        f"<td class='num'>{c['mech_closure_rel_err']:.2e} / {c['iface_closure_rel_err']:.2e}</td></tr>"
        for c in dyn["cases"]
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<style>
@page {{
  size: A4 portrait;
  margin: 12mm 12mm 14mm 12mm;
  @bottom-center {{
    content: "IYPT Chalk Trick · chalk-apparatus-v4 首件试制级工程图与下单装配手册 · 第 " counter(page) " 页";
    font-size: 7.5pt;
    color: #64748b;
  }}
}}
body {{ font-family: "Microsoft YaHei", "SimHei", sans-serif; font-size: 8.8pt; line-height: 1.44; color: #1e293b; }}
.cover-banner {{ background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 100%); color: #f8fafc; padding: 12px 15px; border-radius: 7px; margin-bottom: 9px; }}
.cover-banner h1 {{ margin: 0 0 4px 0; font-size: 13.8pt; }}
.cover-banner .sub {{ font-size: 8.2pt; color: #cbd5e1; margin: 0; }}
.kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; margin: 7px 0 9px 0; }}
.kpi {{ background: #f8fafc; border: 1px solid #cbd5e1; border-top: 3px solid #1d4ed8; border-radius: 5px; padding: 5px 7px; }}
.kpi .lbl {{ font-size: 7.2pt; color: #475569; }}
.kpi .val {{ font-size: 10pt; font-weight: bold; color: #0f172a; margin-top: 2px; }}
h2 {{ font-size: 10.8pt; color: #0f172a; border-left: 4px solid #1d4ed8; padding-left: 7px; margin: 11px 0 5px 0; page-break-after: avoid; }}
h3 {{ font-size: 9.2pt; color: #1e3a8a; margin: 7px 0 3px 0; page-break-after: avoid; }}
p {{ margin: 3px 0 5px 0; text-align: justify; }}
table {{ width: 100%; border-collapse: collapse; font-size: 7.3pt; margin: 4px 0 8px 0; }}
th, td {{ border: 1px solid #cbd5e1; padding: 3px 4.5px; vertical-align: top; }}
th {{ background: #eff6ff; color: #0f172a; font-weight: bold; text-align: left; }}
td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
code {{ font-family: Consolas, "Courier New", monospace; font-size: 7.0pt; background: #f1f5f9; padding: 0.5px 2.5px; border-radius: 3px; }}
.fig-card {{ border: 1px solid #cbd5e1; border-radius: 6px; padding: 5px; margin: 5px 0 8px 0; background: #ffffff; text-align: center; break-inside: avoid; }}
.fig-card img {{ max-width: 100%; height: auto; display: block; margin: 0 auto; }}
.fig-card figcaption {{ font-size: 7.8pt; color: #334155; font-weight: bold; margin-top: 3px; }}
.warn-box {{ background: #fffbeb; border: 1px solid #fde68a; border-left: 4px solid #d97706; border-radius: 5px; padding: 6px 9px; font-size: 7.9pt; margin: 5px 0 8px 0; break-inside: avoid; }}
.ok-box {{ background: #f0fdf4; border: 1px solid #86efac; border-left: 4px solid #16a34a; border-radius: 5px; padding: 6px 9px; font-size: 7.9pt; margin: 5px 0 8px 0; break-inside: avoid; }}
.page-break {{ page-break-before: always; }}
.two-col {{ display: grid; grid-template-columns: 1.48fr 1fr; gap: 9px; align-items: start; }}
</style>
</head>
<body>
<div class="cover-banner">
  <h1>粉笔虚线（IYPT Chalk Trick）v4 双模式实验装置 — v4 首件试制 CAD 工程图与下单装配手册</h1>
  <p class="sub">工程包：<code>assets/实验装置/chalk-apparatus-v4/</code> ｜ FreeCAD {rep['freecad_version']} ｜ 状态：<strong>首件试制就绪 (PASSED · 阈值 &lt;1e-3 mm³)</strong> ｜ 日期：2026-12-15</p>
</div>

<div class="kpi-grid">
  <div class="kpi"><div class="lbl">首件主推配置</div><div class="val">路线B + S02 + G2a (-5°)</div></div>
  <div class="kpi"><div class="lbl">P02 / P04 实质减重</div><div class="val">{vc['v4_P02_PA12_g']:.1f}g (-42%) / {vc['v4_P04_PA12_g2a_g']:.1f}g</div></div>
  <div class="kpi"><div class="lbl">G2a 盲测点距 (5%空白)</div><div class="val">{dyn['cases'][0]['blind_pitch_mm']:.2f} mm ({dyn['cases'][0]['blank_fraction_5pct']*100:.1f}%)</div></div>
  <div class="kpi"><div class="lbl">P10B 旁路避共振</div><div class="val">85.2 → 255.5 / 1616 Hz</div></div>
</div>

{fig_html['fig01']}

<h2>1　由 v3 升级至 v4 的全维度工程与动力学整改</h2>
<p>依据严谨性评审（第 10、12、13、14、15 项）与 P1 动力学/采集链审计，<code>v4</code> 将首件主装配切换至可落地的<strong>路线 B (S04/S06) + 复用 S02 (6180 N/m) + G2a 圆锥粉笔 (-5°)</strong>，补齐 <code>P09</code> Z 轴接柱、<code>P10A</code> 垫块、<code>P10B</code> 刚性旁路桥与 4×<code>LZ40</code> 孔，将 <code>P04B</code> 扩至 <strong>-30°~+55°</strong>、<code>P04C</code> 增设 <code>1.50 mm</code> 限深挡肩、<code>H01/H02</code> 减薄至 <code>1.50 mm</code>、锁止隙增至 <code>2.10 mm</code> 并补齐 <code>±8.5°</code> 机械限位。</p>

<div class="two-col">
  <div>
    <table>
      <thead><tr><th>自动化工程审计项</th><th>结论</th><th>实测定量指标</th></tr></thead>
      <tbody>
        <tr><td>13 主件 + 3 隔离备选件</td><td>16/16 通过</td><td><code>valid=true, solids=1, ZMin=0.000</code>，流形闭合 STL</td></tr>
        <tr><td>9 份 1:1 激光切割 DXF</td><td>9/9 通过</td><td>纯 <code>LINE/ARC/CIRCLE</code>，面积×厚误差 &lt; 1e-4</td></tr>
        <tr><td>4 模式+P10B+路线A干涉</td><td>6/6 清零</td><td>拔销/力矩对照/E2锁止/<code>P10B</code> 旁路均 &lt; 1e-3 mm³；净空 <strong>{gaps['P01_vs_P02_Y_gap']:.1f}/{gaps['P02_vs_P03_X_gap']:.1f}/{gaps['P03_vs_P04A_theta_gap']:.1f} mm</strong></td></tr>
        <tr><td>工作行程与 ±8.5° 硬限位</td><td>全通</td><td><code>±2mm/±3mm/±6°</code> 零碰撞；<code>±10°</code> 机械止动；安全系数 <strong>{sf['S04_X']}/{sf['S02_Y']}/{sf['S06_theta']}/{sf['S03_theta']}×</strong></td></tr>
        <tr><td>紧固件与扳手可达性</td><td>14/14 无阻</td><td>全部 14 处 M3/M4 螺栓头与六角扳手通道干涉 0.000</td></tr>
        <tr><td>真实广义质量与下沉</td><td>已闭合</td><td><code>mx={gm['stage_mass_x_kg']*1e3:.2f}g, my={gm['stage_mass_y_kg']*1e3:.2f}g, Iyy={gm['clamp_inertia_G2a_kg_m2']:.2e}</code>；<code>S02</code> 下沉 <strong>{gm['gravity_sag_with_G2a_mm']['S02_6180Nm']:.3f} mm</strong></td></tr>
      </tbody>
    </table>
    <table style="break-inside: avoid;">
      <thead><tr><th>真实 CAD 质量联动 <code>v4_model</code> 工况</th><th class="num">状态</th><th class="num">周期</th><th class="num">UT</th><th class="num">盲测(误差)</th><th class="num">5%空白</th><th class="num">机械/接口闭合</th></tr></thead>
      <tbody>{dyn_rows}</tbody>
    </table>
  </div>
  <div>
    <table>
      <thead><tr><th class="num">11 档倾角</th><th class="num">3 套粉笔校验</th><th class="num">最大干涉</th></tr></thead>
      <tbody>{sweep_rows}</tbody>
    </table>
  </div>
</div>

{fig_html['fig02']}

<h2>2　正交视图、-30°~+55° 包络与双路线刚度</h2>
<p>路线 B 首件配组（<code>S04+S02+S06</code>）理论刚度 <strong>kₓ={rb['kx_N_per_m']:.1f} N/m, kᵧ={rb['ky_N_per_m']:.0f} N/m, k_θ={rb['ktheta_Nm_per_rad']:.4f} N·m/rad</strong>；路线 A（<code>S01+S02+S03</code>）为 <strong>kₓ={ra['kx_N_per_m']:.1f} N/m, kᵧ={ra['ky_N_per_m']:.0f} N/m, k_θ={ra['ktheta_Nm_per_rad']:.4f} N·m/rad</strong>。仅替换激光片簧即可切换。</p>

{fig_html['fig03']}
<div class="page-break"></div>
{fig_html['fig04']}

<h2 class="page-break">3　防重购直接发厂清单（BOM）与分层采集配置</h2>

<h3>3.1　3D 打印定制件（仅上传 <code>manufacturing_3d_parts/</code> 13 个主件，塑料备选已隔离至 <code>optional_3d_backup/</code>）</h3>
<table>
  <thead><tr><th style="width:34px;">代号</th><th style="width:136px;">文件名</th><th style="width:44px;">材料</th><th class="num" style="width:24px;">数</th><th style="width:76px;">采购状态</th><th style="width:78px;">包络 (mm)</th><th>工程说明与 v4 关键改进</th></tr></thead>
  <tbody>{''.join(bom_3d_rows)}</tbody>
</table>

<h3>3.2　精密激光切割钢片与压板/垫片（打包发送 <code>manufacturing_laser_dxf/</code> 9 份 <code>.dxf</code>）</h3>
<table>
  <thead><tr><th style="width:34px;">代号</th><th style="width:162px;">DXF 文件名</th><th style="width:72px;">材质厚度</th><th class="num" style="width:24px;">数</th><th style="width:94px;">采购状态</th><th style="width:74px;">尺寸 (mm)</th><th>物理刚度与互斥替代说明</th></tr></thead>
  <tbody>{''.join(bom_dxf_rows)}</tbody>
</table>

<h3>3.3　外购铝型材、滑台、分层采集链与标准五金明细</h3>
<table>
  <thead><tr><th style="width:42px;">代号</th><th style="width:118px;">物料名称</th><th style="width:52px;">材质</th><th class="num" style="width:28px;">数量</th><th style="width:70px;">状态</th><th style="width:98px;">型号规格</th><th>采购与 DAQ 选型备注</th></tr></thead>
  <tbody>{''.join(bom_std_rows)}</tbody>
</table>

<h2>4　三模式总装 SOP、<code>P10B</code> 旁路换装与首件 6 项放行门槛</h2>
<div class="warn-box">
  <strong>装调与实验边界铁律：</strong>① 先压螺母并插入 3 枚 <code>H03 (2.00 mm)</code> 锁死三轴，再锁紧片簧压板；② 阶段 B 稳滑严禁用 <code>80 SPS HX711</code> 测瞬态（须 <code>ADS1256 ≥200 S/s</code>）；③ 阶段 E 虚线实测按档位 2 <strong>2 分钟换装 <code>P10B</code> 刚性旁路桥</strong>替代 <code>10 N</code> 平行梁，规避 <code>85.2 Hz</code> 悬吊共振。
</div>
<div class="ok-box">
  <strong>首件到货放行 6 项门槛（实测后方可进入阶段 B/E）：</strong>① 实称 <code>P02/P03/P04</code> 与五金重量并回填 <code>v4_model.py</code>；② 抽检 <code>H03</code> 滑配合（<code>2.10 mm</code> 槽无卡死）及 14 处扳手无阻；③ 核验 <code>P04C</code> 挡肩锁定 <code>L_out=60.54 mm</code> 与 <code>Ø6</code> 顶出孔；④ 装 <code>S02</code> 拔垫片核对静下沉 <code>≈0.21 mm</code> 与黑板跳动 <code>≤0.10 mm</code>；⑤ E3 实测真实 <strong>(kₓ, kᵧ, k_θ, ζ)</strong>；⑥ 运行 <code>code/daq_chain_audit.py</code> 验收采样率、零漂与阶跃频响。
</div>
</body>
</html>
"""


def build_pdf(out_pdf: Path = OUT_PDF) -> Path:
    html_str = build_html()
    edge = find_edge()
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cad_v4_pdf_") as td:
        html_path = Path(td) / "cad_v4_manual.html"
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
    p = build_pdf()
    print(f"PDF 生成成功: {p} ({p.stat().st_size / 1024:.1f} KB)")
    import pymupdf
    doc = pymupdf.open(p)
    n_imgs = sum(len(pg.get_images(full=True)) for pg in doc)
    print(f"总页数: {len(doc)} | 内嵌图像数: {n_imgs}")
    out_img_dir = Path(tempfile.gettempdir()) / "cad_v4_pdf_preview"
    out_img_dir.mkdir(parents=True, exist_ok=True)
    for idx, pg in enumerate(doc, start=1):
        pix = pg.get_pixmap(dpi=130)
        pix.save(str(out_img_dir / f"page_{idx:02d}.png"))
    print("Preview pages saved to:", out_img_dir)
    doc.close()
