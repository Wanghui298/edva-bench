"""E3b-2：重叠修正的**实测**（不再用公式代）。

两个半径 r 的孔，圆心距 d 从 2r（相切）缩到 0.6r：
  源图 = 两个真圆；输出 = 两个 N 边形
  在同一个裁剪窗口里量 XOR → δ_pair(d)
  再与"两个独立孔之和" 2·δ_single 比，得到实测修正因子 (1−ρ)_measured

用法：python e3b2_overlap.py --out out_check/e3 --json out_check/e3/e3b2.json
"""
import argparse
import json
import math
import os

import numpy as np
from PIL import Image, ImageDraw

SS = 4
INK_TH = 200
PAD_MM = 3.0


def render_pair(r, d, n_sides, ppm, w):
    size_mm = 2 * d + 2 * r + 2 * PAD_MM
    W = int(round(size_mm * ppm * SS))
    img = Image.new("L", (W, W), 255)
    dr = ImageDraw.Draw(img)
    c = size_mm / 2.0
    for (cx, cy) in ((c - d / 2, c), (c + d / 2, c)):
        n = n_sides if n_sides >= 3 else 4000
        pts = [((cx + r * math.cos(2 * math.pi * k / n)) * ppm * SS,
                (cy + r * math.sin(2 * math.pi * k / n)) * ppm * SS) for k in range(n + 1)]
        dr.line(pts, fill=0, width=max(1, int(round(w * ppm * SS))), joint="curve")
    Ws = int(round(size_mm * ppm))
    small = img.resize((Ws, Ws), Image.BOX)
    return np.array(small) < INK_TH


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    r = 5.0
    rows = []
    for w in (0.25, 0.5):
        for N in (20, 37):
            base = render_pair(r, 2 * r + 3, 0, 6, w)
            out = render_pair(r, 2 * r + 3, N, 6, w)
            m = min(base.shape[0], out.shape[0])
            d_single = float((base[:m, :m] ^ out[:m, :m]).sum()) / 2.0 / 36.0   # mm²/孔
            print("w=%.2f N=%2d 单孔基准 δ=%.3f mm²" % (w, N, d_single))
            for ratio in (2.0, 1.6, 1.2, 0.8, 0.6):
                dcen = ratio * r
                b = render_pair(r, dcen, 0, 6, w)
                o = render_pair(r, dcen, N, 6, w)
                m = min(b.shape[0], o.shape[0])
                d_pair = float((b[:m, :m] ^ o[:m, :m]).sum()) / 36.0
                corr = d_pair / (2 * d_single) if d_single else 0
                rows.append(dict(w=w, N=N, d_over_r=round(ratio, 2), d_mm=round(dcen, 2),
                                 delta_pair=round(d_pair, 2),
                                 delta_two_single=round(2 * d_single, 2),
                                 corr_measured=round(corr, 3)))
                print("   d/r=%.1f ｜ δ_pair=%7.2f mm² ｜ 2×单孔=%7.2f ｜ 实测修正系数 %.3f"
                      % (ratio, d_pair, 2 * d_single, corr))
    if a.json:
        json.dump(rows, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
