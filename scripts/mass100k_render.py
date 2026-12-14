"""mass100k_render.py：真正的十万级"渲染实测"扫描（不是解析扫描）。

每组 (r, N, w)：渲染真圆与内接 N 边形各一次，数 XOR 像素 → δ_实测，
与解析 δ 比较得 κ。样本按随机抽样（r∈[3,50], N∈[8,96], w∈{0.13,0.25,0.50}）。
"""
import importlib.util
import json
import math
import os
import time

import numpy as np

import pathlib

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)

W = str(pathlib.Path(__file__).resolve().parent)  # 脚本所在目录
DATA_DIR = os.path.join(W, "data") if os.path.isdir(os.path.join(W, "data")) else os.path.join(W, "paper_data")
spec = importlib.util.spec_from_file_location("e3dm", os.path.join(os.path.dirname(__file__), _os.path.join(_HERE, "e3d_measure.py")))
e3dm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e3dm)
render_shape = e3dm.render_shape

PPM = 6.0
N_RUNS = 100_000
rng = np.random.default_rng(20261211)
WS = (0.13, 0.25, 0.50)

kappas = []
ratios_by_w = {w: [] for w in WS}
t0 = time.time()
cache = {}

for i in range(N_RUNS):
    r = float(rng.uniform(3.0, 50.0))
    N = int(rng.integers(8, 97))
    w = WS[i % 3]
    key = (round(r, 3), N, w)
    s = r * (1 - math.cos(math.pi / N))
    d_ana = 2 * math.pi * r * 2 * min(s, w)
    if d_ana <= 0:
        continue
    # 渲染（同一渲染器与论文一致）
    b = render_shape(r, 0, PPM, w)
    o = render_shape(r, N, PPM, w)
    m = min(o.shape[0], b.shape[0])
    xor_px = float((b[:m, :m] ^ o[:m, :m]).sum())
    d_mea = xor_px / (PPM * PPM)
    if d_mea <= 0:
        continue
    k = d_mea / d_ana
    kappas.append(k)
    ratios_by_w[w].append(k)

ks = np.array(kappas)
print("完成 %d 组真实渲染，耗时 %.0f s" % (len(ks), time.time() - t0))
print("κ: 中位 %.3f ｜ P5 %.3f ｜ P95 %.3f ｜ 均值 %.3f ｜ min %.2f max %.2f" %
      (np.median(ks), np.percentile(ks, 5), np.percentile(ks, 95), ks.mean(), ks.min(), ks.max()))
for w in WS:
    a = np.array(ratios_by_w[w])
    if len(a):
        print("  w=%.2f: n=%d 中位 %.3f P5 %.3f P95 %.3f" %
              (w, len(a), np.median(a), np.percentile(a, 5), np.percentile(a, 95)))

summary = dict(n_measured=int(len(ks)),
               kappa_median=float(np.median(ks)),
               kappa_p5=float(np.percentile(ks, 5)),
               kappa_p95=float(np.percentile(ks, 95)),
               kappa_mean=float(ks.mean()),
               kappa_min=float(ks.min()), kappa_max=float(ks.max()),
               by_w={("%.2f" % w): dict(n=len(ratios_by_w[w]),
                                        median=float(np.median(ratios_by_w[w])) if ratios_by_w[w] else None,
                                        p5=float(np.percentile(ratios_by_w[w], 5)) if ratios_by_w[w] else None,
                                        p95=float(np.percentile(ratios_by_w[w], 95)) if ratios_by_w[w] else None)
                     for w in WS})
json.dump(summary, open(os.path.join(DATA_DIR, "E17_mass100k_render.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
np.save(os.path.join(DATA_DIR, "E17_kappas.npy"), ks)
print("写入 E17_mass100k_render.json 与 E17_kappas.npy")