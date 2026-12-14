"""E0b v3：每类图元 5 个实例 —— 给出命中率分布（均值±标准差），而不是 0/1。

fixture v4 布局（300 × 200 mm）：
    5 条 SPLINE、5 个 ELLIPSE、5 个 HATCH、5 个嵌套块、5 段 MTEXT、15 条线（3 档线宽各 5 条）
每类实例的尺寸/位置都不同，避免"只测了一个特例"。

输出：每个实现 × 每类 → 命中率 5 个值的 均值/标准差

用法：python e0b_survey4.py --outdir out_check/e0b4 --ppm 12
"""
import argparse
import json
import math
import os
import subprocess
import sys

import ezdxf
import numpy as np
from PIL import Image

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)


W_MM, H_MM = 300.0, 200.0


def build(path):
    doc = ezdxf.new("R2010", setup=True)
    msp = doc.modelspace()
    # 外框：让所有渲染器都按同一页面范围出图（否则不支持某类实体的渲染器会自己缩页）
    msp.add_lwpolyline([(0, 0), (W_MM, 0), (W_MM, H_MM), (0, H_MM)], close=True,
                       dxfattribs={"lineweight": 9})
    spec = []
    # 5 SPLINE（不同振幅/长度）
    for i in range(5):
        x0 = 10 + i * 55
        pts = [(x0, 20), (x0 + 10 + i * 2, 40 + i * 3), (x0 + 25, 18), (x0 + 40, 45 - i * 2)]
        msp.add_spline(fit_points=pts)
        spec.append(("spline", i, pts))
    # 5 ELLIPSE
    for i in range(5):
        cx, cy = 20 + i * 58, 70
        rx = 8 + i * 2
        msp.add_ellipse(center=(cx, cy), major_axis=(rx, 0), ratio=0.4 + 0.08 * i)
        ell = [(cx + rx * math.cos(t), cy + rx * (0.4 + 0.08 * i) * math.sin(t))
               for t in np.linspace(0, 2 * math.pi, 40, endpoint=False)]
        spec.append(("ellipse", i, ell))
    # 5 HATCH
    for i in range(5):
        x0 = 10 + i * 55
        h = msp.add_hatch(color=7)
        h.paths.add_polyline_path([(x0, 100), (x0 + 30, 100), (x0 + 30 + i, 120), (x0, 120 + i)],
                                  is_closed=True)
        spec.append(("hatch", i, [(x0 + 3 + j * 5, 103 + k * 4) for j in range(5) for k in range(4)]))
    # 5 嵌套块（两层）
    inner = doc.blocks.new("IN")
    inner.add_text("IN", height=5, dxfattribs={"insert": (2, 2)})
    inner.add_line((0, 0), (20, 20))
    for i in range(5):
        name = "OUT%d" % i
        outer = doc.blocks.new(name)
        outer.add_lwpolyline([(0, 0), (25 + i * 2, 0), (25 + i * 2, 15), (0, 15)], close=True)
        outer.add_blockref("IN", (3, 3))
        msp.add_blockref(name, (10 + i * 55, 140))
        bx, by, bw = 10 + i * 55, 140, 25 + i * 2
        pts = ([(x, by) for x in range(bx + 2, bx + bw, 4)] +
               [(x, by + 15) for x in range(bx + 2, bx + bw, 4)] +
               [(bx, y) for y in range(by + 2, by + 14, 3)] +
               [(bx + bw, y) for y in range(by + 2, by + 14, 3)])
        spec.append(("block", i, pts))
    # 5 MTEXT
    for i in range(5):
        x = 10 + i * 55
        msp.add_mtext("MT-%d 样本" % i, dxfattribs={"insert": (x, 175), "char_height": 5 + i,
                                                    "width": 45})
        hgt = 5 + i
        spec.append(("mtext", i, [(x + a, 175 + b) for a in range(1, 44, 3) for b in range(0, hgt + 3, 2)]))
    # 15 条线：3 档 × 5 条
    widths = [13, 25, 50]
    for j, lw in enumerate(widths):
        for i in range(5):
            y = 30 + j * 8 + i * 1.5
            x0 = 160 + i * 25
            msp.add_line((x0, y), (x0 + 20, y), dxfattribs={"lineweight": lw})
            spec.append(("line%d" % lw, i, [(x0 + t, y) for t in range(0, 21, 2)]))
    doc.saveas(path)
    return spec


def ink_of(png):
    a = np.array(Image.open(png).convert("L"))
    ink = (a > 128) if np.median(a) < 128 else (a < 128)
    ys, xs = np.where(ink)
    return ink, xs.min(), xs.max(), ys.min(), ys.max()


def mapper(ink, b, ext):
    x0, x1, y0, y1 = b
    ex0, ex1, ey0, ey1 = ext
    sx = (x1 - x0) / (ex1 - ex0)
    sy = (y1 - y0) / (ey1 - ey0)

    def to_px(mx, my):
        return (x0 + (mx - ex0) * sx, y0 + (ey1 - my) * sy)
    return to_px


def hit(ink, to_px, pts, rad=1.5):
    h = 0
    H, W = ink.shape
    for (mx, my) in pts:
        px, py = to_px(mx, my)
        ix, iy = int(round(px)), int(round(py))
        r = int(math.ceil(rad))
        if 0 <= iy < H and 0 <= ix < W and ink[max(0, iy - r):iy + r + 1, max(0, ix - r):ix + r + 1].any():
            h += 1
    return h / max(len(pts), 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--ppm", type=float, default=12.0)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    fx = os.path.join(a.outdir, "fixture_v4.dxf")
    spec = build(fx)
    from ezdxf import bbox as _bbox
    _b = _bbox.extents(ezdxf.readfile(fx).modelspace())
    EXT = (_b.extmin.x, _b.extmax.x, _b.extmin.y, _b.extmax.y)
    print("内容范围 x %.1f~%.1f ｜ y %.1f~%.1f" % EXT)
    print("fixture v4：%d 个待测实例（6 类 × 5 + 线 3 档 × 5）" % len(spec))

    subprocess.run([sys.executable, _os.path.join(_HERE, "e0_render.py"), "--dxf", fx, "--outdir", a.outdir,
                    "--ppm", str(a.ppm)], check=False)
    subprocess.run([sys.executable, _os.path.join(_HERE, "e0c_custom.py"), "--dxf", fx,
                    "--out", os.path.join(a.outdir, "fixture_custom_%gdpi.png" % (a.ppm * 25.4)),
                    "--ppm", str(a.ppm)], check=False)

    import glob
    res = {}
    for png in sorted(glob.glob(os.path.join(a.outdir, "fixture_*.png"))):
        impl = os.path.basename(png).split("_")[1]
        ink, x0, x1, y0, y1 = ink_of(png)
        to_px = mapper(ink, (x0, x1, y0, y1), EXT)
        per = {}
        for (kind, idx, pts) in spec:
            per.setdefault(kind, []).append(hit(ink, to_px, pts))
        res[impl] = {k: dict(mean=round(float(np.mean(v)), 3),
                             sd=round(float(np.std(v)), 3), n=len(v))
                     for k, v in per.items()}
        print("%-18s " % impl + " ｜ ".join("%s %.2f±%.2f" % (k, np.mean(v), np.std(v))
                                            for k, v in per.items()))
    if a.json:
        json.dump(res, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()


