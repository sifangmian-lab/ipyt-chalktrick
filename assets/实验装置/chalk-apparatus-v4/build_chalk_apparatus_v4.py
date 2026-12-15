# -*- coding: utf-8 -*-
"""
粉笔虚线（IYPT Chalk Trick）v4 双模式实验装置 — v4 首件试制级 CAD 建模脚本
================================================================================
依据阶段性严谨性评审（第 10、12、13、14、15 项）与 P1 动力学/采集链审计，
在完全保留 chalk-clamp-v1 / chalk-apparatus-v2 / chalk-apparatus-v3 历史归档的前提下，
新建独立目录 chalk-apparatus-v4，完成以下系统级工程与力学重构：
  1. 主装配默认切换为 P1 可落地首件方案：路线 B (S04/S06) + 复用 S02 (6180 N/m) Y 片簧
     + 实测圆锥粉笔 G2a (Ø8.185~10.845 mm, L_tot=78.54 mm, L_out=60.54 mm, θ0=-5.0°)；
     同步生成参考装配 routeA_ref (Ø7.0×100 mm, L_out=80.0 mm, θ0=+42.5°, S01/S02/S03)。
  2. P04C 内锥衬套精确重构（消除 Part.makeCone 起点偏移误差 + 尾部 1.50 mm 限深挡肩与 Ø6.0 顶出孔）；
     P04B 调角弧槽扩展至 -30°~+55°（覆盖路线 B 全部负倾角周期窗），并采用双颊中空减重扇区。
  3. 实质性轻量化：P02 腹板/颈部/锁臂贯穿减重、P03 跨骑桥减重、P04A/P04B 减重、
     H01/H02 改用 1.50 mm 304SS 压板（减重 25%）；P03/P04A 补齐真实 ±8.5° θ 机械过载限位。
  4. 补齐 Z 轴全链路缺失实体：修正 P01 完整 4×LZ40 孔；新增 P09_z_column_spacer 接柱、
     P10A_loadcell_top_spacer 垫块、P10B_loadcell_rigid_bypass 等高刚性旁路桥（供档位 2 避开 91.9 Hz 传感器共振）。
  5. 三轴锁止空气间隙增至 2.10 mm（配 2.00 mm H03 304SS 垫片，单边 0.05 mm 滑配合吸收 PA12 ±0.15 mm 公差）。
  6. 物理隔离 optional_3d_backup/ (P05/P06/P07 塑料备用) 与 manufacturing_3d_parts/ (13 件实际 3D 打印件)，
     杜绝发厂误重复下单，并更新 BOM 与分层采集链规范。

运行方式：
  $env:APPDATA = $env:TEMP; $env:USERPROFILE = $env:TEMP
  & "C:\\Program Files\\FreeCAD 1.1\\bin\\python.exe" -u -X utf8 assets/实验装置/chalk-apparatus-v4/build_chalk_apparatus_v4.py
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
PARTS_3D_DIR = os.path.join(OUT_DIR, "manufacturing_3d_parts")
BACKUP_3D_DIR = os.path.join(OUT_DIR, "optional_3d_backup")
LASER_DXF_DIR = os.path.join(OUT_DIR, "manufacturing_laser_dxf")
ASM_DIR = os.path.join(OUT_DIR, "assembly")
VIZ_DIR = os.path.join(OUT_DIR, "_viz_stl")
for _d in (PARTS_3D_DIR, BACKUP_3D_DIR, LASER_DXF_DIR, ASM_DIR, VIZ_DIR):
    os.makedirs(_d, exist_ok=True)

E_SPRING = 206e9          # 65Mn / SUS301 弹簧钢弹性模量 (Pa)
RHO_PLA = 1.24e-3         # g/mm^3
RHO_PA12 = 1.01e-3        # g/mm^3 (SLS 黑色尼龙 PA12)
RHO_SS = 7.93e-3          # g/mm^3 (304 / 65Mn 钢)

# 粉笔几何规格
# 主配置：实测圆锥粉笔 G2a (大头 Ø10.845, 小头 Ø8.185, 整支 78.54 mm, 夹持 18.0 mm, 外伸 60.54 mm)
G2A_D_TIP = 8.185
G2A_D_TAIL = 10.845
G2A_LEN_TOT = 78.54
G2A_STICKOUT = 60.54
CLAMP_GRIP_LEN = 18.0
THETA_B_DEG = -5.0        # 首件路线 B + S02 推荐倾角

# 参考配置：v4 名义圆柱粉笔 (Ø7.0 × 100.0 mm, 外伸 80.0 mm, 倾角 +42.5°)
CHALK_DIA_NOM = 7.0
CHALK_LEN_NOM = 100.0
CHALK_STICKOUT_NOM = 80.0
THETA_A_DEG = 42.5

BOARD_TOP_Z = 52.0
TIP_CLEAR_Z = 0.02        # 0.02 mm 微间隙确保布尔求交严格 < 1e-3 mm^3

# 黑板与机架基准
FRAME_LEN = 600.0
FRAME_WID = 220.0
PROFILE_SZ = 20.0
GANTRY_H = 390.0          # 龙门立柱高度 (Z: 20 -> 410 mm)
BOARD_LEN = 400.0
BOARD_WID = 120.0
BOARD_THK = 6.0

# 紧固件与防转螺母沉孔标准尺寸（适配 SLS PA12 ±0.15 mm 公差）
R_M3_CLR = 1.625          # Ø3.25 mm
R_M4_CLR = 2.10           # Ø4.20 mm
R_M5_CLR = 2.65           # Ø5.30 mm
R_M6_CLR = 3.10           # Ø6.20 mm
HEX_M3_AF = 5.80
HEX_M3_D = 2.80
HEX_M4_AF = 7.35
HEX_M4_D = 3.60
HEX_M6_AF = 10.35
HEX_M6_D = 5.50
PIN_4_DIA = 4.00

# 弹簧钢片与压板规格（v4 减重：H01/H02 改 1.50 mm 304SS）
LX_EFF = 48.0
BX_A, TX_A = 12.0, 0.15   # 路线 A X 向
BX_B, TX_B = 17.5, 0.15   # 路线 B X 向 (kx = 220.0 N/m)
X_SPRING_SPAN = 38.0

LY_EFF = 50.0
BY_A, TY_A = 15.0, 0.50   # 路线 A Y 向 & 路线 B 推荐复用 S02 (ky = 6180.0 N/m)
BY_B, TY_B = 13.5, 0.30   # 路线 B 软 Y 向备用 (ky = 1201.4 N/m)
Y_SPRING_SPAN = 26.0

LTH_EFF = 15.0
BTH_A_ONE, TTH_A = 5.0, 0.20   # 路线 A θ 向 (0.1831 N·m/rad)
BTH_B_ONE, TTH_B = 3.6, 0.15   # 路线 B θ 向 (0.0556 N·m/rad)
TH_Y_INNER = 19.0
TH_Y_OUTER = 26.0

XY_PAD_W = 24.0
XY_PAD_L = 10.0
XY_HOLE_PITCH = 16.0
TH_PAD_W = 9.0
TH_PAD_L = 9.0
PLATE_THK = 1.50          # v4 减重：压板由 2.00 mm 减至 1.50 mm 304SS
POCKET_DEPTH = 0.30

SHIM_THK = 2.00           # H03 304SS 锁止 U 型垫片厚度
SHIM_GAP = 2.10           # v4 防卡死：三轴锁止空气间隙由 2.00 增至 2.10 mm (名义单边 0.05 mm 滑配)

# 关键装配基准坐标 PIVOT_H（以主配置 G2a @ -5.0° 在黑板 Z=52.0 接触切点定位）
TH_B_RAD = math.radians(THETA_B_DEG)
U_CHALK_B = V(-math.sin(TH_B_RAD), 0.0, math.cos(TH_B_RAD))
L_PIVOT_TO_TIP_B = G2A_STICKOUT + CLAMP_GRIP_LEN / 2.0  # 69.54 mm
TIP_CENTER_B = V(
    -26.0,
    0.0,
    BOARD_TOP_Z + TIP_CLEAR_Z + (G2A_D_TIP / 2.0) * abs(math.sin(TH_B_RAD)),
)
PIVOT_H = TIP_CENTER_B + U_CHALK_B * L_PIVOT_TO_TIP_B
# 校核：PIVOT_H ≈ (-19.94, 0.0, 121.65) mm

# 参考配置 routeA_ref (@ +42.5°, Ø7×100, L_out=80.0)：通过 LZ40 Z 微调台向下行程实现触板
# 为使几何绝对准确，routeA_ref 计算相对于标准机架 Z 下调 DELTA_Z_A，并使 Z 链可动部分跟随或校核在行程内
TH_A_RAD = math.radians(THETA_A_DEG)
U_CHALK_A = V(-math.sin(TH_A_RAD), 0.0, math.cos(TH_A_RAD))
L_PIVOT_TO_TIP_A = CHALK_STICKOUT_NOM + CLAMP_GRIP_LEN / 2.0  # 89.0 mm
DZ_TIP_A_BELOW_H = L_PIVOT_TO_TIP_A * math.cos(TH_A_RAD) + (CHALK_DIA_NOM / 2.0) * math.sin(TH_A_RAD)
DZ_TIP_B_BELOW_H = L_PIVOT_TO_TIP_B * math.cos(TH_B_RAD) + (G2A_D_TIP / 2.0) * abs(math.sin(TH_B_RAD))
DELTA_Z_A = DZ_TIP_B_BELOW_H - DZ_TIP_A_BELOW_H  # 约 +1.65 mm（LZ40 行程 ±6.5 mm 内）

# 相对于 PIVOT_H 的核心机构参数
ARC_SCREW_DX = -16.50
ARC_SCREW_DZ = -3.00
ARC_R = math.hypot(ARC_SCREW_DX, ARC_SCREW_DZ)  # 16.771 mm
THETA_SWEEP_MIN = -30.0   # v4 扩展至 -30° ~ +55°
THETA_SWEEP_MAX = 55.0

P03_Z_BOT = PIVOT_H.z + 23.0
P03_Z_TOP = P03_Z_BOT + 15.0        # dz = +38.0

P02_Z_BOT = P03_Z_TOP + LX_EFF      # dz = +86.0
P02_X_CLAMP_H = 12.0
P02_Y_Z_BOT = P02_Z_BOT + 20.0      # dz = +106.0
P02_Y_Z_TOP = P02_Y_Z_BOT + Y_SPRING_SPAN  # dz = +132.0
Y_SPR_X0 = PIVOT_H.x + 34.0
Y_SPR_X1 = Y_SPR_X0 + LY_EFF

P01_X0 = Y_SPR_X1
P01_X_LEN = 46.0                    # v4 加长至 46 mm 完整容纳 4×LZ40 25×25 mm 安装孔
P01_Z_BOT = P02_Y_Z_BOT
P01_Z_TOP = P02_Y_Z_TOP
P01_LC_BOSS_Z = P01_Z_TOP + 6.0
P01_LC_MOUNT_X = P01_X0 + 27.5      # 受力端孔中心 X

LC_LEN = 80.0
LC_WID = 12.7
LC_H = 12.7
LC_PITCH = 15.0
LC_ARM_SPAN = 50.0
GANTRY_X = P01_LC_MOUNT_X + LC_ARM_SPAN

ZSTAGE_W = 40.0
ZSTAGE_H = 40.0
GANTRY_BEAM_BOT_Z = 20.0 + GANTRY_H # 410.0 mm

# Z 轴连接链高度精确锚定
LC_Z_BOT = P01_LC_BOSS_Z + 0.02
LC_Z_TOP = LC_Z_BOT + LC_H
P10A_Z_BOT = LC_Z_TOP + 0.02
P10A_THK = 5.00
P10A_Z_TOP = P10A_Z_BOT + P10A_THK
ZS_Z_BOT = P10A_Z_TOP + 0.02
ZS_Z_TOP = ZS_Z_BOT + ZSTAGE_H
P00_Z_TOP = GANTRY_BEAM_BOT_Z - 0.02
P00_THK = 16.0
P00_Z_BOT = P00_Z_TOP - P00_THK
P09_Z_BOT = ZS_Z_TOP + 0.02
P09_Z_TOP = P00_Z_BOT - 0.02


def calc_stiffness() -> dict:
    """按固支-引导双平行片簧与四片对称交叉片簧公式计算理论刚度。"""
    def _k_par(b_mm, t_mm, l_mm):
        return 2.0 * E_SPRING * (b_mm * 1e-3) * (t_mm * 1e-3) ** 3 / (l_mm * 1e-3) ** 3

    def _k_cross(b_one_mm, t_mm, l_mm):
        b_tot = 2.0 * b_one_mm
        return E_SPRING * (b_tot * 1e-3) * (t_mm * 1e-3) ** 3 / (6.0 * (l_mm * 1e-3))

    return {
        "route_B_S02_primary": {
            "kx_N_per_m": round(_k_par(BX_B, TX_B, LX_EFF), 3),
            "ky_N_per_m": round(_k_par(BY_A, TY_A, LY_EFF), 3),
            "ktheta_Nm_per_rad": round(_k_cross(BTH_B_ONE, TTH_B, LTH_EFF), 4),
        },
        "route_B_S05_soft": {
            "kx_N_per_m": round(_k_par(BX_B, TX_B, LX_EFF), 3),
            "ky_N_per_m": round(_k_par(BY_B, TY_B, LY_EFF), 3),
            "ktheta_Nm_per_rad": round(_k_cross(BTH_B_ONE, TTH_B, LTH_EFF), 4),
        },
        "route_A": {
            "kx_N_per_m": round(_k_par(BX_A, TX_A, LX_EFF), 3),
            "ky_N_per_m": round(_k_par(BY_A, TY_A, LY_EFF), 3),
            "ktheta_Nm_per_rad": round(_k_cross(BTH_A_ONE, TTH_A, LTH_EFF), 4),
        },
    }


# =============================================================================
# 2. 几何辅助与防转螺母沉孔工具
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
# 3. 纯净 2D 轮廓生成器（同步驱动 STEP 与 1:1 激光切割 DXF）
# =============================================================================
def _dogbone_blade_geometry(l_eff: float, b_work: float, pad_l: float, pad_w: float, fillet_r: float, hole_xs: list[tuple[float, float]]):
    hx = l_eff / 2.0 + pad_l
    hw_pad = pad_w / 2.0
    hw_work = b_work / 2.0
    xs_neck = l_eff / 2.0
    r = min(fillet_r, (pad_w - b_work) / 2.0 - 0.05, pad_l - 0.5)
    r = max(r, 0.2)

    segs = [
        ("LINE", (-hx, -hw_pad), (-hx, hw_pad)),
        ("LINE", (-hx, hw_pad), (-xs_neck, hw_pad)),
        ("LINE", (-xs_neck, hw_pad), (-xs_neck, hw_work + r)),
        ("ARC", (-xs_neck + r, hw_work + r), r, 180.0, 270.0, (-xs_neck, hw_work + r), (-xs_neck + r, hw_work)),
        ("LINE", (-xs_neck + r, hw_work), (xs_neck - r, hw_work)),
        ("ARC", (xs_neck - r, hw_work + r), r, 270.0, 360.0, (xs_neck - r, hw_work), (xs_neck, hw_work + r)),
        ("LINE", (xs_neck, hw_work + r), (xs_neck, hw_pad)),
        ("LINE", (xs_neck, hw_pad), (hx, hw_pad)),
        ("LINE", (hx, hw_pad), (hx, -hw_pad)),
        ("LINE", (hx, -hw_pad), (xs_neck, -hw_pad)),
        ("LINE", (xs_neck, -hw_pad), (xs_neck, -hw_work - r)),
        ("ARC", (xs_neck - r, -hw_work - r), r, 0.0, 90.0, (xs_neck, -hw_work - r), (xs_neck - r, -hw_work)),
        ("LINE", (xs_neck - r, -hw_work), (-xs_neck + r, -hw_work)),
        ("ARC", (-xs_neck + r, -hw_work - r), r, 90.0, 180.0, (-xs_neck + r, -hw_work), (-xs_neck, -hw_work - r)),
        ("LINE", (-xs_neck, -hw_work - r), (-xs_neck, -hw_pad)),
        ("LINE", (-xs_neck, -hw_pad), (-hx, -hw_pad)),
    ]
    holes = [(cx, cy, R_M3_CLR) for cx, cy in hole_xs]
    return segs, holes


def _rect_plate_geometry(w_x: float, w_y: float, r_corner: float, holes: list[tuple[float, float, float]]):
    hx, hy = w_x / 2.0, w_y / 2.0
    r = r_corner
    segs = [
        ("LINE", (-hx + r, -hy), (hx - r, -hy)),
        ("ARC", (hx - r, -hy + r), r, 270.0, 360.0, (hx - r, -hy), (hx, -hy + r)),
        ("LINE", (hx, -hy + r), (hx, hy - r)),
        ("ARC", (hx - r, hy - r), r, 0.0, 90.0, (hx, hy - r), (hx - r, hy)),
        ("LINE", (hx - r, hy), (-hx + r, hy)),
        ("ARC", (-hx + r, hy - r), r, 90.0, 180.0, (-hx + r, hy), (-hx, hy - r)),
        ("LINE", (-hx, hy - r), (-hx, -hy + r)),
        ("ARC", (-hx + r, -hy + r), r, 180.0, 270.0, (-hx, -hy + r), (-hx + r, -hy)),
    ]
    return segs, holes


def _u_shim_geometry():
    slot_hw = 2.15
    hx = 7.0
    y_bot = -6.5
    y_top = 10.5
    r_c = 1.5
    segs = [
        ("LINE", (-hx + r_c, y_bot), (-slot_hw, y_bot)),
        ("LINE", (-slot_hw, y_bot), (-slot_hw, 0.0)),
        ("ARC", (0.0, 0.0), slot_hw, 0.0, 180.0, (slot_hw, 0.0), (-slot_hw, 0.0)),
        ("LINE", (slot_hw, 0.0), (slot_hw, y_bot)),
        ("LINE", (slot_hw, y_bot), (hx - r_c, y_bot)),
        ("ARC", (hx - r_c, y_bot + r_c), r_c, 270.0, 360.0, (hx - r_c, y_bot), (hx, y_bot + r_c)),
        ("LINE", (hx, y_bot + r_c), (hx, y_top - r_c)),
        ("ARC", (hx - r_c, y_top - r_c), r_c, 0.0, 90.0, (hx, y_top - r_c), (hx - r_c, y_top)),
        ("LINE", (hx - r_c, y_top), (-hx + r_c, y_top)),
        ("ARC", (-hx + r_c, y_top - r_c), r_c, 90.0, 180.0, (-hx + r_c, y_top), (-hx, y_top - r_c)),
        ("LINE", (-hx, y_top - r_c), (-hx, y_bot + r_c)),
        ("ARC", (-hx + r_c, y_bot + r_c), r_c, 180.0, 270.0, (-hx, y_bot + r_c), (-hx + r_c, y_bot)),
    ]
    holes = [(0.0, 6.8, 1.75)]
    return segs, holes


def _extrude_from_2d(segs, holes, thickness: float) -> Part.Shape:
    edges = []
    for item in segs:
        if item[0] == "LINE":
            _, p0, p1 = item
            edges.append(Part.makeLine(V(p0[0], p0[1], 0.0), V(p1[0], p1[1], 0.0)))
        elif item[0] == "ARC":
            _, (cx, cy), r, a0, a1, _, _ = item
            amid = math.radians(0.5 * (a0 + a1))
            a0r, a1r = math.radians(a0), math.radians(a1)
            p_start = V(cx + r * math.cos(a0r), cy + r * math.sin(a0r), 0.0)
            p_mid = V(cx + r * math.cos(amid), cy + r * math.sin(amid), 0.0)
            p_end = V(cx + r * math.cos(a1r), cy + r * math.sin(a1r), 0.0)
            edges.append(Part.Arc(p_start, p_mid, p_end).toShape())
    sorted_groups = Part.sortEdges(edges)
    if len(sorted_groups) != 1:
        raise ValueError(f"2D 轮廓未能形成单一闭合线环: {len(sorted_groups)}")
    outer_wire = Part.Wire(sorted_groups[0])
    face = Part.Face(outer_wire)
    solid = face.extrude(V(0, 0, thickness))
    for hx, hy, hr in holes:
        solid = solid.cut(Part.makeCylinder(hr, thickness + 2.0, V(hx, hy, -1.0), V(0, 0, 1)))
    return solid.removeSplitter()


def write_clean_dxf(path: str, segs, holes) -> None:
    lines = [
        "0", "SECTION",
        "2", "HEADER",
        "9", "$ACADVER", "1", "AC1009",
        "9", "$INSUNITS", "70", "4",
        "0", "ENDSEC",
        "0", "SECTION",
        "2", "TABLES",
        "0", "TABLE", "2", "LAYER", "70", "2",
        "0", "LAYER", "2", "CUT_OUTER", "70", "0", "62", "7", "6", "CONTINUOUS",
        "0", "LAYER", "2", "CUT_HOLES", "70", "0", "62", "1", "6", "CONTINUOUS",
        "0", "ENDTAB",
        "0", "ENDSEC",
        "0", "SECTION",
        "2", "ENTITIES",
    ]
    for item in segs:
        if item[0] == "LINE":
            _, p0, p1 = item
            lines.extend([
                "0", "LINE", "8", "CUT_OUTER",
                "10", f"{p0[0]:.6f}", "20", f"{p0[1]:.6f}", "30", "0.0",
                "11", f"{p1[0]:.6f}", "21", f"{p1[1]:.6f}", "31", "0.0",
            ])
        elif item[0] == "ARC":
            _, (cx, cy), r, a0, a1, _, _ = item
            lines.extend([
                "0", "ARC", "8", "CUT_OUTER",
                "10", f"{cx:.6f}", "20", f"{cy:.6f}", "30", "0.0",
                "40", f"{r:.6f}",
                "50", f"{a0:.6f}", "51", f"{a1:.6f}",
            ])
    for hx, hy, hr in holes:
        lines.extend([
            "0", "CIRCLE", "8", "CUT_HOLES",
            "10", f"{hx:.6f}", "20", f"{hy:.6f}", "30", "0.0",
            "40", f"{hr:.6f}",
        ])
    lines.extend(["0", "ENDSEC", "0", "EOF"])
    with open(path, "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


# =============================================================================
# 4. 外围机架、滑台、黑板、Z 轴全链路（P00, P09, LZ40, P10A, LoadCell, P10B）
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
    base = box_bounds(0.1, 16.0, -8.0, 10.0, 0.0, BOARD_THK)
    lip = box_bounds(-5.0, 16.0, -8.0, 10.0, BOARD_THK + 0.05, BOARD_THK + 2.20)
    bridge = box_bounds(0.1, 16.0, -8.0, 10.0, BOARD_THK - 0.1, BOARD_THK + 0.1)
    clamp = base.fuse(bridge).fuse(lip)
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

    clamps = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = p08_local.copy()
            if sx < 0:
                c.rotate(V(0, 0, 0), V(0, 0, 1), 180.0)
            if sx * sy < 0:
                c = c.mirror(V(0, 0, 0), V(0, 1, 0))
            c.translate(V(sx * BOARD_LEN / 2.0, sy * BOARD_WID / 2.0, carriage_top))
            clamps.append(c)

    return {
        "rails_and_drive": Part.makeCompound(rails + [motor, pulley_l, pulley_r, belt]),
        "carriage": carriage,
        "blackboard": board,
        "corner_clamps": Part.makeCompound(clamps),
    }


def build_p00_gantry_z_adapter() -> Part.Shape:
    """定制件 P00：2020 龙门横梁 ↔ P09 Z 轴接柱转接角座。"""
    gx = GANTRY_X
    z_top = P00_Z_TOP
    z_bot = P00_Z_BOT
    flange = box_bounds(gx - 30.0, gx + 30.0, -30.0, 30.0, z_bot, z_bot + 8.0)
    top_bar = box_bounds(gx - 12.0, gx + 12.0, -48.0, 48.0, z_bot + 8.0, z_top)
    rib1 = box_bounds(gx - 28.0, gx + 28.0, -28.0, -14.0, z_bot + 7.5, z_top - 4.0)
    rib2 = box_bounds(gx - 28.0, gx + 28.0, 14.0, 28.0, z_bot + 7.5, z_top - 4.0)
    part = flange.fuse(top_bar).fuse(rib1).fuse(rib2).removeSplitter()

    for sy in (-38.0, 38.0):
        part = cut_hole_and_nut(part, V(gx, sy, z_bot - 1.0), V(0, 0, 1), 18.0, R_M5_CLR)
    for dx in (-12.5, 12.5):
        for dy in (-12.5, 12.5):
            part = cut_hole_and_nut(part, V(gx + dx, dy, z_bot - 1.0), V(0, 0, 1), 18.0, R_M3_CLR)
    for dx in (-17.5, 17.5):
        for dy in (-17.5, 17.5):
            part = cut_hole_and_nut(part, V(gx + dx, dy, z_bot - 1.0), V(0, 0, 1), 18.0, R_M4_CLR)
    return part.removeSplitter()


def build_p09_z_column_spacer() -> Part.Shape:
    """
    定制件 P09：连接 P00 底面与 LZ40 顶面的刚性 Z 轴接柱（取代 v3 中未导出的浮空占位块）。
    - 上下法兰均为 38×38×7 mm，标准 25×25 mm (4×M3) 孔阵，含内侧扳手/螺母操作窗口；
    - 中段采用双 C 型掏空十字筋柱（保证垂直刚度极高而扳手可达全部 8 颗螺钉/螺母）。
    """
    gx = GANTRY_X
    z0, z1 = P09_Z_BOT, P09_Z_TOP
    flange_h = 7.0
    bot_f = box_bounds(gx - 19.0, gx + 19.0, -19.0, 19.0, z0, z0 + flange_h)
    top_f = box_bounds(gx - 19.0, gx + 19.0, -19.0, 19.0, z1 - flange_h, z1)
    # 中央十字/工字柱芯 (X向两立柱避开 25×25 mm 孔的竖直扳手通道！)
    # 25×25 孔在 dx=±12.5, dy=±12.5；主芯置于 dx∈[-7.0,+7.0], dy∈[-17.0,+17.0] 与 dx∈[-17.0,+17.0], dy∈[-7.0,+7.0]
    core_x = box_bounds(gx - 7.0, gx + 7.0, -17.0, 17.0, z0 + flange_h - 1.0, z1 - flange_h + 1.0)
    core_y = box_bounds(gx - 17.0, gx + 17.0, -7.0, 7.0, z0 + flange_h - 1.0, z1 - flange_h + 1.0)
    part = bot_f.fuse(top_f).fuse(core_x).fuse(core_y).removeSplitter()

    # 中部横向减重窗 (沿着 X 与 Y 留足够实体筋)
    part = part.cut(box_bounds(gx - 19.0, gx + 19.0, -3.5, 3.5, z0 + 18.0, z1 - 18.0))

    # 上下 4×M3 25×25 mm 通孔（法兰厚 7 mm 敞口直接露入十字柱角区，扳手/螺母零遮挡）
    for dx in (-12.5, 12.5):
        for dy in (-12.5, 12.5):
            part = cut_hole_and_nut(part, V(gx + dx, dy, z0 - 1.0), V(0, 0, 1), flange_h + 2.0, R_M3_CLR)
            part = cut_hole_and_nut(part, V(gx + dx, dy, z1 - flange_h - 1.0), V(0, 0, 1), flange_h + 2.0, R_M3_CLR)
    return part.removeSplitter()


def build_p10a_loadcell_top_spacer() -> Part.Shape:
    """
    定制件 P10A：10 N 平行梁固定端垫高块 (34×34×5.0 mm)，确保变形梁悬空让位。
    下接传感器固定端 (2×M4 孔距 15 mm 沿 X, 居中于 GANTRY_X)，上接 LZ40 底面 (4×M3 25×25 mm)。
    """
    gx = GANTRY_X
    z0, z1 = P10A_Z_BOT, P10A_Z_TOP
    part = box_bounds(gx - 17.0, gx + 17.0, -17.0, 17.0, z0, z1)
    # 平行梁固定端 2×M4 (x = gx ± 7.5, y = 0)
    for dx in (-LC_PITCH / 2.0, LC_PITCH / 2.0):
        part = cut_hole_and_nut(part, V(gx + dx, 0.0, z0 - 1.0), V(0, 0, 1), P10A_THK + 2.0, R_M4_CLR)
    # LZ40 25×25 4×M3 孔
    for dx in (-12.5, 12.5):
        for dy in (-12.5, 12.5):
            part = cut_hole_and_nut(part, V(gx + dx, dy, z0 - 1.0), V(0, 0, 1), P10A_THK + 2.0, R_M3_CLR)
    return part.removeSplitter()


def build_p10b_loadcell_rigid_bypass() -> Part.Shape:
    """
    定制件 P10B：10 N 平行梁传感器 + P10A 的【等高刚性旁路桥】 (总高 17.72 mm, 跨距 50.0 mm)。
    在“档位 2：48 kHz 声学 + 960 fps 慢动作/光电遮断”实测周期虚线时，
    用 2 分钟拆下 91.9 Hz 低共振 10 N 平行梁并直接换装 P10B，消除传感端悬吊低频耦合！
    """
    gx = GANTRY_X
    mx = P01_LC_MOUNT_X
    z0 = LC_Z_BOT
    z1 = P10A_Z_TOP  # 严格与 LoadCell + P10A 顶面等高!
    # 左侧接 P01_LC_BOSS_Z (凸台高仅需留螺钉沉头空间，x ∈ [mx - 10.5, mx + 10.5], y ∈ [-10.0, +10.0], z ∈ [z0, z0 + 6.5])
    left_foot = box_bounds(mx - 10.5, mx + 10.5, -10.0, 10.0, z0, z0 + 6.5)
    # 右侧接 LZ40 底面 (x ∈ [gx - 17.0, gx + 17.0], y ∈ [-17.0, +17.0], z ∈ [z0, z1])
    right_blk = box_bounds(gx - 17.0, gx + 17.0, -17.0, 17.0, z0, z1)
    # 中央空心减重同时保持高弯曲刚度的双侧强肋过渡桥 (留开左侧 M4/M6 螺栓垂直空间，桥身从 mx+10 跨至 gx-17)
    bridge_bot = box_bounds(mx + 6.0, gx - 15.0, -10.0, 10.0, z0, z0 + 6.5)
    # 两侧纵向加强筋 (避开左脚螺栓区 y ∈ [-5, +5]，沿 y ∈ [-10, -5.5] 与 [+5.5, +10] 高架直达 right_blk 顶部!)
    rib_l = box_bounds(mx + 10.5, gx - 15.0, -10.0, -5.2, z0 + 5.5, z1)
    rib_r = box_bounds(mx + 10.5, gx - 15.0, 5.2, 10.0, z0 + 5.5, z1)
    part = left_foot.fuse(right_blk).fuse(bridge_bot).fuse(rib_l).fuse(rib_r).removeSplitter()

    # 右侧挖底面掏空以减重并从下方敞口供 LZ40 25×25 mm M3 螺钉穿过拧紧
    part = part.cut(box_bounds(gx - 8.5, gx + 8.5, -8.5, 8.5, z0 - 1.0, z1 - 5.5))
    # 左侧 M4 (15 mm 距) + 中央 M6 孔 (从 z0+6.5 顶面直通拧入 P01 底部螺母)
    for dx in (-LC_PITCH / 2.0, LC_PITCH / 2.0):
        part = cut_hole_and_nut(part, V(mx + dx, 0.0, z0 - 1.0), V(0, 0, 1), 9.0, R_M4_CLR)
    part = cut_hole_and_nut(part, V(mx, 0.0, z0 - 1.0), V(0, 0, 1), 9.0, R_M6_CLR)
    # 右侧 LZ40 25×25 mm 4×M3 通孔 + 底部沉孔（供螺母/扳手从下面拧）
    for dx in (-12.5, 12.5):
        for dy in (-12.5, 12.5):
            part = cut_hole_and_nut(part, V(gx + dx, dy, z0 - 1.0), V(0, 0, 1), (z1 - z0) + 2.0, R_M3_CLR)
            # 在下部开出 Ø8.0 × 11 mm 螺钉头/套筒沉孔，留顶板 6.7 mm 锁紧 LZ40
            part = part.cut(Part.makeCylinder(4.0, 12.0, V(gx + dx, dy, z0 - 1.0), V(0, 0, 1)))
    return part.removeSplitter()


def build_z_stage_and_loadcell() -> dict:
    lc_x0 = P01_LC_MOUNT_X - 7.5
    lc_x1 = lc_x0 + LC_LEN
    loadcell = box_bounds(lc_x0, lc_x1, -LC_WID / 2.0, LC_WID / 2.0, LC_Z_BOT, LC_Z_TOP)
    for dx_h in (-6.0, 6.0):
        loadcell = loadcell.cut(Part.makeCylinder(3.8, LC_WID + 4.0, V(0.5 * (lc_x0 + lc_x1) + dx_h, -LC_WID / 2.0 - 2.0, 0.5 * (LC_Z_BOT + LC_Z_TOP)), V(0, 1, 0)))
    loadcell = loadcell.cut(box_at(0.5 * (lc_x0 + lc_x1), 0.0, 0.5 * (LC_Z_BOT + LC_Z_TOP), 12.0, LC_WID + 4.0, 4.0))

    z_stage = box_bounds(GANTRY_X - ZSTAGE_W / 2.0, GANTRY_X + ZSTAGE_W / 2.0, -ZSTAGE_W / 2.0, ZSTAGE_W / 2.0, ZS_Z_BOT, ZS_Z_TOP)
    micrometer = Part.makeCylinder(5.5, 32.0, V(GANTRY_X, ZSTAGE_W / 2.0, 0.5 * (ZS_Z_BOT + ZS_Z_TOP)), V(0, 1, 0))
    return {
        "z_stage": Part.makeCompound([z_stage, micrometer]),
        "loadcell": loadcell,
    }


# =============================================================================
# 5. 核心轻量化柔度模块与防干涉定制零件 (P01 ~ P07)
# =============================================================================
def build_p01_flexure_base() -> Part.Shape:
    """
    定制件 P01：柔度模块固定基座 (v4 修复 4×LZ40 孔完整落位 + 2.10 mm 防卡死锁止间隙)。
    """
    x0 = P01_X0
    x1 = x0 + P01_X_LEN
    z0 = P01_Z_BOT
    z1 = P01_Z_TOP
    body = box_bounds(x0, x1, -15.0, 15.0, z0, z1)
    top_plate = box_bounds(x0 + 13.0, x1, -16.5, 16.5, z1 - 0.5, z1 + 3.0)
    lc_boss = box_bounds(P01_LC_MOUNT_X - 8.5, P01_LC_MOUNT_X + 8.5, -9.5, 9.5, z1 + 2.8, P01_LC_BOSS_Z)
    body = body.fuse(top_plate).fuse(lc_boss)

    # 左侧 C 型螺母安装窗
    body = body.cut(box_bounds(x0 + 0.5, x0 + 13.0, -17.0, 17.0, z0 + 6.5, z1 - 6.5))
    body = body.cut(box_bounds(x0 - 1.0, x0 + 1.0, -17.0, 17.0, z0 + 6.5, z1 - 6.5))

    # 右侧承重块底部横向减重槽 (避开 x=P01_LC_MOUNT_X 的 M6/M4 螺母与 LZ40 孔)
    body = body.cut(box_bounds(x0 + 14.5, x1 - 4.0, -16.0, 16.0, z0 + 4.5, z1 - 10.5))

    # 上下 Y 片簧 0.30 mm 定位浅槽
    body = body.cut(box_bounds(x0 - 0.2, x0 + XY_PAD_L + 0.1, -12.10, 12.10, z1 - POCKET_DEPTH, z1 + 0.5))
    body = body.cut(box_bounds(x0 - 0.2, x0 + XY_PAD_L + 0.1, -12.10, 12.10, z0 - 0.5, z0 + POCKET_DEPTH))

    hx_y = x0 + 5.0
    for hy in (-XY_HOLE_PITCH / 2.0, XY_HOLE_PITCH / 2.0):
        body = cut_hole_and_nut(body, V(hx_y, hy, z1 + 1.0), V(0, 0, -1), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(hx_y, hy, z1 - 6.5))
        body = cut_hole_and_nut(body, V(hx_y, hy, z0 - 1.0), V(0, 0, 1), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(hx_y, hy, z0 + 6.5))

    # 1) 平行梁 15 mm 孔距 2×M4 + 下端螺母座
    for dx_lc in (-LC_PITCH / 2.0, LC_PITCH / 2.0):
        body = cut_hole_and_nut(body, V(P01_LC_MOUNT_X + dx_lc, 0.0, P01_LC_BOSS_Z + 1.0), V(0, 0, -1), 17.0, R_M4_CLR, HEX_M4_AF, HEX_M4_D, V(P01_LC_MOUNT_X + dx_lc, 0.0, z1 - 10.5))
    # 2) 中央 M6 孔 + 底部螺母座
    body = cut_hole_and_nut(body, V(P01_LC_MOUNT_X, 0.0, P01_LC_BOSS_Z + 1.0), V(0, 0, -1), 22.0, R_M6_CLR, HEX_M6_AF, HEX_M6_D, V(P01_LC_MOUNT_X, 0.0, z1 - 10.5))
    # 3) 完整 4×LZ40 25×25 mm M3 直连孔 (全部落在 top_plate x∈[x0+13, x1], y∈[-16.5, +16.5] 内)
    for dx in (-12.5, 12.5):
        for dy in (-12.5, 12.5):
            body = cut_hole_and_nut(body, V(P01_LC_MOUNT_X + dx, dy, z1 + 4.0), V(0, 0, -1), 15.0, R_M3_CLR)

    # 前侧 (-Y) Y 向锁止臂 (y ∈ [-20.5, -14.10]，与 P02 y=-12.0 保持 2.10 mm 间隙) + ±2.50 mm Z 限位爪
    zc = 0.5 * (z0 + z1)
    y_arm_x0 = Y_SPR_X0 - 11.0
    arm_root = box_bounds(x0 + 11.5, x0 + 20.0, -20.5, -13.5, zc - 6.0, zc + 6.0)
    arm_beam = box_bounds(y_arm_x0, x0 + 19.0, -20.5, -14.10, zc - 6.0, zc + 6.0)
    stop_x0, stop_x1 = PIVOT_H.x - 15.0, PIVOT_H.x - 6.0
    arm_ext = box_bounds(stop_x0, y_arm_x0 + 2.0, -20.5, -14.10, zc - 4.5, zc + 4.5)
    jaw_top = box_bounds(stop_x0, stop_x1, -20.5, -7.0, z1 + 2.50, z1 + 6.50)
    jaw_bot = box_bounds(stop_x0, stop_x1, -20.5, -7.0, z0 - 5.50, z0 - 2.50)
    jaw_join = box_bounds(stop_x0, stop_x1, -20.5, -14.10, z0 - 5.50, z1 + 6.50)
    body = body.fuse(arm_root).fuse(arm_beam).fuse(arm_ext).fuse(jaw_top).fuse(jaw_bot).fuse(jaw_join)

    body = cut_hole_and_nut(body, V(Y_SPR_X0 - 5.5, -21.5, zc), V(0, 1, 0), 10.0, R_M4_CLR)
    return body.removeSplitter()


def build_p02_mid_bridge() -> Part.Shape:
    """
    定制件 P02：轻量化两阶梯 Y–X 正交过渡块。
    相比 v3 (50.99 g) 进行三处实质掏空减重（上阶梯主腹板贯通窗、颈部掏空、后 X 锁臂减高掏窗），
    同时保持全部片簧压板区、防转螺母沉孔与 2.10 mm 锁止间隙壁厚 >= 3.5 mm。
    """
    cx = PIVOT_H.x
    low_x0, low_x1 = cx - X_SPRING_SPAN / 2.0, cx + X_SPRING_SPAN / 2.0
    low_z0, low_z1 = P02_Z_BOT, P02_Z_BOT + P02_X_CLAMP_H
    lower = box_bounds(low_x0, low_x1, -14.0, 14.0, low_z0, low_z1)

    up_x0, up_x1 = cx - 16.0, Y_SPR_X0
    up_z0, up_z1 = P02_Y_Z_BOT, P02_Y_Z_TOP
    upper = box_bounds(up_x0, up_x1, -12.0, 12.0, up_z0, up_z1)

    neck = box_bounds(cx - 4.0, cx + 16.0, -12.0, 12.0, low_z1 - 1.0, up_z0 + 1.0)
    body = lower.fuse(upper).fuse(neck)

    # (a) 下阶梯中央螺母窗
    body = body.cut(box_bounds(cx - 12.5, cx + 12.5, -15.0, 15.0, low_z0 + 1.8, low_z1 - 1.8))
    # (b) 上阶梯右侧 C 型螺母窗
    body = body.cut(box_bounds(Y_SPR_X0 - 11.0, Y_SPR_X0 + 1.0, -13.0, 13.0, up_z0 + 6.5, up_z1 - 6.5))
    # (c) v4 新增：上阶梯左段大贯穿减重窗 (避开 Y 片簧夹持与 Y 锁止座 x >= cx+23, 保留 4.5 mm 上下翼缘与 3.5 mm 端肋)
    body = body.cut(box_bounds(up_x0 + 3.5, cx + 19.0, -13.0, 13.0, up_z0 + 4.5, up_z1 - 4.5))
    # (d) v4 新增：过渡颈部内部掏空 (保留两侧承重墙 dx∈[cx-4, cx-0.5] 与 [cx+12.5, cx+16] 及后壁 y∈[8.0, 12.0])
    body = body.cut(box_bounds(cx - 0.5, cx + 12.5, -13.0, 8.0, low_z1 - 0.5, up_z0 + 0.5))

    # 上下 Y 片簧 0.30 mm 浅槽与 M3 孔/螺母沉孔
    body = body.cut(box_bounds(Y_SPR_X0 - XY_PAD_L - 0.1, Y_SPR_X0 + 0.2, -12.10, 12.10, up_z1 - POCKET_DEPTH, up_z1 + 0.5))
    body = body.cut(box_bounds(Y_SPR_X0 - XY_PAD_L - 0.1, Y_SPR_X0 + 0.2, -12.10, 12.10, up_z0 - 0.5, up_z0 + POCKET_DEPTH))
    hx_y = Y_SPR_X0 - 5.0
    for hy in (-XY_HOLE_PITCH / 2.0, XY_HOLE_PITCH / 2.0):
        body = cut_hole_and_nut(body, V(hx_y, hy, up_z1 + 1.0), V(0, 0, -1), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(hx_y, hy, up_z1 - 6.5))
        body = cut_hole_and_nut(body, V(hx_y, hy, up_z0 - 1.0), V(0, 0, 1), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(hx_y, hy, up_z0 + 6.5))

    # 左右 X 片簧 0.30 mm 浅槽与 M3 孔/螺母沉孔
    body = body.cut(box_bounds(low_x0 - 0.5, low_x0 + POCKET_DEPTH, -12.10, 12.10, low_z0 - 0.2, low_z0 + XY_PAD_L + 0.1))
    body = body.cut(box_bounds(low_x1 - POCKET_DEPTH, low_x1 + 0.5, -12.10, 12.10, low_z0 - 0.2, low_z0 + XY_PAD_L + 0.1))
    hz_x = low_z0 + 5.0
    for hy in (-XY_HOLE_PITCH / 2.0, XY_HOLE_PITCH / 2.0):
        body = cut_hole_and_nut(body, V(low_x0 - 1.0, hy, hz_x), V(1, 0, 0), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(cx - 12.5, hy, hz_x))
        body = cut_hole_and_nut(body, V(low_x1 + 1.0, hy, hz_x), V(-1, 0, 0), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(cx + 12.5, hy, hz_x))

    # 前侧 Y 锁止柱
    zc_y = 0.5 * (up_z0 + up_z1)
    y_lock_boss = box_bounds(Y_SPR_X0 - 11.0, Y_SPR_X0 - 0.5, -12.0, -4.5, zc_y - 6.0, zc_y + 6.0)
    body = body.fuse(y_lock_boss)
    body = cut_hole_and_nut(body, V(Y_SPR_X0 - 5.5, -13.0, zc_y), V(0, 1, 0), 10.0, R_M4_CLR, HEX_M4_AF, HEX_M4_D, V(Y_SPR_X0 - 5.5, -4.5, zc_y))

    # 后侧 (+Y) 轻量化 X 向锁止臂 + ±3.50 mm 防过载爪 (y ∈ [21.10, 26.50]，与 P03 y=19.0 留 2.10 mm 间隙)
    p03_zc_lock = P03_Z_BOT + 10.5
    x_arm_root = box_bounds(cx - 7.0, cx + 7.0, 11.5, 26.5, low_z0, low_z1)
    x_arm_down = box_bounds(cx - 6.5, cx + 6.5, 21.10, 26.5, p03_zc_lock - 5.0, low_z0 + 2.0)
    x_claw_l = box_bounds(cx - 15.5, cx - 9.5, 16.0, 26.5, p03_zc_lock - 4.0, p03_zc_lock + 4.0)
    x_claw_r = box_bounds(cx + 9.5, cx + 15.5, 16.0, 26.5, p03_zc_lock - 4.0, p03_zc_lock + 4.0)
    x_claw_bar = box_bounds(cx - 15.5, cx + 15.5, 21.10, 26.5, p03_zc_lock - 5.0, p03_zc_lock + 4.0)
    body = body.fuse(x_arm_root).fuse(x_arm_down).fuse(x_claw_l).fuse(x_claw_r).fuse(x_claw_bar)
    # 锁止臂纵向减重窗 (在 low_z0 与 p03_zc_lock+4 之间避开 M4 孔)
    body = body.cut(box_bounds(cx - 2.8, cx + 2.8, 20.5, 27.5, p03_zc_lock + 5.0, low_z0 - 3.5))
    body = cut_hole_and_nut(body, V(cx, 27.5, p03_zc_lock), V(0, -1, 0), 8.0, R_M4_CLR)
    return body.removeSplitter()


def _cross_pad_solid(s_center: float, b_y_center: float, angle_deg: float, pad_n_start: float, pad_n_end: float, pad_y_w: float, pad_s_len: float = 9.4) -> Part.Shape:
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
) -> Part.Shape:
    r = math.radians(angle_deg)
    if blade_side_sign < 0:
        n0, n1 = pad_n_blade_face - 0.5, pad_n_blade_face + POCKET_DEPTH
    else:
        n0, n1 = pad_n_blade_face - POCKET_DEPTH, pad_n_blade_face + 0.5
    slot = box_bounds(s_center - 4.70, s_center + 4.70, b_y_center - 4.65, b_y_center + 4.65, n0, n1)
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
    """
    定制件 P03：轻量化 X–θ 浮动载台 + 真实 ±8.5° θ 机械过载限位凸台。
    """
    cx, cz = PIVOT_H.x, PIVOT_H.z
    z0, z1 = P03_Z_BOT, P03_Z_TOP
    x0, x1 = cx - X_SPRING_SPAN / 2.0, cx + X_SPRING_SPAN / 2.0
    body = box_bounds(x0, x1, -13.6, 13.6, z0, z1)

    body = body.cut(box_bounds(cx - 12.5, cx + 12.5, -15.0, 15.0, z0 + 2.0, z1 - 2.0))
    body = body.cut(box_bounds(x0 - 0.5, x0 + POCKET_DEPTH, -12.10, 12.10, z1 - XY_PAD_L - 0.1, z1 + 0.2))
    body = body.cut(box_bounds(x1 - POCKET_DEPTH, x1 + 0.5, -12.10, 12.10, z1 - XY_PAD_L - 0.1, z1 + 0.2))

    hz_x = z1 - 5.0
    for hy in (-XY_HOLE_PITCH / 2.0, XY_HOLE_PITCH / 2.0):
        body = cut_hole_and_nut(body, V(x0 - 1.0, hy, hz_x), V(1, 0, 0), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(cx - 12.5, hy, hz_x))
        body = cut_hole_and_nut(body, V(x1 + 1.0, hy, hz_x), V(-1, 0, 0), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(cx + 12.5, hy, hz_x))

    x_ear = box_bounds(cx - 6.0, cx + 6.0, 13.0, 19.0, z0 + 4.0, z1)
    body = body.fuse(x_ear)
    zc_lock = P03_Z_BOT + 10.5
    body = cut_hole_and_nut(body, V(cx, 20.0, zc_lock), V(0, -1, 0), 8.0, R_M4_CLR, HEX_M4_AF, HEX_M4_D, V(cx, 13.0, zc_lock))

    th_ear = box_bounds(cx + 18.5, cx + 24.0, 6.5, 12.0, cz + 8.5, z0 + 2.5)
    th_arm = box_bounds(cx + 11.0, cx + 24.0, 6.5, 13.6, z0 - 2.0, z0 + 2.5)
    body = body.fuse(th_ear).fuse(th_arm)
    body = cut_hole_and_nut(body, V(cx + 21.25, 13.0, cz + 14.0), V(0, -1, 0), 8.0, R_M4_CLR)

    pad_thk = 6.2
    for sy in (-1.0, 1.0):
        p_in = _cross_pad_solid(-12.0, sy * TH_Y_INNER, -45.0, 0.0, pad_thk, TH_PAD_W)
        y0, y1 = (14.5, 23.5) if sy > 0 else (-23.5, -14.5)
        arm_in = box_bounds(cx - 17.0, cx - 4.0, y0, y1, cz + 11.5, z0 + 2.2)
        bridge_in = box_bounds(cx - 17.0, cx + 16.5, (11.2 if sy > 0 else -23.5), (23.5 if sy > 0 else -11.2), z0 - 2.5, z0 + 2.2)
        body = body.fuse(p_in).fuse(arm_in).fuse(bridge_in)

        p_out = _cross_pad_solid(+12.0, sy * TH_Y_OUTER, +45.0, 0.0, pad_thk, TH_PAD_W)
        y0o, y1o = (21.5, 30.5) if sy > 0 else (-30.5, -21.5)
        arm_out = box_bounds(cx + 4.0, cx + 15.0, y0o, y1o, cz + 11.5, z0 + 2.2)
        bridge_out = box_bounds(cx - 4.0, cx + 15.0, (20.0 if sy > 0 else -30.5), (30.5 if sy > 0 else -20.0), z0 - 2.5, z0 + 2.2)
        body = body.fuse(p_out).fuse(arm_out).fuse(bridge_out)

        # v4 真实 ±8.5° θ 机械过载限位柱（位于 |y| ∈ [11.2, 13.4]，避开 P04B |y|≤10.6 与片簧 |y|≥14.5）：
        # -X 限位柱：对准 P04A ang_lug (dz=+1.5)，柱底 dz=+3.10 (1.60 mm 间隙, 臂长 10.6 -> ~8.7°)
        ys0, ys1 = (11.2, 13.4) if sy > 0 else (-13.4, -11.2)
        stop_neg = box_bounds(cx - 12.6, cx - 8.6, ys0, ys1, cz + 3.10, z0 - 2.0)
        # +X 限位柱：对准 P04A front_lug (dz=+5.0)，柱底 dz=+6.85 (1.85 mm 间隙, 臂长 12.2 -> ~8.7°)
        stop_pos = box_bounds(cx + 10.0, cx + 14.4, ys0, ys1, cz + 6.85, z0 - 2.0)
        body = body.fuse(stop_neg).fuse(stop_pos)

    body = body.removeSplitter()
    for sy in (-1.0, 1.0):
        body = _cut_cross_pad_details(body, -12.0, sy * TH_Y_INNER, -45.0, 0.0, -1.0, pad_thk)
        body = _cut_cross_pad_details(body, +12.0, sy * TH_Y_OUTER, +45.0, 0.0, -1.0, pad_thk)
    return body.removeSplitter()


def build_p04a_theta_hinge_rotor() -> Part.Shape:
    """
    定制件 P04A：轻量化交叉片簧动座 U 型摇篮（恒 0° 基准，带外部角度指示刻度槽与 ±8.5° 限位肩面）。
    """
    cx, cz = PIVOT_H.x, PIVOT_H.z
    parts = []
    for sy in (-1.0, 1.0):
        y0, y1 = (10.9, 13.5) if sy > 0 else (-13.5, -10.9)  # 2.6 mm 轻量化内立板
        hub = Part.makeCylinder(7.6, 2.6, V(cx, y0, cz), V(0, 1, 0))
        hub = hub.cut(box_bounds(cx - 10.0, cx + 10.0, y0 - 1.0, y1 + 1.0, cz + 3.2, cz + 12.0))
        ang_lug = box_bounds(cx - 20.5, cx - 4.0, y0, y1, cz - 7.5, cz + 1.5)
        front_lug = box_bounds(cx + 4.0, cx + 23.0, y0, y1, cz - 4.5, cz + 5.0)
        wing_in = box_bounds(cx + 11.0, cx + 22.5, (10.9 if sy > 0 else -23.5), (23.5 if sy > 0 else -10.9), cz - 6.5, cz - 1.2)
        wing_out = box_bounds(cx - 19.0, cx - 10.5, (10.9 if sy > 0 else -30.5), (30.5 if sy > 0 else -10.9), cz - 11.0, cz - 6.5)
        p_in = _cross_pad_solid(+12.0, sy * TH_Y_INNER, -45.0, 0.0, 6.2, TH_PAD_W)
        p_out = _cross_pad_solid(-12.0, sy * TH_Y_OUTER, +45.0, 0.0, 6.2, TH_PAD_W)
        parts.extend([hub, ang_lug, front_lug, wing_in, wing_out, p_in, p_out])

    front_beam = box_bounds(cx + 18.5, cx + 24.0, -13.5, 13.5, cz - 1.2, cz + 5.0)
    # θ 锁止舌片右面 y=+4.40，与 P03 θ 锁止耳 y=+6.50 留精确 2.10 mm 间隙
    tongue = box_bounds(cx + 18.5, cx + 24.0, -4.4, 4.40, cz + 5.0, cz + 19.0)
    parts.extend([front_beam, tongue])

    body = parts[0]
    for p in parts[1:]:
        body = body.fuse(p)
    body = body.removeSplitter()

    for sy in (-1.0, 1.0):
        y_start = 10.0 if sy > 0 else -14.8
        body = body.cut(Part.makeCylinder(PIN_4_DIA / 2.0 + 0.01, 5.0, V(cx, y_start, cz), V(0, 1, 0)))

    # 外部锁角螺钉孔 (-16.5, -3.5) + 右侧 (+Y) M3 螺母沉孔
    body = cut_hole_and_nut(
        body, V(cx + ARC_SCREW_DX, -15.0, cz + ARC_SCREW_DZ), V(0, 1, 0), 30.0,
        R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(cx + ARC_SCREW_DX, 13.5, cz + ARC_SCREW_DZ)
    )
    # θ 锁止舌片 M4 孔 + 左侧 M4 螺母沉孔
    body = cut_hole_and_nut(
        body, V(cx + 21.25, 5.5, cz + 14.0), V(0, -1, 0), 11.0,
        R_M4_CLR, HEX_M4_AF, HEX_M4_D, V(cx + 21.25, -4.4, cz + 14.0)
    )
    # 左右 front_lug 轻量化减重圆孔 (dx=+10.0, dz=-0.5, 避开顶部 dx∈[10,14.4] 限位肩面)
    body = body.cut(Part.makeCylinder(2.1, 28.5, V(cx + 9.0, -14.2, cz - 0.5), V(0, 1, 0)))

    # -Y 外壁角度读取基准刻线槽 (面向观测者指示 0° 零线，紧邻弧槽边)
    ang_s = math.degrees(math.atan2(ARC_SCREW_DZ, ARC_SCREW_DX))
    tick = box_bounds(cx - 21.0, cx - 19.6, -14.0, -13.1, cz + ARC_SCREW_DZ - 0.35, cz + ARC_SCREW_DZ + 0.35)
    body = body.cut(tick)

    for sy in (-1.0, 1.0):
        body = _cut_cross_pad_details(body, +12.0, sy * TH_Y_INNER, -45.0, 0.0, -1.0, 6.2)
        body = _cut_cross_pad_details(body, -12.0, sy * TH_Y_OUTER, +45.0, 0.0, -1.0, 6.2)
    return body.removeSplitter()


def build_p04b_swivel_chalk_holder() -> Part.Shape:
    """
    定制件 P04B：轻量化双颊中空分体式调角夹持体（弧槽扩展至 -30° ~ +55°）。
    """
    bore_r = 6.60          # Ø13.20 mm 主孔
    outer_r = 8.15         # Ø16.30 mm 外径（减薄 0.25 mm 壁厚以减重）
    half_len = CLAMP_GRIP_LEN / 2.0

    sleeve = Part.makeCylinder(outer_r, CLAMP_GRIP_LEN, V(0, 0, -half_len), V(0, 0, 1))
    clamp_ear = box_bounds(6.3, 14.2, -4.0, 4.0, -7.5, 3.5)
    sleeve = sleeve.fuse(clamp_ear)

    for sy in (-1.0, 1.0):
        y0, y1 = (7.4, 10.6) if sy > 0 else (-10.6, -7.4)
        cheek = Part.makeCylinder(7.6, y1 - y0, V(0, y0, 0), V(0, 1, 0))
        sleeve = sleeve.fuse(cheek)

    # -X 侧扩展圆弧调角扇区：覆盖 θ ∈ [-30°, +55°]
    ang_s_deg = math.degrees(math.atan2(ARC_SCREW_DZ, ARC_SCREW_DX))
    phi_min = ang_s_deg - THETA_SWEEP_MAX - 2.0   # -225.02°
    phi_max = ang_s_deg - THETA_SWEEP_MIN + 2.0   # -136.02°
    a0 = math.radians(phi_min - 8.5)
    a1 = math.radians(phi_max + 8.5)
    amid = 0.5 * (a0 + a1)
    r_fan_out = 20.2       # 20.2 mm 在 -30° 时与 P03_Z_BOT 留足 > 2.7 mm 间隙!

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

    # 双侧颊板 (|y| ∈ [7.6, 10.6]) + 两端封闭刚性端肋 (避开圆弧槽内部，中空减重!)
    fan_l = _make_fan_arc(-10.6, 3.0, 7.6, r_fan_out, a0, a1)
    fan_r = _make_fan_arc(7.6, 3.0, 7.6, r_fan_out, a0, a1)
    rib_a = _make_fan_arc(-7.8, 15.6, 11.0, r_fan_out, a0, math.radians(phi_min - 2.8))
    rib_b = _make_fan_arc(-7.8, 15.6, 11.0, r_fan_out, math.radians(phi_max + 2.8), a1)
    body = sleeve.fuse(fan_l).fuse(fan_r).fuse(rib_a).fuse(rib_b).removeSplitter()

    # 圆弧调角槽 (R = ARC_R, 宽 3.30 mm, 覆盖 -30° ~ +55°)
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

    # 颊板内圈扇形减重窗
    lr_in, lr_out = 9.4, ARC_R - 3.2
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

    # 颊板外缘角度刻度槽 (-25°, -15°, -10°, -5°, 0°, +30°, +42.5°)
    for th_mark in (-25.0, -15.0, -10.0, -5.0, 0.0, 30.0, 42.5):
        pm = math.radians(ang_s_deg - th_mark)
        # 在外圆弧边沿 y=-10.6 刻 0.4 mm 深窄槽
        mk = box_bounds(r_fan_out - 0.8, r_fan_out + 0.5, -10.9, -10.25, -0.30, 0.30)
        mk.rotate(V(0, 0, 0), V(0, 1, 0), -math.degrees(pm))
        body = body.cut(mk)

    # 衬套主孔 (Ø13.20) + 前端止口沉台 (Ø14.40 × 1.2) + +X 弹性开口缝 (1.60 mm)
    body = body.cut(Part.makeCylinder(bore_r, CLAMP_GRIP_LEN + 4.0, V(0, 0, -half_len - 2.0), V(0, 0, 1)))
    body = body.cut(Part.makeCylinder(7.20, 2.2, V(0, 0, -half_len - 1.0), V(0, 0, 1)))
    body = body.cut(box_bounds(0.0, 15.0, -0.80, 0.80, -half_len - 1.5, half_len + 1.5))

    # 夹紧耳 M3 螺钉孔 + 防转 M3 螺母沉孔
    body = cut_hole_and_nut(body, V(11.0, -5.0, -2.0), V(0, 1, 0), 10.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(11.0, 4.0, -2.0))

    # 左右 Ø4.08 mm 盲枢轴孔（仅入深 2.6 mm）
    body = body.cut(Part.makeCylinder(PIN_4_DIA / 2.0 + 0.04, 3.6, V(0, 8.0, 0), V(0, 1, 0)))
    body = body.cut(Part.makeCylinder(PIN_4_DIA / 2.0 + 0.04, 3.6, V(0, -11.6, 0), V(0, 1, 0)))
    return body.removeSplitter()


def build_collet(inner_d_front: float, inner_d_rear: float, rear_stop: bool = False) -> Part.Shape:
    """
    定制件 P04C / P04D / P04E：快换弹性开口减径衬套。
    - P04C (rear_stop=True): 精确匹配实测 G2a 圆锥粉笔 (d=10.35->11.00 mm 沿 z=0..19.10)，
      后端增设 1.50 mm 限深挡肩 (z∈[19.10, 20.60]) + Ø6.0 mm 顶出孔，一插到底即精确锁定 L_out=60.54 mm！
    """
    od_r = 6.50
    flange_r = 7.10
    flange_h = 1.10
    grip_tot_h = CLAMP_GRIP_LEN + flange_h + (0.05 if rear_stop else 0.0)  # P04C 留 0.05 mm 端面裕度防止粉笔尾端与挡肩共面穿模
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
        # 严格按 z=0 -> z=grip_tot_h 线性外推至 z=-1.0，使 z=0 与 z=grip_tot_h 截面精确等于 inner_d_front/rear
        slope = (r_r - r_f) / grip_tot_h
        r_m1 = r_f - slope * 1.0
        bore = Part.makeCone(r_m1, r_r, grip_tot_h + 1.0, V(0, 0, -1.0), V(0, 0, 1))
        part = part.cut(bore)
        if rear_stop:
            # 尾部挡肩开 Ø6.0 mm 顶出孔
            part = part.cut(Part.makeCylinder(3.0, 4.0, V(0, 0, grip_tot_h - 1.0), V(0, 0, 1)))

    part = part.cut(box_bounds(0.0, 9.0, -0.75, 0.75, -1.0, tot_h + 1.0))
    for deg in (90.0, 180.0, 270.0):
        slot = Part.makeBox(9.0, 0.90, grip_tot_h - 2.5, V(0.0, -0.45, 3.0))
        slot.rotate(V(0, 0, 0), V(0, 0, 1), deg)
        part = part.cut(slot)
    return part.removeSplitter()


def build_p05_clamp_plate_xy() -> Part.Shape:
    segs, holes = _rect_plate_geometry(XY_PAD_W, XY_PAD_L, 1.5, [(-XY_HOLE_PITCH / 2.0, 0.0, R_M3_CLR), (XY_HOLE_PITCH / 2.0, 0.0, R_M3_CLR)])
    return _extrude_from_2d(segs, holes, PLATE_THK)


def build_p06_clamp_plate_theta() -> Part.Shape:
    segs, holes = _rect_plate_geometry(TH_PAD_W, TH_PAD_L, 1.2, [(0.0, 0.0, R_M3_CLR)])
    return _extrude_from_2d(segs, holes, PLATE_THK)


def build_p07_lock_u_shim() -> Part.Shape:
    segs, holes = _u_shim_geometry()
    return _extrude_from_2d(segs, holes, SHIM_THK)


# =============================================================================
# 6. 激光切割件 + 装配定位（支持主配置 routeB_G2a 与参考配置 routeA_ref）
# =============================================================================
def build_laser_items() -> dict:
    specs = [
        ("S01_blade_X_routeA_65Mn_0p15mm_qty2", TX_A, *_dogbone_blade_geometry(LX_EFF, BX_A, XY_PAD_L, XY_PAD_W, 1.5, [(-(LX_EFF / 2 + 5.0), -8.0), (-(LX_EFF / 2 + 5.0), 8.0), (LX_EFF / 2 + 5.0, -8.0), (LX_EFF / 2 + 5.0, 8.0)]), 2, "65Mn/SUS301 0.15mm", "路线A X向片簧 (kx=150.9 N/m)"),
        ("S02_blade_Y_routeA_65Mn_0p50mm_qty2", TY_A, *_dogbone_blade_geometry(LY_EFF, BY_A, XY_PAD_L, XY_PAD_W, 1.5, [(-(LY_EFF / 2 + 5.0), -8.0), (-(LY_EFF / 2 + 5.0), 8.0), (LY_EFF / 2 + 5.0, -8.0), (LY_EFF / 2 + 5.0, 8.0)]), 2, "65Mn/SUS301 0.50mm", "首件路线B复用&路线A Y向片簧 (ky=6180.0 N/m)"),
        ("S03_blade_theta_routeA_65Mn_0p20mm_qty4", TTH_A, *_dogbone_blade_geometry(LTH_EFF, BTH_A_ONE, TH_PAD_L, TH_PAD_W, 1.0, [(-(LTH_EFF / 2 + 4.5), 0.0), (LTH_EFF / 2 + 4.5, 0.0)]), 4, "65Mn/SUS301 0.20mm", "路线A θ交叉片簧 (kθ=0.1831 N·m/rad)"),
        ("S04_blade_X_routeB_65Mn_0p15mm_qty2", TX_B, *_dogbone_blade_geometry(LX_EFF, BX_B, XY_PAD_L, XY_PAD_W, 1.5, [(-(LX_EFF / 2 + 5.0), -8.0), (-(LX_EFF / 2 + 5.0), 8.0), (LX_EFF / 2 + 5.0, -8.0), (LX_EFF / 2 + 5.0, 8.0)]), 2, "65Mn/SUS301 0.15mm", "首件路线B X向片簧 (kx=220.0 N/m)"),
        ("S05_blade_Y_routeB_65Mn_0p30mm_qty2", TY_B, *_dogbone_blade_geometry(LY_EFF, BY_B, XY_PAD_L, XY_PAD_W, 1.5, [(-(LY_EFF / 2 + 5.0), -8.0), (-(LY_EFF / 2 + 5.0), 8.0), (LY_EFF / 2 + 5.0, -8.0), (LY_EFF / 2 + 5.0, 8.0)]), 2, "65Mn/SUS301 0.30mm", "路线B 软Y向备用片簧 (ky=1201.4 N/m)"),
        ("S06_blade_theta_routeB_65Mn_0p15mm_qty4", TTH_B, *_dogbone_blade_geometry(LTH_EFF, BTH_B_ONE, TH_PAD_L, TH_PAD_W, 1.0, [(-(LTH_EFF / 2 + 4.5), 0.0), (LTH_EFF / 2 + 4.5, 0.0)]), 4, "65Mn/SUS301 0.15mm", "首件路线B θ交叉片簧 (kθ=0.0556 N·m/rad)"),
        ("H01_clamp_plate_XY_304SS_1p5mm_qty8", PLATE_THK, *_rect_plate_geometry(XY_PAD_W, XY_PAD_L, 1.5, [(-8.0, 0.0, R_M3_CLR), (8.0, 0.0, R_M3_CLR)]), 8, "304不锈钢 1.5mm", "X/Y通用减重压板 (1.50mm)"),
        ("H02_clamp_plate_theta_304SS_1p5mm_qty8", PLATE_THK, *_rect_plate_geometry(TH_PAD_W, TH_PAD_L, 1.2, [(0.0, 0.0, R_M3_CLR)]), 8, "304不锈钢 1.5mm", "θ交叉减重压板 (1.50mm)"),
        ("H03_lock_u_shim_304SS_2p0mm_qty4", SHIM_THK, *_u_shim_geometry(), 4, "304不锈钢 2.0mm", "三轴快插锁止垫片 (2.00mm配2.10mm槽)"),
    ]
    out = {}
    for stem, thk, segs, holes, qty, mat, desc in specs:
        dxf_path = os.path.join(LASER_DXF_DIR, f"{stem}.dxf")
        step_path = os.path.join(LASER_DXF_DIR, f"{stem}.step")
        write_clean_dxf(dxf_path, segs, holes)
        solid = _extrude_from_2d(segs, holes, thk)
        solid.exportStep(step_path)
        out[stem] = {
            "shape": solid,
            "thickness": thk,
            "qty": qty,
            "material": mat,
            "desc": desc,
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
    """装配指定配置 ('routeB_G2a' 或 'routeA_ref')，返回片簧/压板/垫片/夹头/衬套/粉笔。"""
    cx, cz = PIVOT_H.x, PIVOT_H.z
    if mode == "routeB_G2a":
        sx_key = "S04_blade_X_routeB_65Mn_0p15mm_qty2"
        sy_key = "S02_blade_Y_routeA_65Mn_0p50mm_qty2"
        sth_key = "S06_blade_theta_routeB_65Mn_0p15mm_qty4"
        theta_deg = THETA_B_DEG
        tx, ty, tth = TX_B, TY_A, TTH_B
        chalk_asm = Part.makeCone(G2A_D_TIP / 2.0, G2A_D_TAIL / 2.0, G2A_LEN_TOT, TIP_CENTER_B, U_CHALK_B)
    else:
        sx_key = "S01_blade_X_routeA_65Mn_0p15mm_qty2"
        sy_key = "S02_blade_Y_routeA_65Mn_0p50mm_qty2"
        sth_key = "S03_blade_theta_routeA_65Mn_0p20mm_qty4"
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
        x_face = cx + sx - n_dir * (POCKET_DEPTH - 0.02)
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

    # 2) Y 向双平行片簧
    x_ymid = 0.5 * (Y_SPR_X0 + Y_SPR_X1)
    for z_face, n_dir in [(P02_Y_Z_BOT, -1.0), (P02_Y_Z_TOP, 1.0)]:
        b = sy_shp.copy()
        z_seat = z_face - n_dir * (POCKET_DEPTH - 0.02)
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

    # 3) 4 片 θ 对称交叉片簧 + 8 块压板
    for sy in (-1.0, 1.0):
        for y_cen, ang_d in [(sy * TH_Y_INNER, -45.0), (sy * TH_Y_OUTER, +45.0)]:
            b = sth_shp.copy()
            b.translate(V(0.0, y_cen, (POCKET_DEPTH - 0.02) - tth))
            b.rotate(V(0, 0, 0), V(0, 1, 0), -ang_d)
            b.translate(PIVOT_H)
            blades.append(b)
            for s_end in (-12.0, 12.0):
                pl = p06.copy()
                pl.translate(V(s_end, y_cen, (POCKET_DEPTH - 0.02) - tth - PLATE_THK - 0.02))
                pl.rotate(V(0, 0, 0), V(0, 1, 0), -ang_d)
                pl.translate(PIVOT_H)
                plates.append(pl)

    # 4) 3 枚通用 2.00 mm U 型锁止垫片居中于 2.10 mm 间隙中 (单边 0.05 mm 滑配)
    shims = []
    zc_y = 0.5 * (P02_Y_Z_BOT + P02_Y_Z_TOP)
    sh_y = p07.copy()
    sh_y.rotate(V(0, 0, 0), V(1, 0, 0), 90.0)
    sh_y.translate(V(Y_SPR_X0 - 5.5, -12.05, zc_y))
    shims.append(sh_y)

    sh_x = p07.copy()
    sh_x.rotate(V(0, 0, 0), V(1, 0, 0), 90.0)
    sh_x.translate(V(cx, 21.05, P03_Z_BOT + 10.5))
    shims.append(sh_x)

    sh_th = p07.copy()
    sh_th.rotate(V(0, 0, 0), V(0, 0, 1), -90.0)
    sh_th.rotate(V(0, 0, 0), V(1, 0, 0), 90.0)
    sh_th.translate(V(cx + 21.25, 6.45, cz + 14.0))
    shims.append(sh_th)

    # 5) P04B + 衬套旋转定位
    p04b_asm = p04b_local.copy()
    p04b_asm.rotate(V(0, 0, 0), V(0, 1, 0), -theta_deg)
    p04b_asm.translate(PIVOT_H)

    collet_asm = collet_local.copy()
    collet_asm.translate(V(0, 0, -CLAMP_GRIP_LEN / 2.0 - 1.12))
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
# 7. 主生成流程、双装配体、13主件+3备选件、BOM 与模型报告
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
    add_obj("P08_CornerClamps", "05_定制件P08_黑板四角侧压夹码x4", static_objs["corner_clamps"])
    add_obj("P00_GantryZAdapter", "06_定制件P00_龙门Z台标准转接座", static_objs["p00"])
    add_obj("P09_ZColumnSpacer", "07_定制件P09_Z轴刚性接柱", static_objs["p09"])
    add_obj("ZMicroStage", "08_LZ40_Z向微调台", static_objs["z_stage"])
    add_obj("P10A_LoadCellTopSpacer", "09_定制件P10A_传感器固定端垫高块", static_objs["p10a"])
    add_obj("LoadCell10N", "10_10N平行梁测力传感器", static_objs["loadcell"])
    add_obj("P01_FlexureBase", "11_定制件P01_柔度模块固定基座", static_objs["p01"])
    add_obj("P02_MidBridge", "12_定制件P02_轻量化YX正交过渡块", static_objs["p02"])
    add_obj("P03_FloatingStage", "13_定制件P03_轻量化XTheta浮动载台", static_objs["p03"])
    add_obj("P04A_ThetaRotor", "14_定制件P04A_轻量化交叉片簧动座", static_objs["p04a"])
    add_obj("P04B_SwivelHolder", "15_定制件P04B_双颊中空调角夹持体", asm_hw["p04b_asm"])
    add_obj(collet_name, collet_label, asm_hw["collet_asm"])
    add_obj(blades_name, blades_label, asm_hw["blades"])
    add_obj("ClampPlatesXYTheta", "18_通用减重压板H01_H02全套", asm_hw["plates"])
    add_obj("P07_LockUShims", "19_双模式快插锁止垫片H03x3", asm_hw["shims"])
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
    p03_float = build_p03_floating_stage()
    p04a_rotor = build_p04a_theta_hinge_rotor()
    p04b_local = build_p04b_swivel_chalk_holder()
    p04c_local = build_collet(10.35, 11.00, rear_stop=True)   # 精确匹配 G2a 圆锥粉笔 + 限深挡肩
    p04d_local = build_collet(7.15, 7.15, rear_stop=False)    # Ø7.0 mm 无尘圆柱粉笔
    p04e_local = build_collet(10.15, 10.15, rear_stop=False)  # Ø10.0 mm 普通圆柱粉笔
    p05_local = build_p05_clamp_plate_xy()
    p06_local = build_p06_clamp_plate_theta()
    p07_local = build_p07_lock_u_shim()

    laser_items = build_laser_items()

    # 主装配（首件落地路线 B + S02 + G2a 圆锥粉笔 @ -5.0°）
    asm_b = assemble_configuration("routeB_G2a", laser_items, p04b_local, p04c_local, p05_local, p06_local, p07_local)
    # 参考装配（路线 A + Ø7×100 @ +42.5°）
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
        "ChalkApparatusV4_RouteB",
        os.path.join(OUT_DIR, "chalk_apparatus_v4_routeB_G2a.FCStd"),
        os.path.join(ASM_DIR, "chalk_apparatus_v4_routeB_G2a.step"),
        static_objs,
        asm_b,
        "P04C_ColletConeG2a",
        "16_定制件P04C_实测圆锥粉笔G2a开口衬套",
        "SpringBladesRouteB_S02",
        "17_激光切割片簧组_首件路线BS04S02S06",
        "ChalkStick_G2a",
        "20_实测圆锥粉笔G2a_8p19to10p85_m5deg",
    )

    _build_and_save_assembly(
        "ChalkApparatusV4_RouteA",
        os.path.join(OUT_DIR, "chalk_apparatus_v4_routeA_ref.FCStd"),
        os.path.join(ASM_DIR, "chalk_apparatus_v4_routeA_ref.step"),
        static_objs,
        asm_a,
        "P04D_ColletCyl7mm",
        "16_定制件P04D_7mm圆柱开口衬套",
        "SpringBladesRouteA",
        "17_激光切割片簧组_路线AS01S02S03",
        "ChalkStick_7mm",
        "20_名义圆柱粉笔_D7x100_L80_42p5deg",
    )

    # 导出 13 个实际 3D 打印主件 (manufacturing_3d_parts/) 与 3 个塑料备选件 (optional_3d_backup/)
    mfg_primary = [
        ("P00_gantry_z_adapter", p00_adapter, V(1, 0, 0), 180.0, 1, "3D打印 SLS PA12 / 6061CNC", "PA12", "必选主件", "龙门横梁至P09接柱转接角座"),
        ("P01_flexure_base_mount", p01_base, V(1, 0, 0), 0.0, 1, "3D打印 SLS PA12", "PA12", "必选主件", "固定基座(完整4×LZ40孔/M6/M4孔与Y锁止臂)"),
        ("P02_flexure_mid_bridge", p02_mid, V(1, 0, 0), 180.0, 1, "3D打印 SLS PA12", "PA12", "必选主件", "轻量化两阶梯Y-X正交过渡块(配X锁止臂)"),
        ("P03_flexure_floating_stage", p03_float, V(1, 0, 0), 180.0, 1, "3D打印 SLS PA12", "PA12", "必选主件", "轻量化跨骑式X-θ浮动载台(含±8.5°限位柱)"),
        ("P04A_theta_hinge_rotor", p04a_rotor, V(1, 0, 0), 180.0, 1, "3D打印 SLS PA12", "PA12", "必选主件", "轻量化交叉片簧动座U型摇篮(恒0°+刻线槽)"),
        ("P04B_swivel_chalk_holder", p04b_local, V(1, 0, 0), 0.0, 2, "3D打印 SLS PA12 (1用1备)", "PA12", "必选主件", "双颊中空分体式调角夹持体(-30°~+55°弧槽)"),
        ("P04C_collet_taper_8to11mm", p04c_local, V(1, 0, 0), 0.0, 2, "3D打印 SLS PA12 / PETG", "PA12", "必选主件(首件)", "G2a实测圆锥内锥衬套(含1.5mm限深挡肩+顶出孔)"),
        ("P04D_collet_cyl_7mm", p04d_local, V(1, 0, 0), 0.0, 2, "3D打印 SLS PA12 / PETG", "PA12", "必选主件", "Ø7.0 mm无尘圆柱粉笔弹性衬套"),
        ("P04E_collet_cyl_10mm", p04e_local, V(1, 0, 0), 0.0, 2, "3D打印 SLS PA12 / PETG", "PA12", "必选主件", "Ø10.0 mm普通圆柱粉笔弹性衬套"),
        ("P08_blackboard_corner_clamp", p08_local, V(1, 0, 0), 0.0, 4, "3D打印 SLS PA12 / PETG", "PA12", "必选主件", "黑板四角零干涉侧压夹码"),
        ("P09_z_column_spacer", p09_col, V(1, 0, 0), 0.0, 1, "3D打印 SLS PA12 / PETG", "PA12", "必选主件(v4新增)", "P00至LZ40顶面刚性十字接柱(76.5mm)"),
        ("P10A_loadcell_top_spacer", p10a_spacer, V(1, 0, 0), 0.0, 1, "3D打印 SLS PA12 / 6061", "PA12", "必选主件(v4新增)", "10N平行梁固定端5.0mm垫高让位块"),
        ("P10B_loadcell_rigid_bypass", p10b_bypass, V(1, 0, 0), 0.0, 1, "3D打印 SLS PA12 / 6061", "PA12", "必选主件(v4新增)", "10N平行梁等高刚性旁路桥(档位2避85.2Hz共振)"),
    ]
    mfg_backup = [
        ("P05_clamp_plate_XY", p05_local, V(1, 0, 0), 0.0, 8, "塑料备选(与H01互斥，默认不下)", "PETG", "互斥备选(与H01二选一)", "X/Y片簧塑料备用压板(1.5mm)"),
        ("P06_clamp_plate_theta", p06_local, V(1, 0, 0), 0.0, 8, "塑料备选(与H02互斥，默认不下)", "PETG", "互斥备选(与H02二选一)", "θ片簧塑料备用压板(1.5mm)"),
        ("P07_lock_u_shim_2mm", p07_local, V(1, 0, 0), 0.0, 4, "塑料备选(与H03互斥，默认不下)", "PETG", "互斥备选(与H03二选一)", "2.00mm U型锁止垫片塑料备用"),
    ]

    part_metrics = {}
    backup_metrics = {}
    bom_rows = []

    def _export_group(specs_list, out_sub_dir, folder_tag, target_dict, is_backup=False):
        for stem, shp_raw, r_ax, r_deg, qty, proc, mat, status_tag, desc in specs_list:
            shp = center_flat_on_z0(shp_raw, r_ax, r_deg)
            step_p = os.path.join(out_sub_dir, f"{stem}.step")
            stl_p = os.path.join(out_sub_dir, f"{stem}.stl")
            shp.exportStep(step_p)
            m = Mesh.Mesh(shp.tessellate(0.03))
            m.write(stl_p)
            vol = float(shp.Volume)
            bb = shp.BoundBox
            target_dict[stem] = {
                "valid": bool(shp.isValid()),
                "solids": len(shp.Solids),
                "zmin_mm": round(bb.ZMin, 5),
                "volume_mm3": round(vol, 2),
                "est_mass_pla_100pct_g": round(vol * RHO_PLA, 2),
                "est_mass_pa12_g": round(vol * RHO_PA12, 2),
                "bbox_mm": [round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)],
                "mesh_solid": bool(m.isSolid()),
                "mesh_nonmanifolds": bool(m.hasNonManifolds()),
            }
            if not is_backup:
                bom_rows.append([
                    stem.split("_")[0], stem, "3D打印定制件", proc, mat, str(qty),
                    status_tag, f"{bb.XLength:.1f}×{bb.YLength:.1f}×{bb.ZLength:.1f} mm",
                    f"{folder_tag}/{stem}.step (.stl)", desc
                ])

    _export_group(mfg_primary, PARTS_3D_DIR, "manufacturing_3d_parts", part_metrics, is_backup=False)
    _export_group(mfg_backup, BACKUP_3D_DIR, "optional_3d_backup", backup_metrics, is_backup=True)

    # 激光切割件 BOM（明确首件路线 B + S02 必选 vs 备选）
    laser_status = {
        "S01_blade_X_routeA_65Mn_0p15mm_qty2": "可选对比(路线A)",
        "S02_blade_Y_routeA_65Mn_0p50mm_qty2": "首件必选(路线B复用+路线A)",
        "S03_blade_theta_routeA_65Mn_0p20mm_qty4": "可选对比(路线A)",
        "S04_blade_X_routeB_65Mn_0p15mm_qty2": "首件必选(路线B)",
        "S05_blade_Y_routeB_65Mn_0p30mm_qty2": "可选对比(路线B软Y)",
        "S06_blade_theta_routeB_65Mn_0p15mm_qty4": "首件必选(路线B)",
        "H01_clamp_plate_XY_304SS_1p5mm_qty8": "首件必选(互斥组1:取代P05)",
        "H02_clamp_plate_theta_304SS_1p5mm_qty8": "首件必选(互斥组2:取代P06)",
        "H03_lock_u_shim_304SS_2p0mm_qty4": "首件必选(互斥组3:取代P07)",
    }
    for stem, info in laser_items.items():
        shp = info["shape"]
        bb = shp.BoundBox
        bom_rows.append([
            stem.split("_")[0], stem, "激光切割平面件", "精密光纤激光切割(1:1 DXF)",
            info["material"], str(info["qty"]), laser_status[stem],
            f"{bb.XLength:.1f}×{bb.YLength:.1f}×{info['thickness']:.2f} mm",
            f"manufacturing_laser_dxf/{stem}.dxf (.step)", info["desc"]
        ])

    # 将塑料备选件也附在表尾并明确注明与 H01/H02/H03 互斥
    for stem, shp_raw, r_ax, r_deg, qty, proc, mat, status_tag, desc in mfg_backup:
        meta = backup_metrics[stem]
        bx, by, bz = meta["bbox_mm"]
        bom_rows.append([
            stem.split("_")[0], stem, "3D打印备选件(已隔离)", proc, mat, f"0 (备选{qty})",
            status_tag, f"{bx:.1f}×{by:.1f}×{bz:.1f} mm",
            f"optional_3d_backup/{stem}.step (.stl)", desc
        ])

    std_items = [
        ["STD-01", "2020欧标铝型材与角码", "标准件", "型材切割发货", "6063-T5铝", "1批", "首件必选", "600×2, 390×2, 220×1, 180×4 mm", "—", "含L型角码×12, M5船型螺母×30, M5×10螺栓×30"],
        ["STD-02", "直线光轴滑台+GT2同步带驱动", "标准件", "淘宝采购", "光轴/NEMA17", "1套", "首件必选", "Ø10×520×2, 42步进+GT2带", "—", "有效匀速行程≥300 mm，支持0.005~0.60 m/s"],
        ["STD-03", "LZ40 Z向手动微调台", "标准件", "淘宝采购", "铝合金", "1台", "首件必选", "40×40 mm (±6.5 mm行程)", "—", "精度0.01 mm，覆盖-30°~+55°全部触板高程"],
        ["STD-04", "10 N平行梁测力传感器 + ADS1256高速采集", "标准件", "淘宝采购", "铝合金/DAQ", "1套", "档位1必选(稳滑)", "80×12.7×12.7 mm (≥200-1000 S/s)", "—", "严禁用80SPS HX711测动态/黏滑；档位2虚线实测改换P10B刚性旁路+48kHz录音+960fps"],
        ["STD-05", "M3内六角圆柱头螺钉(DIN912)", "标准紧固件", "标准盒装", "304不锈钢", "1盒", "首件必选", "M3×10(×24), M3×12(×24), M3×30(×4)", "—", "含M3标准六角螺母×60"],
        ["STD-06", "M4内六角圆柱头螺钉(DIN912)", "标准紧固件", "标准盒装", "304不锈钢", "1盒", "首件必选", "M4×18(×8), M4×12(×6)", "—", "含M4标准六角螺母×16"],
        ["STD-07", "Ø4×6 mm 圆柱定位销(GB/T119)", "标准紧固件", "淘宝采购", "304不锈钢", "4颗", "首件必选", "Ø4.0×6.0 mm", "—", "装于P04A/P04B左右枢轴孔(2用2备)"],
    ]
    bom_rows.extend(std_items)

    bom_path = os.path.join(OUT_DIR, "BOM_and_Order_List.csv")
    with open(bom_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["代号", "文件名/物料名称", "类别", "加工/采购方式", "推荐材料", "数量", "采购状态与互斥组", "外形尺寸", "发厂文件路径", "工程说明与接口备注"])
        w.writerows(bom_rows)

    # 导出渲染用分组 STL（主配置为 Route B + S02 + G2a，同时单独导出 p10b_bypass 与 routeA 粉笔对照）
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

    report = {
        "freecad_version": ".".join(App.Version()[:3]),
        "design_version": "chalk-apparatus-v4-first-article",
        "primary_configuration": "Route B (S04/S06) + S02 (6180 N/m Y-blade) + G2a cone chalk (-5.0 deg, P04C)",
        "key_coordinates_mm": {
            "chalk_tip_center_G2a_m5deg": [round(TIP_CENTER_B.x, 3), round(TIP_CENTER_B.y, 3), round(TIP_CENTER_B.z, 3)],
            "clamp_pivot_H": [round(PIVOT_H.x, 3), round(PIVOT_H.y, 3), round(PIVOT_H.z, 3)],
            "routeA_vs_routeB_z_stage_delta_mm": round(DELTA_Z_A, 3),
            "blackboard_top_Z": BOARD_TOP_Z,
            "gantry_X": round(GANTRY_X, 3),
            "shim_thickness_mm": SHIM_THK,
            "shim_air_gap_mm": SHIM_GAP,
            "plate_thickness_mm": PLATE_THK,
            "theta_sweep_range_deg": [THETA_SWEEP_MIN, THETA_SWEEP_MAX],
        },
        "theoretical_stiffness": calc_stiffness(),
        "parts_3d_metrics": part_metrics,
        "optional_backup_metrics": backup_metrics,
        "laser_dxf_count": len(laser_items),
        "bom_csv": "BOM_and_Order_List.csv",
    }
    with open(os.path.join(OUT_DIR, "model_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("=== v4 首件试制级 CAD 建模生成完成 ===")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
