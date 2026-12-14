"""E3d：解析 vs 实测 —— 圆被多边形化时，页级 IoU 到底掉多少。

设计（避免整页超大位图）：
  1) 从真实 DXF 取半径 3–50mm 的圆
  2) 每个圆单独开一个裁剪窗口（2r+6mm），分别渲染「真圆」与「N 边形」
     —— 同 ppm、同笔宽、同渲染器、同抗锯齿设置
  3) 在窗口内数 XOR 像素 → 面积（mm²）= xor / ppm²
  4) 汇总 Σδ_measured，与解析式比较：
         δ_analytic = Σ_c 2πr_c · 2·min(r_c(1−cos(π/N)), w)
     再算页级 ΔIoU = Σδ / (L_page · w)

  L_page（全图笔画总长）从 DXF 直接算，保证分母可复算。

用法：
  python e3d_measure.py --dxf out_check/交付_L4/ANON_A_L4.dxf --out out_check/e3 --ppm 6
"""
import argparse
import json
import math
import os

import ezdxf
import numpy as np
from PIL import Image, ImageDraw

SS = 4
INK_TH = 200
PAD_MM = 3.0


def render_shape(r_mm, n_sides, ppm, w_mm):
    size_mm = 2 * r_mm + 2 * PAD_MM
    W = int(round(size_mm * ppm * SS))
    img = Image.new("L", (W, W), 255)
    dr = ImageDraw.Draw(img)
    c = size_mm / 2.0
    n = n_sides if n_sides >= 3 else 4000
    pts = [((c + r_mm * math.cos(2 * math.pi * k / n)) * ppm * SS,
            (c + r_mm * math.sin(2 * math.pi * k / n)) * ppm * SS) for k in range(n + 1)]
    dr.line(pts, fill=0, width=max(1, int(round(w_mm * ppm * SS))), joint="curve")
    Ws = int(round(size_mm * ppm))
    small = img.resize((Ws, Ws), Image.BOX)
    return np.array(small) < INK_TH


def page_length(dxf):
    d = ezdxf.readfile(dxf)
    L = 0.0
    for e in d.modelspace():
        t = e.dxftype()
        try:
            if t == "LINE":
                L += math.dist((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))
            elif t == "CIRCLE":
                L += 2 * math.pi * e.dxf.radius
            elif t == "ARC":
                L += e.dxf.radius * abs(math.radians(e.dxf.end_angle - e.dxf.start_angle))
            elif t == "LWPOLYLINE":
                p = [(float(v[0]), float(v[1])) for v in e.get_points()]
                L += sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))
            elif t == "SPLINE":
                p = [(v.x, v.y) for v in e.flattening(0.2)]
                L += sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))
        except Exception:
            continue
    return L


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dxf", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ppm", type=float, default=6.0)
    ap.add_argument("--rmin", type=float, default=3.0)
    ap.add_argument("--rmax", type=float, default=50.0)
    ap.add_argument("--Ns", default="8,12,20,37,48")
    ap.add_argument("--widths", default="0.25,0.5")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    d = ezdxf.readfile(a.dxf)
    radii = [e.dxf.radius for e in d.modelspace()
             if e.dxftype() == "CIRCLE" and a.rmin <= e.dxf.radius <= a.rmax]
    L_page = page_length(a.dxf)
    print("圆 %d 个（%.1f–%.1f mm）｜L_page = %.0f mm" %
          (len(radii), min(radii), max(radii), L_page))

    Ns = [int(x) for x in a.Ns.split(",")]
    widths = [float(x) for x in a.widths.split(",")]
    rows = []
    for w in widths:
        base = [render_shape(r, 0, a.ppm, w) for r in radii]
        for N in Ns:
            xor_px = 0.0
            for r, b in zip(radii, base):
                o = render_shape(r, N, a.ppm, w)
                if o.shape != b.shape:
                    m = min(o.shape[0], b.shape[0])
                    b2, o2 = b[:m, :m], o[:m, :m]
                else:
                    b2, o2 = b, o
                xor_px += float((b2 ^ o2).sum())
            d_meas = xor_px / (a.ppm ** 2)
            d_ana = sum(2 * math.pi * r * 2 * min(r * (1 - math.cos(math.pi / N)), w) for r in radii)
            dIoU_meas = d_meas / (L_page * w)
            dIoU_ana = d_ana / (L_page * w)
            rows.append(dict(w=w, N=N, delta_measured=round(d_meas, 1),
                             delta_analytic=round(d_ana, 1),
                             ratio=round(d_meas / d_ana, 3) if d_ana else None,
                             dIoU_measured_pct=round(100 * dIoU_meas, 4),
                             dIoU_analytic_pct=round(100 * dIoU_ana, 4)))
            print("  w=%.2f N=%2d ｜ δ_实测 %8.1f mm² ｜ δ_解析 %8.1f mm² ｜ 比值 %.2f ｜ ΔIoU 实测 %.3f%% / 解析 %.3f%%"
                  % (w, N, d_meas, d_ana, d_meas / d_ana if d_ana else 0,
                     100 * dIoU_meas, 100 * dIoU_ana))

    json.dump(dict(dxf=os.path.basename(a.dxf), n_circles=len(radii), ppm=a.ppm,
                   L_page_mm=round(L_page, 1), rows=rows),
              open(os.path.join(a.out, "e3d.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("-> %s" % os.path.join(a.out, "e3d.json"))


if __name__ == "__main__":
    main()
