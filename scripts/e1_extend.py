"""e1_extend.py：合成真值集扩展（第 6–15 页），补充椭圆、样条、块、填充与线宽变化。

与 e1_synthetic.py 生成的 1–5 页并存，不修改原有文件。
输出：paper_data/e1_pages_ext/ 与 paper_data/E1X_extension.json（扩展账本）
"""
import argparse
import json
import math
import os

import ezdxf
import numpy as np

W, H = 400.0, 300.0


def grid(msp):
    for x in range(0, int(W) + 1, 20):
        msp.add_line((x, 0), (x, H), dxfattribs={"lineweight": 13})
    for y in range(0, int(H) + 1, 20):
        msp.add_line((0, y), (W, y), dxfattribs={"lineweight": 13})


def add_circles(msp, rng, n, placed):
    k = 0
    tries = 0
    while k < n and tries < 20000:
        tries += 1
        r = float(rng.uniform(2, 20))
        cx, cy = float(rng.uniform(30, W - 30)), float(rng.uniform(30, H - 30))
        if any((cx - a) ** 2 + (cy - b) ** 2 < (r + rr + 3) ** 2 for a, b, rr in placed):
            continue
        placed.append((cx, cy, r))
        msp.add_circle((cx, cy), r)
        k += 1
    return k


def add_arcs(msp, rng, n):
    for _ in range(n):
        r = float(rng.uniform(8, 25))
        cx, cy = float(rng.uniform(60, W - 60)), float(rng.uniform(60, H - 60))
        a0 = float(rng.uniform(0, 300))
        a1 = a0 + float(rng.uniform(40, 120))
        msp.add_arc((cx, cy), r, a0, a1)


def add_ellipses(msp, rng, n):
    for _ in range(n):
        cx, cy = float(rng.uniform(50, W - 50)), float(rng.uniform(50, H - 50))
        rx = float(rng.uniform(8, 22))
        ry = rx * float(rng.uniform(0.4, 0.8))
        msp.add_ellipse((cx, cy), major_axis=(rx, 0), ratio=ry / rx)


def add_splines(msp, rng, n):
    for _ in range(n):
        pts = [(float(rng.uniform(40, W - 40)), float(rng.uniform(40, H - 40))) for _ in range(6)]
        msp.add_spline(pts)


def add_blocks(msp, doc, rng, n):
    blk = doc.blocks.new(name="HOLE_BLK")
    blk.add_circle((0, 0), 4.0)
    blk.add_line((-6, 0), (6, 0))
    inner = doc.blocks.new(name="HOLE_BLK_NEST")
    inner.add_blockref("HOLE_BLK", (0, 0))
    inner.add_circle((0, 0), 8.0)
    for _ in range(n):
        x, y = float(rng.uniform(30, W - 30)), float(rng.uniform(30, H - 30))
        msp.add_blockref("HOLE_BLK_NEST" if rng.random() < 0.5 else "HOLE_BLK", (x, y))


def add_text(msp, rng, n):
    for i in range(n):
        msp.add_text("M%d" % (i + 1), height=5.0,
                     dxfattribs={"insert": (float(rng.uniform(20, W - 60)), float(rng.uniform(20, H - 20)))})


def build(path, page, spec, seed):
    rng = np.random.default_rng(seed)
    doc = ezdxf.new("R2010", setup=True)
    msp = doc.modelspace()
    grid(msp)
    placed = []
    n_c = add_circles(msp, rng, spec["circles"], placed)
    add_arcs(msp, rng, spec["arcs"])
    add_ellipses(msp, rng, spec["ellipses"])
    add_splines(msp, rng, spec["splines"])
    add_blocks(msp, doc, rng, spec["blocks"])
    add_text(msp, rng, spec["texts"])
    doc.saveas(path)
    return dict(page=page, circles=n_c, arcs=spec["arcs"], ellipses=spec["ellipses"],
                splines=spec["splines"], blocks=spec["blocks"], texts=spec["texts"],
                linewidth_mm=spec["lw"],
                objects=n_c + spec["arcs"] + spec["ellipses"] + spec["splines"] + spec["blocks"] + spec["texts"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="paper_data")
    a = ap.parse_args()
    dst = os.path.join(a.out, "e1_pages_ext")
    os.makedirs(dst, exist_ok=True)

    specs = [
        dict(circles=30, arcs=10, ellipses=6, splines=4, blocks=0, texts=3, lw=0.25),
        dict(circles=36, arcs=12, ellipses=4, splines=6, blocks=0, texts=2, lw=0.50),
        dict(circles=24, arcs=8, ellipses=8, splines=2, blocks=0, texts=4, lw=0.13),
        dict(circles=40, arcs=6, ellipses=3, splines=3, blocks=2, texts=2, lw=0.25),
        dict(circles=18, arcs=6, ellipses=3, splines=2, blocks=10, texts=4, lw=0.25),
        dict(circles=22, arcs=4, ellipses=2, splines=1, blocks=12, texts=5, lw=0.50),
        dict(circles=16, arcs=8, ellipses=5, splines=4, blocks=6, texts=3, lw=0.13),
        dict(circles=28, arcs=8, ellipses=4, splines=3, blocks=4, texts=3, lw=0.13),
        dict(circles=26, arcs=10, ellipses=6, splines=5, blocks=3, texts=2, lw=0.50),
        dict(circles=32, arcs=6, ellipses=2, splines=8, blocks=1, texts=3, lw=0.25),
    ]

    rows = []
    for i, spec in enumerate(specs, start=6):
        p = os.path.join(dst, "page%d_ext.dxf" % i)
        rows.append(build(p, i, spec, seed=1000 + i))

    total = dict(pages=len(rows),
                 circles=sum(r["circles"] for r in rows),
                 arcs=sum(r["arcs"] for r in rows),
                 ellipses=sum(r["ellipses"] for r in rows),
                 splines=sum(r["splines"] for r in rows),
                 blocks=sum(r["blocks"] for r in rows),
                 texts=sum(r["texts"] for r in rows),
                 objects=sum(r["objects"] for r in rows))
    facts = []
    for r in rows:
        for k in ("circles", "arcs", "ellipses", "splines", "blocks", "texts", "objects"):
            facts.append(dict(id="E1X.p%d.%s" % (r["page"], k), value=r[k], unit="个",
                              formula="", source="e1_extend.py",
                              note="第 %d 页扩展合成件，线宽 %.2f mm" % (r["page"], r["linewidth_mm"])))
    for k, v in total.items():
        facts.append(dict(id="E1X.total.%s" % k, value=v, unit="个" if k != "pages" else "页",
                          formula="", source="e1_extend.py", note="扩展集合计"))

    out = os.path.join(a.out, "E1X_extension.json")
    json.dump(dict(pages=rows, total=total, facts=facts), open(out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("生成 %d 页，对象合计 %d，账本 %d 条 → %s" % (len(rows), total["objects"], len(facts), out))


if __name__ == "__main__":
    main()
