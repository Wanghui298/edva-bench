"""E43.py：补造 40 页「大页稀疏圆」扩展页——落在像素盲区（ΔIoU < 0.5%）。

设计：5 m × 3.5 m 图幅、300–500 条随机短线（模拟密集线型）、30–60 个圆（r 3–20 mm），
使页墨长度 L 达数百米，ΔIoU 落到 0.1%–0.5% 区间；同时保留对象级退化变体以便对照。
"""
import json
import math
import os
import random

import ezdxf
import numpy as np

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
OUT = os.path.join(D, "e1_pages_blind_scale")
os.makedirs(OUT, exist_ok=True)
rng = random.Random(20261215)
N_PAGES = 40


def make(idx):
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    Wd, Hd = 5000.0, 3500.0
    msp.add_lwpolyline([(0, 0), (Wd, 0), (Wd, Hd), (0, Hd)], close=True)
    n_lines = rng.randint(300, 500)
    for _ in range(n_lines):
        x1, y1 = rng.uniform(0, Wd), rng.uniform(0, Hd)
        ang = rng.uniform(0, math.pi)
        ln = rng.uniform(300, 1200)
        msp.add_line((x1, y1), (x1 + ln * math.cos(ang), y1 + ln * math.sin(ang)))
    n_c = rng.randint(30, 60)
    circles = []
    for _ in range(n_c):
        r = rng.uniform(3, 20)
        cx, cy = rng.uniform(0, Wd), rng.uniform(0, Hd)
        circles.append((cx, cy, r))
        msp.add_circle((cx, cy), r)
    return doc, circles


def poly_variant(doc, circles, path, N=36):
    doc2 = ezdxf.new("R2010")
    msp = doc2.modelspace()
    for e in doc.modelspace():
        t = e.dxftype()
        if t == "CIRCLE":
            c = (e.dxf.center.x, e.dxf.center.y, e.dxf.radius)
            pts = [(c[0] + c[2] * math.cos(2 * math.pi * k / N), c[1] + c[2] * math.sin(2 * math.pi * k / N))
                   for k in range(N)]
            msp.add_lwpolyline(pts, close=True)
        elif t == "LINE":
            msp.add_line((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))
        elif t == "LWPOLYLINE":
            pts = [(q[0], q[1]) for q in e.get_points("xy")]
            msp.add_lwpolyline(pts, close=e.closed)
    doc2.saveas(path)


def L_of(path):
    d = ezdxf.readfile(path)
    L = 0.0
    radii = []
    for e in d.modelspace():
        t = e.dxftype()
        try:
            if t == "LINE":
                L += math.dist((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))
            elif t == "CIRCLE":
                L += 2 * math.pi * e.dxf.radius
                if 3.0 <= e.dxf.radius <= 50.0:
                    radii.append(e.dxf.radius)
            elif t == "LWPOLYLINE":
                p = [(q[0], q[1]) for q in e.get_points("xy")]
                L += sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))
                if e.closed and p:
                    L += math.dist(p[-1], p[0])
        except Exception:
            continue
    return L, radii


rows = []
for i in range(N_PAGES):
    gt = os.path.join(OUT, "b%03d_gt.dxf" % i)
    if not os.path.exists(gt):
        doc, circles = make(i)
        doc.saveas(gt)
        poly_variant(doc, circles, os.path.join(OUT, "b%03d_poly36.dxf" % i))
    L, radii = L_of(gt)
    rec = dict(page=i, L_mm=round(L, 1), n_circles=len(radii))
    for N in (12, 20, 37):
        for w in (0.25, 0.50):
            dlt = sum(2 * math.pi * r * 2 * min(r * (1 - math.cos(math.pi / N)), w) for r in radii)
            rec["dIoU_N%d_w%.2f" % (N, w)] = round(100 * dlt / (L * w), 4)
    rows.append(rec)

print("=== 大页扩展集（%d 页）===" % len(rows))
print("  L 中位 %.0f mm ｜ 每页圆数中位 %d" % (np.median([r["L_mm"] for r in rows]),
                                              np.median([r["n_circles"] for r in rows])))
summary = {}
for N in (12, 20, 37):
    for w in (0.25, 0.50):
        key = "dIoU_N%d_w%.2f" % (N, w)
        v = np.array([r[key] for r in rows])
        summary[key] = dict(median=round(float(np.median(v)), 4),
                            p10=round(float(np.percentile(v, 10)), 4),
                            p90=round(float(np.percentile(v, 90)), 4),
                            below_0_5=round(float((v < 0.5).mean()), 3))
        print("  N=%-2d w=%.2f：中位 %.3f%%（P10 %.3f，P90 %.3f）｜低于 0.5%% 阈值的页 %.0f%%"
              % (N, w, np.median(v), np.percentile(v, 10), np.percentile(v, 90), 100 * (v < 0.5).mean()))

json.dump(dict(pages=len(rows), summary=summary, rows=rows),
          open(os.path.join(D, "E43_blind_scale.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("写入 E43_blind_scale.json")
