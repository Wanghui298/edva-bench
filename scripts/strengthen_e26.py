"""E26.py：κ 的条件依赖——2 万组带参数渲染，拟合 κ 与 s/w、r 的关系。

产物：paper_data/E26_kappa_regime.json
"""
import importlib.util
import json
import math
import os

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
N_RUNS = 20000
rng = np.random.default_rng(20261212)
WS = (0.13, 0.25, 0.50)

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
    d_mea = float(np.logical_xor(b[:m, :m], o[:m, :m]).sum()) / (PPM * PPM)
    if d_mea <= 0:
        continue
    rows.append(dict(r=round(r, 2), N=N, w=w, s=round(s, 4),
                     u=round(min(s, w) / w, 4),          # 钳制程度 0–1
                     px=round(min(s, w) * PPM, 3),        # 弦高占几个像素
                     kappa=round(d_mea / d_ana, 4)))

arr = {k: np.array([x[k] for x in rows]) for k in ("u", "px", "kappa", "r")}
print("样本 %d" % len(rows))

# 按 u 分箱看中位 κ
bins = [(0.0, 0.05), (0.05, 0.1), (0.1, 0.2), (0.2, 0.35), (0.35, 0.5), (0.5, 0.7), (0.7, 1.01)]
out = {"n": len(rows), "bins": []}
for lo, hi in bins:
    m = (arr["u"] >= lo) & (arr["u"] < hi)
    if m.sum() < 20:
        continue
    out["bins"].append(dict(u_lo=lo, u_hi=hi, n=int(m.sum()),
                            kappa_median=round(float(np.median(arr["kappa"][m])), 3),
                            px_median=round(float(np.median(arr["px"][m])), 2)))
    print("u∈[%.2f,%.2f) n=%5d 弦高≈%.2f px → κ中位 %.3f" %
          (lo, hi, m.sum(), np.median(arr["px"][m]), np.median(arr["kappa"][m])))

# 线性拟合 κ = a + b·px（只用 px ≤ 1.5 的可测度区）
m = arr["px"] <= 1.5
if m.sum() > 100:
    A = np.vstack([np.ones(m.sum()), arr["px"][m]]).T
    coef, *_ = np.linalg.lstsq(A, arr["kappa"][m], rcond=None)
    pred = A @ coef
    ss = 1 - ((arr["kappa"][m] - pred) ** 2).sum() / ((arr["kappa"][m] - arr["kappa"][m].mean()) ** 2).sum()
    out["fit_px_le_1p5"] = dict(a=round(float(coef[0]), 4), b=round(float(coef[1]), 4),
                                r2=round(float(ss), 4), n=int(m.sum()))
    print("拟合(px≤1.5): κ = %.3f + %.3f·(弦高像素数)，R²=%.3f" % (coef[0], coef[1], ss))

json.dump(out, open(os.path.join(D, "E26_kappa_regime.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("写入 E26_kappa_regime.json")