"""E6b：与现成开源工具 pdf2dxf-construction 的对比（同一份 PDF）。

对比项（全部从 DXF 统计，不渲染）：
    实体总数、CIRCLE、ARC、DIMENSION、INSERT、LWPOLYLINE、L_page、多边形圆计数

口径声明：
    · 两张图均来自**本机公开练习图库**（非客户数据、非红线目录）
    · pdf2dxf 是纯几何转换器，不做对象化/标注重建——对比只在"几何对象化"这一层有意义

用法：
    python e6b_compare.py --ours <ours_w.dxf> --theirs <pdf2dxf.dxf>
"""
import argparse
import collections
import json
import math
import os

import ezdxf
import numpy as np


def stats(path):
    d = ezdxf.readfile(path)
    msp = d.modelspace()
    c = collections.Counter(e.dxftype() for e in msp)
    L = 0.0
    circles = 0
    poly_like = 0
    for e in msp:
        t = e.dxftype()
        try:
            if t == "LINE":
                L += math.dist((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))
            elif t == "LWPOLYLINE":
                pts = np.array([(float(v[0]), float(v[1])) for v in e.get_points()], float)
                if len(pts) >= 2:
                    L += float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum())
                if e.closed and len(pts) >= 8:
                    ctr = pts.mean(axis=0)
                    rr = np.linalg.norm(pts - ctr, axis=1)
                    if rr.mean() > 0 and rr.std() / rr.mean() < 0.02:
                        poly_like += 1
            elif t == "CIRCLE":
                L += 2 * math.pi * e.dxf.radius
                if e.dxf.radius >= 1.0:
                    circles += 1
            elif t == "ARC":
                L += e.dxf.radius * abs(math.radians(e.dxf.end_angle - e.dxf.start_angle))
            elif t == "SPLINE":
                p = [(v.x, v.y) for v in e.flattening(0.2)]
                L += sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))
        except Exception:
            continue
    return dict(file=os.path.basename(path), entities=sum(c.values()),
                circle=c.get("CIRCLE", 0), arc=c.get("ARC", 0),
                dimension=c.get("DIMENSION", 0), insert=c.get("INSERT", 0),
                lwpolyline=c.get("LWPOLYLINE", 0), text=c.get("TEXT", 0) + c.get("MTEXT", 0),
                circles_r_ge_1mm=circles, polygonal_circles=poly_like,
                L_page_mm=round(L, 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", nargs="+", required=True,
                    help="成对：ours1 theirs1 ours2 theirs2 ...")
    ap.add_argument("--json", required=True)
    a = ap.parse_args()
    rows = []
    it = iter(a.pairs)
    for ours, theirs in zip(it, it):
        o = stats(ours)
        t = stats(theirs)
        rows.append(dict(ours=o, pdf2dxf=t))
        print("%-22s %-28s %-28s" % ("", "ours", "pdf2dxf-construction"))
        for k in ("entities", "circle", "arc", "dimension", "insert", "lwpolyline",
                  "text", "circles_r_ge_1mm", "polygonal_circles", "L_page_mm"):
            print("  %-20s %-28s %-28s" % (k, o[k], t[k]))
        print()
    json.dump(rows, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("->", a.json)


if __name__ == "__main__":
    main()
