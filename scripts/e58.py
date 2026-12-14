"""e58.py：补 w = 0.13 mm 的 κ 记录（此前只在 0.25/0.50 两档有数据）。

做法：e1_pages 的 page0 真值 vs poly36 变体，用两种笔宽渲染，量整页墨量差 → δ_实测；
再用解析式算 δ_解析 = Σ2πr·2·min(s,w)，得 κ = δ_实测/δ_解析。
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
TMP = os.path.join(W, "out_check", "e58")
os.makedirs(TMP, exist_ok=True)
PY = sys.executable
PPM = 6.0


def render(dxf, lw):
    pdf = os.path.join(TMP, "r_%s_%.2f.pdf" % (os.path.basename(dxf).replace(".dxf", ""), lw))
    if os.path.exists(pdf):
        os.remove(pdf)
    r = subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "p7_render_full.py")), "--dxf", dxf, "--out", pdf, "--lw", str(lw)],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if r.returncode != 0 or not os.path.exists(pdf):
        return None
    doc = fitz.open(pdf)
    zoom = PPM * 25.4 / 72.0
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].mean(axis=2)
    doc.close()
    return a


def circles_of(dxf):
    doc = ezdxf.readfile(dxf)
    out = []
    for e in doc.modelspace():
        if e.dxftype() == "CIRCLE":
            out.append(e.dxf.radius)
    return out


gt = os.path.join(D, "e1_pages", "page0_gt.dxf")
var = os.path.join(D, "e1_pages", "page0_poly36.dxf")
radii = circles_of(gt)
s_sum = sum(2 * math.pi * r for r in radii)
print("page0 真值页：圆 %d 个，周长合计 %.1f mm" % (len(radii), s_sum))

rows = []
for lw in (0.13, 0.25, 0.50):
    a, b = render(gt, lw), render(var, lw)
    if a is None or b is None:
        print("w=%.2f 渲染失败" % lw)
        continue
    h = min(a.shape[0], b.shape[0]); wd = min(a.shape[1], b.shape[1])
    A, B = a[:h, :wd] < 200, b[:h, :wd] < 200
    xor = int((A ^ B).sum())
    pix2mm2 = 1.0 / (PPM ** 2)
    d_meas = xor * pix2mm2
    s = min(radii[0] * (1 - math.cos(math.pi / 36)), lw)      # 半径可能不同，按占比修正
    d_ana = sum(2 * math.pi * r * 2 * min(r * (1 - math.cos(math.pi / 36)), lw) for r in radii)
    k = d_meas / d_ana if d_ana else None
    rows.append(dict(w=lw, xor_px=xor, delta_meas_mm2=round(d_meas, 1),
                     delta_analytic_mm2=round(d_ana, 1), kappa=None if k is None else round(k, 3)))
    print("  w=%.2f mm ｜ XOR %7d px = %8.1f mm² ｜ 解析 %8.1f mm² ｜ κ = %.3f"
          % (lw, xor, d_meas, d_ana, k if k else 0))

json.dump(rows, open(os.path.join(D, "E58_kappa_w013.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n写入 E58_kappa_w013.json")