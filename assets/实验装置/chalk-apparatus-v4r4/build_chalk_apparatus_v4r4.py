# -*- coding: utf-8 -*-
"""
粉笔虚线（IYPT Chalk Trick）v4r4 发厂就绪级（Vendor-Ready）CAD 建模脚本
================================================================================
在完整保留 chalk-apparatus-v4r3 / v4r2 / v4 独立归档的前提下，新建独立目录
chalk-apparatus-v4r4/，全面修复发厂前审计发现的全部几何、DXF 兼容性、片簧刚度、备品数量与
配套 3D 打印件隐患：
  1. 片簧工作宽度按 COMSOL 6.4 FEA 闭环校准（含圆角刚度修正），目标 ±0.5% 内：
     S01=11.98, S02=14.93, S03=5.10, S04=17.28, S05=13.45, S06=3.66 mm；
  2. 全部 9 份金属平板件改用统一逆时针闭合多段线（CCW POLYLINE + bulge），同步驱动 STEP 与
     严格遵循 AutoCAD R12 (AC1009) 规范的 DXF（移除 $INSUNITS、补 LTYPE/LAYER 0/BLOCKS、
     CRLF 换行、统一走向）；片簧外角补 R1.5/R1.2 倒圆与肩部 R0.5 过渡、H03 U 口补 R0.5 导向角；
  3. 金属件数量含装调/配对备品：S01×4, S02×4, S03×6, S04×6, S05×4, S06×8, H01×12, H02×12, H03×6；
  4. 修复 P02 Y 浅槽 ±12.20 mm 悬空飞边（改为直接切深 0.30 mm，消除 H03 Shim_Y 拔插干涉）；
  5. 优化 P01 FDM PETG 适配：Y 槽扩至 24.60×10.40×0.30 mm、盲孔加深至 9.20 mm 防顶底、
     取消左减重窗留 7.60 mm 实心隔层；
  6. 修复 P03/P04A 交叉片簧座 0.05 mm 不可打印薄唇：pad_y_w 由 9.6 扩至 11.0 mm，
     TH_POCKET_W_MJF 由 9.50 收至 9.40 mm（双侧导唇 0.80 mm）。

运行方式：
  $env:APPDATA = $env:TEMP; $env:USERPROFILE = $env:TEMP
  & "C:\\Program Files\\FreeCAD 1.1\\bin\\python.exe" -u -X utf8 assets/实验装置/chalk-apparatus-v4r4/build_chalk_apparatus_v4r4.py
"""

from __future__ import annotations

import csv
import json
import math
import os
import sys

_FC_BIN = r"C:\Program Files\FreeCAD 1.1\bin"
if os.path.isdir(_FC_BIN) and _FC_BIN not in sys.path:
    sys.path.append(_FC_BIN)

import FreeCAD as App
import Mesh
import Part
from FreeCAD import Vector as V

# =============================================================================
# 1. 全局工程参数（单位：mm，角度：deg，模量：Pa）
# =============================================================================
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
DIR_01_HEATSET = os.path.join(OUT_DIR, "01_heatset_petg_pa12")
DIR_02_MJF = os.path.join(OUT_DIR, "02_mjf_pa12")
DIR_03_SLA = os.path.join(OUT_DIR, "03_sla_tough_resin")
DIR_04_BLADES = os.path.join(OUT_DIR, "04_etch_edm_sus301_blades")
DIR_05_PLATES = os.path.join(OUT_DIR, "05_laser_edm_plates_shims")
BACKUP_3D_DIR = os.path.join(OUT_DIR, "optional_3d_backup")
ASM_DIR = os.path.join(OUT_DIR, "assembly")
VIZ_DIR = os.path.join(OUT_DIR, "_viz_stl")
for _d in (DIR_01_HEATSET, DIR_02_MJF, DIR_03_SLA, DIR_04_BLADES, DIR_05_PLATES, BACKUP_3D_DIR, ASM_DIR, VIZ_DIR):
    os.makedirs(_d, exist_ok=True)

# 材料物理参数
E_SPRING = 197e9          # SUS301-EH 全硬不锈钢弹簧带弹性模量 (Pa), sigma_y >= 1150 MPa
RHO_AL6061 = 2.70e-3      # g/mm^3 (6061-T6 铝合金)
RHO_PETG = 1.27e-3        # g/mm^3 (高填充 FDM PETG)
RHO_PA12 = 1.01e-3        # g/mm^3 (HP MJF / SLS PA12)
RHO_SLA = 1.13e-3         # g/mm^3 (工业级韧性尼龙树脂 Somos Taurus / UTR-8100)
RHO_SS = 7.93e-3          # g/mm^3 (SUS301-EH / 304 不锈钢)
RHO_PLA = 1.24e-3         # g/mm^3 (备选参考)

# 粉笔几何规格
G2A_D_TIP = 8.185
G2A_D_TAIL = 10.845
G2A_LEN_TOT = 78.54
G2A_STICKOUT = 60.54
CLAMP_GRIP_LEN = 18.0
THETA_B_DEG = -5.0

CHALK_DIA_NOM = 7.0
CHALK_LEN_NOM = 100.0
CHALK_STICKOUT_NOM = 80.0
THETA_A_DEG = 42.5

BOARD_TOP_Z = 52.0
TIP_CLEAR_Z = 0.02

# 黑板与机架基准
FRAME_LEN = 600.0
FRAME_WID = 220.0
PROFILE_SZ = 20.0
GANTRY_H = 390.0
BOARD_LEN = 400.0
BOARD_WID = 120.0
BOARD_THK = 6.0

# 紧固件、沉孔与极细壁厚友好型热熔螺母标准尺寸
R_M3_CLR = 1.625          # Ø3.25 mm
R_M4_CLR = 2.15           # Ø4.30 mm (通用过孔 & P10B 防拉脱下台阶孔)
R_M5_CLR = 2.65           # Ø5.30 mm
R_M3_INSERT = 2.00        # Ø4.00 mm 底孔 (适配 M3×6×OD4.2 滚花铜热熔螺母)
R_M4_INSERT = 2.50        # Ø5.00 mm 底孔 (适配 M4×8×OD5.3 滚花铜热熔螺母)
P00_INSERT_DEPTH = 8.00   # P00 底面盲孔深 8.00 mm (顶壁留 8.00 mm)
P01_INSERT_DEPTH = 9.20   # P01 从外表面计深 9.20 mm (0.30 mm 浅槽底以下深 8.90 mm，防顶底/溢料)
P09_BOT_FLANGE_W = 42.0   # P09 下法兰由 40.0 扩至 42.0 mm (孔壁升至 3.00 mm)
P10B_LEFT_FOOT_HALF_X = 13.5  # P10B 左脚由 ±11.0 扩至 ±13.5 (27×20 mm，左右孔壁均 3.50 mm)
P10B_STEP_SHOULDER_H = 2.00   # P10B 左脚下端防拉脱 Ø4.30 止推台阶高 2.00 mm

HEX_M3_AF = 5.80
HEX_M3_D = 2.80
HEX_M4_AF = 7.35
HEX_M4_D = 3.60
PIN_4_DIA = 4.00

# 弹簧钢片规格（SUS301-EH E=197 GPa，经 COMSOL 6.4 FEA 圆角刚度修正初轮校准）
LX_EFF = 48.0
BX_A, TX_A = 11.98, 0.15   # 路线 A X 向 (target kx = 150.9 N/m; v4r3=12.55)
BX_B, TX_B = 17.28, 0.15   # 路线 B X 向 (target kx = 220.0 N/m; v4r3=18.30)
X_SPRING_SPAN = 38.0

LY_EFF = 50.0
BY_A, TY_A = 14.93, 0.50   # 路线 A Y 向 & 路线 B 主推复用 S02 (target ky = 6185.8 N/m; v4r3=15.70)
BY_B, TY_B = 13.45, 0.30   # 路线 B 软 Y 备用 (target ky = 1200.0 N/m; v4r3=14.10)
Y_SPRING_SPAN = 26.0

LTH_EFF = 15.0
BTH_A_ONE, TTH_A = 5.10, 0.20   # 路线 A θ 向 (target kθ = 0.1839 N·m/rad; v4r3=5.25)
BTH_B_ONE, TTH_B = 3.66, 0.15   # 路线 B θ 向 (target kθ = 0.0554 N·m/rad; v4r3=3.75)
TH_Y_INNER = 19.0
TH_Y_OUTER = 26.0

# 压板、垫片与工艺适配浅槽参数 (DFM-12 + v4r4 FDM/MJF 修正)
XY_PAD_W = 24.0
XY_PAD_L = 10.0
XY_HOLE_PITCH = 16.0
TH_PAD_W = 9.0
TH_PAD_L = 9.0
PLATE_THK = 2.00          # H01/H02 2.00 mm 6061-T6 铝合金

POCKET_DEPTH_CNC = 0.30   # P01 / P02 Y 侧定位浅槽深度 (严格共面)
POCKET_DEPTH_MJF = 0.40   # P02(X)/P03/P04A 定位浅槽深度
XY_POCKET_W_CNC = 24.30
XY_POCKET_L_CNC = 10.20
XY_POCKET_W_FDM = 24.60   # P01 FDM PETG (±0.20 mm) 放宽浅槽，保 2.70 mm 侧壁
XY_POCKET_L_FDM = 10.40
XY_POCKET_W_MJF = 24.40
XY_POCKET_L_MJF = 10.30
TH_POCKET_W_MJF = 9.40    # 配合 pad_y_w=11.0 形成双侧 0.80 mm 实体导唇并减小单钉偏转游隙
TH_POCKET_L_MJF = 9.50

# COMSOL 6.4 校准后实测组合刚度（simulations/FEA_v4r4_springs_2026-12-28/springs_v4r4.csv）
COMSOL_VERIFIED_STIFFNESS = {
    "S01_kx_N_per_m": 150.735,
    "S02_ky_N_per_m": 6175.627,
    "S03_ktheta_Nm_per_rad": 0.18378,
    "S04_kx_N_per_m": 219.606,
    "S05_ky_N_per_m": 1198.933,
    "S06_ktheta_Nm_per_rad": 0.05539,
}

SHIM_THK = 2.00
SHIM_GAP = 2.10

# 关键装配基准坐标 PIVOT_H
TH_B_RAD = math.radians(THETA_B_DEG)
U_CHALK_B = V(-math.sin(TH_B_RAD), 0.0, math.cos(TH_B_RAD))
L_PIVOT_TO_TIP_B = G2A_STICKOUT + CLAMP_GRIP_LEN / 2.0
TIP_CENTER_B = V(
    -26.0,
    0.0,
    BOARD_TOP_Z + TIP_CLEAR_Z + (G2A_D_TIP / 2.0) * abs(math.sin(TH_B_RAD)),
)
PIVOT_H = TIP_CENTER_B + U_CHALK_B * L_PIVOT_TO_TIP_B

TH_A_RAD = math.radians(THETA_A_DEG)
U_CHALK_A = V(-math.sin(TH_A_RAD), 0.0, math.cos(TH_A_RAD))
L_PIVOT_TO_TIP_A = CHALK_STICKOUT_NOM + CLAMP_GRIP_LEN / 2.0
DZ_TIP_A_BELOW_H = L_PIVOT_TO_TIP_A * math.cos(TH_A_RAD) + (CHALK_DIA_NOM / 2.0) * math.sin(TH_A_RAD)
DZ_TIP_B_BELOW_H = L_PIVOT_TO_TIP_B * math.cos(TH_B_RAD) + (G2A_D_TIP / 2.0) * abs(math.sin(TH_B_RAD))
DELTA_Z_A = DZ_TIP_B_BELOW_H - DZ_TIP_A_BELOW_H

# 柔度机构与夹头关键尺寸 (含 DFM-01 ~ DFM-12 修正)
ARC_SCREW_DX = -16.50
ARC_SCREW_DZ = -3.00
ARC_R = math.hypot(ARC_SCREW_DX, ARC_SCREW_DZ)
THETA_SWEEP_MIN = -30.0
THETA_SWEEP_MAX = 55.0

P03_Z_BOT = PIVOT_H.z + 23.0
P03_Z_TOP = P03_Z_BOT + 15.0
P03_X_LOCK_Z = P03_Z_BOT + 8.85

CROSS_PAD_THK = 6.2
TH_LOCK_X0 = PIVOT_H.x + 18.5
TH_LOCK_X1 = PIVOT_H.x + 29.5

P04A_NUT_BOSS_Y = 15.7
P04A_HUB_Y_OUT = 14.3

P04B_BORE_R = 7.00
P04B_OUTER_R = 8.80
P04B_CB_R = 7.60
P04B_EAR_Y0 = -4.2
P04B_EAR_Y1 = 5.8
P04B_CLAMP_X = 12.0
P04B_CLAMP_Z = -2.0
P04B_FAN_OUT_R = 20.5
P04B_TICK_DEPTH = 0.50

COLLET_OD_R = 6.90
COLLET_FLANGE_R = 7.50
COLLET_FLANGE_H = 1.10

P08_STEP_H = 5.50

P02_Z_BOT = P03_Z_TOP + LX_EFF
P02_X_CLAMP_H = 13.4
P02_Y_Z_BOT = P02_Z_BOT + 20.0
P02_Y_Z_TOP = P02_Y_Z_BOT + Y_SPRING_SPAN
Y_SPR_X0 = PIVOT_H.x + 34.0
Y_SPR_X1 = Y_SPR_X0 + LY_EFF

P01_X0 = Y_SPR_X1
P01_X_LEN = 46.0
P01_Z_BOT = P02_Y_Z_BOT
P01_Z_TOP = P02_Y_Z_TOP
P01_LC_BOSS_Z = P01_Z_TOP + 6.0
P01_LC_MOUNT_X = P01_X0 + 27.5

LC_LEN = 80.0
LC_WID = 12.7
LC_H = 12.7
LC_PITCH = 15.0
LC_ARM_SPAN = 50.0
GANTRY_X = P01_LC_MOUNT_X + LC_ARM_SPAN

ZSTAGE_W = 40.0
ZSTAGE_H = 40.0
P00_P09_PITCH = 25.0               # P00 <-> P09 顶面沿用 25×25 mm (±12.5)
LZ40_PITCH = 32.0                  # 实购 RUNJIA LZ40 上下接口孔距 32×32 mm (±16.0)
GANTRY_BEAM_BOT_Z = 20.0 + GANTRY_H

# Z 轴连接链高度精确锚定
LC_Z_BOT = P01_LC_BOSS_Z + 0.02
LC_Z_TOP = LC_Z_BOT + LC_H
P10A_Z_BOT = LC_Z_TOP + 0.02
P10A_THK = 7.00
P10A_Z_TOP = P10A_Z_BOT + P10A_THK
ZS_Z_BOT = P10A_Z_TOP + 0.02
ZS_Z_TOP = ZS_Z_BOT + ZSTAGE_H
P00_Z_TOP = GANTRY_BEAM_BOT_Z - 0.02
P00_THK = 16.0
P00_Z_BOT = P00_Z_TOP - P00_THK
P09_Z_BOT = ZS_Z_TOP + 0.02
P09_Z_TOP = P00_Z_BOT - 0.02


def calc_stiffness() -> dict:
    """按 SUS301-EH (E=197 GPa) 返回 COMSOL 校准刚度与无圆角理论公式对照值。"""
    def _k_par(b_mm, t_mm, l_mm):
        return 2.0 * E_SPRING * (b_mm * 1e-3) * (t_mm * 1e-3) ** 3 / (l_mm * 1e-3) ** 3

    def _k_cross(b_one_mm, t_mm, l_mm):
        b_tot = 2.0 * b_one_mm
        return E_SPRING * (b_tot * 1e-3) * (t_mm * 1e-3) ** 3 / (6.0 * (l_mm * 1e-3))

    return {
        "route_B_S02_primary": {
            "kx_N_per_m": round(COMSOL_VERIFIED_STIFFNESS["S04_kx_N_per_m"], 3),
            "ky_N_per_m": round(COMSOL_VERIFIED_STIFFNESS["S02_ky_N_per_m"], 3),
            "ktheta_Nm_per_rad": round(COMSOL_VERIFIED_STIFFNESS["S06_ktheta_Nm_per_rad"], 5),
        },
        "route_B_S05_soft": {
            "kx_N_per_m": round(COMSOL_VERIFIED_STIFFNESS["S04_kx_N_per_m"], 3),
            "ky_N_per_m": round(COMSOL_VERIFIED_STIFFNESS["S05_ky_N_per_m"], 3),
            "ktheta_Nm_per_rad": round(COMSOL_VERIFIED_STIFFNESS["S06_ktheta_Nm_per_rad"], 5),
        },
        "route_A": {
            "kx_N_per_m": round(COMSOL_VERIFIED_STIFFNESS["S01_kx_N_per_m"], 3),
            "ky_N_per_m": round(COMSOL_VERIFIED_STIFFNESS["S02_ky_N_per_m"], 3),
            "ktheta_Nm_per_rad": round(COMSOL_VERIFIED_STIFFNESS["S03_ktheta_Nm_per_rad"], 5),
        },
        "analytical_no_fillet": {
            "S01_kx_N_per_m": round(_k_par(BX_A, TX_A, LX_EFF), 3),
            "S02_ky_N_per_m": round(_k_par(BY_A, TY_A, LY_EFF), 3),
            "S03_ktheta_Nm_per_rad": round(_k_cross(BTH_A_ONE, TTH_A, LTH_EFF), 5),
            "S04_kx_N_per_m": round(_k_par(BX_B, TX_B, LX_EFF), 3),
            "S05_ky_N_per_m": round(_k_par(BY_B, TY_B, LY_EFF), 3),
            "S06_ktheta_Nm_per_rad": round(_k_cross(BTH_B_ONE, TTH_B, LTH_EFF), 5),
        },
        "comsol_targets": {
            "S01_kx_N_per_m": 150.9,
            "S02_ky_N_per_m": 6185.8,
            "S03_ktheta_Nm_per_rad": 0.1839,
            "S04_kx_N_per_m": 220.0,
            "S05_ky_N_per_m": 1200.0,
            "S06_ktheta_Nm_per_rad": 0.0554,
        },
    }


# =============================================================================
# 2. 几何辅助与沉孔工具
# =============================================================================
def box_at(cx: float, cy: float, cz: float, sx: float, sy: float, sz: float) -> Part.Shape:
    return Part.makeBox(sx, sy, sz, V(cx - sx / 2.0, cy - sy / 2.0, cz - sz / 2.0))


def box_bounds(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Part.Shape:
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def hex_prism(af: float, depth: float, center: V, axis: V) -> Part.Shape:
    r_circ = (af / 2.0) / math.cos(math.pi / 6.0)
    w = V(axis.x, axis.y, axis.z).normalize()
    ref = V(1, 0, 0) if abs(w.x) < 0.8 else V(0, 1, 0)
    u = w.cross(ref).normalize()
    v = w.cross(u).normalize()
    pts = []
    for k in range(6):
        ang = math.radians(60.0 * k)
        pts.append(center + u * (r_circ * math.cos(ang)) + v * (r_circ * math.sin(ang)))
    pts.append(pts[0])
    face = Part.Face(Part.makePolygon(pts))
    return face.extrude(w * depth)


def cut_hole_and_nut(
    shape: Part.Shape,
    entry_pt: V,
    axis: V,
    total_len: float,
    hole_r: float,
    nut_af: float | None = None,
    nut_depth: float | None = None,
    nut_face_pt: V | None = None,
) -> Part.Shape:
    ax = V(axis.x, axis.y, axis.z).normalize()
    shape = shape.cut(Part.makeCylinder(hole_r, total_len, entry_pt, ax))
    if nut_af is not None and nut_depth is not None and nut_face_pt is not None:
        nut = hex_prism(nut_af, nut_depth + 0.5, nut_face_pt + ax * 0.5, ax * (-1.0))
        shape = shape.cut(nut)
    return shape


def make_2020_beam(p_start: V, axis: str, length: float) -> Part.Shape:
    s = PROFILE_SZ
    if axis == "X":
        beam = Part.makeBox(length, s, s, V(p_start.x, p_start.y - s / 2, p_start.z - s / 2))
        for dz in (s / 2, -s / 2):
            beam = beam.cut(Part.makeBox(length + 0.2, 6.0, 2.0, V(p_start.x - 0.1, p_start.y - 3.0, p_start.z + dz - 1.0)))
        for dy in (s / 2, -s / 2):
            beam = beam.cut(Part.makeBox(length + 0.2, 2.0, 6.0, V(p_start.x - 0.1, p_start.y + dy - 1.0, p_start.z - 3.0)))
        return beam
    elif axis == "Y":
        beam = Part.makeBox(s, length, s, V(p_start.x - s / 2, p_start.y, p_start.z - s / 2))
        for dx in (s / 2, -s / 2):
            beam = beam.cut(Part.makeBox(2.0, length + 0.2, 6.0, V(p_start.x + dx - 1.0, p_start.y - 0.1, p_start.z - 3.0)))
        for dz in (s / 2, -s / 2):
            beam = beam.cut(Part.makeBox(6.0, length + 0.2, 2.0, V(p_start.x - 3.0, p_start.y - 0.1, p_start.z + dz - 1.0)))
        return beam
    else:
        beam = Part.makeBox(s, s, length, V(p_start.x - s / 2, p_start.y - s / 2, p_start.z))
        for dx in (s / 2, -s / 2):
            beam = beam.cut(Part.makeBox(2.0, 6.0, length + 0.2, V(p_start.x + dx - 1.0, p_start.y - 3.0, p_start.z - 0.1)))
        for dy in (s / 2, -s / 2):
            beam = beam.cut(Part.makeBox(6.0, 2.0, length + 0.2, V(p_start.x - 3.0, p_start.y + dy - 1.0, p_start.z - 0.1)))
        return beam


def center_flat_on_z0(shape: Part.Shape, rot_axis: V | None = None, rot_deg: float = 0.0) -> Part.Shape:
    s = shape.copy()
    if rot_axis is not None and abs(rot_deg) > 1e-6:
        s.rotate(V(0, 0, 0), rot_axis, rot_deg)
    bb = s.BoundBox
    s.translate(V(-(bb.XMin + bb.XMax) / 2.0, -(bb.YMin + bb.YMax) / 2.0, -bb.ZMin))
    return s


# =============================================================================
# 3. 纯净 2D 闭合多段线轮廓生成器（同步驱动 STEP 与严格 AutoCAD R12 DXF）
# =============================================================================
_BULGE_90 = math.tan(math.pi / 8.0)


def _dogbone_blade_geometry(
    l_eff: float,
    b_work: float,
    pad_l: float,
    pad_w: float,
    fillet_r: float,
    outer_corner_r: float,
    shoulder_r: float,
    hole_xs: list[tuple[float, float]],
):
    hx = l_eff / 2.0 + pad_l
    hw_pad = pad_w / 2.0
    hw_work = b_work / 2.0
    xs_neck = l_eff / 2.0
    r = min(fillet_r, (pad_w - b_work) / 2.0 - 0.05, pad_l - 0.5)
    r = max(r, 0.2)
    r_out = outer_corner_r
    r_sh = shoulder_r
    if hw_pad - (hw_work + r) < r_sh + 0.05:
        raise ValueError(
            f"片簧肩部直段不足: hw_pad={hw_pad}, hw_work={hw_work}, r={r}, r_sh={r_sh}"
        )

    b90 = _BULGE_90
    # 24 顶点逆时针（CCW）闭合多段线：外角 R1.5/R1.2、肩角 R0.5、颈部凹圆角 r
    verts = [
        (-hx + r_out, -hw_pad, 0.0),
        (-xs_neck - r_sh, -hw_pad, +b90),
        (-xs_neck, -hw_pad + r_sh, 0.0),
        (-xs_neck, -hw_work - r, -b90),
        (-xs_neck + r, -hw_work, 0.0),
        (xs_neck - r, -hw_work, -b90),
        (xs_neck, -hw_work - r, 0.0),
        (xs_neck, -hw_pad + r_sh, +b90),
        (xs_neck + r_sh, -hw_pad, 0.0),
        (hx - r_out, -hw_pad, +b90),
        (hx, -hw_pad + r_out, 0.0),
        (hx, hw_pad - r_out, +b90),
        (hx - r_out, hw_pad, 0.0),
        (xs_neck + r_sh, hw_pad, +b90),
        (xs_neck, hw_pad - r_sh, 0.0),
        (xs_neck, hw_work + r, -b90),
        (xs_neck - r, hw_work, 0.0),
        (-xs_neck + r, hw_work, -b90),
        (-xs_neck, hw_work + r, 0.0),
        (-xs_neck, hw_pad - r_sh, +b90),
        (-xs_neck - r_sh, hw_pad, 0.0),
        (-hx + r_out, hw_pad, +b90),
        (-hx, hw_pad - r_out, 0.0),
        (-hx, -hw_pad + r_out, +b90),
    ]
    holes = [(cx, cy, R_M3_CLR) for cx, cy in hole_xs]
    return verts, holes


def _rect_plate_geometry(w_x: float, w_y: float, r_corner: float, holes: list[tuple[float, float, float]]):
    hx, hy = w_x / 2.0, w_y / 2.0
    r = r_corner
    b90 = _BULGE_90
    verts = [
        (-hx + r, -hy, 0.0),
        (hx - r, -hy, +b90),
        (hx, -hy + r, 0.0),
        (hx, hy - r, +b90),
        (hx - r, hy, 0.0),
        (-hx + r, hy, +b90),
        (-hx, hy - r, 0.0),
        (-hx, -hy + r, +b90),
    ]
    return verts, holes


def _u_shim_geometry():
    slot_hw = 2.15
    hx = 7.0
    y_bot = -6.5
    y_top = 10.5
    r_c = 1.5
    r_in = 0.5
    b90 = _BULGE_90
    # 14 顶点逆时针（CCW）闭合多段线，U 口两侧增加 R0.5 导向圆角，槽底半圆 bulge=-1.0 (CW 180°)
    verts = [
        (-hx + r_c, y_bot, 0.0),
        (-slot_hw - r_in, y_bot, +b90),
        (-slot_hw, y_bot + r_in, 0.0),
        (-slot_hw, 0.0, -1.0),
        (slot_hw, 0.0, 0.0),
        (slot_hw, y_bot + r_in, +b90),
        (slot_hw + r_in, y_bot, 0.0),
        (hx - r_c, y_bot, +b90),
        (hx, y_bot + r_c, 0.0),
        (hx, y_top - r_c, +b90),
        (hx - r_c, y_top, 0.0),
        (-hx + r_c, y_top, +b90),
        (-hx, y_top - r_c, 0.0),
        (-hx, y_bot + r_c, +b90),
    ]
    holes = [(0.0, 6.8, 1.75)]
    return verts, holes


def _poly_arc_mid(x0: float, y0: float, x1: float, y1: float, bulge: float) -> tuple[float, float]:
    mx = 0.5 * (x0 + x1)
    my = 0.5 * (y0 + y1)
    dx = 0.5 * (x1 - x0)
    dy = 0.5 * (y1 - y0)
    return mx + bulge * dy, my - bulge * dx


def _extrude_from_poly(verts, holes, thickness: float) -> Part.Shape:
    edges = []
    n = len(verts)
    for k in range(n):
        x0, y0, b = verts[k]
        x1, y1, _ = verts[(k + 1) % n]
        if abs(b) < 1e-12:
            edges.append(Part.makeLine(V(x0, y0, 0.0), V(x1, y1, 0.0)))
        else:
            pmx, pmy = _poly_arc_mid(x0, y0, x1, y1, b)
            edges.append(Part.Arc(V(x0, y0, 0.0), V(pmx, pmy, 0.0), V(x1, y1, 0.0)).toShape())
    sorted_groups = Part.sortEdges(edges)
    if len(sorted_groups) != 1:
        raise ValueError(f"2D 轮廓未能形成单一闭合线环: {len(sorted_groups)}")
    outer_wire = Part.Wire(sorted_groups[0])
    if not outer_wire.isClosed():
        raise ValueError("2D 轮廓 wire 未闭合")
    face = Part.Face(outer_wire)
    solid = face.extrude(V(0, 0, thickness))
    for hx, hy, hr in holes:
        solid = solid.cut(Part.makeCylinder(hr, thickness + 2.0, V(hx, hy, -1.0), V(0, 0, 1)))
    return solid.removeSplitter()


def _poly_extents(verts) -> tuple[float, float, float, float]:
    xs, ys = [], []
    n = len(verts)
    for k in range(n):
        x0, y0, b = verts[k]
        x1, y1, _ = verts[(k + 1) % n]
        xs.append(x0)
        ys.append(y0)
        if abs(b) > 1e-12:
            pmx, pmy = _poly_arc_mid(x0, y0, x1, y1, b)
            xs.append(pmx)
            ys.append(pmy)
            # 采样圆弧极值点
            mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
            dx, dy = 0.5 * (x1 - x0), 0.5 * (y1 - y0)
            c_fac = (1.0 - b * b) / (2.0 * b)
            cx = mx - c_fac * dy
            cy = my + c_fac * dx
            rad = math.hypot(x0 - cx, y0 - cy)
            a0 = math.atan2(y0 - cy, x0 - cx)
            sweep = 4.0 * math.atan(b)
            for j in range(1, 32):
                a = a0 + sweep * (j / 32.0)
                xs.append(cx + rad * math.cos(a))
                ys.append(cy + rad * math.sin(a))
    return min(xs), min(ys), max(xs), max(ys)


def write_clean_dxf(path: str, verts, holes) -> None:
    """写出严格遵循 AutoCAD R12 (AC1009) 规范的 DXF（无 $INSUNITS，含 LTYPE/LAYER 0/BLOCKS，CRLF，闭合 POLYLINE）。"""
    xmin, ymin, xmax, ymax = _poly_extents(verts)
    lines = [
        "0", "SECTION",
        "2", "HEADER",
        "9", "$ACADVER", "1", "AC1009",
        "9", "$MEASUREMENT", "70", "1",
        "9", "$EXTMIN", "10", f"{xmin:.6f}", "20", f"{ymin:.6f}", "30", "0.0",
        "9", "$EXTMAX", "10", f"{xmax:.6f}", "20", f"{ymax:.6f}", "30", "0.0",
        "0", "ENDSEC",
        "0", "SECTION",
        "2", "TABLES",
        "0", "TABLE", "2", "LTYPE", "70", "1",
        "0", "LTYPE", "2", "CONTINUOUS", "70", "0", "3", "Solid line", "72", "65", "73", "0", "40", "0.0",
        "0", "ENDTAB",
        "0", "TABLE", "2", "LAYER", "70", "3",
        "0", "LAYER", "2", "0", "70", "0", "62", "7", "6", "CONTINUOUS",
        "0", "LAYER", "2", "CUT_OUTER", "70", "0", "62", "7", "6", "CONTINUOUS",
        "0", "LAYER", "2", "CUT_HOLES", "70", "0", "62", "1", "6", "CONTINUOUS",
        "0", "ENDTAB",
        "0", "ENDSEC",
        "0", "SECTION",
        "2", "BLOCKS",
        "0", "ENDSEC",
        "0", "SECTION",
        "2", "ENTITIES",
        "0", "POLYLINE", "8", "CUT_OUTER", "66", "1", "70", "1",
    ]
    for x, y, bulge in verts:
        lines.extend([
            "0", "VERTEX", "8", "CUT_OUTER",
            "10", f"{x:.6f}", "20", f"{y:.6f}", "30", "0.0",
        ])
        if abs(bulge) > 1e-12:
            lines.extend(["42", f"{bulge:.10f}"])
    lines.extend(["0", "SEQEND", "8", "CUT_OUTER"])
    for hx, hy, hr in holes:
        lines.extend([
            "0", "CIRCLE", "8", "CUT_HOLES",
            "10", f"{hx:.6f}", "20", f"{hy:.6f}", "30", "0.0",
            "40", f"{hr:.6f}",
        ])
    lines.extend(["0", "ENDSEC", "0", "EOF"])
    with open(path, "w", encoding="ascii", newline="\r\n") as f:
        f.write("\n".join(lines) + "\n")


# =============================================================================
# 4. 外围机架、滑台、黑板、Z 轴热熔螺母接口链（P00, P09, LZ40, P10A, LoadCell, P10B）
# =============================================================================
def build_frame_and_gantry() -> Part.Shape:
    parts = []
    for y in (-FRAME_WID / 2 + 10, FRAME_WID / 2 - 10):
        parts.append(make_2020_beam(V(-FRAME_LEN / 2, y, 10), "X", FRAME_LEN))
    for x in (-FRAME_LEN / 2 + 10, FRAME_LEN / 2 - 10):
        parts.append(make_2020_beam(V(x, -FRAME_WID / 2 + 20, 10), "Y", FRAME_WID - 40))
    for x in (-140.0, 140.0):
        parts.append(make_2020_beam(V(x, -FRAME_WID / 2 + 20, 10), "Y", FRAME_WID - 40))

    gx = GANTRY_X
    for y in (-FRAME_WID / 2 + 10, FRAME_WID / 2 - 10):
        parts.append(make_2020_beam(V(gx, y, 20), "Z", GANTRY_H))
        parts.append(box_bounds(gx - 28, gx - 10, y - 9, y + 9, 20, 38))
        parts.append(box_bounds(gx + 10, gx + 28, y - 9, y + 9, 20, 38))
    parts.append(make_2020_beam(V(gx, -FRAME_WID / 2, 20 + GANTRY_H + 10), "Y", FRAME_WID))
    return Part.makeCompound(parts)


def build_p08_blackboard_corner_clamp() -> Part.Shape:
    """MJF PA12 定制件 P08：黑板四角零干涉侧压夹码 (台阶 5.50 mm < 6.00 mm 黑板)。"""
    base = box_bounds(0.1, 16.0, -8.0, 10.0, 0.0, P08_STEP_H)
    bridge = box_bounds(0.1, 16.0, -8.0, 10.0, P08_STEP_H - 0.1, P08_STEP_H + 0.1)
    lip = box_bounds(-5.0, 16.0, -8.0, 10.0, P08_STEP_H + 0.02, P08_STEP_H + 2.50)
    clamp = base.fuse(bridge).fuse(lip).removeSplitter()
    clamp = clamp.cut(Part.makeCylinder(R_M3_CLR, 12.0, V(9.0, 1.0, -1.0), V(0, 0, 1)))
    return clamp.removeSplitter()


def build_linear_stage_and_board(p08_local: Part.Shape) -> dict:
    rails = []
    for y in (-45.0, 45.0):
        rails.append(Part.makeCylinder(5.0, 520.0, V(-260, y, 26), V(1, 0, 0)))
        for x in (-265.0, 265.0):
            rails.append(box_at(x, y, 27, 14, 24, 14))
        for x in (-65.0, 65.0):
            rails.append(box_at(x, y, 28, 32, 26, 16))
    motor = box_at(-275, 0, 41, 42, 42, 42)
    pulley_l = Part.makeCylinder(8.0, 14.0, V(-275, 0, 20), V(0, 0, 1))
    pulley_r = Part.makeCylinder(8.0, 14.0, V(270, 0, 20), V(0, 0, 1))
    belt = box_at(-2.5, 0, 27, 545, 6, 2)

    carriage_top = BOARD_TOP_Z - BOARD_THK
    carriage = box_bounds(-225.0, 225.0, -76.0, 76.0, 36.0, carriage_top)
    board = box_bounds(-BOARD_LEN / 2.0, BOARD_LEN / 2.0, -BOARD_WID / 2.0, BOARD_WID / 2.0, carriage_top, BOARD_TOP_Z)

    p08_mount_z = carriage_top + (BOARD_THK - P08_STEP_H) + 0.02
    clamps = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = p08_local.copy()
            if sx < 0:
                c.rotate(V(0, 0, 0), V(0, 0, 1), 180.0)
            if sx * sy < 0:
                c = c.mirror(V(0, 0, 0), V(0, 1, 0))
            c.translate(V(sx * BOARD_LEN / 2.0, sy * BOARD_WID / 2.0, p08_mount_z))
            clamps.append(c)

    return {
        "rails_and_drive": Part.makeCompound(rails + [motor, pulley_l, pulley_r, belt]),
        "carriage": carriage,
        "blackboard": board,
        "corner_clamps": Part.makeCompound(clamps),
    }


def build_p00_gantry_z_adapter() -> Part.Shape:
    """
    热熔螺母改模件 P00 (v4r3):
    - 中央 48×48×16 mm 整块实体，底面全平直接合 P09 顶法兰；
    - 底面 4×Ø4.00 mm 盲孔（深 8.00 mm，留顶壁 8.00 mm，径向最小孔壁 9.50 mm），
      自底面热熔压入 4 枚 M3×6×OD4.2 滚花铜螺母至平齐，由 P09 内侧 M3×12 向上拧紧；
    - 两翼厚 8.0 mm，配 2×Ø5.3 mm 通孔，采用 M5×16 螺栓配船型螺母锁紧 2020 龙门横梁。
    """
    gx = GANTRY_X
    z_top, z_bot = P00_Z_TOP, P00_Z_BOT
    center_blk = box_bounds(gx - 24.0, gx + 24.0, -24.0, 24.0, z_bot, z_top)
    wings = box_bounds(gx - 12.0, gx + 12.0, -48.0, 48.0, z_bot + 8.0, z_top)
    part = center_blk.fuse(wings).removeSplitter()

    # 2020 横梁 2×M5×16 通孔
    for sy in (-38.0, 38.0):
        part = cut_hole_and_nut(part, V(gx, sy, z_bot + 7.0), V(0, 0, 1), 10.0, R_M5_CLR)
    # P09 25×25 mm 4×M3×6×OD4.2 热熔底孔 (Ø4.00 mm × 深 8.00 mm，留顶壁 8.00 mm)
    for dx in (-12.5, 12.5):
        for dy in (-12.5, 12.5):
            part = cut_hole_and_nut(part, V(gx + dx, dy, z_bot - 0.5), V(0, 0, 1), P00_INSERT_DEPTH + 0.5, R_M3_INSERT)
    return part.removeSplitter()


def build_p09_z_column_spacer() -> Part.Shape:
    """
    热熔螺母改模件 P09 (v4r3): Z 轴刚性十字接柱 (总高 74.53 mm)。
    - 上法兰 38×38×7.0 mm 带 4×Ø3.25 mm 25×25 mm 通孔（向上锁入 P00）；
    - 下法兰扩至 42×42×7.0 mm，带 4×Ø4.00 mm 32×32 mm 热熔通孔（边距外缘 5.00 mm，孔壁 3.00 mm），
      自下法兰底面热熔压入 4 枚 M3×6×OD4.2 滚花铜螺母至平齐（顶部留 1.00 mm 溢料缓冲），
      适配倒装 RUNJIA LZ40 底座 3-Ø3.5 过孔（M3×12）。
    """
    gx = GANTRY_X
    z0, z1 = P09_Z_BOT, P09_Z_TOP
    flange_h = 7.0
    half_bot = P09_BOT_FLANGE_W / 2.0
    bot_f = box_bounds(gx - half_bot, gx + half_bot, -half_bot, half_bot, z0, z0 + flange_h)
    top_f = box_bounds(gx - 19.0, gx + 19.0, -19.0, 19.0, z1 - flange_h, z1)
    core_x = box_bounds(gx - 6.5, gx + 6.5, -17.0, 17.0, z0 + flange_h - 0.5, z1 - flange_h + 0.5)
    core_y = box_bounds(gx - 17.0, gx + 17.0, -6.5, 6.5, z0 + flange_h - 0.5, z1 - flange_h + 0.5)
    part = bot_f.fuse(top_f).fuse(core_x).fuse(core_y).removeSplitter()

    # 下法兰：32×32 mm (±16.0) 4×Ø4.00 mm 热熔螺母通孔 (M3×6×OD4.2, 边壁 3.00 mm)
    half_lz = LZ40_PITCH / 2.0
    for dx in (-half_lz, half_lz):
        for dy in (-half_lz, half_lz):
            part = cut_hole_and_nut(part, V(gx + dx, dy, z0 - 1.0), V(0, 0, 1), flange_h + 2.0, R_M3_INSERT)
    # 上法兰：25×25 mm (±12.5) 4×Ø3.25 mm M3 通孔（接 P00）
    half_top = P00_P09_PITCH / 2.0
    for dx in (-half_top, half_top):
        for dy in (-half_top, half_top):
            part = cut_hole_and_nut(part, V(gx + dx, dy, z1 - flange_h - 1.0), V(0, 0, 1), flange_h + 2.0, R_M3_CLR)
    return part.removeSplitter()


def build_p10a_loadcell_top_spacer() -> Part.Shape:
    """
    传感器垫高让位块 P10A (与 v4r2 同几何，40×40×7.0 mm):
    - 平行梁固定端 2×Ø4.3 mm 孔顶面设 Ø8.2 × 4.5 mm 沉头孔（留 2.5 mm 底台）；
    - 底面左侧铣 2.5 mm 让位槽；
    - 四角 32×32 mm (±16.0) 4×Ø3.25 mm 通孔，由底部拧入 4×M3×12 锁紧倒装 LZ40 移动面。
    """
    gx = GANTRY_X
    z0, z1 = P10A_Z_BOT, P10A_Z_TOP
    part = box_bounds(gx - 20.0, gx + 20.0, -20.0, 20.0, z0, z1)
    part = part.cut(box_bounds(gx - 20.5, gx - 12.0, -8.5, 8.5, z0 - 0.5, z0 + 2.5))
    for dx in (-LC_PITCH / 2.0, LC_PITCH / 2.0):
        part = cut_hole_and_nut(part, V(gx + dx, 0.0, z0 - 1.0), V(0, 0, 1), P10A_THK + 2.0, R_M4_CLR)
        part = part.cut(Part.makeCylinder(4.10, 5.5, V(gx + dx, 0.0, z1 - 4.5), V(0, 0, 1)))
    half_lz = LZ40_PITCH / 2.0
    for dx in (-half_lz, half_lz):
        for dy in (-half_lz, half_lz):
            part = cut_hole_and_nut(part, V(gx + dx, dy, z0 - 1.0), V(0, 0, 1), P10A_THK + 2.0, R_M3_CLR)
    return part.removeSplitter()


def build_p10b_loadcell_rigid_bypass() -> Part.Shape:
    """
    热熔螺母改模件 P10B (v4r3): 10 N 平行梁 + P10A 的等高刚性旁路桥 (总长 83.50 mm, 高 19.72 mm)。
    - 左脚扩至 27.0×20.0×10.0 mm (mx±13.5)，将双孔改为【防拉脱阶梯热熔孔】：
      下 2.00 mm 为 Ø4.30 mm 过孔止推台阶，上 8.00 mm 为 Ø5.00 mm 热熔孔（自顶面压入 2 枚 M4×8×OD5.3），
      -X/+X 两侧壁厚均 3.50 mm、±Y 壁厚 7.50 mm，P01 底部 M4×25 向上锁紧将螺母拉抵止推台阶；
    - 右端沿用 40×40×6.72 mm 敞口四角法兰 (32×32, 4×Ø3.25 mm)，4×M3×12 向上锁入 LZ40 移动面。
    """
    gx = GANTRY_X
    mx = P01_LC_MOUNT_X
    z0 = LC_Z_BOT
    z1 = P10A_Z_TOP
    left_foot = box_bounds(mx - P10B_LEFT_FOOT_HALF_X, mx + P10B_LEFT_FOOT_HALF_X, -10.0, 10.0, z0, z0 + 10.0)
    right_flange = box_bounds(gx - 20.0, gx + 20.0, -20.0, 20.0, z1 - 6.72, z1)
    right_core = box_bounds(gx - 11.0, gx + 11.0, -11.0, 11.0, z0, z1 - 6.72 + 1.0)
    bridge_bot = box_bounds(mx + 6.0, gx - 10.0, -10.0, 10.0, z0, z0 + 6.5)
    rib_l = box_bounds(mx + 10.0, gx - 10.0, -10.0, -5.2, z0 + 5.5, z1)
    rib_r = box_bounds(mx + 10.0, gx - 10.0, 5.2, 10.0, z0 + 5.5, z1)
    part = left_foot.fuse(right_flange).fuse(right_core).fuse(bridge_bot).fuse(rib_l).fuse(rib_r).removeSplitter()

    # 左侧 2×防拉脱阶梯热熔孔：下 2.00 mm Ø4.30 止推台阶 + 上 8.00 mm Ø5.00 热熔孔 (M4×8×OD5.3)
    for dx in (-LC_PITCH / 2.0, LC_PITCH / 2.0):
        part = cut_hole_and_nut(part, V(mx + dx, 0.0, z0 - 1.0), V(0, 0, 1), P10B_STEP_SHOULDER_H + 1.1, R_M4_CLR)
        part = cut_hole_and_nut(part, V(mx + dx, 0.0, z0 + P10B_STEP_SHOULDER_H), V(0, 0, 1), 9.0, R_M4_INSERT)
    # 右侧 LZ40 32×32 mm (±16.0) 4×Ø3.25 mm 敞口四角通孔（法兰厚 6.72 mm）
    half_lz = LZ40_PITCH / 2.0
    for dx in (-half_lz, half_lz):
        for dy in (-half_lz, half_lz):
            part = cut_hole_and_nut(part, V(gx + dx, dy, z1 - 7.5), V(0, 0, 1), 8.5, R_M3_CLR)
    return part.removeSplitter()


def build_z_stage_and_loadcell() -> dict:
    lc_x0 = P01_LC_MOUNT_X - 7.5
    lc_x1 = lc_x0 + LC_LEN
    loadcell = box_bounds(lc_x0, lc_x1, -LC_WID / 2.0, LC_WID / 2.0, LC_Z_BOT, LC_Z_TOP)
    for dx_h in (-6.0, 6.0):
        loadcell = loadcell.cut(Part.makeCylinder(3.8, LC_WID + 4.0, V(0.5 * (lc_x0 + lc_x1) + dx_h, -LC_WID / 2.0 - 2.0, 0.5 * (LC_Z_BOT + LC_Z_TOP)), V(0, 1, 0)))
    loadcell = loadcell.cut(box_at(0.5 * (lc_x0 + lc_x1), 0.0, 0.5 * (LC_Z_BOT + LC_Z_TOP), 12.0, LC_WID + 4.0, 4.0))

    z_stage = box_bounds(GANTRY_X - ZSTAGE_W / 2.0, GANTRY_X + ZSTAGE_W / 2.0, -ZSTAGE_W / 2.0, ZSTAGE_W / 2.0, ZS_Z_BOT, ZS_Z_TOP)
    micrometer = Part.makeCylinder(6.0, 46.0, V(GANTRY_X + 10.0, ZSTAGE_W / 2.0, ZS_Z_TOP - 11.0), V(0, 1, 0))
    lock_knob = Part.makeCylinder(5.0, 16.0, V(GANTRY_X - 5.0, ZSTAGE_W / 2.0, ZS_Z_TOP - 13.0), V(0, 1, 0))
    return {
        "z_stage": Part.makeCompound([z_stage, micrometer, lock_knob]),
        "loadcell": loadcell,
    }


# =============================================================================
# 5. 核心柔度模块与防干涉 DFM 定型零件 (P01 热熔改模, P02~P04B MJF, P04C~E SLA)
# =============================================================================
def build_p01_flexure_base() -> Part.Shape:
    """
    热熔螺母改模件 P01 (v4r4):
    - Y 片簧孔改为 4×Ø4.00 mm × 深 9.20 mm 热熔盲孔（槽底以下深 8.90 mm，防 M3×10 顶底/溢料），
      压入 4 枚 M3×6×OD4.2 滚花铜螺母（沉于浅槽底面下 0.1 mm）；
    - Y 浅槽按 FDM PETG (±0.20 mm) 放宽至 24.60 × 10.40 × 0.30 mm（保 2.70 mm 侧壁）；
    - 取消原左侧减重窗，上下盲孔之间留 7.60 mm 实心核心层，消除 FDM 桥接悬空；
    - 右侧保留 -Z 直通扳手槽 + 2×Ø4.3 mm 过孔，供 M4×25 向上锁紧 LoadCell / P10B。
    """
    x0 = P01_X0
    x1 = x0 + P01_X_LEN
    z0 = P01_Z_BOT
    z1 = P01_Z_TOP
    body = box_bounds(x0, x1, -15.0, 15.0, z0, z1)
    top_plate = box_bounds(x0 + 13.0, x1, -16.5, 16.5, z1 - 0.5, z1 + 3.0)
    lc_boss = box_bounds(P01_LC_MOUNT_X - 9.5, P01_LC_MOUNT_X + 9.5, -10.0, 10.0, z1 + 2.8, P01_LC_BOSS_Z)
    body = body.fuse(top_plate).fuse(lc_boss)

    # 右侧底部直通 -Z 扳手凹槽 (左侧取消非承力减重窗，留足 7.60 mm 实心隔层)
    body = body.cut(box_bounds(x0 + 14.5, x1 - 3.5, -11.0, 11.0, z0 - 1.0, z1 - 10.5))

    # 上下 Y 片簧 0.30 mm FDM 放宽定位浅槽 (24.60 × 10.40)
    body = body.cut(box_bounds(x0 - 0.2, x0 + XY_POCKET_L_FDM, -XY_POCKET_W_FDM / 2.0, XY_POCKET_W_FDM / 2.0, z1 - POCKET_DEPTH_CNC, z1 + 0.5))
    body = body.cut(box_bounds(x0 - 0.2, x0 + XY_POCKET_L_FDM, -XY_POCKET_W_FDM / 2.0, XY_POCKET_W_FDM / 2.0, z0 - 0.5, z0 + POCKET_DEPTH_CNC))

    # 4×Ø4.00 mm × 深 9.20 mm 热熔螺母盲孔 (M3×6×OD4.2，距左端壁 3.00 mm，槽底以下深 8.90 mm)
    hx_y = x0 + 5.0
    for hy in (-XY_HOLE_PITCH / 2.0, XY_HOLE_PITCH / 2.0):
        body = cut_hole_and_nut(body, V(hx_y, hy, z1 + 0.5), V(0, 0, -1), P01_INSERT_DEPTH + 0.5, R_M3_INSERT)
        body = cut_hole_and_nut(body, V(hx_y, hy, z0 - 0.5), V(0, 0, 1), P01_INSERT_DEPTH + 0.5, R_M3_INSERT)

    # 平行梁/旁路桥 15 mm 孔距 2×Ø4.3 mm 通孔
    for dx_lc in (-LC_PITCH / 2.0, LC_PITCH / 2.0):
        body = cut_hole_and_nut(body, V(P01_LC_MOUNT_X + dx_lc, 0.0, P01_LC_BOSS_Z + 1.0), V(0, 0, -1), 19.0, R_M4_CLR)

    # 前侧 (-Y) Y 向锁止臂 + ±2.50 mm Z 限位爪
    zc = 0.5 * (z0 + z1)
    y_arm_x0 = Y_SPR_X0 - 11.0
    arm_root = box_bounds(x0 + 11.5, x0 + 20.0, -20.5, -13.5, zc - 6.0, zc + 6.0)
    arm_beam = box_bounds(y_arm_x0, x0 + 19.0, -20.5, -14.10, zc - 6.0, zc + 6.0)
    stop_x0, stop_x1 = PIVOT_H.x - 15.0, PIVOT_H.x - 6.0
    arm_ext = box_bounds(stop_x0, y_arm_x0 + 2.0, -20.5, -14.10, zc - 4.5, zc + 4.5)
    jaw_top = box_bounds(stop_x0, stop_x1, -20.5, -7.0, z1 + 2.50, z1 + 6.50)
    jaw_bot = box_bounds(stop_x0, stop_x1, -20.5, -7.0, z0 - 4.50, z0 - 2.50)
    jaw_join = box_bounds(stop_x0, stop_x1, -20.5, -14.10, z0 - 4.50, z1 + 6.50)
    body = body.fuse(arm_root).fuse(arm_beam).fuse(arm_ext).fuse(jaw_top).fuse(jaw_bot).fuse(jaw_join)

    body = cut_hole_and_nut(body, V(Y_SPR_X0 - 5.5, -21.5, zc), V(0, 1, 0), 10.0, R_M4_CLR)
    return body.removeSplitter()


def build_p02_mid_bridge() -> Part.Shape:
    """MJF PA12 定制件 P02（保留 8×M3 + 1×M4 原有防转六角螺母槽）。"""
    cx = PIVOT_H.x
    low_x0, low_x1 = cx - X_SPRING_SPAN / 2.0, cx + X_SPRING_SPAN / 2.0
    low_z0, low_z1 = P02_Z_BOT, P02_Z_BOT + P02_X_CLAMP_H
    lower = box_bounds(low_x0, low_x1, -14.0, 14.0, low_z0, low_z1)

    up_x0, up_x1 = cx - 16.0, Y_SPR_X0
    up_z0, up_z1 = P02_Y_Z_BOT, P02_Y_Z_TOP
    upper = box_bounds(up_x0, up_x1, -12.0, 12.0, up_z0, up_z1)

    neck = box_bounds(cx - 4.0, cx + 16.0, -12.0, 12.0, low_z1 - 1.0, up_z0 + 1.0)
    body = lower.fuse(upper).fuse(neck)

    body = body.cut(box_bounds(cx - 12.5, cx + 12.5, -15.0, 15.0, low_z0 + 2.0, low_z1 - 2.0))
    body = body.cut(box_bounds(Y_SPR_X0 - 11.0, Y_SPR_X0 + 1.0, -13.0, 13.0, up_z0 + 6.5, up_z1 - 6.5))
    body = body.cut(box_bounds(up_x0 + 3.5, cx + 19.0, -13.0, 13.0, up_z0 + 4.5, up_z1 - 4.5))
    body = body.cut(box_bounds(cx - 0.5, cx + 12.5, -13.0, 8.0, low_z1 - 0.5, up_z0 + 0.5))

    # v4r4 修复: Y 浅槽直接切深 POCKET_DEPTH_CNC (0.30 mm)，彻底消除原 ±12.20 mm 补块导致的悬空飞边
    body = body.cut(box_bounds(Y_SPR_X0 - XY_POCKET_L_MJF, Y_SPR_X0 + 0.2, -XY_POCKET_W_MJF / 2.0, XY_POCKET_W_MJF / 2.0, up_z1 - POCKET_DEPTH_CNC, up_z1 + 0.5))
    body = body.cut(box_bounds(Y_SPR_X0 - XY_POCKET_L_MJF, Y_SPR_X0 + 0.2, -XY_POCKET_W_MJF / 2.0, XY_POCKET_W_MJF / 2.0, up_z0 - 0.5, up_z0 + POCKET_DEPTH_CNC))
    hx_y = Y_SPR_X0 - 5.0
    for hy in (-XY_HOLE_PITCH / 2.0, XY_HOLE_PITCH / 2.0):
        body = cut_hole_and_nut(body, V(hx_y, hy, up_z1 + 1.0), V(0, 0, -1), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(hx_y, hy, up_z1 - 6.5))
        body = cut_hole_and_nut(body, V(hx_y, hy, up_z0 - 1.0), V(0, 0, 1), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(hx_y, hy, up_z0 + 6.5))

    body = body.cut(box_bounds(low_x0 - 0.5, low_x0 + POCKET_DEPTH_MJF, -XY_POCKET_W_MJF / 2.0, XY_POCKET_W_MJF / 2.0, low_z0 - 0.2, low_z0 + XY_POCKET_L_MJF))
    body = body.cut(box_bounds(low_x1 - POCKET_DEPTH_MJF, low_x1 + 0.5, -XY_POCKET_W_MJF / 2.0, XY_POCKET_W_MJF / 2.0, low_z0 - 0.2, low_z0 + XY_POCKET_L_MJF))
    hz_x = low_z0 + 5.0
    for hy in (-XY_HOLE_PITCH / 2.0, XY_HOLE_PITCH / 2.0):
        body = cut_hole_and_nut(body, V(low_x0 - 1.0, hy, hz_x), V(1, 0, 0), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(cx - 12.5, hy, hz_x))
        body = cut_hole_and_nut(body, V(low_x1 + 1.0, hy, hz_x), V(-1, 0, 0), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(cx + 12.5, hy, hz_x))

    zc_y = 0.5 * (up_z0 + up_z1)
    y_lock_boss = box_bounds(Y_SPR_X0 - 11.0, Y_SPR_X0 - 0.5, -12.0, -4.5, zc_y - 6.0, zc_y + 6.0)
    body = body.fuse(y_lock_boss)
    body = cut_hole_and_nut(body, V(Y_SPR_X0 - 5.5, -13.0, zc_y), V(0, 1, 0), 10.0, R_M4_CLR, HEX_M4_AF, HEX_M4_D, V(Y_SPR_X0 - 5.5, -4.5, zc_y))

    p03_zc_lock = P03_X_LOCK_Z
    x_arm_root = box_bounds(cx - 7.0, cx + 7.0, 11.5, 26.5, low_z0, low_z1)
    x_arm_down = box_bounds(cx - 6.5, cx + 6.5, 21.10, 26.5, p03_zc_lock - 5.0, low_z0 + 2.0)
    x_claw_l = box_bounds(cx - 15.5, cx - 9.5, 16.0, 26.5, p03_zc_lock - 3.5, p03_zc_lock + 4.5)
    x_claw_r = box_bounds(cx + 9.5, cx + 15.5, 16.0, 26.5, p03_zc_lock - 3.5, p03_zc_lock + 4.5)
    x_claw_bar = box_bounds(cx - 15.5, cx + 15.5, 21.10, 26.5, p03_zc_lock - 5.0, p03_zc_lock + 4.5)
    body = body.fuse(x_arm_root).fuse(x_arm_down).fuse(x_claw_l).fuse(x_claw_r).fuse(x_claw_bar)
    body = body.cut(box_bounds(cx - 2.8, cx + 2.8, 20.5, 27.5, p03_zc_lock + 5.5, low_z0 - 3.5))
    body = cut_hole_and_nut(body, V(cx, 27.5, p03_zc_lock), V(0, -1, 0), 8.0, R_M4_CLR)
    return body.removeSplitter()


def _cross_pad_solid(s_center: float, b_y_center: float, angle_deg: float, pad_n_start: float, pad_n_end: float, pad_y_w: float, pad_s_len: float = 9.6) -> Part.Shape:
    box = box_bounds(
        s_center - pad_s_len / 2.0,
        s_center + pad_s_len / 2.0,
        b_y_center - pad_y_w / 2.0,
        b_y_center + pad_y_w / 2.0,
        pad_n_start,
        pad_n_end,
    )
    box.rotate(V(0, 0, 0), V(0, 1, 0), -angle_deg)
    box.translate(PIVOT_H)
    return box


def _cut_cross_pad_details(
    shape: Part.Shape,
    s_center: float,
    b_y_center: float,
    angle_deg: float,
    pad_n_blade_face: float,
    blade_side_sign: float,
    pad_thk: float,
    pocket_depth: float,
    pocket_half_w: float,
) -> Part.Shape:
    r = math.radians(angle_deg)
    if blade_side_sign < 0:
        n0, n1 = pad_n_blade_face - 0.5, pad_n_blade_face + pocket_depth
    else:
        n0, n1 = pad_n_blade_face - pocket_depth, pad_n_blade_face + 0.5
    slot = box_bounds(s_center - 4.95, s_center + 4.95, b_y_center - pocket_half_w, b_y_center + pocket_half_w, n0, n1)
    slot.rotate(V(0, 0, 0), V(0, 1, 0), -angle_deg)
    slot.translate(PIVOT_H)
    shape = shape.cut(slot)

    e_s = V(math.cos(r), 0.0, math.sin(r))
    e_n = V(-math.sin(r), 0.0, math.cos(r))
    p_blade = PIVOT_H + e_s * s_center + V(0.0, b_y_center, 0.0) + e_n * pad_n_blade_face
    if blade_side_sign < 0:
        entry = p_blade - e_n * 2.0
        nut_face = p_blade + e_n * pad_thk
        ax = e_n
    else:
        entry = p_blade + e_n * 2.0
        nut_face = p_blade - e_n * pad_thk
        ax = e_n * (-1.0)
    return cut_hole_and_nut(shape, entry, ax, pad_thk + 4.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, nut_face)


def build_p03_floating_stage() -> Part.Shape:
    """MJF PA12 定制件 P03（保留 8×M3 + 1×M4 原有防转六角螺母槽）。"""
    cx, cz = PIVOT_H.x, PIVOT_H.z
    z0, z1 = P03_Z_BOT, P03_Z_TOP
    x0, x1 = cx - X_SPRING_SPAN / 2.0, cx + X_SPRING_SPAN / 2.0
    body = box_bounds(x0, x1, -13.6, 13.6, z0, z1)

    body = body.cut(box_bounds(cx - 12.5, cx + 12.5, -15.0, 15.0, z0 + 2.0, z1 - 2.0))
    body = body.cut(box_bounds(x0 - 0.5, x0 + POCKET_DEPTH_MJF, -XY_POCKET_W_MJF / 2.0, XY_POCKET_W_MJF / 2.0, z1 - XY_POCKET_L_MJF, z1 + 0.2))
    body = body.cut(box_bounds(x1 - POCKET_DEPTH_MJF, x1 + 0.5, -XY_POCKET_W_MJF / 2.0, XY_POCKET_W_MJF / 2.0, z1 - XY_POCKET_L_MJF, z1 + 0.2))

    hz_x = z1 - 5.0
    for hy in (-XY_HOLE_PITCH / 2.0, XY_HOLE_PITCH / 2.0):
        body = cut_hole_and_nut(body, V(x0 - 1.0, hy, hz_x), V(1, 0, 0), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(cx - 12.5, hy, hz_x))
        body = cut_hole_and_nut(body, V(x1 + 1.0, hy, hz_x), V(-1, 0, 0), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(cx + 12.5, hy, hz_x))

    x_ear = box_bounds(cx - 6.0, cx + 6.0, 13.0, 19.0, z0 + 1.5, z1)
    body = body.fuse(x_ear)
    zc_lock = P03_X_LOCK_Z
    body = cut_hole_and_nut(body, V(cx, 20.0, zc_lock), V(0, -1, 0), 8.0, R_M4_CLR, HEX_M4_AF, HEX_M4_D, V(cx, 13.0, zc_lock))

    th_ear = box_bounds(TH_LOCK_X0, TH_LOCK_X1, 6.5, 12.0, cz + 8.5, z0 + 2.5)
    th_arm = box_bounds(cx + 11.0, TH_LOCK_X1, 6.5, 13.6, z0 - 2.0, z0 + 2.5)
    body = body.fuse(th_ear).fuse(th_arm)
    th_lock_cx = 0.5 * (TH_LOCK_X0 + TH_LOCK_X1)
    body = cut_hole_and_nut(body, V(th_lock_cx, 13.0, cz + 14.0), V(0, -1, 0), 8.0, R_M4_CLR)

    pad_thk = CROSS_PAD_THK
    for sy in (-1.0, 1.0):
        p_in = _cross_pad_solid(-12.0, sy * TH_Y_INNER, -45.0, 0.0, pad_thk, 11.0)
        y0, y1 = (14.5, 23.8) if sy > 0 else (-23.8, -14.5)
        arm_in = box_bounds(cx - 17.0, cx - 10.2, y0, y1, cz + 11.5, z0 + 2.2)
        bridge_in = box_bounds(cx - 17.0, cx + 16.5, (11.2 if sy > 0 else -23.8), (23.8 if sy > 0 else -11.2), z0 - 2.5, z0 + 2.2)
        body = body.fuse(p_in).fuse(arm_in).fuse(bridge_in)

        p_out = _cross_pad_solid(+12.0, sy * TH_Y_OUTER, +45.0, 0.0, pad_thk, 11.0)
        y0o, y1o = (21.2, 30.8) if sy > 0 else (-30.8, -21.2)
        arm_out = box_bounds(cx + 10.2, cx + 17.0, y0o, y1o, cz + 11.5, z0 + 2.2)
        bridge_out = box_bounds(cx - 4.0, cx + 17.0, (20.0 if sy > 0 else -30.8), (30.8 if sy > 0 else -20.0), z0 - 2.5, z0 + 2.2)
        body = body.fuse(p_out).fuse(arm_out).fuse(bridge_out)

        ys0, ys1 = (11.2, 13.4) if sy > 0 else (-13.4, -11.2)
        stop_neg = box_bounds(cx - 12.6, cx - 8.6, ys0, ys1, cz + 3.10, z0 - 2.0)
        stop_pos = box_bounds(cx + 10.0, cx + 14.4, ys0, ys1, cz + 6.85, z0 - 2.0)
        body = body.fuse(stop_neg).fuse(stop_pos)

    body = body.removeSplitter()
    for sy in (-1.0, 1.0):
        body = _cut_cross_pad_details(body, -12.0, sy * TH_Y_INNER, -45.0, 0.0, -1.0, pad_thk, POCKET_DEPTH_MJF, TH_POCKET_W_MJF / 2.0)
        body = _cut_cross_pad_details(body, +12.0, sy * TH_Y_OUTER, +45.0, 0.0, -1.0, pad_thk, POCKET_DEPTH_MJF, TH_POCKET_W_MJF / 2.0)
    return body.removeSplitter()


def build_p04a_theta_hinge_rotor() -> Part.Shape:
    """MJF PA12 定制件 P04A（保留 5×M3 + 1×M4 原有防转六角螺母槽）。"""
    cx, cz = PIVOT_H.x, PIVOT_H.z
    parts = []
    for sy in (-1.0, 1.0):
        y0, y1 = (10.9, 13.5) if sy > 0 else (-13.5, -10.9)
        hub = Part.makeCylinder(7.6, 2.6, V(cx, y0, cz), V(0, 1, 0))
        hub = hub.cut(box_bounds(cx - 10.0, cx + 10.0, y0 - 1.0, y1 + 1.0, cz + 3.2, cz + 12.0))
        hub_boss_y0 = 13.4 if sy > 0 else -P04A_HUB_Y_OUT
        hub_boss = Part.makeCylinder(4.6, 0.90, V(cx, hub_boss_y0, cz), V(0, 1, 0))

        ang_lug = box_bounds(cx - 20.5, cx - 4.0, y0, y1, cz - 7.5, cz + 1.5)
        front_lug = box_bounds(cx + 4.0, cx + 23.0, y0, y1, cz - 4.5, cz + 5.0)
        y_in0, y_in1 = (10.9, 23.8) if sy > 0 else (-23.8, -10.9)
        wing_in = box_bounds(cx + 13.6, cx + 22.5, y_in0, y_in1, cz - 11.2, cz - 6.5)
        wing_in_riser = box_bounds(cx + 18.5, cx + 22.5, (10.9 if sy > 0 else -13.5), (13.5 if sy > 0 else -10.9), cz - 7.0, cz - 4.0)

        y_out0, y_out1 = (10.9, 30.8) if sy > 0 else (-30.8, -10.9)
        wing_out = box_bounds(cx - 19.0, cx - 10.5, y_out0, y_out1, cz - 11.0, cz - 6.5)
        p_in = _cross_pad_solid(+12.0, sy * TH_Y_INNER, -45.0, 0.0, CROSS_PAD_THK, 11.0)
        p_out = _cross_pad_solid(-12.0, sy * TH_Y_OUTER, +45.0, 0.0, CROSS_PAD_THK, 11.0)
        parts.extend([hub, hub_boss, ang_lug, front_lug, wing_in, wing_in_riser, wing_out, p_in, p_out])

    nut_boss = Part.makeCylinder(5.2, P04A_NUT_BOSS_Y - 13.4, V(cx + ARC_SCREW_DX, 13.4, cz + ARC_SCREW_DZ), V(0, 1, 0))
    parts.append(nut_boss)

    front_beam = box_bounds(cx + 18.5, TH_LOCK_X1, -13.5, 13.5, cz - 1.2, cz + 5.0)
    tongue = box_bounds(TH_LOCK_X0, TH_LOCK_X1, -4.4, 4.40, cz + 5.0, cz + 19.0)
    parts.extend([front_beam, tongue])

    body = parts[0]
    for p in parts[1:]:
        body = body.fuse(p)
    body = body.removeSplitter()

    for sy in (-1.0, 1.0):
        y_start = 10.0 if sy > 0 else -(P04A_HUB_Y_OUT + 1.0)
        body = body.cut(Part.makeCylinder(PIN_4_DIA / 2.0 + 0.01, 6.0, V(cx, y_start, cz), V(0, 1, 0)))

    body = cut_hole_and_nut(
        body, V(cx + ARC_SCREW_DX, -15.0, cz + ARC_SCREW_DZ), V(0, 1, 0), 32.0,
        R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(cx + ARC_SCREW_DX, P04A_NUT_BOSS_Y, cz + ARC_SCREW_DZ)
    )
    th_lock_cx = 0.5 * (TH_LOCK_X0 + TH_LOCK_X1)
    body = cut_hole_and_nut(
        body, V(th_lock_cx, 5.5, cz + 14.0), V(0, -1, 0), 11.0,
        R_M4_CLR, HEX_M4_AF, HEX_M4_D, V(th_lock_cx, -4.4, cz + 14.0)
    )
    body = body.cut(Part.makeCylinder(2.1, 28.5, V(cx + 9.0, -14.2, cz - 0.5), V(0, 1, 0)))

    tick = box_bounds(cx - 21.0, cx - 19.4, -14.0, -12.9, cz + ARC_SCREW_DZ - 0.40, cz + ARC_SCREW_DZ + 0.40)
    body = body.cut(tick)

    for sy in (-1.0, 1.0):
        body = _cut_cross_pad_details(body, +12.0, sy * TH_Y_INNER, -45.0, 0.0, -1.0, CROSS_PAD_THK, POCKET_DEPTH_MJF, TH_POCKET_W_MJF / 2.0)
        body = _cut_cross_pad_details(body, -12.0, sy * TH_Y_OUTER, +45.0, 0.0, -1.0, CROSS_PAD_THK, POCKET_DEPTH_MJF, TH_POCKET_W_MJF / 2.0)
    return body.removeSplitter()


def build_p04b_swivel_chalk_holder() -> Part.Shape:
    """MJF PA12 定制件 P04B（保留 1×M3 原有防转六角螺母槽）。"""
    bore_r = P04B_BORE_R
    outer_r = P04B_OUTER_R
    half_len = CLAMP_GRIP_LEN / 2.0

    sleeve = Part.makeCylinder(outer_r, CLAMP_GRIP_LEN, V(0, 0, -half_len), V(0, 0, 1))
    clamp_ear = box_bounds(7.0, 15.2, P04B_EAR_Y0, P04B_EAR_Y1, -7.5, 3.5)
    sleeve = sleeve.fuse(clamp_ear)

    for sy in (-1.0, 1.0):
        y0, y1 = (7.4, 10.6) if sy > 0 else (-10.6, -7.4)
        cheek = Part.makeCylinder(7.6, y1 - y0, V(0, y0, 0), V(0, 1, 0))
        sleeve = sleeve.fuse(cheek)

    ang_s_deg = math.degrees(math.atan2(ARC_SCREW_DZ, ARC_SCREW_DX))
    phi_min = ang_s_deg - THETA_SWEEP_MAX - 2.0
    phi_max = ang_s_deg - THETA_SWEEP_MIN + 2.0
    a0 = math.radians(phi_min - 8.5)
    a1 = math.radians(phi_max + 8.5)
    r_fan_out = P04B_FAN_OUT_R

    def _make_fan_arc(y_start: float, y_thick: float, rad0: float, rad1: float, ang0: float, ang1: float) -> Part.Shape:
        angm = 0.5 * (ang0 + ang1)
        pi0 = V(rad0 * math.cos(ang0), y_start, rad0 * math.sin(ang0))
        pim = V(rad0 * math.cos(angm), y_start, rad0 * math.sin(angm))
        pi1 = V(rad0 * math.cos(ang1), y_start, rad0 * math.sin(ang1))
        po0 = V(rad1 * math.cos(ang0), y_start, rad1 * math.sin(ang0))
        pom = V(rad1 * math.cos(angm), y_start, rad1 * math.sin(angm))
        po1 = V(rad1 * math.cos(ang1), y_start, rad1 * math.sin(ang1))
        w = Part.Wire([
            Part.makeLine(pi0, po0),
            Part.Arc(po0, pom, po1).toShape(),
            Part.makeLine(po1, pi1),
            Part.Arc(pi1, pim, pi0).toShape(),
        ])
        return Part.Face(w).extrude(V(0, y_thick, 0))

    fan_l = _make_fan_arc(-10.6, 3.0, 7.6, r_fan_out, a0, a1)
    fan_r = _make_fan_arc(7.6, 3.0, 7.6, r_fan_out, a0, a1)
    rib_a = _make_fan_arc(-7.8, 15.6, 11.0, r_fan_out, a0, math.radians(phi_min - 2.8))
    rib_b = _make_fan_arc(-7.8, 15.6, 11.0, r_fan_out, math.radians(phi_max + 2.8), a1)
    body = sleeve.fuse(fan_l).fuse(fan_r).fuse(rib_a).fuse(rib_b).removeSplitter()

    sr_in, sr_out = ARC_R - 1.65, ARC_R + 1.65
    s0, s1 = math.radians(phi_min), math.radians(phi_max)
    smid = 0.5 * (s0 + s1)
    slot_wire = Part.Wire([
        Part.Arc(V(sr_out * math.cos(s0), -12.0, sr_out * math.sin(s0)),
                 V(sr_out * math.cos(smid), -12.0, sr_out * math.sin(smid)),
                 V(sr_out * math.cos(s1), -12.0, sr_out * math.sin(s1))).toShape(),
        Part.Arc(V(sr_out * math.cos(s1), -12.0, sr_out * math.sin(s1)),
                 V(ARC_R * math.cos(s1) - 1.65 * math.sin(s1), -12.0, ARC_R * math.sin(s1) + 1.65 * math.cos(s1)),
                 V(sr_in * math.cos(s1), -12.0, sr_in * math.sin(s1))).toShape(),
        Part.Arc(V(sr_in * math.cos(s1), -12.0, sr_in * math.sin(s1)),
                 V(sr_in * math.cos(smid), -12.0, sr_in * math.sin(smid)),
                 V(sr_in * math.cos(s0), -12.0, sr_in * math.sin(s0))).toShape(),
        Part.Arc(V(sr_in * math.cos(s0), -12.0, sr_in * math.sin(s0)),
                 V(ARC_R * math.cos(s0) + 1.65 * math.sin(s0), -12.0, ARC_R * math.sin(s0) - 1.65 * math.cos(s0)),
                 V(sr_out * math.cos(s0), -12.0, sr_out * math.sin(s0))).toShape(),
    ])
    body = body.cut(Part.Face(slot_wire).extrude(V(0, 24.0, 0)))

    lr_in, lr_out = 9.8, ARC_R - 3.2
    ls0, ls1 = math.radians(phi_min + 6.0), math.radians(phi_max - 6.0)
    lmid = 0.5 * (ls0 + ls1)
    l_wire = Part.Wire([
        Part.Arc(V(lr_out * math.cos(ls0), -12.0, lr_out * math.sin(ls0)),
                 V(lr_out * math.cos(lmid), -12.0, lr_out * math.sin(lmid)),
                 V(lr_out * math.cos(ls1), -12.0, lr_out * math.sin(ls1))).toShape(),
        Part.makeLine(V(lr_out * math.cos(ls1), -12.0, lr_out * math.sin(ls1)),
                      V(lr_in * math.cos(ls1), -12.0, lr_in * math.sin(ls1))),
        Part.Arc(V(lr_in * math.cos(ls1), -12.0, lr_in * math.sin(ls1)),
                 V(lr_in * math.cos(lmid), -12.0, lr_in * math.sin(lmid)),
                 V(lr_in * math.cos(ls0), -12.0, lr_in * math.sin(ls0))).toShape(),
        Part.makeLine(V(lr_in * math.cos(ls0), -12.0, lr_in * math.sin(ls0)),
                      V(lr_out * math.cos(ls0), -12.0, lr_out * math.sin(ls0))),
    ])
    body = body.cut(Part.Face(l_wire).extrude(V(0, 24.0, 0)))

    for th_mark in (-25.0, -15.0, -10.0, -5.0, 0.0, 30.0, 42.5):
        pm = math.radians(ang_s_deg - th_mark)
        mk = box_bounds(r_fan_out - P04B_TICK_DEPTH, r_fan_out + 0.5, -10.9, -10.1, -0.35, 0.35)
        mk.rotate(V(0, 0, 0), V(0, 1, 0), -math.degrees(pm))
        body = body.cut(mk)

    body = body.cut(Part.makeCylinder(bore_r, CLAMP_GRIP_LEN + 4.0, V(0, 0, -half_len - 2.0), V(0, 0, 1)))
    body = body.cut(Part.makeCylinder(P04B_CB_R, 2.2, V(0, 0, -half_len - 1.0), V(0, 0, 1)))
    body = body.cut(box_bounds(0.0, 16.0, -0.80, 0.80, -half_len - 1.5, half_len + 1.5))

    body = cut_hole_and_nut(body, V(P04B_CLAMP_X, P04B_EAR_Y0 - 1.0, P04B_CLAMP_Z), V(0, 1, 0), 12.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(P04B_CLAMP_X, P04B_EAR_Y1, P04B_CLAMP_Z))

    body = body.cut(Part.makeCylinder(PIN_4_DIA / 2.0 + 0.04, 3.4, V(0, 8.2, 0), V(0, 1, 0)))
    body = body.cut(Part.makeCylinder(PIN_4_DIA / 2.0 + 0.04, 3.4, V(0, -11.6, 0), V(0, 1, 0)))
    return body.removeSplitter()


def build_collet(inner_d_front: float, inner_d_rear: float, rear_stop: bool = False) -> Part.Shape:
    od_r = COLLET_OD_R
    flange_r = COLLET_FLANGE_R
    flange_h = COLLET_FLANGE_H
    grip_tot_h = CLAMP_GRIP_LEN + flange_h + (0.05 if rear_stop else 0.0)
    tot_h = grip_tot_h + (1.50 if rear_stop else 0.0)

    sleeve = Part.makeCylinder(od_r, tot_h, V(0, 0, 0), V(0, 0, 1))
    flange = Part.makeCylinder(flange_r, flange_h, V(0, 0, 0), V(0, 0, 1))
    part = sleeve.fuse(flange)

    r_f = inner_d_front / 2.0
    r_r = inner_d_rear / 2.0
    if abs(r_f - r_r) < 1e-4:
        bore = Part.makeCylinder(r_f, tot_h + 2.0, V(0, 0, -1.0), V(0, 0, 1))
        part = part.cut(bore)
    else:
        slope = (r_r - r_f) / grip_tot_h
        r_m1 = r_f - slope * 1.0
        bore = Part.makeCone(r_m1, r_r, grip_tot_h + 1.0, V(0, 0, -1.0), V(0, 0, 1))
        part = part.cut(bore)
        if rear_stop:
            part = part.cut(Part.makeCylinder(3.0, 4.0, V(0, 0, grip_tot_h - 1.0), V(0, 0, 1)))

    part = part.cut(box_bounds(0.0, 9.0, -0.75, 0.75, -1.0, tot_h + 1.0))
    for deg in (90.0, 180.0, 270.0):
        slot = Part.makeBox(9.0, 0.90, tot_h + 1.0, V(0.0, -0.45, 3.0))
        slot.rotate(V(0, 0, 0), V(0, 0, 1), deg)
        part = part.cut(slot)
    return part.removeSplitter()


def build_p05_clamp_plate_xy() -> Part.Shape:
    verts, holes = _rect_plate_geometry(XY_PAD_W, XY_PAD_L, 1.5, [(-XY_HOLE_PITCH / 2.0, 0.0, R_M3_CLR), (XY_HOLE_PITCH / 2.0, 0.0, R_M3_CLR)])
    return _extrude_from_poly(verts, holes, PLATE_THK)


def build_p06_clamp_plate_theta() -> Part.Shape:
    verts, holes = _rect_plate_geometry(TH_PAD_W, TH_PAD_L, 1.2, [(0.0, 0.0, R_M3_CLR)])
    return _extrude_from_poly(verts, holes, PLATE_THK)


def build_p07_lock_u_shim() -> Part.Shape:
    verts, holes = _u_shim_geometry()
    return _extrude_from_poly(verts, holes, SHIM_THK)


# =============================================================================
# 6. 平面片簧/压板/垫片 + 装配定位
# =============================================================================
def build_laser_items() -> dict:
    blade_specs = [
        ("S01_blade_X_routeA_SUS301EH_0p15mm_qty4", TX_A, *_dogbone_blade_geometry(LX_EFF, BX_A, XY_PAD_L, XY_PAD_W, 1.5, 1.5, 0.5, [(-(LX_EFF / 2 + 5.0), -8.0), (-(LX_EFF / 2 + 5.0), 8.0), (LX_EFF / 2 + 5.0, -8.0), (LX_EFF / 2 + 5.0, 8.0)]), 4, "SUS301-EH 全硬不锈钢 0.15mm (±0.005, 轧向沿X)", "光化学蚀刻/叠片慢走丝(严禁普通激光)", f"路线A X向片簧 (b={BX_A:.2f}mm, COMSOL目标 kx=150.9 N/m, 2用2备)"),
        ("S02_blade_Y_routeA_SUS301EH_0p50mm_qty4", TY_A, *_dogbone_blade_geometry(LY_EFF, BY_A, XY_PAD_L, XY_PAD_W, 1.5, 1.5, 0.5, [(-(LY_EFF / 2 + 5.0), -8.0), (-(LY_EFF / 2 + 5.0), 8.0), (LY_EFF / 2 + 5.0, -8.0), (LY_EFF / 2 + 5.0, 8.0)]), 4, "SUS301-EH 全硬不锈钢 0.50mm (±0.005, 轧向沿X)", "慢走丝/光化学蚀刻/氮气精切(去毛刺)", f"首件路线B复用&路线A Y向片簧 (b={BY_A:.2f}mm, COMSOL目标 ky=6185.8 N/m, 2用2备)"),
        ("S03_blade_theta_routeA_SUS301EH_0p20mm_qty6", TTH_A, *_dogbone_blade_geometry(LTH_EFF, BTH_A_ONE, TH_PAD_L, TH_PAD_W, 1.0, 1.2, 0.5, [(-(LTH_EFF / 2 + 4.5), 0.0), (LTH_EFF / 2 + 4.5, 0.0)]), 6, "SUS301-EH 全硬不锈钢 0.20mm (±0.005, 轧向沿X)", "光化学蚀刻/叠片慢走丝(严禁普通激光)", f"路线A θ交叉片簧 (b={BTH_A_ONE:.2f}mm, COMSOL目标 kθ=0.1839 N·m/rad, 4用2备)"),
        ("S04_blade_X_routeB_SUS301EH_0p15mm_qty6", TX_B, *_dogbone_blade_geometry(LX_EFF, BX_B, XY_PAD_L, XY_PAD_W, 1.5, 1.5, 0.5, [(-(LX_EFF / 2 + 5.0), -8.0), (-(LX_EFF / 2 + 5.0), 8.0), (LX_EFF / 2 + 5.0, -8.0), (LX_EFF / 2 + 5.0, 8.0)]), 6, "SUS301-EH 全硬不锈钢 0.15mm (±0.005, 轧向沿X)", "光化学蚀刻/叠片慢走丝(严禁普通激光)", f"首件路线B X向片簧 (b={BX_B:.2f}mm, COMSOL目标 kx=220.0 N/m, 2用4备)"),
        ("S05_blade_Y_routeB_SUS301EH_0p30mm_qty4", TY_B, *_dogbone_blade_geometry(LY_EFF, BY_B, XY_PAD_L, XY_PAD_W, 1.5, 1.5, 0.5, [(-(LY_EFF / 2 + 5.0), -8.0), (-(LY_EFF / 2 + 5.0), 8.0), (LY_EFF / 2 + 5.0, -8.0), (LY_EFF / 2 + 5.0, 8.0)]), 4, "SUS301-EH 全硬不锈钢 0.30mm (±0.005, 轧向沿X)", "慢走丝/光化学蚀刻/氮气精切(去毛刺)", f"路线B 软Y向备用片簧 (b={BY_B:.2f}mm, COMSOL目标 ky=1200.0 N/m, 2用2备)"),
        ("S06_blade_theta_routeB_SUS301EH_0p15mm_qty8", TTH_B, *_dogbone_blade_geometry(LTH_EFF, BTH_B_ONE, TH_PAD_L, TH_PAD_W, 1.0, 1.2, 0.5, [(-(LTH_EFF / 2 + 4.5), 0.0), (LTH_EFF / 2 + 4.5, 0.0)]), 8, "SUS301-EH 全硬不锈钢 0.15mm (±0.005, 轧向沿X)", "光化学蚀刻/叠片慢走丝(严禁普通激光)", f"首件路线B θ交叉片簧 (b={BTH_B_ONE:.2f}mm, COMSOL目标 kθ=0.0554 N·m/rad, 4用4备)"),
    ]
    plate_specs = [
        ("H01_clamp_plate_XY_6061T6_2p0mm_qty12", PLATE_THK, *_rect_plate_geometry(XY_PAD_W, XY_PAD_L, 1.5, [(-8.0, 0.0, R_M3_CLR), (8.0, 0.0, R_M3_CLR)]), 12, "6061-T6 铝合金 2.0mm", "精密激光/线切割/CNC(去毛刺)", "X/Y通用轻量化高刚度压板 (2.00mm, 1.20g, 8用4备)"),
        ("H02_clamp_plate_theta_6061T6_2p0mm_qty12", PLATE_THK, *_rect_plate_geometry(TH_PAD_W, TH_PAD_L, 1.2, [(0.0, 0.0, R_M3_CLR)]), 12, "6061-T6 铝合金 2.0mm", "微连接精密激光/叠片线切割(彻底去毛刺)", "θ交叉轻量化高刚度压板 (9×9×2.00mm, 0.39g, 8用4备)"),
        ("H03_lock_u_shim_304SS_2p0mm_qty6", SHIM_THK, *_u_shim_geometry(), 6, "304 不锈钢 2.0mm (实测厚1.95-2.00mm)", "精密光纤激光/线切割(全周倒钝去毛刺)", "三轴快插锁止垫片 (配2.10mm槽, R0.5导向口, 3用3备)"),
    ]
    out = {}
    for target_dir, folder_tag, specs in [
        (DIR_04_BLADES, "04_etch_edm_sus301_blades", blade_specs),
        (DIR_05_PLATES, "05_laser_edm_plates_shims", plate_specs),
    ]:
        for stem, thk, verts, holes, qty, mat, proc, desc in specs:
            dxf_path = os.path.join(target_dir, f"{stem}.dxf")
            step_path = os.path.join(target_dir, f"{stem}.step")
            write_clean_dxf(dxf_path, verts, holes)
            solid = _extrude_from_poly(verts, holes, thk)
            solid.exportStep(step_path)
            out[stem] = {
                "shape": solid,
                "thickness": thk,
                "qty": qty,
                "material": mat,
                "process": proc,
                "desc": desc,
                "folder": folder_tag,
                "dxf": dxf_path,
                "step": step_path,
            }
    return out


def assemble_configuration(
    mode: str,
    laser_items: dict,
    p04b_local: Part.Shape,
    collet_local: Part.Shape,
    p05: Part.Shape,
    p06: Part.Shape,
    p07: Part.Shape,
) -> dict:
    cx, cz = PIVOT_H.x, PIVOT_H.z
    if mode == "routeB_G2a":
        sx_key = "S04_blade_X_routeB_SUS301EH_0p15mm_qty6"
        sy_key = "S02_blade_Y_routeA_SUS301EH_0p50mm_qty4"
        sth_key = "S06_blade_theta_routeB_SUS301EH_0p15mm_qty8"
        theta_deg = THETA_B_DEG
        tx, ty, tth = TX_B, TY_A, TTH_B
        chalk_asm = Part.makeCone(G2A_D_TIP / 2.0, G2A_D_TAIL / 2.0, G2A_LEN_TOT, TIP_CENTER_B, U_CHALK_B)
    else:
        sx_key = "S01_blade_X_routeA_SUS301EH_0p15mm_qty4"
        sy_key = "S02_blade_Y_routeA_SUS301EH_0p50mm_qty4"
        sth_key = "S03_blade_theta_routeA_SUS301EH_0p20mm_qty6"
        theta_deg = THETA_A_DEG
        tx, ty, tth = TX_A, TY_A, TTH_A
        tip_center_a = PIVOT_H - U_CHALK_A * L_PIVOT_TO_TIP_A
        chalk_asm = Part.makeCylinder(CHALK_DIA_NOM / 2.0, CHALK_LEN_NOM, tip_center_a, U_CHALK_A)

    sx_shp = laser_items[sx_key]["shape"]
    sy_shp = laser_items[sy_key]["shape"]
    sth_shp = laser_items[sth_key]["shape"]

    blades, plates = [], []

    # 1) X 向双平行片簧
    z_xmid = 0.5 * (P03_Z_TOP + P02_Z_BOT)
    for sx, n_dir in [(-X_SPRING_SPAN / 2.0, -1.0), (X_SPRING_SPAN / 2.0, 1.0)]:
        b = sx_shp.copy()
        b.rotate(V(0, 0, 0), V(0, 1, 0), -90.0)
        x_face = cx + sx - n_dir * (POCKET_DEPTH_MJF - 0.02)
        if n_dir < 0:
            b.translate(V(x_face, 0.0, z_xmid))
        else:
            b.translate(V(x_face + tx, 0.0, z_xmid))
        blades.append(b)
        for z_pl in (P02_Z_BOT + 5.0, P03_Z_TOP - 5.0):
            pl = p05.copy()
            pl.rotate(V(0, 0, 0), V(0, 0, 1), 90.0)
            pl.rotate(V(0, 0, 0), V(0, 1, 0), -90.0)
            if n_dir < 0:
                pl.translate(V(x_face - tx - 0.02, 0.0, z_pl))
            else:
                pl.translate(V(x_face + tx + PLATE_THK + 0.02, 0.0, z_pl))
            plates.append(pl)

    # 2) Y 向双平行片簧 (P01 与 P02 Y 槽严格共面 0.30 mm)
    x_ymid = 0.5 * (Y_SPR_X0 + Y_SPR_X1)
    for z_face, n_dir in [(P02_Y_Z_BOT, -1.0), (P02_Y_Z_TOP, 1.0)]:
        b = sy_shp.copy()
        z_seat = z_face - n_dir * (POCKET_DEPTH_CNC - 0.02)
        if n_dir < 0:
            b.translate(V(x_ymid, 0.0, z_seat - ty))
        else:
            b.translate(V(x_ymid, 0.0, z_seat))
        blades.append(b)
        for x_pl in (Y_SPR_X0 - 5.0, Y_SPR_X1 + 5.0):
            pl = p05.copy()
            pl.rotate(V(0, 0, 0), V(0, 0, 1), 90.0)
            if n_dir < 0:
                pl.translate(V(x_pl, 0.0, z_seat - ty - PLATE_THK - 0.02))
            else:
                pl.translate(V(x_pl, 0.0, z_seat + ty + 0.02))
            plates.append(pl)

    # 3) 4 片 θ 对称交叉片簧 + 8 块 6061-T6 压板
    for sy in (-1.0, 1.0):
        for y_cen, ang_d in [(sy * TH_Y_INNER, -45.0), (sy * TH_Y_OUTER, +45.0)]:
            b = sth_shp.copy()
            b.translate(V(0.0, y_cen, (POCKET_DEPTH_MJF - 0.02) - tth))
            b.rotate(V(0, 0, 0), V(0, 1, 0), -ang_d)
            b.translate(PIVOT_H)
            blades.append(b)
            for s_end in (-12.0, 12.0):
                pl = p06.copy()
                pl.translate(V(s_end, y_cen, (POCKET_DEPTH_MJF - 0.02) - tth - PLATE_THK - 0.02))
                pl.rotate(V(0, 0, 0), V(0, 1, 0), -ang_d)
                pl.translate(PIVOT_H)
                plates.append(pl)

    # 4) 3 枚通用 2.00 mm U 型锁止垫片居中于 2.10 mm 间隙中
    shims = []
    zc_y = 0.5 * (P02_Y_Z_BOT + P02_Y_Z_TOP)
    sh_y = p07.copy()
    sh_y.rotate(V(0, 0, 0), V(1, 0, 0), 90.0)
    sh_y.translate(V(Y_SPR_X0 - 5.5, -12.05, zc_y))
    shims.append(sh_y)

    sh_x = p07.copy()
    sh_x.rotate(V(0, 0, 0), V(1, 0, 0), 90.0)
    sh_x.translate(V(cx, 21.05, P03_X_LOCK_Z))
    shims.append(sh_x)

    sh_th = p07.copy()
    sh_th.rotate(V(0, 0, 0), V(0, 0, 1), -90.0)
    sh_th.rotate(V(0, 0, 0), V(1, 0, 0), 90.0)
    sh_th.translate(V(0.5 * (TH_LOCK_X0 + TH_LOCK_X1), 6.45, cz + 14.0))
    shims.append(sh_th)

    # 5) P04B + 衬套旋转定位
    p04b_asm = p04b_local.copy()
    p04b_asm.rotate(V(0, 0, 0), V(0, 1, 0), -theta_deg)
    p04b_asm.translate(PIVOT_H)

    collet_asm = collet_local.copy()
    collet_asm.translate(V(0, 0, -CLAMP_GRIP_LEN / 2.0 - COLLET_FLANGE_H - 0.02))
    collet_asm.rotate(V(0, 0, 0), V(0, 1, 0), -theta_deg)
    collet_asm.translate(PIVOT_H)

    return {
        "blades": Part.makeCompound(blades),
        "plates": Part.makeCompound(plates),
        "shims": Part.makeCompound(shims),
        "p04b_asm": p04b_asm,
        "collet_asm": collet_asm,
        "chalk_asm": chalk_asm,
    }


# =============================================================================
# 7. 主生成流程、分工艺目录导出、BOM 与模型报告
# =============================================================================
def _build_and_save_assembly(
    doc_name: str,
    fcstd_path: str,
    step_path: str,
    static_objs: dict,
    asm_hw: dict,
    collet_name: str,
    collet_label: str,
    blades_name: str,
    blades_label: str,
    chalk_name: str,
    chalk_label: str,
) -> None:
    doc = App.newDocument(doc_name)

    def add_obj(name, label, shape):
        obj = doc.addObject("Part::Feature", name)
        obj.Label = label
        obj.Shape = shape
        return obj

    add_obj("AluminumFrameGantry", "01_2020铝型材底框与龙门架", static_objs["frame"])
    add_obj("LinearStageDrive", "02_直线导轨与同步带驱动", static_objs["rails"])
    add_obj("StageCarriage", "03_铝制滑板", static_objs["carriage"])
    add_obj("BlackboardSample", "04_可换黑板试样_400x120x6", static_objs["blackboard"])
    add_obj("P08_CornerClamps", "05_MJF_P08_黑板四角侧压夹码x4", static_objs["corner_clamps"])
    add_obj("P00_GantryZAdapter", "06_PETG_P00_龙门Z台转接座_4xM3热熔", static_objs["p00"])
    add_obj("P09_ZColumnSpacer", "07_PETG_P09_Z轴十字接柱_4xM3热熔", static_objs["p09"])
    add_obj("ZMicroStage", "08_LZ40_Z向微调台", static_objs["z_stage"])
    add_obj("P10A_LoadCellTopSpacer", "09_PA12_P10A_传感器垫高块", static_objs["p10a"])
    add_obj("LoadCell10N", "10_10N平行梁测力传感器", static_objs["loadcell"])
    add_obj("P01_FlexureBase", "11_PETG_P01_柔度模块固定基座_4xM3热熔", static_objs["p01"])
    add_obj("P02_MidBridge", "12_MJF_P02_轻量化YX正交过渡块", static_objs["p02"])
    add_obj("P03_FloatingStage", "13_MJF_P03_轻量化XTheta浮动载台", static_objs["p03"])
    add_obj("P04A_ThetaRotor", "14_MJF_P04A_轻量化交叉片簧动座", static_objs["p04a"])
    add_obj("P04B_SwivelHolder", "15_MJF_P04B_双颊中空调角夹持体", asm_hw["p04b_asm"])
    add_obj(collet_name, collet_label, asm_hw["collet_asm"])
    add_obj(blades_name, blades_label, asm_hw["blades"])
    add_obj("ClampPlatesXYTheta", "18_6061T6减重压板H01_H02全套", asm_hw["plates"])
    add_obj("P07_LockUShims", "19_304SS快插锁止垫片H03x3", asm_hw["shims"])
    add_obj(chalk_name, chalk_label, asm_hw["chalk_asm"])

    doc.recompute()
    doc.saveAs(fcstd_path)
    all_objs = [o for o in doc.Objects if hasattr(o, "Shape")]
    Part.export(all_objs, step_path)
    App.closeDocument(doc_name)


def main():
    p08_local = build_p08_blackboard_corner_clamp()
    frame_shape = build_frame_and_gantry()
    stage_dict = build_linear_stage_and_board(p08_local)
    p00_adapter = build_p00_gantry_z_adapter()
    p09_col = build_p09_z_column_spacer()
    p10a_spacer = build_p10a_loadcell_top_spacer()
    p10b_bypass = build_p10b_loadcell_rigid_bypass()
    z_dict = build_z_stage_and_loadcell()

    p01_base = build_p01_flexure_base()

    p02_mid = build_p02_mid_bridge()
    # v4r4: Y 浅槽已在 build_p02_mid_bridge() 中直接切至 POCKET_DEPTH_CNC (0.30 mm)，严禁再用 ±12.20 mm 补块!

    p03_float = build_p03_floating_stage()
    p04a_rotor = build_p04a_theta_hinge_rotor()
    p04b_local = build_p04b_swivel_chalk_holder()
    p04c_local = build_collet(10.35, 11.00, rear_stop=True)
    p04d_local = build_collet(7.15, 7.15, rear_stop=False)
    p04e_local = build_collet(10.15, 10.15, rear_stop=False)
    p05_local = build_p05_clamp_plate_xy()
    p06_local = build_p06_clamp_plate_theta()
    p07_local = build_p07_lock_u_shim()

    laser_items = build_laser_items()

    asm_b = assemble_configuration("routeB_G2a", laser_items, p04b_local, p04c_local, p05_local, p06_local, p07_local)
    asm_a = assemble_configuration("routeA_ref", laser_items, p04b_local, p04d_local, p05_local, p06_local, p07_local)

    static_objs = {
        "frame": frame_shape,
        "rails": stage_dict["rails_and_drive"],
        "carriage": stage_dict["carriage"],
        "blackboard": stage_dict["blackboard"],
        "corner_clamps": stage_dict["corner_clamps"],
        "p00": p00_adapter,
        "p09": p09_col,
        "z_stage": z_dict["z_stage"],
        "p10a": p10a_spacer,
        "loadcell": z_dict["loadcell"],
        "p01": p01_base,
        "p02": p02_mid,
        "p03": p03_float,
        "p04a": p04a_rotor,
    }

    _build_and_save_assembly(
        "ChalkApparatusV4R4_RouteB",
        os.path.join(OUT_DIR, "chalk_apparatus_v4r4_routeB_G2a.FCStd"),
        os.path.join(ASM_DIR, "chalk_apparatus_v4r4_routeB_G2a.step"),
        static_objs,
        asm_b,
        "P04C_ColletConeG2a",
        "16_SLA_P04C_实测圆锥粉笔G2a开口衬套",
        "SpringBladesRouteB_S02",
        "17_蚀刻SUS301EH片簧组_首件路线BS04S02S06",
        "ChalkStick_G2a",
        "20_实测圆锥粉笔G2a_8p19to10p85_m5deg",
    )

    _build_and_save_assembly(
        "ChalkApparatusV4R4_RouteA",
        os.path.join(OUT_DIR, "chalk_apparatus_v4r4_routeA_ref.FCStd"),
        os.path.join(ASM_DIR, "chalk_apparatus_v4r4_routeA_ref.step"),
        static_objs,
        asm_a,
        "P04D_ColletCyl7mm",
        "16_SLA_P04D_7mm圆柱开口衬套",
        "SpringBladesRouteA",
        "17_蚀刻SUS301EH片簧组_路线AS01S02S03",
        "ChalkStick_7mm",
        "20_名义圆柱粉笔_D7x100_L80_42p5deg",
    )

    # 五大工艺分组导出（01_heatset_petg_pa12 同步输出 .step 与 .stl）
    heatset_specs = [
        ("P00_gantry_z_adapter", p00_adapter, V(1, 0, 0), 180.0, 1, "FDM PETG / PA12 SLS + 4×M3热熔螺母", "PETG (≥5壁/80%填充) 或 PA12 SLS", "必选主件", "龙门横梁转接座(底面25×25 4×Ø4.00×8.00盲孔热熔M3×6×OD4.2 + M5×16)"),
        ("P01_flexure_base_mount", p01_base, V(1, 0, 0), 0.0, 1, "FDM PETG / PA12 SLS + 4×M3热熔螺母", "PETG (≥5壁/80%填充) 或 PA12 SLS", "必选主件", "固定基座(Y槽放宽24.6×10.4×0.30/4×Ø4.00×9.20盲孔热熔/取消左窗留7.6mm实心层/-Z扳手槽)"),
        ("P09_z_column_spacer", p09_col, V(1, 0, 0), 0.0, 1, "FDM PETG / PA12 SLS + 底面4×M3热熔螺母", "PETG (≥5壁/80%填充) 或 PA12 SLS", "必选主件", "Z轴十字接柱(下法兰扩42×42, 32×32 4×Ø4.00通孔热熔M3×6×OD4.2, 孔壁3.00mm)"),
        ("P10A_loadcell_top_spacer", p10a_spacer, V(1, 0, 0), 0.0, 1, "PA12 SLS/MJF (或高填充PETG, 全光孔)", "PA12 SLS/MJF (推荐) 或 PETG", "必选主件", "10N传感器垫块(40×40×7.0/32×32接LZ40/2×Ø8.2沉头+2.5mm让位槽, 无需热熔)"),
        ("P10B_loadcell_rigid_bypass", p10b_bypass, V(1, 0, 0), 0.0, 1, "FDM PETG / PA12 SLS + 2×M4阶梯热熔螺母", "PETG (≥5壁/80%填充) 或 PA12 SLS", "必选主件", "等高旁路桥(83.5×40×19.72/左脚27×20 2×阶梯孔下Ø4.3×2+上Ø5.0×8热熔M4×8×OD5.3)"),
    ]
    mjf_specs = [
        ("P02_flexure_mid_bridge", p02_mid, V(1, 0, 0), 180.0, 1, "HP MJF 尼龙粉末烧结", "MJF PA12 (暗灰/黑)", "必选主件", "Y-X正交过渡块(保留8×M3+1×M4防转六角螺母槽)"),
        ("P03_flexure_floating_stage", p03_float, V(1, 0, 0), 180.0, 1, "HP MJF 尼龙粉末烧结", "MJF PA12 (暗灰/黑)", "必选主件", "X-θ浮动载台(保留8×M3+1×M4防转六角螺母槽)"),
        ("P04A_theta_hinge_rotor", p04a_rotor, V(1, 0, 0), 180.0, 1, "HP MJF 尼龙粉末烧结", "MJF PA12 (暗灰/黑)", "必选主件", "交叉片簧动座(保留5×M3+1×M4防转六角螺母槽)"),
        ("P04B_swivel_chalk_holder", p04b_local, V(1, 0, 0), 0.0, 2, "HP MJF 尼龙粉末烧结 (1用1备)", "MJF PA12 (暗灰/黑)", "必选主件", "调角夹持体(保留1×M3防转六角螺母槽)"),
        ("P08_blackboard_corner_clamp", p08_local, V(1, 0, 0), 0.0, 4, "HP MJF 尼龙粉末烧结", "MJF PA12 (暗灰/黑)", "必选主件", "黑板四角侧压夹码(5.50mm台阶负间隙压紧)"),
    ]
    sla_specs = [
        ("P04C_collet_taper_8to11mm", p04c_local, V(1, 0, 0), 0.0, 2, "工业级 SLA 垂直打印(禁水平摆)", "韧性尼龙树脂 (Somos Taurus/UTR-8100)", "必选主件(首件)", "G2a圆锥衬套(Ø13.8/壁>=1.4mm/4槽全通尾端)"),
        ("P04D_collet_cyl_7mm", p04d_local, V(1, 0, 0), 0.0, 2, "工业级 SLA 垂直打印", "韧性尼龙树脂 (Somos Taurus/UTR-8100)", "必选主件", "Ø7.0mm圆柱弹性衬套(Ø13.8外径/4槽全通)"),
        ("P04E_collet_cyl_10mm", p04e_local, V(1, 0, 0), 0.0, 2, "工业级 SLA 垂直打印", "韧性尼龙树脂 (Somos Taurus/UTR-8100)", "必选主件", "Ø10.0mm圆柱弹性衬套(Ø13.8外径/4槽全通)"),
    ]
    backup_specs = [
        ("P05_clamp_plate_XY", p05_local, V(1, 0, 0), 0.0, 8, "塑料备选(与H01互斥，默认不下)", "PETG/PA12", "互斥备选(与H01二选一)", "X/Y片簧塑料备用压板(2.0mm)"),
        ("P06_clamp_plate_theta", p06_local, V(1, 0, 0), 0.0, 8, "塑料备选(与H02互斥，默认不下)", "PETG/PA12", "互斥备选(与H02二选一)", "θ片簧塑料备用压板(2.0mm)"),
        ("P07_lock_u_shim_2mm", p07_local, V(1, 0, 0), 0.0, 4, "塑料备选(与H03互斥，默认不下)", "PETG/PA12", "互斥备选(与H03二选一)", "2.00mm U型锁止垫片塑料备用"),
    ]

    part_metrics = {}
    backup_metrics = {}
    bom_rows = []

    def _export_group(specs_list, out_sub_dir, folder_tag, vendor_group, rho, cat_name, write_stl, target_dict, is_backup=False):
        for stem, shp_raw, r_ax, r_deg, qty, proc, mat, status_tag, desc in specs_list:
            shp = center_flat_on_z0(shp_raw, r_ax, r_deg)
            step_p = os.path.join(out_sub_dir, f"{stem}.step")
            shp.exportStep(step_p)
            m = Mesh.Mesh(shp.tessellate(0.03))
            if write_stl:
                m.write(os.path.join(out_sub_dir, f"{stem}.stl"))
            vol = float(shp.Volume)
            bb = shp.BoundBox
            rho_use = RHO_PA12 if stem.startswith("P10A") and rho == RHO_PETG else rho
            target_dict[stem] = {
                "valid": bool(shp.isValid()),
                "solids": len(shp.Solids),
                "zmin_mm": round(bb.ZMin, 5),
                "volume_mm3": round(vol, 2),
                "est_mass_g": round(vol * rho_use, 2),
                "material": mat,
                "process": proc,
                "bbox_mm": [round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)],
                "mesh_solid": bool(m.isSolid()),
                "mesh_nonmanifolds": bool(m.hasNonManifolds()),
            }
            if not is_backup:
                file_ref = f"{folder_tag}/{stem}.step" + (" (.stl)" if write_stl else "")
                bom_rows.append([
                    stem.split("_")[0], stem, cat_name, vendor_group, proc, mat, str(qty),
                    status_tag, f"{bb.XLength:.1f}×{bb.YLength:.1f}×{bb.ZLength:.1f} mm",
                    file_ref, desc
                ])

    _export_group(heatset_specs, DIR_01_HEATSET, "01_heatset_petg_pa12", "厂家A_3D打印热熔件", RHO_PETG, "热熔螺母结构件", True, part_metrics)
    _export_group(mjf_specs, DIR_02_MJF, "02_mjf_pa12", "厂家B_HP_MJF尼龙", RHO_PA12, "MJF轻量化运动件", True, part_metrics)
    _export_group(sla_specs, DIR_03_SLA, "03_sla_tough_resin", "厂家C_精密SLA树脂", RHO_SLA, "SLA精密配合件", True, part_metrics)
    _export_group(backup_specs, BACKUP_3D_DIR, "optional_3d_backup", "隔离备份(不下发)", RHO_PLA, "塑料备选件(已隔离)", True, backup_metrics, is_backup=True)

    laser_status = {
        "S01_blade_X_routeA_SUS301EH_0p15mm_qty4": ("厂家D_光化学蚀刻/慢走丝", "可选对比(路线A, 2用2备)"),
        "S02_blade_Y_routeA_SUS301EH_0p50mm_qty4": ("厂家D_光化学蚀刻/慢走丝", "首件必选(路线B复用+路线A, 2用2备)"),
        "S03_blade_theta_routeA_SUS301EH_0p20mm_qty6": ("厂家D_光化学蚀刻/慢走丝", "可选对比(路线A, 4用2备)"),
        "S04_blade_X_routeB_SUS301EH_0p15mm_qty6": ("厂家D_光化学蚀刻/慢走丝", "首件必选(路线B, 2用4备)"),
        "S05_blade_Y_routeB_SUS301EH_0p30mm_qty4": ("厂家D_光化学蚀刻/慢走丝", "可选对比(路线B软Y, 2用2备)"),
        "S06_blade_theta_routeB_SUS301EH_0p15mm_qty8": ("厂家D_光化学蚀刻/慢走丝", "首件必选(路线B, 4用4备)"),
        "H01_clamp_plate_XY_6061T6_2p0mm_qty12": ("厂家E_精密板材激光/线切割", "首件必选(互斥组1:取代P05, 8用4备)"),
        "H02_clamp_plate_theta_6061T6_2p0mm_qty12": ("厂家E_精密板材激光/线切割", "首件必选(互斥组2:取代P06, 8用4备)"),
        "H03_lock_u_shim_304SS_2p0mm_qty6": ("厂家E_精密板材激光/线切割", "首件必选(互斥组3:取代P07, 3用3备)"),
    }
    for stem, info in laser_items.items():
        shp = info["shape"]
        bb = shp.BoundBox
        vgrp, st_tag = laser_status[stem]
        cat = "薄片精密弹性件" if stem.startswith("S") else "刚性金属平板件"
        bom_rows.append([
            stem.split("_")[0], stem, cat, vgrp, info["process"],
            info["material"], str(info["qty"]), st_tag,
            f"{bb.XLength:.1f}×{bb.YLength:.1f}×{info['thickness']:.2f} mm",
            f"{info['folder']}/{stem}.dxf (.step)", info["desc"]
        ])

    for stem, shp_raw, r_ax, r_deg, qty, proc, mat, status_tag, desc in backup_specs:
        meta = backup_metrics[stem]
        bx, by, bz = meta["bbox_mm"]
        bom_rows.append([
            stem.split("_")[0], stem, "塑料备选件(已隔离)", "隔离备份(不下发)", proc, mat, f"0 (备选{qty})",
            status_tag, f"{bx:.1f}×{by:.1f}×{bz:.1f} mm",
            f"optional_3d_backup/{stem}.step (.stl)", desc
        ])

    std_items = [
        ["STD-01", "2020欧标铝型材与角码(含M5×16)", "标准件", "淘宝/五金标准件", "型材切割发货", "6063-T5铝 / 304SS", "1批", "首件必选", "600×2, 390×2, 220×1, 180×4 mm; M5×16(×4)", "—", "含L型角码×12, M5船型螺母×34, M5×10(×30)配角码 + M5×16(×4)锁P00"],
        ["STD-02", "直线光轴滑台+GT2同步带驱动", "标准件", "淘宝/五金标准件", "成品采购", "光轴/NEMA17", "1套", "首件必选", "Ø10×520×2, 42步进+GT2带", "—", "有效匀速行程≥300 mm，支持0.005~0.60 m/s"],
        ["STD-03", "RUNJIA LZ40 Z向手动微调台", "标准件", "淘宝/五金标准件", "成品采购", "铝合金", "1台", "首件必选", "40×40×36~46 mm (10 mm行程)", "—", "倒装(底3-Ø3.5朝上接P09热熔螺母, 顶9-M3深6朝下32×32接P10A/B)"],
        ["STD-04", "10 N平行梁测力传感器 + ADS1256高速采集", "标准件", "淘宝/五金标准件", "成品采购", "铝合金/DAQ", "1套", "档位1必选(稳滑)", "80×12.7×12.7 mm (≥200-1000 S/s)", "—", "严禁用80SPS HX711测动态/黏滑；档位2改换P10B刚性旁路+48kHz录音+960fps"],
        ["STD-05", "M3内六角圆柱头螺钉(DIN912)", "标准紧固件", "淘宝/五金标准件", "标准盒装", "304不锈钢", "1盒", "首件必选", "M3×10(×24), M3×12(×28), M3×30(×4), M3×35(×4)", "—", "含M3标准六角螺母×60(供P02/P03/P04A/P04B防转螺母槽); M3×10/12长度直接兼容v4r3热熔螺母"],
        ["STD-06", "M4内六角圆柱头螺钉(DIN912)", "标准紧固件", "淘宝/五金标准件", "标准盒装", "304不锈钢", "1盒", "首件必选", "M4×14(×4), M4×18(×8), M4×25(×4)", "—", "含M4标准六角螺母×16(供P02/P03/P04A); M4×25从P01底向上锁入P10B热熔螺母"],
        ["STD-07", "Ø4×6 mm 圆柱定位销(GB/T119)", "标准紧固件", "淘宝/五金标准件", "标准采购", "304不锈钢", "4颗", "首件必选", "Ø4.0×6.0 mm", "—", "装于P04A/P04B左右枢轴孔(总座深6.10mm，2用2备)"],
        ["STD-08", "滚花铜热熔螺母套装 (极细外径型)", "标准紧固件", "淘宝/五金标准件", "标准盒装", "H59黄铜", "1批(用14)", "首件必选(v4r3新增)", "M3×6×OD4.2 (用12/买25) + M4×8×OD5.3 (用2/买10)", "—", "P00底面×4, P01 Y槽×4, P09下法兰×4均用M3×6×OD4.2(Ø4.00孔); P10B左脚×2用M4×8×OD5.3(Ø5.00阶梯孔)"],
    ]
    bom_rows.extend(std_items)

    bom_path = os.path.join(OUT_DIR, "BOM_and_Order_List.csv")
    with open(bom_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["代号", "文件名/物料名称", "类别", "发厂分组", "加工/采购方式", "推荐材料", "数量", "采购状态与互斥组", "外形尺寸", "发厂文件路径", "工程说明与接口备注"])
        w.writerows(bom_rows)

    viz_groups = {
        "frame": frame_shape,
        "rails": stage_dict["rails_and_drive"],
        "carriage": stage_dict["carriage"],
        "blackboard": stage_dict["blackboard"],
        "p08_clamps": stage_dict["corner_clamps"],
        "p00_adapter": p00_adapter,
        "p09_col": p09_col,
        "z_stage": z_dict["z_stage"],
        "p10a_spacer": p10a_spacer,
        "loadcell": z_dict["loadcell"],
        "p10b_bypass": p10b_bypass,
        "p01_base": p01_base,
        "p02_mid": p02_mid,
        "p03_float": p03_float,
        "p04a_rotor": p04a_rotor,
        "p04b_holder": asm_b["p04b_asm"],
        "p04c_collet": asm_b["collet_asm"],
        "plates": asm_b["plates"],
        "springs": asm_b["blades"],
        "shims": asm_b["shims"],
        "chalk": asm_b["chalk_asm"],
    }
    for gname, gshp in viz_groups.items():
        Mesh.Mesh(gshp.tessellate(0.10)).write(os.path.join(VIZ_DIR, f"{gname}.stl"))

    heatset_inserts_spec = [
        {
            "group_id": "HS-P00",
            "part": "P00",
            "insert_ids": ["H00-1", "H00-2", "H00-3", "H00-4"],
            "model": "M3×6×OD4.2",
            "qty": 4,
            "pilot_bore_mm": "Ø4.00 × 深 8.00 (盲孔)",
            "positions_local_mm": ["(-12.5, -12.5, Z_bot)", "(+12.5, -12.5, Z_bot)", "(-12.5, +12.5, Z_bot)", "(+12.5, +12.5, Z_bot)"],
            "pitch_mm": "25.0 × 25.0 (居中于 48×48 底面，边距 11.50)",
            "press_in_direction": "自底面(装配态朝下/打印态朝上)垂直压入至齐平",
            "paired_bolt": "M3×12 (×4，自 P09 上法兰向上锁入，螺纹咬合 4.98 mm，孔底余隙 3.02 mm)",
            "design_min_wall_mm": 9.50,
            "design_roof_wall_mm": 8.00,
        },
        {
            "group_id": "HS-P01",
            "part": "P01",
            "insert_ids": ["H01-T1", "H01-T2", "H01-B1", "H01-B2"],
            "model": "M3×6×OD4.2",
            "qty": 4,
            "pilot_bore_mm": "Ø4.00 × 深 9.20 (自 0.30 mm Y浅槽底计深 8.90 mm 盲孔)",
            "positions_local_mm": [
                "(x0+5.0, -8.0, Z_top-0.30)", "(x0+5.0, +8.0, Z_top-0.30)",
                "(x0+5.0, -8.0, Z_bot+0.30)", "(x0+5.0, +8.0, Z_bot+0.30)",
            ],
            "pitch_mm": "Y向孔距 16.0，距主体左端面 5.00，上下各 2 孔",
            "press_in_direction": "分别自 +Z / -Z Y片簧浅槽底面垂直压入（螺母端面略低于槽底 0.10 mm）",
            "paired_bolt": "M3×10 (×4，穿过 H01 2.0 mm + S02 0.5 mm 压紧，孔底防顶底余隙 1.40 mm)",
            "design_min_wall_mm": 3.00,
            "design_solid_core_wall_mm": 7.60,
        },
        {
            "group_id": "HS-P09",
            "part": "P09",
            "insert_ids": ["H09-1", "H09-2", "H09-3", "H09-4"],
            "model": "M3×6×OD4.2",
            "qty": 4,
            "pilot_bore_mm": "Ø4.00 × 通 7.00 (42×42×7.0 下法兰四角)",
            "positions_local_mm": ["(-16.0, -16.0, Z_bot)", "(+16.0, -16.0, Z_bot)", "(-16.0, +16.0, Z_bot)", "(+16.0, +16.0, Z_bot)"],
            "pitch_mm": "32.0 × 32.0 (距 42×42 四外边各 5.00)",
            "press_in_direction": "自下法兰底面(Z_bot)向上垂直压入至齐平，顶部留 1.00 mm 溢料缓冲",
            "paired_bolt": "M3×12 (×3/4，自倒装 LZ40 底座 3-Ø3.5 孔向上锁入，咬合 6.00 mm)",
            "design_min_wall_mm": 3.00,
        },
        {
            "group_id": "HS-P10B",
            "part": "P10B",
            "insert_ids": ["H10B-1", "H10B-2"],
            "model": "M4×8×OD5.3",
            "qty": 2,
            "pilot_bore_mm": "防拉脱阶梯孔：下 2.00 mm 为 Ø4.30 过孔止推台阶 + 上 8.00 mm 为 Ø5.00 热熔孔",
            "positions_local_mm": ["(mx-7.5, 0.0, Z_top_foot)", "(mx+7.5, 0.0, Z_top_foot)"],
            "pitch_mm": "15.0 (Y居中，27×20×10.0 左脚距 -X/+X 端面各 6.00)",
            "press_in_direction": "自左脚顶面(Z0+10.0)向下垂直压入，直至抵住 Z0+2.00 mm 止推台阶",
            "paired_bolt": "M4×25 (×2，自 P01 底部 -Z 扳手槽向上穿过 16.52 mm 锁入，拉紧止推台阶，咬合 6.48 mm)",
            "design_min_wall_mm": 3.50,
            "design_shoulder_mm": 2.00,
        },
    ]

    report = {
        "freecad_version": ".".join(App.Version()[:3]),
        "design_version": "chalk-apparatus-v4r4-vendor-ready",
        "primary_configuration": "Route B (S04/S06 SUS301-EH COMSOL-calibrated) + S02 (6185.8 N/m) + G2a cone chalk (-5.0 deg, P04C SLA)",
        "process_material_summary": {
            "01_heatset_petg_pa12": "P00, P01, P09, P10A, P10B (FDM PETG / PA12 SLS; 14处热熔螺母, P01 Y槽24.6×10.4, 盲孔深9.2, 无左窗)",
            "02_mjf_pa12": "P02, P03, P04A, P04B, P08 (HP MJF PA12, ±0.15 mm; P02无飞边, P03/P04A十字座0.80mm双侧导唇)",
            "03_sla_tough_resin": "P04C, P04D, P04E (工业级 SLA 韧性尼龙树脂, ±0.06 mm)",
            "04_etch_edm_sus301_blades": "S01..S06 (严格R12闭合POLYLINE DXF + STEP, 外角倒圆, COMSOL 6.4校准宽度, 含备品)",
            "05_laser_edm_plates_shims": "H01, H02 (6061-T6 2.0mm ×12) & H03 (304SS 1.95-2.00mm ×6, R0.5导向U口)",
        },
        "spring_widths_mm": {
            "S01_BX_A": BX_A, "S02_BY_A": BY_A, "S03_BTH_A_ONE": BTH_A_ONE,
            "S04_BX_B": BX_B, "S05_BY_B": BY_B, "S06_BTH_B_ONE": BTH_B_ONE,
        },
        "heatset_inserts_summary": {
            "total_inserts": 14,
            "M3x6xOD4p2_qty": 12,
            "M4x8xOD5p3_qty": 2,
            "hex_nut_pockets_preserved": 25,
        },
        "heatset_inserts_spec": heatset_inserts_spec,
        "key_coordinates_mm": {
            "chalk_tip_center_G2a_m5deg": [round(TIP_CENTER_B.x, 3), round(TIP_CENTER_B.y, 3), round(TIP_CENTER_B.z, 3)],
            "clamp_pivot_H": [round(PIVOT_H.x, 3), round(PIVOT_H.y, 3), round(PIVOT_H.z, 3)],
            "routeA_vs_routeB_z_stage_delta_mm": round(DELTA_Z_A, 3),
            "blackboard_top_Z": BOARD_TOP_Z,
            "gantry_X": round(GANTRY_X, 3),
            "p10a_thickness_mm": P10A_THK,
            "p09_height_mm": round(P09_Z_TOP - P09_Z_BOT, 2),
            "p09_bot_flange_w_mm": P09_BOT_FLANGE_W,
            "p10b_left_foot_len_mm": 2.0 * P10B_LEFT_FOOT_HALF_X,
            "p00_p09_hole_pitch_mm": P00_P09_PITCH,
            "lz40_hole_pitch_mm": LZ40_PITCH,
            "plate_thickness_mm": PLATE_THK,
            "shim_thickness_mm": SHIM_THK,
            "shim_air_gap_mm": SHIM_GAP,
            "theta_sweep_range_deg": [THETA_SWEEP_MIN, THETA_SWEEP_MAX],
        },
        "theoretical_stiffness": calc_stiffness(),
        "parts_metrics": part_metrics,
        "optional_backup_metrics": backup_metrics,
        "dxfs_count": len(laser_items),
        "bom_csv": "BOM_and_Order_List.csv",
    }
    with open(os.path.join(OUT_DIR, "model_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("=== v4r4 发厂就绪级 CAD 建模生成完成 ===")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
