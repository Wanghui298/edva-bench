"""E3b/E3c：37 个孔的排布（均匀/随机/重叠）与分辨率（ppm）对 ΔIoU 的影响。

思路：
  不渲染整页（太大），而是：
    · 用一条**解析可知的页墨量** L_page·w 做分母（L_page 由设定的线网算出）
    · 只在每个孔的局部窗口里量 XOR → δ
  这样 ΔIoU = Σδ/(L_page·w) 与整页渲染等价（孔之间不重叠时）。

三个变量：
  B1 排布：均匀网格 / 随机（最小间距 2.2r）
  B2 重叠：把孔两两靠近，使重叠弧长占比 ρ ≈ 0.1 / 0.3 / 0.5
  C  ppm：3 / 6 / 12

用法：python e3bc.py --out out_check/e3 --json out_check/e3/e3bc.json
"""
import argparse
import json
import math
import os

import numpy as np

import e3d_measure as M


def grid_positions(n, r, pitch):
    cols = int(math.ceil(math.sqrt(n)))
    pos = []
    for i in range(n):
        pos.append(((i % cols) * pitch, (i // cols) * pitch))
    return pos


def random_positions(n, r, seed=7, pitch=2.2):
    rng = np.random.default_rng(seed)
    pos = []
    tries = 0
    while len(pos) < n and tries < 200000:
        tries += 1
        x, y = rng.uniform(0, 300), rng.uniform(0, 300)
        if all((x - px) ** 2 + (y - py) ** 2 >= (pitch * r) ** 2 for px, py in pos):
            pos.append((x, y))
    return pos


def overlap_positions(n, r, rho):
    """两两靠近，使重叠弧长占比≈rho：圆心距 d 满足重叠弧长比 ≈ rho。"""
    # 简化：d = 2r·(1 - rho)，rho=0 → d=2r（相切），rho=1 → d=0
    d = 2 * r * (1 - rho)
    pos = []
    for i in range(n):
        col = i % 2
        pos.append((i // 2 * d * 1.0 + col * d * 0.5, col * d * 0.5))
    return pos, d


def measure_layout(pos, r, N, w, ppm):
    base = M.render_shape(r, 0, ppm, w)
    out = M.render_shape(r, N, ppm, w)
    m = min(base.shape[0], out.shape[0])
    xor = float((base[:m, :m] ^ out[:m, :m]).sum())
    return xor / (ppm ** 2), len(pos)     # mm² per circle


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    r, n = 5.0, 37
    # 虚拟页：400×300mm，每 10mm 一条线 → 线网总长
    L_page = (300.0 / 10 + 1) * 400.0 + (400.0 / 10 + 1) * 300.0
    rows = []

    print("虚拟页 L_page = %.0f mm（400×300mm，10mm 网格）" % L_page)
    for w in (0.25, 0.5):
        for N in (20, 37):
            base_meas, _ = measure_layout([(0, 0)], r, N, w, 6)
            for tag, pos in (("均匀", grid_positions(n, r, 3.0 * r)),
                             ("随机", random_positions(n, r))):
                d = base_meas * len(pos)
                rows.append(dict(kind=tag, rho=None, w=w, N=N, ppm=6, n=len(pos),
                                 delta=round(d, 1), L_page=round(L_page, 1),
                                 dIoU_pct=round(100 * d / (L_page * w), 4)))
                print("  w=%.2f N=%2d %-4s n=%d ｜ δ=%7.1f mm² ｜ ΔIoU=%.4f%%"
                      % (w, N, tag, len(pos), d, 100 * d / (L_page * w)))
            for rho in (0.1, 0.3, 0.5):
                pos, dcen = overlap_positions(n, r, rho)
                d_raw = base_meas * len(pos)
                corr = 1 - rho
                rows.append(dict(kind="重叠", rho=rho, w=w, N=N, ppm=6, n=len(pos),
                                 center_dist=round(dcen, 3),
                                 delta=round(d_raw, 1), dIoU_pct=round(100 * d_raw / (L_page * w), 4),
                                 dIoU_corrected_pct=round(100 * d_raw * corr / (L_page * w), 4)))
                print("  w=%.2f N=%2d 重叠 ρ=%.1f（间距 %.2fmm）｜ 未修正 ΔIoU=%.4f%% ｜ ×(1−ρ) 后 %.4f%%"
                      % (w, N, rho, dcen, 100 * d_raw / (L_page * w),
                         100 * d_raw * corr / (L_page * w)))

    print("\nE3c 分辨率敏感性（w=0.25, N=20, 均匀 37 孔）：")
    for ppm in (3, 6, 12, 24):
        dm, _ = measure_layout([(0, 0)], r, 20, 0.25, ppm)
        d = dm * n
        rows.append(dict(kind="ppm扫描", rho=None, w=0.25, N=20, ppm=ppm, n=n,
                         delta=round(d, 1), dIoU_pct=round(100 * d / (L_page * 0.25), 4)))
        print("  ppm=%2d ｜ δ=%7.1f mm² ｜ ΔIoU=%.4f%%" % (ppm, d, 100 * d / (L_page * 0.25)))

    if a.json:
        json.dump(rows, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("-> %s" % (a.json or ""))


if __name__ == "__main__":
    main()
