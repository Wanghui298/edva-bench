"""E3a（改）：带抗锯齿的单圆 ΔIoU–N 曲线。

上一版用 PIL 硬边线（无抗锯齿）绘制，亚像素位移也被判成整像素翻转，
结果 ΔIoU 虚高、看不出死区。本版改为：
    · 4× 超采样绘制（1 像素 = 4×4 子像素）
    · BOX 下采样 → 灰度
    · 灰度 < 200 判为墨（与常用"渲染回栅格后比对"的取法一致）

其余模型不变：
    ΔIoU = [δ_miss + δ_add·IoU0] / (I_s + b)
    δ_sym = L_px · f(s/w_px)
"""
import argparse
import json
import math
import os

import numpy as np
from PIL import Image, ImageDraw

PAD_MM = 6.0
SS = 4          # 超采样倍数
INK_TH = 200    # 灰度阈值


def render(r_mm, n_sides, ppm, w_mm, size_mm, cx_mm, cy_mm):
    W = int(round(size_mm * ppm * SS))
    big = Image.new("L", (W, W), 255)
    dr = ImageDraw.Draw(big)
    n = n_sides if n_sides >= 3 else 4000
    pts = []
    for k in range(n + 1):
        a = 2 * math.pi * k / n
        pts.append(((cx_mm + r_mm * math.cos(a)) * ppm * SS,
                    (cy_mm + r_mm * math.sin(a)) * ppm * SS))
    dr.line(pts, fill=0, width=max(1, int(round(w_mm * ppm * SS))), joint="curve")
    Ws = int(round(size_mm * ppm))
    small = big.resize((Ws, Ws), Image.BOX)
    return np.array(small) < INK_TH


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--ppm", type=float, default=6.0)
    ap.add_argument("--widths", default="0.25,0.5")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    rows = []
    for r in (5.0, 12.0, 20.0):
        size_mm = 2 * r + 2 * PAD_MM
        cx = cy = size_mm / 2.0
        for w_mm in [float(x) for x in a.widths.split(",")]:
            src = render(r, 0, a.ppm, w_mm, size_mm, cx, cy)
            I_s = int(src.sum())
            for N in (8, 10, 12, 14, 16, 20, 24, 30, 36, 48):
                out = render(r, N, a.ppm, w_mm, size_mm, cx, cy)
                inter = int((src & out).sum()); union = int((src | out).sum())
                xor = int((src ^ out).sum())
                iou = inter / union if union else 1.0
                s_mm = r * (1 - math.cos(math.pi / N))
                s_px = s_mm * a.ppm
                w_px = w_mm * a.ppm
                L_px = 2 * math.pi * r * a.ppm
                rows.append(dict(r=r, N=N, w_mm=w_mm, w_px=round(w_px, 3),
                                 s_mm=round(s_mm, 4), s_px=round(s_px, 3),
                                 x=round(s_px / w_px, 3), xor=xor, I_s=I_s,
                                 iou=round(iou, 4), dIoU=round(1 - iou, 4),
                                 f=round(xor / L_px, 4)))

    print("%4s %3s %5s %6s %6s %6s %8s %8s %7s" %
          ("r", "N", "w_mm", "s_mm", "s_px", "x=s/w", "δ_sym", "ΔIoU", "f"))
    for row in rows:
        print("%4.0f %3d %5.2f %6.3f %6.3f %6.2f %8d %8.4f %7.4f"
              % (row["r"], row["N"], row["w_mm"], row["s_mm"], row["s_px"],
                 row["x"], row["xor"], row["dIoU"], row["f"]))

    print("\n按 x 分档（f 的形状检验）：")
    buckets = [("x<0.3", 0, 0.3), ("0.3–0.6", 0.3, 0.6), ("0.6–1", 0.6, 1.0),
               ("1–2", 1.0, 2.0), ("≥2", 2.0, 1e9)]
    for name, lo, hi in buckets:
        vals = [row["f"] for row in rows if lo <= row["x"] < hi]
        dvals = [row["dIoU"] for row in rows if lo <= row["x"] < hi]
        if vals:
            print("  %-8s n=%2d ｜ f 中位 %.3f ｜ ΔIoU 中位 %.4f" %
                  (name, len(vals), float(np.median(vals)), float(np.median(dvals))))

    if a.json:
        json.dump(rows, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()


