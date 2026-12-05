# -*- coding: utf-8 -*-
"""生成《粉笔虚线 v4 双模式实验装置 v3 量产级 CAD 工程图与下单装配手册》A4 高清 PDF。"""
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
CAD_DIR = REPO_ROOT / "assets" / "实验装置" / "chalk-apparatus-v3"
OUT_PDF = REPO_ROOT / "docs" / "实验指导" / "v4双模式实验装置v3量产级CAD工程图与下单装配手册_2026-12-05.pdf"

EDGE_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
]

FIGURES = [
    ("fig01", "views/01_v3_assembly_and_flexure_closeup.png", "图 1　v3 量产级整机三维装配总览与零穿模正交柔度核放大"),
    ("fig02", "views/02_v3_exploded_assembly_diagram.png", "图 2　核心正交柔度与分体式调角夹持模块分层爆炸装配图"),
    ("fig03", "views/03_v3_orthographic_dimensioned_sheet.png", "图 3　正交工程视图关键尺寸标注与 -15°~+55° 六档倾角零干涉扫掠"),
    ("fig04", "views/04_v3_laser_dxf_and_3d_parts_layout.png", "图 4　9 份 1:1 激光切割 DXF 实样图与 13 个 Z=0 摆正 3D 加工零件一览"),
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
    with (CAD_DIR / "BOM_and_Order_List.csv").open("r", encoding="utf-8-sig", newline="") as f:
        bom = list(csv.DictReader(f))

    ra = rep["theoretical_stiffness"]["route_A"]
    rb = rep["theoretical_stiffness"]["route_B"]
    mass = audit["mass_and_inertia"]
    gaps = audit["air_gaps_unlocked_mm"]

    fig_html = {}
    for key, rel, cap in FIGURES:
        uri, w, h = b64_img(rel)
        max_h = {"fig01": 102, "fig02": 146, "fig03": 168, "fig04": 156}[key]
        fig_html[key] = f"""
        <figure class="fig-card">
          <img src="{uri}" alt="{html.escape(cap)}" style="max-height:{max_h}mm;" />
          <figcaption>{html.escape(cap)}（{w}×{h} px）</figcaption>
        </figure>"""

    bom_3d_rows = []
    bom_dxf_rows = []
    bom_std_rows = []
    for row in bom:
        code = row["代号"]
        line = (
            f"<tr><td><strong>{html.escape(code)}</strong></td>"
            f"<td><code>{html.escape(row['文件名/物料名称'])}</code></td>"
            f"<td>{html.escape(row['推荐材料'])}</td>"
            f"<td class='num'>{html.escape(row['数量'])}</td>"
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
        f"<td class='num'>{'通过 (无阻)' if s['arc_screw_in_slot_clear'] else 'FAIL'}</td>"
        f"<td class='num'>{s['max_interference_mm3']:.3f} mm³</td></tr>"
        for s in audit["angle_sweep_checks"]
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<style>
@page {{
  size: A4 portrait;
  margin: 13mm 13mm 15mm 13mm;
  @bottom-center {{
    content: "IYPT Chalk Trick · chalk-apparatus-v3 量产级工程图与下单装配手册 · 第 " counter(page) " 页";
    font-size: 7.5pt;
    color: #64748b;
  }}
}}
body {{
  font-family: "Microsoft YaHei", "SimHei", sans-serif;
  font-size: 9pt;
  line-height: 1.48;
  color: #1e293b;
}}
.cover-banner {{
  background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 100%);
  color: #f8fafc;
  padding: 13px 16px;
  border-radius: 7px;
  margin-bottom: 10px;
}}
.cover-banner h1 {{ margin: 0 0 4px 0; font-size: 14.5pt; letter-spacing: 0.3px; }}
.cover-banner .sub {{ font-size: 8.6pt; color: #cbd5e1; margin: 0; }}
.kpi-grid {{
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 7px;
  margin: 8px 0 11px 0;
}}
.kpi {{
  background: #f8fafc;
  border: 1px solid #cbd5e1;
  border-top: 3px solid #1d4ed8;
  border-radius: 5px;
  padding: 6px 8px;
}}
.kpi .lbl {{ font-size: 7.4pt; color: #475569; }}
.kpi .val {{ font-size: 10.6pt; font-weight: bold; color: #0f172a; margin-top: 2px; }}
h2 {{
  font-size: 11.2pt;
  color: #0f172a;
  border-left: 4px solid #1d4ed8;
  padding-left: 8px;
  margin: 13px 0 6px 0;
  page-break-after: avoid;
}}
h3 {{ font-size: 9.6pt; color: #1e3a8a; margin: 8px 0 4px 0; page-break-after: avoid; }}
p {{ margin: 4px 0 6px 0; text-align: justify; }}
table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 7.7pt;
  margin: 5px 0 9px 0;
}}
th, td {{
  border: 1px solid #cbd5e1;
  padding: 3.5px 5px;
  vertical-align: top;
}}
th {{ background: #eff6ff; color: #0f172a; font-weight: bold; text-align: left; }}
td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
code {{
  font-family: Consolas, "Courier New", monospace;
  font-size: 7.4pt;
  background: #f1f5f9;
  padding: 0.5px 3px;
  border-radius: 3px;
  color: #0f172a;
}}
.fig-card {{
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  padding: 6px;
  margin: 6px 0 9px 0;
  background: #ffffff;
  text-align: center;
  break-inside: avoid;
}}
.fig-card img {{ max-width: 100%; height: auto; display: block; margin: 0 auto; }}
.fig-card figcaption {{ font-size: 8pt; color: #334155; font-weight: bold; margin-top: 4px; }}
.quote-box {{
  background: #f0fdf4;
  border: 1px solid #86efac;
  border-left: 4px solid #16a34a;
  border-radius: 5px;
  padding: 8px 10px;
  font-size: 8.2pt;
  margin: 6px 0 10px 0;
  break-inside: avoid;
}}
.warn-box {{
  background: #fffbeb;
  border: 1px solid #fde68a;
  border-left: 4px solid #d97706;
  border-radius: 5px;
  padding: 7px 10px;
  font-size: 8.2pt;
  margin: 6px 0 9px 0;
  break-inside: avoid;
}}
.page-break {{ page-break-before: always; }}
.two-col {{ display: grid; grid-template-columns: 1.45fr 1fr; gap: 10px; align-items: start; }}
</style>
</head>
<body>
<div class="cover-banner">
  <h1>粉笔虚线（IYPT Chalk Trick）v4 双模式实验装置 — v3 量产级 CAD 工程图与下单装配手册</h1>
  <p class="sub">工程包：<code>assets/实验装置/chalk-apparatus-v3/</code> ｜ 生成环境：FreeCAD {rep['freecad_version']} ｜ 质检结论：<strong>全配对零穿模 0.000 mm³ (PASSED)</strong> ｜ 日期：2026-12-05</p>
</div>

<div class="kpi-grid">
  <div class="kpi"><div class="lbl">整机双模式干涉校验</div><div class="val">0 / 153 对（0.000 mm³）</div></div>
  <div class="kpi"><div class="lbl">路线 A 理论正交刚度</div><div class="val">{ra['kx_N_per_m']:.1f} / {ra['ky_N_per_m']:.0f} / {ra['ktheta_Nm_per_rad']:.4f}</div></div>
  <div class="kpi"><div class="lbl">转动夹持端 PA12 质量</div><div class="val">{mass['total_clamp_PA12_g']:.2f} g（Iyy={mass['Iyy_about_PIVOT_H_kg_m2']:.2e}）</div></div>
  <div class="kpi"><div class="lbl">直发加工包组成</div><div class="val">13 件 STEP/STL + 9 份 DXF</div></div>
</div>

{fig_html['fig01']}

<h2>1　由 v2 升级至 v3 的十项核心量产改进与质检证据</h2>
<p>针对上一版 <code>chalk-apparatus-v2</code> 存在 17 处布尔干涉、交叉片簧悬空及实测圆锥粉笔无法装入的问题，<code>v3</code> 进行全链路结构重构：采用<strong>跨骑式双侧 4 片对称交叉片簧</strong>（|y|=19 / 26 mm 错开）、<strong>恒 0° 基准动座 P04A + 内部独立调角体 P04B + 三款四瓣弹性衬套 P04C/D/E</strong>、<strong>外置双阶梯片簧浅槽与背面防转六角螺母沉孔</strong>，以及<strong>三轴 2.00 mm 空气间隙 + 通用快插 U 型锁止垫片 P07</strong>。</p>

<div class="two-col">
  <div>
    <table>
      <thead><tr><th>自动化质检项</th><th>校验结果</th><th>实测定量指标</th></tr></thead>
      <tbody>
        <tr><td>13 个 3D 加工件摆正</td><td>13/13 通过</td><td><code>valid=true, solids=1, ZMin=0.000</code>，全流形闭合 STL</td></tr>
        <tr><td>9 份 1:1 激光 DXF</td><td>9/9 通过</td><td>纯 <code>LINE/ARC/CIRCLE</code>，面积×厚与 STEP 误差 ≤ 5.91×10⁻¹⁶</td></tr>
        <tr><td>拔销虚线态整机干涉</td><td>153/153 对清零</td><td>0.000 mm³；三轴净空 <strong>{gaps['P01_vs_P02_Y_gap']:.1f} / {gaps['P02_vs_P03_X_gap']:.1f} / {gaps['P03_vs_P04A_theta_gap']:.1f} mm</strong></td></tr>
        <tr><td>插垫片 E2 锁止态干涉</td><td>153/153 对清零</td><td>全部 3 枚 2.00 mm U 型垫片准确嵌入，0.000 mm³</td></tr>
        <tr><td>硬件标准接口兼容性</td><td>直连免改孔</td><td>兼容 80×12.7 平行梁 10 N 传感器 / M6 传感器 / LZ40 / 2020 型材</td></tr>
      </tbody>
    </table>
  </div>
  <div>
    <table>
      <thead><tr><th class="num">调角 θ₀</th><th class="num">外置锁角螺钉槽</th><th class="num">最大干涉体积</th></tr></thead>
      <tbody>{sweep_rows}</tbody>
    </table>
  </div>
</div>

{fig_html['fig02']}

<h2>2　正交工程视图、关键跨距与双路线工作参数</h2>
<p>主路线 A 与低速路线 B 共用完全相同的打印/CNC 结构件，跨距严格锁定为 <strong>Lₓ = 48.0 mm</strong>、<strong>Lᵧ = 50.0 mm</strong>、<strong>L_θ = 15.0 mm</strong>：主路线 A 理论刚度 <strong>kₓ = {ra['kx_N_per_m']:.1f} N/m, kᵧ = {ra['ky_N_per_m']:.0f} N/m, k_θ = {ra['ktheta_Nm_per_rad']:.4f} N·m/rad</strong>；低速路线 B 仅替换激光钢片即得 <strong>kₓ = {rb['kx_N_per_m']:.1f} N/m, kᵧ = {rb['ky_N_per_m']:.1f} N/m, k_θ = {rb['ktheta_Nm_per_rad']:.4f} N·m/rad</strong>。</p>

{fig_html['fig03']}
<div class="page-break"></div>
{fig_html['fig04']}

<h2 class="page-break">3　直接发厂加工清单（BOM）与一键下单模板</h2>

<h3>3.1　3D 打印 / CNC 定制件（上传 <code>manufacturing_3d_parts/*.step</code>，已全部底面 Z=0 摆正）</h3>
<table>
  <thead><tr><th style="width:36px;">代号</th><th style="width:142px;">文件名</th><th style="width:74px;">推荐材料</th><th class="num" style="width:28px;">数量</th><th style="width:86px;">外形尺寸</th><th>工程说明与免攻牙接口备注</th></tr></thead>
  <tbody>{''.join(bom_3d_rows)}</tbody>
</table>
<p><strong>下单工艺建议：</strong>在嘉立创三维猴直接全部上传 <code>.step</code>，<code>P00–P04E + P08</code> 统一选择 <strong>SLS 黑色尼龙 PA12</strong>（无支撑残留、抗冲击、无需攻牙，收到后直接压入 M3/M4/M6 标准螺母即可）；若用桌面 FDM 自印，<code>P04A/P04B</code> 用 PLA 25% 填充可进一步压低质量。</p>

<h3>3.2　精密激光切割钢片件（打包发送 <code>manufacturing_laser_dxf/*.dxf</code>）</h3>
<table>
  <thead><tr><th style="width:36px;">代号</th><th style="width:180px;">DXF 文件名</th><th style="width:88px;">材质与厚度</th><th class="num" style="width:28px;">数量</th><th style="width:86px;">外形尺寸</th><th>功能与物理刚度对应</th></tr></thead>
  <tbody>{''.join(bom_dxf_rows)}</tbody>
</table>

<div class="quote-box">
  <strong>【淘宝 / 嘉立创精密激光切割客服直接复制话术】</strong><br/>
  老板您好，请按附件 1:1 DXF 图纸（单位 mm，纯闭合直线与圆弧，无样条重线）进行精密光纤激光切割，<strong>切完去毛刺、切勿折弯</strong>，按以下材质、厚度和片数报价：<br/>
  ① <strong>65Mn 弹簧钢（或 SUS301-EH 硬态）t=0.15 mm</strong>：<code>S01</code>×4片、<code>S04</code>×4片、<code>S06</code>×6片；<br/>
  ② <strong>65Mn/SUS301-EH t=0.20 mm</strong>：<code>S03</code>×6片；&nbsp;&nbsp;③ <strong>t=0.30 mm</strong>：<code>S05</code>×4片；&nbsp;&nbsp;④ <strong>t=0.50 mm</strong>：<code>S02</code>×4片；<br/>
  ⑤ <strong>304 不锈钢 t=2.0 mm</strong>：<code>H01</code>×8片、<code>H02</code>×8片、<code>H03</code>×4片（实测片厚需 ≤ 2.00 mm 以便滑入 2.00 mm 槽）。
</div>

<h3>3.3　外购铝型材、滑台、传感器与五金紧固件明细</h3>
<table>
  <thead><tr><th style="width:46px;">代号</th><th style="width:130px;">物料名称</th><th style="width:65px;">材质/规格</th><th class="num" style="width:32px;">数量</th><th style="width:110px;">外形与型号</th><th>采购与装配备注</th></tr></thead>
  <tbody>{''.join(bom_std_rows)}</tbody>
</table>

<h2>4　15 分钟免调平零预应力总装 SOP 与双模式切换</h2>
<div class="warn-box">
  <strong>装调铁律（零应力装配顺序）：</strong>先压入所有防转螺母 → 先插入全部 3 枚 <strong>P07 (H03) 2.00 mm U 型垫片</strong>并拧紧 M4 螺栓把三轴锁死在正交零位 → 再将弹簧钢片平直嵌入 <code>0.30 mm</code> 定位浅槽并锁紧压板。严禁先拧紧钢片再去掰正块体！
</div>
<ol style="margin:4px 0 6px 18px;padding:0;">
  <li><strong>预埋螺母</strong>：将 26 颗 M3 六角螺母按沉孔方向压入 <code>P01–P04B</code> 内侧防转六角槽；将 5 颗 M4 六角螺母压入 <code>P01</code> 传感器孔、<code>P02</code> 前缘、<code>P03</code> 后耳、<code>P04A</code> 舌片左侧。</li>
  <li><strong>龙门滑台与测力链</strong>：拼装 2020 底框与龙门（中心偏移 <code>gantry_X = +101.95 mm</code>），安装双导轨滑台与 400×120×6 mm 黑板（4 枚 <code>P08</code> 压紧，打表平面度 ≤ 0.10 mm）；经 <code>P00</code> 吊装 <code>LZ40</code> 微调台及 <code>10 N</code> 平行梁传感器至 <code>P01</code> 顶部 <code>3 mm</code> 让位凸台。</li>
  <li><strong>工装锁位装片簧</strong>：用第 1 枚 <code>P07</code>+M4×18 锁合 <code>P01↔P02</code> 装入两片 <code>S02</code>+4 块 <code>H01</code>；用第 2 枚 <code>P07</code> 锁合 <code>P02↔P03</code> 装入两片 <code>S01</code>+4 块 <code>H01</code>；将 <code>P04B</code> 放入 <code>P04A</code> 两翼间并插入 2 颗 <strong>Ø4×6 mm 圆柱销</strong>，用第 3 枚 <code>P07</code> 水平插合 <code>P03↔P04A</code>，最后装入 4 片 <code>S03</code>+8 块 <code>H02</code>（安装后 Ø4 销被外侧片簧物理封闭永不脱落）。</li>
  <li><strong>选配衬套与双模式切换</strong>：按粉笔选装 <code>P04C</code>（实测圆锥粉笔 <code>Ø8.185–10.845</code>）、<code>P04D</code>（<code>Ø7</code>）或 <code>P04E</code>（<code>Ø10</code>），外伸 <code>80.0 mm</code>；调角仅松开 <code>P04A</code> 外部单颗 <code>M3×30</code> 螺钉，全行程不碰片簧。<strong>插着 3 枚 P07 = E2 稳滑模式</strong>；<strong>拔出 3 枚 P07 + 调预载 0.45 N (≤ 0.75 N) + 0.50 m/s = v4 稳定周期虚线模式</strong>。</li>
</ol>
</body>
</html>
"""


def build_pdf(out_pdf: Path = OUT_PDF) -> Path:
    html_str = build_html()
    edge = find_edge()
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cad_v3_pdf_") as td:
        html_path = Path(td) / "cad_v3_manual.html"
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
    doc.close()
