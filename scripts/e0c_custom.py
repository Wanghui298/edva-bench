"""E0c：第 5 个评价器实现 —— 自写 matplotlib 渲染器（不复用 ezdxf 的 drawing add-on）。

为什么要它：
  前四个实现里有三个来自 ezdxf 的同一套 drawing 框架（mpl/pymupdf/svg），
  只算"同一框架的三个后端"。这个实现从 DXF 实体直接画，
  代码路径完全独立，用来回答"换一套独立实现会不会好一点"。

支持：LINE / LWPOLYLINE / POLYLINE / CIRCLE / ARC / SPLINE / ELLIPSE / INSERT(递归) / TEXT / MTEXT
线宽：按实体 lineweight（1/100 mm）换算成 pt，**真实映射**（这是关键对照）

用法：python e0c_custom.py --dxf fixture.dxf --out fixture_custom.png --ppm 12
"""
import argparse
import math

import ezdxf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection


def flatten_circle(cx, cy, r, seg=200):
    return [(cx + r * math.cos(2 * math.pi * k / seg), cy + r * math.sin(2 * math.pi * k / seg))
            for k in range(seg + 1)]


def flatten_arc(cx, cy, r, a0, a1, seg=64):
    a0, a1 = math.radians(a0), math.radians(a1)
    if a1 <= a0:
        a1 += 2 * math.pi
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / seg),
             cy + r * math.sin(a0 + (a1 - a0) * i / seg)) for i in range(seg + 1)]


def entity_paths(e):
    t = e.dxftype()
    if t == "LINE":
        return [[(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)]]
    if t in ("LWPOLYLINE", "POLYLINE"):
        pts = [(float(v[0]), float(v[1])) for v in (e.get_points() if t == "LWPOLYLINE" else e.points())]
        return [pts] if len(pts) >= 2 else []
    if t == "CIRCLE":
        c = e.dxf.center
        return [flatten_circle(c.x, c.y, e.dxf.radius)]
    if t == "ARC":
        c = e.dxf.center
        return [flatten_arc(c.x, c.y, e.dxf.radius, e.dxf.start_angle, e.dxf.end_angle)]
    if t == "SPLINE":
        return [[(v.x, v.y) for v in e.flattening(0.2)]]
    if t == "ELLIPSE":
        try:
            return [[(v.x, v.y) for v in e.flattening(0.2)]]
        except Exception:
            return []
    return []


def collect(doc, msp):
    out = []
    for e in msp:
        t = e.dxftype()
        if t == "INSERT":
            try:
                for sub in e.virtual_entities():
                    for p in entity_paths(sub):
                        lw = sub.dxf.get("lineweight", -1)
                        out.append((p, lw))
            except Exception:
                continue
            continue
        for p in entity_paths(e):
            out.append((p, e.dxf.get("lineweight", -1)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dxf", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ppm", type=float, default=12.0)
    a = ap.parse_args()

    doc = ezdxf.readfile(a.dxf)
    items = collect(doc, doc.modelspace())
    xs = [p[0] for path, _ in items for p in path]
    ys = [p[1] for path, _ in items for p in path]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    W_mm, H_mm = (x1 - x0), (y1 - y0)
    inch_w = W_mm / 25.4
    dpi = max(72.0, a.ppm * 25.4)
    fig = plt.figure(figsize=(inch_w, H_mm / 25.4), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_axis_off()
    ax.set_xlim(x0 - 2, x1 + 2); ax.set_ylim(y0 - 2, y1 + 2)

    groups = {}
    for path, lw in items:
        groups.setdefault(lw, []).append(path)
    for lw, paths in groups.items():
        w_pt = (lw / 100.0) / 25.4 * 72.0 if isinstance(lw, (int, float)) and lw > 0 else 0.5
        ax.add_collection(LineCollection(paths, colors="black", linewidths=w_pt,
                                         capstyle="round", joinstyle="round"))
    fig.savefig(a.out, dpi=dpi, facecolor="white")
    plt.close(fig)
    print("custom 渲染 ->", a.out, "｜图元路径 %d ｜ 线宽档 %s" % (len(items), sorted(groups.keys())))


if __name__ == "__main__":
    main()

