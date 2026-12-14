#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""contribute_aggregates.py —— 把一张 DXF 变成本仓库可用、但**不含图纸内容**的聚合统计。

English summary
---------------
Compute *aggregate-only* statistics from one DXF **on your own machine** and emit a small JSON.
Nothing raw leaves your disk: no coordinates, no layer names, no block names, no text, no file path.
Send us the JSON (or open an issue attaching it) and the numbers can be added to κ / N* / threshold
robustness analyses.

We deliberately do **not** accept client or confidential drawings through any channel — see
`CONTRIBUTING.md`. This script exists so that contributions can happen without transferring the drawing.

用法 / Usage
------------
    python scripts/contribute_aggregates.py --dxf my_drawing.dxf --out my_aggregates.json
    python scripts/contribute_aggregates.py --dxf my_drawing.dxf --label ANON_1 --out a1.json

输出字段 / Output fields
------------------------
  entity_counts     各实体类型计数 / counts by entity type
  circles           圆的数量、半径多重集（排序，mm）、半径分档 / circle count, sorted radii, radius bands
  arcs              弧的数量与半径多重集 / arc count and radii
  ink_length_mm     L_ideal（全部实体中心线总长）/ L_eval（仅渲染器支持的实体）
  flags             未计入长度的实体类型（如 HATCH）计数 / classes not counted in length
不包含 / Never included
  坐标、图层名、块名、文字内容、文件路径、时间戳、机器名。
  Coordinates, layer names, block names, text content, file paths, timestamps, host names.
"""
import argparse
import json
import math
import os
import sys

import ezdxf

SCHEMA = "edva-aggregates/1"
BANDS = [(1, 3), (3, 6), (6, 10), (10, 20), (20, 30), (30, 50), (50, 1e9)]
EVAL_CLASSES = {"LINE", "LWPOLYLINE", "POLYLINE", "CIRCLE", "ARC", "TEXT", "MTEXT"}


def walk(entities, depth=0):
    """展开 INSERT，产出可用于量长的实体（含块内变换）。"""
    for e in entities:
        t = e.dxftype()
        if t == "INSERT" and depth < 8:
            try:
                yield from walk(e.virtual_entities(), depth + 1)
            except Exception:
                yield e
        else:
            yield e


def polyline_len(points):
    return sum(math.dist(points[i], points[i + 1]) for i in range(len(points) - 1))


def lwpoly_len(e):
    pts = []
    total = 0.0
    try:
        seq = list(e.get_points("xyb"))
    except Exception:
        return 0.0
    for x, y, bulge in seq:
        if pts:
            p0, p1 = pts[-1], (x, y)
            c = math.dist(p0, p1)
            if bulge:
                theta = 4.0 * math.atan(abs(bulge))
                if theta > 1e-9:
                    r = c / (2.0 * math.sin(theta / 2.0)) if math.sin(theta / 2.0) else 0.0
                    total += r * theta
                else:
                    total += c
            else:
                total += c
        pts.append((x, y))
    return total


def curve_len(e, tol=0.5):
    """SPLINE / ELLIPSE：展平后求折线长。"""
    try:
        pts = [(p.x, p.y) for p in e.flattening(tol)]
        return polyline_len(pts)
    except Exception:
        try:
            pts = [(p.x, p.y) for p in e.construction_tool().approximate(64)]
            return polyline_len(pts)
        except Exception:
            return 0.0


def arc_len(e):
    r = e.dxf.radius
    a0, a1 = e.dxf.start_angle, e.dxf.end_angle
    span = (a1 - a0) % 360.0
    if span == 0:
        span = 360.0
    return r * math.radians(span)


def entity_len(e):
    t = e.dxftype()
    if t == "LINE":
        return math.dist((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)), True
    if t == "LWPOLYLINE":
        return lwpoly_len(e), True
    if t == "POLYLINE":
        try:
            pts = [(v.dxf.location.x, v.dxf.location.y) for v in e.vertices]
            return polyline_len(pts), True
        except Exception:
            return 0.0, True
    if t == "CIRCLE":
        return 2.0 * math.pi * e.dxf.radius, True
    if t == "ARC":
        return arc_len(e), True
    if t in ("SPLINE", "ELLIPSE"):
        return curve_len(e), True
    return 0.0, False


def aggregate(dxf_path, label):
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()

    counts = {}
    radii_c, radii_a = [], []
    L_ideal = 0.0
    L_eval = 0.0
    uncounted = {}

    for e in walk(msp):
        t = e.dxftype()
        counts[t] = counts.get(t, 0) + 1

        if t == "CIRCLE":
            radii_c.append(round(float(e.dxf.radius), 4))
        if t == "ARC":
            radii_a.append(round(float(e.dxf.radius), 4))

        ln, ok = entity_len(e)
        if ok:
            L_ideal += ln
            if t in EVAL_CLASSES:
                L_eval += ln
        else:
            uncounted[t] = uncounted.get(t, 0) + 1

    radii_c.sort()
    radii_a.sort()

    def bands(rs):
        out = {}
        for lo, hi in BANDS:
            key = "%g-%g" % (lo, hi) if hi < 1e8 else "%g+" % lo
            out[key] = sum(1 for r in rs if lo <= r < hi)
        return out

    data = {
        "schema": SCHEMA,
        "label": label,
        "generated_by": "scripts/contribute_aggregates.py",
        "privacy": {
            "contains_coordinates": False,
            "contains_layer_names": False,
            "contains_block_names": False,
            "contains_text": False,
            "contains_file_path": False,
            "contains_timestamp": False,
        },
        "entity_counts": dict(sorted(counts.items())),
        "circles": {"n": len(radii_c), "radii_mm": radii_c, "bands": bands(radii_c)},
        "arcs": {"n": len(radii_a), "radii_mm": radii_a},
        "ink_length_mm": {"L_ideal": round(L_ideal, 3), "L_eval": round(L_eval, 3)},
        "not_counted_in_length": uncounted,
        "notes": [
            "L_ideal 为全部实体中心线总长（SPLINE/ELLIPSE 展平；HATCH 与标注类不计长度）",
            "L_eval 仅计渲染器支持的实体（LINE/LWPOLYLINE/POLYLINE/CIRCLE/ARC/TEXT/MTEXT）",
            "本文件只含聚合量，无法用于还原图形",
        ],
    }
    return data


def main():
    ap = argparse.ArgumentParser(description="把 DXF 变成本地聚合统计（不含图纸内容）")
    ap.add_argument("--dxf", required=True, help="你自己的 DXF 路径（只在本机读取）")
    ap.add_argument("--out", default="aggregates.json", help="输出 JSON 路径")
    ap.add_argument("--label", default="ANON", help="匿名标签，建议 ANON_1、ANON_2…")
    a = ap.parse_args()

    if not os.path.exists(a.dxf):
        print("找不到文件：", a.dxf)
        return 2

    data = aggregate(a.dxf, a.label)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)

    print("=" * 66)
    print("已生成聚合统计：", a.out)
    print("=" * 66)
    print("实体计数     :", data["entity_counts"])
    print("圆/弧        : %d 个圆 ｜ %d 段弧" % (data["circles"]["n"], data["arcs"]["n"]))
    print("页墨长度     : L_ideal = %.3f mm ｜ L_eval = %.3f mm"
          % (data["ink_length_mm"]["L_ideal"], data["ink_length_mm"]["L_eval"]))
    if data["not_counted_in_length"]:
        print("未计入长度   :", data["not_counted_in_length"])
    print()
    print("本文件**不含**：坐标、图层名、块名、文字内容、文件路径、时间戳。")
    print("可直接把这个 JSON 发给我们（Issue 附件或邮件），用于扩充 κ / N* / 阈值稳健性分析。")
    print("请勿发送原始图纸——客户图纸与涉密数据任何渠道都不接收。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
