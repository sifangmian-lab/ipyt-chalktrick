# -*- coding: utf-8 -*-
"""
chalk-apparatus-v4r4 金属件发厂直用压缩包与工艺公差说明单（TXT / PDF / CSV）打包脚本
====================================================================================
输出至 assets/实验装置/chalk-apparatus-v4r4/vendor_packages/：
  1. chalk-apparatus-v4r4_发厂包_路线B首件金属件_直发版.zip
  2. chalk-apparatus-v4r4_发厂包_全量金属件含路线A备用.zip
同时输出 plain UTF-8 TXT 与可打印 A4 PDF 工艺说明单，并在打包完成后解压复核全部 DXF/STEP。
"""
from __future__ import annotations

import csv
import html
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

CAD_DIR = Path(__file__).resolve().parent
REPO_ROOT = CAD_DIR.parents[2]
DIR_04 = CAD_DIR / "04_etch_edm_sus301_blades"
DIR_05 = CAD_DIR / "05_laser_edm_plates_shims"
OUT_PKG = CAD_DIR / "vendor_packages"
SPEC_MD = REPO_ROOT / "docs" / "实验指导" / "chalk-apparatus-v4r4_金属件加工工艺与公差说明单_2026-12-28.md"
EDGE_EXE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")

ROUTE_B_BLADES = [
    "S02_blade_Y_routeA_SUS301EH_0p50mm_qty4",
    "S04_blade_X_routeB_SUS301EH_0p15mm_qty6",
    "S06_blade_theta_routeB_SUS301EH_0p15mm_qty8",
]
ALL_BLADES = [
    "S01_blade_X_routeA_SUS301EH_0p15mm_qty4",
    "S02_blade_Y_routeA_SUS301EH_0p50mm_qty4",
    "S03_blade_theta_routeA_SUS301EH_0p20mm_qty6",
    "S04_blade_X_routeB_SUS301EH_0p15mm_qty6",
    "S05_blade_Y_routeB_SUS301EH_0p30mm_qty4",
    "S06_blade_theta_routeB_SUS301EH_0p15mm_qty8",
]
PLATES_ALL = [
    "H01_clamp_plate_XY_6061T6_2p0mm_qty12",
    "H02_clamp_plate_theta_6061T6_2p0mm_qty12",
    "H03_lock_u_shim_304SS_2p0mm_qty6",
]


def load_comsol_map() -> dict[str, dict]:
    p = REPO_ROOT / "simulations" / "FEA_v4r4_springs_2026-12-28" / "springs_v4r4.csv"
    out = {}
    if p.is_file():
        with p.open("r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                out[row["id"]] = row
    return out


def build_bom_csv(out_path: Path, blade_stems: list[str], plate_stems: list[str], comsol_map: dict[str, dict]) -> None:
    meta = {
        "S01": ("SUS301-EH 全硬不锈钢弹簧带", "0.15 ±0.005", "68.0×24.0", "沿X(长边)", "光化学蚀刻/叠片慢走丝(严禁普通激光)", 4, "可选备用(路线A, 2用2备)"),
        "S02": ("SUS301-EH 全硬不锈钢弹簧带", "0.50 ±0.005", "70.0×24.0", "沿X(长边)", "慢走丝/光化学蚀刻/氮气精切", 4, "首件必选(路线B复用+A, 2用2备)"),
        "S03": ("SUS301-EH 全硬不锈钢弹簧带", "0.20 ±0.005", "33.0×9.0", "沿X(长边)", "光化学蚀刻/叠片慢走丝(严禁普通激光)", 6, "可选备用(路线A, 4用2备)"),
        "S04": ("SUS301-EH 全硬不锈钢弹簧带", "0.15 ±0.005", "68.0×24.0", "沿X(长边)", "光化学蚀刻/叠片慢走丝(严禁普通激光)", 6, "首件必选(路线B, 2用4备)"),
        "S05": ("SUS301-EH 全硬不锈钢弹簧带", "0.30 ±0.005", "70.0×24.0", "沿X(长边)", "慢走丝/光化学蚀刻/氮气精切", 4, "可选备用(路线B软Y, 2用2备)"),
        "S06": ("SUS301-EH 全硬不锈钢弹簧带", "0.15 ±0.005", "33.0×9.0", "沿X(长边)", "光化学蚀刻/叠片慢走丝(严禁普通激光)", 8, "首件必选(路线B, 4用4备)"),
        "H01": ("6061-T6 铝合金", "2.00 ±0.05", "24.0×10.0", "不限", "精密激光/线切割/CNC(去毛刺)", 12, "首件必选(8用4备)"),
        "H02": ("6061-T6 铝合金", "2.00 ±0.05", "9.0×9.0", "不限", "微连接精密激光/叠片线切割(防掉缝去毛刺)", 12, "首件必选(8用4备)"),
        "H03": ("304 不锈钢", "1.95–2.00 (严控)", "14.0×17.0", "不限", "精密光纤激光/线切割(全周倒钝去毛刺)", 6, "首件必选(3用3备)"),
    }
    blade_folder = "04_etch_edm_sus301_blades_routeB" if len(blade_stems) == 3 else "04_etch_edm_sus301_blades"
    with out_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["代号", "文件名(DXF+STEP)", "材质与硬态", "厚度公差(mm)", "外廓尺寸(mm)", "轧制方向", "工艺要求(与禁用工艺)", "数量", "用途/备注", "COMSOL目标与实测偏差"])
        for stem in blade_stems:
            cid = stem.split("_")[0]
            mat, thk, sz, roll, proc, qty, note = meta[cid]
            cs = comsol_map.get(cid)
            cs_txt = f"{float(cs['target']):.4g} {cs['unit']} (FEA {float(cs['K_fine']):.4g}, {float(cs['error_pct']):+.2f}%)" if cs else "—"
            w.writerow([cid, f"{blade_folder}/{stem}.dxf (.step)", mat, thk, sz, roll, proc, qty, note, cs_txt])
        for stem in plate_stems:
            cid = stem.split("_")[0]
            mat, thk, sz, roll, proc, qty, note = meta[cid]
            w.writerow([cid, f"05_laser_edm_plates_shims/{stem}.dxf (.step)", mat, thk, sz, roll, proc, qty, note, "刚性件"])


def build_spec_txt(out_path: Path, comsol_map: dict[str, dict]) -> None:
    lines = [
        "==========================================================================",
        "  chalk-apparatus-v4r4 金属件加工工艺与公差说明单（发厂必读 · 2026-12-28）",
        "==========================================================================",
        "",
        "【图纸格式、排版总图与单位】",
        "1. 全部 .dxf / .step 均采用毫米(mm)、1:1 比例。",
        "2. 压缩包根目录提供合并《排版总图_*.dxf》（严格 AutoCAD R12 AC1009 / ANSI_936 GBK / gbcbig.shx，",
        "   无 $INSUNITS，CRLF），已按材质+厚度分青框并按实际下单数量排齐（片簧水平放置满足沿 X 轧向）：",
        "   - SHEET_FRAME(青框) = 材质厚度分组外框，不切割；",
        "   - CUT_OUTER / CUT_HOLES(全部白线) = 切穿外轮廓与内部通孔（保留分层便于 CAM 先切内孔）；",
        "   - MATERIAL_LABEL(白字) = 青框正下方材质与厚度标注，不切割。",
        "   【请直接按根目录排版总图加工，切勿与子目录单件复核文件重复下单/重复切割！】",
        "3. 子目录同名 .dxf 与 .step (AP214) 几何误差 < 1e-12，仅作三维/单件复核。",
        "",
        "【强制工艺与验收红线】",
        "1. 材质与硬态：S01~S06 必须为 SUS301-EH 全硬不锈钢弹簧带（HV>=430，屈服>=1150 MPa），",
        "   严禁用 304 不锈钢或 301-1/2H / 3/4H 替代；请尽量附带材证或出货实测厚度。",
        "2. 轧制方向：全部片簧(S01~S06)钢带轧向必须沿片簧长边方向（DXF 的 X 轴水平方向）。",
        "3. 厚度与轮廓公差：片簧厚度公差 <= ±0.005 mm（刚度 K 正比于厚度三次方！）；",
        "   片簧轮廓公差 ±0.02 mm，孔径 Ø3.25 mm (+0.05/-0.00)，工作区颈部无过蚀/缺口/锯齿。",
        "4. 薄片禁用普通激光：t <= 0.20 mm 的 S04/S06/S01/S03 【严禁普通光纤激光切割】",
        "   （防热影响区退火与翘曲报废），必须采用光化学精密蚀刻 或 夹紧叠片慢走丝线切割。",
        "5. H01/H02 (6061-T6 2.00 mm)：轮廓 ±0.05 mm，孔 Ø3.25 (+0.05/-0.00)；H02 仅 9×9 mm，",
        "   须微连接精密激光排版或叠片线切割，修平凸点彻底去毛刺、孔壁无挂渣锥度。",
        "6. H03 (304SS 2.00 mm)：插入 2.10 mm 尼龙滑槽，【实测厚度严控 1.95~2.00 mm】，",
        "   严禁 >2.00 mm 正差板（插不进）或 <1.90 mm 负差板（拉弯锁臂）；全周及 R0.5 U口倒钝去毛刺。",
        "7. 包装：所有片簧须用硬纸板/亚克力平板夹持平放密封，严禁散装折出死褶；按代号分袋贴标。",
        "",
        "【COMSOL 6.4 刚度校准复核摘要 (SUS301-EH, E=197 GPa)】",
    ]
    for sid in ("S04", "S06", "S02", "S01", "S03", "S05"):
        r = comsol_map.get(sid)
        if r:
            tag = "首件必选" if sid in ("S02", "S04", "S06") else "可选备用"
            lines.append(
                f"  - {sid} ({tag}): 目标 {float(r['target']):.4g} {r['unit']}, "
                f"FEA={float(r['K_fine']):.4g} ({float(r['error_pct']):+.2f}%), "
                f"细网格峰值 {float(r['peak_MPa']):.1f} MPa"
            )
    lines.extend(["", "详细下单数量与文件名请见同目录 CSV 下单表与 PDF 工艺单。", ""])
    out_path.write_text("\r\n".join(lines), encoding="utf-8-sig")


def md_to_pdf(pdf_path: Path, comsol_map: dict[str, dict]) -> None:
    def row_cs(sid: str) -> str:
        r = comsol_map.get(sid)
        if not r:
            return "—"
        return f"{float(r['target']):.4g} {html.escape(r['unit'])}<br><b>{float(r['K_fine']):.4g} ({float(r['error_pct']):+.2f}%)</b>"

    html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>chalk-apparatus-v4r4 金属件加工工艺与公差说明单</title>
<style>
  @page {{ size: A4 landscape; margin: 7mm 10mm; }}
  body {{ font-family: "Microsoft YaHei", "SimHei", sans-serif; color: #0f172a; font-size: 8.6pt; line-height: 1.32; margin: 0; }}
  .hdr {{ background: #16365c; color: #fff; padding: 7px 14px; border-radius: 5px; display: flex; justify-content: space-between; align-items: center; }}
  .hdr h1 {{ font-size: 13pt; margin: 0; letter-spacing: 0.4px; }}
  .hdr .sub {{ font-size: 7.9pt; color: #dbeafe; margin-top: 2px; }}
  .badge {{ background: #d97706; color: #fff; font-weight: bold; font-size: 7.8pt; padding: 4px 10px; border-radius: 3px; white-space: nowrap; }}
  h2 {{ font-size: 9.8pt; color: #16365c; border-left: 4px solid #2563eb; padding-left: 7px; margin: 7px 0 3px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 7.8pt; margin-bottom: 4px; }}
  th {{ background: #244b75; color: #fff; padding: 3.5px 5px; border: 1px solid #cbd5e1; text-align: left; }}
  td {{ padding: 3px 5px; border: 1px solid #cbd5e1; vertical-align: middle; }}
  tr:nth-child(even) td {{ background: #f8fafc; }}
  .warn {{ color: #b91c1c; font-weight: bold; }}
  .ok {{ color: #15803d; font-weight: bold; }}
  .grid {{ display: flex; gap: 10px; margin-top: 5px; }}
  .box {{ flex: 1; border: 1px solid #cbd5e1; border-radius: 4px; padding: 6px 9px; background: #f8fafc; }}
  .box.red {{ border-color: #ef4444; background: #fef2f2; }}
  .box h3 {{ margin: 0 0 3px; font-size: 8.8pt; color: #16365c; }}
  .box.red h3 {{ color: #991b1b; }}
  ul {{ margin: 0; padding-left: 15px; }}
  li {{ margin-bottom: 1.8px; font-size: 7.7pt; }}
  .ft {{ margin-top: 6px; font-size: 7.2pt; color: #64748b; display: flex; justify-content: space-between; border-top: 1px solid #cbd5e1; padding-top: 3px; }}
</style>
</head>
<body>
  <div class="hdr">
    <div>
      <h1>chalk-apparatus-v4r4 金属件加工工艺与公差说明单（发厂直用版）</h1>
      <div class="sub">单位：mm（1:1） ｜ 根目录提供按材质+厚度分框的合并《排版总图_*.dxf》（严格 R12 AC1009 / ANSI_936）：<b>青框</b>=分组框(不切)，<b>全白线</b>=切穿外轮廓与通孔，<b>白字</b>=材质标注(不切) ｜ <b>请勿与单件目录重复切割</b></div>
    </div>
    <div class="badge">2026-12-28 · 发厂定稿</div>
  </div>

  <h2>一、A 路线 B 首件必选清单（推荐先下单：3 种片簧仅含 2 种板厚 + 3 种刚性压板/垫片）</h2>
  <table>
    <thead>
      <tr>
        <th style="width:4%">代号</th>
        <th style="width:27%">文件名（.dxf + .step）</th>
        <th style="width:15%">材质与硬态</th>
        <th style="width:10%">板厚/公差 (mm)</th>
        <th style="width:9%">外廓 (mm)</th>
        <th style="width:17%">要求工艺 / 禁用工艺</th>
        <th style="width:7%">数量</th>
        <th style="width:11%">COMSOL 刚度复核</th>
      </tr>
    </thead>
    <tbody>
      <tr><td><b>S04</b></td><td>S04_blade_X_routeB_SUS301EH_0p15mm_qty6</td><td><b>SUS301-EH 全硬弹簧带</b><br>轧向沿 X 长边</td><td><b>0.15 ±0.005</b></td><td>68.0 × 24.0<br>b=17.28</td><td>光化学蚀刻 / 叠片慢走丝<br><span class="warn">严禁普通光纤激光</span></td><td><b>6 片</b><br>(2用4备)</td><td>{row_cs("S04")}</td></tr>
      <tr><td><b>S06</b></td><td>S06_blade_theta_routeB_SUS301EH_0p15mm_qty8</td><td><b>SUS301-EH 全硬弹簧带</b><br>轧向沿 X 长边</td><td><b>0.15 ±0.005</b></td><td>33.0 × 9.0<br>b=3.66</td><td>光化学蚀刻 / 叠片慢走丝<br><span class="warn">严禁普通光纤激光</span></td><td><b>8 片</b><br>(4用4备)</td><td>{row_cs("S06")}</td></tr>
      <tr><td><b>S02</b></td><td>S02_blade_Y_routeA_SUS301EH_0p50mm_qty4</td><td><b>SUS301-EH 全硬弹簧带</b><br>轧向沿 X 长边</td><td><b>0.50 ±0.005</b></td><td>70.0 × 24.0<br>b=14.93</td><td>慢走丝 / 光化学蚀刻 / 氮气精切<br>平直无毛刺</td><td><b>4 片</b><br>(2用2备)</td><td>{row_cs("S02")}</td></tr>
      <tr><td><b>H01</b></td><td>H01_clamp_plate_XY_6061T6_2p0mm_qty12</td><td>6061-T6 铝合金</td><td>2.00 ±0.05</td><td>24.0 × 10.0</td><td>精密激光 / 线切割 / CNC<br>去毛刺</td><td><b>12 片</b><br>(8用4备)</td><td>刚性压板</td></tr>
      <tr><td><b>H02</b></td><td>H02_clamp_plate_theta_6061T6_2p0mm_qty12</td><td>6061-T6 铝合金</td><td>2.00 ±0.05</td><td>9.0 × 9.0</td><td>微连接精密激光 / 叠片线切割<br><span class="warn">防掉缝、修平凸点无挂渣</span></td><td><b>12 片</b><br>(8用4备)</td><td>刚性压板</td></tr>
      <tr><td><b>H03</b></td><td>H03_lock_u_shim_304SS_2p0mm_qty6</td><td>304 不锈钢</td><td><span class="warn">1.95–2.00 严控</span></td><td>14.0 × 17.0</td><td>精密光纤激光 / 线切割<br><span class="warn">全周及 R0.5 U口倒钝去毛刺</span></td><td><b>6 片</b><br>(3用3备)</td><td>配 2.10 mm 滑槽</td></tr>
    </tbody>
  </table>

  <h2>二、B 可选备用对比（仅“全量包”包含，首件可暂缓以节省 0.20 / 0.30 mm 两种带材开机费）</h2>
  <table>
    <thead>
      <tr>
        <th style="width:4%">代号</th>
        <th style="width:27%">文件名（.dxf + .step）</th>
        <th style="width:15%">材质与硬态</th>
        <th style="width:10%">板厚/公差 (mm)</th>
        <th style="width:9%">外廓 (mm)</th>
        <th style="width:17%">要求工艺 / 禁用工艺</th>
        <th style="width:7%">数量</th>
        <th style="width:11%">COMSOL 刚度复核</th>
      </tr>
    </thead>
    <tbody>
      <tr><td><b>S01</b></td><td>S01_blade_X_routeA_SUS301EH_0p15mm_qty4</td><td>SUS301-EH 全硬弹簧带 (沿X)</td><td>0.15 ±0.005</td><td>68.0 × 24.0 (b=11.98)</td><td>蚀刻 / 叠片慢走丝（<span class="warn">禁普通激光</span>）</td><td>4 片</td><td>{row_cs("S01")}</td></tr>
      <tr><td><b>S03</b></td><td>S03_blade_theta_routeA_SUS301EH_0p20mm_qty6</td><td>SUS301-EH 全硬弹簧带 (沿X)</td><td>0.20 ±0.005</td><td>33.0 × 9.0 (b=5.10)</td><td>蚀刻 / 叠片慢走丝（<span class="warn">禁普通激光</span>）</td><td>6 片</td><td>{row_cs("S03")}</td></tr>
      <tr><td><b>S05</b></td><td>S05_blade_Y_routeB_SUS301EH_0p30mm_qty4</td><td>SUS301-EH 全硬弹簧带 (沿X)</td><td>0.30 ±0.005</td><td>70.0 × 24.0 (b=13.45)</td><td>慢走丝 / 蚀刻 / 氮气精切</td><td>4 片</td><td>{row_cs("S05")}</td></tr>
    </tbody>
  </table>

  <div class="grid">
    <div class="box red">
      <h3>强制工艺红线（加工前请贵司逐条确认）</h3>
      <ul>
        <li><b>禁止材质降级：</b>S01–S06 必须为 <b>SUS301-EH 全硬（HV ≥ 430, σy ≥ 1150 MPa）</b>，禁以 304 或 301-1/2H 替代，请附带材证或实测厚度。</li>
        <li><b>禁止普通激光切薄片：</b>≤0.20 mm（S04/S06/S01/S03）<b>严禁普通光纤激光</b>，须用光化学蚀刻或叠片慢走丝，确保无热退火翘曲。</li>
        <li><b>轧向与厚差：</b>轧制方向平行于片簧长边（<b>DXF X 轴</b>）；刚度 K∝t³，板厚公差须 <b>≤ ±0.005 mm</b>；轮廓 ±0.02 mm，孔 Ø3.25 (+0.05/-0.00)。</li>
        <li><b>H03 选料卡死：</b>实测厚度须 <b>1.95–2.00 mm</b>（禁 &gt;2.00 mm 正差插不进，亦禁 &lt;1.90 mm 负差拉弯塑料锁臂）。</li>
      </ul>
    </div>
    <div class="box">
      <h3>包装交付与实验室来料验收提示</h3>
      <ul>
        <li><b>平板夹护包装：</b>全部片簧须夹于硬纸板或亚克力平板间平放密封，<b>严禁散装挤压折出死褶</b>；各代号独立分袋贴标。</li>
        <li><b>五点测厚配对：</b>到货后用千分尺每片测 5 点厚度并编号，优先挑选厚度一致的成对（X/Y）与四片一组（θ）装机。</li>
        <li><b>平面度与外观：</b>玻璃平板上端翘 ≤0.2 mm；过渡凹圆角（R1.5/R1.0）及外圆角（R1.5/R1.2）光滑无过蚀缺口毛刺。</li>
        <li><b>传感器过载警告：</b>S02 满行程 2 mm 反力约 <b>12.35 N &gt; 10 N</b> 平行梁量程，满行程标定请使用独立测力台，勿直连传感器。</li>
      </ul>
    </div>
  </div>

  <div class="ft">
    <span>项目：粉笔虚线 (ipyt-chalktrick) · chalk-apparatus-v4r4-vendor-ready</span>
    <span>全部 6 组片簧 COMSOL 6.4 刚度误差均在 −0.18% ~ −0.02% ｜ 配套 3D 件同步修复 P02 飞边 / P01 浅槽盲孔 / P03&amp;P04A 0.80 mm 导唇</span>
  </div>
</body>
</html>
"""
    if EDGE_EXE.is_file():
        with tempfile.TemporaryDirectory() as td:
            hp = Path(td) / "spec.html"
            hp.write_text(html_doc, encoding="utf-8")
            subprocess.run(
                [
                    str(EDGE_EXE),
                    "--headless=new",
                    "--disable-gpu",
                    "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf_path}",
                    hp.as_uri(),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    else:
        raise FileNotFoundError(f"未找到 Microsoft Edge: {EDGE_EXE}")


def pack_zip(
    zip_path: Path,
    nested_dxf: Path,
    blade_stems: list[str],
    plate_stems: list[str],
    blade_arc_dir: str,
    comsol_map: dict[str, dict],
    spec_txt: Path,
    spec_pdf: Path,
    bom_name: str,
) -> None:
    with tempfile.TemporaryDirectory() as td:
        bom_p = Path(td) / bom_name
        build_bom_csv(bom_p, blade_stems, plate_stems, comsol_map)
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            zf.write(nested_dxf, arcname=nested_dxf.name)
            zf.write(spec_txt, arcname="加工工艺与公差说明单_必读.txt")
            zf.write(spec_pdf, arcname="加工工艺与公差说明单_可打印版.pdf")
            zf.write(bom_p, arcname=bom_name)
            for stem in blade_stems:
                for ext in (".dxf", ".step"):
                    zf.write(DIR_04 / f"{stem}{ext}", arcname=f"{blade_arc_dir}/{stem}{ext}")
            for stem in plate_stems:
                for ext in (".dxf", ".step"):
                    zf.write(DIR_05 / f"{stem}{ext}", arcname=f"05_laser_edm_plates_shims/{stem}{ext}")


def main() -> None:
    OUT_PKG.mkdir(parents=True, exist_ok=True)
    import sys as _sys
    if str(CAD_DIR) not in _sys.path:
        _sys.path.insert(0, str(CAD_DIR))
    import build_nested_layout_dxf_v4r4 as nested_builder

    nested_out = nested_builder.build_all()
    nested_b: Path = nested_out["route_b_dxf"]
    nested_all: Path = nested_out["all_dxf"]

    comsol_map = load_comsol_map()
    spec_txt = OUT_PKG / "加工工艺与公差说明单_必读.txt"
    spec_pdf = OUT_PKG / "加工工艺与公差说明单_可打印版.pdf"
    build_spec_txt(spec_txt, comsol_map)
    md_to_pdf(spec_pdf, comsol_map)

    z_b = OUT_PKG / "chalk-apparatus-v4r4_发厂包_路线B首件金属件_直发版.zip"
    z_all = OUT_PKG / "chalk-apparatus-v4r4_发厂包_全量金属件含路线A备用.zip"
    pack_zip(z_b, nested_b, ROUTE_B_BLADES, PLATES_ALL, "04_etch_edm_sus301_blades_routeB", comsol_map, spec_txt, spec_pdf, "BOM_路线B首件金属件下单表.csv")
    pack_zip(z_all, nested_all, ALL_BLADES, PLATES_ALL, "04_etch_edm_sus301_blades", comsol_map, spec_txt, spec_pdf, "BOM_全量金属件含路线A备用下单表.csv")

    for zp in (z_b, z_all):
        with zipfile.ZipFile(zp, "r") as zf:
            names = zf.namelist()
            print(f"\n[{zp.name}] {zp.stat().st_size:,} bytes, {len(names)} files:")
            for n in names:
                print("  -", n)


if __name__ == "__main__":
    main()
