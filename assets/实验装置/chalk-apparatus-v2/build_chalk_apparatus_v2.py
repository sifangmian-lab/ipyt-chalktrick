# -*- coding: utf-8 -*-
"""
粉笔虚线（IYPT Chalk Trick）v4 双模式实验装置 FreeCAD 参数化建模脚本
====================================================================
设计基线：2026-12-03 v4 改进实验装置工作窗口扫描与 COMSOL 6.4 独立验证
  - 主路线 A（虚线模式）: k_x = 150.9 N/m, k_y = 6180 N/m, k_theta = 0.183 N·m/rad
    * X 向双平行片簧 (65Mn): t=0.15 mm, b=12 mm, L=48 mm
    * Y(法向/3D Z) 向双平行片簧 (65Mn): t=0.50 mm, b=15 mm, L=50 mm
    * θ 向交叉片簧铰链 (65Mn): t=0.20 mm, b=10 mm, L=15 mm
  - 低速路线 B（换片簧）:
    * X 向: t=0.15 mm, b=18 mm, L=48 mm -> 226 N/m (或 L=42.3 mm -> 220 N/m)
    * Y 向: t=0.30 mm, b=14 mm, L=50 mm -> 1246 N/m
    * θ 向: t=0.15 mm, b=8 mm, L=16 mm -> 0.058 N·m/rad
  - E2/E6 稳滑模式（插销锁止）:
    * 插入 3 根 M4 锁止销，锁定 Y(Z)、X、θ 三个柔度自由度

坐标系约定（3D 机械坐标系 -> 物理模型坐标系）：
  - 3D X 轴 = 黑板运动/切向（物理模型 x）
  - 3D Y 轴 = 垂直导轨的横向（对称面 Y=0）
  - 3D Z 轴 = 竖直法向（物理模型 y，黑板上表面 Z = 52.0 mm）
  - 绕 3D Y 轴转动 = 粉笔面内倾角 θ（名义 +42.5°，支持 -15° ~ +55° 调节）

运行方式（无头生成全部工程文件、STEP、STL 与参数报告）：
  "C:\\Program Files\\FreeCAD 1.1\\bin\\freecadcmd.exe" assets/实验装置/chalk-apparatus-v2/build_chalk_apparatus_v2.py
"""

import json
import math
import os
import sys

import FreeCAD as App
import Mesh
import Part
from FreeCAD import Vector as V

# =============================================================================
# 1. 核心参数（全部单位：mm，角度：deg，模量：Pa）
# =============================================================================
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
PARTS_DIR = os.path.join(OUT_DIR, "parts")
os.makedirs(PARTS_DIR, exist_ok=True)

# 弹性模量 (65Mn 弹簧钢) 与 PLA 密度
E_SPRING = 206e9          # Pa
RHO_PLA = 1.24e-3         # g/mm^3 (1.24 g/cm^3)

# 粉笔与名义工况几何
CHALK_DIA = 7.0           # 粉笔外径 (R = 3.5 mm)
CHALK_LEN = 100.0         # 粉笔总长
CHALK_STICKOUT = 80.0     # 粉笔伸出夹头长度 L (可调 40-90 mm)
THETA_DEG = 42.5          # 名义倾角 θ_0 (主路线 A: 42.5°; E2: 30°; 低速 B: -10°)
BOARD_TOP_Z = 52.0        # 黑板上表面高度

# 轻量化调角粉笔夹头 (chalk-clamp-v2) 参数
CLAMP_GRIP_LEN = 16.0
CLAMP_BORE_CLEARANCE = 0.4   # 单边 0.2 mm 间隙（或配薄硅胶套）
CLAMP_WALL = 2.0
CLAMP_SPLIT = 1.4

# 65Mn 片簧参数（主路线 A 名义尺寸）
LX_EFF = 48.0             # X 向双片簧有效长度 (竖直方向)
BX_SPRING = 12.0          # X 向片簧宽度 (Y 方向)
TX_SPRING = 0.15          # X 向片簧厚度 (X 方向)
X_SPRING_GAP = 28.0       # 两片 X 向片簧中心距 (沿 X)

LY_EFF = 50.0             # Y(法向/3D Z) 向双片簧有效长度 (水平 X 方向)
BY_SPRING = 15.0          # Y 向片簧宽度 (Y 方向)
TY_SPRING = 0.50          # Y 向片簧厚度 (Z 方向)
Y_SPRING_GAP = 24.0       # 两片 Y 向片簧中心距 (沿 Z)

LTH_EFF = 15.0            # θ 向交叉片簧有效长度
BTH_SPRING = 10.0         # θ 向片簧宽度 (沿 Y 错开布置)
TTH_SPRING = 0.20         # θ 向片簧厚度

# 铝型材与滑台基准尺寸
FRAME_LEN = 600.0         # 底框总长 (X)
FRAME_WID = 220.0         # 底框总宽 (Y)
PROFILE_SZ = 20.0         # 2020 铝型材截面
GANTRY_H = 340.0          # 龙门立柱高度 (Z: 20 -> 360)
BOARD_LEN = 400.0         # 黑板试样长 (X)
BOARD_WID = 120.0         # 黑板试样宽 (Y)
BOARD_THK = 6.0           # 黑板厚度

# 锁止销直径
LOCK_PIN_DIA = 4.0        # M4 快拆定位销


def calc_stiffness():
    """按固支-引导双平行片簧与交叉片簧铰链公式计算理论刚度。"""
    kx = 2.0 * E_SPRING * (BX_SPRING * 1e-3) * (TX_SPRING * 1e-3) ** 3 / (LX_EFF * 1e-3) ** 3
    ky = 2.0 * E_SPRING * (BY_SPRING * 1e-3) * (TY_SPRING * 1e-3) ** 3 / (LY_EFF * 1e-3) ** 3
    kth = E_SPRING * (BTH_SPRING * 1e-3) * (TTH_SPRING * 1e-3) ** 3 / (6.0 * LTH_EFF * 1e-3)
    return {"kx_N_per_m": kx, "ky_N_per_m": ky, "ktheta_Nm_per_rad": kth}


# =============================================================================
# 2. 几何辅助函数
# =============================================================================
def box_at(cx, cy, cz, sx, sy, sz):
    """以中心点 (cx, cy, cz) 与尺寸 (sx, sy, sz) 创建长方体。"""
    return Part.makeBox(sx, sy, sz, V(cx - sx / 2.0, cy - sy / 2.0, cz - sz / 2.0))


def cyl_between(p1, p2, radius):
    """在两点 p1 -> p2 之间创建圆柱体。"""
    dv = p2.sub(p1)
    length = dv.Length
    if length < 1e-6:
        raise ValueError("圆柱长度过短")
    return Part.makeCylinder(radius, length, p1, dv)


def add_hole_y(shape, cx, cz, radius, y_start, y_len):
    """沿 Y 轴打通孔。"""
    hole = Part.makeCylinder(radius, y_len, V(cx, y_start, cz), V(0, 1, 0))
    return shape.cut(hole)


def add_hole_x(shape, cy, cz, radius, x_start, x_len):
    """沿 X 轴打通孔。"""
    hole = Part.makeCylinder(radius, x_len, V(x_start, cy, cz), V(1, 0, 0))
    return shape.cut(hole)


def add_hole_z(shape, cx, cy, radius, z_start, z_len):
    """沿 Z 轴打通孔。"""
    hole = Part.makeCylinder(radius, z_len, V(cx, cy, z_start), V(0, 0, 1))
    return shape.cut(hole)


def make_2020_beam(p_start, axis, length):
    """简化的 2020 铝型材（带 4 面 T 型槽视觉特征，保持实体简洁稳健）。"""
    s = PROFILE_SZ
    if axis == "X":
        beam = Part.makeBox(length, s, s, V(p_start.x, p_start.y - s / 2, p_start.z - s / 2))
        for dy, dz in [(0, s / 2), (0, -s / 2)]:
            slot = Part.makeBox(length + 0.2, 6.0, 2.0, V(p_start.x - 0.1, p_start.y - 3.0, p_start.z + dz - 1.0))
            beam = beam.cut(slot)
        for dy in [s / 2, -s / 2]:
            slot = Part.makeBox(length + 0.2, 2.0, 6.0, V(p_start.x - 0.1, p_start.y + dy - 1.0, p_start.z - 3.0))
            beam = beam.cut(slot)
        return beam
    elif axis == "Y":
        beam = Part.makeBox(s, length, s, V(p_start.x - s / 2, p_start.y, p_start.z - s / 2))
        for dx in [s / 2, -s / 2]:
            slot = Part.makeBox(2.0, length + 0.2, 6.0, V(p_start.x + dx - 1.0, p_start.y - 0.1, p_start.z - 3.0))
            beam = beam.cut(slot)
        for dz in [s / 2, -s / 2]:
            slot = Part.makeBox(6.0, length + 0.2, 2.0, V(p_start.x - 3.0, p_start.y - 0.1, p_start.z + dz - 1.0))
            beam = beam.cut(slot)
        return beam
    else:  # Z
        beam = Part.makeBox(s, s, length, V(p_start.x - s / 2, p_start.y - s / 2, p_start.z))
        for dx in [s / 2, -s / 2]:
            slot = Part.makeBox(2.0, 6.0, length + 0.2, V(p_start.x + dx - 1.0, p_start.y - 3.0, p_start.z - 0.1))
            beam = beam.cut(slot)
        for dy in [s / 2, -s / 2]:
            slot = Part.makeBox(6.0, 2.0, length + 0.2, V(p_start.x - 3.0, p_start.y + dy - 1.0, p_start.z - 0.1))
            beam = beam.cut(slot)
        return beam


# =============================================================================
# 3. 关键装配坐标反推（从粉笔尖端 (0, 0, BOARD_TOP_Z) 向上对齐）
# =============================================================================
th_rad = math.radians(THETA_DEG)
# 粉笔方向单位向量：从尖端指向尾端（在 -X, +Z 象限）
u_chalk = V(-math.sin(th_rad), 0.0, math.cos(th_rad))
# 粉笔垂直法向（面内）
v_chalk = V(math.cos(th_rad), 0.0, math.sin(th_rad))

TIP_PT = V(0.0, 0.0, BOARD_TOP_Z)
EXIT_PT = TIP_PT + u_chalk * CHALK_STICKOUT
# 夹头中心即 θ 转动枢轴中心 H
PIVOT_H = EXIT_PT + u_chalk * (CLAMP_GRIP_LEN / 2.0)
TAIL_PT = TIP_PT + u_chalk * CHALK_LEN

# 交叉片簧铰链布置在 PIVOT_H 上方至浮动载台之间
# 两片交叉片簧呈 ±45°，长度 LTH_EFF=15 mm，竖直投影 = 15 * cos(45°) = 10.61 mm
TH_PROJ = LTH_EFF * math.sqrt(0.5)
# 浮动载台底面：位于枢轴上方，留出夹头顶部回转间隙
FLOAT_Z_BOT = PIVOT_H.z + 18.0
FLOAT_H = 14.0
FLOAT_Z_TOP = FLOAT_Z_BOT + FLOAT_H

# X 向双片簧：从浮动载台顶面 (FLOAT_Z_TOP) 竖直向上跨度 LX_EFF = 48.0 mm
MID_Z_BOT = FLOAT_Z_TOP + LX_EFF
MID_H = Y_SPRING_GAP + 12.0   # 36 mm，容纳上下两片 Y 向片簧（中心距 24 mm）
MID_Z_TOP = MID_Z_BOT + MID_H
MID_Z_CEN = 0.5 * (MID_Z_BOT + MID_Z_TOP)

# 中间过渡块 X 中心与 PIVOT_H.x 对齐
MID_X_CEN = PIVOT_H.x
MID_X_W = X_SPRING_GAP + 22.0  # 50 mm，确保 X 片簧槽与 Y 压板螺孔互不干涉

# Y 向（法向/3D Z）双片簧：从中间过渡块右端 (MID_X_CEN + MID_X_W/2) 水平向右跨度 LY_EFF = 50.0 mm
Y_SPR_X0 = MID_X_CEN + MID_X_W / 2.0
Y_SPR_X1 = Y_SPR_X0 + LY_EFF
Y_SPR_Z_BOT = MID_Z_CEN - Y_SPRING_GAP / 2.0
Y_SPR_Z_TOP = MID_Z_CEN + Y_SPRING_GAP / 2.0

# 柔度模块固定基座：紧接 Y 向片簧右端
BASE_X0 = Y_SPR_X1
BASE_X_W = 28.0
BASE_X_CEN = BASE_X0 + BASE_X_W / 2.0
BASE_Z_BOT = MID_Z_BOT - 2.0
BASE_Z_TOP = MID_Z_TOP + 2.0


# =============================================================================
# 4. 各子装配与核心定制零件建模
# =============================================================================
def build_frame_and_gantry():
    """子装配 1：2020 铝型材底框与龙门架。"""
    parts = []
    # 底框长边 (2 根 600 mm)
    for y in (-FRAME_WID / 2 + 10, FRAME_WID / 2 - 10):
        parts.append(make_2020_beam(V(-FRAME_LEN / 2, y, 10), "X", FRAME_LEN))
    # 底框两端横梁 (2 根 180 mm)
    for x in (-FRAME_LEN / 2 + 10, FRAME_LEN / 2 - 10):
        parts.append(make_2020_beam(V(x, -FRAME_WID / 2 + 20, 10), "Y", FRAME_WID - 40))
    # 内部支撑横梁 (2 根)
    for x in (-140.0, 140.0):
        parts.append(make_2020_beam(V(x, -FRAME_WID / 2 + 20, 10), "Y", FRAME_WID - 40))

    # 龙门架位于 X = BASE_X_CEN（直接承托 Z 向微调台与柔度固定基座）
    gx = BASE_X_CEN
    for y in (-FRAME_WID / 2 + 10, FRAME_WID / 2 - 10):
        parts.append(make_2020_beam(V(gx, y, 20), "Z", GANTRY_H))
        # L 型角码加强筋（底座处）
        parts.append(box_at(gx - 20, y, 30, 20, 18, 20))
        parts.append(box_at(gx + 20, y, 30, 20, 18, 20))
    # 龙门顶横梁
    parts.append(make_2020_beam(V(gx, -FRAME_WID / 2, 20 + GANTRY_H + 10), "Y", FRAME_WID))
    return Part.makeCompound(parts)


def build_linear_stage_and_board():
    """子装配 2：直线导轨滑台、同步带步进电机与可换黑板试样。"""
    rails = []
    # 双直线光轴/导轨 (Y = ±45 mm, Z = 26 mm)
    for y in (-45.0, 45.0):
        rails.append(cyl_between(V(-260, y, 26), V(260, y, 26), 5.0))
        # 端座
        for x in (-265.0, 265.0):
            rails.append(box_at(x, y, 27, 14, 24, 14))
        # 滑块 (4 个)
        for x in (-65.0, 65.0):
            rails.append(box_at(x, y, 28, 32, 26, 16))

    # 42 步进电机 (NEMA17) 位于左端 X = -275, Y = 0
    motor = box_at(-275, 0, 41, 42, 42, 42)
    pulley_l = cyl_between(V(-275, 0, 20), V(-275, 0, 34), 8.0)
    pulley_r = cyl_between(V(270, 0, 20), V(270, 0, 34), 8.0)
    belt = box_at(-2.5, 0, 27, 545, 6, 2)

    # 铝制滑板与黑板托架
    carriage = box_at(0, 0, 41, 220, 118, 8)
    # 黑板试样 (400 x 120 x 6 mm，上表面严格在 BOARD_TOP_Z = 52.0 mm)
    board = box_at(0, 0, BOARD_TOP_Z - BOARD_THK / 2.0, BOARD_LEN, BOARD_WID, BOARD_THK)
    # 4 角黑板压片
    clips = []
    for sx in (-195, 195):
        for sy in (-55, 55):
            clips.append(box_at(sx, sy, BOARD_TOP_Z - 1.0, 12, 12, 4))

    return {
        "rails_and_drive": Part.makeCompound(rails + [motor, pulley_l, pulley_r, belt]),
        "carriage": Part.makeCompound([carriage] + clips),
        "blackboard": board,
    }


def build_z_stage_and_loadcell():
    """子装配 3：Z 向精密手动升降微调台 + 10 N 测力传感器安装组件。"""
    gx = BASE_X_CEN
    z_gantry_bot = 20.0 + GANTRY_H  # 龙门横梁下表面 Z = 360 mm
    # 10 N 悬臂梁/S 型称重传感器（串联在柔度固定基座顶面之上）
    lc_h = 18.0
    lc_zc = BASE_Z_TOP + lc_h / 2.0
    loadcell = box_at(gx, 0, lc_zc, 28, 16, lc_h)
    loadcell = add_hole_y(loadcell, gx - 5, lc_zc, 4.0, -10, 20)
    loadcell = add_hole_y(loadcell, gx + 5, lc_zc, 4.0, -10, 20)

    # Z 向微调台主体 (36x42x36 mm) + 微分头旋钮，位于力传感器上方
    zs_h = 36.0
    zs_z_bot = BASE_Z_TOP + lc_h
    zs_zc = zs_z_bot + zs_h / 2.0
    zs_z_top = zs_z_bot + zs_h
    z_stage = box_at(gx, 0, zs_zc, 36, 42, zs_h)
    micrometer = cyl_between(V(gx, 21, zs_zc), V(gx, 52, zs_zc), 6.0)

    # 挂装立柱连接板（从 Z 向微调台顶面精确连至龙门横梁底面）
    bp_h = max(12.0, z_gantry_bot - zs_z_top)
    backplate = box_at(gx, 0, zs_z_top + bp_h / 2.0, 22, 56, bp_h)
    return {
        "z_stage": Part.makeCompound([backplate, z_stage, micrometer]),
        "loadcell": loadcell,
    }


def build_part_01_flexure_base():
    """定制零件 01：柔度模块固定基座（接力传感器与 Y 向双片簧右端，带 Y 向锁止销耳）。"""
    h = BASE_Z_TOP - BASE_Z_BOT
    zc = 0.5 * (BASE_Z_BOT + BASE_Z_TOP)
    body = box_at(BASE_X_CEN, 0, zc, BASE_X_W, 28.0, h)
    # 左侧切出上下片簧定位台阶
    # 顶部 M3×4 安装孔（接力传感器）
    for dx in (-8, 8):
        for dy in (-5, 5):
            body = add_hole_z(body, BASE_X_CEN + dx, dy, 1.7, BASE_Z_TOP - 10, 12)
    # 上下片簧压紧 M3 螺纹通孔（沿 Z）
    for dy in (-9, 9):
        body = add_hole_z(body, BASE_X0 + 6, dy, 1.7, BASE_Z_BOT - 1, h + 2)
    # 向前伸出的 Y 向锁止销连接臂（嵌入主体 1 mm 避免共面退化，跨越 Y 片簧至过渡块前侧）
    arm_len = LY_EFF + 14.0
    arm = box_at(BASE_X0 - arm_len / 2.0 + 4.0, -16.5, MID_Z_CEN, arm_len, 7.0, 14.0)
    body = body.fuse(arm)
    # M4 锁止销孔（沿 Y 轴贯通，位于 X = Y_SPR_X0 - 4.0）
    body = add_hole_y(body, Y_SPR_X0 - 4.0, MID_Z_CEN, LOCK_PIN_DIA / 2.0 + 0.1, -24, 14)
    return body.removeSplitter()


def build_part_02_mid_bridge():
    """定制零件 02：Y-X 正交过渡块（接 Y 向片簧左端 + X 向双片簧顶端，带 Y/X 锁止销孔）。"""
    body = box_at(MID_X_CEN, 0, MID_Z_CEN, MID_X_W, 28.0, MID_H)
    # 中央减重通孔
    body = add_hole_y(body, MID_X_CEN, MID_Z_CEN, 6.5, -16, 32)
    # 右侧 Y 向片簧压板 M3 螺孔（位于 X = Y_SPR_X0 - 5，远离 sx=14 槽）
    for dy in (-9, 9):
        body = add_hole_z(body, Y_SPR_X0 - 5, dy, 1.7, MID_Z_BOT - 1, MID_H + 2)
    # 底部 X 向双片簧夹持槽与 M3 锁紧孔（两片间距 X_SPRING_GAP = 28 mm）
    for sx in (-X_SPRING_GAP / 2.0, X_SPRING_GAP / 2.0):
        slot = box_at(MID_X_CEN + sx, 0, MID_Z_BOT + 5, 1.4, 20.0, 12.0)
        body = body.cut(slot)
        body = add_hole_x(body, -7.5, MID_Z_BOT + 5, 1.7, MID_X_CEN + sx - 5, 10)
        body = add_hole_x(body, 7.5, MID_Z_BOT + 5, 1.7, MID_X_CEN + sx - 5, 10)
    # Y 向锁止销对准孔（在过渡块前侧，与固定基座锁止臂同轴）
    body = add_hole_y(body, Y_SPR_X0 - 4.0, MID_Z_CEN, LOCK_PIN_DIA / 2.0 + 0.1, -16, 12)
    # 向下伸出的 X 向锁止销连接臂（嵌入主体 1 mm 避免共面退化，在后侧伸至浮动载台高度）
    x_arm_h = LX_EFF + 16.0
    x_arm = box_at(MID_X_CEN, 16.5, MID_Z_BOT - x_arm_h / 2.0 + 8.0, 14.0, 7.0, x_arm_h)
    body = body.fuse(x_arm)
    # M4 X 向锁止销孔（位于浮动载台中心高度）
    body = add_hole_y(body, MID_X_CEN, FLOAT_Z_BOT + FLOAT_H / 2.0, LOCK_PIN_DIA / 2.0 + 0.1, 10, 14)
    return body.removeSplitter()


def build_part_03_floating_stage():
    """定制零件 03：X-θ 浮动载台（接 X 向片簧下端 + θ 交叉片簧上端，带 X/θ 锁止销孔）。"""
    zc = FLOAT_Z_BOT + FLOAT_H / 2.0
    body = box_at(MID_X_CEN, 0, zc, MID_X_W, 28.0, FLOAT_H)
    # X 向锁止销对准孔（后侧与过渡块下伸臂同轴）
    body = add_hole_y(body, MID_X_CEN, zc, LOCK_PIN_DIA / 2.0 + 0.1, 2, 14)
    # 顶部 X 向双片簧夹持 M3 螺孔
    for sx in (-X_SPRING_GAP / 2.0, X_SPRING_GAP / 2.0):
        body = add_hole_x(body, -8, zc, 1.7, MID_X_CEN + sx - 6, 12)
        body = add_hole_x(body, 8, zc, 1.7, MID_X_CEN + sx - 6, 12)
    # 底部对称垂耳（夹持 θ 交叉片簧上端 + 转动锁止销孔）
    ear_h = 16.0
    for sx in (-12.0, 12.0):
        ear = box_at(MID_X_CEN + sx, 0, FLOAT_Z_BOT - ear_h / 2.0 + 2.0, 7.0, 24.0, ear_h)
        body = body.fuse(ear)
    # θ 转动锁止销孔（位于枢轴正上方 12 mm 处，贯穿前后耳）
    body = add_hole_y(body, MID_X_CEN, FLOAT_Z_BOT - 6.0, LOCK_PIN_DIA / 2.0 + 0.1, -15, 30)
    return body.removeSplitter()


def build_part_04_chalk_clamp_v2():
    """
    定制零件 04：轻量化调角粉笔夹头 chalk-clamp-v2（3D 打印核心件）。
    目标质量：PLA 5–8 g（体积 4000–6450 mm³），支持 -15° ~ +55° 连续调角，
    兼容 Ø7 mm 标准粉笔（换衬套兼容 Ø7–10 mm），自带 θ 转动锁止销耳。
    """
    bore_r = (CHALK_DIA + CLAMP_BORE_CLEARANCE) / 2.0
    outer_r = bore_r + CLAMP_WALL

    # 1) 在局部坐标系中沿 +Z 轴构建轻量化开槽圆柱夹套，中心在原点 (0,0,0)
    sleeve = Part.makeCylinder(outer_r, CLAMP_GRIP_LEN, V(0, 0, -CLAMP_GRIP_LEN / 2.0), V(0, 0, 1))
    # 夹紧耳（+X 侧）
    ear_x = outer_r + 3.2
    ear = Part.makeBox(7.0, 6.2, CLAMP_GRIP_LEN, V(outer_r - 1.5, -3.1, -CLAMP_GRIP_LEN / 2.0))
    sleeve = sleeve.fuse(ear)
    # 粉笔内孔
    sleeve = sleeve.cut(Part.makeCylinder(bore_r, CLAMP_GRIP_LEN + 2, V(0, 0, -CLAMP_GRIP_LEN / 2.0 - 1), V(0, 0, 1)))
    # 弹性开口缝（沿 XZ 平面切开夹紧耳）
    sleeve = sleeve.cut(Part.makeBox(12.0, CLAMP_SPLIT, CLAMP_GRIP_LEN + 2, V(0, -CLAMP_SPLIT / 2.0, -CLAMP_GRIP_LEN / 2.0 - 1)))
    # M3 夹紧螺钉孔（沿 Y 轴穿过夹紧耳）
    sleeve = sleeve.cut(Part.makeCylinder(1.65, 10.0, V(ear_x, -5.0, 0), V(0, 1, 0)))

    # 将局部夹套旋转至名义倾角 THETA_DEG（局部 +Z -> u_chalk），再平移至枢轴 PIVOT_H
    # 注意：绕 Y 轴旋转 -THETA_DEG 使 (0,0,1) -> (-sin θ, 0, cos θ) = u_chalk
    sleeve.rotate(V(0, 0, 0), V(0, 1, 0), -THETA_DEG)
    sleeve.translate(PIVOT_H)

    # 2) 轻量化调角扇形板（位于 Y = -outer_r - 2.0 平面，中心在 PIVOT_H）
    # 扇形半径 19 mm，厚 2.8 mm，带 -15° ~ +55° 弧形 M3 调角槽与减重孔
    plate_y = -outer_r - 1.8
    plate_thk = 2.8
    disc = Part.makeCylinder(19.0, plate_thk, V(PIVOT_H.x, plate_y - plate_thk / 2.0, PIVOT_H.z), V(0, 1, 0))
    # 仅保留上半侧轻量化扇区（裁掉不需要的下半弧）
    cut_bot = Part.makeBox(50.0, 10.0, 30.0, V(PIVOT_H.x - 25.0, plate_y - 5.0, PIVOT_H.z - 30.0 - 4.0))
    fan = disc.cut(cut_bot)
    # 弧形调角槽（半径 13.5 mm，宽 3.4 mm，覆盖 -15° ~ +55°）
    slot_pts = []
    for deg in range(-15, 56, 5):
        rad = math.radians(deg)
        sx = PIVOT_H.x - 13.5 * math.sin(rad)
        sz = PIVOT_H.z + 13.5 * math.cos(rad)
        slot_pts.append(V(sx, plate_y - 4.0, sz))
    for i in range(len(slot_pts)):
        p = slot_pts[i]
        fan = fan.cut(Part.makeCylinder(1.7, 8.0, p, V(0, 1, 0)))
        if i > 0:
            p0 = slot_pts[i - 1]
            mid = p0.add(p).multiply(0.5)
            d = p.sub(p0)
            seg_len = d.Length
            ang = math.degrees(math.atan2(d.z, d.x))
            seg = Part.makeBox(seg_len, 8.0, 3.4, V(-seg_len / 2.0, -4.0, -1.7))
            seg.rotate(V(0, 0, 0), V(0, 1, 0), -ang)
            seg.translate(V(mid.x, plate_y, mid.z))
            fan = fan.cut(seg)
    # 枢轴中心孔（M3）
    fan = fan.cut(Part.makeCylinder(1.65, 10.0, V(PIVOT_H.x, plate_y - 5.0, PIVOT_H.z), V(0, 1, 0)))

    # 3) 连接桥与上方交叉片簧夹持座（轻量化薄壁）
    bridge = box_at(PIVOT_H.x, plate_y + 2.6, PIVOT_H.z + 1.0, 8.0, 5.0, 8.0)
    top_tab = box_at(PIVOT_H.x, 0.0, PIVOT_H.z + 11.5, 16.0, 14.0, 4.0)
    # θ 转动锁止销匹配耳（向上伸入浮动载台两耳之间，带 M4 销孔）
    lock_ear = box_at(PIVOT_H.x, 0.0, FLOAT_Z_BOT - 6.0, 10.0, 8.0, 10.0)
    lock_ear = add_hole_y(lock_ear, PIVOT_H.x, FLOAT_Z_BOT - 6.0, LOCK_PIN_DIA / 2.0 + 0.1, -6, 12)

    clamp = sleeve.fuse(fan).fuse(bridge).fuse(top_tab).fuse(lock_ear).removeSplitter()
    return clamp


def build_part_05_spring_clamp_plate():
    """定制零件 05：通用弹簧钢片压板（铝/不锈钢，28×12×3 mm，2×M3 通孔）。"""
    plate = box_at(0, 0, 0, 12.0, 28.0, 3.0)
    for dy in (-9.0, 9.0):
        plate = add_hole_z(plate, 0, dy, 1.7, -3.0, 6.0)
    return plate.removeSplitter()


def build_spring_blades():
    """65Mn 弹簧钢片组（X 向双片、Y/法向双片、θ 向交叉双片）。"""
    blades = []
    # X 向双平行片簧 (t=0.15 mm, b=12 mm, 有效长 48 mm，夹持余量各 +8 mm)
    for sx in (-X_SPRING_GAP / 2.0, X_SPRING_GAP / 2.0):
        blades.append(
            box_at(MID_X_CEN + sx, 0, FLOAT_Z_TOP + LX_EFF / 2.0, max(TX_SPRING, 0.4), BX_SPRING, LX_EFF + 16.0)
        )
    # Y(法向/3D Z) 向双平行片簧 (t=0.50 mm, b=15 mm, 有效长 50 mm，夹持余量各 +10 mm)
    for sz in (Y_SPR_Z_BOT, Y_SPR_Z_TOP):
        blades.append(
            box_at(Y_SPR_X0 + LY_EFF / 2.0, 0, sz, LY_EFF + 20.0, BY_SPRING, TY_SPRING)
        )
    # θ 向交叉片簧铰链 (两片 ±45° 交叉，沿 Y 错开 ±5.5 mm 避免干涉)
    zc_th = PIVOT_H.z + 14.5
    for sign, y_off in [(1, -5.5), (-1, 5.5)]:
        b = Part.makeBox(LTH_EFF + 6.0, BTH_SPRING, max(TTH_SPRING, 0.35),
                         V(-(LTH_EFF + 6.0) / 2.0, -BTH_SPRING / 2.0, -0.18))
        b.rotate(V(0, 0, 0), V(0, 1, 0), sign * 45.0)
        b.translate(V(PIVOT_H.x, y_off, zc_th))
        blades.append(b)
    return Part.makeCompound(blades)


def build_lock_pins():
    """双模式快拆锁止销（3 根 M4 定位销，插销=E2 稳滑模式，拔销=v4 虚线模式）。"""
    pins = []
    # 1. Y(法向) 锁止销
    pins.append(cyl_between(V(Y_SPR_X0 - 4.0, -24.0, MID_Z_CEN), V(Y_SPR_X0 - 4.0, -6.0, MID_Z_CEN), LOCK_PIN_DIA / 2.0))
    pins.append(cyl_between(V(Y_SPR_X0 - 4.0, -28.0, MID_Z_CEN), V(Y_SPR_X0 - 4.0, -24.0, MID_Z_CEN), 4.0))
    # 2. X(切向) 锁止销
    z_fl = FLOAT_Z_BOT + FLOAT_H / 2.0
    pins.append(cyl_between(V(MID_X_CEN, 6.0, z_fl), V(MID_X_CEN, 24.0, z_fl), LOCK_PIN_DIA / 2.0))
    pins.append(cyl_between(V(MID_X_CEN, 24.0, z_fl), V(MID_X_CEN, 28.0, z_fl), 4.0))
    # 3. θ(转动) 锁止销
    pins.append(cyl_between(V(MID_X_CEN, -16.0, FLOAT_Z_BOT - 6.0), V(MID_X_CEN, 16.0, FLOAT_Z_BOT - 6.0), LOCK_PIN_DIA / 2.0))
    pins.append(cyl_between(V(MID_X_CEN, -20.0, FLOAT_Z_BOT - 6.0), V(MID_X_CEN, -16.0, FLOAT_Z_BOT - 6.0), 4.0))
    return Part.makeCompound(pins)


def build_chalk():
    """标准粉笔实体（Ø7 mm × 100 mm，伸出 80 mm，42.5° 接触黑板中心）。"""
    return cyl_between(TIP_PT, TAIL_PT, CHALK_DIA / 2.0)


# =============================================================================
# 5. 装配生成、体积/质量校验与多格式导出
# =============================================================================
def main():
    doc = App.newDocument("ChalkApparatusV2")

    frame_shape = build_frame_and_gantry()
    stage_dict = build_linear_stage_and_board()
    z_dict = build_z_stage_and_loadcell()

    p01_base = build_part_01_flexure_base()
    p02_mid = build_part_02_mid_bridge()
    p03_float = build_part_03_floating_stage()
    p04_clamp = build_part_04_chalk_clamp_v2()
    p05_plate = build_part_05_spring_clamp_plate()
    springs_shape = build_spring_blades()
    pins_shape = build_lock_pins()
    chalk_shape = build_chalk()

    # 添加至 FreeCAD 文档树
    def add_obj(name, label, shape):
        obj = doc.addObject("Part::Feature", name)
        obj.Label = label
        obj.Shape = shape
        return obj

    add_obj("AluminumFrameGantry", "01_2020铝型材底框与龙门架", frame_shape)
    add_obj("LinearStageDrive", "02_直线导轨与同步带步进驱动", stage_dict["rails_and_drive"])
    add_obj("StageCarriage", "03_黑板滑板与压片", stage_dict["carriage"])
    add_obj("BlackboardSample", "04_可更换黑板试样_400x120x6", stage_dict["blackboard"])
    add_obj("ZMicroStage", "05_Z向预载微调升降台", z_dict["z_stage"])
    add_obj("LoadCell10N", "06_10N测力传感器", z_dict["loadcell"])
    add_obj("FlexureBaseMount", "07_定制件01_柔度模块固定基座", p01_base)
    add_obj("FlexureMidBridge", "08_定制件02_YX正交过渡块", p02_mid)
    add_obj("FlexureFloatingStage", "09_定制件03_XTheta浮动载台", p03_float)
    add_obj("SpringSteelBlades", "10_65Mn弹簧钢片组_XYZ", springs_shape)
    add_obj("DualModeLockPins", "11_双模式M4快拆锁止销", pins_shape)
    add_obj("ChalkClampV2", "12_定制件04_轻量化调角粉笔夹头v2", p04_clamp)
    add_obj("ChalkStick", "13_标准粉笔_D7x100_L80_42p5deg", chalk_shape)

    # 在装配体中同时放置 4 块代表性片簧压板
    plates_asm = []
    for x_p in (BASE_X0 + 6.0, Y_SPR_X0 - 6.0):
        for z_p in (Y_SPR_Z_TOP + 2.0, Y_SPR_Z_BOT - 2.0):
            pl = p05_plate.copy()
            pl.translate(V(x_p, 0, z_p))
            plates_asm.append(pl)
    add_obj("SpringClampPlates", "14_定制件05_片簧压板组", Part.makeCompound(plates_asm))

    doc.recompute()

    # 保存 FreeCAD 原生装配体工程文件
    fcstd_path = os.path.join(OUT_DIR, "chalk_apparatus_v2_assembly.FCStd")
    doc.saveAs(fcstd_path)

    # 导出 5 个可独立 3D 打印 / CNC 加工的定制零件 (STEP + STL)
    export_parts = [
        ("01_flexure_base_mount", p01_base),
        ("02_flexure_mid_bridge", p02_mid),
        ("03_flexure_floating_stage", p03_float),
        ("04_chalk_clamp_v2_body", p04_clamp),
        ("05_spring_clamp_plate", p05_plate),
    ]
    part_metrics = {}
    for stem, shp in export_parts:
        step_p = os.path.join(PARTS_DIR, f"{stem}.step")
        stl_p = os.path.join(PARTS_DIR, f"{stem}.stl")
        shp.exportStep(step_p)
        Mesh.export([doc.addObject("Part::Feature", f"_tmp_{stem}")], stl_p) if False else None
        mesh_obj = Mesh.Mesh(shp.tessellate(0.08))
        mesh_obj.write(stl_p)
        vol_mm3 = shp.Volume
        bb = shp.BoundBox
        part_metrics[stem] = {
            "valid": bool(shp.isValid()),
            "solids": len(shp.Solids),
            "volume_mm3": round(vol_mm3, 2),
            "est_mass_pla_g": round(vol_mm3 * RHO_PLA, 2),
            "bbox_mm": [round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)],
        }

    # 导出整机 STEP 与核心柔度子装配 STL（供可视化渲染）
    all_objs = [o for o in doc.Objects if hasattr(o, "Shape")]
    asm_step = os.path.join(PARTS_DIR, "06_chalk_apparatus_v2_assembly.step")
    Part.export(all_objs, asm_step)

    # 为多视角渲染导出分组 STL
    viz_dir = os.path.join(OUT_DIR, "_viz_stl")
    os.makedirs(viz_dir, exist_ok=True)
    viz_groups = {
        "frame": frame_shape,
        "rails": stage_dict["rails_and_drive"],
        "carriage": stage_dict["carriage"],
        "blackboard": stage_dict["blackboard"],
        "z_stage": z_dict["z_stage"],
        "loadcell": z_dict["loadcell"],
        "p01_base": p01_base,
        "p02_mid": p02_mid,
        "p03_float": p03_float,
        "p04_clamp": p04_clamp,
        "plates": Part.makeCompound(plates_asm),
        "springs": springs_shape,
        "pins": pins_shape,
        "chalk": chalk_shape,
    }
    for gname, gshp in viz_groups.items():
        Mesh.Mesh(gshp.tessellate(0.15)).write(os.path.join(viz_dir, f"{gname}.stl"))

    # 保存参数与力学校验报告 JSON
    stiff = calc_stiffness()
    report = {
        "freecad_version": ".".join(App.Version()[:3]),
        "design_baseline": "v4_COMSOL_apparatus_upgrade_2026-12-03",
        "key_coordinates_mm": {
            "chalk_tip": [round(TIP_PT.x, 2), round(TIP_PT.y, 2), round(TIP_PT.z, 2)],
            "clamp_pivot_H": [round(PIVOT_H.x, 2), round(PIVOT_H.y, 2), round(PIVOT_H.z, 2)],
            "blackboard_top_Z": BOARD_TOP_Z,
            "gantry_X": round(BASE_X_CEN, 2),
        },
        "theoretical_stiffness_route_A": {k: round(v, 4) for k, v in stiff.items()},
        "parts_metrics": part_metrics,
    }
    report_path = os.path.join(OUT_DIR, "model_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("=== FreeCAD 建模完成 ===")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
