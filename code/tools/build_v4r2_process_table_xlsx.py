#!/usr/bin/env python3
"""Build the machined-parts & 3-tier process Excel workbook for chalk-apparatus-v4r2."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[2]
CAD_DIR = ROOT / "assets" / "实验装置" / "chalk-apparatus-v4r2"
FEA_DIR = ROOT / "simulations" / "FEA_v4r2_2026-12-16"

BOM_CSV = CAD_DIR / "BOM_and_Order_List.csv"
MODEL_JSON = CAD_DIR / "model_report.json"
DFM_JSON = CAD_DIR / "dfm_audit_report.json"
SPRINGS_CSV = FEA_DIR / "springs.csv"

OUT_XLSX = (
    ROOT
    / "docs"
    / "实验指导"
    / "chalk-apparatus-v4r2_需加工零件与三档工艺汇总表_2026-12-16.xlsx"
)

PART_ORDER = [
    "P00",
    "P01",
    "P09",
    "P10A",
    "P10B",
    "P02",
    "P03",
    "P04A",
    "P04B",
    "P08",
    "P04C",
    "P04D",
    "P04E",
    "S02",
    "S04",
    "S06",
    "S01",
    "S03",
    "S05",
    "H01",
    "H02",
    "H03",
]

# Group display names and soft row tint colors
GROUP_META = {
    "厂家A_CNC机加工": ("01 CNC 金属件 (6061-T6)", "EEF4FB"),
    "厂家B_HP_MJF尼龙": ("02 MJF 尼龙件 (PA12)", "F2F7EE"),
    "厂家C_精密SLA树脂": ("03 SLA 精密件 (韧性树脂)", "FDF4EC"),
    "厂家D_光化学蚀刻/慢走丝": ("04 薄片弹性件 (SUS301-EH)", "F5F1FA"),
    "厂家E_精密板材激光/线切割": ("05 金属平板件 (6061-T6/304SS)", "EFF7F7"),
}

PART_SPECS: dict[str, dict[str, Any]] = {
    "P00": {
        "name": "龙门-Z柱转接座",
        "route_b_req": True,
        "attr": "必选主件",
        "low": "CNC 3轴铣削 6061-T6 + 4×M3 攻丝（±0.05 mm，本色/阳极）",
        "mid": "同低档 + 关键安装面平面度/孔距三坐标抽检",
        "high": "CNC 精铣 6061-T6（或 7075-T6）+ 基准面精磨/硬质阳极 + 全检报告",
        "note": "底面 4×M3×0.5 深 10 mm 攻丝；发厂前复核与 P09 对孔",
    },
    "P01": {
        "name": "柔度固定基座",
        "route_b_req": True,
        "attr": "必选主件",
        "low": "CNC 3轴铣削 6061-T6 + 4×M3 攻丝（±0.05 mm）",
        "mid": "同低档 + Y 定位浅槽（24.30×10.20×0.30 mm）与基准面精铣控平行度",
        "high": "同中档 + 传感器安装面精磨 + 全尺寸检具核验",
        "note": "已删废弃 25×25 LZ40 预留孔；发厂前仍须按实购 10 N 传感器校正 2×M4 孔位；保留 -Z 直通扳手槽",
    },
    "P09": {
        "name": "Z轴十字接柱",
        "route_b_req": True,
        "attr": "必选主件",
        "low": "CNC 3轴铣削 6061-T6 + 底面 4×M3 攻丝（敞口实心十字柱，±0.05 mm）",
        "mid": "同低档 + 上下法兰端面平行度精修",
        "high": "同中档 + 双端面精磨保垂直度 + 硬质阳极",
        "note": "上法兰 38×38 (25×25) 接 P00；下法兰 40×40 (32×32, 4×M3×0.5 攻丝) 接倒装 LZ40 底座 3-Ø3.5",
    },
    "P10A": {
        "name": "10N传感器垫块",
        "route_b_req": True,
        "attr": "必选主件",
        "low": "CNC 3轴铣削 6061-T6（40×40×7.0，含 2×Ø8.2×4.5 mm 沉头 + 底面 2.5 mm 应变区让位槽，±0.05 mm）",
        "mid": "同低档 + 厚度与上下平行度精控（±0.02 mm）",
        "high": "同中档 + 精磨上下平面 + 配实购传感器对孔精加工",
        "note": "LZ40 侧已按倒装 32×32 (4×Ø3.25) 改模并增 2.5 mm 让位槽；发厂前按实购 10 N 传感器核准 2×M4 孔距",
    },
    "P10B": {
        "name": "刚性旁路桥",
        "route_b_req": True,
        "attr": "必选主件",
        "low": "CNC 3轴铣削 6061-T6 + 2×M4 攻丝（81×40×19.72，右端 40×40×6.72 敞口四角法兰，±0.05 mm）",
        "mid": "同低档 + 19.72 mm 等高台阶精控（与传感器+P10A 等高）",
        "high": "同中档 + 基准面精磨 + 装机等高检具验证",
        "note": "LZ40 侧已改 32×32 敞口四角法兰（无破边沉孔）；左侧 2×M4×0.7 攻丝按实购传感器同步复核",
    },
    "P02": {
        "name": "Y-X正交过渡块",
        "route_b_req": True,
        "attr": "必选主件",
        "low": "HP MJF PA12（暗灰/黑，±0.15 mm），手工清粉去毛刺",
        "mid": "HP MJF PA12（同批同向附试条测 E）+ XY 浅槽局部精修/检平",
        "high": "高刚 PA12-GF 或 CNC POM/PEEK（须按新质量/惯量重校动力学）",
        "note": "XY 浅槽 24.40 mm；避免高湿吸潮漂移，记录同批试条模量",
    },
    "P03": {
        "name": "X-θ浮动载台",
        "route_b_req": True,
        "attr": "必选主件",
        "low": "HP MJF PA12（±0.15 mm），手工清通螺母窗与锁孔",
        "mid": "HP MJF PA12（同批试条）+ 交叉片簧安装面与 ±8.5° 限位面检验",
        "high": "高稳 PA12-GF 或 CNC POM/PEEK 轻量化精铣（重校随动质量）",
        "note": "检查 11 mm θ锁止耳、X 锁孔顶壁及 4 处 M3 螺母装入走廊通畅",
    },
    "P04A": {
        "name": "θ交叉片簧动座",
        "route_b_req": True,
        "attr": "必选主件",
        "low": "HP MJF PA12（±0.15 mm），Ø4.02 销孔到手用 Ø4.00 铰刀轻修",
        "mid": "HP MJF PA12 销座留加工余量后机加工精铰，保同轴度",
        "high": "HP MJF PA12/CNC POM + 枢轴镶金属衬套（重识转动惯量 I_yy）",
        "note": "确认 +Y 螺母凸台（配 M3×35）与 6.10 mm 枢轴销座完整",
    },
    "P04B": {
        "name": "调角粉笔夹持体",
        "route_b_req": True,
        "attr": "必选主件(1用1备)",
        "low": "HP MJF PA12（±0.15 mm），手工铰修 Ø4 销孔并与衬套选配",
        "mid": "HP MJF PA12 Ø14 主孔与 Ø4 销座留量后精镗/精铰（控隙 0.05–0.10 mm）",
        "high": "CNC 精密铣削 POM/PEEK + 枢轴金属衬套（重算惯量与夹紧力）",
        "note": "主孔 Ø14.00 配 Ø13.80 衬套；首件须做粉笔拔出/扭滑测试",
    },
    "P08": {
        "name": "黑板四角侧压夹码",
        "route_b_req": True,
        "attr": "必选主件",
        "low": "HP MJF PA12 + 按实测板厚配 ~0.48 mm 硬垫片 + 软垫/限位套控压",
        "mid": "改独立弹簧压紧结构（金属压块/MJF 底座配定量压簧），消过盈风险",
        "high": "标定弹簧压头 + 逐组力矩/压力检测，24 h 保压复测跳动 ≤0.10 mm",
        "note": "严禁原图直接强拧贴底（压舌底高 5.52 mm）；先小力逐级核查抗滑",
    },
    "P04C": {
        "name": "G2a圆锥弹性衬套",
        "route_b_req": True,
        "attr": "首件必选",
        "low": "工业级 SLA 韧性尼龙树脂（Somos Taurus/UTR-8100，±0.06 mm，强制竖打）+ 手工选配",
        "mid": "同材质指定后固化（不可混用料号）+ 全检内锥/外径，按实测分档配 P04B",
        "high": "CNC POM 或 PEEK 精密车铣开槽（需按新模量重算槽根与夹持力）",
        "note": "严禁水平摆放；检查 3 条二次释压槽全通尾端、最小壁厚 ≥1.40 mm",
    },
    "P04D": {
        "name": "Ø7 mm 圆柱衬套",
        "route_b_req": True,
        "attr": "必选主件",
        "low": "工业级 SLA 韧性尼龙树脂（±0.06 mm，强制竖打）+ 手工选配",
        "mid": "同材质指定后固化 + 实测外径分档配组",
        "high": "CNC POM 或 PEEK 精密车铣开槽（重算槽根与夹持力）",
        "note": "4 槽全通尾端；实测反复夹放防槽根开裂与粉笔压碎",
    },
    "P04E": {
        "name": "Ø10 mm 圆柱衬套",
        "route_b_req": True,
        "attr": "必选主件",
        "low": "工业级 SLA 韧性尼龙树脂（±0.06 mm，强制竖打）+ 手工选配",
        "mid": "同材质指定后固化 + 实测外径分档配组",
        "high": "CNC POM 或 PEEK 精密车铣开槽（重算槽根与夹持力）",
        "note": "4 槽全通尾端；搭配真实圆柱粉笔做多次夹放验收",
    },
    "S02": {
        "name": "Y向片簧 (0.50 mm)",
        "route_b_req": True,
        "attr": "首件必选(路线B复用+路线A)",
        "low": "线切割/光化学蚀刻/氮气精切 SUS301-EH + 五点测厚配对",
        "mid": "分选精密带材 + 叠片慢走丝；若实测偏硬再按实测改工作宽（候选 14.93 mm）",
        "high": "附带材材质证/轧向管控的精密慢走丝 + 根部去应力抛光 + 单片刚度标定",
        "note": "COMSOL 偏硬 +5.13%（6502.95 vs 6185.8 N/m）；2 mm 反力 13.01 N 超 10 N 传感器量程",
    },
    "S04": {
        "name": "路线B X片簧 (0.15 mm)",
        "route_b_req": True,
        "attr": "首件必选(路线B)",
        "low": "光化学蚀刻或叠片慢走丝 SUS301-EH（禁普通激光）+ 五点测厚配对",
        "mid": "分选精密带材 + 叠片慢走丝；若实测偏硬再调工作宽（候选 17.28 mm）",
        "high": "同 S02 高档（带材分选 + 慢走丝 + 边缘质检 + 逐组正反向标定）",
        "note": "COMSOL 偏硬 +5.89%（232.96 vs 220 N/m）；厚度公差须控 ±0.005 mm，无卷曲毛刺",
    },
    "S06": {
        "name": "路线B θ片簧 (0.15 mm)",
        "route_b_req": True,
        "attr": "首件必选(路线B)",
        "low": "光化学蚀刻或叠片慢走丝 SUS301-EH（禁普通激光）+ 四片测厚配对",
        "mid": "分选精密带材 + 叠片慢走丝（若需微调候选工作宽 3.66 mm）",
        "high": "同 S02 高档（四片严格同炉同轧向配对 + 逐组力矩回差标定）",
        "note": "COMSOL 偏硬 +2.46%（0.056764 vs 0.0554 N·m/rad，在 ±5% 带内）；建议多备 2–4 片",
    },
    "S01": {
        "name": "路线A X片簧 (0.15 mm)",
        "route_b_req": False,
        "attr": "可选对比(路线A)",
        "low": "光化学蚀刻/叠片慢走丝 SUS301-EH（禁普通激光）",
        "mid": "分选精密带材 + 叠片慢走丝",
        "high": "附带材证精密慢走丝 + 逐组刚度标定",
        "note": "路线 A 对照件（COMSOL +4.77%）；首件仅跑路线 B 可暂缓下单",
    },
    "S03": {
        "name": "路线A θ片簧 (0.20 mm)",
        "route_b_req": False,
        "attr": "可选对比(路线A)",
        "low": "光化学蚀刻/叠片慢走丝 SUS301-EH（禁普通激光）",
        "mid": "分选精密带材 + 叠片慢走丝",
        "high": "附带材证精密慢走丝 + 逐组力矩标定",
        "note": "路线 A 对照件（COMSOL +2.93%）；≤0.20 mm 均禁用普通激光",
    },
    "S05": {
        "name": "路线B 软Y片簧 (0.30 mm)",
        "route_b_req": False,
        "attr": "可选对比(路线B软Y)",
        "low": "线切割/蚀刻/氮气精切 SUS301-EH",
        "mid": "分选精密带材 + 叠片慢走丝",
        "high": "附带材证精密慢走丝 + 逐组刚度标定",
        "note": "软 Y 备用件（COMSOL +4.86%）；重力静沉 1.02 mm，首件优先用 S02",
    },
    "H01": {
        "name": "X/Y 片簧压板 (2.0 mm)",
        "route_b_req": True,
        "attr": "首件必选(取代P05)",
        "low": "精密激光/线切割 6061-T6 2.0 mm（±0.05 mm，去毛刺倒钝）",
        "mid": "线切割或 CNC 精铣 6061-T6 2.0 mm + 夹持面平面度/去锐边全检",
        "high": "CNC 精铣 + 夹持面精磨/微倒圆角（防片簧根部应力集中）+ 阳极",
        "note": "单重 1.20 g，禁止压伤 0.15 mm 薄片簧根部，务必彻底去毛刺",
    },
    "H02": {
        "name": "θ 片簧压板 (2.0 mm)",
        "route_b_req": True,
        "attr": "首件必选(取代P06)",
        "low": "精密微连接激光/线切割 6061-T6 2.0 mm（去毛刺倒钝）",
        "mid": "叠片线切割/CNC 精加工 6061-T6 2.0 mm（无微连接残留毛刺）",
        "high": "同 H01 高档（精磨接触面 + 边棱微倒角防割伤 S06）",
        "note": "零件小（9×9 mm），激光须微连接排版且到手逐片修平接点",
    },
    "H03": {
        "name": "三轴快插锁止垫片 (2.0 mm)",
        "route_b_req": True,
        "attr": "首件必选(取代P07)",
        "low": "精密光纤激光/线切割 304SS 2.0 mm（实测厚 1.95–2.00 mm）",
        "mid": "精密线切割 304SS + 逐片千分尺检厚（控 1.96–2.00 mm）+ 全倒钝",
        "high": "精密线切割 + 双面平磨至 1.98±0.01 mm + 端面导角防刮伤 MJF 槽",
        "note": "配套 2.10 mm 锁止槽；实厚绝不可超 2.00 mm，否则无法插拔",
    },
}


def load_sources() -> tuple[list[dict[str, str]], dict[str, Any], dict[str, Any], list[dict[str, str]]]:
    with BOM_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        bom_rows = list(csv.DictReader(f))
    with MODEL_JSON.open("r", encoding="utf-8") as f:
        model_data = json.load(f)
    with DFM_JSON.open("r", encoding="utf-8") as f:
        dfm_data = json.load(f)
    with SPRINGS_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        spring_rows = list(csv.DictReader(f))
    return bom_rows, model_data, dfm_data, spring_rows


def build_mass_lookup(model_data: dict[str, Any], dfm_data: dict[str, Any]) -> dict[str, float]:
    masses: dict[str, float] = {}
    for full_name, info in model_data["parts_metrics"].items():
        code = full_name.split("_", 1)[0]
        masses[code] = float(info["est_mass_g"])
    for item in dfm_data["laser_etch_dxf_checks"]:
        dxf = item["dxf"]
        code = dxf.split("_", 1)[0]
        vol_mm3 = float(item["vol_step_mm3"])
        if code in ("H01", "H02"):
            density_g_cm3 = 2.70
        elif code == "H03":
            density_g_cm3 = 8.00
        else:
            density_g_cm3 = 7.90
        masses[code] = round(vol_mm3 * density_g_cm3 / 1000.0, 2)
    return masses


def estimate_row_height(texts: list[str], col_widths: list[float], min_h: float = 24.0) -> float:
    max_lines = 1
    for txt, width in zip(texts, col_widths):
        if not txt:
            continue
        # Account for CJK double-width characters conservatively
        eff_chars = sum(1.85 if ord(ch) > 127 else 1.0 for ch in str(txt))
        lines_explicit = str(txt).count("\n") + 1
        usable_w = max(width - 2.5, 6.0)
        lines_wrapped = math.ceil(eff_chars / usable_w)
        max_lines = max(max_lines, lines_explicit, lines_wrapped)
    return max(min_h, max_lines * 15.5 + 8.0)


def thin_border(color: str = "C9D4DF") -> Border:
    side = Side(style="thin", color=color)
    return Border(left=side, right=side, top=side, bottom=side)


def style_range(
    ws: openpyxl.worksheet.worksheet.Worksheet,
    min_col: int,
    min_row: int,
    max_col: int,
    max_row: int,
    font: Font | None = None,
    fill: PatternFill | None = None,
    border: Border | None = None,
    alignment: Alignment | None = None,
) -> None:
    for r in range(min_row, max_row + 1):
        for c in range(min_col, max_col + 1):
            cell = ws.cell(row=r, column=c)
            if font is not None:
                cell.font = font
            if fill is not None:
                cell.fill = fill
            if border is not None:
                cell.border = border
            if alignment is not None:
                cell.alignment = alignment


def main() -> None:
    bom_rows, model_data, dfm_data, spring_rows = load_sources()
    masses = build_mass_lookup(model_data, dfm_data)
    bom_by_code = {row["代号"].strip(): row for row in bom_rows}

    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "需加工零件三档工艺汇总"
    ws2 = wb.create_sheet(title="三档策略与发厂前必核风险")

    # Fonts & fills
    f_title = Font(name="Microsoft YaHei", size=14, bold=True, color="FFFFFF")
    f_sub = Font(name="Microsoft YaHei", size=9.5, italic=False, color="1F3851")
    f_hdr = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
    f_sec = Font(name="Microsoft YaHei", size=11, bold=True, color="16365C")
    f_body = Font(name="Microsoft YaHei", size=9.5, color="1E293B")
    f_code = Font(name="Microsoft YaHei", size=9.5, bold=True, color="0F2942")
    f_sum = Font(name="Microsoft YaHei", size=10, bold=True, color="0F2942")
    f_warn = Font(name="Microsoft YaHei", size=9.5, bold=True, color="9A3412")

    fill_title = PatternFill("solid", fgColor="16365C")
    fill_sub = PatternFill("solid", fgColor="E9F0F7")
    fill_hdr = PatternFill("solid", fgColor="244B75")
    fill_sum = PatternFill("solid", fgColor="DCE6F1")
    fill_sec = PatternFill("solid", fgColor="D9E4F0")
    fill_warn = PatternFill("solid", fgColor="FFF4E5")
    border_std = thin_border("C5D1DD")
    border_hdr = thin_border("1A3656")

    # =========================================================================
    # Sheet 1: 需加工零件三档工艺汇总
    # =========================================================================
    ws1.views.sheetView[0].showGridLines = True
    col_widths_1 = [24, 9, 22, 13, 14, 18, 17, 13, 38, 38, 38, 44]
    for idx, w in enumerate(col_widths_1, start=1):
        ws1.column_dimensions[get_column_letter(idx)].width = w

    ws1.merge_cells("A1:L1")
    ws1["A1"] = "chalk-apparatus-v4r2 需加工零件与三档工艺汇总表（基于 2026-12-16 COMSOL 预评估与接口核查）"
    style_range(
        ws1, 1, 1, 12, 1,
        font=f_title,
        fill=fill_title,
        alignment=Alignment(horizontal="left", vertical="center", indent=1),
    )
    ws1.row_dimensions[1].height = 30

    ws1.merge_cells("A2:L2")
    ws1["A2"] = (
        "基线：assets/实验装置/chalk-apparatus-v4r2/（0 项高/严重 DFM 缺陷）及 simulations/FEA_v4r2_2026-12-16/。"
        "全量定制加工 22 种 56 件；若首件仅试制路线 B，先下必选 19 种 48 件（暂缓 S01/S03/S05）。"
        "optional_3d_backup/ 内 P05/P06/P07 已隔离勿下单；STD-01~STD-07 为外购标准件（见 Sheet 2）。"
    )
    style_range(
        ws1, 1, 2, 12, 2,
        font=f_sub,
        fill=fill_sub,
        border=border_std,
        alignment=Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1),
    )
    ws1.row_dimensions[2].height = 32

    headers_1 = [
        "发厂分组",
        "代号",
        "零件名称",
        "首件路线B必选数量",
        "全量数量(含路线A对照)",
        "采购属性",
        "外形尺寸 (mm)",
        "单件估算质量 (g)",
        "低档工艺（首轮试制）",
        "中档工艺（推荐复购）",
        "高档工艺（高耐久/精密标定）",
        "发厂文件与加工验收要点",
    ]
    for c_idx, h in enumerate(headers_1, start=1):
        cell = ws1.cell(row=3, column=c_idx, value=h)
        cell.font = f_hdr
        cell.fill = fill_hdr
        cell.border = border_hdr
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws1.row_dimensions[3].height = 30

    start_row = 4
    for offset, code in enumerate(PART_ORDER):
        r = start_row + offset
        bom = bom_by_code[code]
        spec = PART_SPECS[code]
        group_key = bom["发厂分组"].strip()
        group_label, hex_bg = GROUP_META[group_key]
        row_fill = PatternFill("solid", fgColor=hex_bg)

        total_qty = int(bom["数量"].strip())
        route_b_qty = total_qty if spec["route_b_req"] else 0
        dims = bom["外形尺寸"].replace(" mm", "").strip()
        mass_g = masses[code]
        file_ref = bom["发厂文件路径"].strip()
        note_full = f"{spec['note']}｜文件：{file_ref}"

        vals = [
            group_label,
            code,
            spec["name"],
            route_b_qty,
            total_qty,
            spec["attr"],
            dims,
            mass_g,
            spec["low"],
            spec["mid"],
            spec["high"],
            note_full,
        ]
        for c_idx, val in enumerate(vals, start=1):
            cell = ws1.cell(row=r, column=c_idx, value=val)
            cell.fill = row_fill
            cell.border = border_std
            if c_idx == 2:
                cell.font = f_code
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif c_idx in (4, 5):
                cell.font = f_body
                cell.number_format = "0"
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif c_idx == 8:
                cell.font = f_body
                cell.number_format = "0.00"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif c_idx in (6, 7):
                cell.font = f_body
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            else:
                cell.font = f_body
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

        ws1.row_dimensions[r].height = estimate_row_height(
            [str(v) for v in vals], col_widths_1, min_h=28.0
        )

    end_row = start_row + len(PART_ORDER) - 1  # row 25
    sum_row = end_row + 1  # row 26
    ws1.cell(row=sum_row, column=1, value="合计（需加工零件）")
    c_kinds = ws1.cell(row=sum_row, column=2, value=f"=COUNTA(B{start_row}:B{end_row})")
    c_kinds.number_format = '0" 种"'
    ws1.cell(row=sum_row, column=3, value="路线 B 首件必选 / 全量总件数")
    c_rb = ws1.cell(row=sum_row, column=4, value=f"=SUM(D{start_row}:D{end_row})")
    c_rb.number_format = '0" 件"'
    c_all = ws1.cell(row=sum_row, column=5, value=f"=SUM(E{start_row}:E{end_row})")
    c_all.number_format = '0" 件"'
    ws1.merge_cells(start_row=sum_row, start_column=6, end_row=sum_row, end_column=12)
    ws1.cell(
        row=sum_row,
        column=6,
        value="说明：首件路线 B 建议 S04/S06 各多备 2–4 片防装调折损；LZ40 侧已按 32×32 倒装完成改模（见 v4r2_LZ40适配CNC改模工程图_2026-12-16.pdf），P01/P10A/P10B 发厂前仍须按实购 10 N 传感器核准 2×M4 孔距。",
    )
    style_range(
        ws1, 1, sum_row, 12, sum_row,
        font=f_sum,
        fill=fill_sum,
        border=border_hdr,
        alignment=Alignment(horizontal="center", vertical="center", wrap_text=True),
    )
    ws1.cell(row=sum_row, column=1).alignment = Alignment(horizontal="left", vertical="center")
    ws1.cell(row=sum_row, column=6).alignment = Alignment(horizontal="left", vertical="center")
    ws1.row_dimensions[sum_row].height = 28

    ws1.freeze_panes = "A4"
    ws1.auto_filter.ref = f"A3:L{end_row}"
    ws1.page_setup.orientation = ws1.ORIENTATION_LANDSCAPE
    ws1.page_setup.paperSize = ws1.PAPERSIZE_A4
    ws1.sheet_properties.pageSetUpPr.fitToPage = True
    ws1.page_setup.fitToWidth = 1
    ws1.page_setup.fitToHeight = 0

    # =========================================================================
    # Sheet 2: 三档策略与发厂前必核风险
    # =========================================================================
    ws2.views.sheetView[0].showGridLines = True
    col_widths_2 = [20, 22, 20, 24, 24, 48]
    for idx, w in enumerate(col_widths_2, start=1):
        ws2.column_dimensions[get_column_letter(idx)].width = w

    cur_r = 1
    ws2.merge_cells(start_row=cur_r, start_column=1, end_row=cur_r, end_column=6)
    ws2.cell(row=cur_r, column=1, value="chalk-apparatus-v4r2 三档工艺策略、发厂前必核风险与附属清单")
    style_range(
        ws2, 1, cur_r, 6, cur_r,
        font=f_title,
        fill=fill_title,
        alignment=Alignment(horizontal="left", vertical="center", indent=1),
    )
    ws2.row_dimensions[cur_r].height = 30
    cur_r += 2

    def add_section_banner(title: str) -> None:
        nonlocal cur_r
        ws2.merge_cells(start_row=cur_r, start_column=1, end_row=cur_r, end_column=6)
        ws2.cell(row=cur_r, column=1, value=title)
        style_range(
            ws2, 1, cur_r, 6, cur_r,
            font=f_sec,
            fill=fill_sec,
            border=border_std,
            alignment=Alignment(horizontal="left", vertical="center", indent=1),
        )
        ws2.row_dimensions[cur_r].height = 24
        cur_r += 1

    def add_table(headers: list[str], rows: list[list[Any]], warn_col: int | None = None) -> None:
        nonlocal cur_r
        for c_idx, h in enumerate(headers, start=1):
            cell = ws2.cell(row=cur_r, column=c_idx, value=h)
            cell.font = f_hdr
            cell.fill = fill_hdr
            cell.border = border_hdr
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws2.row_dimensions[cur_r].height = 26
        cur_r += 1

        for r_idx, row_vals in enumerate(rows):
            bg = "FFFFFF" if r_idx % 2 == 0 else "F7FAFC"
            row_fill = PatternFill("solid", fgColor=bg)
            for c_idx, val in enumerate(row_vals, start=1):
                cell = ws2.cell(row=cur_r, column=c_idx, value=val)
                cell.fill = fill_warn if (warn_col == c_idx) else row_fill
                cell.border = border_std
                if warn_col == c_idx:
                    cell.font = f_warn
                elif c_idx == 1:
                    cell.font = f_code
                else:
                    cell.font = f_body
                cell.alignment = Alignment(
                    horizontal="center" if c_idx == 1 else "left",
                    vertical="center",
                    wrap_text=True,
                )
            ws2.row_dimensions[cur_r].height = estimate_row_height(
                [str(v) for v in row_vals], col_widths_2, min_h=24.0
            )
            cur_r += 1
        cur_r += 1

    # Table 1: Three-tier strategy
    add_section_banner("一、三档工艺分档定位与升级触发条件（来源：simulations/FEA_v4r2_2026-12-16/结果说明.md）")
    t1_headers = ["工艺档位", "相对成本", "适用阶段 / 触发条件", "核心工艺改动", "代价与工程边界", "备注"]
    t1_rows = [
        [
            "低档（首轮试制）",
            "低",
            "首轮试制与原理打通（先下路线 B 19 种 48 件）",
            "保留 v4r2 原五工艺，P08 配硬垫+软垫限位，P04B/衬套选配，片簧五点测厚配对",
            "增加手工检测与配对工作量，零件互换性有限",
            "成本按工序、工装和检测量相对排序，未询价；无需整套换工艺",
        ],
        [
            "中档（推荐复购）",
            "中（推荐）",
            "夹持重复性差或实测刚度超 ±5% 带时采用",
            "P04B 主孔与 Ø4 销座留量后精镗/精铰；衬套按实测分档；片簧用分选精密带材叠片慢走丝；P08 改独立弹簧压紧",
            "增加机加工工装、精密分选与检测费",
            "不推翻五工艺主体架构，直接解决重复性与刚度偏差",
        ],
        [
            "高档（高耐久/精密标定）",
            "高",
            "反复夹放出现开裂或长期保压蠕变漂移仍超标时采用",
            "夹套改 CNC POM 或 PEEK 精密开槽；P04A/B 枢轴镶金属衬套；P08 采用标定弹簧压头 + 逐组力矩/压力检测",
            "材料与单件机加成本高；须按新模量重算槽根、夹持力与运动惯量，并重新识别动态参数",
            "适用于长期高频试验平台定型",
        ],
    ]
    add_table(t1_headers, t1_rows)

    # Table 2: 4 Must-check risks before ordering
    add_section_banner("二、发厂前必核的 4 项建模与结构风险（来源：v4r2 传感器局部图核查 & COMSOL 预评估）")
    t2_headers = ["风险序号", "涉事零件", "风险等级", "建模/仿真量化发现", "发厂与装调应对措施", "依据文档"]
    t2_rows = [
        [
            "RISK-01",
            "P01 / P10A / P10B",
            "发厂前必改核",
            "CAD 中 RUNJIA LZ40 已按 32×32 倒装完成改模（见 docs/实验指导/v4r2_LZ40适配CNC改模工程图_2026-12-16.pdf）；但 10 N 平行梁仍为简化占位件（15 mm 孔距），受力端左侧首个 M4×25 螺钉轴线落于占位梁左端边缘",
            "发厂前仅剩实购 10 N 传感器实物孔位图须核实，按传感器校正 P01/P10A/P10B 的 2×M4 孔距与边缘余量后再发 CNC 厂",
            "figures/结果图/v4r2_传感器固定放大_2026-12-16.png",
        ],
        [
            "RISK-02",
            "P08",
            "装配必控",
            "STEP 压舌底高 5.52 mm，相对 6.00 mm 黑板过盈 0.48 mm；强拧贴底时仿真出现严重角点应力集中（网格加密 414→842 MPa）",
            "严禁直接硬拧贴底；按实测板厚减实测台阶配约 0.48 mm 硬垫片，并用可压缩薄垫+限位套控预压（10 N 下位移 0.0126 mm），24 h 复测跳动 ≤0.10 mm",
            "simulations/FEA_v4r2_2026-12-16/结果说明.md",
        ],
        [
            "RISK-03",
            "P04B / P04C~E",
            "配合风险",
            "P04B 主孔 Ø14±0.15 mm 配 SLA 衬套 Ø13.8±0.06 mm，极端直径间隙 -0.01 至 +0.41 mm（紧端易卡、松端易滑）",
            "首轮试制手工选配，并做实粉笔拔出/扭滑/反复夹放裂纹检验；中档复购对 P04B 孔留量精镗控隙 0.05–0.10 mm",
            "simulations/FEA_v4r2_2026-12-16/结果说明.md",
        ],
        [
            "RISK-04",
            "S02 / S04 / S06",
            "刚度与过载",
            "COMSOL 组合刚度较目标偏硬：S04 +5.89%、S02 +5.13%、S06 +2.46%；且 S02 在 2 mm 满行程反力 13.01 N > 10 N 传感器量程",
            "先五点测厚配对并实测正反向五级刚度；若仍偏硬仅缩放工作宽度（首轮候选 S04=17.28, S02=14.93, S06=3.66 mm）；Y 满行程标定勿直连 10 N 传感器",
            "simulations/FEA_v4r2_2026-12-16/springs.csv",
        ],
    ]
    add_table(t2_headers, t2_rows, warn_col=3)

    # Table 3: COMSOL spring stiffness summary from springs.csv
    add_section_banner("三、6 组片簧 COMSOL 刚度复核与宽度修正候选（源自 springs.csv）")
    t3_headers = [
        "片簧代号",
        "目标刚度",
        "COMSOL 组合刚度",
        "偏差 / ±0.005 mm 厚度范围",
        "行程单片峰值应力 (MPa)",
        "首轮宽度调整候选 (若实测偏硬)",
    ]
    width_candidates = {
        "S04": "17.28 mm（原 18.30 mm，仅改宽不改厚）",
        "S02": "14.93 mm（原 15.70 mm，仅改宽不改厚）",
        "S06": "3.66 mm（原 3.75 mm，仅改宽不改厚）",
        "S01": "路线 A 对照，按实测 K目标/K实测 缩放",
        "S03": "路线 A 对照，按实测 K目标/K实测 缩放",
        "S05": "路线 B 软 Y 备用，按实测 K目标/K实测 缩放",
    }
    t3_rows = []
    for sr in spring_rows:
        sid = sr["id"].strip()
        unit = sr["unit"].strip()
        target = sr["target"].strip()
        k_val = float(sr["K"])
        err = float(sr["error_pct"])
        kmin = float(sr["t_min_K"])
        kmax = float(sr["t_max_K"])
        peak = float(sr["peak_MPa"])
        t3_rows.append([
            sid,
            f"{target} {unit}",
            f"{k_val:.4g} {unit}",
            f"+{err:.2f}%（{kmin:.4g}–{kmax:.4g} {unit}）",
            f"{peak:.1f} MPa（vs 屈服 1150 MPa）",
            width_candidates.get(sid, "—"),
        ])
    add_table(t3_headers, t3_rows)

    # Table 4: Isolated backup parts & Standard purchased items from BOM
    add_section_banner("四、防重购隔离备选件（勿下单）与外购标准件清单（源自 BOM_and_Order_List.csv）")
    t4_headers = ["代号", "名称", "类别 / 状态", "数量", "规格 / 材料", "工程说明与接口备注"]
    t4_rows = []
    for row in bom_rows:
        code = row["代号"].strip()
        if code in PART_SPECS:
            continue
        t4_rows.append([
            code,
            row["文件名/物料名称"].strip(),
            f"{row['类别'].strip()}｜{row['采购状态与互斥组'].strip()}",
            row["数量"].strip(),
            f"{row['推荐材料'].strip()}｜{row['外形尺寸'].strip()}",
            row["工程说明与接口备注"].strip(),
        ])
    add_table(t4_headers, t4_rows, warn_col=3)

    ws2.freeze_panes = "A2"
    ws2.page_setup.orientation = ws2.ORIENTATION_LANDSCAPE
    ws2.page_setup.paperSize = ws2.PAPERSIZE_A4
    ws2.sheet_properties.pageSetUpPr.fitToPage = True
    ws2.page_setup.fitToWidth = 1
    ws2.page_setup.fitToHeight = 0

    OUT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT_XLSX)
    print(f"Saved: {OUT_XLSX}")


if __name__ == "__main__":
    main()
