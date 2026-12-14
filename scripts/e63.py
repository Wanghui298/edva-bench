"""E63.py：② 页面填充率敏感性——把"稀释"从 3 个点变成一条曲线。

同一物理退化（20 个 r=10 mm 的圆 → 36 边形，w=0.25 mm），改变页面总墨长 L，测 ΔIoU。
解析：δ = 20·2πr·2·min(s,w)，ΔIoU(L) = δ/(L·w)
实测：构造 4 个 L 档的页面（加等长短线稀释），渲染测 ΔIoU，与解析对照；
     并求出 ΔIoU 落到 0.5% 阈值时的临界墨长 L*。
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
import ezdxf
import fitz

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)


W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
TMP = os.path.join(W, "out_check", "e63")
os.makedirs(TMP, exist_ok=True)
PY = sys.executable
PPM = 6.0
LW = 0.25
R, NCIRC, NSEG = 10.0, 20, 36
THR = 0.5

s = R * (1 - math.cos(math.pi / NSEG))
delta = NCIRC * 2 * math.pi * R * 2 * min(s, LW)
circ_len = NCIRC * 2 * math.pi * R
L_star = delta / (THR / 100 * LW)
print("弦高 s = %.5f mm ｜ δ = %.1f mm² ｜ 圆墨长 %.1f mm" % (s, delta, circ_len))
print("解析临界墨长 L*（ΔIoU=0.5%%）= %.0f mm" % L_star)


def build(path, L_target, degrade):
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    for i in range(NCIRC):
        cy = 30 * i + 20
        if degrade:
            pts = [(30 + R * math.cos(2 * math.pi * t), cy + R * math.sin(2 * math.pi * t))
                   for t in np.linspace(0, 2 * math.pi, NSEG + 1)]
            msp.add_lwpolyline(pts, dxfattribs={"lineweight": 25})
        else:
            msp.add_circle((30, cy), R, dxfattribs={"lineweight": 25})
    # 用 10 mm 短线补足墨长
    need = max(0.0, L_target - circ_len)
    n_extra = int(need // 10)
    for j in range(n_extra):
        col, row = j % 40, j // 40
        x = 70 + 8 * col
        y = 6 * row + 10
        msp.add_line((x, y), (x + 10, y), dxfattribs={"lineweight": 25})
    msp.add_line((5, 5), (5.01, 5), dxfattribs={"lineweight": 25})
    msp.add_line((5, 30 * (NCIRC - 1) + 35), (5.01, 30 * (NCIRC - 1) + 35), dxfattribs={"lineweight": 25})
    msp.add_line((420, 5), (420.01, 5), dxfattribs={"lineweight": 25})
    doc.saveas(path)
    return circ_len + n_extra * 10.0


def render(dxf):
    pdf = os.path.join(TMP, os.path.basename(dxf).replace(".dxf", ".pdf"))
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


def diou(a, b):
    if a is None or b is None:
        return None
    h = min(a.shape[0], b.shape[0]); w = min(a.shape[1], b.shape[1])
    A, B = a[:h, :w] < 200, b[:h, :w] < 200
    u = (A | B).sum()
    return 100.0 * (1 - (A & B).sum() / u) if u else None


rows = []
print("\nL 目标(mm) ｜ 实际 L ｜ 解析 ΔIoU ｜ 实测 ΔIoU ｜ 实测/解析")
for L_target in (2000, 8000, 30000, L_star, 150000):
    gt = os.path.join(TMP, "p_%d_gt.dxf" % int(L_target))
    dg = os.path.join(TMP, "p_%d_dg.dxf" % int(L_target))
    L_real = build(gt, L_target, False)
    build(dg, L_target, True)
    ana = 100 * delta / (L_real * LW)
    meas = diou(render(gt), render(dg))
    rows.append(dict(L_real=round(L_real, 0), analytic=round(ana, 4),
                     measured=None if meas is None else round(meas, 4),
                     ratio=None if meas is None else round(meas / ana, 3)))
    print("  %8.0f ｜ %8.0f ｜ %8.4f%% ｜ %8s%% ｜ %s"
          % (L_target, L_real, ana, ("%.4f" % meas) if meas is not None else "—",
             rows[-1]["ratio"]))

json.dump(dict(sagitta_mm=round(s, 5), delta_mm2=round(delta, 1), L_star_mm=round(L_star, 0),
               rows=rows), open(os.path.join(D, "E63_fill_curve.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E63_fill_curve.json")