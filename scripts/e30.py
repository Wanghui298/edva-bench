"""E30.py：κ 三段结构是否依赖渲染器——两条渲染路径对比。

路径 A：PIL，4 倍超采样 + BOX 降采样，阈值 <200（与论文一致）
路径 B：matplotlib Agg，同画布尺寸、同线宽（pt 换算），阈值 <200
对同批 2000 组参数分别计算 κ，按弦高像素数分箱比较。
"""
import importlib.util
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Polygon
from PIL import Image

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
N_RUNS = 2000
rng = np.random.default_rng(20261212)
WS = (0.13, 0.25, 0.50)


def render_mpl(r, N, w):
    size_mm = 2 * r + 2 * PAD_MM
    px = max(16, int(round(size_mm * PPM)))
    dpi = PPM * 25.4
    fig = plt.figure(figsize=(px / dpi, px / dpi), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(-size_mm / 2, size_mm / 2)
    ax.set_ylim(-size_mm / 2, size_mm / 2)
    ax.set_axis_off()
    ax.set_facecolor("white")
    lw = max(0.1, w * PPM * 72.0 / dpi)      # mm → pt
    if N >= 3:
        pts = [(r * math.cos(2 * math.pi * k / N), r * math.sin(2 * math.pi * k / N)) for k in range(N)]
        ax.add_patch(Polygon(pts, closed=True, fill=False, ec="black", lw=lw))
    else:
        ax.add_patch(Circle((0, 0), r, fill=False, ec="black", lw=lw))
    fig.canvas.draw()
    buf = np.asarray(fig.canvas.buffer_rgba())[:, :, :3].mean(axis=2)
    plt.close(fig)
    return buf < 200


rows = []
for i in range(N_RUNS):
    r = float(rng.uniform(3.0, 50.0))
    N = int(rng.integers(8, 97))
    w = WS[i % 3]
    s = r * (1 - math.cos(math.pi / N))
    d_ana = 4 * math.pi * r * min(s, w)
    if d_ana <= 0:
        continue
    # 路径 A
    b = render_shape(r, 0, PPM, w)
    o = render_shape(r, N, PPM, w)
    m = min(o.shape[0], b.shape[0])
    dA = float(np.logical_xor(b[:m, :m], o[:m, :m]).sum()) / (PPM * PPM)
    # 路径 B
    B1 = render_mpl(r, 0, w)
    B2 = render_mpl(r, N, w)
    m2 = min(B1.shape[0], B2.shape[0])
    dB = float(np.logical_xor(B1[:m2, :m2], B2[:m2, :m2]).sum()) / (PPM * PPM)
    if dA <= 0 or dB <= 0:
        continue
    rows.append(dict(px=min(s, w) * PPM, kappaA=dA / d_ana, kappaB=dB / d_ana))

px = np.array([x["px"] for x in rows])
kA = np.array([x["kappaA"] for x in rows])
kB = np.array([x["kappaB"] for x in rows])
print("样本 %d" % len(rows))

BINS = [(0, 0.1), (0.1, 0.2), (0.2, 0.5), (0.5, 0.9), (0.9, 1.2)]
out = {"n": len(rows), "bins": []}
for lo, hi in BINS:
    m = (px >= lo) & (px < hi)
    if m.sum() < 30:
        continue
    out["bins"].append(dict(lo=lo, hi=hi, n=int(m.sum()),
                            kA=round(float(np.median(kA[m])), 3),
                            kB=round(float(np.median(kB[m])), 3)))
    print("弦高 %.1f–%.1f px（n=%4d）｜路径A κ中位 %.3f ｜路径B %.3f" %
          (lo, hi, m.sum(), np.median(kA[m]), np.median(kB[m])))

# 两条路径的整体相关
rho = float(np.corrcoef(kA, kB)[0, 1])
print("\n两条路径 κ 的皮尔逊相关 r = %.3f ｜A 中位 %.3f ｜B 中位 %.3f" %
      (rho, np.median(kA), np.median(kB)))
out["corr"] = round(rho, 4)
out["medianA"] = round(float(np.median(kA)), 4)
out["medianB"] = round(float(np.median(kB)), 4)
json.dump(out, open(os.path.join(D, "E30_renderer_robust.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("写入 E30_renderer_robust.json")