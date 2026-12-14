"""real_drawings_metrics.py：对新增真实图纸算可复算指标。

指标（全部来自 DXF，不依赖任何丢失的源文件）：
    实体数、圆数、弧数、L_ideal、L_eval、L 差比

用法：
    python real_drawings_metrics.py --dxf a.dxf b.dxf --json paper_data/E_real_drawings.json
"""
import argparse
import json
import math
import os

import ezdxf


def metrics(dxf):
    d = ezdxf.readfile(dxf)
    L_all = L_sup = 0.0
    n = circ = arc = spline = ellipse = hatch = insert = 0
    circles = []
    for e in d.modelspace():
        n += 1
        t = e.dxftype()
        L = 0.0
        sup = True
        try:
            if t == "LINE":
                L = math.dist((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))
            elif t == "LWPOLYLINE":
                p = [(float(v[0]), float(v[1])) for v in e.get_points()]
                L = sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))
            elif t == "CIRCLE":
                circ += 1
                L = 2 * math.pi * e.dxf.radius
                if e.dxf.radius >= 1.0:
                    circles.append(round(e.dxf.radius, 3))
            elif t == "ARC":
                arc += 1
                L = e.dxf.radius * abs(math.radians(e.dxf.end_angle - e.dxf.start_angle))
            elif t == "SPLINE":
                spline += 1
                p = [(v.x, v.y) for v in e.flattening(0.2)]
                L = sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))
                sup = False
            elif t == "ELLIPSE":
                ellipse += 1
                p = [(v.x, v.y) for v in e.flattening(0.2)]
                L = sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))
                sup = False
            elif t == "HATCH":
                hatch += 1
                sup = False
            elif t == "INSERT":
                insert += 1
                sup = False
            else:
                continue
        except Exception:
            continue
        L_all += L
        if sup:
            L_sup += L
    return dict(file=os.path.basename(dxf), entities=n, circles=circ, arcs=arc,
                splines=spline, ellipses=ellipse, hatches=hatch, inserts=insert,
                L_ideal_mm=round(L_all, 1), L_eval_mm=round(L_sup, 1),
                L_diff_pct=round(100 * (L_all - L_sup) / L_all, 2) if L_all else None,
                circles_r_ge_1mm=len(circles))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dxf", nargs="+", required=True)
    ap.add_argument("--json", required=True)
    a = ap.parse_args()
    rows = [metrics(p) for p in a.dxf]
    for r in rows:
        print("%-28s 实体 %6d ｜ 圆 %4d ｜ 弧 %4d ｜ SPLINE %4d ｜ ELLIPSE %3d ｜ HATCH %3d ｜ INSERT %3d"
              % (r["file"], r["entities"], r["circles"], r["arcs"], r["splines"],
                 r["ellipses"], r["hatches"], r["inserts"]))
        print("%-28s L_ideal %10.1f ｜ L_eval %10.1f ｜ 差 %.2f%%"
              % ("", r["L_ideal_mm"], r["L_eval_mm"], r["L_diff_pct"] or 0))
    json.dump(rows, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
