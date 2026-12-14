"""E33.py：对象级指标阈值网格（5 组）——确认判定次序是否稳定。

对每页的 4 个退化变体，用 5 组阈值计算：
  可见圆覆盖（与 GT 圆心距 ≤c、半径相对差 ≤r 的 CIRCLE 数 / GT 圆数）
  多边形圆数（闭合折线，顶点数 ≥v、顶点半径标准差 ≤s）
  弧保留率（匹配到同圆心同半径 ARC 的比例）
"""
import glob
import json
import math
import os

import ezdxf

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
PAGES = os.path.join(D, "e1_pages")

CONFIGS = {
    "strict":     dict(center=0.20, rrel=0.010, minv=12, stdv=0.010),
    "tight":      dict(center=0.35, rrel=0.015, minv=10, stdv=0.015),
    "medium":     dict(center=0.50, rrel=0.020, minv=8,  stdv=0.020),
    "loose":      dict(center=0.75, rrel=0.030, minv=7,  stdv=0.030),
    "very_loose": dict(center=1.00, rrel=0.040, minv=6,  stdv=0.050),
}
VARIANTS = ("poly36", "poly_half", "drop", "arc2line")


def load(path):
    d = ezdxf.readfile(path)
    circles, arcs, plines = [], [], []
    for e in d.modelspace():
        t = e.dxftype()
        if t == "CIRCLE":
            circles.append((e.dxf.center.x, e.dxf.center.y, e.dxf.radius))
        elif t == "ARC":
            arcs.append((e.dxf.center.x, e.dxf.center.y, e.dxf.radius))
        elif t == "LWPOLYLINE":
            pts = [(p[0], p[1]) for p in e.get_points("xy")]
            if len(pts) >= 3:
                plines.append(pts)
    return circles, arcs, plines


def coverage(gt_circles, out_circles, cfg):
    hit = 0
    for gx, gy, gr in gt_circles:
        for ox, oy, orr in out_circles:
            if math.dist((gx, gy), (ox, oy)) <= cfg["center"] and abs(orr - gr) <= cfg["rrel"] * gr:
                hit += 1
                break
    return hit


def polygonal(plines, cfg):
    n = 0
    for pts in plines:
        if len(pts) < cfg["minv"]:
            continue
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        rs = [math.dist((p[0], p[1]), (cx, cy)) for p in pts]
        m = sum(rs) / len(rs)
        if m <= 0:
            continue
        sd = math.sqrt(sum((r - m) ** 2 for r in rs) / len(rs))
        if sd / m <= cfg["stdv"]:
            n += 1
    return n


def arc_kept(gt_arcs, out_arcs, cfg):
    hit = 0
    for gx, gy, gr in gt_arcs:
        for ox, oy, orr in out_arcs:
            if math.dist((gx, gy), (ox, oy)) <= cfg["center"] and abs(orr - gr) <= cfg["rrel"] * gr:
                hit += 1
                break
    return hit


out = {"configs": CONFIGS, "results": {}}
for name, cfg in CONFIGS.items():
    res = {}
    for var in VARIANTS:
        cov_pct, poly_cnt, arc_pct = [], [], []
        for p in sorted(glob.glob(os.path.join(PAGES, "page*_gt.dxf"))):
            idx = os.path.basename(p).split("_")[0]
            vp = os.path.join(PAGES, "%s_%s.dxf" % (idx, var))
            if not os.path.exists(vp):
                continue
            gc, ga, _ = load(p)
            oc, oa, op = load(vp)
            cov_pct.append(100 * coverage(gc, oc, cfg) / max(1, len(gc)))
            poly_cnt.append(polygonal(op, cfg))
            arc_pct.append(100 * arc_kept(ga, oa, cfg) / max(1, len(ga)))
        if cov_pct:
            res[var] = dict(cov=round(sum(cov_pct) / len(cov_pct), 1),
                            poly=round(sum(poly_cnt) / len(poly_cnt), 1),
                            arc=round(sum(arc_pct) / len(arc_pct), 1))
    out["results"][name] = res

print("阈值组别 | poly36(覆盖/多边形/弧) | poly_half | drop | arc2line")
for name in CONFIGS:
    r = out["results"][name]
    f = lambda v: "%s/%s/%s" % (r[v]["cov"], r[v]["poly"], r[v]["arc"]) if v in r else "—"
    print("  %-10s %-22s %-16s %-14s %s" % (name, f("poly36"), f("poly_half"), f("drop"), f("arc2line")))

# 次序稳定性：poly36 覆盖应恒为 0、多边形数应恒为 40；arc2line 弧保留应恒为 0
stable = all(out["results"][c]["poly36"]["cov"] == 0.0 and out["results"][c]["poly36"]["poly"] == 40.0
             and out["results"][c]["arc2line"]["arc"] == 0.0 for c in CONFIGS if "poly36" in out["results"][c])
out["stable"] = bool(stable)
print("\n判定次序在 5 组阈值下稳定：", stable)

json.dump(out, open(os.path.join(D, "E33_threshold_grid.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("写入 E33_threshold_grid.json")
