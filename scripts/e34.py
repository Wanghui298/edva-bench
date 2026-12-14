"""E34.py：第三条渲染路径（PyMuPDF / MuPDF 栅格化）——检验 κ 是否还有第三个值。

三条路径对比：
  A: PIL，4 倍超采样 + BOX 降采样（论文口径）
  B: matplotlib Agg（E30 已测）
  C: PyMuPDF：矢量绘制到页面 → MuPDF 栅格化（6 px/mm）
对同一批 1500 组参数计算 κ，并按弦高像素分箱比较。
"""
import importlib.util
import json
import math
import os

import fitz
import numpy as np

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)


W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
spec = importlib.util.spec_from_file_location("e3dm", os.path.join(W, _os.path.join(_HERE, "e3d_measure.py")))
e3dm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e3dm)
render_shape = e3dm.render_shape

PPM = 6.0
PAD_MM = 3.0
N_RUNS = 1500
rng = np.random.default_rng(20261213)
WS = (0.13, 0.25, 0.50)
MM2PT = 72.0 / 25.4


def render_fitz(r, N, w):
    size_mm = 2 * r + 2 * PAD_MM
    pt = size_mm * MM2PT
    doc = fitz.open()
    pg = doc.new_page(width=pt, height=pt)
    c = fitz.Point(pt / 2, pt / 2)
    sh = pg.new_shape()
    if N >= 3:
        pts = [fitz.Point(c.x + r * MM2PT * math.cos(2 * math.pi * k / N),
                          c.y + r * MM2PT * math.sin(2 * math.pi * k / N)) for k in range(N)]
        sh.draw_polyline(pts + [pts[0]])
    else:
        sh.draw_circle(c, r * MM2PT)
    sh.finish(color=(0, 0, 0), width=max(0.1, w * MM2PT), fill=None, closePath=True)
    sh.commit()
    zoom = PPM * 25.4 / 72.0
    pix = pg.get_pixmap(matrix=fitz.Matrix(zoom, zoom), colorspace=fitz.csGRAY)
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    doc.close()
    return a < 200


rows = []
for i in range(N_RUNS):
    r = float(rng.uniform(3.0, 50.0))
    N = int(rng.integers(8, 97))
    w = WS[i % 3]
    s = r * (1 - math.cos(math.pi / N))
    d_ana = 4 * math.pi * r * min(s, w)
    if d_ana <= 0:
        continue
    b = render_shape(r, 0, PPM, w)
    o = render_shape(r, N, PPM, w)
    m = min(o.shape[0], b.shape[0])
    dA = float(np.logical_xor(b[:m, :m], o[:m, :m]).sum()) / (PPM * PPM)
    C1 = render_fitz(r, 0, w)
    C2 = render_fitz(r, N, w)
    m2 = min(C1.shape[0], C2.shape[0])
    dC = float(np.logical_xor(C1[:m2, :m2], C2[:m2, :m2]).sum()) / (PPM * PPM)
    if dA <= 0 or dC <= 0:
        continue
    rows.append(dict(px=min(s, w) * PPM, kA=dA / d_ana, kC=dC / d_ana))

px = np.array([x["px"] for x in rows])
kA = np.array([x["kA"] for x in rows])
kC = np.array([x["kC"] for x in rows])
print("样本 %d" % len(rows))
out = {"n": len(rows), "bins": []}
for lo, hi in [(0, 0.1), (0.1, 0.2), (0.2, 0.5), (0.5, 0.9), (0.9, 1.2)]:
    m = (px >= lo) & (px < hi)
    if m.sum() < 20:
        continue
    out["bins"].append(dict(lo=lo, hi=hi, n=int(m.sum()),
                            kA=round(float(np.median(kA[m])), 3),
                            kC=round(float(np.median(kC[m])), 3)))
    print("弦高 %.1f–%.1f px（n=%4d）｜A(PIL) %.3f ｜C(MuPDF) %.3f" %
          (lo, hi, m.sum(), np.median(kA[m]), np.median(kC[m])))
out["medianA"] = round(float(np.median(kA)), 4)
out["medianC"] = round(float(np.median(kC)), 4)
out["corr_AC"] = round(float(np.corrcoef(kA, kC)[0, 1]), 4)
print("\nA 中位 %.3f ｜C 中位 %.3f ｜A–C 相关 %.3f" % (np.median(kA), np.median(kC), out["corr_AC"]))

json.dump(out, open(os.path.join(D, "E34_third_renderer.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("写入 E34_third_renderer.json")