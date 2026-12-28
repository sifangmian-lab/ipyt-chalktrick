# -*- coding: utf-8 -*-
"""
chalk-apparatus-v4r4 Plan B（零钢板打孔 · ~¥149 定制件）完整厂家直发包与个人操作物料一键生成脚本
====================================================================================================
只读复用既有 chalk-apparatus-v4r4 模型/DXF/STL/STEP，绝不修改任何原目录文件，在 plan_b/ 下生成：
  1. PlanB_S06片簧排版总图_SUS301EH全硬0p15MM_6片.dxf（严格 R12 AC1009 / ANSI_936 GBK，1框 6件 12孔）
  2. 三份单页可打印 A4 横版 PDF 工艺/验收单（Edge headless 导出，PyMuPDF 强制核验 1 页）：
     - S06加工工艺与验收说明单_可打印版.pdf
     - SLA下单参数与验收卡_可打印版.pdf
     - FDM分盘打印与14热熔螺母验收卡_可打印版.pdf
  3. 三份彼此独立、文件名内嵌 _qtyN 的直发 ZIP 压缩包（CRC + 计数全量校验）：
     - 01_直发快走丝微激光厂_仅S06片簧6片.zip (5 文件)
     - 02_直发嘉立创SLA_仅P04A_P04B_P04C共4件.zip (8 文件)
     - 03_FDM自打或代打_PETG_11种36件.zip (13 文件)
  4. Plan B 专属 1:1 严格比例 A4 横版直条裁剪与 S06 到货检具纸模 PDF + 预览 PNG：
     - PlanB_直条裁剪与S06来料1比1检验纸模_A4实际大小.pdf (297.0×210.0 mm, 1 页)
     - views_plan_b_01_diy_cut_and_inspect.png
  5. Plan B 一图看懂发包与执行总览图 PNG：
     - views_plan_b_02_workflow_and_packages.png
  6. Plan B 专属采购与发厂总表 CSV（UTF-8-SIG）：
     - BOM_PlanB_采购与发厂总表.csv
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle
import pymupdf
from shapely.geometry import Polygon as ShpPolygon, box as shp_box

PLAN_B_DIR = Path(__file__).resolve().parent
V4R4_DIR = PLAN_B_DIR.parent
REPO_ROOT = V4R4_DIR.parents[2]
sys.path.insert(0, str(V4R4_DIR))

import build_nested_layout_dxf_v4r4 as nest  # noqa: E402

DIR_01 = V4R4_DIR / "01_heatset_petg_pa12"
DIR_02 = V4R4_DIR / "02_mjf_pa12"
DIR_03 = V4R4_DIR / "03_sla_tough_resin"
DIR_04 = V4R4_DIR / "04_etch_edm_sus301_blades"
DIR_OPT = V4R4_DIR / "optional_3d_backup"
EDGE_EXE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")

A4_W, A4_H = 297.0, 210.0  # mm


# =============================================================================
# 1. 严格 R12 单框 S06×6 排版总图 DXF
# =============================================================================
def build_s06_dxf(out_dxf: Path) -> dict:
    parts_src = {"S06": nest.parse_single_part_dxf(nest.PART_FILES["S06"])}
    col = nest.build_column_spec("SUS301-EH全硬0.15MM", "stack_y", [("S06", 3, 2)], parts_src)
    nest.write_nested_r12_dxf(out_dxf, [col], parts_src)

    # 严格反向解析校验 (1 框, 6 件, 12 孔)
    parsed = nest.parse_nested_dxf_gbk(out_dxf)
    hdr = parsed["header"]
    assert hdr.get("$ACADVER") == "AC1009"
    assert hdr.get("$DWGCODEPAGE") == "ANSI_936"
    assert hdr.get("$MEASUREMENT") == "1"
    assert parsed["has_blocks"] and "CONTINUOUS" in parsed["ltypes"] and "STANDARD" in parsed["styles"]
    for req_layer, req_col in (("0", 7), ("CUT_OUTER", 7), ("CUT_HOLES", 7), ("SHEET_FRAME", 4), ("MATERIAL_LABEL", 7)):
        assert parsed["layers"].get(req_layer) == req_col

    fp = [p for p in parsed["polylines"] if p["layer"] == "SHEET_FRAME"]
    op = [p for p in parsed["polylines"] if p["layer"] == "CUT_OUTER"]
    hc = [c for c in parsed["circles"] if c["layer"] == "CUT_HOLES"]
    lb = [t for t in parsed["texts"] if t["layer"] == "MATERIAL_LABEL"]
    assert len(fp) == 1 and len(lb) == 1 and len(op) == 6 and len(hc) == 12
    assert all(p["flag"] == 1 for p in fp + op)

    f_shp = ShpPolygon(nest.sample_polyline_points(fp[0]["verts"], 1))
    p_shps = [ShpPolygon(nest.sample_polyline_points(p["verts"], 64)) for p in op]
    p_bbs = [nest.poly_exact_extents(p["verts"]) for p in op]
    net_dxf = sum(s.area for s in p_shps) - sum(math.pi * c["r"] ** 2 for c in hc)
    net_exp = parts_src["S06"]["net_area"] * 6
    area_err = abs(net_dxf - net_exp) / net_exp
    assert area_err < 1e-6

    min_margin = min(
        min(bb[0] - f_shp.bounds[0], bb[1] - f_shp.bounds[1], f_shp.bounds[2] - bb[2], f_shp.bounds[3] - bb[3])
        for bb in p_bbs
    )
    min_gap = min(p_shps[i].distance(p_shps[j]) for i in range(6) for j in range(i + 1, 6))
    assert min_margin >= nest.FRAME_MARGIN - 0.05 and min_gap >= nest.PART_GAP - 0.05
    for bb in p_bbs:
        assert (bb[2] - bb[0]) > (bb[3] - bb[1])
    for c in hc:
        cpt = shp_box(c["cx"] - c["r"], c["cy"] - c["r"], c["cx"] + c["r"], c["cy"] + c["r"]).centroid
        assert any(s.contains(cpt) for s in p_shps)

    return {
        "file": out_dxf.name,
        "frame_w": col["frame_w"],
        "frame_h": col["frame_h"],
        "net_area_mm2": round(net_dxf, 4),
        "area_rel_err": float(f"{area_err:.2e}"),
        "min_margin_mm": round(min_margin, 3),
        "min_gap_mm": round(min_gap, 3),
        "parsed": parsed,
        "s06_single": parts_src["S06"],
    }


# =============================================================================
# 2. Edge 无头导出 3 份单页 A4 横版 PDF 工艺/验收单
# =============================================================================
def _render_html_to_1page_pdf(html_doc: str, out_pdf: Path) -> None:
    if not EDGE_EXE.is_file():
        raise FileNotFoundError(f"未找到 Microsoft Edge: {EDGE_EXE}")
    with tempfile.TemporaryDirectory() as td:
        hp = Path(td) / "sheet.html"
        hp.write_text(html_doc, encoding="utf-8")
        subprocess.run(
            [
                str(EDGE_EXE),
                "--headless=new",
                "--disable-gpu",
                "--no-pdf-header-footer",
                f"--print-to-pdf={out_pdf}",
                hp.as_uri(),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    doc = pymupdf.open(out_pdf)
    pc = doc.page_count
    doc.close()
    assert pc == 1, f"{out_pdf.name} 渲染为 {pc} 页（预期严格 1 页）！"


_BASE_CSS = """
  @page { size: A4 landscape; margin: 6mm 9mm; }
  body { font-family: "Microsoft YaHei", "SimHei", sans-serif; color: #0f172a; font-size: 8.5pt; line-height: 1.34; margin: 0; }
  .hdr { color: #fff; padding: 7px 14px; border-radius: 5px; display: flex; justify-content: space-between; align-items: center; gap: 14px; }
  .hdr code { background: rgba(255,255,255,0.20); color: #fff; }
  .hdr h1 { font-size: 13pt; margin: 0; letter-spacing: 0.3px; }
  .hdr .sub { font-size: 7.8pt; opacity: 0.92; margin-top: 2px; }
  .badge { background: #d97706; color: #fff; font-weight: bold; font-size: 7.8pt; padding: 4px 10px; border-radius: 3px; white-space: nowrap; }
  h2 { font-size: 9.7pt; color: #16365c; border-left: 4px solid #2563eb; padding-left: 7px; margin: 8px 0 3.5px; }
  table { width: 100%; border-collapse: collapse; font-size: 7.9pt; margin-bottom: 5px; }
  th { background: #244b75; color: #fff; padding: 3.5px 5px; border: 1px solid #cbd5e1; text-align: left; }
  td { padding: 3.2px 5px; border: 1px solid #cbd5e1; vertical-align: middle; }
  tr:nth-child(even) td { background: #f8fafc; }
  .grid { display: flex; gap: 10px; margin-top: 6px; }
  .box { flex: 1; border: 1px solid #cbd5e1; border-radius: 4px; padding: 6px 10px; background: #f8fafc; }
  .box.red { border-color: #ef4444; background: #fef2f2; }
  .box.amb { border-color: #d97706; background: #fffbeb; }
  .box.grn { border-color: #16a34a; background: #f0fdf4; }
  .box h3 { margin: 0 0 3px; font-size: 8.8pt; color: #16365c; }
  .box.red h3 { color: #991b1b; }
  .box.amb h3 { color: #92400e; }
  .box.grn h3 { color: #166534; }
  ul { margin: 0; padding-left: 15px; }
  li { margin-bottom: 2px; font-size: 7.8pt; }
  .warn { color: #b91c1c; font-weight: bold; }
  .ft { margin-top: 7px; font-size: 7.2pt; color: #64748b; display: flex; justify-content: space-between; border-top: 1px solid #cbd5e1; padding-top: 3px; }
  code { font-family: Consolas, monospace; background: #e2e8f0; padding: 0.5px 3px; border-radius: 2px; font-size: 7.4pt; }
"""


def build_three_pdfs() -> dict[str, Path]:
    # --- PDF 1: 包 1 快走丝/微激光 S06 工艺与验收单 ---
    pdf_s06 = PLAN_B_DIR / "S06加工工艺与验收说明单_可打印版.pdf"
    html_s06 = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>{_BASE_CSS}</style></head><body>
    <div class="hdr" style="background:#0f4c5c;">
      <div>
        <h1>chalk-apparatus-v4r4 Plan B · 包 1：S06 精密片簧加工工艺与验收单</h1>
        <div class="sub">总图：<code>PlanB_S06片簧排版总图_SUS301EH全硬0p15MM_6片.dxf</code>（严格 R12 AC1009 / ANSI_936 GBK / 1:1 mm）｜青框=外框不切，白线=切穿，白字=标注不切</div>
      </div>
      <div class="badge">仅 1 种 · 共 6 片 · 12 孔</div>
    </div>

    <h2>一、加工任务清单（请按根目录排版总图一次切出 6 片，切勿与复核目录重复切割）</h2>
    <table>
      <thead><tr>
        <th style="width:6%">代号</th><th style="width:27%">排版总图 / 单件复核</th><th style="width:18%">材质与硬态要求</th>
        <th style="width:12%">厚度与公差</th><th style="width:13%">外廓与颈宽</th><th style="width:8%">数量</th><th style="width:16%">COMSOL 6.4 复核基准</th>
      </tr></thead>
      <tbody>
        <tr>
          <td><b>S06</b></td>
          <td>总图 1 框 <code>117×32 mm</code><br>3 列 × 2 行共 <b>6 片 / 12 孔</b></td>
          <td><b>SUS301-EH 全硬</b><br>冷轧精密不锈钢弹簧带<br>(<code>HV ≥ 430, σy ≥ 1150 MPa</code>)</td>
          <td><b>0.15 mm</b><br>公差 <b>±0.005 mm</b><br>轧向平行 <b>X 轴</b></td>
          <td><code>33.0 × 9.0 mm</code><br>工作宽 <b>b = 3.66 mm</b><br>孔 Ø3.25 (+0.05/-0)</td>
          <td><b>6 片</b><br>(4用2备)</td>
          <td><code>kθ = 0.0554 N·m/rad</code><br><b>FEA: 0.05539 (-0.02%)</b><br>6° 峰值 121.8 MPa</td>
        </tr>
      </tbody>
    </table>

    <div class="grid">
      <div class="box amb">
        <h3>方案 A：顾客来料夹板叠切（最推荐 · 约 ¥45–70）</h3>
        <ul>
          <li>顾客自购寄送 <b>SUS301-EH 0.15 mm 全硬弹簧带</b>（请清点厚度后加工）。</li>
          <li><b>强制装夹</b>：用两块 3–5 mm 平整废铁板/铝板将 6 层或长条带材<b>上下夹紧压平做成“三明治”</b>，再用快/中走丝或慢走丝一次性叠切穿。</li>
          <li><b>严禁单张裸切</b>，严禁普通光纤激光切割（防气压吹起、热退火软化与严重翘曲）。</li>
          <li>若切多片，优先沿带材长度方向（X 轴）连续叠压，确保每片轧向一致。</li>
        </ul>
      </div>
      <div class="box">
        <h3>方案 B：贵司包工包料 / 精密微加工激光（约 ¥80–160）</h3>
        <ul>
          <li>必须采用正宗 <b>SUS301-EH 全硬精密弹簧带</b>（严禁以普通 304 或 301-1/2H / 3/4H 替代），出货请尽量附带材证或出厂五点实测厚度。</li>
          <li>可选工艺：<b>光化学精密蚀刻</b> / <b>夹紧叠片慢走丝</b> / <b>皮秒或飞秒超快激光 / 紫外 UV 微加工激光</b>（光斑 ≤ 30 µm，真空吸附 + 高纯氮气保护，近零热影响区）。</li>
          <li><b>严禁普通 1–6 kW 工业钣金光纤激光直切</b>。</li>
        </ul>
      </div>
    </div>

    <div class="grid">
      <div class="box red">
        <h3>五条强制加工红线（开机前请逐条确认）</h3>
        <ul>
          <li><b>严禁自动套料旋转：</b>片簧长边必须严格沿图纸 <b>X 轴水平方向</b>（平行钢带轧制方向），严禁为省料旋转 90°。</li>
          <li><b>穿丝 / 进刀点位置：</b>务必放在左右两端夹持直边（或孔内），<b>严禁在中间 3.66 mm 窄颈或 R1.0 凹圆角处起刀</b>。</li>
          <li><b>尺寸与对称度：</b>平面轮廓公差 <b>±0.02 mm</b>；工作区宽 <code>3.66 ± 0.02 mm</code>（缩水 0.2 mm 会使刚度偏 5.5%+）。</li>
          <li><b>刚度厚差红线：</b>刚度与厚度三次方成正比（<code>K ∝ t³</code>），<code>0.15 mm</code> 厚差 <code>0.01 mm</code> 会致刚度偏 <b>21%</b>。</li>
          <li><b>防折损包装：</b>出货须用<b>两块硬纸板或亚克力平板夹紧平放密封</b>，严禁散装对折压出死褶；标明“精密簧片勿压”。</li>
        </ul>
      </div>
      <div class="box grn">
        <h3>到货实验室 4 项验收勾选（□ 通过后方可装机）</h3>
        <ul>
          <li>□ <b>1:1 纸模比对：</b>将 6 片平放于《Plan B 1:1 检验纸模》S06 轮廓上，核对总长 <code>33.0</code>、端宽 <code>9.0</code>、孔距 <code>24.0</code> 及颈宽 <code>3.66 mm</code>。</li>
          <li>□ <b>千分尺五点测厚：</b>每片测 5 点记录编号，挑选厚度最接近的 <b>4 片同组配对装机</b>（目标 <code>0.145–0.155 mm</code>）。</li>
          <li>□ <b>平面度与外观：</b>平放玻璃板端翘 <b>≤ 0.20 mm</b>，凹圆角光滑无过烧黑边、无锯齿缺口、无毛刺。</li>
          <li>□ <b>孔径试穿：</b><code>M3</code> 螺杆（Ø3.0）自由穿过两处 <code>Ø3.25 mm</code> 孔无刮擦卡滞。</li>
        </ul>
      </div>
    </div>

    <div class="ft">
      <span>项目：粉笔虚线 (ipyt-chalktrick) · chalk-apparatus-v4r4 Plan B 包 1（2026-12-28）</span>
      <span>单件复核目录 <code>单件复核_切勿重复切割/S06_single_ref_DO_NOT_RECUT.dxf (.step)</code> 仅供尺寸复核，切勿与总图重复下单</span>
    </div>
    </body></html>"""
    _render_html_to_1page_pdf(html_s06, pdf_s06)

    # --- PDF 2: 包 2 嘉立创 SLA 下单与验收卡 ---
    pdf_sla = PLAN_B_DIR / "SLA下单参数与验收卡_可打印版.pdf"
    html_sla = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>{_BASE_CSS}</style></head><body>
    <div class="hdr" style="background:#5b21b6;">
      <div>
        <h1>chalk-apparatus-v4r4 Plan B · 包 2：嘉立创 / 三维猴 SLA 外发精件单</h1>
        <div class="sub">仅外发 <b>3 种共 4 件</b>（总实心体积仅 <b>15.91 cm³</b>，叠新人/学生券参考 <b>¥25–45 包邮</b>） ｜ 包内 .step 与 .stl 几何完全一致，二选一上传即可</div>
      </div>
      <div class="badge">3 种 · 共 4 件 · 15.91 cm³</div>
    </div>

    <h2>一、上传文件与下单数量表（文件名已带 _qtyN，严禁漏选或错选）</h2>
    <table>
      <thead><tr>
        <th style="width:7%">代号</th><th style="width:35%">上传文件名（推荐传 .step）</th><th style="width:12%">外廓 (mm)</th>
        <th style="width:10%">体积 (cm³)</th><th style="width:8%">数量</th><th style="width:28%">关键特征与强制摆放要求</th>
      </tr></thead>
      <tbody>
        <tr><td><b>P04A</b></td><td><code>P04A_theta_hinge_rotor_qty1.step</code></td><td>51.2 × 63.0 × 30.9</td><td>9.12</td><td><b>1 件</b></td><td>θ 动座；保留 5×M3+1×M4 螺母槽、<code>0.80 mm</code> 导唇、6.1 mm 销座</td></tr>
        <tr><td><b>P04B</b></td><td><code>P04B_swivel_chalk_holder_qty1.step</code></td><td>35.7 × 21.2 × 32.7</td><td>4.34</td><td><b>1 件</b></td><td>调角夹持体（预算宽裕可改 2 件留备）；Ø14.0 内孔 + 1×M3 螺母槽</td></tr>
        <tr><td><b>P04C</b></td><td><code>P04C_collet_taper_8to11mm_qty2_VERTICAL_ONLY.step</code></td><td>15.0 × 15.0 × 20.7</td><td>1.22 × 2</td><td><b>2 件</b></td><td><span class="warn">强制 Z 轴竖直摆放打印！</span>4 条开槽全通尾端，严禁水平躺打</td></tr>
      </tbody>
    </table>

    <div class="grid">
      <div class="box amb">
        <h3>推荐材料与下单参数（嘉立创 / 三维猴）</h3>
        <ul>
          <li><b>首选材料（兼顾韧性与精度）：</b><code>8228 高韧性树脂</code> / <code>LEDO 6060</code> / <code>未来 8000 高韧版</code> / <code>Somos Taurus</code>。</li>
          <li><b>备选降本材料：</b><code>9600</code> / <code>9000R</code> 通用白/灰树脂（略脆，装配定位销与夹紧螺钉务必轻拧）。</li>
          <li><b>公差与表面：</b>普通原色/本色即可（±0.06~0.10 mm），无需喷漆；要求彻底<b>二次 UV 后固化</b>与酒精清洗残脂。</li>
          <li><b>暂缓零件：</b><code>P04D</code>（Ø7 mm 套）与 <code>P04E</code>（Ø10 mm 套）首件暂缓，待跑通 G2a 主工况后再补单。</li>
        </ul>
      </div>
      <div class="box">
        <h3>直接复制发给客服 / 填入“加工备注”的话术</h3>
        <ul>
          <li>“您好，共 3 个模型合计 4 件（P04A×1、P04B×1、P04C×2），均按毫米 1:1 打印。”</li>
          <li>“<b>重点要求：</b><code>P04C</code> 两个圆锥衬套<b>必须沿 Z 轴竖直方向摆放打印</b>（法兰端朝下），严禁水平摆放，确保内锥同心、四瓣开槽弹性一致不脆断。”</li>
          <li>“请彻底清理 <code>P04A / P04B</code> 内部六角螺母槽及 <code>P04C</code> 四条开口缝内的残余树脂与支撑点，完成后做好 UV 后固化。”</li>
          <li>“<code>.step</code> 和 <code>.stl</code> 是相同模型，您按方便的上传一份即可，切勿重复打印成 8 件。”</li>
        </ul>
      </div>
    </div>

    <div class="grid">
      <div class="box grn">
        <h3>到货 3 项必查验收（□ 打勾确认）</h3>
        <ul>
          <li>□ <b>清槽与螺母试装：</b>用 M3/M4 螺母逐一试塞 <code>P04A</code>（5×M3 + 1×M4）和 <code>P04B</code>（1×M3）防转槽，确认平整到底无残支撑顶歪。</li>
          <li>□ <b>枢轴销孔轻通：</b><code>Ø4.0 mm</code> 钻头（或细圆锉）<b>手转轻通</b> <code>P04A / P04B</code> 左右销孔，随后试插 <code>Ø4×6 mm</code> 圆柱销，<b>严禁锤击硬敲</b>防爆裂。</li>
          <li>□ <b>G2a 衬套试配：</b>确认 <code>P04C</code> 4 条开槽均贯通尾端且无粘连；将真实 G2a 粉笔插入 <code>P04C</code> 再压入 <code>P04B</code> <code>Ø14.0 mm</code> 孔，试夹确认不打滑不碎裂。</li>
        </ul>
      </div>
      <div class="box red">
        <h3>常见翻车提醒</h3>
        <ul>
          <li><b>不要和包 3 混发给 SLA 厂：</b>大件 <code>P00/01/09/02/03</code> 走 SLA 会暴涨到 ¥150+，只传本包 3 个文件才能压到 ¥25–45。</li>
          <li><b>避免同时传 .step 与 .stl：</b>在嘉立创网页购物车里核对<b>总件数必须显示为 4 件</b>、总价约 ¥25–45 再付款。</li>
          <li><b>装配扭矩控制：</b><code>P04B</code> 夹紧耳背衬壁厚 <code>2.20 mm</code>，拧到粉笔拔不动即可，切忌猛力拧爆树脂耳。</li>
        </ul>
      </div>
    </div>

    <div class="ft">
      <span>项目：粉笔虚线 (ipyt-chalktrick) · chalk-apparatus-v4r4 Plan B 包 2（2026-12-28）</span>
      <span>关联文档：<code>docs/实验指导/chalk-apparatus-v4r4_PlanB完整发厂与个人实操手册_2026-12-28.md</code></span>
    </div>
    </body></html>"""
    _render_html_to_1page_pdf(html_sla, pdf_sla)

    # --- PDF 3: 包 3 FDM 分盘打印与 14 处热熔螺母验收卡 ---
    pdf_fdm = PLAN_B_DIR / "FDM分盘打印与14热熔螺母验收卡_可打印版.pdf"
    html_fdm = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>{_BASE_CSS}</style></head><body>
    <div class="hdr" style="background:#1e3a8a;">
      <div>
        <h1>chalk-apparatus-v4r4 Plan B · 包 3：FDM 自打/代打分盘表与 14 处热熔螺母验收卡</h1>
        <div class="sub">共 <b>11 种 STL / 合计 36 件</b>（实心总体积 <b>255.23 cm³</b>，80% 填充含支撑约 <b>310 g PETG</b>，自打耗材约 ¥18–22；无打印机拼单代打参考 +¥45–75）</div>
      </div>
      <div class="badge">11 种 · 共 36 件 · 255.2 cm³</div>
    </div>

    <h2>一、建议分 3 盘切片参数表（材料首选 PETG，备选 PLA+；0.4 mm 喷嘴 / ≥5 圈壁厚 / 象脚补偿 0.15 mm）</h2>
    <table>
      <thead><tr>
        <th style="width:9%">打印盘</th><th style="width:30%">STL 文件名（带数量）</th><th style="width:7%">数量</th>
        <th style="width:15%">层高 / 填充 / 支撑</th><th style="width:39%">结构作用与切片/清支撑关键提示</th>
      </tr></thead>
      <tbody>
        <tr><td><b>盘 1</b><br>静态支撑</td><td><code>P00_gantry_z_adapter_qty1.stl</code><br><code>P01_flexure_base_mount_qty1.stl</code><br><code>P09_z_column_spacer_qty1.stl</code><br><code>P10B_loadcell_rigid_bypass_qty1.stl</code></td><td>1<br>1<br>1<br>1</td><td><code>0.16–0.20 mm</code><br>5壁 / <b>60–80%</b><br>局部树状支撑</td><td>静态承力链（均装铜热熔螺母）。<code>P01</code> 已去左窗留 7.6 mm 实心隔层，重点清净 <b>24.6×10.4 Y 浅槽</b> 与 <code>-Z</code> 扳手槽。</td></tr>
        <tr><td><b>盘 2</b><br>主运动架</td><td><code>P02_flexure_mid_bridge_qty1.stl</code><br><code>P03_flexure_floating_stage_qty1.stl</code><br><code>P08_blackboard_corner_clamp_qty4.stl</code></td><td>1<br>1<br>4</td><td><code>0.12–0.16 mm</code><br>4–5壁 / <b>60–80%</b><br><b>树状/有机支撑</b></td><td><code>P02/P03</code> 拆支撑后用 M3/M4 螺母逐槽通一遍（共 16×M3 + 2×M4 槽）及 <code>2.1 mm</code> 滑槽。<code>P08</code> 严禁强拧贴底，装时垫 0.48 mm 硬垫。</td></tr>
        <tr><td><b>盘 3</b><br>精小件<br>(100%实心)</td><td><code>P10A_loadcell_top_spacer_qty1.stl</code><br><code>P05_clamp_plate_XY_qty10.stl</code><br><code>P06_clamp_plate_theta_qty10.stl</code><br><code>P07_lock_u_shim_2mm_qty5.stl</code></td><td>1<br>10<br>10<br>5</td><td><code>0.12 mm</code><br><b>100% 实心</b><br>无支撑</td><td>替代全部金属板 <code>H01–H03</code>！<code>P05/P06</code>（8用2备）螺钉头下必垫 <b>M3 大平垫圈</b>。<code>P07</code>（3用2备）打完卡尺测厚，控在 <b>1.95–2.00 mm</b>（偏差可用 Z 轴 95–102% 重打）。</td></tr>
      </tbody>
    </table>

    <h2>二、14 颗极细外径滚花铜热熔螺母逐孔压入速查表（电烙铁建议 220–240 °C，务必垂直慢压齐平）</h2>
    <table>
      <thead><tr>
        <th style="width:10%">零件(数量)</th><th style="width:18%">铜螺母型号</th><th style="width:20%">底孔实测尺寸</th>
        <th style="width:18%">位置与孔距 (mm)</th><th style="width:20%">压入方向</th><th style="width:14%">配对螺钉与余隙</th>
      </tr></thead>
      <tbody>
        <tr><td><b>P00</b> (×4)</td><td><b>M3×6×OD4.2</b></td><td>Ø4.00 × 深 8.00 盲孔</td><td>底面四角 25×25</td><td>自底面垂直压入齐平</td><td><code>M3×12</code> (余隙 3.0)</td></tr>
        <tr><td><b>P01</b> (×4)</td><td><b>M3×6×OD4.2</b></td><td>Ø4.00 × 深 9.20 盲孔</td><td>Y槽上下各2 (距16.0)</td><td>自 ±Z 浅槽底压入略低 0.1</td><td><code>M3×10</code> (防顶底 1.4)</td></tr>
        <tr><td><b>P09</b> (×4)</td><td><b>M3×6×OD4.2</b></td><td>Ø4.00 × 通 7.00</td><td>下法兰 42×42 (32×32)</td><td>自下法兰底面向上压入齐平</td><td><code>M3×12</code> (顶留 1.0)</td></tr>
        <tr><td><b>P10B</b> (×2)</td><td><b>M4×8×OD5.3</b></td><td>阶梯：下Ø4.3×2 + 上Ø5.0×8</td><td>左脚 27×20 (距15.0)</td><td><span class="warn">自左脚顶面向下压抵台阶！</span></td><td><code>M4×25</code> 自底向上拉</td></tr>
      </tbody>
    </table>

    <div class="grid">
      <div class="box red">
        <h3>热熔螺母防爆孔红线</h3>
        <ul>
          <li><b>必须买“极细外径款”</b>：<code>M3×6×OD4.2</code> 与 <code>M4×8×OD5.3</code>！切勿误买 OD4.6 / OD5.0 或 OD6.0 普通款。</li>
          <li><b>P10B 方向绝对不能反：</b>从顶面压下抵住 2 mm 止推台阶，<code>M4×25</code> 从 <code>P01</code> 底部向上拉紧，才防拉脱！</li>
          <li><b>P01 防溢料：</b>压入端面略低 0.1 mm，冷却后用 M3 丝锥或螺杆空拧一圈确认无溢胶堵牙。</li>
        </ul>
      </div>
      <div class="box grn">
        <h3>FDM 件到货/下盘 3 项验收（□ 打勾）</h3>
        <ul>
          <li>□ <b>数量核齐：</b>总计 <b>36 件</b>无缺件、无翘边脱盘（尤其 <code>P05/P06/P07</code> 小平板）。</li>
          <li>□ <b>槽口通畅：</b><code>P01/P02/P03</code> 的 24.4/24.6 mm 浅槽无象脚瘤，<code>2.10 mm</code> 三处锁止槽可顺滑插拔 <code>P07</code>。</li>
          <li>□ <b>孔距实复：</b>发/打 <code>P01/P10A/P10B</code> 前，若已买 <code>10 N</code> 传感器请先用卡尺复核其左端 <code>2×M4</code> 孔距（图纸按 15.0 mm 占位）。</li>
        </ul>
      </div>
    </div>

    <div class="ft">
      <span>项目：粉笔虚线 (ipyt-chalktrick) · chalk-apparatus-v4r4 Plan B 包 3（2026-12-28）</span>
      <span>注意：<code>P02/P03</code> 原有 16×M3 + 2×M4 防转六角螺母槽全部保留，无需装铜热熔螺母</span>
    </div>
    </body></html>"""
    _render_html_to_1page_pdf(html_fdm, pdf_fdm)

    return {"s06": pdf_s06, "sla": pdf_sla, "fdm": pdf_fdm}


# =============================================================================
# 3. 三份彼此独立的直发 ZIP 压缩包
# =============================================================================
def _verify_zip(zip_path: Path, expected_count: int) -> dict:
    with zipfile.ZipFile(zip_path, "r") as zf:
        assert zf.testzip() is None, f"{zip_path.name} CRC 错误"
        infos = [i for i in zf.infolist() if not i.is_dir()]
        assert len(infos) == expected_count, f"{zip_path.name} 文件数 {len(infos)} != {expected_count}"
        assert all(i.file_size > 0 for i in infos), f"{zip_path.name} 存在空文件"
        return {"file": zip_path.name, "bytes": zip_path.stat().st_size, "count": len(infos), "names": [i.filename for i in infos]}


def build_three_turnkey_zips(dxf_s06: Path, pdfs: dict[str, Path]) -> dict[str, dict]:
    # --- 包 1: 快走丝 / 微激光厂 (5 文件) ---
    z1 = PLAN_B_DIR / "01_直发快走丝微激光厂_仅S06片簧6片.zip"
    txt1 = "\r\n".join([
        "======================================================================",
        "  Plan B 包 1｜直发快走丝 / 慢走丝 / 微加工激光厂（仅 S06 共 6 片）",
        "======================================================================",
        "请直接按根目录排版总图加工：",
        f"  {dxf_s06.name}",
        "  - 1 列青框 (117×32 mm)，内含 6 片 S06（3列×2行，共 12 个 Ø3.25 通孔）。",
        "  - 图层：SHEET_FRAME(青框)=外框不切；CUT_OUTER/CUT_HOLES(白线)=切穿；MATERIAL_LABEL(白字)=标注不切。",
        "  - 子目录《单件复核_切勿重复切割/》仅供尺寸复核，严禁重复下单切割！",
        "",
        "【发给客服/师傅的话术 — 方式A：顾客自购钢带来料叠切（最推荐，约 ¥45–70）】",
        "“师傅您好，我寄 SUS301-EH 0.15 mm 全硬不锈钢弹簧带给您，请按 DXF 总图帮我切 6 片 S06（共 12 孔）。",
        " 麻烦用两块 3–5 mm 废铁板/铝板把钢带上下夹紧成三明治，一次性快/中走丝叠切，不要单张裸切。",
        " 排版千万不要旋转 90°（长边须沿钢带轧向 X 轴），进刀点请放两端直边避开 3.66 mm 窄颈和凹圆角。",
        " 切完夹硬纸板平放寄回，谢谢！”",
        "",
        "【发给客服/师傅的话术 — 方式B：包工包料 / 蚀刻或超快微激光】",
        "“您好，按附件 DXF 做 6 片 S06，材质必须 SUS301-EH 全硬不锈钢弹簧带（0.15±0.005 mm，HV≥430，禁 304 替代），",
        " 轧向沿 DXF X 轴水平长边，严禁旋转。请用光化学蚀刻、叠片慢走丝或皮秒/飞秒/UV 微激光（严禁普通工业光纤激光直切！）。",
        " 轮廓公差 ±0.02 mm（颈宽 3.66±0.02），孔 Ø3.25(+0.05/-0)，出货夹平板平放密封防折痕，谢谢！”",
        "",
    ]).encode("utf-8-sig")
    with zipfile.ZipFile(z1, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.write(dxf_s06, arcname=dxf_s06.name)
        zf.writestr("S06加工工艺与验收说明单_必读.txt", txt1)
        zf.write(pdfs["s06"], arcname=pdfs["s06"].name)
        zf.write(DIR_04 / "S06_blade_theta_routeB_SUS301EH_0p15mm_qty8.dxf", arcname="单件复核_切勿重复切割/S06_single_ref_DO_NOT_RECUT.dxf")
        zf.write(DIR_04 / "S06_blade_theta_routeB_SUS301EH_0p15mm_qty8.step", arcname="单件复核_切勿重复切割/S06_single_ref_DO_NOT_RECUT.step")

    # --- 包 2: 嘉立创 / 三维猴 SLA (8 文件) ---
    z2 = PLAN_B_DIR / "02_直发嘉立创SLA_仅P04A_P04B_P04C共4件.zip"
    txt2 = "\r\n".join([
        "======================================================================",
        "  Plan B 包 2｜直发嘉立创 / 三维猴 SLA（仅 3 种共 4 件，15.91 cm³）",
        "======================================================================",
        "下单文件与数量（.step 与 .stl 几何完全相同，二选一上传，总件数核对为 4 件！）：",
        "  1. P04A_theta_hinge_rotor_qty1.step (.stl)                    × 1 件",
        "  2. P04B_swivel_chalk_holder_qty1.step (.stl)                  × 1 件（可选多打1个备）",
        "  3. P04C_collet_taper_8to11mm_qty2_VERTICAL_ONLY.step (.stl)   × 2 件（强制 Z 轴竖直摆放！）",
        "",
        "【直接复制发给客服/填备注】",
        "“共 3 个模型合计 4 件（P04A×1、P04B×1、P04C×2），单位 mm 1:1，选 8228 / LEDO 6060 / 未来 8000 高韧树脂。",
        " 重点：P04C 两个圆锥衬套必须沿 Z 轴竖直摆放打印（法兰朝下），严禁水平躺打，保证内锥同心和四瓣弹性不开裂。",
        " 请彻底清净 P04A/P04B 内部六角螺母槽和 P04C 四条开槽的残脂并做好 UV 后固化，谢谢！”",
        "",
    ]).encode("utf-8-sig")
    with zipfile.ZipFile(z2, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for src, dst in [
            (DIR_02 / "P04A_theta_hinge_rotor.step", "P04A_theta_hinge_rotor_qty1.step"),
            (DIR_02 / "P04A_theta_hinge_rotor.stl", "P04A_theta_hinge_rotor_qty1.stl"),
            (DIR_02 / "P04B_swivel_chalk_holder.step", "P04B_swivel_chalk_holder_qty1.step"),
            (DIR_02 / "P04B_swivel_chalk_holder.stl", "P04B_swivel_chalk_holder_qty1.stl"),
            (DIR_03 / "P04C_collet_taper_8to11mm.step", "P04C_collet_taper_8to11mm_qty2_VERTICAL_ONLY.step"),
            (DIR_03 / "P04C_collet_taper_8to11mm.stl", "P04C_collet_taper_8to11mm_qty2_VERTICAL_ONLY.stl"),
        ]:
            zf.write(src, arcname=dst)
        zf.writestr("嘉立创SLA下单话术与参数_必读.txt", txt2)
        zf.write(pdfs["sla"], arcname=pdfs["sla"].name)

    # --- 包 3: FDM 自打或拼单代打 (13 文件) ---
    z3 = PLAN_B_DIR / "03_FDM自打或代打_PETG_11种36件.zip"
    fdm_items = [
        (DIR_01 / "P00_gantry_z_adapter.stl", "P00_gantry_z_adapter_qty1.stl", 1),
        (DIR_01 / "P01_flexure_base_mount.stl", "P01_flexure_base_mount_qty1.stl", 1),
        (DIR_01 / "P09_z_column_spacer.stl", "P09_z_column_spacer_qty1.stl", 1),
        (DIR_01 / "P10A_loadcell_top_spacer.stl", "P10A_loadcell_top_spacer_qty1.stl", 1),
        (DIR_01 / "P10B_loadcell_rigid_bypass.stl", "P10B_loadcell_rigid_bypass_qty1.stl", 1),
        (DIR_02 / "P02_flexure_mid_bridge.stl", "P02_flexure_mid_bridge_qty1.stl", 1),
        (DIR_02 / "P03_flexure_floating_stage.stl", "P03_flexure_floating_stage_qty1.stl", 1),
        (DIR_02 / "P08_blackboard_corner_clamp.stl", "P08_blackboard_corner_clamp_qty4.stl", 4),
        (DIR_OPT / "P05_clamp_plate_XY.stl", "P05_clamp_plate_XY_qty10.stl", 10),
        (DIR_OPT / "P06_clamp_plate_theta.stl", "P06_clamp_plate_theta_qty10.stl", 10),
        (DIR_OPT / "P07_lock_u_shim_2mm.stl", "P07_lock_u_shim_2mm_qty5.stl", 5),
    ]
    assert sum(q for _, _, q in fdm_items) == 36
    txt3 = "\r\n".join([
        "======================================================================",
        "  Plan B 包 3｜FDM 自打或拼单代打（PETG / PLA+ · 11 种共 36 件）",
        "======================================================================",
        "总实心体积 255.23 cm³（80% 填充含支撑约 310 g）。所有文件名末尾 _qtyN 即打印数量。",
        "通用参数：0.4 mm 喷嘴、≥5 圈壁厚（≥2.0 mm）、象脚补偿 0.15 mm；",
        "  - 盘 1（P00/P01/P09/P10B ×1）：0.16–0.20 mm 层高，60–80% 填充，局部树状支撑；",
        "  - 盘 2（P02/P03 ×1 + P08 ×4）：0.12–0.16 mm 层高，60–80% 填充，树状/有机支撑并彻底清螺母槽；",
        "  - 盘 3（P10A ×1 + P05 ×10 + P06 ×10 + P07 ×5）：0.12 mm 层高，100% 实心，无支撑。",
        "",
        "【代打发客服话术】",
        "“您好，按压缩包内文件名末尾 _qtyN 数量用 PETG 打印，合计 36 件。P02/P03 层高请用 0.16 mm 树状支撑，",
        " 拆完麻烦帮大致清下螺母槽；P05/P06/P07/P10A 请用 0.12 mm 100% 实心打。请报价并确认发货时间，谢谢！”",
        "",
        "14 颗极细外径热熔铜螺母清单（详情见同包 PDF）：",
        "  - P00(×4), P01(×4), P09(×4): M3×6×OD4.2（底孔 Ø4.00）",
        "  - P10B(×2): M4×8×OD5.3（左脚阶梯孔，自顶面压下抵住 2 mm 止推台阶）",
        "",
    ]).encode("utf-8-sig")
    with zipfile.ZipFile(z3, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for src, dst, _ in fdm_items:
            zf.write(src, arcname=dst)
        zf.writestr("FDM切片参数与数量清单_必读.txt", txt3)
        zf.write(pdfs["fdm"], arcname=pdfs["fdm"].name)

    return {
        "z1": _verify_zip(z1, 5),
        "z2": _verify_zip(z2, 8),
        "z3": _verify_zip(z3, 13),
    }


# =============================================================================
# 4. Plan B 专属 1:1 严格比例 A4 横版直条裁剪 + S06 来料检验纸模 PDF & PNG
# =============================================================================
def _dim_h(ax: plt.Axes, x0: float, x1: float, y: float, text: str, col: str = "#1d4ed8", y_ext: float | None = None, fs: float = 5.0) -> None:
    if y_ext is not None:
        dy = 0.7 if y >= y_ext else -0.7
        ax.plot([x0, x0], [y_ext, y + dy], color=col, lw=0.45, ls=":")
        ax.plot([x1, x1], [y_ext, y + dy], color=col, lw=0.45, ls=":")
    ax.annotate("", xy=(x1, y), xytext=(x0, y), arrowprops=dict(arrowstyle="<->", color=col, lw=0.6, shrinkA=0, shrinkB=0))
    ax.text(0.5 * (x0 + x1), y + 0.6, text, color=col, fontsize=fs, fontweight="bold", ha="center", va="bottom")


def _dim_v(ax: plt.Axes, y0: float, y1: float, x: float, text: str, col: str = "#1d4ed8", x_ext: float | None = None, side: str = "left", fs: float = 5.0) -> None:
    if x_ext is not None:
        dx = -0.7 if side == "left" else 0.7
        ax.plot([x_ext, x + dx], [y0, y0], color=col, lw=0.45, ls=":")
        ax.plot([x_ext, x + dx], [y1, y1], color=col, lw=0.45, ls=":")
    ax.annotate("", xy=(x, y1), xytext=(x, y0), arrowprops=dict(arrowstyle="<->", color=col, lw=0.6, shrinkA=0, shrinkB=0))
    tx = x - 0.9 if side == "left" else x + 0.9
    ax.text(tx, 0.5 * (y0 + y1), text, color=col, fontsize=fs, fontweight="bold", ha="right" if side == "left" else "left", va="center", rotation=90)


def build_plan_b_1to1_template(s06_single: dict, out_pdf: Path, out_png: Path) -> dict:
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    # 绝对禁止 bbox_inches='tight'
    fig = plt.figure(figsize=(A4_W / 25.4, A4_H / 25.4), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.set_xlim(0.0, A4_W)
    ax.set_ylim(0.0, A4_H)
    ax.set_aspect("equal")
    ax.axis("off")

    ax.add_patch(Rectangle((5.0, 5.0), A4_W - 10.0, A4_H - 10.0, fill=False, edgecolor="#cbd5e1", lw=0.5))

    # 顶部标题条
    ax.add_patch(Rectangle((8.0, 189.0), 281.0, 13.0, facecolor="#0f4c5c", edgecolor="none"))
    ax.text(13.0, 197.2, "chalk-apparatus-v4r4 Plan B · 免打孔直条裁剪 & S06 到货 1:1 检验纸模", color="#FFFFFF", fontsize=11.5, fontweight="bold", va="center")
    ax.text(13.0, 192.1, "警告：打印必须选【实际大小 / 100% 缩放】，严禁“适应页面”！裁剪与检货前先用钢直尺量左上校准尺（严格 100.0 × 20.0 mm）", color="#fde68a", fontsize=7.5, fontweight="bold", va="center")
    ax.add_patch(FancyBboxPatch((246.0, 191.5), 39.0, 8.0, boxstyle="round,pad=0.3,rounding_size=1.2", facecolor="#dc2626", edgecolor="none"))
    ax.text(265.5, 195.5, "A4 横版 · 1:1 mm", color="#FFFFFF", fontsize=7.8, fontweight="bold", ha="center", va="center")

    # 校准尺 100 × 20 mm
    rx0, ry0 = 12.0, 165.0
    ax.add_patch(Rectangle((rx0, ry0), 100.0, 20.0, facecolor="#f8fafc", edgecolor="#0f172a", lw=0.85))
    for mm in range(0, 101, 5):
        tx = rx0 + mm
        is_maj = (mm % 10 == 0)
        ax.plot([tx, tx], [ry0, ry0 + (5.5 if is_maj else 3.0)], color="#0f172a", lw=0.75 if is_maj else 0.45)
        ax.plot([tx, tx], [ry0 + 20.0, ry0 + 20.0 - (3.5 if is_maj else 2.0)], color="#0f172a", lw=0.6 if is_maj else 0.4)
        if is_maj:
            lbl_x = tx + (0.8 if mm == 0 else (-0.8 if mm == 100 else 0.0))
            lbl_ha = "left" if mm == 0 else ("right" if mm == 100 else "center")
            ax.text(lbl_x, ry0 + 6.4, f"{mm}", fontsize=5.2, ha=lbl_ha, va="bottom", color="#0f172a")
    for mm in (0, 5, 10, 15, 20):
        ty = ry0 + mm
        w_tk = 3.5 if mm % 10 == 0 else 2.0
        ax.plot([rx0, rx0 + w_tk], [ty, ty], color="#0f172a", lw=0.6)
        ax.plot([rx0 + 100.0, rx0 + 100.0 - w_tk], [ty, ty], color="#0f172a", lw=0.6)
    ax.text(rx0 + 50.0, ry0 + 13.0, "打印校准尺：100.0 × 20.0 mm（误差须 ≤ ±0.3 mm）", fontsize=6.5, fontweight="bold", ha="center", va="center", color="#b91c1c")
    ax.text(rx0 + 102.0, ry0 + 10.0, "20 mm", fontsize=5.1, ha="left", va="center", rotation=90, color="#0f172a")

    # 顶部右侧提示框
    ax.add_patch(Rectangle((121.0, 165.0), 165.0, 20.0, facecolor="#f0fdf4", edgecolor="#16a34a", lw=0.75))
    ax.text(124.5, 181.2, "Plan B 零钢板手工打孔优势：只需剪直条 + 磨/剪 D 形找平垫圈 + 核验到货 S06", fontsize=6.8, fontweight="bold", color="#166534", va="center")
    ax.text(124.5, 176.2, "• X 钢带：SUS301-EH 全硬 0.15 mm × 12.0 mm 宽（买 0.5 m；12.7 mm 塞尺亦可）→ 直剪 68.0 mm × 4（免打孔）", fontsize=5.9, color="#1e293b", va="center")
    ax.text(124.5, 171.7, "• Y 钢带：SUS301-EH 全硬 0.50 mm × 12.0 mm 宽（买 0.5 m；12.7 mm 塞尺亦可）→ 直剪 70.0 mm × 4（免打孔）", fontsize=5.9, color="#1e293b", va="center")
    ax.text(124.5, 167.3, "• θ 簧片：包 1 外发快走丝 S06（0.15 mm，6 片）→ 到货直接平放下方“区 3”实线轮廓上验尺寸！", fontsize=5.9, color="#0f4c5c", fontweight="bold", va="center")

    # 区 1: X 免孔直条 68.0 × 12.0 × 0.15 mm × 4
    ax.add_patch(Rectangle((10.0, 88.0), 134.0, 72.0, facecolor="#f8fafc", edgecolor="#334155", lw=0.8, ls="--"))
    ax.text(14.0, 155.8, "区 1｜X 免孔直条：68.0 × 12.0 × 0.15 mm × 4（2用2备）", fontsize=6.8, fontweight="bold", color="#0f172a", va="center")
    ax.text(14.0, 151.3, "理论 kx = 144.29 N/m（12.7 mm 塞尺 152.70 N/m） · 零打孔直剪", fontsize=5.6, color="#475569", va="center")
    xx0 = 43.0
    for k, yy in enumerate([92.0, 106.5, 121.0, 135.5]):
        idx = 4 - k
        ax.add_patch(Rectangle((xx0, yy), 68.0, 12.0, facecolor="#FFFFFF", edgecolor="#000000", lw=0.95, zorder=3))
        ax.plot([xx0 + 10.0, xx0 + 10.0], [yy, yy + 12.0], color="#94a3b8", lw=0.35, ls=":", zorder=2)
        ax.plot([xx0 + 58.0, xx0 + 58.0], [yy, yy + 12.0], color="#94a3b8", lw=0.35, ls=":", zorder=2)
        ax.text(xx0 + 34.0, yy + 6.8, f"X-{idx}  68.0×12.0×0.15（免孔）", fontsize=5.8, fontweight="bold", ha="center", va="center", color="#0f172a")
        ax.text(xx0 + 34.0, yy + 2.8, "→ X 轧向沿长边（工作跨距 48.0）", fontsize=4.6, ha="center", va="center", color="#0284c7")
        if idx == 1:
            _dim_h(ax, xx0, xx0 + 68.0, yy - 2.3, "总长 68.0", y_ext=yy, fs=4.8)
            _dim_v(ax, yy, yy + 12.0, xx0 - 2.5, "12.0", x_ext=xx0, side="left", fs=4.8)
    # 左侧空白说明
    ax.text(14.5, 125.0, "剪裁提示：\n• 沿黑线直剪\n• 细砂纸轻倒\n  切口毛刺\n• 严禁折弯\n• 夹持端配\n  M3×0.15\n  D形剪平垫片", fontsize=5.0, color="#334155", va="center", linespacing=1.48)

    # 区 2: Y 免孔直条 70.0 × 12.0 × 0.50 mm × 4
    ax.add_patch(Rectangle((150.0, 88.0), 136.0, 72.0, facecolor="#f8fafc", edgecolor="#334155", lw=0.8, ls="--"))
    ax.text(154.0, 155.8, "区 2｜Y 免孔直条：70.0 × 12.0 × 0.50 mm × 4（2用2备）", fontsize=6.8, fontweight="bold", color="#0f172a", va="center")
    ax.text(154.0, 151.3, "理论 ky = 4728.0 N/m（2 mm 反力 9.46 N < 10 N） · 零打孔直剪", fontsize=5.6, color="#475569", va="center")
    yx0 = 183.0
    for k, yy in enumerate([92.0, 106.5, 121.0, 135.5]):
        idx = 4 - k
        ax.add_patch(Rectangle((yx0, yy), 70.0, 12.0, facecolor="#FFFFFF", edgecolor="#000000", lw=0.95, zorder=3))
        ax.plot([yx0 + 10.0, yx0 + 10.0], [yy, yy + 12.0], color="#94a3b8", lw=0.35, ls=":", zorder=2)
        ax.plot([yx0 + 60.0, yx0 + 60.0], [yy, yy + 12.0], color="#94a3b8", lw=0.35, ls=":", zorder=2)
        ax.text(yx0 + 35.0, yy + 6.8, f"Y-{idx}  70.0×12.0×0.50（免孔）", fontsize=5.8, fontweight="bold", ha="center", va="center", color="#0f172a")
        ax.text(yx0 + 35.0, yy + 2.8, "→ X 轧向沿长边（工作跨距 50.0）", fontsize=4.6, ha="center", va="center", color="#0284c7")
        if idx == 1:
            _dim_h(ax, yx0, yx0 + 70.0, yy - 2.3, "总长 70.0", y_ext=yy, fs=4.8)
            _dim_v(ax, yy, yy + 12.0, yx0 - 2.5, "12.0", x_ext=yx0, side="left", fs=4.8)
    ax.text(154.5, 125.0, "剪裁提示：\n• 用直铁皮剪\n  一次剪断\n• 切口砂平\n• 夹持端配\n  M3×0.50\n  D形磨平垫圈\n  防止压弯P05", fontsize=5.0, color="#334155", va="center", linespacing=1.48)

    # 区 3: 真实 S06 轮廓 1:1 来料检验比对模（×2）
    ax.add_patch(Rectangle((10.0, 12.0), 134.0, 71.0, facecolor="#f0fdfa", edgecolor="#0f766e", lw=0.85, ls="--"))
    ax.text(14.0, 78.6, "区 3｜S06 快走丝来料 1:1 检验轮廓（直接源自 CAD DXF 真实轮廓）", fontsize=6.7, fontweight="bold", color="#0f4c5c", va="center")
    ax.text(14.0, 74.1, "将到货 S06 逐片平放于下方黑线轮廓上核验：外廓 33.0×9.0、颈宽 3.66、孔 Ø3.25", fontsize=5.5, color="#475569", va="center")

    s_pts_rel = nest.sample_polyline_points(s06_single["verts"], arc_steps=48)
    s_xmin, s_ymin = s06_single["xmin"], s06_single["ymin"]
    for idx_s, (sx0, sy0) in enumerate([(23.0, 48.0), (23.0, 22.0)], start=1):
        pts_abs = [(sx0 + (px - s_xmin), sy0 + (py - s_ymin)) for px, py in s_pts_rel]
        ax.add_patch(Polygon(pts_abs, closed=True, facecolor="#FFFFFF", edgecolor="#000000", lw=0.95, zorder=3))
        for cx_r, cy_r, cr_r in s06_single["circles"]:
            hx = sx0 + (cx_r - s_xmin)
            hy = sy0 + (cy_r - s_ymin)
            ax.add_patch(Circle((hx, hy), cr_r, fill=False, edgecolor="#dc2626", lw=0.75, zorder=4))
            ax.plot([hx - 2.3, hx + 2.3], [hy, hy], color="#64748b", lw=0.35, zorder=3)
            ax.plot([hx, hx], [hy - 2.3, hy + 2.3], color="#64748b", lw=0.35, zorder=3)
        ax.text(sx0 + 16.5, sy0 + 4.5, f"b=3.66", fontsize=4.3, ha="center", va="center", color="#0f766e", fontweight="bold")
        if idx_s == 1:
            _dim_h(ax, sx0, sx0 + 33.0, sy0 + 10.6, "总长 33.0 mm（孔距 24.0）", col="#0f766e", y_ext=sy0 + 9.0, fs=4.7)
            _dim_v(ax, sy0, sy0 + 9.0, sx0 - 2.5, "9.0", col="#0f766e", x_ext=sx0, side="left", fs=4.7)
            _dim_v(ax, sy0 + 2.67, sy0 + 6.33, sx0 + 35.4, "3.66", col="#dc2626", x_ext=sx0 + 33.0, side="right", fs=4.5)
        ax.text(sx0 + 16.5, sy0 - 2.0, f"检验位 #{idx_s}（平放比对无明显外翘/缩颈）", fontsize=4.6, ha="center", va="top", color="#334155")

    ax.add_patch(Rectangle((69.0, 17.5), 70.0, 50.0, facecolor="#FFFFFF", edgecolor="#0f766e", lw=0.65))
    ax.text(72.0, 63.0, "S06 到货 4 项快速验收", fontsize=6.2, fontweight="bold", color="#0f4c5c", va="center")
    chk_lines = [
        "1. 轮廓比对：放到左图 1:1 框内，",
        "   颈宽用卡尺复测 3.66 ± 0.05 mm。",
        "2. 五点测厚：每片编号记录，挑厚差",
        "   最小的 4 片装机（目标 0.145–0.155）。",
        "3. 平整外观：放玻璃板端翘 ≤ 0.2 mm，",
        "   R1.0 圆角无烧黑缺口、无起刀瘤。",
        "4. 螺孔通畅：M3 螺杆自由穿过 Ø3.25",
        "   圆孔，不刮牙。",
        "",
        "注意：6 片中 4 用 2 备，多余放平密封。",
    ]
    for k, ln in enumerate(chk_lines):
        col_t = "#b91c1c" if ln.startswith("注意：") else "#1e293b"
        ax.text(72.0, 57.3 - k * 3.9, ln, fontsize=5.1, color=col_t, va="center")

    # 区 4: 免孔 X/Y 夹持端与精确 D 形磨平垫圈防弯装配图（真 2× 放大）
    ax.add_patch(Rectangle((150.0, 12.0), 136.0, 71.0, facecolor="#fff7ed", edgecolor="#ea580c", lw=0.85))
    ax.text(154.0, 78.6, "区 4｜免孔 X/Y 夹持端与 D 形找平垫圈装配图（真 2× 放大）", fontsize=6.7, fontweight="bold", color="#9a3412", va="center")
    ax.text(154.0, 74.1, "同样适用于 X 端（0.15 mm）与 Y 端（0.50 mm），防止 P05 塑料压板跨台阶弯折！", fontsize=5.4, color="#7c2d12", va="center")

    sc = 2.0
    cx_d, cy_d = 181.0, 42.5
    pk_w, pk_h = 10.0 * sc, 24.4 * sc
    ax.add_patch(Rectangle((cx_d - pk_w / 2, cy_d - pk_h / 2), pk_w, pk_h, facecolor="#e2e8f0", edgecolor="#475569", lw=0.75, ls="--"))
    st_h = 12.0 * sc
    ax.add_patch(Rectangle((cx_d - pk_w / 2 - 3.0, cy_d - st_h / 2), pk_w + 18.0, st_h, facecolor="#cbd5e1", edgecolor="#0f172a", lw=0.95))
    ax.text(cx_d + pk_w / 2 + 2.0, cy_d, "12.0 mm\n直条钢带", fontsize=4.8, ha="left", va="center", color="#0f172a", fontweight="bold")
    for sy in (-8.0, 8.0):
        yc = cy_d + sy * sc
        r_w = 3.5 * sc
        d_flat = 1.8 * sc
        a_cut = math.asin(d_flat / r_w)
        if sy > 0:
            angles = [-a_cut + (math.pi + 2.0 * a_cut) * (k / 48.0) for k in range(49)]
        else:
            angles = [math.pi - a_cut + (math.pi + 2.0 * a_cut) * (k / 48.0) for k in range(49)]
        pts = [(cx_d + r_w * math.cos(a), yc + r_w * math.sin(a)) for a in angles]
        ax.add_patch(Polygon(pts, closed=True, facecolor="#fde047", edgecolor="#a16207", lw=0.75, zorder=4))
        ax.add_patch(Circle((cx_d, yc), 1.625 * sc, facecolor="#FFFFFF", edgecolor="#dc2626", lw=0.8, zorder=5))
        ax.plot([cx_d - 2.3, cx_d + 2.3], [yc, yc], color="#dc2626", lw=0.45, zorder=6)
        ax.plot([cx_d, cx_d], [yc - 2.3, yc + 2.3], color="#dc2626", lw=0.45, zorder=6)

    notes_r = [
        ("① 双孔净空 13.0 mm", "#0f172a", True),
        ("   M3 螺距 16.0 mm，12 mm 钢带", "#334155", False),
        ("   居中穿过，每侧留 0.50 mm。", "#0284c7", False),
        ("② 黄色 = D 形找平垫圈", "#92400e", True),
        ("   • Y 端 (0.50 mm): M3×0.50 垫圈", "#1e293b", False),
        ("     靠钢带侧磨平留 1.8 mm（8 枚）", "#1e293b", False),
        ("   • X 端 (0.15 mm): M3×0.15 垫片", "#1e293b", False),
        ("     或同卷 0.15 废料垫（8 枚）", "#1e293b", False),
        ("③ P05 外压板螺钉头下", "#b91c1c", True),
        ("   再各垫 1 枚标准 M3 大平垫圈！", "#b91c1c", False),
        ("④ 夹持面可垫 1000# 细砂纸防滑。", "#475569", False),
    ]
    for k, (txt, col_n, bold) in enumerate(notes_r):
        ax.text(211.0, 64.5 - k * 4.45, txt, fontsize=5.1, color=col_n, fontweight="bold" if bold else "normal", va="center")

    # 页脚
    ax.text(14.0, 7.6, "项目：粉笔虚线 (ipyt-chalktrick) · chalk-apparatus-v4r4 Plan B（零改 CAD · 零钢板打孔）", fontsize=5.6, color="#64748b", va="center")
    ax.text(283.0, 7.6, "配套直发包：plan_b/01~03_*.zip ｜ 手册见 docs/实验指导/chalk-apparatus-v4r4_PlanB完整发厂与个人实操手册_2026-12-28.md", fontsize=5.2, color="#64748b", ha="right", va="center")

    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    # 严禁 bbox_inches='tight'
    fig.savefig(out_pdf, format="pdf")
    fig.savefig(out_png, format="png", dpi=220, facecolor="#FFFFFF")
    plt.close(fig)

    doc = pymupdf.open(out_pdf)
    assert doc.page_count == 1
    w_mm = doc[0].rect.width * 25.4 / 72.0
    h_mm = doc[0].rect.height * 25.4 / 72.0
    doc.close()
    assert abs(w_mm - A4_W) < 0.5 and abs(h_mm - A4_H) < 0.5
    return {"pages": 1, "width_mm": round(w_mm, 2), "height_mm": round(h_mm, 2)}


# =============================================================================
# 5. Plan B 一图看懂发包与执行总览图 PNG
# =============================================================================
def build_workflow_overview_png(dxf_parsed: dict, zip_info: dict, out_png: Path) -> None:
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    fig = plt.figure(figsize=(15.5, 8.4), dpi=200)
    fig.patch.set_facecolor("#f1f5f9")
    fig.text(0.5, 0.955, "chalk-apparatus-v4r4 Plan B 一图看懂｜三份直发包 + 零钢板打孔 DIY + 五步落地流程", fontsize=14, fontweight="bold", ha="center", va="center", color="#0f172a")
    fig.text(0.5, 0.918, "定制件参考预算：¥118 / ¥149 / ¥187（原五工艺中值 ¥1,839，省 ~92%） ｜ 3 组核心工况 status=2（-5° 盲测误差 1.32%）；-10° 为轻度调制边界（CV=0.089，仍具 82.6% 可见空白）", fontsize=8.8, ha="center", va="center", color="#334155")

    # 左上：黑底 S06 DXF 预览
    ax_dxf = fig.add_axes([0.03, 0.44, 0.34, 0.43])
    nest._render_panel(ax_dxf, dxf_parsed, "包 1 直发总图：S06×6（1框 117×32 · 12孔）")
    ax_dxf.set_title("包 1 直发总图：S06×6（1框 117×32 · 12孔）", color="#0f172a", fontsize=10.5, fontweight="bold", pad=8)

    # 右上：3 个直发包卡片区
    ax_cards = fig.add_axes([0.39, 0.44, 0.58, 0.43])
    ax_cards.set_xlim(0, 100)
    ax_cards.set_ylim(0, 100)
    ax_cards.axis("off")

    cards = [
        ("包 1｜快走丝 / 微激光厂", "#0f4c5c", "#f0fdfa", f"01_直发快走丝微激光厂_仅S06片簧6片.zip  ({zip_info['z1']['count']} 文件)",
         ["• 仅 S06（SUS301-EH 0.15 mm × 6片，4用2备）", "• 推荐：自购带材来料 + 废铁板夹持叠切（¥45–70）", "• 严禁普通光纤激光、严禁旋转破坏 X 轧向"], "¥45–70\n(+料¥18)"),
        ("包 2｜嘉立创 / 三维猴 SLA", "#5b21b6", "#f5f3ff", f"02_直发嘉立创SLA_仅P04A_P04B_P04C共4件.zip  ({zip_info['z2']['count']} 文件)",
         ["• 仅 P04A×1 + P04B×1 + P04C×2（15.91 cm³）", "• 选 8228 / LEDO 6060 高韧树脂（叠券包邮）", "• 强制备注：P04C 必须 Z 轴竖直摆放打印！"], "¥25–45\n包邮"),
        ("包 3｜FDM 自打或拼单代打", "#1e3a8a", "#eff6ff", f"03_FDM自打或代打_PETG_11种36件.zip  ({zip_info['z3']['count']} 文件)",
         ["• 11 种共 36 件（含 P05×10 / P06×10 / P07×5）", "• 255.2 cm³（≈310 g PETG），分 3 盘打印清单", "• 取代 H01–H03 金属板，立省两列开机费"], "自打¥20\n(代打+55)"),
    ]
    for i, (title, hdr_c, bg_c, fname, bullets, price) in enumerate(cards):
        y0 = 67.5 - i * 33.0
        ax_cards.add_patch(FancyBboxPatch((0, y0), 100, 29.5, boxstyle="round,pad=0.3,rounding_size=1.8", facecolor=bg_c, edgecolor=hdr_c, lw=1.4))
        ax_cards.add_patch(FancyBboxPatch((0, y0 + 21.0), 100, 8.5, boxstyle="round,pad=0.1,rounding_size=1.5", facecolor=hdr_c, edgecolor="none"))
        ax_cards.text(2.5, y0 + 25.2, title, color="#FFFFFF", fontsize=9.2, fontweight="bold", va="center")
        ax_cards.text(97.5, y0 + 25.2, fname, color="#e2e8f0", fontsize=6.4, ha="right", va="center")
        for k, b in enumerate(bullets):
            ax_cards.text(3.0, y0 + 16.0 - k * 5.6, b, color="#1e293b", fontsize=7.6, va="center")
        ax_cards.add_patch(FancyBboxPatch((80.5, y0 + 3.0), 17.0, 15.0, boxstyle="round,pad=0.2,rounding_size=1.2", facecolor="#FFFFFF", edgecolor=hdr_c, lw=0.9))
        ax_cards.text(89.0, y0 + 10.5, price, color=hdr_c, fontsize=8.0, fontweight="bold", ha="center", va="center")

    # 下半区：五步闭环执行流程图
    ax_flow = fig.add_axes([0.03, 0.04, 0.94, 0.35])
    ax_flow.set_xlim(0, 100)
    ax_flow.set_ylim(0, 100)
    ax_flow.axis("off")
    ax_flow.text(0.5, 92.0, "个人全流程执行路线图（照着打勾即可完成）", fontsize=11.0, fontweight="bold", color="#0f172a", va="center")

    steps = [
        ("阶段 1｜30 分钟", "下单与发包", "#0f4c5c", ["• 淘宝买 0.15/0.50 钢带", "  (12 mm 宽) + 热熔螺母", "  + M3×0.15/0.50 垫片", "• 三份 ZIP 分别发厂", "• 打印 1:1 纸模核尺"]),
        ("阶段 2｜到货验收", "三包质检", "#5b21b6", ["• S06 放 1:1 纸模比对", "  五点测厚挑 4 片", "• SLA 试通 Ø4 销孔", "  与 G2a 衬套 4 开槽", "• FDM 清 16+2 螺母槽"]),
        ("阶段 3｜40 分钟", "手工预处理", "#b45309", ["• 烙铁压 14 颗铜螺母", "  (P10B 自顶抵台阶!)", "• 直剪 X(68)/Y(70)×4", "• 磨/剪 16 枚 D 垫圈", "• P07 控厚 1.95–2.00"]),
        ("阶段 4｜10 步", "整机装配", "#1e3a8a", ["• 装静态支撑链 P00–P01", "• 装 Y/X 免孔直条", "  (必垫 D 形找平垫圈!)", "• 装 S06 交叉 θ 簧", "• 装 P04A/B/C 与 P08"]),
        ("阶段 5｜闭环验收", "E3 标定 & 首测", "#15803d", ["• 挂砝码标定实测", "  kx / ky / kθ", "• 首测 G2a @ -5°", "  Δy≈0.074 mm (0.35N)", "• 预期点距 ~2.18 mm"]),
    ]
    bw = 17.6
    gap = 2.6
    for i, (tag, title, col, items) in enumerate(steps):
        x0 = 0.8 + i * (bw + gap)
        ax_flow.add_patch(FancyBboxPatch((x0, 10.0), bw, 72.0, boxstyle="round,pad=0.3,rounding_size=2.0", facecolor="#FFFFFF", edgecolor=col, lw=1.4))
        ax_flow.add_patch(FancyBboxPatch((x0, 62.0), bw, 20.0, boxstyle="round,pad=0.1,rounding_size=1.8", facecolor=col, edgecolor="none"))
        ax_flow.text(x0 + bw / 2, 75.5, tag, color="#fde68a", fontsize=7.0, fontweight="bold", ha="center", va="center")
        ax_flow.text(x0 + bw / 2, 67.2, title, color="#FFFFFF", fontsize=9.2, fontweight="bold", ha="center", va="center")
        for k, it in enumerate(items):
            ax_flow.text(x0 + 1.0, 53.0 - k * 8.6, it, color="#1e293b", fontsize=7.0, va="center")
        if i < 4:
            ax_flow.add_patch(FancyArrowPatch((x0 + bw + 0.25, 46.0), (x0 + bw + gap - 0.25, 46.0), arrowstyle="-|>", mutation_scale=13, color="#475569", lw=1.8))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)


# =============================================================================
# 6. Plan B 专属采购与发厂总表 CSV (UTF-8-SIG)
# =============================================================================
def build_plan_b_bom_csv(out_csv: Path) -> None:
    rows = [
        # 定制发厂与打印部分 (合计 ¥118 / ¥149 / ¥187)
        ("包3-FDM自打", "P00/P01/P09/P10A/P10B/P02/P03/P08×4 + P05×10/P06×10/P07×5", "PETG 耗材 1.75mm（自备/创客空间）", "11种共36件，实心255.2 cm³（≈310 g）", 18, 20, 22, "用 03_FDM自打或代打 ZIP；无打印机代打约 +¥45–75"),
        ("包2-SLA外发", "P04A×1 + P04B×1 + P04C×2", "嘉立创 3D打印 8228 / LEDO 6060 高韧树脂", "3种共4件，实心15.91 cm³（P04C竖打）", 25, 35, 45, "用 02_直发嘉立创SLA ZIP；叠新人/学生券包邮"),
        ("包1-片簧原材", "SUS301-EH 全硬弹簧带 0.15 mm", "SUS301-EH 全硬不锈钢弹簧带 0.15mm 宽12mm(或30mm)", "宽12mm买0.5m剪X×4 + 宽30mm买0.3m寄切S06", 15, 18, 22, "必须全硬 EH (HV≥430)；可同店合购省运费"),
        ("包1-片簧原材", "SUS301-EH 全硬弹簧带 0.50×12 mm", "SUS301-EH 0.5mm 12mm宽 弹簧带 / 不锈钢塞尺片", "0.5 m（直剪 70 mm × 4，免打孔）", 12, 16, 20, "12.7 mm 现成塞尺片亦可（ky=5003.8 N/m）"),
        ("包1-快走丝加工", "S06 θ交叉片簧（来料夹板叠切）", "淘宝 快走丝 中走丝 线切割 来料加工", "1框 117×32 mm，6件 12孔（4用2备）", 45, 55, 70, "用 01_直发快走丝微激光厂 ZIP；包工包料约¥80–160"),
        ("找平垫圈耗材", "M3×0.50 + M3×0.15 超薄垫片 + M3 大平垫圈", "304不锈钢 M3×0.5平垫圈 / M3×0.15调整垫片", "各买1包（装 D 形垫圈与 P05/P06 压板）", 3, 5, 8, "零钢板打孔！省去 Ø3.5 mm 冲子费用"),
        ("小计（定制+片簧）", "不含机架/紧固件/滑台/测力链", "—", "—", 118, 149, 187, "原 v4r4 五工艺中值 ¥1,839（省 ~92%）"),
        # 淘宝必购标准紧固件 (若实验室无现成)
        ("必购-热熔螺母", "极细外径滚花铜热熔螺母", "H59黄铜滚花热熔螺母 M3×6×OD4.2 / M4×8×OD5.3", "M3×6×OD4.2(用12买25) + M4×8×OD5.3(用2买10)", 8, 10, 14, "严禁买OD4.6/OD5.0/OD6.0普通款！"),
        ("必购-紧固件包", "304 DIN912 螺丝螺母 + Ø4×6 圆柱销", "304 M3×10/12/35 M4×14/18/25 M5×16 + GB119 4×6销", "M3/M4/M5按BOM配齐（销用2买4）", 17, 22, 26, "若实验室已有常用螺丝可省"),
        ("必购-辅助耗材", "1000# 细砂纸 + 固体胶/双面胶", "水砂纸 800/1000目 + 钢直尺", "1张（倒毛刺 & 夹面防滑）", 2, 4, 6, "一般家里/实验室已有"),
        # 分阶段暂缓/借用大件
        ("分阶段-可暂缓", "STD-04: 10 N 平行梁 + ADS1256 高速采集", "首阶段装 P10B 旁路 + 手机960fps/48kHz录音", "先期 ¥0（后续再配约 ¥150–300）", 0, 0, 0, "用 Z 轴下压量 Δy×实测 ky 估算预载 N0"),
        ("分阶段-可借用", "STD-02: 直线光轴滑台 + 步进驱动", "借用实验室电动滑台/气垫导轨/旧3D机X轴", "先期 ¥0（新购约 ¥250–400）", 0, 0, 0, "满足匀速段 ≥ 200 mm 即可"),
    ]
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["分组", "代号/物料", "淘宝/嘉立创精确搜索关键词", "规格与数量", "低价(¥)", "中值(¥)", "高价(¥)", "对应直发包与避坑提示"])
        w.writerows(rows)


def main() -> None:
    dxf_s06 = PLAN_B_DIR / "PlanB_S06片簧排版总图_SUS301EH全硬0p15MM_6片.dxf"
    dxf_info = build_s06_dxf(dxf_s06)
    print(f"[1/5] S06 排版总图 R12 DXF 通过: {dxf_info['file']} ({dxf_info['frame_w']:.0f}×{dxf_info['frame_h']:.0f} mm, area_err={dxf_info['area_rel_err']:.2e}, margin={dxf_info['min_margin_mm']}mm, gap={dxf_info['min_gap_mm']}mm)")

    pdfs = build_three_pdfs()
    print("[2/5] 三份单页 A4 PDF 工艺/验收单导出并通过 1 页校验:")
    for k, p in pdfs.items():
        print(f"      - {p.name} ({p.stat().st_size:,} bytes)")

    zips = build_three_turnkey_zips(dxf_s06, pdfs)
    print("[3/5] 三份直发 ZIP 打包并通过 CRC 与文件数校验:")
    for k, info in zips.items():
        print(f"      - {info['file']}: {info['bytes']:,} bytes, {info['count']} files")

    tpl_pdf = PLAN_B_DIR / "PlanB_直条裁剪与S06来料1比1检验纸模_A4实际大小.pdf"
    tpl_png = PLAN_B_DIR / "views_plan_b_01_diy_cut_and_inspect.png"
    tpl_info = build_plan_b_1to1_template(dxf_info["s06_single"], tpl_pdf, tpl_png)
    print(f"[4/5] 1:1 裁剪与 S06 检验纸模通过: {tpl_pdf.name} ({tpl_info['width_mm']}×{tpl_info['height_mm']} mm, {tpl_info['pages']} 页)")

    ov_png = PLAN_B_DIR / "views_plan_b_02_workflow_and_packages.png"
    build_workflow_overview_png(dxf_info["parsed"], zips, ov_png)
    bom_csv = PLAN_B_DIR / "BOM_PlanB_采购与发厂总表.csv"
    build_plan_b_bom_csv(bom_csv)
    print(f"[5/5] 总览图与采购总表已生成: {ov_png.name}, {bom_csv.name}")


if __name__ == "__main__":
    main()
