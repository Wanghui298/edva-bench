"""E62.py：① ΔIoU 的自助法置信区间；③ ΔIoU 的独立第二实现（互验）。

① 逐页算 ΔIoU（5 页），对中位数做自助法 95% CI；并给「两实现差异」的 CI。
③ 另写一条**不共享代码**的光栅化路径（ezdxf 只做解析，PIL 自己画），比较同一批页面的 ΔIoU。
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
import ezdxf
import fitz
from PIL import Image, ImageDraw

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)


W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
TMP = os.path.join(W, "out_check", "e62")
os.makedirs(TMP, exist_ok=True)
PY = sys.executable
PPM = 6.0
LW = 0.25
VARIANTS = ("poly36", "poly_half", "drop", "arc2line")


# ---------- 主实现：p7_full 渲染 → PyMuPDF 取像素 ----------
def render_main(dxf):
    pdf = os.path.join(TMP, "main_%s.pdf" % os.path.basename(dxf).replace(".dxf", ""))
    if os.path.exists(pdf):
        os.remove(pdf)
    r = subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "p7_render_full.py")), "--dxf", dxf, "--out", pdf, "--lw", str(LW)],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if r.returncode != 0 or not os.path.exists(pdf):
        return None
    doc = fitz.open(pdf)
    zoom = PPM * 25.4 / 72.0
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].mean(axis=2)
    doc.close()
    return a


# ---------- 独立实现：PIL 自己光栅化（只用 ezdxf 解析，不用其绘图后端） ----------
def render_independent(dxf):
    doc = ezdxf.readfile(dxf)
    msp = doc.modelspace()
    prims = []
    xs, ys = [], []

    def add_poly(pts, closed=False):
        if len(pts) >= 2:
            prims.append((pts, closed))
            xs.extend([p[0] for p in pts]); ys.extend([p[1] for p in pts])

    for e in msp:
        t = e.dxftype()
        if t == "LINE":
            add_poly([(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)])
        elif t == "CIRCLE":
            c, r = e.dxf.center, e.dxf.radius
            add_poly([(c.x + r * math.cos(2 * math.pi * i / 256), c.y + r * math.sin(2 * math.pi * i / 256))
                      for i in range(256)], True)
        elif t == "ARC":
            c, r = e.dxf.center, e.dxf.radius
            a0, a1 = math.radians(e.dxf.start_angle), math.radians(e.dxf.end_angle)
            if a1 <= a0:
                a1 += 2 * math.pi
            n = max(8, int(256 * (a1 - a0) / (2 * math.pi)))
            add_poly([(c.x + r * math.cos(a0 + (a1 - a0) * i / n), c.y + r * math.sin(a0 + (a1 - a0) * i / n))
                      for i in range(n + 1)])
        elif t in ("LWPOLYLINE", "POLYLINE"):
            try:
                pts = [(v.x, v.y) for v in e.vertices_in_wcs()]
            except Exception:
                pts = [(p[0], p[1]) for p in e.get_points()]
            add_poly(pts, bool(getattr(e, "closed", False)))
    if not xs:
        return None
    pad = 2.0
    x0, x1, y0, y1 = min(xs) - pad, max(xs) + pad, min(ys) - pad, max(ys) + pad
    Wp, Hp = int(round((x1 - x0) * PPM)), int(round((y1 - y0) * PPM))
    img = Image.new("L", (Wp, Hp), 255)
    dr = ImageDraw.Draw(img)
    wpx = max(1, int(round(LW * PPM)))
    for pts, closed in prims:
        xy = [((x - x0) * PPM, (y1 - y) * PPM) for x, y in pts]
        if closed:
            xy.append(xy[0])
        dr.line(xy, fill=0, width=wpx, joint="curve")
    return np.array(img, dtype=float)


def diou(a, b):
    if a is None or b is None:
        return None
    h = min(a.shape[0], b.shape[0]); w = min(a.shape[1], b.shape[1])
    A, B = a[:h, :w] < 200, b[:h, :w] < 200
    u = (A | B).sum()
    return 100.0 * (1 - (A & B).sum() / u) if u else None


def boot_ci(x, n=4000, seed=7):
    rng = np.random.default_rng(seed)
    x = np.asarray(x, dtype=float)
    meds = np.median(rng.choice(x, size=(n, x.size), replace=True), axis=1)
    return float(np.percentile(meds, 2.5)), float(np.percentile(meds, 97.5))


out = {"ppm": PPM, "per_page": {}, "ci": {}, "independent": {}}
print("=== ① 逐页 ΔIoU 与自助法 CI（5 页，6 px/mm，本文渲染器）===")
for var in VARIANTS:
    vals = []
    for pi in range(5):
        gt = os.path.join(D, "e1_pages", "page%d_gt.dxf" % pi)
        vp = os.path.join(D, "e1_pages", "page%d_%s.dxf" % (pi, var))
        if not os.path.exists(vp):
            continue
        d = diou(render_main(gt), render_main(vp))
        if d is not None:
            vals.append(round(d, 4))
    if not vals:
        continue
    lo, hi = boot_ci(vals)
    out["per_page"][var] = vals
    out["ci"][var] = dict(median=float(np.median(vals)), ci=[round(lo, 4), round(hi, 4)])
    print("  %-9s 逐页 %s ｜ 中位 %.3f%% ｜ 95%% CI [%.3f, %.3f]"
          % (var, vals, np.median(vals), lo, hi))

print("\n=== ③ 独立实现互验（PIL 光栅化 vs 主实现）===")
for var in VARIANTS:
    a_list, b_list = [], []
    for pi in range(5):
        gt = os.path.join(D, "e1_pages", "page%d_gt.dxf" % pi)
        vp = os.path.join(D, "e1_pages", "page%d_%s.dxf" % (pi, var))
        if not os.path.exists(vp):
            continue
        d_main = diou(render_main(gt), render_main(vp))
        d_ind = diou(render_independent(gt), render_independent(vp))
        if d_main is not None and d_ind is not None:
            a_list.append(d_main); b_list.append(d_ind)
    if a_list:
        rel = [abs(x - y) / max(x, 1e-9) * 100 for x, y in zip(a_list, b_list)]
        out["independent"][var] = dict(main_median=round(float(np.median(a_list)), 3),
                                       ind_median=round(float(np.median(b_list)), 3),
                                       rel_diff_pct=[round(r, 1) for r in rel])
        print("  %-9s 主实现 %.3f%% vs 独立 %.3f%% ｜ 逐页相对差 %s%%"
              % (var, np.median(a_list), np.median(b_list), [round(r, 1) for r in rel]))

json.dump(out, open(os.path.join(D, "E62_diou_ci_independent.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E62_diou_ci_independent.json")