"""e3d_arc.py：把实测从 CIRCLE 扩展到 ARC（回应「只测了圆，弧呢」）。

对每段弧（半径 r、圆心角 θ）：
  解析 δ_arc = r·θ · 2·min(s(r,N), w)     （弧长 × 两倍弦高带，与圆同一条弦高关系）
  实测：把弧渲染成像素，再把同一段弧用「整圆 N 分」的多段折线渲染，数异或像素
"""
import argparse
import json
import math
import os

import ezdxf
import numpy as np
from PIL import Image, ImageDraw

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)


SS = 4
PAD_MM = 3.0


def render_arc(r, a0, a1, ppm, w, as_poly=False, n_sides=0):
    size_mm = 2 * r + 2 * PAD_MM
    Wpx = int(round(size_mm * ppm * SS))
    img = Image.new("L", (Wpx, Wpx), 255)
    dr = ImageDraw.Draw(img)
    c = size_mm / 2.0
    lw = max(1, int(round(w * ppm * SS)))
    if not as_poly:
        # 基准也走折线管线（0.02° 细密折线），避免 PIL arc 与 line 的栅格化差异混入
        theta = math.radians(a1 - a0)
        steps = max(64, int(theta / math.radians(0.02)))
        angs = [math.radians(a0) + theta * i / steps for i in range(steps + 1)]
        pts = [((c + r * math.cos(t)) * ppm * SS, (c + r * math.sin(t)) * ppm * SS) for t in angs]
        dr.line(pts, fill=0, width=lw, joint="curve")
    else:
        # 弧按「整圆 n_sides 等分」对应的弦数细分，端点精确保留（不吸附到整圆格点）
        theta = math.radians(a1 - a0)
        m = max(1, int(math.ceil(theta / (2 * math.pi / n_sides))))
        angs = [math.radians(a0) + theta * i / m for i in range(m + 1)]
        pts = [((c + r * math.cos(t)) * ppm * SS, (c + r * math.sin(t)) * ppm * SS) for t in angs]
        if len(pts) >= 2:
            dr.line(pts, fill=0, width=lw, joint="curve")
    Ws = max(8, int(round(size_mm * ppm)))
    small = img.resize((Ws, Ws), Image.BOX)
    return np.asarray(small) < 200


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dxf", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ppm", type=float, default=6.0)
    ap.add_argument("--Ns", default="20,37")
    ap.add_argument("--widths", default="0.25,0.5")
    ap.add_argument("--rmin", type=float, default=3.0)
    ap.add_argument("--rmax", type=float, default=50.0)
    a = ap.parse_args()

    doc = ezdxf.readfile(a.dxf)
    arcs = []
    for e in doc.modelspace():
        if e.dxftype() != "ARC":
            continue
        r = e.dxf.radius
        if not (a.rmin <= r <= a.rmax):
            continue
        a0, a1 = e.dxf.start_angle % 360, e.dxf.end_angle % 360
        if a1 <= a0:
            a1 += 360
        arcs.append((r, a0, a1))
    # 页面墨长（用 e3d_measure 同款算法）
    import importlib.util
    spec = importlib.util.spec_from_file_location("e3dm", os.path.join(os.path.dirname(os.path.abspath(__file__)), _os.path.join(_HERE, "e3d_measure.py")))
    e3dm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(e3dm)
    L_page = e3dm.page_length(a.dxf)
    print("弧 %d 段（r %.1f–%.1f mm）｜L_page = %.0f mm" % (len(arcs), min(r for r, _, _ in arcs),
                                                          max(r for r, _, _ in arcs), L_page))

    Ns = [int(x) for x in a.Ns.split(",")]
    widths = [float(x) for x in a.widths.split(",")]
    rows = []
    for w in widths:
        base = [render_arc(r, a0, a1, a.ppm, w) for r, a0, a1 in arcs]
        for N in Ns:
            xor = 0.0
            xor_un = 0.0
            for (r, a0, a1), b in zip(arcs, base):
                o = render_arc(r, a0, a1, a.ppm, w, as_poly=True, n_sides=N)
                m = min(o.shape[0], b.shape[0])
                x = float(np.logical_xor(b[:m, :m], o[:m, :m]).sum())
                xor += x
                theta_ = math.radians(a1 - a0)
                mseg = max(1, int(math.ceil(theta_ / (2 * math.pi / N))))
                s_eff = r * (1 - math.cos(theta_ / (2 * mseg)))
                if s_eff <= w and s_eff >= 0.02:
                    xor_un += x
            d_meas = xor / (a.ppm ** 2)
            d_ana = 0.0
            d_ana_un = 0.0
            n_un = 0
            for r, a0, a1 in arcs:
                theta = math.radians(a1 - a0)
                m = max(1, int(math.ceil(theta / (2 * math.pi / N))))
                s_eff = r * (1 - math.cos(theta / (2 * m)))
                d_ana += r * theta * 2 * min(s_eff, w)
                if s_eff <= w and s_eff >= 0.02:
                    d_ana_un += r * theta * 2 * s_eff
                    n_un += 1
            d_meas_un = xor_un / (a.ppm ** 2)
            rows.append(dict(w=w, N=N, delta_measured=round(d_meas, 1), delta_analytic=round(d_ana, 1),
                             ratio=round(d_meas / d_ana, 3) if d_ana else None,
                             n_unclamped=n_un, delta_measured_unclamped=round(d_meas_un, 1),
                             delta_analytic_unclamped=round(d_ana_un, 1),
                             ratio_unclamped=round(d_meas_un / d_ana_un, 3) if d_ana_un > 0 else None,
                             dIoU_measured_pct=round(100 * d_meas / (L_page * w), 4),
                             dIoU_analytic_pct=round(100 * d_ana / (L_page * w), 4),
                             dIoU_ideal_pct=round(100 * d_meas / (e3dm_page_ideal(a.dxf) * w), 4)))
            print("  w=%.2f N=%2d ｜ δ实测 %8.1f ｜ δ解析 %8.1f ｜ 比值 %.2f" %
                  (w, N, d_meas, d_ana, d_meas / d_ana if d_ana else 0))
    os.makedirs(a.out, exist_ok=True)
    json.dump(dict(dxf=os.path.basename(a.dxf), n_arcs=len(arcs), ppm=a.ppm, L_page_mm=round(L_page, 1),
                   rows=rows), open(os.path.join(a.out, "e3d_arc.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("写入", os.path.join(a.out, "e3d_arc.json"))


def e3dm_page_ideal(dxf):
    import ezdxf as ez
    d = ez.readfile(dxf)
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
                pts = [(p[0], p[1]) for p in e.get_points("xy")]
                L += sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
        except Exception:
            continue
    return L


if __name__ == "__main__":
    main()