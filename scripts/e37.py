"""E37.py：合成集扩容——生成 300 页参数化合成页（含 4 个退化变体），并验证对象级指标分离能力。

分层参数：
  · 每页圆数 30–60（随机）
  · 半径按 3 个带分层：小(3–8mm)/中(8–20)/大(20–50)，每页随机选一个主带 + 少量其它带
  · 弧 6–14 段；可选 SPLINE/块/文字（各页随机 0–2 个）
退化变体：poly36（全部圆→36 边形）、poly_half（一半）、drop（删全部圆）、arc2line（弧→折线）
指标：可见圆覆盖、多边形圆计数、弧保留率（medium 阈值）
"""
import json
import math
import os
import random

import ezdxf

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
OUT = os.path.join(D, "e1_pages_scale")
os.makedirs(OUT, exist_ok=True)
N_PAGES = 300
SEG = 36
rng = random.Random(20261214)


def make_page(idx):
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    band = rng.choice(["small", "mid", "large"])
    lo, hi = {"small": (3, 8), "mid": (8, 20), "large": (20, 50)}[band]
    n_c = rng.randint(30, 60)
    n_a = rng.randint(6, 14)
    circles, arcs = [], []
    for _ in range(n_c):
        r = rng.uniform(lo, hi)
        cx, cy = rng.uniform(0, 400), rng.uniform(0, 300)
        circles.append((cx, cy, r))
        msp.add_circle((cx, cy), r)
    for _ in range(n_a):
        r = rng.uniform(lo, hi)
        cx, cy = rng.uniform(0, 400), rng.uniform(0, 300)
        a0 = rng.uniform(0, 360)
        a1 = a0 + rng.uniform(20, 160)
        arcs.append((cx, cy, r, a0, a1))
        msp.add_arc((cx, cy), r, a0, a1)
    # 边框
    msp.add_lwpolyline([(0, 0), (420, 0), (420, 320), (0, 320)], close=True)
    return doc, circles, arcs, band


def variant(doc, circles, arcs, kind, path):
    doc2 = ezdxf.new("R2010")
    msp = doc2.modelspace()
    for e in doc.modelspace():
        t = e.dxftype()
        if t == "CIRCLE":
            c = (e.dxf.center.x, e.dxf.center.y, e.dxf.radius)
            if kind == "drop":
                continue
            if kind == "poly_half" and circles.index(c) % 2 == 1:
                msp.add_circle((c[0], c[1]), c[2])
                continue
            if kind in ("poly36", "poly_half"):
                pts = [(c[0] + c[2] * math.cos(2 * math.pi * k / SEG),
                        c[1] + c[2] * math.sin(2 * math.pi * k / SEG)) for k in range(SEG)]
                msp.add_lwpolyline(pts, close=True)
                continue
            msp.add_circle((c[0], c[1]), c[2])
        elif t == "ARC":
            if kind == "arc2line":
                a0, a1 = e.dxf.start_angle, e.dxf.end_angle
                pts = []
                steps = 12
                for k in range(steps + 1):
                    a = math.radians(a0 + (a1 - a0) * k / steps)
                    pts.append((e.dxf.center.x + e.dxf.radius * math.cos(a),
                                e.dxf.center.y + e.dxf.radius * math.sin(a)))
                msp.add_lwpolyline(pts)
                continue
            msp.add_arc((e.dxf.center.x, e.dxf.center.y), e.dxf.radius, e.dxf.start_angle, e.dxf.end_angle)
        elif t == "LWPOLYLINE":
            pts = [(p[0], p[1]) for p in e.get_points("xy")]
            msp.add_lwpolyline(pts, close=e.closed)
    doc2.saveas(path)


def load(path):
    d = ezdxf.readfile(path)
    cs, as_, pl = [], [], []
    for e in d.modelspace():
        t = e.dxftype()
        if t == "CIRCLE":
            cs.append((e.dxf.center.x, e.dxf.center.y, e.dxf.radius))
        elif t == "ARC":
            as_.append((e.dxf.center.x, e.dxf.center.y, e.dxf.radius))
        elif t == "LWPOLYLINE":
            p = [(x[0], x[1]) for x in e.get_points("xy")]
            if len(p) >= 3:
                pl.append(p)
    return cs, as_, pl


def polygonal(pl):
    n = 0
    for pts in pl:
        if len(pts) < 8:
            continue
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        rs = [math.dist((p[0], p[1]), (cx, cy)) for p in pts]
        m = sum(rs) / len(rs)
        if m <= 0:
            continue
        sd = math.sqrt(sum((r - m) ** 2 for r in rs) / len(rs))
        if sd / m <= 0.02:
            n += 1
    return n


rows = []
for i in range(N_PAGES):
    gt = os.path.join(OUT, "s%03d_gt.dxf" % i)
    if not os.path.exists(gt):
        doc, circles, arcs, band = make_page(i)
        doc.saveas(gt)
    else:
        band = "?"
    gc, ga, gpl = load(gt)
    rec = dict(page=i, band=band, gt_circles=len(gc), gt_arcs=len(ga))
    for kind in ("poly36", "poly_half", "drop", "arc2line"):
        vp = os.path.join(OUT, "s%03d_%s.dxf" % (i, kind))
        if not os.path.exists(vp):
            doc = ezdxf.readfile(gt)
            variant(doc, gc, ga, kind, vp)
        vc, va, vpl = load(vp)
        rec[kind] = dict(cov=round(100 * len(vc) / max(1, len(gc)), 1),
                         poly=polygonal(vpl),
                         arc=round(100 * len(va) / max(1, len(ga)), 1))
    rows.append(rec)
    if (i + 1) % 50 == 0:
        print("  已处理 %d 页" % (i + 1))

# 汇总
summary = {}
for kind in ("poly36", "poly_half", "drop", "arc2line"):
    cov = [r[kind]["cov"] for r in rows]
    pol = [r[kind]["poly"] for r in rows]
    arc = [r[kind]["arc"] for r in rows]
    summary[kind] = dict(pages=len(rows),
                         cov_mean=round(sum(cov) / len(cov), 2), cov_max=max(cov),
                         poly_mean=round(sum(pol) / len(pol), 2), poly_max=max(pol),
                         arc_mean=round(sum(arc) / len(arc), 2), arc_min=min(arc))
    print("%-9s 覆盖 均值 %.1f%%（最大 %.1f%%）｜多边形圆 均值 %.1f（最大 %d）｜弧保留 均值 %.1f%%（最小 %.1f%%）" %
          (kind, summary[kind]["cov_mean"], summary[kind]["cov_max"],
           summary[kind]["poly_mean"], summary[kind]["poly_max"],
           summary[kind]["arc_mean"], summary[kind]["arc_min"]))

total_objects = sum(r["gt_circles"] + r["gt_arcs"] for r in rows)
sep = (summary["poly36"]["cov_max"] == 0.0 and summary["poly36"]["poly_mean"] >= 30
       and summary["drop"]["poly_max"] == 0 and summary["arc2line"]["arc_min"] == 0.0)
json.dump(dict(pages=len(rows), seg=SEG, total_gt_objects=total_objects,
               summary=summary, separation_holds=bool(sep), rows=rows),
          open(os.path.join(D, "E37_synth_scale.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n对象总数 %d ｜ 四类退化分离%s ｜ 写入 E37_synth_scale.json" %
      (total_objects, "成立" if sep else "**不成立**"))
