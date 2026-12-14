"""E64.py：同一批渲染换一种指标——"看不见"是不是 ΔIoU 独有？

对每页 × 四个变体，用三条指标同时读数：
  (a) ΔIoU（对称差，本文主指标）
  (b) 平均倒角距离（Chamfer：掩膜间最近邻距离均值，像素）
  (c) 边界 F1（以距离变换 1.5 px 为容差，算精确率/召回率的调和平均）
用途：如果 arc2line 在 (a) 上看不见但在 (b)/(c) 上可见，则"看不见"是**指标依赖性**的，
      不能写成"像素口径普遍看不见"。
"""
import json
import os
import subprocess
import sys

import numpy as np
import fitz
from scipy import ndimage as ndi

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)


W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
TMP = os.path.join(W, "out_check", "e64")
os.makedirs(TMP, exist_ok=True)
PY = sys.executable
PPM, LW = 6.0, 0.25
VARIANTS = ("poly36", "poly_half", "drop", "arc2line")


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


def align(a, b):
    H, Wd = max(a.shape[0], b.shape[0]), max(a.shape[1], b.shape[1])
    def pad(x):
        out = np.full((H, Wd), 255.0)
        out[H - x.shape[0]:H, :x.shape[1]] = x
        return out
    return pad(a) < 200, pad(b) < 200


def metrics(a, b):
    A, B = align(a, b)
    u = (A | B).sum()
    diou = 100.0 * (1 - (A & B).sum() / u) if u else None
    # Chamfer：A 到 B、B 到 A 的最近距离均值（像素）
    dtB = ndi.distance_transform_edt(~B)
    dtA = ndi.distance_transform_edt(~A)
    cham = float((dtB[A].mean() + dtA[B].mean()) / 2) if A.any() and B.any() else None
    # 边界 F1（1.5 px 容差）
    tol = 1.5
    tp = (A & (dtB <= tol)).sum() + (B & (dtA <= tol)).sum()
    prec = (B & (dtA <= tol)).sum() / B.sum() if B.any() else 0
    rec = (A & (dtB <= tol)).sum() / A.sum() if A.any() else 0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return diou, cham, float(f1)


out = {"ppm": PPM, "rows": {}}
print("=== 三条指标同时读数（6 px/mm，w=0.25 mm，墨迹 <200）===")
print("%-10s %10s %12s %10s" % ("变体", "ΔIoU(%)", "Chamfer(px)", "边界F1"))
for var in VARIANTS:
    ds, cs, fs = [], [], []
    for pi in range(5):
        gt = os.path.join(D, "e1_pages", "page%d_gt.dxf" % pi)
        vp = os.path.join(D, "e1_pages", "page%d_%s.dxf" % (pi, var))
        if not os.path.exists(vp):
            continue
        a, b = render(gt), render(vp)
        if a is None or b is None:
            continue
        d, c, f = metrics(a, b)
        if d is not None:
            ds.append(d); cs.append(c); fs.append(f)
    if ds:
        out["rows"][var] = dict(dIoU_median=round(float(np.median(ds)), 4),
                                chamfer_median_px=round(float(np.median(cs)), 4),
                                f1_median=round(float(np.median(fs)), 4),
                                per_page_dIoU=[round(x, 3) for x in ds],
                                per_page_chamfer=[round(x, 3) for x in cs])
        print("%-10s %10.3f %12.3f %10.4f" % (var, np.median(ds), np.median(cs), np.median(fs)))

json.dump(out, open(os.path.join(D, "E64_metric_family.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E64_metric_family.json")