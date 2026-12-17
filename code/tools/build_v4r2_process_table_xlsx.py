#!/usr/bin/env python3
"""Build the tier-organized process & reference cost Excel workbook for chalk-apparatus-v4r2."""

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
    / "chalk-apparatus-v4r2_需加工零件与三档工艺成本汇总表_2026-12-17.xlsx"
)

SHEET_OVERVIEW = "总览_三档成本与工艺对照"
SHEET_LOW = "低档_PETG+PA12降本试制"
SHEET_MID = "中档_v4r2五工艺推荐定型"
SHEET_HIGH = "高档_精密标定高耐久版"
SHEET_STD = "标准件_攻丝自检与必核风险"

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

PROCESS_CATEGORIES = [
    "01 FDM 3D打印 (PETG)",
    "02 尼龙烧结 (PA12 SLS/MJF)",
    "03 精密SLA树脂 (韧性尼龙)",
    "04 CNC 金属机加工 (6061/7075-T6)",
    "05 CNC 工程塑料/专用组件 (POM/PEEK/压头)",
    "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
    "07 金属平板件 (6061-T6/304SS 精切)",
]

CATEGORY_FILLS = {
    "01 FDM 3D打印 (PETG)": "FFF6EC",
    "02 尼龙烧结 (PA12 SLS/MJF)": "F2F7EE",
    "03 精密SLA树脂 (韧性尼龙)": "FDF3F6",
    "04 CNC 金属机加工 (6061/7075-T6)": "EEF4FB",
    "05 CNC 工程塑料/专用组件 (POM/PEEK/压头)": "F0F0FA",
    "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)": "F5F1FA",
    "07 金属平板件 (6061-T6/304SS 精切)": "EFF7F7",
}

RHO_BY_MAT = {
    "PETG": 1.27e-3,
    "PA12": 1.01e-3,
    "SLA": 1.13e-3,
    "AL6061": 2.70e-3,
    "POM": 1.41e-3,
    "SUS301": 7.90e-3,
    "SS304": 8.00e-3,
}

PART_BASE: dict[str, dict[str, Any]] = {
    "P00": {"name": "龙门-Z柱转接座", "route_b_req": True, "attr": "必选主件"},
    "P01": {"name": "柔度固定基座", "route_b_req": True, "attr": "必选主件"},
    "P09": {"name": "Z轴十字接柱", "route_b_req": True, "attr": "必选主件"},
    "P10A": {"name": "10N传感器垫块", "route_b_req": True, "attr": "必选主件"},
    "P10B": {"name": "刚性旁路桥", "route_b_req": True, "attr": "必选主件"},
    "P02": {"name": "Y-X正交过渡块", "route_b_req": True, "attr": "必选主件"},
    "P03": {"name": "X-θ浮动载台", "route_b_req": True, "attr": "必选主件"},
    "P04A": {"name": "θ交叉片簧动座", "route_b_req": True, "attr": "必选主件"},
    "P04B": {"name": "调角粉笔夹持体", "route_b_req": True, "attr": "必选主件(1用1备)"},
    "P08": {"name": "黑板四角侧压夹码", "route_b_req": True, "attr": "必选主件"},
    "P04C": {"name": "G2a圆锥弹性衬套", "route_b_req": True, "attr": "首件必选"},
    "P04D": {"name": "Ø7 mm 圆柱衬套", "route_b_req": True, "attr": "必选主件"},
    "P04E": {"name": "Ø10 mm 圆柱衬套", "route_b_req": True, "attr": "必选主件"},
    "S02": {"name": "Y向片簧 (0.50 mm)", "route_b_req": True, "attr": "首件必选(B复用+A)"},
    "S04": {"name": "路线B X片簧 (0.15 mm)", "route_b_req": True, "attr": "首件必选(路线B)"},
    "S06": {"name": "路线B θ片簧 (0.15 mm)", "route_b_req": True, "attr": "首件必选(路线B)"},
    "S01": {"name": "路线A X片簧 (0.15 mm)", "route_b_req": False, "attr": "可选对比(路线A)"},
    "S03": {"name": "路线A θ片簧 (0.20 mm)", "route_b_req": False, "attr": "可选对比(路线A)"},
    "S05": {"name": "路线B 软Y片簧 (0.30 mm)", "route_b_req": False, "attr": "可选对比(软Y)"},
    "H01": {"name": "X/Y 片簧压板 (2.0 mm)", "route_b_req": True, "attr": "首件必选(取代P05)"},
    "H02": {"name": "θ 片簧压板 (2.0 mm)", "route_b_req": True, "attr": "首件必选(取代P06)"},
    "H03": {"name": "三轴快插锁止垫片 (2.0 mm)", "route_b_req": True, "attr": "首件必选(取代P07)"},
}

TIER_PARTS: dict[str, dict[str, dict[str, Any]]] = {
    "low": {
        "P00": {
            "cat": "01 FDM 3D打印 (PETG)",
            "rho": "PETG",
            "proc": "FDM PETG（≥5圈壁厚/60–100%填充，±0.2 mm）",
            "thread": "热熔 M3 铜螺母×4（背面撞2020梁不可背螺母；底孔扩Ø4.0–4.2×深8，用M3×6×OD4.2/4.5，配原M3×12）",
            "price": (15, 22, 30),
            "note": "自备FDM可省外发费；孔周壁厚10.2 mm极充裕，务必扩底孔后再热熔",
        },
        "P01": {
            "cat": "01 FDM 3D打印 (PETG)",
            "rho": "PETG",
            "proc": "FDM PETG（≥5圈壁厚/60–100%填充；修除左窗0.5 mm薄皮）",
            "thread": "热熔 M3 铜螺母×4（Y端上下各2；底孔扩Ø4.0–4.2×深7.5，用M3×6×OD4.2/4.5勿穿透窗顶，配原M3×10）",
            "price": (15, 22, 30),
            "note": "发厂前按实购10 N梁复核2×M4孔距；保留-Z直通扳手槽",
        },
        "P09": {
            "cat": "01 FDM 3D打印 (PETG)",
            "rho": "PETG",
            "proc": "FDM PETG（高壁厚+高填充，注意层间抗弯；40×40下法兰）",
            "thread": "免攻丝：下法兰4×Ø2.5扩Ø3.3–3.4光孔 + 上方敞口配普通M3螺母/垫片，螺钉换M3×16（忌装OD5.0铜螺母防角壁裂）",
            "price": (20, 30, 40),
            "note": "PETG支架悬吊共振约155–273 Hz，仅适用低速路线B(62–66 Hz)初试，不宜跑高频路线A",
        },
        "P10A": {
            "cat": "02 尼龙烧结 (PA12 SLS/MJF)",
            "rho": "PA12",
            "proc": "PA12 SLS（±0.15 mm，40×40×7，含2.5 mm让位槽）",
            "thread": "免攻丝（全光孔）：4×Ø3.25拧入LZ40；2×Ø4.3+Ø8.2沉头拧入传感器（必垫M4窄平垫控轻力，防压塌2.5 mm底台）",
            "price": (15, 22, 30),
            "note": "发厂前按实购10 N梁核准2×M4孔距；左M4沉头距让位槽台阶仅0.40 mm须轻拧",
        },
        "P10B": {
            "cat": "01 FDM 3D打印 (PETG)",
            "rho": "PETG",
            "proc": "FDM PETG（高壁厚/80–100%填充，81×40×19.72）",
            "thread": "免攻丝（严禁热熔M4！）：左脚距端面仅3.5 mm热熔必爆壁；扩Ø4.3光孔 + 顶面普通M4螺母/垫片，螺钉换M4×30/32",
            "price": (12, 18, 25),
            "note": "发厂前按实购传感器复核左端2×M4孔距；PETG旁路共振降至~273 Hz(串联~155 Hz)",
        },
        "P02": {
            "cat": "01 FDM 3D打印 (PETG)",
            "rho": "PETG",
            "proc": "FDM PETG（高支撑清理难度；强烈建议单独升级PA12 SLS，仅约+¥33）",
            "thread": "免攻丝（自带防转螺母槽）：8×M3 + 1×M4内嵌六角沉孔（FDM须彻底清支撑保螺母落位）",
            "price": (15, 22, 30),
            "note": "FDM易致XY浅槽/2.1 mm锁止缝偏差及螺母窗难清；预算允许优先将P02调回PA12 SLS",
        },
        "P03": {
            "cat": "02 尼龙烧结 (PA12 SLS/MJF)",
            "rho": "PA12",
            "proc": "PA12 SLS（±0.15 mm，无支撑印，手工清粉清通螺母窗）",
            "thread": "免攻丝（自带防转螺母槽）：8×M3 + 1×M4内嵌六角沉孔",
            "price": (25, 38, 50),
            "note": "检查11 mm θ锁止耳、X锁孔顶壁及4处M3螺母装入走廊通畅",
        },
        "P04A": {
            "cat": "02 尼龙烧结 (PA12 SLS/MJF)",
            "rho": "PA12",
            "proc": "PA12 SLS（±0.15 mm；Ø4.02销孔到手用Ø4.00铰刀轻修）",
            "thread": "免攻丝（自带防转螺母槽）：5×M3 + 1×M4内嵌六角沉孔（锁角配M3×35）",
            "price": (15, 25, 35),
            "note": "确认+Y螺母凸台与6.10 mm枢轴销座完整",
        },
        "P04B": {
            "cat": "02 尼龙烧结 (PA12 SLS/MJF)",
            "rho": "PA12",
            "proc": "PA12 SLS（±0.15 mm，1用1备；手工铰修销孔并配衬套）",
            "thread": "免攻丝（自带防转螺母槽）：1×M3夹紧耳六角沉孔（配M3×12）",
            "price": (12, 18, 25),
            "note": "与PA12衬套极端间隙-0.10~+0.50 mm，须细砂纸/铰刀手工选配并做拔出扭滑测验",
        },
        "P08": {
            "cat": "02 尼龙烧结 (PA12 SLS/MJF)",
            "rho": "PA12",
            "proc": "PA12 SLS（±0.15 mm）+ 配~0.48 mm硬垫与软垫限位控压",
            "thread": "免攻丝（光孔）：1×Ø3.25通孔拧入滑板",
            "price": (8, 11, 15),
            "note": "严禁直接强拧贴底（压舌底高5.52 mm过盈0.48 mm）；24 h复测跳动≤0.10 mm",
        },
        "P04C": {
            "cat": "02 尼龙烧结 (PA12 SLS/MJF)",
            "rho": "PA12",
            "proc": "PA12 SLS（±0.15 mm，表面粗糙颗粒须手工打磨内孔与彻底清粉）",
            "thread": "无螺孔（开口四瓣弹性衬套，核查4槽全通尾端）",
            "price": (8, 11, 15),
            "note": "PA12替代SLA导致圆度与光洁度下降，装G2a粉笔前务必清粉修毛刺防卡滑",
        },
        "P04D": {
            "cat": "02 尼龙烧结 (PA12 SLS/MJF)",
            "rho": "PA12",
            "proc": "PA12 SLS（±0.15 mm，手工清粉并打磨选配P04B）",
            "thread": "无螺孔（4槽全通尾端）",
            "price": (8, 11, 15),
            "note": "反复夹放验收防槽根脆断与粉笔压碎",
        },
        "P04E": {
            "cat": "02 尼龙烧结 (PA12 SLS/MJF)",
            "rho": "PA12",
            "proc": "PA12 SLS（±0.15 mm，手工清粉并打磨选配P04B）",
            "thread": "无螺孔（4槽全通尾端）",
            "price": (8, 11, 15),
            "note": "搭配真实圆柱粉笔做多次夹放验收",
        },
        "S02": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "线切割/光化学蚀刻/氮气精切 SUS301-EH 0.50 mm + 五点测厚配对",
            "thread": "免攻丝（光孔）：4×Ø3.25（压板夹紧）",
            "price": (35, 45, 60),
            "note": "COMSOL偏硬+5.13%(6503 N/m)；2 mm满行程反力13.01 N超10 N传感器量程",
        },
        "S04": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "光化学蚀刻或叠片慢走丝 SUS301-EH 0.15 mm（禁普通激光）",
            "thread": "免攻丝（光孔）：4×Ø3.25",
            "price": (40, 55, 70),
            "note": "建议与S06同厚0.15 mm拼版摊薄起步费；COMSOL偏硬+5.89%，控厚±0.005 mm",
        },
        "S06": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "光化学蚀刻或叠片慢走丝 SUS301-EH 0.15 mm（禁普通激光）",
            "thread": "免攻丝（光孔）：2×Ø3.25",
            "price": (20, 30, 40),
            "note": "COMSOL +2.46%(在±5%带内)；建议多备2–4片防装调折损",
        },
        "S01": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "光化学蚀刻/叠片慢走丝 SUS301-EH 0.15 mm（路线A对照，可暂缓）",
            "thread": "免攻丝（光孔）：4×Ø3.25",
            "price": (40, 55, 70),
            "note": "低档PETG支架(155–273 Hz)不建议跑高频路线A，首件仅下单路线B可暂缓",
        },
        "S03": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "光化学蚀刻/叠片慢走丝 SUS301-EH 0.20 mm（路线A对照，可暂缓）",
            "thread": "免攻丝（光孔）：2×Ø3.25",
            "price": (25, 35, 45),
            "note": "≤0.20 mm禁用普通激光；首件仅跑路线B可暂缓",
        },
        "S05": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "线切割/蚀刻/氮气精切 SUS301-EH 0.30 mm（软Y备用，可暂缓）",
            "thread": "免攻丝（光孔）：4×Ø3.25",
            "price": (35, 45, 60),
            "note": "重力静沉1.02 mm，首件优先复用S02，本件可暂缓",
        },
        "H01": {
            "cat": "07 金属平板件 (6061-T6/304SS 精切)",
            "rho": "AL6061",
            "proc": "精密激光/线切割 6061-T6 2.0 mm（±0.05 mm，去毛刺倒钝）",
            "thread": "免攻丝（光孔）：2×Ø3.25",
            "price": (5, 7, 10),
            "note": "单重1.20 g，务必倒钝防割伤0.15 mm片簧根部",
        },
        "H02": {
            "cat": "07 金属平板件 (6061-T6/304SS 精切)",
            "rho": "AL6061",
            "proc": "精密微连接激光/线切割 6061-T6 2.0 mm（修平微连接点并倒钝）",
            "thread": "免攻丝（光孔）：1×Ø3.25",
            "price": (4, 6, 8),
            "note": "件小(9×9 mm)，到手逐片修平接点防压伤S06",
        },
        "H03": {
            "cat": "07 金属平板件 (6061-T6/304SS 精切)",
            "rho": "SS304",
            "proc": "精密光纤激光/线切割 304SS 2.0 mm（实测厚1.95–2.00 mm，倒钝）",
            "thread": "无螺孔（U型快插槽 + 挂孔）",
            "price": (8, 11, 15),
            "note": "配套2.10 mm锁止槽；实厚绝不可超2.00 mm",
        },
    },
    "mid": {
        "P00": {
            "cat": "04 CNC 金属机加工 (6061/7075-T6)",
            "rho": "AL6061",
            "proc": "CNC 3轴铣削 6061-T6（±0.05 mm，本色/阳极 + 基准面抽检）",
            "thread": "CNC直接攻丝：底面4×M3×0.5盲孔深10 mm（配M3×12）；两翼2×Ø5.3光孔（配M5×16）",
            "price": (90, 125, 160),
            "note": "发厂前复核与P09 25×25对孔",
        },
        "P01": {
            "cat": "04 CNC 金属机加工 (6061/7075-T6)",
            "rho": "AL6061",
            "proc": "CNC 3轴铣削 6061-T6（±0.05 mm，精铣Y浅槽控平行度）",
            "thread": "CNC直接攻丝：Y端上下共4×M3×0.5深8.7 mm（配M3×10）；右侧2×Ø4.3光孔（配M4×25）",
            "price": (180, 250, 320),
            "note": "已删废弃25×25 LZ40孔；发厂前须按实购10 N传感器校正2×M4孔距",
        },
        "P09": {
            "cat": "04 CNC 金属机加工 (6061/7075-T6)",
            "rho": "AL6061",
            "proc": "CNC 3轴铣削 6061-T6（敞口实心十字柱，±0.05 mm，端面平行度精修）",
            "thread": "CNC直接攻丝：下法兰32×32 4×M3×0.5通孔（接倒装LZ40 3-Ø3.5）；上法兰25×25 4×Ø3.25光孔",
            "price": (150, 205, 260),
            "note": "总高74.53 mm锚定倒装LZ40 40 mm基准面",
        },
        "P10A": {
            "cat": "04 CNC 金属机加工 (6061/7075-T6)",
            "rho": "AL6061",
            "proc": "CNC 3轴铣削 6061-T6（40×40×7.0，含2×Ø8.2×4.5沉头+2.5 mm让位槽，厚控±0.02）",
            "thread": "免攻丝（全光孔+沉头）：4×Ø3.25锁LZ40；2×Ø4.3沉头锁10 N梁（配M4×14）",
            "price": (70, 100, 130),
            "note": "发厂前按实购10 N传感器核准2×M4孔距",
        },
        "P10B": {
            "cat": "04 CNC 金属机加工 (6061/7075-T6)",
            "rho": "AL6061",
            "proc": "CNC 3轴铣削 6061-T6（81×40×19.72等高台阶精控，敞口四角32×32法兰）",
            "thread": "CNC直接攻丝：左脚2×M4×0.7通孔（15 mm距，复用M4×25）；右端4×Ø3.25光孔",
            "price": (140, 190, 240),
            "note": "悬吊共振1401 Hz；左侧2×M4攻丝按实购传感器同步复核",
        },
        "P02": {
            "cat": "02 尼龙烧结 (PA12 SLS/MJF)",
            "rho": "PA12",
            "proc": "HP MJF PA12（暗灰/黑，±0.15 mm，同批同向附试条测E，零支撑）",
            "thread": "免攻丝（自带防转螺母槽）：8×M3 + 1×M4内嵌六角沉孔",
            "price": (40, 55, 70),
            "note": "XY浅槽24.40 mm；避免高湿吸潮漂移，记录同批试条模量",
        },
        "P03": {
            "cat": "02 尼龙烧结 (PA12 SLS/MJF)",
            "rho": "PA12",
            "proc": "HP MJF PA12（±0.15 mm，同批试条 + 交叉安装面与±8.5°限位面检验）",
            "thread": "免攻丝（自带防转螺母槽）：8×M3 + 1×M4内嵌六角沉孔",
            "price": (28, 40, 52),
            "note": "检查11 mm θ锁止耳、X锁孔顶壁及4处M3螺母走廊通畅",
        },
        "P04A": {
            "cat": "02 尼龙烧结 (PA12 SLS/MJF)",
            "rho": "PA12",
            "proc": "HP MJF PA12（±0.15 mm，销座留量机加工精铰至Ø4.00保同轴）",
            "thread": "免攻丝（自带防转螺母槽）：5×M3 + 1×M4内嵌六角沉孔",
            "price": (18, 26, 35),
            "note": "确认+Y螺母凸台（配M3×35）与6.10 mm枢轴销座完整",
        },
        "P04B": {
            "cat": "02 尼龙烧结 (PA12 SLS/MJF)",
            "rho": "PA12",
            "proc": "HP MJF PA12（1用1备，Ø14主孔与Ø4销座留量精镗/精铰控隙0.05–0.10 mm）",
            "thread": "免攻丝（自带防转螺母槽）：1×M3夹紧耳六角沉孔",
            "price": (14, 20, 26),
            "note": "首件须做粉笔拔出/扭滑测试",
        },
        "P08": {
            "cat": "02 尼龙烧结 (PA12 SLS/MJF)",
            "rho": "PA12",
            "proc": "HP MJF PA12（±0.15 mm）+ 独立弹簧压紧改造或~0.48 mm配垫限位",
            "thread": "免攻丝（光孔）：1×Ø3.25通孔",
            "price": (8, 12, 16),
            "note": "严禁原图直接强拧贴底；先小力逐级核查抗滑与24 h跳动≤0.10 mm",
        },
        "P04C": {
            "cat": "03 精密SLA树脂 (韧性尼龙)",
            "rho": "SLA",
            "proc": "工业级 SLA 韧性尼龙树脂（Somos Taurus/UTR-8100，±0.06 mm，强制竖打+指定后固化）",
            "thread": "无螺孔（3条二次释压槽全通尾端，最小壁厚≥1.40 mm）",
            "price": (15, 22, 30),
            "note": "全检内锥/外径，按实测分档配P04B",
        },
        "P04D": {
            "cat": "03 精密SLA树脂 (韧性尼龙)",
            "rho": "SLA",
            "proc": "工业级 SLA 韧性尼龙树脂（±0.06 mm，强制竖打+指定后固化）",
            "thread": "无螺孔（4槽全通尾端，按实测外径分档配组）",
            "price": (15, 22, 30),
            "note": "实测反复夹放防槽根开裂与粉笔压碎",
        },
        "P04E": {
            "cat": "03 精密SLA树脂 (韧性尼龙)",
            "rho": "SLA",
            "proc": "工业级 SLA 韧性尼龙树脂（±0.06 mm，强制竖打+指定后固化）",
            "thread": "无螺孔（4槽全通尾端，按实测外径分档配组）",
            "price": (15, 22, 30),
            "note": "搭配真实圆柱粉笔做多次夹放验收",
        },
        "S02": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "分选精密带材 + 叠片慢走丝 SUS301-EH 0.50 mm（若实测偏硬改候选宽14.93 mm）",
            "thread": "免攻丝（光孔）：4×Ø3.25",
            "price": (38, 50, 65),
            "note": "COMSOL +5.13%；2 mm反力13.01 N超10 N量程，标定勿直连10 N传感器",
        },
        "S04": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "分选精密带材 + 叠片慢走丝 SUS301-EH 0.15 mm（禁普通激光；候选宽17.28 mm）",
            "thread": "免攻丝（光孔）：4×Ø3.25",
            "price": (45, 60, 75),
            "note": "COMSOL +5.89%；控厚±0.005 mm，建议与S06拼版",
        },
        "S06": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "分选精密带材 + 叠片慢走丝 SUS301-EH 0.15 mm（禁普通激光；候选宽3.66 mm）",
            "thread": "免攻丝（光孔）：2×Ø3.25",
            "price": (22, 32, 42),
            "note": "COMSOL +2.46%（在±5%带内）；建议多备2–4片",
        },
        "S01": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "分选精密带材 + 叠片慢走丝 SUS301-EH 0.15 mm（路线A对照）",
            "thread": "免攻丝（光孔）：4×Ø3.25",
            "price": (45, 60, 75),
            "note": "COMSOL +4.77%；首件仅跑路线B可暂缓",
        },
        "S03": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "分选精密带材 + 叠片慢走丝 SUS301-EH 0.20 mm（路线A对照）",
            "thread": "免攻丝（光孔）：2×Ø3.25",
            "price": (26, 38, 50),
            "note": "COMSOL +2.93%；≤0.20 mm均禁用普通激光",
        },
        "S05": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "分选精密带材 + 叠片慢走丝 SUS301-EH 0.30 mm（路线B软Y备用）",
            "thread": "免攻丝（光孔）：4×Ø3.25",
            "price": (38, 50, 65),
            "note": "COMSOL +4.86%；重力静沉1.02 mm，首件优先S02",
        },
        "H01": {
            "cat": "07 金属平板件 (6061-T6/304SS 精切)",
            "rho": "AL6061",
            "proc": "精密线切割/CNC精铣 6061-T6 2.0 mm + 夹持面平面度/去锐边全检",
            "thread": "免攻丝（光孔）：2×Ø3.25",
            "price": (10, 14, 18),
            "note": "单重1.20 g，禁止压伤0.15 mm片簧根部",
        },
        "H02": {
            "cat": "07 金属平板件 (6061-T6/304SS 精切)",
            "rho": "AL6061",
            "proc": "叠片线切割/CNC精加工 6061-T6 2.0 mm（无微连接残留毛刺）",
            "thread": "免攻丝（光孔）：1×Ø3.25",
            "price": (8, 11, 15),
            "note": "9×9 mm小件，去净微连接残留",
        },
        "H03": {
            "cat": "07 金属平板件 (6061-T6/304SS 精切)",
            "rho": "SS304",
            "proc": "精密线切割 304SS 2.0 mm + 逐片千分尺检厚（控1.96–2.00 mm）+ 全倒钝",
            "thread": "无螺孔（U型快插槽 + 挂孔）",
            "price": (15, 20, 25),
            "note": "配套2.10 mm锁止槽；实厚绝不可超2.00 mm",
        },
    },
    "high": {
        "P00": {
            "cat": "04 CNC 金属机加工 (6061/7075-T6)",
            "rho": "AL6061",
            "proc": "CNC 精铣 6061/7075-T6 + 基准面精磨/硬质阳极 + 三坐标全检报告",
            "thread": "CNC精密攻丝（螺纹通止规全检）：底面4×M3×0.5深10 mm；两翼2×Ø5.3光孔",
            "price": (220, 290, 360),
            "note": "最高刚性基准，附形位公差与螺纹检验报告",
        },
        "P01": {
            "cat": "04 CNC 金属机加工 (6061/7075-T6)",
            "rho": "AL6061",
            "proc": "CNC 精铣 6061/7075-T6 + Y槽/传感器安装面精磨 + 硬质阳极 + 全检",
            "thread": "CNC精密攻丝（通止规检验）：Y端4×M3×0.5；右侧2×Ø4.3按实购传感器对孔精加工",
            "price": (380, 490, 600),
            "note": "配实购10 N传感器孔位检具核验",
        },
        "P09": {
            "cat": "04 CNC 金属机加工 (6061/7075-T6)",
            "rho": "AL6061",
            "proc": "CNC 精铣 6061/7075-T6 + 双端面精磨保垂直度 + 硬质阳极 + 全检",
            "thread": "CNC精密攻丝（通止规检验）：下法兰32×32 4×M3×0.5通孔；上法兰25×25 4×Ø3.25",
            "price": (320, 410, 500),
            "note": "确保倒装LZ40与P00间平行度/垂直度",
        },
        "P10A": {
            "cat": "04 CNC 金属机加工 (6061/7075-T6)",
            "rho": "AL6061",
            "proc": "CNC 精铣 6061/7075-T6 + 上下平面精磨(±0.01 mm) + 配传感器对孔精加工",
            "thread": "免攻丝（全光孔+精密沉头）：4×Ø3.25 + 2×Ø4.3/Ø8.2×4.5",
            "price": (160, 220, 280),
            "note": "硬质阳极绝缘耐压，消除传感器贴合接触间隙",
        },
        "P10B": {
            "cat": "04 CNC 金属机加工 (6061/7075-T6)",
            "rho": "AL6061",
            "proc": "CNC 精铣 6061/7075-T6 + 19.72 mm等高基准面精磨 + 装机等高检具验证",
            "thread": "CNC精密攻丝（通止规检验）：左脚2×M4×0.7；右端4×Ø3.25",
            "price": (300, 390, 480),
            "note": "保证档位1/2快速切换无Z向高度偏差",
        },
        "P02": {
            "cat": "05 CNC 工程塑料/专用组件 (POM/PEEK/压头)",
            "rho": "POM",
            "proc": "CNC 精密铣削 POM/PEEK（或高稳PA12-GF留量精修；须重校随动质量）",
            "thread": "免攻丝（防转六角沉孔精密清角）：8×M3 + 1×M4",
            "price": (180, 250, 320),
            "note": "消除尼龙吸潮蠕变漂移；改材后须重标定stage_mass_y",
        },
        "P03": {
            "cat": "05 CNC 工程塑料/专用组件 (POM/PEEK/压头)",
            "rho": "POM",
            "proc": "CNC 轻量化精铣 POM/PEEK（高精度交叉斜面与±8.5°限位面）",
            "thread": "免攻丝（防转六角沉孔精密清角）：8×M3 + 1×M4",
            "price": (220, 300, 380),
            "note": "须重校随动质量stage_mass_x",
        },
        "P04A": {
            "cat": "05 CNC 工程塑料/专用组件 (POM/PEEK/压头)",
            "rho": "POM",
            "proc": "CNC 精密铣削 POM/PEEK + 枢轴镶金属衬套（重识转动惯量I_yy）",
            "thread": "免攻丝（防转六角沉孔精密清角）：5×M3 + 1×M4",
            "price": (200, 275, 350),
            "note": "彻底消除枢轴销座磨损间隙",
        },
        "P04B": {
            "cat": "05 CNC 工程塑料/专用组件 (POM/PEEK/压头)",
            "rho": "POM",
            "proc": "CNC 精密铣削 POM/PEEK + 枢轴镶金属衬套 + 主孔精镗（重算惯量与夹紧力）",
            "thread": "免攻丝（防转六角沉孔精密清角）：1×M3",
            "price": (160, 220, 280),
            "note": "搭配CNC POM/PEEK衬套实现长期高重复性夹持",
        },
        "P08": {
            "cat": "05 CNC 工程塑料/专用组件 (POM/PEEK/压头)",
            "rho": "AL6061",
            "proc": "改制标定弹簧压头组件（CNC金属压块/底座 + 定量压簧 + 逐组力矩检测）",
            "thread": "光孔/导柱配合",
            "price": (50, 70, 90),
            "note": "24 h保压复测跳动≤0.10 mm，彻底消除塑料蠕变松动",
        },
        "P04C": {
            "cat": "05 CNC 工程塑料/专用组件 (POM/PEEK/压头)",
            "rho": "POM",
            "proc": "CNC POM 或 PEEK 精密车铣开槽（需按新模量重算槽根与夹持力）",
            "thread": "无螺孔（四瓣开槽全通尾端）",
            "price": (80, 115, 150),
            "note": "解决树脂反复夹放开裂与老化问题，须重核夹持刚度",
        },
        "P04D": {
            "cat": "05 CNC 工程塑料/专用组件 (POM/PEEK/压头)",
            "rho": "POM",
            "proc": "CNC POM 或 PEEK 精密车铣开槽（重算槽根与夹持力）",
            "thread": "无螺孔",
            "price": (80, 115, 150),
            "note": "长期高频Ø7圆柱粉笔耐久夹持",
        },
        "P04E": {
            "cat": "05 CNC 工程塑料/专用组件 (POM/PEEK/压头)",
            "rho": "POM",
            "proc": "CNC POM 或 PEEK 精密车铣开槽（重算槽根与夹持力）",
            "thread": "无螺孔",
            "price": (80, 115, 150),
            "note": "长期高频Ø10圆柱粉笔耐久夹持",
        },
        "S02": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "附材质证/控轧向精密慢走丝 SUS301-EH + 根部去应力抛光 + 单片刚度标定",
            "thread": "免攻丝（光孔）：4×Ø3.25",
            "price": (80, 110, 140),
            "note": "按实测刚度精准修宽并出厂附标定曲线",
        },
        "S04": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "附材质证/控轧向叠片慢走丝 + 边缘显微质检 + 逐组正反向刚度标定",
            "thread": "免攻丝（光孔）：4×Ø3.25",
            "price": (90, 125, 160),
            "note": "控制X刚度在±2%–5%精密带内",
        },
        "S06": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "同炉同轧向四片配对慢走丝 + 根部抛光 + 逐组力矩回差标定",
            "thread": "免攻丝（光孔）：2×Ø3.25",
            "price": (50, 70, 90),
            "note": "消除交叉片簧安装预应力与回差",
        },
        "S01": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "附材质证精密慢走丝 SUS301-EH + 逐组刚度标定（路线A对照）",
            "thread": "免攻丝（光孔）：4×Ø3.25",
            "price": (90, 125, 160),
            "note": "全量标定配置可选",
        },
        "S03": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "附材质证精密慢走丝 SUS301-EH + 逐组力矩标定（路线A对照）",
            "thread": "免攻丝（光孔）：2×Ø3.25",
            "price": (55, 75, 100),
            "note": "全量标定配置可选",
        },
        "S05": {
            "cat": "06 薄片弹性件 (SUS301-EH 蚀刻/慢走丝)",
            "rho": "SUS301",
            "proc": "附材质证精密慢走丝 SUS301-EH + 逐组刚度标定（软Y备用）",
            "thread": "免攻丝（光孔）：4×Ø3.25",
            "price": (80, 110, 140),
            "note": "软Y精密对照配置可选",
        },
        "H01": {
            "cat": "07 金属平板件 (6061-T6/304SS 精切)",
            "rho": "AL6061",
            "proc": "CNC 精铣 6061-T6 2.0 mm + 夹持面精磨/微倒圆角防应力集中 + 硬质阳极",
            "thread": "免攻丝（光孔）：2×Ø3.25",
            "price": (22, 30, 40),
            "note": "消除薄片簧根部疲劳应力集中",
        },
        "H02": {
            "cat": "07 金属平板件 (6061-T6/304SS 精切)",
            "rho": "AL6061",
            "proc": "CNC 精铣/慢走丝 6061-T6 2.0 mm + 接触面精磨 + 边棱微倒角 + 阳极",
            "thread": "免攻丝（光孔）：1×Ø3.25",
            "price": (18, 26, 35),
            "note": "防割伤0.15 mm θ交叉片簧",
        },
        "H03": {
            "cat": "07 金属平板件 (6061-T6/304SS 精切)",
            "rho": "SS304",
            "proc": "精密线切割 304SS + 双面平磨至1.98±0.01 mm + 端面导角防刮MJF槽",
            "thread": "无螺孔（U型快插槽 + 挂孔）",
            "price": (35, 45, 60),
            "note": "保证千次插拔锁止间隙一致性",
        },
    },
}

STD_BUDGET_ROWS = [
    ("STD-01", "2020欧标铝型材与角码(含M5×16)", "三档共用｜型材600×2,390×2,220×1,180×4; 角码×12; 船型螺母×34", "1批", 80, 110, 140, "含L型角码与M5×10(×30)+M5×16(×4)锁P00"),
    ("STD-02", "直线光轴滑台+GT2同步带驱动", "三档共用｜Ø10×520×2, 42步进电机+同步带", "1套", 180, 260, 350, "有效匀速行程≥300 mm，支持0.005~0.60 m/s"),
    ("STD-03", "RUNJIA LZ40 Z向手动微调台", "三档共用｜40×40×36~46 mm (10 mm行程)", "1台", 130, 175, 220, "倒装(底3-Ø3.5朝上接P09，顶9-M3深6朝下32×32接P10A/B)"),
    ("STD-04", "10 N平行梁测力传感器 + ADS1256采集", "三档共用(档位1)｜80×12.7×12.7 mm, ≥200-1000 S/s", "1套", 120, 190, 260, "禁用80SPS HX711测动态；档位2改用P10B旁路+48kHz录音+960fps"),
    ("STD-05", "M3内六角圆柱头螺钉与螺母(DIN912)", "三档共用｜304SS: M3×10/12/30/35 + 六角螺母×60", "1盒", 22, 32, 45, "M3×35用于P04A +Y凸台锁角"),
    ("STD-06", "M4内六角圆柱头螺钉与螺母(DIN912)", "三档共用｜304SS: M4×14/18/25 + 六角螺母×16", "1盒", 18, 26, 35, "M4×14锁P10A，M4×25锁LoadCell/P10B"),
    ("STD-07", "Ø4×6 mm 圆柱定位销(GB/T119)", "三档共用｜304SS Ø4.0×6.0 mm (2用2备)", "4颗", 10, 12, 15, "装于P04A/P04B左右枢轴孔（总座深6.10 mm）"),
    ("STD-08", "低档PETG热熔铜螺母及加长螺栓增补包", "仅低档必配｜M3×6×OD4.2/4.5滚花铜螺母×20 + M3×16×8 + M4×30/32×4 + 窄平垫", "1批", 20, 30, 45, "供P00/P01热熔8处M3，及P09(M3×16)/P10B(M4×30)免攻丝改通孔配普通螺母"),
]

TAPPING_AUDIT_ROWS = [
    ("P00 (底面)", "4×M3 盲孔", "25×25 mm 方阵居中分布于 48×48 平底大面（距48边各 11.50 mm）；STEP (±12.50, ±12.50), Z=[6.00, 16.00] 深 10.0", "Ø2.50 × 深 10.0", "10.24 mm", "❌ 不可（背面撞2020横梁，距梁边仅2.5 mm，干涉5.69 mm³）", "✅ 扩 Ø4.0–4.2×深8.0 装 M3×6×OD4.2/4.5 铜螺母，沿用 M3×12", "CNC 直接 M3×0.5 攻丝深 10 mm"),
    ("P01 (Y片簧端)", "4×M3 盲孔(上2+下2)", "位于左侧 Y 浅槽内：距主体左端面 5.00 mm、Y向居中孔距 16.00 mm；STEP (31.50, -6.00)/(31.50, +10.00), Z=[21.50,30.20] & [4.80,13.50]", "Ø2.50 × 深 8.70", "3.74 mm (窗壁 9.20 mm)", "⚠️ 勉强（钻穿进7 mm中窗可放普通M3螺母但无防转槽，需换M3×14）", "✅ 扩 Ø4.0–4.2×深7.5 装 M3×6×OD4.2/4.5 铜螺母，勿钻穿窗壁，沿用 M3×10", "CNC 直接 M3×0.5 攻丝深 8.7 mm"),
    ("P09 (下法兰)", "4×M3 通孔", "位于 40×40×7.0 下法兰四角：32×32 mm 方阵，距四外边各 4.00 mm；STEP (±16.00, ±16.00), Z=[0.00, 7.00]", "Ø2.50 × 通 7.00", "2.74 mm", "✅ 强烈推荐（上方为敞口十字柱四角，零干涉，边距4.0>螺母外半径3.18）", "⚠️ 风险偏高（OD5.0剩壁仅1.5 mm易裂；限OD4.2剩壁~1.9 mm）", "CNC 直接 M3×0.5 攻丝通孔（低档改Ø3.3–3.4光孔+普通螺母+M3×16）"),
    ("P10B (左脚)", "2×M4 通孔", "位于左脚 22×20×10.0（Y居中），孔距 15.00 mm；左孔距左外端面仅 3.50 mm；STEP (-37.00, 0.00)/(-22.00, 0.00), Z=[0.00, 10.00]", "Ø3.30 × 通 10.00", "1.85 mm (左端壁 3.50)", "✅ 强烈推荐（上方双肋内距10.40>M4螺母外径8.08，零干涉）", "⛔ 现图严禁！（左孔装M4铜螺母后左壁仅剩0.50–0.85 mm必爆壁；除非改模加长左脚≥3 mm）", "CNC 直接 M4×0.7 攻丝通孔（低档改Ø4.3光孔+普通螺母+M4×30/32）"),
    ("P02/P03/P04A/P04B", "22×M3 + 3×M4 沉孔", "STEP 已全部自带防转六角螺母沉孔（P02:8M3+1M4；P03:8M3+1M4；P04A:5M3+1M4；P04B:1M3）", "Ø3.25 / Ø4.30 光孔 + 六角沉孔", "≥1.80–2.20 mm (DFM-01~06)", "✅ 方案原配即免攻丝，直接塞入标准六角螺母", "❌ 不需要（切勿误加铜螺母）", "全档位统一免攻丝，直接配标准六角螺母"),
]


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


def build_volume_lookup(model_data: dict[str, Any], dfm_data: dict[str, Any]) -> dict[str, float]:
    vols: dict[str, float] = {}
    for full_name, info in model_data["parts_metrics"].items():
        code = full_name.split("_", 1)[0]
        vols[code] = float(info["volume_mm3"])
    for item in dfm_data["laser_etch_dxf_checks"]:
        code = item["dxf"].split("_", 1)[0]
        vols[code] = float(item["vol_step_mm3"])
    return vols


def estimate_row_height(texts: list[str], col_widths: list[float], min_h: float = 24.0) -> float:
    max_lines = 1
    for txt, width in zip(texts, col_widths):
        if not txt:
            continue
        eff_chars = sum(1.85 if ord(ch) > 127 else 1.0 for ch in str(txt))
        lines_explicit = str(txt).count("\n") + 1
        usable_w = max(width - 2.5, 6.0)
        lines_wrapped = math.ceil(eff_chars / usable_w)
        max_lines = max(max_lines, lines_explicit, lines_wrapped)
    return max(min_h, max_lines * 15.5 + 8.0)


def thin_border(color: str = "C5D1DD") -> Border:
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


def setup_print(ws: openpyxl.worksheet.worksheet.Worksheet) -> None:
    ws.views.sheetView[0].showGridLines = True
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0


def build_tier_sheet(
    wb: openpyxl.Workbook,
    sheet_name: str,
    title_text: str,
    subtitle_text: str,
    tier_key: str,
    tier_tips: list[str],
    bom_by_code: dict[str, dict[str, str]],
    vols_by_code: dict[str, float],
    styles: dict[str, Any],
) -> None:
    ws = wb.create_sheet(title=sheet_name)
    setup_print(ws)

    col_widths = [29, 8, 20, 17, 11, 11, 34, 38, 12, 12, 12, 14, 14, 13, 38]
    for idx, w in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = w

    ws.merge_cells("A1:O1")
    ws["A1"] = title_text
    style_range(ws, 1, 1, 15, 1, font=styles["f_title"], fill=styles["fill_title"],
                alignment=Alignment(horizontal="left", vertical="center", indent=1))
    ws.row_dimensions[1].height = 30

    ws.merge_cells("A2:O2")
    ws["A2"] = subtitle_text
    style_range(ws, 1, 2, 15, 2, font=styles["f_sub"], fill=styles["fill_sub"], border=styles["border_std"],
                alignment=Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1))
    ws.row_dimensions[2].height = 32

    headers = [
        "工艺大类",
        "代号",
        "零件名称",
        "采购属性",
        "路线B必选数",
        "全量数(含A)",
        "材料与加工工艺",
        "攻丝 / 螺母连接方案",
        "单价低估(¥)",
        "单价中值(¥)",
        "单价高估(¥)",
        "路线B中值小计(¥)",
        "全量中值小计(¥)",
        "单件估算质量(g)",
        "该档验收要点、风险与发厂文件",
    ]
    for c_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=3, column=c_idx, value=h)
        cell.font = styles["f_hdr"]
        cell.fill = styles["fill_hdr"]
        cell.border = styles["border_hdr"]
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[3].height = 30

    tier_specs = TIER_PARTS[tier_key]
    start_row = 4
    for offset, code in enumerate(PART_ORDER):
        r = start_row + offset
        bom = bom_by_code[code]
        base = PART_BASE[code]
        ts = tier_specs[code]
        cat = ts["cat"]
        row_fill = PatternFill("solid", fgColor=CATEGORY_FILLS[cat])

        total_qty = int(bom["数量"].strip())
        route_b_qty = total_qty if base["route_b_req"] else 0
        low_p, mid_p, high_p = ts["price"]
        mass_g = round(vols_by_code[code] * RHO_BY_MAT[ts["rho"]], 2)
        file_ref = bom["发厂文件路径"].strip()
        note_full = f"{ts['note']}｜图纸：{file_ref}"

        vals = [
            cat,
            code,
            base["name"],
            base["attr"],
            route_b_qty,
            total_qty,
            ts["proc"],
            ts["thread"],
            low_p,
            mid_p,
            high_p,
            f"=E{r}*J{r}",
            f"=F{r}*J{r}",
            mass_g,
            note_full,
        ]
        for c_idx, val in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=c_idx, value=val)
            cell.fill = row_fill
            cell.border = styles["border_std"]
            if c_idx == 2:
                cell.font = styles["f_code"]
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif c_idx in (5, 6):
                cell.font = styles["f_body"]
                cell.number_format = "0"
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif c_idx in (9, 10, 11, 12, 13):
                cell.font = styles["f_body"]
                cell.number_format = "¥#,##0"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif c_idx == 14:
                cell.font = styles["f_body"]
                cell.number_format = "0.00"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif c_idx == 4:
                cell.font = styles["f_body"]
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            else:
                cell.font = styles["f_body"]
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

        ws.row_dimensions[r].height = estimate_row_height([str(v) for v in vals], col_widths, min_h=28.0)

    # Row 26: Route B mandatory subtotal
    r_rb = 26
    ws.cell(row=r_rb, column=1, value="合计｜路线 B 首件必选（暂缓 S01/S03/S05）")
    c = ws.cell(row=r_rb, column=2, value='=COUNTIF(E4:E25,">0")')
    c.number_format = '0" 种"'
    ws.cell(row=r_rb, column=3, value="路线 B 定制加工小计")
    ws.cell(row=r_rb, column=4, value="首件必选")
    c = ws.cell(row=r_rb, column=5, value="=SUM(E4:E25)")
    c.number_format = '0" 件"'
    ws.cell(row=r_rb, column=6, value="—")
    ws.cell(row=r_rb, column=7, value="按各零件单价区间×路线B件数动态合计")
    ws.cell(row=r_rb, column=8, value="修改 I/J/K 单价自动重算")
    for c_idx, col_let in [(9, "I"), (10, "J"), (11, "K")]:
        sc = ws.cell(row=r_rb, column=c_idx, value=f"=SUMPRODUCT(E4:E25,{col_let}4:{col_let}25)")
        sc.number_format = "¥#,##0"
    sc = ws.cell(row=r_rb, column=12, value="=SUM(L4:L25)")
    sc.number_format = "¥#,##0"
    ws.cell(row=r_rb, column=13, value="—")
    mc = ws.cell(row=r_rb, column=14, value="=SUMPRODUCT(E4:E25,N4:N25)")
    mc.number_format = '0.0" g"'
    ws.cell(row=r_rb, column=15, value="不含外购标准件（见总览及标准件表）")
    style_range(ws, 1, r_rb, 15, r_rb, font=styles["f_sum"], fill=styles["fill_sum"], border=styles["border_hdr"],
                alignment=Alignment(horizontal="center", vertical="center", wrap_text=True))
    ws.cell(row=r_rb, column=1).alignment = Alignment(horizontal="left", vertical="center")
    for c_idx in (9, 10, 11, 12, 14):
        ws.cell(row=r_rb, column=c_idx).alignment = Alignment(horizontal="right", vertical="center")
    ws.row_dimensions[r_rb].height = 28

    # Row 27: Optional delta subtotal (S01/S03/S05)
    r_opt = 27
    ws.cell(row=r_opt, column=1, value="增补｜可选对照件（路线 A S01/S03 + 软 Y S05）")
    c = ws.cell(row=r_opt, column=2, value="=COUNTIF(E4:E25,0)")
    c.number_format = '0" 种"'
    ws.cell(row=r_opt, column=3, value="可选对照增量")
    ws.cell(row=r_opt, column=4, value="首件可暂缓")
    ws.cell(row=r_opt, column=5, value="—")
    c = ws.cell(row=r_opt, column=6, value="=SUM(F4:F25)-SUM(E4:E25)")
    c.number_format = '0" 件"'
    ws.cell(row=r_opt, column=7, value="如需同步对比路线 A 或软 Y 时增补")
    ws.cell(row=r_opt, column=8, value="—")
    for c_idx, col_let in [(9, "I"), (10, "J"), (11, "K")]:
        sc = ws.cell(row=r_opt, column=c_idx, value=f"=SUMPRODUCT(F4:F25-E4:E25,{col_let}4:{col_let}25)")
        sc.number_format = "¥#,##0"
    ws.cell(row=r_opt, column=12, value="—")
    sc = ws.cell(row=r_opt, column=13, value="=M28-L26")
    sc.number_format = "¥#,##0"
    mc = ws.cell(row=r_opt, column=14, value="=SUMPRODUCT(F4:F25-E4:E25,N4:N25)")
    mc.number_format = '0.0" g"'
    ws.cell(row=r_opt, column=15, value="对应第 20–22 行 S01/S03/S05")
    style_range(ws, 1, r_opt, 15, r_opt, font=styles["f_body"], fill=styles["fill_sub"], border=styles["border_std"],
                alignment=Alignment(horizontal="center", vertical="center", wrap_text=True))
    ws.cell(row=r_opt, column=1).alignment = Alignment(horizontal="left", vertical="center")
    for c_idx in (9, 10, 11, 13, 14):
        ws.cell(row=r_opt, column=c_idx).alignment = Alignment(horizontal="right", vertical="center")
    ws.row_dimensions[r_opt].height = 26

    # Row 28: Grand total (All 22 kinds, 56 pieces)
    r_all = 28
    ws.cell(row=r_all, column=1, value="合计｜全量定制加工件（含路线 A 对照）")
    c = ws.cell(row=r_all, column=2, value="=COUNTA(B4:B25)")
    c.number_format = '0" 种"'
    ws.cell(row=r_all, column=3, value="全量定制加工总计")
    ws.cell(row=r_all, column=4, value="路线B+路线A")
    ws.cell(row=r_all, column=5, value="—")
    c = ws.cell(row=r_all, column=6, value="=SUM(F4:F25)")
    c.number_format = '0" 件"'
    ws.cell(row=r_all, column=7, value="全部 22 种定制件总价区间")
    ws.cell(row=r_all, column=8, value="不含STD标准件与P05–P07隔离件")
    for c_idx, col_let in [(9, "I"), (10, "J"), (11, "K")]:
        sc = ws.cell(row=r_all, column=c_idx, value=f"=SUMPRODUCT(F4:F25,{col_let}4:{col_let}25)")
        sc.number_format = "¥#,##0"
    ws.cell(row=r_all, column=12, value="—")
    sc = ws.cell(row=r_all, column=13, value="=SUM(M4:M25)")
    sc.number_format = "¥#,##0"
    mc = ws.cell(row=r_all, column=14, value="=SUMPRODUCT(F4:F25,N4:N25)")
    mc.number_format = '0.0" g"'
    ws.cell(row=r_all, column=15, value="实重仅反映材料密度理论值(PETG按100%实心上限)")
    style_range(ws, 1, r_all, 15, r_all, font=styles["f_sum"], fill=styles["fill_sum"], border=styles["border_hdr"],
                alignment=Alignment(horizontal="center", vertical="center", wrap_text=True))
    ws.cell(row=r_all, column=1).alignment = Alignment(horizontal="left", vertical="center")
    for c_idx in (9, 10, 11, 13, 14):
        ws.cell(row=r_all, column=c_idx).alignment = Alignment(horizontal="right", vertical="center")
    ws.row_dimensions[r_all].height = 28

    # Rows 30..33: Tier-specific notes
    for idx, tip in enumerate(tier_tips):
        rr = 30 + idx
        ws.merge_cells(start_row=rr, start_column=1, end_row=rr, end_column=15)
        ws.cell(row=rr, column=1, value=tip)
        style_range(ws, 1, rr, 15, rr, font=styles["f_warn"] if idx == 0 else styles["f_body"],
                    fill=styles["fill_warn"] if idx == 0 else styles["fill_sub"], border=styles["border_std"],
                    alignment=Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1))
        ws.row_dimensions[rr].height = 26

    ws.freeze_panes = "A4"
    ws.auto_filter.ref = "A3:O25"


def build_std_and_audit_sheet(
    wb: openpyxl.Workbook,
    bom_rows: list[dict[str, str]],
    spring_rows: list[dict[str, str]],
    styles: dict[str, Any],
) -> None:
    ws = wb.create_sheet(title=SHEET_STD)
    setup_print(ws)

    col_widths = [18, 28, 36, 12, 13, 13, 13, 52]
    for idx, w in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = w

    ws.merge_cells("A1:H1")
    ws["A1"] = "外购标准件预算、14处攻丝孔B-Rep自检结论、发厂必核风险与COMSOL片簧核对"
    style_range(ws, 1, 1, 8, 1, font=styles["f_title"], fill=styles["fill_title"],
                alignment=Alignment(horizontal="left", vertical="center", indent=1))
    ws.row_dimensions[1].height = 30

    def add_banner(row_idx: int, text: str) -> int:
        ws.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=8)
        ws.cell(row=row_idx, column=1, value=text)
        style_range(ws, 1, row_idx, 8, row_idx, font=styles["f_sec"], fill=styles["fill_sec"], border=styles["border_std"],
                    alignment=Alignment(horizontal="left", vertical="center", indent=1))
        ws.row_dimensions[row_idx].height = 24
        return row_idx + 1

    def add_headers(row_idx: int, headers: list[str]) -> int:
        for c_idx, h in enumerate(headers, start=1):
            cell = ws.cell(row=row_idx, column=c_idx, value=h)
            cell.font = styles["f_hdr"]
            cell.fill = styles["fill_hdr"]
            cell.border = styles["border_hdr"]
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[row_idx].height = 26
        return row_idx + 1

    # Section 1: Standard parts budget (Header row 4, STD-01..07 rows 5..11, STD-08 row 12, Subtotals rows 13..14)
    cur_r = add_banner(3, "一、外购标准件与低档辅材预算（人民币 ¥ 参考估算，修改 E/F/G 列自动联动总览表）")
    cur_r = add_headers(cur_r, ["代号", "物料名称", "规格与适用档位", "数量", "低估(¥)", "中值(¥)", "高估(¥)", "工程说明与接口备注"])
    assert cur_r == 5

    for idx, row_vals in enumerate(STD_BUDGET_ROWS):
        r = cur_r + idx
        bg = "FFF4E5" if row_vals[0] == "STD-08" else ("FFFFFF" if idx % 2 == 0 else "F7FAFC")
        rfill = PatternFill("solid", fgColor=bg)
        for c_idx, val in enumerate(row_vals, start=1):
            cell = ws.cell(row=r, column=c_idx, value=val)
            cell.fill = rfill
            cell.border = styles["border_std"]
            if c_idx == 1:
                cell.font = styles["f_code"]
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif c_idx == 4:
                cell.font = styles["f_body"]
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif c_idx in (5, 6, 7):
                cell.font = styles["f_body"]
                cell.number_format = "¥#,##0"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.font = styles["f_body"]
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws.row_dimensions[r].height = estimate_row_height([str(v) for v in row_vals], col_widths, min_h=24.0)

    # Row 13: Shared STD-01..07 subtotal
    r13 = 13
    ws.cell(row=r13, column=1, value="小计(中/高档)")
    ws.cell(row=r13, column=2, value="三档共用标准件小计 (STD-01~07)")
    ws.cell(row=r13, column=3, value="中档与高档直接适用")
    ws.cell(row=r13, column=4, value="7项")
    for c_idx, col_let in [(5, "E"), (6, "F"), (7, "G")]:
        c = ws.cell(row=r13, column=c_idx, value=f"=SUM({col_let}5:{col_let}11)")
        c.number_format = "¥#,##0"
    ws.cell(row=r13, column=8, value="中档/高档总览表外购标准件金额直接引用本行")
    style_range(ws, 1, r13, 8, r13, font=styles["f_sum"], fill=styles["fill_sum"], border=styles["border_hdr"],
                alignment=Alignment(horizontal="center", vertical="center", wrap_text=True))
    ws.cell(row=r13, column=2).alignment = Alignment(horizontal="left", vertical="center")
    ws.cell(row=r13, column=8).alignment = Alignment(horizontal="left", vertical="center")
    for c_idx in (5, 6, 7):
        ws.cell(row=r13, column=c_idx).alignment = Alignment(horizontal="right", vertical="center")
    ws.row_dimensions[r13].height = 26

    # Row 14: Low-tier STD-01..08 total
    r14 = 14
    ws.cell(row=r14, column=1, value="合计(低档专用)")
    ws.cell(row=r14, column=2, value="低档标准件+热熔/加长件合计 (STD-01~08)")
    ws.cell(row=r14, column=3, value="低档 PETG+PA12 试制专用")
    ws.cell(row=r14, column=4, value="8项")
    for c_idx, col_let in [(5, "E"), (6, "F"), (7, "G")]:
        c = ws.cell(row=r14, column=c_idx, value=f"={col_let}13+{col_let}12")
        c.number_format = "¥#,##0"
    ws.cell(row=r14, column=8, value="低档总览表外购标准件金额直接引用本行")
    style_range(ws, 1, r14, 8, r14, font=styles["f_sum"], fill=styles["fill_warn"], border=styles["border_hdr"],
                alignment=Alignment(horizontal="center", vertical="center", wrap_text=True))
    ws.cell(row=r14, column=2).alignment = Alignment(horizontal="left", vertical="center")
    ws.cell(row=r14, column=8).alignment = Alignment(horizontal="left", vertical="center")
    for c_idx in (5, 6, 7):
        ws.cell(row=r14, column=c_idx).alignment = Alignment(horizontal="right", vertical="center")
    ws.row_dimensions[r14].height = 26

    # Section 2: Isolated backup parts P05/P06/P07
    cur_r = 16
    cur_r = add_banner(cur_r, "二、防重购隔离备选件（optional_3d_backup/，默认不下发、勿重复下单）")
    cur_r = add_headers(cur_r, ["代号", "文件名", "状态与互斥组", "数量", "材料参考", "外形尺寸", "单重参考", "工程说明与接口备注"])
    backup_rows = [r for r in bom_rows if r["代号"].strip() not in PART_BASE and not r["代号"].strip().startswith("STD")]
    for idx, row in enumerate(backup_rows):
        vals = [
            row["代号"].strip(),
            row["文件名/物料名称"].strip(),
            row["采购状态与互斥组"].strip(),
            row["数量"].strip(),
            row["推荐材料"].strip(),
            row["外形尺寸"].strip(),
            "—",
            row["工程说明与接口备注"].strip(),
        ]
        rfill = PatternFill("solid", fgColor="FFF4E5" if idx % 2 == 0 else "FFF9F0")
        for c_idx, val in enumerate(vals, start=1):
            cell = ws.cell(row=cur_r, column=c_idx, value=val)
            cell.fill = rfill
            cell.border = styles["border_std"]
            cell.font = styles["f_code"] if c_idx == 1 else (styles["f_warn"] if c_idx == 3 else styles["f_body"])
            cell.alignment = Alignment(horizontal="center" if c_idx in (1, 4) else "left", vertical="center", wrap_text=True)
        ws.row_dimensions[cur_r].height = estimate_row_height([str(v) for v in vals], col_widths, min_h=24.0)
        cur_r += 1

    # Section 3: 14 Tapped holes B-Rep audit
    cur_r += 1
    cur_r = add_banner(cur_r, "三、P00 / P01 / P09 / P10B 全部 14 处原攻丝孔 B-Rep 实测与 PETG/CNC 处理方案自检")
    cur_r = add_headers(cur_r, ["零件(位置)", "原攻丝孔数", "基准位置与现行 STEP 坐标 (mm)", "现行底孔", "实测最小侧壁", "能否改通孔+普通螺母(免攻丝)", "低档 PETG 推荐连接方案", "中/高档 CNC 方案"])
    for idx, row_vals in enumerate(TAPPING_AUDIT_ROWS):
        rfill = PatternFill("solid", fgColor="FFFFFF" if idx % 2 == 0 else "F7FAFC")
        for c_idx, val in enumerate(row_vals, start=1):
            cell = ws.cell(row=cur_r, column=c_idx, value=val)
            cell.fill = rfill
            cell.border = styles["border_std"]
            cell.font = styles["f_code"] if c_idx == 1 else styles["f_body"]
            cell.alignment = Alignment(horizontal="center" if c_idx in (1, 2, 4, 5) else "left", vertical="center", wrap_text=True)
        ws.row_dimensions[cur_r].height = estimate_row_height([str(v) for v in row_vals], col_widths, min_h=28.0)
        cur_r += 1

    # Section 4: 6 Must-check risks
    cur_r += 1
    cur_r = add_banner(cur_r, "四、发厂与打印前必核的 6 项结构、配合与共振风险")
    cur_r = add_headers(cur_r, ["风险编号", "涉事零件", "风险等级", "适用档位", "量化发现与工程机理", "低档应对措施", "中/高档应对措施", "依据文档"])
    risk_8col = [
        ("RISK-01", "P01/P10A/P10B", "发厂必核", "全档位", "LZ40已改32×32倒装；但10 N梁仍为15 mm占位件，左端首个M4轴线落于占位梁左边缘", "按实购10 N传感器校正2×M4孔距与边距后再打印", "按实购10 N传感器校正2×M4孔距后再CNC加工", "v4r2_传感器固定放大_2026-12-16.png"),
        ("RISK-02", "P08", "装配必控", "全档位", "压舌底高5.52 mm相对6.00 mm黑板过盈0.48 mm，强拧贴底角点应力414→842 MPa", "严禁硬拧贴底；按实测板厚配~0.48 mm硬垫+软垫限位，24 h测跳动≤0.10 mm", "中档配垫/改独立弹簧；高档用标定弹簧压头+力矩检测", "FEA_v4r2_2026-12-16/结果说明.md"),
        ("RISK-03", "P04B/P04C~E", "配合裂纹", "全档位", "中档MJF+SLA极限间隙-0.01~+0.41 mm；低档全PA12 SLS扩至-0.10~+0.50 mm且表面粗糙", "彻底清粉，细砂纸/铰刀手工选配并做拔出扭滑裂纹试验", "中档精镗P04B控隙0.05–0.10 mm；高档改CNC POM/PEEK", "FEA_v4r2_2026-12-16/结果说明.md"),
        ("RISK-04", "S02/S04/S06", "刚度过载", "全档位", "COMSOL偏硬：S04 +5.89%、S02 +5.13%、S06 +2.46%；S02满行程反力13.01 N > 10 N量程", "五点测厚配对、五级标定；Y满行程标定勿直连10 N传感器", "仍偏硬仅缩放工作宽(候选17.28/14.93/3.66 mm)；高档带材证标定", "FEA_v4r2_2026-12-16/springs.csv"),
        ("RISK-05", "P00/01/09/10B/02", "低档边界", "仅低档", "PETG(2.1 GPa)使P10B旁路共振从1401 Hz降至~273 Hz(含P09串联~155 Hz)；FDM打P02难清支撑", "仅跑低速路线B(62–66 Hz)禁高频A；强烈建议花+¥33把P02调回PA12", "中/高档Z链全用6061/7075-T6铝合金(1401 Hz)，无此问题", "FreeCAD B-Rep与梁刚度核算"),
        ("RISK-06", "P10A/P01", "低档防呆", "仅低档", "P10A左M4沉头距2.5 mm让位槽仅0.40 mm(SLS怕压塌)；P01左窗外缘有0.50 mm非承力薄皮", "P10A锁M4×14必垫M4窄平垫轻力拧；P01打印前/后修除0.5 mm薄皮", "CNC铝合金无薄皮断裂或沉头压塌风险", "FreeCAD B-Rep壁厚扫描"),
    ]
    for idx, row_vals in enumerate(risk_8col):
        rfill = PatternFill("solid", fgColor="FFFFFF" if idx % 2 == 0 else "F7FAFC")
        for c_idx, val in enumerate(row_vals, start=1):
            cell = ws.cell(row=cur_r, column=c_idx, value=val)
            cell.fill = styles["fill_warn"] if c_idx == 3 else rfill
            cell.border = styles["border_std"]
            cell.font = styles["f_warn"] if c_idx == 3 else (styles["f_code"] if c_idx == 1 else styles["f_body"])
            cell.alignment = Alignment(horizontal="center" if c_idx in (1, 3, 4) else "left", vertical="center", wrap_text=True)
        ws.row_dimensions[cur_r].height = estimate_row_height([str(v) for v in row_vals], col_widths, min_h=28.0)
        cur_r += 1

    # Section 5: 6 Spring groups COMSOL stiffness check
    cur_r += 1
    cur_r = add_banner(cur_r, "五、6 组片簧 COMSOL 刚度复核与宽度修正候选（源自 springs.csv）")
    cur_r = add_headers(cur_r, ["片簧代号", "目标刚度", "COMSOL 组合刚度", "偏差", "±0.005 mm 厚度范围", "行程单片峰值应力", "首轮宽度调整候选 (若实测偏硬)", "备注"])
    width_candidates = {
        "S04": "17.28 mm（原 18.30 mm，仅改宽不改厚）",
        "S02": "14.93 mm（原 15.70 mm，仅改宽不改厚）",
        "S06": "3.66 mm（原 3.75 mm，仅改宽不改厚）",
        "S01": "路线 A 对照，按实测 K目标/K实测 缩放",
        "S03": "路线 A 对照，按实测 K目标/K实测 缩放",
        "S05": "路线 B 软 Y 备用，按实测 K目标/K实测 缩放",
    }
    spring_notes = {
        "S04": "路线 B 首件必选 X 片簧",
        "S02": "路线 B 复用 + 路线 A Y 片簧",
        "S06": "路线 B 首件必选 θ 片簧（在 ±5% 带内）",
        "S01": "路线 A 对照，首件可暂缓",
        "S03": "路线 A 对照，≤0.20 mm 禁用普通激光",
        "S05": "路线 B 软 Y 备用，重力静沉 1.02 mm",
    }
    for idx, sr in enumerate(spring_rows):
        sid = sr["id"].strip()
        unit = sr["unit"].strip()
        vals = [
            sid,
            f"{sr['target'].strip()} {unit}",
            f"{float(sr['K']):.4g} {unit}",
            f"+{float(sr['error_pct']):.2f}%",
            f"{float(sr['t_min_K']):.4g}–{float(sr['t_max_K']):.4g} {unit}",
            f"{float(sr['peak_MPa']):.1f} MPa (vs 1150)",
            width_candidates.get(sid, "—"),
            spring_notes.get(sid, "—"),
        ]
        rfill = PatternFill("solid", fgColor="FFFFFF" if idx % 2 == 0 else "F7FAFC")
        for c_idx, val in enumerate(vals, start=1):
            cell = ws.cell(row=cur_r, column=c_idx, value=val)
            cell.fill = rfill
            cell.border = styles["border_std"]
            cell.font = styles["f_code"] if c_idx == 1 else styles["f_body"]
            cell.alignment = Alignment(horizontal="center" if c_idx in (1, 4) else "left", vertical="center", wrap_text=True)
        ws.row_dimensions[cur_r].height = estimate_row_height([str(v) for v in vals], col_widths, min_h=24.0)
        cur_r += 1

    ws.freeze_panes = "A2"


def build_overview_sheet(
    wb: openpyxl.Workbook,
    bom_by_code: dict[str, dict[str, str]],
    styles: dict[str, Any],
) -> None:
    ws = wb.active
    ws.title = SHEET_OVERVIEW
    setup_print(ws)

    col_widths = [28, 30, 26, 13, 13, 16, 28, 15, 28, 15, 28, 38]
    for idx, w in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = w

    ws.merge_cells("A1:L1")
    ws["A1"] = "chalk-apparatus-v4r2 高中低三档工艺分类、攻丝方案与整机参考成本总览（2026-12-17）"
    style_range(ws, 1, 1, 12, 1, font=styles["f_title"], fill=styles["fill_title"],
                alignment=Alignment(horizontal="left", vertical="center", indent=1))
    ws.row_dimensions[1].height = 30

    ws.merge_cells("A2:L2")
    ws["A2"] = (
        "说明：本工作簿按低档 / 中档 / 高档拆分为 3 个独立同构明细表 + 1 个标准件与攻丝自检表。"
        "路线 B 首件必选定制件 19 种 48 件（暂缓 S01/S03/S05）；全量含路线 A 对照 22 种 56 件。"
        "表中金额为国内小批打样市场参考估算（人民币 ¥，非厂商正式报价），直接修改各分档表 I/J/K 列或标准件表 E/F/G 列即可自动重算全簿。"
    )
    style_range(ws, 1, 2, 12, 2, font=styles["f_sub"], fill=styles["fill_sub"], border=styles["border_std"],
                alignment=Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1))
    ws.row_dimensions[2].height = 34

    # Table 1: Overall comparison across 3 tiers (Rows 3..7)
    ws.merge_cells("A3:L3")
    ws["A3"] = "一、高中低三档总体工艺路线与整机预算对照（跨表动态链接）"
    style_range(ws, 1, 3, 12, 3, font=styles["f_sec"], fill=styles["fill_sec"], border=styles["border_std"],
                alignment=Alignment(horizontal="left", vertical="center", indent=1))
    ws.row_dimensions[3].height = 24

    t1_headers = [
        "工艺档位",
        "核心材料与工艺路线",
        "攻丝 / 螺母策略",
        "路线B定制低估(¥)",
        "路线B定制中值(¥)",
        "路线B定制高估(¥)",
        "全量定制中值(¥)",
        "外购标准件中值(¥)",
        "路线B整机低估(¥)",
        "路线B整机中值(¥)",
        "路线B整机高估(¥)",
        "适用阶段、共振边界与升级触发条件",
    ]
    for c_idx, h in enumerate(t1_headers, start=1):
        cell = ws.cell(row=4, column=c_idx, value=h)
        cell.font = styles["f_hdr"]
        cell.fill = styles["fill_hdr"]
        cell.border = styles["border_hdr"]
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[4].height = 28

    s_low = f"'{SHEET_LOW}'"
    s_mid = f"'{SHEET_MID}'"
    s_high = f"'{SHEET_HIGH}'"
    s_std = f"'{SHEET_STD}'"

    t1_defs = [
        (
            "低档（PETG+PA12降本试制）",
            "5件PETG(P00/01/02/09/10B) + 8件PA12 SLS + SUS301-EH + 6061/304板切",
            "P00/01热熔M3铜螺母(8孔)；P09/P10B改光孔+普通螺母(加长M3×16/M4×30)；P02~04B自带六角槽免攻丝",
            s_low, "14", "FFF6EC",
            "低成本原理打通与路线B(62–66 Hz)初试；P10B旁路共振降至~273 Hz(串联~155 Hz)禁用高频路线A；强烈建议+¥33将P02单独升PA12",
        ),
        (
            "中档（v4r2五工艺推荐定型）",
            "5件CNC 6061-T6 + 5件HP MJF PA12 + 3件SLA韧性树脂 + SUS301-EH + 板切",
            "P00/01/09 CNC M3攻丝 + P10B CNC M4攻丝；P02~04B自带六角螺母槽；其余光孔",
            s_mid, "13", "EEF4FB",
            "推荐首选方案：全DFM零缺陷 + COMSOL预评估验证，旁路共振1401 Hz远高211 Hz；实测刚度超±5%或P04B间隙不适时精镗/修宽",
        ),
        (
            "高档（精密标定高耐久版）",
            "5件CNC精铣磨6061/7075-T6 + 8件CNC POM/PEEK/弹簧压头 + 材质证慢走丝标定片簧",
            "CNC精密攻丝(通止规全检) + POM/PEEK防转螺母清角槽；P04A/B枢轴镶金属衬套",
            s_high, "13", "F5F1FA",
            "长期高频实验平台定型：反复夹放开裂或保压蠕变超标时采用；更换POM/PEEK与金属压头后须重新测质量/惯量I_yy与夹持刚度",
        ),
    ]
    for idx, (tier_lbl, route_desc, tap_desc, sh, std_row, bg, cond_desc) in enumerate(t1_defs):
        r = 5 + idx
        vals = [
            tier_lbl,
            route_desc,
            tap_desc,
            f"={sh}!I26",
            f"={sh}!J26",
            f"={sh}!K26",
            f"={sh}!J28",
            f"={s_std}!F{std_row}",
            f"=D{r}+{s_std}!E{std_row}",
            f"=E{r}+H{r}",
            f"=F{r}+{s_std}!G{std_row}",
            cond_desc,
        ]
        rfill = PatternFill("solid", fgColor=bg)
        for c_idx, val in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=c_idx, value=val)
            cell.fill = rfill
            cell.border = styles["border_std"]
            if c_idx == 1:
                cell.font = styles["f_code"]
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            elif 4 <= c_idx <= 11:
                cell.font = styles["f_sum"] if c_idx in (5, 10) else styles["f_body"]
                cell.number_format = "¥#,##0"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.font = styles["f_body"]
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws.row_dimensions[r].height = estimate_row_height([str(v) for v in vals], col_widths, min_h=34.0)

    # Table 2: Process-category cost matrix across 3 tiers (Rows 9..18)
    ws.merge_cells("A9:J9")
    ws["A9"] = "二、三档按工艺大类成本拆解矩阵（路线 B 首件 19 种 48 件，中值参考，SUMIF 动态汇总）"
    style_range(ws, 1, 9, 10, 9, font=styles["f_sec"], fill=styles["fill_sec"], border=styles["border_std"],
                alignment=Alignment(horizontal="left", vertical="center", indent=1))
    ws.row_dimensions[9].height = 24

    t2_headers = [
        "工艺大类",
        "低档件数",
        "低档中值(¥)",
        "低档占比",
        "中档件数",
        "中档中值(¥)",
        "中档占比",
        "高档件数",
        "高档中值(¥)",
        "高档占比",
    ]
    for c_idx, h in enumerate(t2_headers, start=1):
        cell = ws.cell(row=10, column=c_idx, value=h)
        cell.font = styles["f_hdr"]
        cell.fill = styles["fill_hdr"]
        cell.border = styles["border_hdr"]
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[10].height = 26

    for idx, cat in enumerate(PROCESS_CATEGORIES):
        r = 11 + idx
        rfill = PatternFill("solid", fgColor=CATEGORY_FILLS[cat])
        vals = [
            cat,
            f"=SUMIF({s_low}!$A$4:$A$25,$A{r},{s_low}!$E$4:$E$25)",
            f"=SUMIF({s_low}!$A$4:$A$25,$A{r},{s_low}!$L$4:$L$25)",
            f"=C{r}/$C$18",
            f"=SUMIF({s_mid}!$A$4:$A$25,$A{r},{s_mid}!$E$4:$E$25)",
            f"=SUMIF({s_mid}!$A$4:$A$25,$A{r},{s_mid}!$L$4:$L$25)",
            f"=F{r}/$F$18",
            f"=SUMIF({s_high}!$A$4:$A$25,$A{r},{s_high}!$E$4:$E$25)",
            f"=SUMIF({s_high}!$A$4:$A$25,$A{r},{s_high}!$L$4:$L$25)",
            f"=I{r}/$I$18",
        ]
        for c_idx, val in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=c_idx, value=val)
            cell.fill = rfill
            cell.border = styles["border_std"]
            cell.font = styles["f_code"] if c_idx == 1 else styles["f_body"]
            if c_idx == 1:
                cell.alignment = Alignment(horizontal="left", vertical="center")
            elif c_idx in (2, 5, 8):
                cell.number_format = "0"
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif c_idx in (3, 6, 9):
                cell.number_format = "¥#,##0"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.number_format = "0.0%"
                cell.alignment = Alignment(horizontal="right", vertical="center")
        ws.row_dimensions[r].height = 24

    r_t2_sum = 18
    t2_sums = [
        "合计（路线 B 首件定制加工）",
        "=SUM(B11:B17)",
        "=SUM(C11:C17)",
        "=SUM(D11:D17)",
        "=SUM(E11:E17)",
        "=SUM(F11:F17)",
        "=SUM(G11:G17)",
        "=SUM(H11:H17)",
        "=SUM(I11:I17)",
        "=SUM(J11:J17)",
    ]
    for c_idx, val in enumerate(t2_sums, start=1):
        cell = ws.cell(row=r_t2_sum, column=c_idx, value=val)
        cell.font = styles["f_sum"]
        cell.fill = styles["fill_sum"]
        cell.border = styles["border_hdr"]
        if c_idx == 1:
            cell.alignment = Alignment(horizontal="left", vertical="center")
        elif c_idx in (2, 5, 8):
            cell.number_format = '0" 件"'
            cell.alignment = Alignment(horizontal="center", vertical="center")
        elif c_idx in (3, 6, 9):
            cell.number_format = "¥#,##0"
            cell.alignment = Alignment(horizontal="right", vertical="center")
        else:
            cell.number_format = "0.0%"
            cell.alignment = Alignment(horizontal="right", vertical="center")
    ws.row_dimensions[r_t2_sum].height = 26

    # Table 3: Side-by-side 22-part quick comparison (Rows 20..44)
    ws.merge_cells("A20:L20")
    ws["A20"] = "三、22 种定制零件三档工艺与路线 B 中值小计横向速查表（跨表实时引用）"
    style_range(ws, 1, 20, 12, 20, font=styles["f_sec"], fill=styles["fill_sec"], border=styles["border_std"],
                alignment=Alignment(horizontal="left", vertical="center", indent=1))
    ws.row_dimensions[20].height = 24

    t3_headers = [
        "代号",
        "零件名称",
        "采购属性",
        "路线B必选数",
        "全量数",
        "外形尺寸 (mm)",
        "低档工艺路线",
        "低档路线B小计(¥)",
        "中档工艺路线",
        "中档路线B小计(¥)",
        "高档工艺路线",
        "高档路线B小计(¥)",
    ]
    for c_idx, h in enumerate(t3_headers, start=1):
        cell = ws.cell(row=21, column=c_idx, value=h)
        cell.font = styles["f_hdr"]
        cell.fill = styles["fill_hdr"]
        cell.border = styles["border_hdr"]
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[21].height = 28

    for offset, code in enumerate(PART_ORDER):
        r = 22 + offset
        src_r = 4 + offset
        dims = bom_by_code[code]["外形尺寸"].replace(" mm", "").strip()
        rfill = PatternFill("solid", fgColor="FFFFFF" if offset % 2 == 0 else "F7FAFC")
        vals = [
            f"={s_mid}!B{src_r}",
            f"={s_mid}!C{src_r}",
            f"={s_mid}!D{src_r}",
            f"={s_mid}!E{src_r}",
            f"={s_mid}!F{src_r}",
            dims,
            f"={s_low}!G{src_r}",
            f"={s_low}!L{src_r}",
            f"={s_mid}!G{src_r}",
            f"={s_mid}!L{src_r}",
            f"={s_high}!G{src_r}",
            f"={s_high}!L{src_r}",
        ]
        for c_idx, val in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=c_idx, value=val)
            cell.fill = rfill
            cell.border = styles["border_std"]
            if c_idx == 1:
                cell.font = styles["f_code"]
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif c_idx in (4, 5):
                cell.font = styles["f_body"]
                cell.number_format = "0"
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif c_idx in (3, 6):
                cell.font = styles["f_body"]
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            elif c_idx in (8, 10, 12):
                cell.font = styles["f_body"]
                cell.number_format = "¥#,##0"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.font = styles["f_body"]
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        display_texts = [
            code,
            PART_BASE[code]["name"],
            PART_BASE[code]["attr"],
            "",
            "",
            dims,
            TIER_PARTS["low"][code]["proc"],
            "",
            TIER_PARTS["mid"][code]["proc"],
            "",
            TIER_PARTS["high"][code]["proc"],
            "",
        ]
        ws.row_dimensions[r].height = estimate_row_height(display_texts, col_widths, min_h=30.0)

    r_t3_sum = 44
    t3_sums = [
        "合计",
        "=COUNTA(A22:A43)",
        "路线 B 首件定制加工总计",
        "=SUM(D22:D43)",
        "=SUM(E22:E43)",
        "—",
        "低档路线B中值合计",
        "=SUM(H22:H43)",
        "中档路线B中值合计",
        "=SUM(J22:J43)",
        "高档路线B中值合计",
        "=SUM(L22:L43)",
    ]
    for c_idx, val in enumerate(t3_sums, start=1):
        cell = ws.cell(row=r_t3_sum, column=c_idx, value=val)
        cell.font = styles["f_sum"]
        cell.fill = styles["fill_sum"]
        cell.border = styles["border_hdr"]
        if c_idx == 2:
            cell.number_format = '0" 种"'
            cell.alignment = Alignment(horizontal="center", vertical="center")
        elif c_idx in (4, 5):
            cell.number_format = '0" 件"'
            cell.alignment = Alignment(horizontal="center", vertical="center")
        elif c_idx in (8, 10, 12):
            cell.number_format = "¥#,##0"
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif c_idx in (1, 3, 6):
            cell.alignment = Alignment(horizontal="center", vertical="center")
        else:
            cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[r_t3_sum].height = 28

    ws.freeze_panes = "A5"


def main() -> None:
    bom_rows, model_data, dfm_data, spring_rows = load_sources()
    vols_by_code = build_volume_lookup(model_data, dfm_data)
    bom_by_code = {row["代号"].strip(): row for row in bom_rows}

    wb = openpyxl.Workbook()
    styles = {
        "f_title": Font(name="Microsoft YaHei", size=14, bold=True, color="FFFFFF"),
        "f_sub": Font(name="Microsoft YaHei", size=9.5, color="1F3851"),
        "f_hdr": Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF"),
        "f_sec": Font(name="Microsoft YaHei", size=11, bold=True, color="16365C"),
        "f_body": Font(name="Microsoft YaHei", size=9.5, color="1E293B"),
        "f_code": Font(name="Microsoft YaHei", size=9.5, bold=True, color="0F2942"),
        "f_sum": Font(name="Microsoft YaHei", size=10, bold=True, color="0F2942"),
        "f_warn": Font(name="Microsoft YaHei", size=9.5, bold=True, color="9A3412"),
        "fill_title": PatternFill("solid", fgColor="16365C"),
        "fill_sub": PatternFill("solid", fgColor="E9F0F7"),
        "fill_hdr": PatternFill("solid", fgColor="244B75"),
        "fill_sum": PatternFill("solid", fgColor="DCE6F1"),
        "fill_sec": PatternFill("solid", fgColor="D9E4F0"),
        "fill_warn": PatternFill("solid", fgColor="FFF4E5"),
        "border_std": thin_border("C5D1DD"),
        "border_hdr": thin_border("1A3656"),
    }

    build_overview_sheet(wb, bom_by_code, styles)

    build_tier_sheet(
        wb,
        SHEET_LOW,
        "低档工艺与成本明细｜PETG(P00/01/02/09/10B) + PA12 SLS(其余3D) + SUS301-EH + 板切",
        "定位：最低预算原理打通与路线 B(62–66 Hz)初试（外购标准件请另加 STD-01~08，含热熔铜螺母/加长螺栓）。价格为国内小批打样市场参考估算，人民币 ¥，修改 I/J/K 列单价自动重算全簿。",
        "low",
        [
            "★ 关键降本提示：学校/实验室自备 FDM 打印机自打 P00/P01/P02/P09/P10B 五件 PETG，可省约 ¥90–140 外发加工费。",
            "★ 强烈建议折中：仅花约 +¥33 将 P02 从 FDM PETG 单独升级至 PA12 SLS（免清理 8×M3+1×M4 内窗支撑与卡槽风险，且减重 7.8 g）。",
            "★ 攻丝方案定案：P00/P01 扩底孔装热熔 M3 铜螺母；P09/P10B 改 Ø3.3/Ø4.3 光孔配普通螺母+加长螺栓(M3×16/M4×30)，严禁 P10B 直接热熔 M4。",
            "★ 适用物理边界：PETG 支架旁路悬吊共振跌至 ~155–273 Hz，可测低速路线 B，不可用于高频路线 A；S04/S06 同为 0.15 mm 建议同版慢走丝节省起步费。",
        ],
        bom_by_code,
        vols_by_code,
        styles,
    )

    build_tier_sheet(
        wb,
        SHEET_MID,
        "中档工艺与成本明细｜v4r2 五工艺推荐定型（CNC 6061-T6 + HP MJF PA12 + SLA韧性树脂 + SUS301-EH + 板切）",
        "定位：v4r2 经 12 项 DFM 零缺陷审计与 COMSOL 结构预评估验证的正式推荐方案（外购标准件另加 STD-01~07）。价格为国内小批打样市场参考估算，人民币 ¥，修改 I/J/K 列单价自动重算全簿。",
        "mid",
        [
            "★ 推荐主力方案：Z 轴五件用 CNC 6061-T6 铝合金（P10B 旁路共振 1401 Hz），运动架用 HP MJF PA12，衬套用 SLA 韧性尼龙树脂竖直打印。",
            "★ 攻丝与连接：P00(4×M3)、P01(4×M3)、P09(4×M3)、P10B(2×M4) 均由 CNC 厂直接攻丝；P02/P03/P04A/P04B 自带防转六角螺母槽免攻丝。",
            "★ 拼版与选配：同厚 0.15 mm 的 S04+S06(+S01) 建议合并发单以摊薄慢走丝/蚀刻起步费；实测 P04B/C 间隙不适时可对 P04B 主孔精镗控隙 0.05–0.10 mm。",
        ],
        bom_by_code,
        vols_by_code,
        styles,
    )

    build_tier_sheet(
        wb,
        SHEET_HIGH,
        "高档工艺与成本明细｜精密标定高耐久版（CNC 6061/7075-T6精磨 + CNC POM/PEEK + 标定弹簧压头 + 带材证慢走丝）",
        "定位：长期高频实验平台定型与 ±2–5% 高重复性标定方案（外购标准件另加 STD-01~07）。价格为国内单件/小批精加工参考估算，人民币 ¥，修改 I/J/K 列单价自动重算全簿。",
        "high",
        [
            "★ 触发升级条件：仅当树脂衬套反复夹放开裂、PA12 长期吸潮/保压蠕变超标，或需要逐组弹性刚度出厂标定报告时采用。",
            "★ 动力学重校要求：P02/P03/P04A/P04B 改 CNC POM/PEEK、枢轴镶金属衬套及 P08 改独立弹簧压头后，须重新称重测转动惯量 I_yy 并重核夹持槽根应力。",
            "★ 金属精加工：Z 轴铝合金关键装配面精磨 + 硬质阳极 + 三坐标全检，片簧带材材质证控轧向并逐组标定正反向斜率与回差。",
        ],
        bom_by_code,
        vols_by_code,
        styles,
    )

    build_std_and_audit_sheet(wb, bom_rows, spring_rows, styles)

    OUT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT_XLSX)
    print(f"Saved: {OUT_XLSX}")


if __name__ == "__main__":
    main()
