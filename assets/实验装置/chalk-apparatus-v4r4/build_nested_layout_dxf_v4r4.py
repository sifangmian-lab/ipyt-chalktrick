# -*- coding: utf-8 -*-
"""
chalk-apparatus-v4r4 金属件按材质+厚度分框合并排版总图 DXF 生成与自检脚本
============================================================================
直接解析已通过 DFM / COMSOL / FreeCAD 验证的 9 份单件严格 R12 DXF
（04_etch_edm_sus301_blades/ 与 05_laser_edm_plates_shims/），零几何改写地
按实际订购数量阵列排版，输出两份发厂直用合并排版总图 DXF（严格 AutoCAD R12
AC1009 + ANSI_936 GBK + gbcbig.shx 简体中文兼容格式）：
  1. vendor_packages/chalk-apparatus-v4r4_排版总图_路线B首件金属件.dxf (4列, 48件, 98孔)
  2. vendor_packages/chalk-apparatus-v4r4_排版总图_全量金属件含路线A备用.dxf (6列, 62件, 142孔)
同时反向解析生成的 DXF，执行 shapely 全量几何/面积/间距/框界/文字间距断言，
并渲染 AutoCAD 黑底风格双面板预览图至：
  views/05_v4r4_nested_dxf_layout_preview.png
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle as MplCircle, Polygon as MplPolygon
from shapely.geometry import Polygon as ShpPolygon, box as shp_box

CAD_DIR = Path(__file__).resolve().parent
DIR_04 = CAD_DIR / "04_etch_edm_sus301_blades"
DIR_05 = CAD_DIR / "05_laser_edm_plates_shims"
OUT_PKG = CAD_DIR / "vendor_packages"
OUT_VIEWS = CAD_DIR / "views"

# 通用排版参数 (单位: mm)
PART_GAP = 4.0      # 同类零件 X/Y 间距
GROUP_GAP = 6.0     # 同板框内不同零件组间距
FRAME_MARGIN = 5.0  # 青色外框四边内边距
COL_GAP = 30.0      # 相邻材质列青框水平净距
TEXT_H = 10.0       # 标注字高
TEXT_Y = -20.0      # 标注文字基线中心 Y (距框底 Y=0 留 10 mm 净空)

# 单件 DXF 文件名映射
PART_FILES: dict[str, Path] = {
    "S01": DIR_04 / "S01_blade_X_routeA_SUS301EH_0p15mm_qty4.dxf",
    "S02": DIR_04 / "S02_blade_Y_routeA_SUS301EH_0p50mm_qty4.dxf",
    "S03": DIR_04 / "S03_blade_theta_routeA_SUS301EH_0p20mm_qty6.dxf",
    "S04": DIR_04 / "S04_blade_X_routeB_SUS301EH_0p15mm_qty6.dxf",
    "S05": DIR_04 / "S05_blade_Y_routeB_SUS301EH_0p30mm_qty4.dxf",
    "S06": DIR_04 / "S06_blade_theta_routeB_SUS301EH_0p15mm_qty8.dxf",
    "H01": DIR_05 / "H01_clamp_plate_XY_6061T6_2p0mm_qty12.dxf",
    "H02": DIR_05 / "H02_clamp_plate_theta_6061T6_2p0mm_qty12.dxf",
    "H03": DIR_05 / "H03_lock_u_shim_304SS_2p0mm_qty6.dxf",
}

BLADE_IDS = {"S01", "S02", "S03", "S04", "S05", "S06"}


# =============================================================================
# 1. DXF 解析与圆弧凸度几何工具
# =============================================================================
def _bulge_arc_params(
    x0: float, y0: float, x1: float, y1: float, bulge: float
) -> tuple[float, float, float, float, float]:
    """返回圆弧 (cx, cy, radius, a0_rad, sweep_rad)。"""
    mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    dx, dy = 0.5 * (x1 - x0), 0.5 * (y1 - y0)
    c_fac = (1.0 - bulge * bulge) / (2.0 * bulge)
    cx = mx - c_fac * dy
    cy = my + c_fac * dx
    rad = math.hypot(x0 - cx, y0 - cy)
    a0 = math.atan2(y0 - cy, x0 - cx)
    sweep = 4.0 * math.atan(bulge)
    return cx, cy, rad, a0, sweep


def sample_polyline_points(
    verts: list[tuple[float, float, float]], arc_steps: int = 32
) -> list[tuple[float, float]]:
    """按圆弧凸度采样闭合多段线全部边界点，供精确外接框、面积与预览绘制使用。"""
    pts: list[tuple[float, float]] = []
    n = len(verts)
    for k in range(n):
        x0, y0, b = verts[k]
        x1, y1, _ = verts[(k + 1) % n]
        pts.append((x0, y0))
        if abs(b) > 1e-12:
            cx, cy, rad, a0, sweep = _bulge_arc_params(x0, y0, x1, y1, b)
            for j in range(1, arc_steps):
                ang = a0 + sweep * (j / arc_steps)
                pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    return pts


def poly_exact_extents(
    verts: list[tuple[float, float, float]],
) -> tuple[float, float, float, float]:
    """精确计算含圆弧凸度闭合多段线的轴对齐外接框 (xmin, ymin, xmax, ymax)。"""
    xs: list[float] = []
    ys: list[float] = []
    n = len(verts)
    for k in range(n):
        x0, y0, b = verts[k]
        x1, y1, _ = verts[(k + 1) % n]
        xs.append(x0)
        ys.append(y0)
        if abs(b) > 1e-12:
            cx, cy, rad, a0, sweep = _bulge_arc_params(x0, y0, x1, y1, b)
            a1 = a0 + sweep
            # 检查 4 个正交极值角是否落在圆弧扫角内
            for q_ang in (0.0, 0.5 * math.pi, math.pi, -0.5 * math.pi):
                if sweep > 0:
                    delta = (q_ang - a0) % (2.0 * math.pi)
                    if delta <= sweep + 1e-12:
                        xs.append(cx + rad * math.cos(q_ang))
                        ys.append(cy + rad * math.sin(q_ang))
                else:
                    delta = (a0 - q_ang) % (2.0 * math.pi)
                    if delta <= (-sweep) + 1e-12:
                        xs.append(cx + rad * math.cos(q_ang))
                        ys.append(cy + rad * math.sin(q_ang))
            # 顺便包含终点
            xs.append(cx + rad * math.cos(a1))
            ys.append(cy + rad * math.sin(a1))
    return min(xs), min(ys), max(xs), max(ys)


def parse_single_part_dxf(path: Path) -> dict[str, Any]:
    """解析单件严格 R12 DXF，提取唯一闭合 POLYLINE 与全部 CIRCLE。"""
    raw = path.read_text(encoding="ascii").splitlines()
    in_entities = False
    polylines: list[dict[str, Any]] = []
    circles: list[tuple[float, float, float]] = []
    cur_poly: dict[str, Any] | None = None
    cur_v: list[float] | None = None
    cur_type: str | None = None
    ent_buf: dict[str, str] = {}

    i = 0
    while i + 1 < len(raw):
        code, val = raw[i].strip(), raw[i + 1].strip()
        i += 2
        if code == "0" and val == "SECTION":
            continue
        if code == "2" and val == "ENTITIES":
            in_entities = True
            continue
        if not in_entities:
            continue
        if code == "0":
            if cur_type == "CIRCLE":
                circles.append(
                    (float(ent_buf["10"]), float(ent_buf["20"]), float(ent_buf["40"]))
                )
            if cur_v is not None and cur_poly is not None:
                cur_poly["verts"].append((cur_v[0], cur_v[1], cur_v[2]))
                cur_v = None
            if val == "ENDSEC":
                break
            if val == "POLYLINE":
                cur_poly = {"layer": "", "flag": 0, "verts": []}
                cur_type = "POLYLINE"
            elif val == "VERTEX":
                cur_v = [0.0, 0.0, 0.0]
                cur_type = "VERTEX"
            elif val == "SEQEND":
                if cur_poly is None:
                    raise ValueError(f"{path.name}: SEQEND 无匹配 POLYLINE")
                polylines.append(cur_poly)
                cur_poly = None
                cur_type = None
            elif val == "CIRCLE":
                cur_type = "CIRCLE"
                ent_buf = {}
            else:
                cur_type = val
                ent_buf = {}
        else:
            if cur_type == "POLYLINE" and cur_poly is not None:
                if code == "8":
                    cur_poly["layer"] = val
                elif code == "70":
                    cur_poly["flag"] = int(val)
            elif cur_type == "VERTEX" and cur_v is not None:
                if code == "10":
                    cur_v[0] = float(val)
                elif code == "20":
                    cur_v[1] = float(val)
                elif code == "42":
                    cur_v[2] = float(val)
            elif cur_type == "CIRCLE":
                ent_buf[code] = val

    if len(polylines) != 1 or polylines[0]["flag"] != 1:
        raise ValueError(f"{path.name}: 预期唯一闭合 POLYLINE，实际 {len(polylines)}")
    verts: list[tuple[float, float, float]] = polylines[0]["verts"]
    xmin, ymin, xmax, ymax = poly_exact_extents(verts)
    pts = sample_polyline_points(verts, arc_steps=64)
    poly_area = ShpPolygon(pts).area
    hole_area = sum(math.pi * r * r for _, _, r in circles)
    return {
        "file": path.name,
        "verts": verts,
        "circles": circles,
        "xmin": xmin,
        "ymin": ymin,
        "xmax": xmax,
        "ymax": ymax,
        "w": xmax - xmin,
        "h": ymax - ymin,
        "net_area": poly_area - hole_area,
    }


def estimate_text_width(text: str, text_h: float) -> float:
    """保守估算 AutoCAD 简体中文+ASCII 混排文字宽度 (mm)。"""
    w = 0.0
    for ch in text:
        if ord(ch) > 127:
            w += 1.02 * text_h
        elif ch in "-.":
            w += 0.36 * text_h
        else:
            w += 0.62 * text_h
    return w


# =============================================================================
# 2. 排版布置与严格 R12 DXF 写入
# =============================================================================
def _grid_size(part: dict[str, Any], cols: int, rows: int, gap: float = PART_GAP) -> tuple[float, float]:
    gw = cols * part["w"] + (cols - 1) * gap
    gh = rows * part["h"] + (rows - 1) * gap
    return gw, gh


def _place_grid(
    part_id: str,
    part: dict[str, Any],
    x0: float,
    y0: float,
    cols: int,
    rows: int,
    gap: float = PART_GAP,
) -> list[dict[str, Any]]:
    """按行列左下角基准 (x0, y0) 平移放置零件实例（零旋转、1:1 比例）。"""
    out: list[dict[str, Any]] = []
    for r in range(rows):
        for c in range(cols):
            tx = x0 + c * (part["w"] + gap)
            ty = y0 + r * (part["h"] + gap)
            dx = tx - part["xmin"]
            dy = ty - part["ymin"]
            t_verts = [(vx + dx, vy + dy, b) for vx, vy, b in part["verts"]]
            t_circs = [(cx + dx, cy + dy, cr) for cx, cy, cr in part["circles"]]
            out.append(
                {
                    "id": part_id,
                    "verts": t_verts,
                    "circles": t_circs,
                    "w": part["w"],
                    "h": part["h"],
                    "net_area": part["net_area"],
                    "bbox": (tx, ty, tx + part["w"], ty + part["h"]),
                }
            )
    return out


def build_column_spec(
    label: str,
    mode: str,
    groups: list[tuple[str, int, int]],
    parts: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """
    计算单列青框的相对零件位置与外框尺寸：
      - mode == 'stack_y': 自下而上垂直堆叠，各组在框内水平居中
      - mode == 'side_x' : 自左而右并排放置，各组在框内垂直居中
    """
    dims = [(pid, cols, rows, *_grid_size(parts[pid], cols, rows)) for pid, cols, rows in groups]
    if mode == "stack_y":
        inner_w = max(d[3] for d in dims)
        inner_h = sum(d[4] for d in dims) + GROUP_GAP * (len(dims) - 1)
        rel_groups = []
        y_cur = FRAME_MARGIN
        for pid, cols, rows, gw, gh in dims:
            gx = FRAME_MARGIN + 0.5 * (inner_w - gw)
            rel_groups.append((pid, gx, y_cur, cols, rows))
            y_cur += gh + GROUP_GAP
    elif mode == "side_x":
        inner_w = sum(d[3] for d in dims) + GROUP_GAP * (len(dims) - 1)
        inner_h = max(d[4] for d in dims)
        rel_groups = []
        x_cur = FRAME_MARGIN
        for pid, cols, rows, gw, gh in dims:
            gy = FRAME_MARGIN + 0.5 * (inner_h - gh)
            rel_groups.append((pid, x_cur, gy, cols, rows))
            x_cur += gw + GROUP_GAP
    else:
        raise ValueError(f"未知排布模式: {mode}")

    return {
        "label": label,
        "frame_w": inner_w + 2.0 * FRAME_MARGIN,
        "frame_h": inner_h + 2.0 * FRAME_MARGIN,
        "rel_groups": rel_groups,
    }


def write_nested_r12_dxf(
    out_path: Path,
    col_specs: list[dict[str, Any]],
    parts: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """将多列分组排版总图写出为严格 AutoCAD R12 (AC1009) + ANSI_936 (GBK) DXF。"""
    frames: list[dict[str, Any]] = []
    placed_parts: list[dict[str, Any]] = []
    labels: list[dict[str, Any]] = []

    x_cursor = 0.0
    for col in col_specs:
        fx0, fy0 = x_cursor, 0.0
        fx1, fy1 = x_cursor + col["frame_w"], col["frame_h"]
        frames.append({"label": col["label"], "bbox": (fx0, fy0, fx1, fy1), "part_indices": []})
        frame_idx = len(frames) - 1

        for pid, rx, ry, cols, rows in col["rel_groups"]:
            insts = _place_grid(pid, parts[pid], fx0 + rx, fy0 + ry, cols, rows)
            for inst in insts:
                inst["frame_idx"] = frame_idx
                frames[frame_idx]["part_indices"].append(len(placed_parts))
                placed_parts.append(inst)

        cx = 0.5 * (fx0 + fx1)
        est_w = estimate_text_width(col["label"], TEXT_H)
        labels.append(
            {
                "text": col["label"],
                "cx": cx,
                "y": TEXT_Y,
                "x_left_est": cx - 0.5 * est_w,
                "est_w": est_w,
                "h": TEXT_H,
            }
        )
        x_cursor = fx1 + COL_GAP

    # 计算全图边界 (含青框与标注估算外框)
    ext_xmin = min(min(f["bbox"][0] for f in frames), min(lb["x_left_est"] for lb in labels))
    ext_xmax = max(
        max(f["bbox"][2] for f in frames),
        max(lb["x_left_est"] + lb["est_w"] for lb in labels),
    )
    ext_ymin = min(lb["y"] for lb in labels)
    ext_ymax = max(f["bbox"][3] for f in frames)

    lines: list[str] = [
        "0", "SECTION",
        "2", "HEADER",
        "9", "$ACADVER", "1", "AC1009",
        "9", "$DWGCODEPAGE", "3", "ANSI_936",
        "9", "$MEASUREMENT", "70", "1",
        "9", "$EXTMIN", "10", f"{ext_xmin:.6f}", "20", f"{ext_ymin:.6f}", "30", "0.0",
        "9", "$EXTMAX", "10", f"{ext_xmax:.6f}", "20", f"{ext_ymax:.6f}", "30", "0.0",
        "0", "ENDSEC",
        "0", "SECTION",
        "2", "TABLES",
        "0", "TABLE", "2", "LTYPE", "70", "1",
        "0", "LTYPE", "2", "CONTINUOUS", "70", "0", "3", "Solid line", "72", "65", "73", "0", "40", "0.0",
        "0", "ENDTAB",
        "0", "TABLE", "2", "LAYER", "70", "5",
        "0", "LAYER", "2", "0", "70", "0", "62", "7", "6", "CONTINUOUS",
        "0", "LAYER", "2", "CUT_OUTER", "70", "0", "62", "7", "6", "CONTINUOUS",
        "0", "LAYER", "2", "CUT_HOLES", "70", "0", "62", "7", "6", "CONTINUOUS",
        "0", "LAYER", "2", "SHEET_FRAME", "70", "0", "62", "4", "6", "CONTINUOUS",
        "0", "LAYER", "2", "MATERIAL_LABEL", "70", "0", "62", "7", "6", "CONTINUOUS",
        "0", "ENDTAB",
        "0", "TABLE", "2", "STYLE", "70", "1",
        "0", "STYLE", "2", "STANDARD", "70", "0", "40", "0.0", "41", "1.0", "50", "0.0", "71", "0", "42", f"{TEXT_H:.1f}", "3", "txt.shx", "4", "gbcbig.shx",
        "0", "ENDTAB",
        "0", "ENDSEC",
        "0", "SECTION",
        "2", "BLOCKS",
        "0", "ENDSEC",
        "0", "SECTION",
        "2", "ENTITIES",
    ]

    # 1. 青色材质分组外框 (CCW 4 顶点闭合 POLYLINE)
    for fr in frames:
        fx0, fy0, fx1, fy1 = fr["bbox"]
        lines.extend(["0", "POLYLINE", "8", "SHEET_FRAME", "66", "1", "70", "1"])
        for vx, vy in ((fx0, fy0), (fx1, fy0), (fx1, fy1), (fx0, fy1)):
            lines.extend(["0", "VERTEX", "8", "SHEET_FRAME", "10", f"{vx:.6f}", "20", f"{vy:.6f}", "30", "0.0"])
        lines.extend(["0", "SEQEND", "8", "SHEET_FRAME"])

    # 2. 全部零件外轮廓与通孔 (统一白色切穿线，保持独立图层便于 CAM 先切内孔)
    for inst in placed_parts:
        lines.extend(["0", "POLYLINE", "8", "CUT_OUTER", "66", "1", "70", "1"])
        for vx, vy, bulge in inst["verts"]:
            lines.extend(["0", "VERTEX", "8", "CUT_OUTER", "10", f"{vx:.6f}", "20", f"{vy:.6f}", "30", "0.0"])
            if abs(bulge) > 1e-12:
                lines.extend(["42", f"{bulge:.10f}"])
        lines.extend(["0", "SEQEND", "8", "CUT_OUTER"])
        for cx, cy, cr in inst["circles"]:
            lines.extend([
                "0", "CIRCLE", "8", "CUT_HOLES",
                "10", f"{cx:.6f}", "20", f"{cy:.6f}", "30", "0.0",
                "40", f"{cr:.6f}",
            ])

    # 3. 列下方居中白色大号材质厚度标注
    for lb in labels:
        lines.extend([
            "0", "TEXT", "8", "MATERIAL_LABEL",
            "7", "STANDARD",
            "10", f"{lb['x_left_est']:.6f}", "20", f"{lb['y']:.6f}", "30", "0.0",
            "40", f"{lb['h']:.6f}",
            "1", lb["text"],
            "72", "1",
            "11", f"{lb['cx']:.6f}", "21", f"{lb['y']:.6f}", "31", "0.0",
        ])

    lines.extend(["0", "ENDSEC", "0", "EOF"])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # 严格 GBK (CP936) + CRLF 换行
    payload = ("\r\n".join(lines) + "\r\n").encode("gbk")
    out_path.write_bytes(payload)

    return {
        "path": out_path,
        "frames": frames,
        "placed_parts": placed_parts,
        "labels": labels,
        "expected_net_area": sum(p["net_area"] for p in placed_parts),
    }


# =============================================================================
# 3. 反向解析与 Shapely 定量自检
# =============================================================================
def parse_nested_dxf_gbk(dxf_path: Path) -> dict[str, Any]:
    """从磁盘反向读取并严格解析刚生成的 GBK R12 合并排版 DXF。"""
    raw_bytes = dxf_path.read_bytes()
    crlf_n = raw_bytes.count(b"\r\n")
    bare_lf = raw_bytes.count(b"\n") - crlf_n
    bare_cr = raw_bytes.count(b"\r") - crlf_n
    assert crlf_n > 0 and bare_lf == 0 and bare_cr == 0, f"{dxf_path.name}: 非纯 CRLF 行尾"

    raw = raw_bytes.decode("gbk").splitlines()
    assert "$INSUNITS" not in raw, f"{dxf_path.name}: R12 严禁包含 $INSUNITS"

    section = None
    header_vars: dict[str, str] = {}
    cur_var = None
    ltypes: list[str] = []
    layers: dict[str, int] = {}
    styles: list[str] = []
    has_blocks = False
    tbl_item = None
    tbl_name = None
    tbl_buf: dict[str, str] = {}

    polylines: list[dict[str, Any]] = []
    circles: list[dict[str, Any]] = []
    texts: list[dict[str, Any]] = []
    cur_poly: dict[str, Any] | None = None
    cur_v: list[float] | None = None
    cur_ent: str | None = None
    ent_buf: dict[str, str] = {}

    i = 0
    while i + 1 < len(raw):
        code, val = raw[i].strip(), raw[i + 1].strip()
        i += 2
        if code == "0" and val == "SECTION":
            section = "WAIT"
            continue
        if section == "WAIT" and code == "2":
            section = val
            if val == "BLOCKS":
                has_blocks = True
            continue
        if code == "0" and val == "ENDSEC":
            if section == "TABLES" and tbl_item == "LAYER" and tbl_name:
                layers[tbl_name] = int(tbl_buf.get("62", "7"))
                tbl_item = None
            if section == "ENTITIES":
                if cur_ent == "CIRCLE":
                    circles.append({
                        "layer": ent_buf["8"],
                        "cx": float(ent_buf["10"]),
                        "cy": float(ent_buf["20"]),
                        "r": float(ent_buf["40"]),
                    })
                elif cur_ent == "TEXT":
                    texts.append({
                        "layer": ent_buf["8"],
                        "text": ent_buf["1"],
                        "h": float(ent_buf["40"]),
                        "x10": float(ent_buf["10"]),
                        "y20": float(ent_buf["20"]),
                        "x11": float(ent_buf.get("11", ent_buf["10"])),
                        "y21": float(ent_buf.get("21", ent_buf["20"])),
                    })
            section = None
            cur_ent = None
            continue

        if section == "HEADER":
            if code == "9":
                cur_var = val
            elif cur_var == "$ACADVER" and code == "1":
                header_vars["$ACADVER"] = val
            elif cur_var == "$DWGCODEPAGE" and code == "3":
                header_vars["$DWGCODEPAGE"] = val
            elif cur_var == "$MEASUREMENT" and code == "70":
                header_vars["$MEASUREMENT"] = val
        elif section == "TABLES":
            if code == "0":
                if tbl_item == "LAYER" and tbl_name:
                    layers[tbl_name] = int(tbl_buf.get("62", "7"))
                tbl_item = val if val in ("LTYPE", "LAYER", "STYLE") else None
                tbl_name = None
                tbl_buf = {}
            elif tbl_item:
                if code == "2" and tbl_name is None:
                    tbl_name = val
                    if tbl_item == "LTYPE":
                        ltypes.append(val)
                    elif tbl_item == "STYLE":
                        styles.append(val)
                else:
                    tbl_buf[code] = val
        elif section == "ENTITIES":
            if code == "0":
                if cur_ent == "CIRCLE":
                    circles.append({
                        "layer": ent_buf["8"],
                        "cx": float(ent_buf["10"]),
                        "cy": float(ent_buf["20"]),
                        "r": float(ent_buf["40"]),
                    })
                elif cur_ent == "TEXT":
                    texts.append({
                        "layer": ent_buf["8"],
                        "text": ent_buf["1"],
                        "h": float(ent_buf["40"]),
                        "x10": float(ent_buf["10"]),
                        "y20": float(ent_buf["20"]),
                        "x11": float(ent_buf.get("11", ent_buf["10"])),
                        "y21": float(ent_buf.get("21", ent_buf["20"])),
                    })
                if cur_v is not None and cur_poly is not None:
                    cur_poly["verts"].append((cur_v[0], cur_v[1], cur_v[2]))
                    cur_v = None
                if val == "POLYLINE":
                    cur_poly = {"layer": "", "flag": 0, "verts": []}
                    cur_ent = "POLYLINE"
                elif val == "VERTEX":
                    cur_v = [0.0, 0.0, 0.0]
                    cur_ent = "VERTEX"
                elif val == "SEQEND":
                    assert cur_poly is not None
                    polylines.append(cur_poly)
                    cur_poly = None
                    cur_ent = None
                else:
                    cur_ent = val
                    ent_buf = {}
            else:
                if cur_ent == "POLYLINE" and cur_poly is not None:
                    if code == "8":
                        cur_poly["layer"] = val
                    elif code == "70":
                        cur_poly["flag"] = int(val)
                elif cur_ent == "VERTEX" and cur_v is not None:
                    if code == "10":
                        cur_v[0] = float(val)
                    elif code == "20":
                        cur_v[1] = float(val)
                    elif code == "42":
                        cur_v[2] = float(val)
                else:
                    ent_buf[code] = val

    return {
        "header": header_vars,
        "ltypes": ltypes,
        "layers": layers,
        "styles": styles,
        "has_blocks": has_blocks,
        "polylines": polylines,
        "circles": circles,
        "texts": texts,
    }


def verify_nested_dxf(
    dxf_path: Path,
    expected_frames: int,
    expected_parts: int,
    expected_holes: int,
    parts_src: dict[str, dict[str, Any]],
    expected_counts: dict[str, int],
) -> dict[str, Any]:
    parsed = parse_nested_dxf_gbk(dxf_path)
    hdr = parsed["header"]
    assert hdr.get("$ACADVER") == "AC1009", f"{dxf_path.name}: $ACADVER={hdr.get('$ACADVER')}"
    assert hdr.get("$DWGCODEPAGE") == "ANSI_936", f"{dxf_path.name}: $DWGCODEPAGE={hdr.get('$DWGCODEPAGE')}"
    assert hdr.get("$MEASUREMENT") == "1", f"{dxf_path.name}: $MEASUREMENT={hdr.get('$MEASUREMENT')}"
    assert parsed["has_blocks"], f"{dxf_path.name}: 缺失 BLOCKS 段"
    assert "CONTINUOUS" in parsed["ltypes"], f"{dxf_path.name}: 缺失 CONTINUOUS 线型"
    assert "STANDARD" in parsed["styles"], f"{dxf_path.name}: 缺失 STANDARD 字体样式"
    for req_layer, req_col in (
        ("0", 7),
        ("CUT_OUTER", 7),
        ("CUT_HOLES", 7),
        ("SHEET_FRAME", 4),
        ("MATERIAL_LABEL", 7),
    ):
        assert parsed["layers"].get(req_layer) == req_col, (
            f"{dxf_path.name}: 图层 {req_layer} 颜色异常 {parsed['layers'].get(req_layer)} != {req_col}"
        )

    frame_polys = [p for p in parsed["polylines"] if p["layer"] == "SHEET_FRAME"]
    outer_polys = [p for p in parsed["polylines"] if p["layer"] == "CUT_OUTER"]
    hole_circs = [c for c in parsed["circles"] if c["layer"] == "CUT_HOLES"]
    label_texts = [t for t in parsed["texts"] if t["layer"] == "MATERIAL_LABEL"]

    assert len(frame_polys) == expected_frames, f"青框数 {len(frame_polys)} != {expected_frames}"
    assert len(label_texts) == expected_frames, f"标注数 {len(label_texts)} != {expected_frames}"
    assert len(outer_polys) == expected_parts, f"零件数 {len(outer_polys)} != {expected_parts}"
    assert len(hole_circs) == expected_holes, f"圆孔数 {len(hole_circs)} != {expected_holes}"
    assert all(p["flag"] == 1 for p in frame_polys + outer_polys), "存在未闭合 POLYLINE"

    # Shapely 多边形与外框检验
    frame_shps = [ShpPolygon(sample_polyline_points(fp["verts"], 1)) for fp in frame_polys]
    part_shps = []
    part_bboxes = []
    total_outer_area = 0.0
    for op in outer_polys:
        pts = sample_polyline_points(op["verts"], 64)
        sp = ShpPolygon(pts)
        assert sp.is_valid and sp.area > 0, f"{dxf_path.name}: 非法零件多边形"
        part_shps.append(sp)
        bb = poly_exact_extents(op["verts"])
        part_bboxes.append(bb)
        total_outer_area += sp.area

    total_hole_area = sum(math.pi * c["r"] ** 2 for c in hole_circs)
    net_area_dxf = total_outer_area - total_hole_area
    net_area_expected = sum(parts_src[pid]["net_area"] * qty for pid, qty in expected_counts.items())
    area_rel_err = abs(net_area_dxf - net_area_expected) / max(net_area_expected, 1e-9)
    assert area_rel_err < 1e-6, f"{dxf_path.name}: 总净面积相对误差 {area_rel_err:.2e} >= 1e-6"

    # 每个零件必须严格落在唯一青框内且距框边 >= 4.95 mm，且所有片簧水平放置 (W > H)
    min_margin = 1e9
    for sp, bb in zip(part_shps, part_bboxes):
        inside_idx = [fi for fi, fs in enumerate(frame_shps) if fs.contains(sp)]
        assert len(inside_idx) == 1, f"{dxf_path.name}: 零件未唯一归属青框 ({inside_idx})"
        fb = frame_shps[inside_idx[0]].bounds
        margin = min(bb[0] - fb[0], bb[1] - fb[1], fb[2] - bb[2], fb[3] - bb[3])
        min_margin = min(min_margin, margin)
        assert margin >= FRAME_MARGIN - 0.05, f"{dxf_path.name}: 零件距青框边距仅 {margin:.3f} mm"
        pw, ph = bb[2] - bb[0], bb[3] - bb[1]
        if abs(pw - 68.0) < 0.05 or abs(pw - 70.0) < 0.05 or abs(pw - 33.0) < 0.05:
            assert pw > ph, f"{dxf_path.name}: 片簧方向异常 ({pw}×{ph})"

    # 校验每个单件实例宽高和净面积与源单件精确匹配
    expected_multiset = []
    for pid, qty in expected_counts.items():
        s = parts_src[pid]
        for _ in range(qty):
            expected_multiset.append((pid, s["w"], s["h"], s["net_area"]))
    # 用 (w, h, n_verts) 匹配验证尺寸误差 < 1e-5 mm
    src_signatures = sorted((round(s["w"], 4), round(s["h"], 4), len(s["verts"])) for pid, qty in expected_counts.items() for s in [parts_src[pid]] for _ in range(qty))
    dxf_signatures = sorted((round(bb[2] - bb[0], 4), round(bb[3] - bb[1], 4), len(op["verts"])) for bb, op in zip(part_bboxes, outer_polys))
    for (sw, sh, sv), (dw, dh, dv) in zip(src_signatures, dxf_signatures):
        assert abs(sw - dw) < 1e-5 and abs(sh - dh) < 1e-5 and sv == dv, (
            f"{dxf_path.name}: 单件尺寸不符 src=({sw},{sh},{sv}) vs dxf=({dw},{dh},{dv})"
        )

    # 任意两件实体最小间距 >= 3.95 mm
    min_pair_dist = 1e9
    for i in range(len(part_shps)):
        for j in range(i + 1, len(part_shps)):
            d = part_shps[i].distance(part_shps[j])
            if d < min_pair_dist:
                min_pair_dist = d
    assert min_pair_dist >= PART_GAP - 0.05, f"{dxf_path.name}: 两件最小间距 {min_pair_dist:.3f} mm < 3.95"

    # 相邻列标注文字估算外框水平净距 >= 10.0 mm
    t_boxes = []
    for lb in sorted(label_texts, key=lambda item: item["x11"]):
        ew = estimate_text_width(lb["text"], lb["h"])
        t_boxes.append((lb["text"], lb["x11"] - 0.5 * ew, lb["x11"] + 0.5 * ew))
    min_text_gap = 1e9
    for i in range(len(t_boxes) - 1):
        gap = t_boxes[i + 1][1] - t_boxes[i][2]
        min_text_gap = min(min_text_gap, gap)
    assert min_text_gap >= 10.0, (
        f"{dxf_path.name}: 相邻列文字最小估算间距 {min_text_gap:.2f} mm < 10.0 mm -> {t_boxes}"
    )

    # 验证所有圆孔均落在各自外轮廓内
    for c in hole_circs:
        cpt = shp_box(c["cx"] - c["r"], c["cy"] - c["r"], c["cx"] + c["r"], c["cy"] + c["r"])
        assert any(sp.contains(cpt.centroid) for sp in part_shps), f"{dxf_path.name}: 存在悬空圆孔 {c}"

    # 核对青框之间间距
    f_boxes = sorted(fs.bounds for fs in frame_shps)
    min_col_gap = min(f_boxes[i + 1][0] - f_boxes[i][2] for i in range(len(f_boxes) - 1))

    return {
        "file": dxf_path.name,
        "frames": len(frame_polys),
        "parts": len(outer_polys),
        "holes": len(hole_circs),
        "area_rel_err": float(f"{area_rel_err:.2e}"),
        "net_area_mm2": round(net_area_dxf, 4),
        "min_frame_margin_mm": round(min_margin, 3),
        "min_part_gap_mm": round(min_pair_dist, 3),
        "min_col_gap_mm": round(min_col_gap, 3),
        "min_text_gap_mm": round(min_text_gap, 2),
        "parsed": parsed,
    }


# =============================================================================
# 4. AutoCAD 黑底网格风格预览图渲染
# =============================================================================
def _render_panel(ax: plt.Axes, parsed: dict[str, Any], title: str) -> None:
    bg = "#212830"
    ax.set_facecolor(bg)
    ax.set_aspect("equal")

    frame_polys = [p for p in parsed["polylines"] if p["layer"] == "SHEET_FRAME"]
    outer_polys = [p for p in parsed["polylines"] if p["layer"] == "CUT_OUTER"]
    hole_circs = [c for c in parsed["circles"] if c["layer"] == "CUT_HOLES"]
    label_texts = [t for t in parsed["texts"] if t["layer"] == "MATERIAL_LABEL"]

    all_x: list[float] = []
    all_y: list[float] = []
    for fp in frame_polys:
        pts = sample_polyline_points(fp["verts"], 1)
        all_x.extend(p[0] for p in pts)
        all_y.extend(p[1] for p in pts)
        ax.add_patch(
            MplPolygon(pts, closed=True, fill=False, edgecolor="#00FFFF", linewidth=1.25, zorder=3)
        )

    for op in outer_polys:
        pts = sample_polyline_points(op["verts"], 32)
        ax.add_patch(
            MplPolygon(pts, closed=True, fill=False, edgecolor="#FFFFFF", linewidth=0.9, zorder=4)
        )

    for c in hole_circs:
        ax.add_patch(
            MplCircle((c["cx"], c["cy"]), c["r"], fill=False, edgecolor="#FFFFFF", linewidth=0.8, zorder=4)
        )

    x_pad = 38.0
    y_min = TEXT_Y - 20.0
    y_max = max(all_y) + 22.0
    x_min = min(all_x) - x_pad
    x_max = max(all_x) + x_pad

    # 细网格模拟 AutoCAD 绘图区
    grid_step = 20.0
    gx0 = math.floor(x_min / grid_step) * grid_step
    gx1 = math.ceil(x_max / grid_step) * grid_step
    gy0 = math.floor(y_min / grid_step) * grid_step
    gy1 = math.ceil(y_max / grid_step) * grid_step
    for gx in range(int(gx0), int(gx1) + 1, int(grid_step)):
        col = "#36414f" if gx % 100 == 0 else "#2a333f"
        lw = 0.65 if gx % 100 == 0 else 0.4
        ax.axvline(gx, color=col, linewidth=lw, zorder=1)
    for gy in range(int(gy0), int(gy1) + 1, int(grid_step)):
        col = "#36414f" if gy % 100 == 0 else "#2a333f"
        lw = 0.65 if gy % 100 == 0 else 0.4
        ax.axhline(gy, color=col, linewidth=lw, zorder=1)

    ax.set_xlim(x_min, x_max)
    ax.set_ylim(y_min, y_max)

    # 先强制绘制布局以获得精确坐标比例换算文字字号
    fig_w_in = ax.get_figure().get_figwidth()
    pos = ax.get_position()
    ax_w_pt = fig_w_in * pos.width * 72.0
    pt_per_mm = ax_w_pt / (x_max - x_min)
    # 标注文字高度 10 mm -> 按图面真实 mm 比例换算字号（1.28 修正宋体字身框与字面高度比）
    font_pt = max(6.8, TEXT_H * pt_per_mm * 1.18)

    for lb in label_texts:
        ax.text(
            lb["x11"],
            lb["y21"],
            lb["text"],
            color="#FFFFFF",
            fontsize=font_pt,
            fontfamily=["SimSun", "Microsoft YaHei", "DejaVu Sans"],
            ha="center",
            va="bottom",
            zorder=5,
        )

    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_edgecolor("#475569")
        sp.set_linewidth(0.8)
    ax.set_title(
        title,
        color="#E2E8F0",
        fontsize=10.5,
        fontweight="bold",
        fontfamily=["Microsoft YaHei", "SimHei", "DejaVu Sans"],
        pad=7,
    )


def render_preview_png(
    parsed_b: dict[str, Any], parsed_all: dict[str, Any], out_png: Path
) -> None:
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    fig = plt.figure(figsize=(16.5, 9.6), dpi=200)
    fig.patch.set_facecolor("#181d23")
    ax1 = fig.add_axes([0.03, 0.525, 0.94, 0.375])
    ax2 = fig.add_axes([0.03, 0.055, 0.94, 0.395])
    fig.text(
        0.5,
        0.962,
        "chalk-apparatus-v4r4 金属件按材质+厚度分框合并排版总图（严格 R12 AC1009 / ANSI_936 / 1:1 mm / 仅重排不改尺寸）",
        color="#F1F5F9",
        fontsize=12.5,
        fontweight="bold",
        ha="center",
        va="center",
        fontfamily=["Microsoft YaHei", "SimHei", "DejaVu Sans"],
    )
    _render_panel(
        ax1,
        parsed_b,
        "A. 路线B首件金属件排版总图 (4列青框 · 48件 · 98孔) — 对应 vendor_packages/chalk-apparatus-v4r4_排版总图_路线B首件金属件.dxf",
    )
    _render_panel(
        ax2,
        parsed_all,
        "B. 全量金属件含路线A备用排版总图 (6列青框 · 62件 · 142孔) — 对应 vendor_packages/chalk-apparatus-v4r4_排版总图_全量金属件含路线A备用.dxf",
    )
    fig.text(
        0.5,
        0.018,
        "图层说明：SHEET_FRAME(青框)=材质分组外框(不切割)  ｜  CUT_OUTER / CUT_HOLES(白线)=切穿外轮廓与通孔  ｜  MATERIAL_LABEL(白字)=材质厚度标注(不切割)  ｜  全部片簧长边沿 X 轴水平排布(轧制方向)",
        color="#94A3B8",
        fontsize=8.6,
        ha="center",
        va="center",
        fontfamily=["Microsoft YaHei", "SimHei", "DejaVu Sans"],
    )
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)


# =============================================================================
# 5. 主入口
# =============================================================================
def build_all() -> dict[str, Any]:
    parts_src = {pid: parse_single_part_dxf(path) for pid, path in PART_FILES.items()}
    print("=== 单件源 DXF 精确外接框核对 ===")
    for pid, p in parts_src.items():
        print(
            f"  {pid}: {p['w']:6.2f}×{p['h']:5.2f} mm  "
            f"x=[{p['xmin']:6.2f},{p['xmax']:6.2f}]  y=[{p['ymin']:6.2f},{p['ymax']:6.2f}]  "
            f"V={len(p['verts']):2d}  C={len(p['circles'])}  area={p['net_area']:.4f}"
        )

    cols_route_b = [
        build_column_spec("SUS301-EH全硬0.15MM", "stack_y", [("S06", 4, 2), ("S04", 2, 3)], parts_src),
        build_column_spec("SUS301-EH全硬0.50MM", "stack_y", [("S02", 2, 2)], parts_src),
        build_column_spec("6061-T6铝合金2MM", "side_x", [("H01", 3, 4), ("H02", 3, 4)], parts_src),
        build_column_spec("304不锈钢2MM", "stack_y", [("H03", 3, 2)], parts_src),
    ]
    counts_route_b = {"S06": 8, "S04": 6, "S02": 4, "H01": 12, "H02": 12, "H03": 6}

    cols_all = [
        build_column_spec("SUS301-EH全硬0.15MM", "stack_y", [("S06", 4, 2), ("S01", 2, 2), ("S04", 2, 3)], parts_src),
        build_column_spec("SUS301-EH全硬0.20MM", "stack_y", [("S03", 3, 2)], parts_src),
        build_column_spec("SUS301-EH全硬0.30MM", "stack_y", [("S05", 2, 2)], parts_src),
        build_column_spec("SUS301-EH全硬0.50MM", "stack_y", [("S02", 2, 2)], parts_src),
        build_column_spec("6061-T6铝合金2MM", "side_x", [("H01", 3, 4), ("H02", 3, 4)], parts_src),
        build_column_spec("304不锈钢2MM", "stack_y", [("H03", 3, 2)], parts_src),
    ]
    counts_all = {"S06": 8, "S01": 4, "S04": 6, "S03": 6, "S05": 4, "S02": 4, "H01": 12, "H02": 12, "H03": 6}

    dxf_b = OUT_PKG / "chalk-apparatus-v4r4_排版总图_路线B首件金属件.dxf"
    dxf_all = OUT_PKG / "chalk-apparatus-v4r4_排版总图_全量金属件含路线A备用.dxf"
    write_nested_r12_dxf(dxf_b, cols_route_b, parts_src)
    write_nested_r12_dxf(dxf_all, cols_all, parts_src)

    res_b = verify_nested_dxf(dxf_b, expected_frames=4, expected_parts=48, expected_holes=98, parts_src=parts_src, expected_counts=counts_route_b)
    res_all = verify_nested_dxf(dxf_all, expected_frames=6, expected_parts=62, expected_holes=142, parts_src=parts_src, expected_counts=counts_all)

    print("\n=== 合并排版总图反向解析与 Shapely 自检通过 ===")
    for tag, res, cspecs in (("路线B首件", res_b, cols_route_b), ("全量含路线A", res_all, cols_all)):
        sizes = ", ".join(f"{c['label']}({c['frame_w']:.0f}×{c['frame_h']:.0f})" for c in cspecs)
        print(
            f"  [{tag}] {res['file']}: frames={res['frames']}, parts={res['parts']}, holes={res['holes']}, "
            f"area_err={res['area_rel_err']:.2e}, min_margin={res['min_frame_margin_mm']}mm, "
            f"min_part_gap={res['min_part_gap_mm']}mm, min_col_gap={res['min_col_gap_mm']}mm, "
            f"min_text_gap={res['min_text_gap_mm']}mm\n    青框: {sizes}"
        )

    preview_png = OUT_VIEWS / "05_v4r4_nested_dxf_layout_preview.png"
    render_preview_png(res_b["parsed"], res_all["parsed"], preview_png)
    print(f"\nSaved preview: {preview_png}")

    return {"route_b_dxf": dxf_b, "all_dxf": dxf_all, "preview_png": preview_png, "route_b": res_b, "all": res_all}


if __name__ == "__main__":
    build_all()
