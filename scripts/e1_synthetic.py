"""E1：合成真值集 —— 用已知答案验证"对象级指标能分辨退化、像素指标不能"。

构造（全部本机生成，可公开）：
  5 页 × 每页：40 个圆（r 2–20mm）+ 10 段弧 + 5 段文字 + 网格线（固定 L_page）
  GT  = 真值 DXF（CIRCLE/ARC/TEXT）
  退化变体：
     V1 poly36   ：所有圆改成 36 段折线（模拟"忠实但无对象化"）
     V2 poly_half：一半圆改折线
     V3 drop     ：删掉所有圆（模拟"不支持圆"）
     V4 arc2line ：弧全部拆成折线

指标（都基于实体，不看像素）：
  可见圆覆盖 = 与 GT 圆心距 ≤0.5mm 且半径差 ≤2% 的 CIRCLE 数 / GT 圆数
  多边形圆数 = 闭合折线中顶点数 ≥8 且顶点到均值圆心偏差 ≤2% 的个数
  弧保留率   = 匹配上的 ARC 数 / GT 弧数

像素侧对照：ΔIoU 由 E3d 已测（不再重复渲染）。

用法：python e1_synthetic.py --out paper_data --pages 5
"""
import argparse
import json
import math
import os

import ezdxf
import numpy as np


def build_gt(path, page_idx, rng):
    doc = ezdxf.new("R2010", setup=True)
    msp = doc.modelspace()
    W, H = 400.0, 300.0
    for x in range(0, int(W) + 1, 20):
        msp.add_line((x, 0), (x, H), dxfattribs={"lineweight": 13})
    for y in range(0, int(H) + 1, 20):
        msp.add_line((0, y), (W, y), dxfattribs={"lineweight": 13})
    circles = []
    tries = 0
    while len(circles) < 40 and tries < 20000:
        tries += 1
        r = float(rng.uniform(2, 20))
        cx, cy = float(rng.uniform(30, W - 30)), float(rng.uniform(30, H - 30))
        if any((cx - a) ** 2 + (cy - b) ** 2 < (r + rr + 3) ** 2 for a, b, rr in circles):
            continue
        circles.append((cx, cy, r))
        msp.add_circle((cx, cy), r)
    arcs = []
    for _ in range(10):
        r = float(rng.uniform(8, 25))
        cx, cy = float(rng.uniform(60, W - 60)), float(rng.uniform(60, H - 60))
        a0 = float(rng.uniform(0, 300)); a1 = a0 + float(rng.uniform(40, 120))
        arcs.append((cx, cy, r, a0, a1))
        msp.add_arc((cx, cy), r, a0, a1)
    texts = []
    for i in range(5):
        x, y = 20 + i * 70, H - 20
        texts.append((x, y))
        msp.add_text("T%d-%d" % (page_idx, i), height=8, dxfattribs={"insert": (x, y)})
    doc.saveas(path)
    return dict(circles=circles, arcs=arcs, texts=texts, L_page=((W / 20 + 1) * H * 2))


def polygonalize(src, dst, which="all", seg=36):
    d = ezdxf.readfile(src)
    msp = d.modelspace()
    circ = [e for e in msp if e.dxftype() == "CIRCLE"]
    n = 0
    for i, c in enumerate(circ):
        if which == "half" and i % 2:
            continue
        cen, r = c.dxf.center, c.dxf.radius
        pts = [(cen.x + r * math.cos(2 * math.pi * k / seg),
                cen.y + r * math.sin(2 * math.pi * k / seg)) for k in range(seg)]
        msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": c.dxf.layer})
        msp.delete_entity(c)
        n += 1
    d.saveas(dst)
    return n


def drop_circles(src, dst):
    d = ezdxf.readfile(src)
    msp = d.modelspace()
    n = 0
    for c in [e for e in msp if e.dxftype() == "CIRCLE"]:
        msp.delete_entity(c); n += 1
    d.saveas(dst)
    return n


def arcs_to_lines(src, dst, seg=12):
    d = ezdxf.readfile(src)
    msp = d.modelspace()
    n = 0
    for a in [e for e in msp if e.dxftype() == "ARC"]:
        c, r = a.dxf.center, a.dxf.radius
        a0 = math.radians(a.dxf.start_angle); a1 = math.radians(a.dxf.end_angle)
        if a1 <= a0:
            a1 += 2 * math.pi
        pts = [(c.x + r * math.cos(a0 + (a1 - a0) * i / seg),
                c.y + r * math.sin(a0 + (a1 - a0) * i / seg)) for i in range(seg + 1)]
        msp.add_lwpolyline(pts, dxfattribs={"layer": a.dxf.layer})
        msp.delete_entity(a); n += 1
    d.saveas(dst)
    return n


def polygonal_count(path):
    d = ezdxf.readfile(path)
    n = 0
    for e in d.modelspace():
        if e.dxftype() != "LWPOLYLINE":
            continue
        pts = np.array([(float(q[0]), float(q[1])) for q in e.get_points()], float)
        if not e.closed or len(pts) < 8:
            continue
        c = pts.mean(axis=0)
        rr = np.linalg.norm(pts - c, axis=1)
        if rr.mean() > 0 and (rr.std() / rr.mean()) < 0.02:
            n += 1
    return n


def visible_coverage(path, gt_circles):
    d = ezdxf.readfile(path)
    out = [(e.dxf.center.x, e.dxf.center.y, e.dxf.radius)
           for e in d.modelspace() if e.dxftype() == "CIRCLE"]
    hit = 0
    for (cx, cy, r) in gt_circles:
        for (x, y, rr) in out:
            if math.hypot(x - cx, y - cy) <= 0.5 and abs(rr - r) <= max(0.05, 0.02 * r):
                hit += 1
                break
    return hit


def arc_kept(path, gt_arcs):
    d = ezdxf.readfile(path)
    out = [(e.dxf.center.x, e.dxf.center.y, e.dxf.radius)
           for e in d.modelspace() if e.dxftype() == "ARC"]
    hit = 0
    for (cx, cy, r, _a0, _a1) in gt_arcs:
        for (x, y, rr) in out:
            if math.hypot(x - cx, y - cy) <= 0.5 and abs(rr - r) <= max(0.05, 0.02 * r):
                hit += 1
                break
    return hit


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--pages", type=int, default=5)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    os.makedirs(os.path.join(a.out, "e1_pages"), exist_ok=True)
    rng = np.random.default_rng(a.seed)

    rows = []
    for i in range(a.pages):
        base = os.path.join(a.out, "e1_pages", "page%d_gt.dxf" % i)
        gt = build_gt(base, i, rng)
        variants = {}
        p1 = os.path.join(a.out, "e1_pages", "page%d_poly36.dxf" % i)
        variants["poly36"] = dict(path=p1, converted=polygonalize(base, p1, "all"))
        p2 = os.path.join(a.out, "e1_pages", "page%d_poly_half.dxf" % i)
        variants["poly_half"] = dict(path=p2, converted=polygonalize(base, p2, "half"))
        p3 = os.path.join(a.out, "e1_pages", "page%d_drop.dxf" % i)
        variants["drop"] = dict(path=p3, converted=drop_circles(base, p3))
        p4 = os.path.join(a.out, "e1_pages", "page%d_arc2line.dxf" % i)
        variants["arc2line"] = dict(path=p4, converted=arcs_to_lines(base, p4))

        n_gt = len(gt["circles"])
        row = dict(page=i, ground_truth=dict(circles=n_gt, arcs=len(gt["arcs"]),
                                             visible=n_gt, polygonal=0,
                                             arc_kept=len(gt["arcs"])),
                   variants={})
        for k, v in variants.items():
            cov = visible_coverage(v["path"], gt["circles"])
            row["variants"][k] = dict(converted=v["converted"],
                                      visible_circles=cov,
                                      visible_cov_pct=round(100 * cov / n_gt, 1),
                                      polygonal_circles=polygonal_count(v["path"]),
                                      arc_kept=arc_kept(v["path"], gt["arcs"]))
        rows.append(row)
        print("页%d GT 圆%d 弧%d ｜ poly36 覆盖%d/多边形%d ｜ half 覆盖%d ｜ drop 覆盖%d ｜ arc2line 弧%d"
              % (i, n_gt, len(gt["arcs"]),
                 row["variants"]["poly36"]["visible_circles"], row["variants"]["poly36"]["polygonal_circles"],
                 row["variants"]["poly_half"]["visible_circles"],
                 row["variants"]["drop"]["visible_circles"],
                 row["variants"]["arc2line"]["arc_kept"]))

    agg = {}
    for k in ("poly36", "poly_half", "drop", "arc2line"):
        cov = [r["variants"][k]["visible_cov_pct"] for r in rows]
        pol = [r["variants"][k]["polygonal_circles"] for r in rows]
        agg[k] = dict(visible_cov_pct_mean=round(float(np.mean(cov)), 1),
                      polygonal_mean=round(float(np.mean(pol)), 1))
    print("\n汇总（5 页均值）：")
    for k, v in agg.items():
        print("  %-9s 可见圆覆盖 %.1f%% ｜ 多边形圆 %.1f" %
              (k, v["visible_cov_pct_mean"], v["polygonal_mean"]))
    json.dump(dict(pages=rows, aggregate=agg), open(os.path.join(a.out, "E1_synthetic.json"),
                                                    "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
