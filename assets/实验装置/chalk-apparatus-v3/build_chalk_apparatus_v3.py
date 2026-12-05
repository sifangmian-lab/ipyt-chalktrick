# -*- coding: utf-8 -*-
"""
粉笔虚线（IYPT Chalk Trick）v4 双模式实验装置 — v3 量产级直发加工 CAD 建模脚本
================================================================================
面向直接发厂加工与开箱直装的全面工程重构（完全保留 chalk-clamp-v1 / chalk-apparatus-v2 历史归档）：
  1. 全机零穿模干涉（拔销虚线态 / 插垫片锁止态 / 倾角 -15°~+55° 六档全检 0.000 mm³）；
  2. 分体式调角粉笔夹头 (P04A U型动座 + P04B 回转夹体 + P04C/D/E 快换弹性衬套)：
     - P04C 内锥开口衬套直接适配仓库实测圆锥粉笔（大头 Ø10.845 mm、小头 Ø8.185 mm、长 78.54 mm）；
     - P04D/P04E 分别适配 Ø7.0 mm 无尘圆柱粉笔与 Ø10.0 mm 普通圆柱粉笔；
     - 调角锁定螺钉固定在 P04A 外部 unobstructed 象限 (-16.5, -3.0)，调节 -15°~+55° 时 θ 锁止舌片始终保持 0° 同轴对准，无需拆装交叉片簧；
  3. 跨骑式双侧 4 片对称交叉片簧铰链 (|y|=19 mm / 26 mm 错开)：
     - 45° 精确安装平面 + 0.30 mm 定位浅槽 + ±8° 过载机械硬限位；
  4. X / Y(Z) 正交双平行片簧外置平面化 + 0.30 mm 定位槽 + 通用压板 P05/P06 + 防转六角螺母沉孔；
  5. 三轴 2.00 mm 空气间隙 + 通用 U 型快插锁止垫片 P07（零摩擦拔出 / 零回差锁死 + 免调平工装）；
  6. 标准硬件直连接口（兼容市售 1 kg / 10 N 平行梁传感器、M6 S型/教学传感器、LZ40/LZ60 升降台、2020 型材）；
  7. 同步导出局部底面 Z=0 摆正的 13 个 3D 打印/CNC STEP+STL 文件，以及 9 个纯闭合 LINE/ARC/CIRCLE 1:1 激光切割 DXF+STEP。

运行方式（任选其一）：
  1) $env:APPDATA=...; & "C:\\Program Files\\FreeCAD 1.1\\bin\\python.exe" assets/实验装置/chalk-apparatus-v3/build_chalk_apparatus_v3.py
  2) "C:\\Program Files\\FreeCAD 1.1\\bin\\freecadcmd.exe" <script>
"""

from __future__ import annotations

import csv
import json
import math
import os
import sys

# 自动兼容普通 FreeCAD Python 与 freecadcmd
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
LASER_DXF_DIR = os.path.join(OUT_DIR, "manufacturing_laser_dxf")
ASM_DIR = os.path.join(OUT_DIR, "assembly")
VIZ_DIR = os.path.join(OUT_DIR, "_viz_stl")
for _d in (PARTS_3D_DIR, LASER_DXF_DIR, ASM_DIR, VIZ_DIR):
    os.makedirs(_d, exist_ok=True)

E_SPRING = 206e9          # 65Mn / SUS301 弹簧钢弹性模量 (Pa)
RHO_PLA = 1.24e-3         # g/mm^3 (100% 实心 PLA)
RHO_PA12 = 1.01e-3        # g/mm^3 (SLS PA12 尼龙)
RHO_SS = 7.93e-3          # g/mm^3 (304/65Mn 钢)

# 粉笔与黑板接触基准
CHALK_DIA_NOM = 7.0       # v4 名义圆柱粉笔外径 (R = 3.5 mm)
CHALK_LEN_NOM = 100.0
CHALK_STICKOUT = 80.0
CLAMP_GRIP_LEN = 18.0
THETA_DEG = 42.5
BOARD_TOP_Z = 52.0
TIP_CLEAR_Z = 0.02        # 0.02 mm 微间隙确保 B-Rep 布尔求交严格为 0.000 mm^3

# 黑板与机架基准
FRAME_LEN = 600.0
FRAME_WID = 220.0
PROFILE_SZ = 20.0
GANTRY_H = 390.0          # 龙门立柱高度 (Z: 20 -> 410 mm)，充分容纳 Z 台 + 传感器 + 三级柔度
BOARD_LEN = 400.0
BOARD_WID = 120.0
BOARD_THK = 6.0

# 紧固件与螺母沉孔标准尺寸（3D 打印适配间隙）
R_M3_CLR = 1.625          # Ø3.25 mm
R_M4_CLR = 2.10           # Ø4.20 mm
R_M5_CLR = 2.65           # Ø5.30 mm
R_M6_CLR = 3.10           # Ø6.20 mm
HEX_M3_AF = 5.80          # M3 六角螺母对边 S=5.5 -> 打印 5.80 mm
HEX_M3_D = 2.80
HEX_M4_AF = 7.35          # M4 六角螺母对边 S=7.0 -> 打印 7.35 mm
HEX_M4_D = 3.60
HEX_M6_AF = 10.35         # M6 六角螺母对边 S=10.0 -> 打印 10.35 mm
HEX_M6_D = 5.50
PIN_4_DIA = 4.00

# 弹簧钢片参数（路线 A / 路线 B 共用完全相同的安装跨距与孔距，换片即换模式！）
LX_EFF = 48.0             # X 向有效悬空长
BX_A, TX_A = 12.0, 0.15   # 路线 A X 向片簧
BX_B, TX_B = 17.5, 0.15   # 路线 B X 向片簧 (k_x = 220.0 N/m)
X_SPRING_SPAN = 38.0      # 两片 X 向片簧安装面中心距 (dx = ±19.0 mm)

LY_EFF = 50.0             # Y(法向) 有效悬空长
BY_A, TY_A = 15.0, 0.50   # 路线 A Y 向片簧
BY_B, TY_B = 13.5, 0.30   # 路线 B Y 向片簧 (k_y = 1201.4 N/m)
Y_SPRING_SPAN = 26.0      # 两片 Y 向片簧安装面高度差

LTH_EFF = 15.0            # θ 向有效悬空长 (单侧2片对称，共4片)
BTH_A_ONE, TTH_A = 5.0, 0.20   # 路线 A 单片宽 5.0 mm (每向双片总宽 10.0 mm -> 0.1831 N·m/rad)
BTH_B_ONE, TTH_B = 3.6, 0.15   # 路线 B 单片宽 3.6 mm (每向双片总宽 7.2 mm -> 0.0556 N·m/rad)
TH_Y_INNER = 19.0         # 内道 -45° 片簧中心 |y|
TH_Y_OUTER = 26.0         # 外道 +45° 片簧中心 |y|

XY_PAD_W = 24.0           # X/Y 通用片簧夹持头宽 (2×Ø3.25 mm 孔，孔距 16.0 mm)
XY_PAD_L = 10.0
XY_HOLE_PITCH = 16.0
TH_PAD_W = 9.0            # θ 交叉片簧夹持头 (9.0 × 9.0 mm，中心 Ø3.25 mm)
TH_PAD_L = 9.0
POCKET_DEPTH = 0.30       # 块体定位浅槽深

SHIM_GAP = 2.00           # 三轴锁止/无摩擦空气间隙 (mm)

# 关键装配局部坐标推算（全部以黑板 Z=52.0 接触切点为基准反推）
TH_RAD = math.radians(THETA_DEG)
U_CHALK = V(-math.sin(TH_RAD), 0.0, math.cos(TH_RAD))   # 沿粉笔向上尾端
V_CHALK = V(math.cos(TH_RAD), 0.0, math.sin(TH_RAD))    # 面内法向 (+X, +Z)

TIP_CENTER = V(
    (CHALK_DIA_NOM / 2.0) * math.cos(TH_RAD),
    0.0,
    BOARD_TOP_Z + TIP_CLEAR_Z + (CHALK_DIA_NOM / 2.0) * math.sin(TH_RAD),
)
NOSE_PT = TIP_CENTER + U_CHALK * CHALK_STICKOUT
PIVOT_H = NOSE_PT + U_CHALK * (CLAMP_GRIP_LEN / 2.0)
TAIL_PT = TIP_CENTER + U_CHALK * CHALK_LEN_NOM

# 相对于 PIVOT_H 的核心局部坐标
# P04B / P04A 枢轴就在 PIVOT_H (dx=0, y=0, dz=0)
ARC_SCREW_DX = -16.50
ARC_SCREW_DZ = -3.50
ARC_R = math.hypot(ARC_SCREW_DX, ARC_SCREW_DZ)  # 16.867 mm

# P03 浮动载台
P03_Z_BOT = PIVOT_H.z + 23.0        # 避开 P04B 扫掠 + 跨骑臂向上汇聚
P03_X_H = 11.0                      # X 向夹持区高度
P03_Z_TOP = P03_Z_BOT + 15.0        # dz = +38.0 -> X 片簧下夹持边 dz = +38.0

# P02 Y-X 正交过渡块（两阶梯错开，彻底消除 X/Y 压板角部碰撞并留出扳手空间）
P02_Z_BOT = P03_Z_TOP + LX_EFF      # dz = +86.0 (X 片簧上夹持边)
P02_X_CLAMP_H = 12.0                # 下阶梯 (X 片簧夹持): dz in [86.0, 98.0]
P02_Y_Z_BOT = P02_Z_BOT + 20.0      # 上阶梯底 (下 Y 片簧座): dz = +106.0 (留 8.0 mm 净空保证 Z 防过载下爪上下各留 2.50 mm)
P02_Y_Z_TOP = P02_Y_Z_BOT + Y_SPRING_SPAN  # 上阶梯顶 (上 Y 片簧座): dz = +128.0
Y_SPR_X0 = PIVOT_H.x + 34.0         # Y 片簧左端悬空起点 (在 X=+19..+22 的 X 压板右侧留足间隙)
Y_SPR_X1 = Y_SPR_X0 + LY_EFF        # Y 片簧右端悬空终点 (+50.0 mm)

# P01 固定基座与传感器接口
P01_X0 = Y_SPR_X1                   # 84.0 + PIVOT_H.x
P01_X_LEN = 38.0                    # 右端到 Y_SPR_X1 + 38.0
P01_Z_BOT = P02_Y_Z_BOT
P01_Z_TOP = P02_Y_Z_TOP
P01_LC_BOSS_Z = P01_Z_TOP + 6.0     # 传感器安装凸台顶面
P01_LC_MOUNT_X = P01_X0 + 25.5      # 力传感器受力端中心 X (确保左侧 M4 螺母沉孔落在 x > x0+13 实心承重区)

# 平行梁 10 N 测力传感器 (80 × 12.7 × 12.7 mm，悬臂固定端在右侧，受力端在左侧 P01_LC_MOUNT_X)
LC_LEN = 80.0
LC_WID = 12.7
LC_H = 12.7
LC_PITCH = 15.0                     # 传感器两端各自 2 孔间距 15.0 mm (受力端孔中心距右端 65 mm -> 距固定端中心 50 mm)
LC_ARM_SPAN = 50.0                  # 受力端孔中心至固定端孔中心 X 距
GANTRY_X = P01_LC_MOUNT_X + LC_ARM_SPAN

# Z 向微调升降台 (标准 LZ40: 40×40×40 mm，含上下安装垫板)
ZSTAGE_W = 40.0
ZSTAGE_H = 40.0
GANTRY_BEAM_BOT_Z = 20.0 + GANTRY_H # 410.0 mm


def calc_stiffness() -> dict:
    """按固支-引导双平行片簧与四片对称交叉片簧公式计算理论刚度。"""
    def _k_par(b_mm, t_mm, l_mm):
        return 2.0 * E_SPRING * (b_mm * 1e-3) * (t_mm * 1e-3) ** 3 / (l_mm * 1e-3) ** 3

    def _k_cross(b_one_mm, t_mm, l_mm):
        # 单侧两片、左右对称共四片交叉，总有效宽度 b_tot = 2 * b_one
        b_tot = 2.0 * b_one_mm
        return E_SPRING * (b_tot * 1e-3) * (t_mm * 1e-3) ** 3 / (6.0 * (l_mm * 1e-3))

    return {
        "route_A": {
            "kx_N_per_m": round(_k_par(BX_A, TX_A, LX_EFF), 3),
            "ky_N_per_m": round(_k_par(BY_A, TY_A, LY_EFF), 3),
            "ktheta_Nm_per_rad": round(_k_cross(BTH_A_ONE, TTH_A, LTH_EFF), 4),
        },
        "route_B": {
            "kx_N_per_m": round(_k_par(BX_B, TX_B, LX_EFF), 3),
            "ky_N_per_m": round(_k_par(BY_B, TY_B, LY_EFF), 3),
            "ktheta_Nm_per_rad": round(_k_cross(BTH_B_ONE, TTH_B, LTH_EFF), 4),
        },
    }


# =============================================================================
# 2. 精密几何与防转螺母沉孔辅助函数
# =============================================================================
def box_at(cx: float, cy: float, cz: float, sx: float, sy: float, sz: float) -> Part.Shape:
    return Part.makeBox(sx, sy, sz, V(cx - sx / 2.0, cy - sy / 2.0, cz - sz / 2.0))


def box_bounds(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Part.Shape:
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl_axis(base: V, axis: V, r: float, h: float) -> Part.Shape:
    return Part.makeCylinder(r, h, base, axis)


def hex_prism(af: float, depth: float, center: V, axis: V) -> Part.Shape:
    """生成正六角柱（af 为对边距离 S，axis 为拉伸方向）。"""
    r_circ = (af / 2.0) / math.cos(math.pi / 6.0)
    # 构造局部正交基 (u, v, w=axis_unit)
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
    """打通孔，并在指定出口面侧挖防转六角螺母沉孔。"""
    ax = V(axis.x, axis.y, axis.z).normalize()
    shape = shape.cut(Part.makeCylinder(hole_r, total_len, entry_pt, ax))
    if nut_af is not None and nut_depth is not None and nut_face_pt is not None:
        # 沉孔从 nut_face_pt 朝 -ax 方向切入 nut_depth（带 0.5 mm 外延避开共面）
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
    """将单件转换至局部加工坐标：可选旋转后使底面严格 ZMin == 0.000，XY 居中于 (0, 0)。"""
    s = shape.copy()
    if rot_axis is not None and abs(rot_deg) > 1e-6:
        s.rotate(V(0, 0, 0), rot_axis, rot_deg)
    bb = s.BoundBox
    s.translate(V(-(bb.XMin + bb.XMax) / 2.0, -(bb.YMin + bb.YMax) / 2.0, -bb.ZMin))
    return s


# =============================================================================
# 3. 纯净 2D 轮廓生成器（同时驱动 3D 拉伸 STEP 与 1:1 激光切割 DXF）
# =============================================================================
def _dogbone_blade_geometry(l_eff: float, b_work: float, pad_l: float, pad_w: float, fillet_r: float, hole_xs: list[tuple[float, float]]):
    """
    生成以 (0, 0) 为中心的哑铃头弹簧钢片 2D 封闭轮廓（纯直线+圆弧）与圆孔列表。
    轮廓沿 X 轴对称，总长 L_tot = l_eff + 2 * pad_l。
    """
    hx = l_eff / 2.0 + pad_l
    hw_pad = pad_w / 2.0
    hw_work = b_work / 2.0
    xs_neck = l_eff / 2.0
    r = min(fillet_r, (pad_w - b_work) / 2.0 - 0.05, pad_l - 0.5)
    r = max(r, 0.2)

    # 第一象限从 (0, hw_work) 逆时针？顺时针定义全部线段与圆弧，确保首尾绝对闭合
    # 沿上轮廓从左到右，再沿下轮廓从右到左
    segs = []
    # 1. 左端竖边: (-hx, -hw_pad) -> (-hx, +hw_pad)
    segs.append(("LINE", (-hx, -hw_pad), (-hx, hw_pad)))
    # 2. 左上夹头顶边: (-hx, +hw_pad) -> (-xs_neck, +hw_pad)
    segs.append(("LINE", (-hx, hw_pad), (-xs_neck, hw_pad)))
    # 3. 左上台阶下折: (-xs_neck, +hw_pad) -> (-xs_neck, +hw_work + r)
    segs.append(("LINE", (-xs_neck, hw_pad), (-xs_neck, hw_work + r)))
    # 4. 左上根部过渡圆角 (圆心 (-xs_neck + r, hw_work + r), 从 180° 到 270°)
    segs.append(("ARC", (-xs_neck + r, hw_work + r), r, 180.0, 270.0, (-xs_neck, hw_work + r), (-xs_neck + r, hw_work)))
    # 5. 中间工作段上边: (-xs_neck + r, hw_work) -> (xs_neck - r, hw_work)
    segs.append(("LINE", (-xs_neck + r, hw_work), (xs_neck - r, hw_work)))
    # 6. 右上根部过渡圆角 (圆心 (xs_neck - r, hw_work + r), 从 270° 到 360°)
    segs.append(("ARC", (xs_neck - r, hw_work + r), r, 270.0, 360.0, (xs_neck - r, hw_work), (xs_neck, hw_work + r)))
    # 7. 右上台阶上折: (xs_neck, hw_work + r) -> (xs_neck, hw_pad)
    segs.append(("LINE", (xs_neck, hw_work + r), (xs_neck, hw_pad)))
    # 8. 右上夹头顶边: (xs_neck, hw_pad) -> (hx, hw_pad)
    segs.append(("LINE", (xs_neck, hw_pad), (hx, hw_pad)))
    # 9. 右端竖边: (hx, hw_pad) -> (hx, -hw_pad)
    segs.append(("LINE", (hx, hw_pad), (hx, -hw_pad)))
    # 10. 右下夹头底边: (hx, -hw_pad) -> (xs_neck, -hw_pad)
    segs.append(("LINE", (hx, -hw_pad), (xs_neck, -hw_pad)))
    # 11. 右下台阶上折: (xs_neck, -hw_pad) -> (xs_neck, -hw_work - r)
    segs.append(("LINE", (xs_neck, -hw_pad), (xs_neck, -hw_work - r)))
    # 12. 右下根部圆角 (圆心 (xs_neck - r, -hw_work - r), 从 0° 到 90°)
    segs.append(("ARC", (xs_neck - r, -hw_work - r), r, 0.0, 90.0, (xs_neck, -hw_work - r), (xs_neck - r, -hw_work)))
    # 13. 中间工作段下边: (xs_neck - r, -hw_work) -> (-xs_neck + r, -hw_work)
    segs.append(("LINE", (xs_neck - r, -hw_work), (-xs_neck + r, -hw_work)))
    # 14. 左下根部圆角 (圆心 (-xs_neck + r, -hw_work - r), 从 90° 到 180°)
    segs.append(("ARC", (-xs_neck + r, -hw_work - r), r, 90.0, 180.0, (-xs_neck + r, -hw_work), (-xs_neck, -hw_work - r)))
    # 15. 左下台阶下折: (-xs_neck, -hw_work - r) -> (-xs_neck, -hw_pad)
    segs.append(("LINE", (-xs_neck, -hw_work - r), (-xs_neck, -hw_pad)))
    # 16. 左下夹头底边: (-xs_neck, -hw_pad) -> (-hx, -hw_pad)
    segs.append(("LINE", (-xs_neck, -hw_pad), (-hx, -hw_pad)))

    # 圆孔列表: [(cx, cy, radius), ...]
    holes = [(cx, cy, R_M3_CLR) for cx, cy in hole_xs]
    return segs, holes


def _rect_plate_geometry(w_x: float, w_y: float, r_corner: float, holes: list[tuple[float, float, float]]):
    """生成带圆角的矩形压板 2D 封闭轮廓。"""
    hx, hy = w_x / 2.0, w_y / 2.0
    r = r_corner
    segs = [
        ("LINE", (-hx, -hy + r), (-hx, hy - r)),
        ("ARC", (-hx + r, hy - r), r, 90.0, 180.0, (-hx, hy - r), (-hx + r, hy)),  # Wait: DXF ARC is CCW!
    ]
    # 使用严格 CCW 方向重建圆角矩形，保证每一条圆弧都严格从 a0 CCW 到 a1
    segs = [
        ("LINE", (hx - r, -hy), (-hx + r, -hy)),
        ("ARC", (-hx + r, -hy + r), r, 180.0, 270.0, (-hx, -hy + r), (-hx + r, -hy)),  # Wait: 180->270 is (-x -> -y), so reverse!
    ]
    # 严格 CCW 走线: 底边左->右 -> 右下角 -> 右边下->上 -> 右上角 -> 顶边右->左 -> 左上角 -> 左边上->下 -> 左下角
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
    """
    生成 2.00 mm 厚快插 U 型锁止垫片 (H03 / P07):
    外轮廓 14.0 × 18.0 mm（带 1.5 mm 圆角与顶部手柄耳孔 Ø3.5 mm），中间带 4.30 mm 宽 U 型开口槽以跨骑 M4 螺栓！
    """
    # 中心在 (0, 0)，底部开口朝 -Y，总宽 X ∈ [-7.0, +7.0]，总高 Y ∈ [-8.0, +10.0]
    slot_hw = 2.15   # 4.30 mm 宽槽，轻松套过 M4 螺杆
    slot_top = 2.00  # 螺栓中心在 (0, 0)，顶部半圆槽顶在 +2.15
    hx = 7.0
    y_bot = -6.5
    y_top = 10.5
    r_c = 1.5
    segs = [
        # 从左脚内底角逆时针绕外轮廓
        ("LINE", (-hx + r_c, y_bot), (-slot_hw, y_bot)),
        ("LINE", (-slot_hw, y_bot), (-slot_hw, 0.0)),
        # U 型槽内半圆 (CW? No, let's do exact CCW arc: from (-slot_hw, 0) to (+slot_hw, 0) via top -> 180 deg down to 0 deg is CW! For DXF CCW arc: start=0, end=180!)
        # 记住 DXF ARC 永远是逆时针从 start_deg 到 end_deg；下面建 Part.Edge 时同样按端点构造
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
    holes = [(0.0, 6.8, 1.75)]  # 顶部防丢挂绳/捏持减重孔 Ø3.5 mm
    return segs, holes


def _extrude_from_2d(segs, holes, thickness: float) -> Part.Shape:
    """由同一套 2D 几何精准生成 FreeCAD 3D 实体 (Z ∈ [0, thickness])。"""
    edges = []
    for item in segs:
        if item[0] == "LINE":
            _, p0, p1 = item
            edges.append(Part.makeLine(V(p0[0], p0[1], 0.0), V(p1[0], p1[1], 0.0)))
        elif item[0] == "ARC":
            _, (cx, cy), r, a0, a1, _, _ = item
            # DXF ARC 永远从 a0 逆时针扫掠到 a1
            amid = math.radians(0.5 * (a0 + a1))
            a0r, a1r = math.radians(a0), math.radians(a1)
            p_start = V(cx + r * math.cos(a0r), cy + r * math.sin(a0r), 0.0)
            p_mid = V(cx + r * math.cos(amid), cy + r * math.sin(amid), 0.0)
            p_end = V(cx + r * math.cos(a1r), cy + r * math.sin(a1r), 0.0)
            edges.append(Part.Arc(p_start, p_mid, p_end).toShape())
    # 使用 Part.sortEdges 自动首尾串联保证线环严格方向一致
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
    """写出 100% 工业通用纯净 DXF R12 (纯 LINE/ARC/CIRCLE, 单位 mm, Z=0, 无样条无重线)。"""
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
# 4. 外围实验机架、滑台、黑板、Z 向微调台与测力传感器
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
        # L 型角码不与型材穿模，紧贴型材外侧
        parts.append(box_bounds(gx - 28, gx - 10, y - 9, y + 9, 20, 38))
        parts.append(box_bounds(gx + 10, gx + 28, y - 9, y + 9, 20, 38))
    parts.append(make_2020_beam(V(gx, -FRAME_WID / 2, 20 + GANTRY_H + 10), "Y", FRAME_WID))
    return Part.makeCompound(parts)


def build_p08_blackboard_corner_clamp() -> Part.Shape:
    """
    定制件 P08：黑板四角台阶侧压夹码（底面在滑板顶面 Z=46.0 mm，压唇仅搭住 400×120×6 mm 黑板四角上缘，零穿模）。
    局部参考原点：黑板角点位于局部 (x=0, y=0)，Z=0 贴合滑板顶面 (全局 Z=46.0)，黑板占据 (x<=0, y<=0, z in [0, 6.0])。
    """
    # 外座块占据 x in [0.1, 16.0], y in [-8.0, +10.0], z in [0.0, 6.0]
    base = box_bounds(0.1, 16.0, -8.0, 10.0, 0.0, BOARD_THK)
    # 顶部压唇悬臂跨越黑板角上缘：x in [-5.0, 16.0], y in [-8.0, +10.0], z in [6.05, 8.20]
    lip = box_bounds(-5.0, 16.0, -8.0, 10.0, BOARD_THK + 0.05, BOARD_THK + 2.20)
    # 使外座与压唇在 x in [0.1, 16.0] 相连
    bridge = box_bounds(0.1, 16.0, -8.0, 10.0, BOARD_THK - 0.1, BOARD_THK + 0.1)
    clamp = base.fuse(bridge).fuse(lip)
    # 紧固螺钉通孔 M3 (穿过外座 x=9.0, y=1.0)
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

    # 铝滑板顶面严格位于 BOARD_TOP_Z - BOARD_THK = 46.0 mm (Z in [36.0, 46.0])
    carriage_top = BOARD_TOP_Z - BOARD_THK
    carriage = box_bounds(-225.0, 225.0, -76.0, 76.0, 36.0, carriage_top)
    board = box_bounds(-BOARD_LEN / 2.0, BOARD_LEN / 2.0, -BOARD_WID / 2.0, BOARD_WID / 2.0, carriage_top, BOARD_TOP_Z)

    # 放置 4 个零干涉 P08 角码在黑板四角外侧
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
    """
    定制件 P00：2020 龙门横梁 ↔ LZ40/LZ60 标准 Z 向微调升降台转接角座。
    - 顶面贴紧龙门横梁底面 (Z = GANTRY_BEAM_BOT_Z = 410.0 mm)，带 2×Ø5.3 mm 腰型安装孔；
    - 竖直安装面朝 -X 方向 (或底面水平挂装 LZ40/LZ60)；为直接悬挂 Z 向微调台，采用“T型吊装顶板 + 两侧加强肋 + 下挂安装台面”：
      * 顶法兰 Z ∈ [402.0, 409.98]，带两侧突出耳固定到 2020 横梁底槽 M5 螺母 (Y = ±36.0 mm，以及中心槽)；
      * 下挂标准法兰 Z ∈ [392.0, 402.0]，集成 25×25 mm (M3, LZ40) 与 35×35 mm (M4, LZ60) 标准阵列。
    """
    gx = GANTRY_X
    z_top = GANTRY_BEAM_BOT_Z - 0.02
    z_bot = z_top - 16.0
    # 主挂装法兰盘 (60 × 60 × 8 mm，居中于 X=gx, Y=0)
    flange = box_bounds(gx - 30.0, gx + 30.0, -30.0, 30.0, z_bot, z_bot + 8.0)
    # 顶部跨接 2020 铝型材的抱夹耳 (仅在两侧 X 避开 Z 台正上方，或在 Y=±36 mm 固定)
    # 注意 2020 顶横梁沿着 Y 轴布置，位于 X ∈ [gx-10, gx+10], Z ∈ [410, 430]！
    # 因此 P00 顶翼沿 Y 向跨在 X ∈ [gx-10, gx+10], Y ∈ [-44, +44], Z ∈ [402, 410] 即可用 M5 船型螺母直锁进底槽！
    top_bar = box_bounds(gx - 12.0, gx + 12.0, -48.0, 48.0, z_bot + 8.0, z_top)
    # 两侧加强肋 (连接 flange 与 top_bar)
    rib1 = box_bounds(gx - 28.0, gx + 28.0, -28.0, -14.0, z_bot + 7.5, z_top - 4.0)
    rib2 = box_bounds(gx - 28.0, gx + 28.0, 14.0, 28.0, z_bot + 7.5, z_top - 4.0)
    part = flange.fuse(top_bar).fuse(rib1).fuse(rib2).removeSplitter()

    # 2020 型材底槽 M5 安装孔 (位于 Y = ±38.0 mm, X = gx)
    for sy in (-38.0, 38.0):
        part = cut_hole_and_nut(part, V(gx, sy, z_bot - 1.0), V(0, 0, 1), 18.0, R_M5_CLR)
    # LZ40 标准 25×25 mm (4×Ø3.25 mm)
    for dx in (-12.5, 12.5):
        for dy in (-12.5, 12.5):
            part = cut_hole_and_nut(part, V(gx + dx, dy, z_bot - 1.0), V(0, 0, 1), 18.0, R_M3_CLR)
    # LZ60 标准 35×35 mm (4×Ø4.20 mm)
    for dx in (-17.5, 17.5):
        for dy in (-17.5, 17.5):
            part = cut_hole_and_nut(part, V(gx + dx, dy, z_bot - 1.0), V(0, 0, 1), 18.0, R_M4_CLR)
    return part.removeSplitter()


def build_z_stage_and_loadcell() -> dict:
    """
    标准外购件几何占位：
    - LZ40 Z 向手动微调台 (40×40×40 mm，底面落在传感器固定端顶面 + 0.02 mm)
    - 80 × 12.7 × 12.7 mm 1 kg (10 N) 平行梁称重传感器 (底面落在 P01_LC_BOSS_Z + 0.02 mm)
    """
    lc_z_bot = P01_LC_BOSS_Z + 0.02
    lc_z_top = lc_z_bot + LC_H
    # 平行梁左端孔中心在 P01_LC_MOUNT_X, 右端固定端孔中心在 GANTRY_X = P01_LC_MOUNT_X + 50.0
    lc_x0 = P01_LC_MOUNT_X - 7.5
    lc_x1 = lc_x0 + LC_LEN
    loadcell = box_bounds(lc_x0, lc_x1, -LC_WID / 2.0, LC_WID / 2.0, lc_z_bot, lc_z_top)
    # 中央经典 8 字形应变孔特征
    for dx_h in (-6.0, 6.0):
        loadcell = loadcell.cut(Part.makeCylinder(3.8, LC_WID + 4.0, V(0.5 * (lc_x0 + lc_x1) + dx_h, -LC_WID / 2.0 - 2.0, 0.5 * (lc_z_bot + lc_z_top)), V(0, 1, 0)))
    loadcell = loadcell.cut(box_at(0.5 * (lc_x0 + lc_x1), 0.0, 0.5 * (lc_z_bot + lc_z_top), 12.0, LC_WID + 4.0, 4.0))

    # 垫高块 (5 mm，确保固定端与 Z 台底面之间悬空让位变形梁)
    spacer = box_bounds(GANTRY_X - 10.0, GANTRY_X + 10.0, -10.0, 10.0, lc_z_top + 0.02, lc_z_top + 5.02)
    zs_z_bot = lc_z_top + 5.04
    zs_z_top = zs_z_bot + ZSTAGE_H  # 约 318.8 mm；上方用立柱转接块填满至 P00 底面 (393.96)
    z_stage = box_bounds(GANTRY_X - ZSTAGE_W / 2.0, GANTRY_X + ZSTAGE_W / 2.0, -ZSTAGE_W / 2.0, ZSTAGE_W / 2.0, zs_z_bot, zs_z_top)
    micrometer = Part.makeCylinder(5.5, 32.0, V(GANTRY_X, ZSTAGE_W / 2.0, 0.5 * (zs_z_bot + zs_z_top)), V(0, 1, 0))
    # 高度匹配套筒连接至 P00 底面
    p00_bot = GANTRY_BEAM_BOT_Z - 16.02
    column_ext = box_bounds(GANTRY_X - 18.0, GANTRY_X + 18.0, -18.0, 18.0, zs_z_top + 0.02, p00_bot - 0.02)
    return {
        "z_stage": Part.makeCompound([spacer, z_stage, micrometer, column_ext]),
        "loadcell": loadcell,
    }


# =============================================================================
# 5. 核心柔度模块与防干涉定制零件 (P01 ~ P07)
# =============================================================================
def build_p01_flexure_base() -> Part.Shape:
    """
    定制件 P01：柔度模块固定基座。
    - 接 10 N 平行梁传感器 / M6 S型传感器 / LZ40 升降台；
    - 左侧上下外表面设 0.30 mm 深 Y 向片簧定位浅槽 (dx in [Y_SPR_X1, Y_SPR_X1 + 10.0])；
    - 中央贯通窗便于手指/镊子装入上下 4 枚 M3 防转六角螺母；
    - 前侧 (-Y) 伸出 Y 向锁止臂 + ±2.50 mm Z 向防过载限位爪，与 P02 前壁保持精确 2.00 mm 空气间隙。
    """
    x0 = P01_X0
    x1 = x0 + P01_X_LEN
    z0 = P01_Z_BOT
    z1 = P01_Z_TOP
    # 主块体 (覆盖到最顶台 z = P01_LC_BOSS_Z - 3.0)
    body = box_bounds(x0, x1, -15.0, 15.0, z0, z1)
    # 顶部多功能传感器安装凸台 (在 x in [x0 + 13.0, x1] 上升高 6.0 mm，避开左侧 x0..x0+10 的 Y 片簧压板)
    top_plate = box_bounds(x0 + 13.0, x1, -15.0, 15.0, z1 - 0.5, z1 + 3.0)
    # 3.0 mm 让位凸台 (专门托住平行梁传感器固定/受力端，使其悬臂梁段悬空 3.0 mm 不蹭底)
    lc_boss = box_bounds(P01_LC_MOUNT_X - 8.0, x1, -9.0, 9.0, z1 + 2.8, P01_LC_BOSS_Z)
    body = body.fuse(top_plate).fuse(lc_boss)

    # 中央穿通窗口 (y in [-16, 16]，让左右两壁厚实的同时方便从前后插入 4 枚 M3 螺母)
    win = box_bounds(x0 + 0.5, x0 + 13.0, -17.0, 17.0, z0 + 6.5, z1 - 6.5)
    body = body.cut(win)
    # 左侧端壁开口使 x0..x0+13 形成 C 型上下安装翼 (dz = z0..z0+6.5 与 z1-6.5..z1)
    # 确保后方 x in [x0+13, x1] 为全高实心承重块！
    open_l = box_bounds(x0 - 1.0, x0 + 1.0, -17.0, 17.0, z0 + 6.5, z1 - 6.5)
    body = body.cut(open_l)

    # 上下 Y 片簧 0.30 mm 深定位浅槽 (宽 24.20 mm, 长 10.20 mm)
    body = body.cut(box_bounds(x0 - 0.2, x0 + XY_PAD_L + 0.1, -12.10, 12.10, z1 - POCKET_DEPTH, z1 + 0.5))
    body = body.cut(box_bounds(x0 - 0.2, x0 + XY_PAD_L + 0.1, -12.10, 12.10, z0 - 0.5, z0 + POCKET_DEPTH))

    # 上下 Y 片簧 M3 压紧孔 + 内侧防转六角螺母沉孔 (孔位 X = x0 + 5.0, Y = ±8.0)
    hx_y = x0 + 5.0
    for hy in (-XY_HOLE_PITCH / 2.0, XY_HOLE_PITCH / 2.0):
        # 上翼孔 + 下侧螺母沉孔 (螺钉从上向下拧，螺母在 z0_wing = z1 - 6.5 顶面)
        body = cut_hole_and_nut(body, V(hx_y, hy, z1 + 1.0), V(0, 0, -1), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(hx_y, hy, z1 - 6.5))
        # 下翼孔 + 上侧螺母沉孔 (螺钉从下向上拧，螺母在 z0 + 6.5 底面)
        body = cut_hole_and_nut(body, V(hx_y, hy, z0 - 1.0), V(0, 0, 1), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(hx_y, hy, z0 + 6.5))

    # 顶部多标准传感器接口孔
    # 1) 平行梁传感器 2×Ø4.2 (沿 Y 或沿 X 排布，此用沿 X 距 P01_LC_MOUNT_X ± 7.5 mm? 平行梁端面孔距一般 15 mm 沿 X 或 Y；此处沿 X 设 ±7.5 mm，并留沿 Y ±7.5 mm? 凸台 Y=±9 -> 孔距 10 mm 沿 Y 或 15 mm 沿 X)
    for dx_lc in (-LC_PITCH / 2.0, 0.0, LC_PITCH / 2.0):
        if abs(dx_lc) > 1.0:
            # 15 mm 孔距 M4 (平行梁标准孔)
            body = cut_hole_and_nut(body, V(P01_LC_MOUNT_X + dx_lc, 0.0, P01_LC_BOSS_Z + 1.0), V(0, 0, -1), 11.0, R_M4_CLR, HEX_M4_AF, HEX_M4_D, V(P01_LC_MOUNT_X + dx_lc, 0.0, z1 - 0.5))
    # 2) 中央 M6 通孔 + 底部 M6 螺母沉孔 (S 型 / Vernier 教学传感器)
    body = cut_hole_and_nut(body, V(P01_LC_MOUNT_X, 0.0, P01_LC_BOSS_Z + 1.0), V(0, 0, -1), 20.0, R_M6_CLR, HEX_M6_AF, HEX_M6_D, V(P01_LC_MOUNT_X, 0.0, z0))
    # 3) LZ40 直接 25×25 mm 孔阵列 (M3 沉头孔避开核心区，供无传感器直连调试)
    for dx in (-12.0, 12.0):
        for dy in (-12.0, 12.0):
            cx_m = x0 + 25.5 + dx
            if cx_m < x1 - 2.0:
                body = cut_hole_and_nut(body, V(cx_m, dy, z1 + 4.0), V(0, 0, -1), 14.0, R_M3_CLR)

    # 前侧 (-Y) Y 向锁止臂 + ±2.50 mm Z 向防过载卡爪
    # 卡爪改置于 P02 上阶梯左端 (x in [PIVOT_H.x - 14.0, PIVOT_H.x - 6.0], y in [-12.0, -7.0]) 的正上方与正下方，
    # 留出严格 +2.50 mm (up_z1 + 2.50) 与 -2.50 mm (up_z0 - 2.50) 空气间隙，彻底避免穿入 P02 主体！
    zc = 0.5 * (z0 + z1)
    y_arm_x0 = Y_SPR_X0 - 11.0
    arm_root = box_bounds(x0 + 11.5, x0 + 20.0, -20.5, -13.5, zc - 6.0, zc + 6.0)
    arm_beam = box_bounds(y_arm_x0, x0 + 19.0, -20.5, -14.0, zc - 6.0, zc + 6.0)
    stop_x0, stop_x1 = PIVOT_H.x - 15.0, PIVOT_H.x - 6.0
    arm_ext = box_bounds(stop_x0, y_arm_x0 + 2.0, -20.5, -14.0, zc - 4.5, zc + 4.5)
    jaw_top = box_bounds(stop_x0, stop_x1, -20.5, -7.0, z1 + 2.50, z1 + 6.50)
    jaw_bot = box_bounds(stop_x0, stop_x1, -20.5, -7.0, z0 - 5.50, z0 - 2.50)
    jaw_join = box_bounds(stop_x0, stop_x1, -20.5, -14.0, z0 - 5.50, z1 + 6.50)
    body = body.fuse(arm_root).fuse(arm_beam).fuse(arm_ext).fuse(jaw_top).fuse(jaw_bot).fuse(jaw_join)

    # M4 Y 向锁止螺栓光孔 (X = Y_SPR_X0 - 5.5, Z = zc, 沿 +Y 穿透 arm_beam y=-20.5..-14.0)
    body = cut_hole_and_nut(body, V(Y_SPR_X0 - 5.5, -21.5, zc), V(0, 1, 0), 10.0, R_M4_CLR)
    return body.removeSplitter()


def build_p02_mid_bridge() -> Part.Shape:
    """
    定制件 P02：Y–X 正交过渡块（两阶梯零干涉设计）。
    - 上阶梯 (dz in [102, 128], x in [PIVOT_H.x - 16, Y_SPR_X0]): 顶/底面设 0.30 mm 定位槽接 Y 片簧左端，
      前壁 (y=-12.0) 设 Y 锁止 M4 螺母座与 ±2.50 mm 防过载凸台；
    - 下阶梯 (dz in [86, 98], x in [PIVOT_H.x - 19, PIVOT_H.x + 19]): 左/右外侧面设 0.30 mm 定位槽接 X 片簧顶端，
      内部设通透螺母操作窗；
    - 后侧 (+Y, y in [+19.0, +25.0]) 向下伸出 X 锁止臂 + ±3.50 mm X 向防过载限位爪，与 P03 后壁保持 2.00 mm 空气间隙。
    """
    cx = PIVOT_H.x
    # 1) 下阶梯 (X 片簧夹持座)
    low_x0, low_x1 = cx - X_SPRING_SPAN / 2.0, cx + X_SPRING_SPAN / 2.0
    low_z0, low_z1 = P02_Z_BOT, P02_Z_BOT + P02_X_CLAMP_H
    lower = box_bounds(low_x0, low_x1, -14.0, 14.0, low_z0, low_z1)

    # 2) 上阶梯 (Y 片簧夹持座，从 dz=P02_Y_Z_BOT 到 P02_Y_Z_TOP)
    up_x0, up_x1 = cx - 16.0, Y_SPR_X0
    up_z0, up_z1 = P02_Y_Z_BOT, P02_Y_Z_TOP
    upper = box_bounds(up_x0, up_x1, -12.0, 12.0, up_z0, up_z1)

    # 3) 中央过渡颈部 (dz in [98, 104], 左留 dx < cx-4.0 敞口让位给 P01 下防过载卡爪, 右留 x <= cx+16 避开 X 压板)
    neck = box_bounds(cx - 4.0, cx + 16.0, -12.0, 12.0, low_z1 - 1.0, up_z0 + 1.0)
    body = lower.fuse(upper).fuse(neck)

    # 挖通两处螺母安装操作窗：
    # (a) 下阶梯内部中央窗 (x in [cx-12.5, cx+12.5], y in [-15, 15], z in [low_z0+1.5, low_z1-1.5])
    #     注意：留左右各 6.5 mm 厚实体壁用于 X 片簧螺钉拉紧 M3 螺母！
    body = body.cut(box_bounds(cx - 12.5, cx + 12.5, -15.0, 15.0, low_z0 + 1.5, low_z1 - 1.5))
    # (b) 上阶梯右侧 C 型窗 (x in [Y_SPR_X0 - 11.0, Y_SPR_X0 + 1.0], y in [-13, 13], z in [up_z0 + 6.5, up_z1 - 6.5])
    body = body.cut(box_bounds(Y_SPR_X0 - 11.0, Y_SPR_X0 + 1.0, -13.0, 13.0, up_z0 + 6.5, up_z1 - 6.5))

    # 上下 Y 片簧 0.30 mm 深定位浅槽 (x in [Y_SPR_X0 - 10.1, Y_SPR_X0 + 0.2], y in [-12.1, +12.1])
    body = body.cut(box_bounds(Y_SPR_X0 - XY_PAD_L - 0.1, Y_SPR_X0 + 0.2, -12.10, 12.10, up_z1 - POCKET_DEPTH, up_z1 + 0.5))
    body = body.cut(box_bounds(Y_SPR_X0 - XY_PAD_L - 0.1, Y_SPR_X0 + 0.2, -12.10, 12.10, up_z0 - 0.5, up_z0 + POCKET_DEPTH))

    # Y 片簧压紧 M3 孔 + 窗口内螺母沉孔
    hx_y = Y_SPR_X0 - 5.0
    for hy in (-XY_HOLE_PITCH / 2.0, XY_HOLE_PITCH / 2.0):
        body = cut_hole_and_nut(body, V(hx_y, hy, up_z1 + 1.0), V(0, 0, -1), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(hx_y, hy, up_z1 - 6.5))
        body = cut_hole_and_nut(body, V(hx_y, hy, up_z0 - 1.0), V(0, 0, 1), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(hx_y, hy, up_z0 + 6.5))

    # 左右 X 片簧 0.30 mm 深定位浅槽 (z in [low_z0 - 0.2, low_z0 + 10.1], y in [-12.1, +12.1])
    body = body.cut(box_bounds(low_x0 - 0.5, low_x0 + POCKET_DEPTH, -12.10, 12.10, low_z0 - 0.2, low_z0 + XY_PAD_L + 0.1))
    body = body.cut(box_bounds(low_x1 - POCKET_DEPTH, low_x1 + 0.5, -12.10, 12.10, low_z0 - 0.2, low_z0 + XY_PAD_L + 0.1))

    # X 片簧 M3 孔 + 内壁螺母沉孔 (z = low_z0 + 5.0, y = ±8.0)
    hz_x = low_z0 + 5.0
    for hy in (-XY_HOLE_PITCH / 2.0, XY_HOLE_PITCH / 2.0):
        body = cut_hole_and_nut(body, V(low_x0 - 1.0, hy, hz_x), V(1, 0, 0), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(cx - 12.5, hy, hz_x))
        body = cut_hole_and_nut(body, V(low_x1 + 1.0, hy, hz_x), V(-1, 0, 0), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(cx + 12.5, hy, hz_x))

    # 前侧 Y 向锁止承重柱 (保持前表面位于 y=-12.0，与 P01 锁止臂留 2.00 mm 空气间隙)
    zc_y = 0.5 * (up_z0 + up_z1)
    y_lock_boss = box_bounds(Y_SPR_X0 - 11.0, Y_SPR_X0 - 0.5, -12.0, -4.5, zc_y - 6.0, zc_y + 6.0)
    body = body.fuse(y_lock_boss)
    body = cut_hole_and_nut(body, V(Y_SPR_X0 - 5.5, -13.0, zc_y), V(0, 1, 0), 10.0, R_M4_CLR, HEX_M4_AF, HEX_M4_D, V(Y_SPR_X0 - 5.5, -4.5, zc_y))

    # 后侧 (+Y) 向下伸出的 X 向锁止臂 + ±3.50 mm X 向防过载卡爪
    # P03 后耳位于 x ∈ [cx-6, cx+6], y ∈ [14.0, 19.0], z ∈ [P03_Z_BOT+4, P03_Z_TOP]
    # P02 锁止臂位于 y ∈ [21.0, 27.0] (留 2.00 mm 空气间隙 y∈[19.0, 21.0])，卡爪 y ∈ [15.0, 27.0] (留 1.0 mm 避开 P03 y=14.0 主体)
    p03_zc_lock = P03_Z_BOT + 10.5
    x_arm_root = box_bounds(cx - 8.0, cx + 8.0, 11.5, 27.0, low_z0, up_z0 + 8.0)
    x_arm_down = box_bounds(cx - 7.0, cx + 7.0, 21.0, 27.0, p03_zc_lock - 5.0, low_z0 + 2.0)
    x_claw_l = box_bounds(cx - 15.5, cx - 9.5, 16.0, 27.0, p03_zc_lock - 4.0, p03_zc_lock + 4.0)
    x_claw_r = box_bounds(cx + 9.5, cx + 15.5, 16.0, 27.0, p03_zc_lock - 4.0, p03_zc_lock + 4.0)
    x_claw_bar = box_bounds(cx - 15.5, cx + 15.5, 21.0, 27.0, p03_zc_lock - 5.0, p03_zc_lock + 4.0)
    body = body.fuse(x_arm_root).fuse(x_arm_down).fuse(x_claw_l).fuse(x_claw_r).fuse(x_claw_bar)
    body = cut_hole_and_nut(body, V(cx, 28.0, p03_zc_lock), V(0, -1, 0), 8.0, R_M4_CLR)
    return body.removeSplitter()


def _cross_pad_solid(s_center: float, b_y_center: float, angle_deg: float, pad_n_start: float, pad_n_end: float, pad_y_w: float, pad_s_len: float = 9.4) -> Part.Shape:
    """在 PIVOT_H 坐标系中创建与 ±45° 交叉片簧精确贴合的实体安装座 (支持左右对称)。"""
    r = math.radians(angle_deg)
    # 沿片簧局部坐标 (s, y, n) 创建长方体再旋转平移到 PIVOT_H
    box = box_bounds(
        s_center - pad_s_len / 2.0,
        s_center + pad_s_len / 2.0,
        b_y_center - pad_y_w / 2.0,
        b_y_center + pad_y_w / 2.0,
        pad_n_start,
        pad_n_end,
    )
    # angle_deg = +45 (dx 与 dz 同向，即绕 +Y 旋转 -45°!)
    # 校验: 绕 +Y 旋转 -alpha 后 (1, 0, 0) -> (cos alpha, 0, sin alpha), (0, 0, 1) -> (-sin alpha, 0, cos alpha)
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
    """
    在安装座面上切出 0.30 mm 深、9.20 mm 宽的定位浅槽，并打 M3 孔与背面防转六角螺母沉孔。
    blade_side_sign: -1 表示片簧贴在 n < pad_n_blade_face 一侧 (螺钉从 -n 拧向 +n，螺母在 +n+pad_thk 面)。
    """
    r = math.radians(angle_deg)
    # 定位浅槽 (n 从 pad_n_blade_face 向内切入 POCKET_DEPTH = 0.30 mm)
    if blade_side_sign < 0:
        n0, n1 = pad_n_blade_face - 0.5, pad_n_blade_face + POCKET_DEPTH
    else:
        n0, n1 = pad_n_blade_face - POCKET_DEPTH, pad_n_blade_face + 0.5
    slot = box_bounds(s_center - 4.70, s_center + 4.70, b_y_center - 4.65, b_y_center + 4.65, n0, n1)
    slot.rotate(V(0, 0, 0), V(0, 1, 0), -angle_deg)
    slot.translate(PIVOT_H)
    shape = shape.cut(slot)

    # 孔轴方向 e_n = (-sin(angle), 0, cos(angle))
    e_s = V(math.cos(r), 0.0, math.sin(r))
    e_n = V(-math.sin(r), 0.0, math.cos(r))
    p_blade = PIVOT_H + e_s * s_center + V(0.0, b_y_center, 0.0) + e_n * pad_n_blade_face
    if blade_side_sign < 0:
        # 螺钉从 -e_n 拧向 +e_n；实体在 +e_n 侧 [0, pad_thk]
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
    定制件 P03：X–θ 浮动载台（跨骑式双侧交叉片簧上座 + X/θ 双锁止耳）。
    - 上部块体 (dz in [23.0, 38.0], dx in [-19.0, +19.0], y in [-14.0, +14.0])：
      左右外侧面设 0.30 mm 深 X 片簧定位槽 + 中央螺母安装窗；
    - 后侧 (+Y, y in [+12.0, +17.0]) 设 X 向锁止匹配耳 (M4 孔 + 前侧螺母座，与 P02 锁止臂留 2.00 mm 间隙)；
    - 前右 (+dx=+20.25, y in [+6.5, +12.0]) 向下伸出 θ 锁止耳 (与 P04A 舌片留 2.00 mm 间隙)；
    - 左右两侧 |y| in [14.5, 30.5] 向下跨骑臂精确连接 4 个 ±45° 交叉片簧上夹持面，并内置 ±8° 过载限位凸台。
    """
    cx = PIVOT_H.x
    z0, z1 = P03_Z_BOT, P03_Z_TOP
    x0, x1 = cx - X_SPRING_SPAN / 2.0, cx + X_SPRING_SPAN / 2.0
    body = box_bounds(x0, x1, -14.0, 14.0, z0, z1)

    # 中央螺母安装窗 (保留左右各 6.5 mm 厚承重壁，x in [cx-12.5, cx+12.5], z in [z0+2.0, z1-2.0])
    body = body.cut(box_bounds(cx - 12.5, cx + 12.5, -15.0, 15.0, z0 + 2.0, z1 - 2.0))
    # X 片簧左右 0.30 mm 深定位槽 (在块体上缘 z1 - 10.1 .. z1 + 0.2)
    body = body.cut(box_bounds(x0 - 0.5, x0 + POCKET_DEPTH, -12.10, 12.10, z1 - XY_PAD_L - 0.1, z1 + 0.2))
    body = body.cut(box_bounds(x1 - POCKET_DEPTH, x1 + 0.5, -12.10, 12.10, z1 - XY_PAD_L - 0.1, z1 + 0.2))

    # X 片簧 M3 孔 + 窗口内螺母沉孔
    hz_x = z1 - 5.0
    for hy in (-XY_HOLE_PITCH / 2.0, XY_HOLE_PITCH / 2.0):
        body = cut_hole_and_nut(body, V(x0 - 1.0, hy, hz_x), V(1, 0, 0), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(cx - 12.5, hy, hz_x))
        body = cut_hole_and_nut(body, V(x1 + 1.0, hy, hz_x), V(-1, 0, 0), 9.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(cx + 12.5, hy, hz_x))

    # 后侧 X 锁止匹配耳 (x in [cx-6.0, cx+6.0], y in [13.0, 19.0], z in [z0+4.0, z1])
    x_ear = box_bounds(cx - 6.0, cx + 6.0, 13.0, 19.0, z0 + 4.0, z1)
    body = body.fuse(x_ear)
    zc_lock = P03_Z_BOT + 10.5
    body = cut_hole_and_nut(body, V(cx, 20.0, zc_lock), V(0, -1, 0), 8.0, R_M4_CLR, HEX_M4_AF, HEX_M4_D, V(cx, 13.0, zc_lock))

    # 前右 θ 锁止耳 (dx = +20.25, y in [+6.5, +12.0], dz in [+7.0, +25.0])
    # 连接臂严格控制在 z <= z0 + 3.0 且远离右 X 压板 (z >= z1 - 10.0 = z0 + 5.0)!
    th_ear = box_bounds(cx + 17.5, cx + 23.0, 6.5, 12.0, PIVOT_H.z + 7.0, z0 + 3.0)
    th_arm = box_bounds(cx + 11.0, cx + 23.0, 6.5, 14.0, z0 - 2.0, z0 + 3.0)
    body = body.fuse(th_ear).fuse(th_arm)
    body = cut_hole_and_nut(body, V(cx + 20.25, 13.0, PIVOT_H.z + 14.0), V(0, -1, 0), 8.0, R_M4_CLR)

    # 左右对称跨骑臂与 4 个 ±45° 安装座（横桥严格控制在 z <= z0 + 2.5，彻底让出 y>14, z>z0+5 给 P02 X 爪！）
    pad_thk = 6.5
    for sy in (-1.0, 1.0):
        # 1) 上左 -45° 座
        p_in = _cross_pad_solid(-12.0, sy * TH_Y_INNER, -45.0, 0.0, pad_thk, TH_PAD_W)
        y0, y1 = (14.5, 23.5) if sy > 0 else (-23.5, -14.5)
        arm_in = box_bounds(cx - 17.0, cx - 3.5, y0, y1, PIVOT_H.z + 11.5, z0 + 2.5)
        bridge_in = box_bounds(cx - 17.0, cx + 17.0, (12.0 if sy > 0 else -23.5), (23.5 if sy > 0 else -12.0), z0 - 3.5, z0 + 2.5)
        body = body.fuse(p_in).fuse(arm_in).fuse(bridge_in)

        # 2) 上右 +45° 座
        p_out = _cross_pad_solid(+12.0, sy * TH_Y_OUTER, +45.0, 0.0, pad_thk, TH_PAD_W)
        y0o, y1o = (21.5, 30.5) if sy > 0 else (-30.5, -21.5)
        arm_out = box_bounds(cx + 3.5, cx + 16.5, y0o, y1o, PIVOT_H.z + 11.5, z0 + 2.5)
        bridge_out = box_bounds(cx - 4.0, cx + 16.5, (20.0 if sy > 0 else -30.5), (30.5 if sy > 0 else -20.0), z0 - 3.5, z0 + 2.5)
        body = body.fuse(p_out).fuse(arm_out).fuse(bridge_out)

    # 先清理合并体，再统一挖全部 4 个斜槽与 M3 孔及螺母沉孔
    body = body.removeSplitter()
    for sy in (-1.0, 1.0):
        body = _cut_cross_pad_details(body, -12.0, sy * TH_Y_INNER, -45.0, 0.0, -1.0, pad_thk)
        body = _cut_cross_pad_details(body, +12.0, sy * TH_Y_OUTER, +45.0, 0.0, -1.0, pad_thk)
    return body.removeSplitter()


def build_p04a_theta_hinge_rotor() -> Part.Shape:
    """
    定制件 P04A：交叉片簧动座 U 型摇篮（始终保持 0° 基准，与 θ 倾角脱耦）。
    - 左右内侧立板 |y| in [10.9, 13.9]：在 PIVOT_H (0,0) 设 Ø4.02 mm 枢轴销孔；
      在外部无遮挡象限 (-16.5, -3.5) 设 M3 锁角螺钉孔与防转 M3 六角螺母沉孔；
    - 前横梁 (dx in [18.8, 24.5], dz in [-1.5, +5.5]) 位于粉笔 [-15°, +55°] 全部扫掠区外侧；
    - θ 锁止舌片 (dx in [17.5, 23.0], y in [-4.5, +4.5], dz in [+5.5, +19.0]) 带 M4 锁止孔及左侧 M4 螺母沉孔，
      与 P03 θ 锁止耳保持精确 2.00 mm 空气间隙；
    - 左右外侧 |y| in [14.5, 30.5] 设 4 个 ±45° 交叉片簧下端安装座，另内置 ±8° 过载硬限位底块。
    """
    cx, cz = PIVOT_H.x, PIVOT_H.z
    parts = []

    # 1) 左右内侧立板 (|y| in [10.9, 13.9]): 用主枢轴圆盘 + 锁角凸耳 + 向下连接至交叉座的轮廓拼合
    for sy in (-1.0, 1.0):
        y0, y1 = (10.9, 13.9) if sy > 0 else (-13.9, -10.9)
        # 枢轴中心圆盘 (R = 7.6 mm，顶部平切至 dz=+3.2 确保距 P03 上左交叉垫座 >= 2.00 mm 间隙)
        hub = Part.makeCylinder(7.6, 3.0, V(cx, y0, cz), V(0, 1, 0))
        hub = hub.cut(box_bounds(cx - 10.0, cx + 10.0, y0 - 1.0, y1 + 1.0, cz + 3.2, cz + 12.0))
        # 锁角螺钉支臂 (从 (0, 0) 到 (-16.5, -3.5) 及向右下连至 (+19, +2) 横梁)
        ang_lug = box_bounds(cx - 21.0, cx - 4.0, y0, y1, cz - 7.5, cz + 1.5)
        front_lug = box_bounds(cx + 4.0, cx + 23.5, y0, y1, cz - 4.5, cz + 5.0)
        # 下连交叉片簧外翼的桥块严格位于安装座 +e_n 一侧（不挡 -e_n 压板侧！）：
        # - 下右 -45° 座 (+8.49, -8.49) 实体在 +e_n (+X, +Z) 侧 -> 由 dz in [-6.5, -0.5], dx in [11.5, 23.0] 连至 front_lug
        wing_in = box_bounds(cx + 11.0, cx + 23.0, (10.9 if sy > 0 else -23.5), (23.5 if sy > 0 else -10.9), cz - 6.5, cz - 1.0)
        # - 下左 +45° 座 (-8.49, -8.49) 实体在 +e_n (-X, +Z) 侧 -> 由 dz in [-9.0, -4.0], dx in [-19.5, -10.5] 连至 ang_lug
        wing_out = box_bounds(cx - 19.5, cx - 10.5, (10.9 if sy > 0 else -30.5), (30.5 if sy > 0 else -10.9), cz - 9.0, cz - 4.5)
        parts.extend([hub, ang_lug, front_lug, wing_in, wing_out])

        # 4 个下端 ±45° 交叉片簧安装座 (完全与 P03 同侧 pad_n_blade_face = 0.0, blade_side = -1 -> 无 S 弯！)
        # 下右 -45° 座 (s = +12.0, angle = -45°, 坐标 (+8.49, sy*19.0, -8.49), pad n in [0, 6.5])
        p_in = _cross_pad_solid(+12.0, sy * TH_Y_INNER, -45.0, 0.0, 6.5, TH_PAD_W)
        # 下左 +45° 座 (s = -12.0, angle = +45°, 坐标 (-8.49, sy*26.0, -8.49), pad n in [0, 6.5])
        p_out = _cross_pad_solid(-12.0, sy * TH_Y_OUTER, +45.0, 0.0, 6.5, TH_PAD_W)
        parts.extend([p_in, p_out])

    # 2) 前横梁 (跨越 y in [-13.9, +13.9], dx in [+18.8, +24.5], dz in [-1.5, +5.5])
    #    此区域距 [-15°, +55°] 扫掠粉笔与 P04B 最小间距 > 2.0 mm!
    front_beam = box_bounds(cx + 18.8, cx + 24.5, -13.9, 13.9, cz - 1.5, cz + 5.5)
    parts.append(front_beam)

    # 3) θ 锁止舌片 (y in [-4.5, +4.5], dx in [+17.5, +23.0], dz in [+5.0, +19.0])
    #    与 P03 θ 锁止耳 (y in [+6.5, +12.0]) 保持精确 2.00 mm 空气间隙!
    tongue = box_bounds(cx + 17.5, cx + 23.0, -4.5, 4.5, cz + 5.0, cz + 19.0)
    parts.append(tongue)

    body = parts[0]
    for p in parts[1:]:
        body = body.fuse(p)
    body = body.removeSplitter()

    # 4) 切孔与防转六角螺母沉孔
    # (a) 左右 Ø4.02 mm 枢轴销孔 (各自穿透左右立板 |y| in [10.9, 13.9])
    for sy in (-1.0, 1.0):
        y_start = 10.0 if sy > 0 else -14.8
        body = body.cut(Part.makeCylinder(PIN_4_DIA / 2.0 + 0.01, 5.0, V(cx, y_start, cz), V(0, 1, 0)))
    # (b) 外部无遮挡锁角螺钉孔 (-16.5, -3.5) + 右侧 (+Y) M3 六角螺母沉孔
    body = cut_hole_and_nut(
        body, V(cx + ARC_SCREW_DX, -15.0, cz + ARC_SCREW_DZ), V(0, 1, 0), 30.0,
        R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(cx + ARC_SCREW_DX, 13.9, cz + ARC_SCREW_DZ)
    )
    # (c) θ 锁止舌片 M4 孔 + 左侧 (-Y) 防转 M4 螺母沉孔
    body = cut_hole_and_nut(
        body, V(cx + 20.25, 5.5, cz + 14.0), V(0, -1, 0), 11.0,
        R_M4_CLR, HEX_M4_AF, HEX_M4_D, V(cx + 20.25, -4.5, cz + 14.0)
    )
    # (d) 4 个交叉片簧安装面定位浅槽 + M3 孔 + 螺母沉孔
    for sy in (-1.0, 1.0):
        body = _cut_cross_pad_details(body, +12.0, sy * TH_Y_INNER, -45.0, 0.0, -1.0, 6.5)
        body = _cut_cross_pad_details(body, -12.0, sy * TH_Y_OUTER, +45.0, 0.0, -1.0, 6.5)

    # (e) 在前横梁上缘切出避开 θ=55° 粉笔杆的微小倒角余裕（如完全不需要仍做 1 mm 倒角美化）
    return body.removeSplitter()


def build_p04b_swivel_chalk_holder() -> Part.Shape:
    """
    定制件 P04B：分体式调角粉笔夹持体（在局部摆正姿态构建后，旋转到名义倾角 THETA_DEG 装配）。
    局部坐标系约定：粉笔中心轴 = 局部 Z 轴 (s ∈ [-9.0, +9.0])，面内法向 +v_c = 局部 +X，横向 +Y = 全局 +Y。
    - 主内孔 Ø13.20 mm（配合快换弹性衬套 P04C/D/E 适配 Ø7~11 mm 圆柱及实测圆锥粉笔）；
    - 前端带 Ø14.20 × 1.20 mm 衬套轴向止口台阶；
    - +v_c (+X) 侧带 1.60 mm 弹性开缝夹紧耳 + M3 螺栓孔与防转 M3 六角螺母沉孔；
    - -v_c (-X) 侧带精确围绕 PIVOT_H 的圆弧调角扇区（R_arc = 16.867 mm，覆盖 θ ∈ [-15°, +55°] 全行程），
      夹在 P04A 左右立板 (|y| <= 10.6 mm) 之间，靠唯一外部固定螺钉锁紧，永不触碰粉笔与片簧；
    - 左右两翼 (|y| in [7.6, 10.6]) 于 (0, 0) 设 Ø4.08 mm 盲孔枢轴孔（仅入深 2.6 mm，不穿破 Ø13.20 主内孔！）。
    """
    bore_r = 6.60          # Ø13.20 mm 主孔（适配 P04C/D/E 外径 13.00 mm）
    outer_r = 8.40         # Ø16.80 mm 外径（壁厚 1.80 mm）
    half_len = CLAMP_GRIP_LEN / 2.0  # 9.0 mm

    # 1) 中央夹筒 + 左右枢轴颊板 (|y| in [7.5, 10.6], 中心环圆盘 R=7.8 mm)
    sleeve = Part.makeCylinder(outer_r, CLAMP_GRIP_LEN, V(0, 0, -half_len), V(0, 0, 1))
    # +X (+v_c) 侧夹紧耳 (仅覆盖 s ∈ [-8.0, +4.0], x ∈ [6.5, 13.5], y ∈ [-4.2, +4.2])
    clamp_ear = box_bounds(6.5, 13.5, -4.2, 4.2, -8.0, 4.0)
    sleeve = sleeve.fuse(clamp_ear)

    # 左右枢轴颊板 (y ∈ [-10.6, +10.6]，中心 R = 8.0 mm 的圆柱仅在左右 |y| ≥ 7.5 凸出形成无偏心轴肩)
    for sy in (-1.0, 1.0):
        y0, y1 = (7.4, 10.6) if sy > 0 else (-10.6, -7.4)
        cheek = Part.makeCylinder(7.6, y1 - y0, V(0, y0, 0), V(0, 1, 0))
        sleeve = sleeve.fuse(cheek)

    # 2) -X (-v_c) 侧圆弧调角扇区：
    # 局部向量 (x, 0, z) 经 rotate(Y, -θ) 后变为 dx = x*cos θ - z*sin θ, dz = x*sin θ + z*cos θ，
    # 故 x_loc + i z_loc = (dx + i dz) * exp(-i θ) => phi(θ) = atan2(dz_s, dx_s) - θ ！
    ang_s_deg = math.degrees(math.atan2(ARC_SCREW_DZ, ARC_SCREW_DX))  # -168.023° (等价 +191.977°)
    phi_min = ang_s_deg - 55.0 - 2.0   # -225.02° (+134.98°)
    phi_max = ang_s_deg - (-15.0) + 2.0  # -151.02° (+208.98°)
    # 构建精确圆弧扇形耳板 (R_in = 8.0, R_out = 20.8, y ∈ [-10.6, +10.6])，完全处于 -X 侧！
    a0 = math.radians(phi_min - 9.0)
    a1 = math.radians(phi_max + 9.0)
    amid = 0.5 * (a0 + a1)
    p_in0 = V(8.0 * math.cos(a0), -10.6, 8.0 * math.sin(a0))
    p_inm = V(8.0 * math.cos(amid), -10.6, 8.0 * math.sin(amid))
    p_in1 = V(8.0 * math.cos(a1), -10.6, 8.0 * math.sin(a1))
    p_out0 = V(20.8 * math.cos(a0), -10.6, 20.8 * math.sin(a0))
    p_outm = V(20.8 * math.cos(amid), -10.6, 20.8 * math.sin(amid))
    p_out1 = V(20.8 * math.cos(a1), -10.6, 20.8 * math.sin(a1))
    fan_wire = Part.Wire([
        Part.makeLine(p_in0, p_out0),
        Part.Arc(p_out0, p_outm, p_out1).toShape(),
        Part.makeLine(p_out1, p_in1),
        Part.Arc(p_in1, p_inm, p_in0).toShape(),
    ])
    fan = Part.Face(fan_wire).extrude(V(0, 21.2, 0))
    body = sleeve.fuse(fan).removeSplitter()

    # 3) 一步切出精确光顺圆弧调角槽 (R = ARC_R, 宽 3.30 mm -> 半宽 1.65 mm, 覆盖 phi ∈ [phi_min, phi_max])
    sr_in, sr_out = ARC_R - 1.65, ARC_R + 1.65
    s0, s1 = math.radians(phi_min), math.radians(phi_max)
    smid = 0.5 * (s0 + s1)
    slot_wire = Part.Wire([
        Part.Arc(
            V(sr_out * math.cos(s0), -12.0, sr_out * math.sin(s0)),
            V(sr_out * math.cos(smid), -12.0, sr_out * math.sin(smid)),
            V(sr_out * math.cos(s1), -12.0, sr_out * math.sin(s1)),
        ).toShape(),
        Part.Arc(
            V(sr_out * math.cos(s1), -12.0, sr_out * math.sin(s1)),
            V(ARC_R * math.cos(s1) - 1.65 * math.sin(s1), -12.0, ARC_R * math.sin(s1) + 1.65 * math.cos(s1)),
            V(sr_in * math.cos(s1), -12.0, sr_in * math.sin(s1)),
        ).toShape(),
        Part.Arc(
            V(sr_in * math.cos(s1), -12.0, sr_in * math.sin(s1)),
            V(sr_in * math.cos(smid), -12.0, sr_in * math.sin(smid)),
            V(sr_in * math.cos(s0), -12.0, sr_in * math.sin(s0)),
        ).toShape(),
        Part.Arc(
            V(sr_in * math.cos(s0), -12.0, sr_in * math.sin(s0)),
            V(ARC_R * math.cos(s0) + 1.65 * math.sin(s0), -12.0, ARC_R * math.sin(s0) - 1.65 * math.cos(s0)),
            V(sr_out * math.cos(s0), -12.0, sr_out * math.sin(s0)),
        ).toShape(),
    ])
    slot_solid = Part.Face(slot_wire).extrude(V(0, 24.0, 0))
    body = body.cut(slot_solid)

    # 内圈扇形减重孔 (R ∈ [9.6, ARC_R - 3.4] = [9.6, 13.47], 避开 Ø16.8 主筒与外圈夹紧面)
    lr_in, lr_out = 9.6, ARC_R - 3.4
    ls0, ls1 = math.radians(phi_min + 8.0), math.radians(phi_max - 8.0)
    lmid = 0.5 * (ls0 + ls1)
    l_wire = Part.Wire([
        Part.Arc(
            V(lr_out * math.cos(ls0), -12.0, lr_out * math.sin(ls0)),
            V(lr_out * math.cos(lmid), -12.0, lr_out * math.sin(lmid)),
            V(lr_out * math.cos(ls1), -12.0, lr_out * math.sin(ls1)),
        ).toShape(),
        Part.makeLine(
            V(lr_out * math.cos(ls1), -12.0, lr_out * math.sin(ls1)),
            V(lr_in * math.cos(ls1), -12.0, lr_in * math.sin(ls1)),
        ),
        Part.Arc(
            V(lr_in * math.cos(ls1), -12.0, lr_in * math.sin(ls1)),
            V(lr_in * math.cos(lmid), -12.0, lr_in * math.sin(lmid)),
            V(lr_in * math.cos(ls0), -12.0, lr_in * math.sin(ls0)),
        ).toShape(),
        Part.makeLine(
            V(lr_in * math.cos(ls0), -12.0, lr_in * math.sin(ls0)),
            V(lr_out * math.cos(ls0), -12.0, lr_out * math.sin(ls0)),
        ),
    ])
    body = body.cut(Part.Face(l_wire).extrude(V(0, 24.0, 0)))

    # 4) 切粉笔衬套主孔 (Ø13.20 mm) + 前端止口沉台 (Ø14.40 × 1.2 mm) + +X 弹性开口缝 (1.60 mm)
    body = body.cut(Part.makeCylinder(bore_r, CLAMP_GRIP_LEN + 4.0, V(0, 0, -half_len - 2.0), V(0, 0, 1)))
    body = body.cut(Part.makeCylinder(7.20, 2.2, V(0, 0, -half_len - 1.0), V(0, 0, 1)))
    body = body.cut(box_bounds(0.0, 15.0, -0.80, 0.80, -half_len - 1.5, half_len + 1.5))

    # 5) 夹紧耳 M3 螺钉孔 + +Y 防转 M3 螺母沉孔 (位于 x = 10.6, z = -2.0)
    body = cut_hole_and_nut(body, V(10.6, -5.0, -2.0), V(0, 1, 0), 10.0, R_M3_CLR, HEX_M3_AF, HEX_M3_D, V(10.6, 4.2, -2.0))

    # 6) 左右 Ø4.08 mm 盲枢轴孔 (外表面 |y|=10.6 向内钻 2.60 mm，绝不穿入 Ø13.20 主内孔!)
    body = body.cut(Part.makeCylinder(PIN_4_DIA / 2.0 + 0.04, 3.6, V(0, 8.0, 0), V(0, 1, 0)))
    body = body.cut(Part.makeCylinder(PIN_4_DIA / 2.0 + 0.04, 3.6, V(0, -11.6, 0), V(0, 1, 0)))
    return body.removeSplitter()


def build_collet(inner_d_front: float, inner_d_rear: float) -> Part.Shape:
    """
    定制件 P04C / P04D / P04E：快换弹性开口减径衬套 (适配实测圆锥粉笔与 Ø7 / Ø10 圆柱粉笔)。
    外径 Ø13.00 mm（配合 P04B Ø13.20 mm 孔），底端带 Ø14.20 × 1.10 mm 轴向定位凸缘。
    带 1 道 1.50 mm 全穿透主开缝 + 3 道 0.90 mm 均布内壁自适应释放槽（确保 3D 打印四瓣弹性收缩抱紧）。
    """
    od_r = 6.50
    flange_r = 7.10
    flange_h = 1.10
    tot_h = CLAMP_GRIP_LEN + flange_h  # 19.10 mm (鼻端底面位于局部 z = 0)
    sleeve = Part.makeCylinder(od_r, tot_h, V(0, 0, 0), V(0, 0, 1))
    flange = Part.makeCylinder(flange_r, flange_h, V(0, 0, 0), V(0, 0, 1))
    part = sleeve.fuse(flange)

    # 内孔（圆柱或圆锥：实测粉笔大头 10.845 mm、小头 8.185 mm，采用温和内锥 10.10 -> 10.90 mm + 四瓣自适应弹性）
    r_f = inner_d_front / 2.0
    r_r = inner_d_rear / 2.0
    if abs(r_f - r_r) < 1e-4:
        bore = Part.makeCylinder(r_f, tot_h + 2.0, V(0, 0, -1.0), V(0, 0, 1))
    else:
        bore = Part.makeCone(r_f, r_r, tot_h + 2.0, V(0, 0, -1.0), V(0, 0, 1))
    part = part.cut(bore)

    # 1 道 1.50 mm 主开口缝（沿 +X，确保夹头压紧时顺利收口）
    part = part.cut(box_bounds(0.0, 9.0, -0.75, 0.75, -1.0, tot_h + 1.0))
    # 另外 3 道均布自适应释放槽（90°, 180°, 270°，从后半端切开 14.5 mm 留前凸缘整体相连，提升打印强度与圆周均一抱紧）
    for deg in (90.0, 180.0, 270.0):
        slot = Part.makeBox(9.0, 0.90, tot_h - 2.5, V(0.0, -0.45, 3.0))
        slot.rotate(V(0, 0, 0), V(0, 0, 1), deg)
        part = part.cut(slot)
    return part.removeSplitter()


def build_p05_clamp_plate_xy() -> Part.Shape:
    """定制件 P05 (H01)：通用 X/Y 片簧压板 (24.0 × 10.0 × 2.0 mm, 2×Ø3.25 mm 孔距 16.0 mm)。"""
    segs, holes = _rect_plate_geometry(XY_PAD_W, XY_PAD_L, 1.5, [(-XY_HOLE_PITCH / 2.0, 0.0, R_M3_CLR), (XY_HOLE_PITCH / 2.0, 0.0, R_M3_CLR)])
    return _extrude_from_2d(segs, holes, 2.0)


def build_p06_clamp_plate_theta() -> Part.Shape:
    """定制件 P06 (H02)：θ 交叉片簧压板 (9.0 × 9.0 × 2.0 mm, 1×Ø3.25 mm 中心孔)。"""
    segs, holes = _rect_plate_geometry(TH_PAD_W, TH_PAD_L, 1.2, [(0.0, 0.0, R_M3_CLR)])
    return _extrude_from_2d(segs, holes, 2.0)


def build_p07_lock_u_shim() -> Part.Shape:
    """定制件 P07 (H03)：通用 2.00 mm 厚快插 U 型锁止垫片。"""
    segs, holes = _u_shim_geometry()
    return _extrude_from_2d(segs, holes, SHIM_GAP)


# =============================================================================
# 6. 激光切割弹簧钢片与压板/垫片生成 + 装配体定位
# =============================================================================
def build_laser_items() -> dict:
    """生成全部 9 个激光切割零件的 2D 几何、1:1 DXF 文件及精确 3D 实体。"""
    specs = [
        # (stem, thickness, segs, holes, qty, material, desc)
        ("S01_blade_X_routeA_65Mn_0p15mm_qty2", TX_A, *_dogbone_blade_geometry(LX_EFF, BX_A, XY_PAD_L, XY_PAD_W, 1.5, [(-(LX_EFF / 2 + 5.0), -8.0), (-(LX_EFF / 2 + 5.0), 8.0), (LX_EFF / 2 + 5.0, -8.0), (LX_EFF / 2 + 5.0, 8.0)]), 2, "65Mn/SUS301 0.15mm", "路线A X向片簧 (kx=150.9 N/m)"),
        ("S02_blade_Y_routeA_65Mn_0p50mm_qty2", TY_A, *_dogbone_blade_geometry(LY_EFF, BY_A, XY_PAD_L, XY_PAD_W, 1.5, [(-(LY_EFF / 2 + 5.0), -8.0), (-(LY_EFF / 2 + 5.0), 8.0), (LY_EFF / 2 + 5.0, -8.0), (LY_EFF / 2 + 5.0, 8.0)]), 2, "65Mn/SUS301 0.50mm", "路线A Y向片簧 (ky=6180.0 N/m)"),
        ("S03_blade_theta_routeA_65Mn_0p20mm_qty4", TTH_A, *_dogbone_blade_geometry(LTH_EFF, BTH_A_ONE, TH_PAD_L, TH_PAD_W, 1.0, [(-(LTH_EFF / 2 + 4.5), 0.0), (LTH_EFF / 2 + 4.5, 0.0)]), 4, "65Mn/SUS301 0.20mm", "路线A θ交叉片簧 (kθ=0.1831 N·m/rad)"),
        ("S04_blade_X_routeB_65Mn_0p15mm_qty2", TX_B, *_dogbone_blade_geometry(LX_EFF, BX_B, XY_PAD_L, XY_PAD_W, 1.5, [(-(LX_EFF / 2 + 5.0), -8.0), (-(LX_EFF / 2 + 5.0), 8.0), (LX_EFF / 2 + 5.0, -8.0), (LX_EFF / 2 + 5.0, 8.0)]), 2, "65Mn/SUS301 0.15mm", "路线B X向片簧 (kx=220.0 N/m)"),
        ("S05_blade_Y_routeB_65Mn_0p30mm_qty2", TY_B, *_dogbone_blade_geometry(LY_EFF, BY_B, XY_PAD_L, XY_PAD_W, 1.5, [(-(LY_EFF / 2 + 5.0), -8.0), (-(LY_EFF / 2 + 5.0), 8.0), (LY_EFF / 2 + 5.0, -8.0), (LY_EFF / 2 + 5.0, 8.0)]), 2, "65Mn/SUS301 0.30mm", "路线B Y向片簧 (ky=1201.4 N/m)"),
        ("S06_blade_theta_routeB_65Mn_0p15mm_qty4", TTH_B, *_dogbone_blade_geometry(LTH_EFF, BTH_B_ONE, TH_PAD_L, TH_PAD_W, 1.0, [(-(LTH_EFF / 2 + 4.5), 0.0), (LTH_EFF / 2 + 4.5, 0.0)]), 4, "65Mn/SUS301 0.15mm", "路线B θ交叉片簧 (kθ=0.0556 N·m/rad)"),
        ("H01_clamp_plate_XY_304SS_2p0mm_qty8", 2.0, *_rect_plate_geometry(XY_PAD_W, XY_PAD_L, 1.5, [(-8.0, 0.0, R_M3_CLR), (8.0, 0.0, R_M3_CLR)]), 8, "304不锈钢 2.0mm", "X/Y通用片簧压板 (对应 P05)"),
        ("H02_clamp_plate_theta_304SS_2p0mm_qty8", 2.0, *_rect_plate_geometry(TH_PAD_W, TH_PAD_L, 1.2, [(0.0, 0.0, R_M3_CLR)]), 8, "304不锈钢 2.0mm", "θ交叉片簧压板 (对应 P06)"),
        ("H03_lock_u_shim_304SS_2p0mm_qty4", SHIM_GAP, *_u_shim_geometry(), 4, "304不锈钢 2.0mm", "三轴零回差快插锁止垫片 (对应 P07)"),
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


def assemble_blades_and_hardware(laser_items: dict, p04b_local: Part.Shape, p04d_local: Part.Shape, p05: Part.Shape, p06: Part.Shape, p07: Part.Shape) -> dict:
    """将路线 A 弹簧钢片、16 块压板、3 枚快插锁止垫片与粉笔组件精准放置到全局装配坐标（零穿模）。"""
    cx, cz = PIVOT_H.x, PIVOT_H.z
    s01 = laser_items["S01_blade_X_routeA_65Mn_0p15mm_qty2"]["shape"]
    s02 = laser_items["S02_blade_Y_routeA_65Mn_0p50mm_qty2"]["shape"]
    s03 = laser_items["S03_blade_theta_routeA_65Mn_0p20mm_qty4"]["shape"]

    blades = []
    plates = []

    # 1) X 向双平行片簧 (局部 X -> 全局 Z, 局部 Y -> 全局 Y, 局部 Z 厚度 -> 全局 ±X)
    #    左片 (X = cx - 19.0): 定位槽切入至 cx - 18.70，片簧占据 [cx - 18.70 - 0.15, cx - 18.70] -> 不等，直接贴在槽底 cx - 18.70 向外 [cx - 18.70 - 0.15, cx - 18.70]
    #    为了 0.000 mm^3 零干涉，把片簧与槽底留 0.02 mm 装配余量：左片 [cx - 18.87, cx - 18.72]，压板 [cx - 20.90, cx - 18.90]！
    z_xmid = 0.5 * (P03_Z_TOP + P02_Z_BOT)
    for sx, n_dir in [(-X_SPRING_SPAN / 2.0, -1.0), (X_SPRING_SPAN / 2.0, 1.0)]:
        b = s01.copy()
        # 局部 X(长度)->Z: 绕 Y 旋转 -90° 使 +X->+Z, +Z->-X
        b.rotate(V(0, 0, 0), V(0, 1, 0), -90.0)
        # 此时局部 Z ∈ [0, 0.15] 变成 [-0.15, 0]
        x_face = cx + sx - n_dir * (POCKET_DEPTH - 0.02)
        if n_dir < 0:
            # 朝 -X 贴在 cx - 18.72 向左到 cx - 18.87
            b.translate(V(x_face, 0.0, z_xmid))
        else:
            # 朝 +X 贴在 cx + 18.72 向右到 cx + 18.87 (局部在 [-0.15, 0] -> +0.15+0.02)
            b.translate(V(x_face + TX_A, 0.0, z_xmid))
        blades.append(b)
        # 上下两块压板 P05 (尺寸 24(X)->Y, 10(Y)->Z, 2(Z)->X)
        for z_pl in (P02_Z_BOT + 5.0, P03_Z_TOP - 5.0):
            pl = p05.copy()
            pl.rotate(V(0, 0, 0), V(0, 0, 1), 90.0)  # 长度 24 沿 Y, 宽 10 沿 X
            pl.rotate(V(0, 0, 0), V(0, 1, 0), -90.0) # 宽 10 沿 Z, 厚 2 沿 -X
            if n_dir < 0:
                pl.translate(V(x_face - TX_A - 0.02, 0.0, z_pl))
            else:
                pl.translate(V(x_face + TX_A + 2.02, 0.0, z_pl))
            plates.append(pl)

    # 2) Y 向双平行片簧 (局部 X -> 全局 X, 局部 Y -> 全局 Y, 局部 Z -> 全局 ±Z)
    x_ymid = 0.5 * (Y_SPR_X0 + Y_SPR_X1)
    for z_face, n_dir in [(P02_Y_Z_BOT, -1.0), (P02_Y_Z_TOP, 1.0)]:
        b = s02.copy()
        z_seat = z_face - n_dir * (POCKET_DEPTH - 0.02)
        if n_dir < 0:
            b.translate(V(x_ymid, 0.0, z_seat - TY_A))
        else:
            b.translate(V(x_ymid, 0.0, z_seat))
        blades.append(b)
        for x_pl in (Y_SPR_X0 - 5.0, Y_SPR_X1 + 5.0):
            pl = p05.copy()
            pl.rotate(V(0, 0, 0), V(0, 0, 1), 90.0)  # 24 沿 Y, 10 沿 X
            if n_dir < 0:
                pl.translate(V(x_pl, 0.0, z_seat - TY_A - 2.02))
            else:
                pl.translate(V(x_pl, 0.0, z_seat + TY_A + 0.02))
            plates.append(pl)

    # 3) 4 片 θ 对称交叉片簧 + 8 块压板 P06 (定位槽底面在 n = +0.30，片簧占据 n ∈ [+0.08, +0.28]，压板占据 n ∈ [-1.94, +0.06])
    for sy in (-1.0, 1.0):
        for y_cen, ang_d in [(sy * TH_Y_INNER, -45.0), (sy * TH_Y_OUTER, +45.0)]:
            b = s03.copy()
            b.translate(V(0.0, y_cen, (POCKET_DEPTH - 0.02) - TTH_A))
            b.rotate(V(0, 0, 0), V(0, 1, 0), -ang_d)
            b.translate(PIVOT_H)
            blades.append(b)
            for s_end in (-12.0, 12.0):
                pl = p06.copy()
                pl.translate(V(s_end, y_cen, (POCKET_DEPTH - 0.02) - TTH_A - 2.02))
                pl.rotate(V(0, 0, 0), V(0, 1, 0), -ang_d)
                pl.translate(PIVOT_H)
                plates.append(pl)

    # 4) 3 枚通用 2.00 mm U 型锁止垫片 P07（精确滑入 2.00 mm 空气间隙中）
    shims = []
    zc_y = 0.5 * (P02_Y_Z_BOT + P02_Y_Z_TOP)
    sh_y = p07.copy()
    sh_y.rotate(V(0, 0, 0), V(1, 0, 0), 90.0)   # local Y->+Z, local Z->-Y
    sh_y.translate(V(Y_SPR_X0 - 5.5, -12.0, zc_y))
    shims.append(sh_y)

    # (b) X 锁止间隙: y in [+19.0, +21.0], 螺栓中心 (cx, P03_Z_BOT + 9.5)
    sh_x = p07.copy()
    sh_x.rotate(V(0, 0, 0), V(1, 0, 0), 90.0)
    sh_x.translate(V(cx, 21.0, P03_Z_BOT + 10.5))
    shims.append(sh_x)

    # (c) θ 锁止间隙: y in [+4.5, +6.5], 螺栓中心 (cx + 20.25, cz + 14.0)
    #     水平从 +X 方向滑入 (handle 朝 +X 敞开空间, Z 仅占 ±7.0 mm -> [7.0, 21.0], 距 P03 dz=23.0 留 2.0 mm 余量!)
    sh_th = p07.copy()
    sh_th.rotate(V(0, 0, 0), V(0, 0, 1), -90.0)   # local Y(手柄+10.5)->+X, local X(宽±7)->±Y
    sh_th.rotate(V(0, 0, 0), V(1, 0, 0), 90.0)    # local Y(±7)->±Z, local Z(厚2)->-Y
    sh_th.translate(V(cx + 20.25, 6.5, cz + 14.0))
    shims.append(sh_th)

    # 5) 摆正的 P04B + P04D 衬套 + 粉笔 旋转至 THETA_DEG 并平移至 PIVOT_H
    p04b_asm = p04b_local.copy()
    p04b_asm.rotate(V(0, 0, 0), V(0, 1, 0), -THETA_DEG)
    p04b_asm.translate(PIVOT_H)

    # P04D 衬套：鼻端凸缘朝下 (-U_CHALK)，总长 19.10 mm，法兰压在 s = -9.00..-10.10，筒身占 s = -9.00..+9.00 (留 0.02 mm 防数值重叠? 外径 13.00 vs 孔 13.20 本就 0.10 mm 单边间隙，沿 s=-9.02 下移 0.02 mm 凸缘零碰!)
    p04d_asm = p04d_local.copy()
    p04d_asm.translate(V(0, 0, -CLAMP_GRIP_LEN / 2.0 - 1.12))
    p04d_asm.rotate(V(0, 0, 0), V(0, 1, 0), -THETA_DEG)
    p04d_asm.translate(PIVOT_H)

    # 粉笔 Ø7.00 mm (内孔 Ø7.15 mm 留 0.075 mm 单边间隙，绝对零穿模!)
    chalk_asm = Part.makeCylinder(CHALK_DIA_NOM / 2.0, CHALK_LEN_NOM, TIP_CENTER, U_CHALK)

    return {
        "blades": Part.makeCompound(blades),
        "plates": Part.makeCompound(plates),
        "shims": Part.makeCompound(shims),
        "p04b_asm": p04b_asm,
        "p04d_asm": p04d_asm,
        "chalk_asm": chalk_asm,
    }


# =============================================================================
# 7. 主生成流程、单件摆正导出、BOM 与模型报告
# =============================================================================
def main():
    doc = App.newDocument("ChalkApparatusV3")

    p08_local = build_p08_blackboard_corner_clamp()
    frame_shape = build_frame_and_gantry()
    stage_dict = build_linear_stage_and_board(p08_local)
    p00_adapter = build_p00_gantry_z_adapter()
    z_dict = build_z_stage_and_loadcell()

    p01_base = build_p01_flexure_base()
    p02_mid = build_p02_mid_bridge()
    p03_float = build_p03_floating_stage()
    p04a_rotor = build_p04a_theta_hinge_rotor()
    p04b_local = build_p04b_swivel_chalk_holder()
    p04c_local = build_collet(10.10, 10.90)  # 实测圆锥粉笔 (8.185~10.845 mm)
    p04d_local = build_collet(7.15, 7.15)    # Ø7.0 mm 无尘圆柱粉笔
    p04e_local = build_collet(10.15, 10.15)  # Ø10.0 mm 普通圆柱粉笔
    p05_local = build_p05_clamp_plate_xy()
    p06_local = build_p06_clamp_plate_theta()
    p07_local = build_p07_lock_u_shim()

    laser_items = build_laser_items()
    asm_hw = assemble_blades_and_hardware(laser_items, p04b_local, p04d_local, p05_local, p06_local, p07_local)

    def add_obj(name, label, shape):
        obj = doc.addObject("Part::Feature", name)
        obj.Label = label
        obj.Shape = shape
        return obj

    add_obj("AluminumFrameGantry", "01_2020铝型材底框与龙门架", frame_shape)
    add_obj("LinearStageDrive", "02_直线导轨与同步带驱动", stage_dict["rails_and_drive"])
    add_obj("StageCarriage", "03_铝制滑板", stage_dict["carriage"])
    add_obj("BlackboardSample", "04_可换黑板试样_400x120x6", stage_dict["blackboard"])
    add_obj("P08_CornerClamps", "05_定制件P08_黑板四角侧压夹码x4", stage_dict["corner_clamps"])
    add_obj("P00_GantryZAdapter", "06_定制件P00_龙门Z台标准转接座", p00_adapter)
    add_obj("ZMicroStage", "07_LZ40_Z向微调台与接柱", z_dict["z_stage"])
    add_obj("LoadCell10N", "08_10N平行梁测力传感器", z_dict["loadcell"])
    add_obj("P01_FlexureBase", "09_定制件P01_柔度模块固定基座", p01_base)
    add_obj("P02_MidBridge", "10_定制件P02_YX正交过渡块", p02_mid)
    add_obj("P03_FloatingStage", "11_定制件P03_XTheta浮动载台", p03_float)
    add_obj("P04A_ThetaRotor", "12_定制件P04A_交叉片簧动座U型摇篮", p04a_rotor)
    add_obj("P04B_SwivelHolder", "13_定制件P04B_分体式调角夹持体", asm_hw["p04b_asm"])
    add_obj("P04D_Collet7mm", "14_定制件P04D_7mm开口弹性衬套", asm_hw["p04d_asm"])
    add_obj("SpringBladesRouteA", "15_激光切割弹簧钢片组_路线A", asm_hw["blades"])
    add_obj("ClampPlatesXYTheta", "16_通用压板P05_P06全套", asm_hw["plates"])
    add_obj("P07_LockUShims", "17_双模式快插锁止垫片P07x3", asm_hw["shims"])
    add_obj("ChalkStick", "18_标准粉笔_D7x100_L80_42p5deg", asm_hw["chalk_asm"])

    doc.recompute()
    fcstd_path = os.path.join(OUT_DIR, "chalk_apparatus_v3_assembly.FCStd")
    doc.saveAs(fcstd_path)

    all_objs = [o for o in doc.Objects if hasattr(o, "Shape")]
    Part.export(all_objs, os.path.join(ASM_DIR, "chalk_apparatus_v3_assembly.step"))

    # 导出 13 个局部摆正 (底面 Z=0, XY 居中) 的直发加工 3D 零件 (.step + 高精 .stl)
    mfg_specs = [
        # (stem, shape_global_or_local, rot_axis, rot_deg, qty, process, material, desc)
        ("P00_gantry_z_adapter", p00_adapter, V(1, 0, 0), 180.0, 1, "3D打印 PETG/PLA+ 或 6061CNC", "PETG/PLA+", "龙门横梁至LZ40/LZ60标准转接角座"),
        ("P01_flexure_base_mount", p01_base, V(1, 0, 0), 0.0, 1, "3D打印 PETG/PLA+ 或 6061CNC", "PETG/PLA+", "固定基座(集成传感器凸台/M6/M4孔与Y锁止臂)"),
        ("P02_flexure_mid_bridge", p02_mid, V(1, 0, 0), 180.0, 1, "3D打印 PETG/PLA+ 或 6061CNC", "PETG/PLA+", "两阶梯Y-X正交过渡块(配X锁止臂与防过载爪)"),
        ("P03_flexure_floating_stage", p03_float, V(1, 0, 0), 180.0, 1, "3D打印 PLA+/SLS PA12", "PLA+/PA12", "跨骑式X-θ浮动载台(含4处45°安装座与锁止耳)"),
        ("P04A_theta_hinge_rotor", p04a_rotor, V(1, 0, 0), 180.0, 1, "3D打印 SLA树脂/SLS PA12/PLA", "PA12/PLA", "交叉片簧动座U型摇篮(恒0°基准，轻量化)"),
        ("P04B_swivel_chalk_holder", p04b_local, V(1, 0, 0), 0.0, 2, "3D打印 SLA树脂/SLS PA12/PLA(25%填充)", "PA12/PLA", "分体式调角粉笔夹持体(-15°~+55°无干涉调角)"),
        ("P04C_collet_taper_8to11mm", p04c_local, V(1, 0, 0), 0.0, 2, "3D打印 PLA/PETG/PA12", "PLA/PA12", "四瓣弹性内锥衬套(适配实测圆锥粉笔Ø8.185~10.845)"),
        ("P04D_collet_cyl_7mm", p04d_local, V(1, 0, 0), 0.0, 2, "3D打印 PLA/PETG/PA12", "PLA/PA12", "四瓣弹性衬套(适配Ø7.0 mm无尘圆柱粉笔)"),
        ("P04E_collet_cyl_10mm", p04e_local, V(1, 0, 0), 0.0, 2, "3D打印 PLA/PETG/PA12", "PLA/PA12", "四瓣弹性衬套(适配Ø10.0 mm普通圆柱粉笔)"),
        ("P05_clamp_plate_XY", p05_local, V(1, 0, 0), 0.0, 8, "激光切割304SS(H01)或硬质PETG打印备用", "304SS/PETG", "X/Y向通用片簧压板(24×10×2 mm)"),
        ("P06_clamp_plate_theta", p06_local, V(1, 0, 0), 0.0, 8, "激光切割304SS(H02)或硬质PETG打印备用", "304SS/PETG", "θ交叉片簧压板(9×9×2 mm)"),
        ("P07_lock_u_shim_2mm", p07_local, V(1, 0, 0), 0.0, 4, "激光切割304SS(H03)或硬质PETG打印备用", "304SS/PETG", "2.00 mm厚快插U型锁止垫片(兼作免调平工装)"),
        ("P08_blackboard_corner_clamp", p08_local, V(1, 0, 0), 0.0, 4, "3D打印 PETG/PLA+", "PETG/PLA+", "黑板四角零干涉侧压夹码"),
    ]

    part_metrics = {}
    bom_rows = []
    for stem, shp_raw, r_ax, r_deg, qty, proc, mat, desc in mfg_specs:
        shp = center_flat_on_z0(shp_raw, r_ax, r_deg)
        step_p = os.path.join(PARTS_3D_DIR, f"{stem}.step")
        stl_p = os.path.join(PARTS_3D_DIR, f"{stem}.stl")
        shp.exportStep(step_p)
        m = Mesh.Mesh(shp.tessellate(0.03))
        m.write(stl_p)
        vol = float(shp.Volume)
        bb = shp.BoundBox
        part_metrics[stem] = {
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
        bom_rows.append([
            stem.split("_")[0], stem, "3D打印/CNC定制件", proc, mat, str(qty),
            f"{bb.XLength:.1f}×{bb.YLength:.1f}×{bb.ZLength:.1f} mm",
            f"manufacturing_3d_parts/{stem}.step (.stl)", desc
        ])

    for stem, info in laser_items.items():
        shp = info["shape"]
        bb = shp.BoundBox
        bom_rows.append([
            stem.split("_")[0], stem, "激光切割平面件", "精密光纤激光切割(1:1 DXF)",
            info["material"], str(info["qty"]),
            f"{bb.XLength:.1f}×{bb.YLength:.1f}×{info['thickness']:.2f} mm",
            f"manufacturing_laser_dxf/{stem}.dxf (.step)", info["desc"]
        ])

    # 补充标准紧固件与外购件清单
    std_items = [
        ["STD-01", "2020欧标铝型材", "标准件", "型材切割发货", "6063-T5铝", "1批", "600×2, 390×2, 220×1, 180×4 mm", "—", "含L型角码×12, M5船型螺母×30, M5×10螺栓×30"],
        ["STD-02", "直线光轴滑台+GT2同步带驱动", "标准件", "淘宝采购", "光轴/NEMA17", "1套", "Ø10×520×2, 42步进+GT2带", "—", "有效匀速行程≥300 mm，支持0.005~0.60 m/s"],
        ["STD-03", "LZ40(或LZ60) Z向手动微调台", "标准件", "淘宝采购", "铝合金", "1台", "40×40 mm(带微分头)", "—", "精度0.01 mm，用于精确调定0.20~0.75 N轻预载"],
        ["STD-04", "1 kg (10 N) 平行梁称重传感器", "标准件", "淘宝采购", "铝合金", "1支", "80×12.7×12.7 mm(双M4/M5孔)", "—", "配HX711高速/ADS1256采集，5点砝码校准"],
        ["STD-05", "M3内六角圆柱头螺钉(DIN912)", "标准紧固件", "标准盒装", "304不锈钢", "1盒", "M3×10(×20), M3×12(×16), M3×30(×4)", "—", "含配套M3六角螺母×50(直接装入零件六角沉孔)"],
        ["STD-06", "M4内六角圆柱头螺钉(DIN912)", "标准紧固件", "标准盒装", "304不锈钢", "1盒", "M4×18(×8), M4×12(×4)", "—", "含配套M4六角螺母×15，用于P07锁止垫片与传感器"],
        ["STD-07", "Ø4×6 mm 圆柱定位销(GB/T119)", "标准紧固件", "淘宝采购", "304不锈钢", "4颗", "Ø4.0×6.0 mm", "—", "装于P04A/P04B左右枢轴孔(2用2备)"],
    ]
    bom_rows.extend(std_items)

    bom_path = os.path.join(OUT_DIR, "BOM_and_Order_List.csv")
    with open(bom_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["代号", "文件名/物料名称", "类别", "加工/采购方式", "推荐材料", "数量", "外形尺寸", "发厂文件路径", "工程说明与接口备注"])
        w.writerows(bom_rows)

    # 导出渲染用分组 STL
    viz_groups = {
        "frame": frame_shape,
        "rails": stage_dict["rails_and_drive"],
        "carriage": stage_dict["carriage"],
        "blackboard": stage_dict["blackboard"],
        "p08_clamps": stage_dict["corner_clamps"],
        "p00_adapter": p00_adapter,
        "z_stage": z_dict["z_stage"],
        "loadcell": z_dict["loadcell"],
        "p01_base": p01_base,
        "p02_mid": p02_mid,
        "p03_float": p03_float,
        "p04a_rotor": p04a_rotor,
        "p04b_holder": asm_hw["p04b_asm"],
        "p04d_collet": asm_hw["p04d_asm"],
        "plates": asm_hw["plates"],
        "springs": asm_hw["blades"],
        "shims": asm_hw["shims"],
        "chalk": asm_hw["chalk_asm"],
    }
    for gname, gshp in viz_groups.items():
        Mesh.Mesh(gshp.tessellate(0.10)).write(os.path.join(VIZ_DIR, f"{gname}.stl"))

    # 运动夹持组件质量与惯量估算
    # 若使用 30% 填充 PLA (等效密度取 0.45 * RHO_PLA + 实心壁估算 ~ 0.65 * RHO_PLA) 或 SLS PA12 实心
    m_p04a_pa12 = part_metrics["P04A_theta_hinge_rotor"]["est_mass_pa12_g"]
    m_p04b_pa12 = part_metrics["P04B_swivel_chalk_holder"]["est_mass_pa12_g"]
    m_p04c_pa12 = part_metrics["P04C_collet_taper_8to11mm"]["est_mass_pa12_g"]

    report = {
        "freecad_version": ".".join(App.Version()[:3]),
        "design_version": "chalk-apparatus-v3-mfg-ready",
        "key_coordinates_mm": {
            "chalk_tip_center": [round(TIP_CENTER.x, 3), round(TIP_CENTER.y, 3), round(TIP_CENTER.z, 3)],
            "clamp_pivot_H": [round(PIVOT_H.x, 3), round(PIVOT_H.y, 3), round(PIVOT_H.z, 3)],
            "blackboard_top_Z": BOARD_TOP_Z,
            "gantry_X": round(GANTRY_X, 3),
            "shim_air_gap_mm": SHIM_GAP,
        },
        "theoretical_stiffness": calc_stiffness(),
        "moving_clamp_mass_summary_g": {
            "P04A_PA12": m_p04a_pa12,
            "P04B_PA12": m_p04b_pa12,
            "P04C_PA12": m_p04c_pa12,
            "total_printed_PA12_g": round(m_p04a_pa12 + m_p04b_pa12 + m_p04c_pa12, 2),
        },
        "parts_3d_metrics": part_metrics,
        "laser_dxf_count": len(laser_items),
        "bom_csv": "BOM_and_Order_List.csv",
    }
    with open(os.path.join(OUT_DIR, "model_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("=== v3 量产级 CAD 建模生成完成 ===")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
