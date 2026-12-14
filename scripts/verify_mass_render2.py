"""verify_mass_render2.py：用 e3d_measure 的原始渲染函数重跑 414 组实测。"""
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

# 从 e3d_measure 导入 render_shape 与常量
spec = importlib.util.spec_from_file_location("e3dm", os.path.join(os.path.dirname(__file__), _os.path.join(_HERE, "e3d_measure.py")))
e3dm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e3dm)
render_shape = e3dm.render_shape
PPM = 6.0
RS = [3.0, 6.0, 10.0, 20.0, 30.0, 45.0]
NS = list(range(8, 97, 4))
WS = [0.25, 0.50]
L0 = 354231.9

rows = []
t0 = time.time()
for r in RS:
    base = render_shape(r, 0, PPM, 0.25)
    base05 = render_shape(r, 0, PPM, 0.50)
    for N in NS:
        for w in WS:
            s = r * (1 - math.cos(math.pi / N))
            d_ana = 2 * math.pi * r * 2 * min(s, w)
            b = base if w == 0.25 else base05
            o = render_shape(r, N, PPM, w)
            m = min(o.shape[0], b.shape[0])
            xor_px = float((b[:m, :m] ^ o[:m, :m]).sum())
            d_mea = xor_px / (PPM * PPM)
            kappa = d_mea / d_ana if d_ana > 0 else None
            rows.append(dict(r=r, N=N, w=w, s=round(s, 5),
                             delta_analytic=round(d_ana, 3), delta_measured=round(d_mea, 3),
                             kappa=round(kappa, 4) if kappa is not None else None,
                             dIoU_pct=round(100 * d_mea / (L0 * w), 5)))
json.dump(rows, open(os.path.join(DATA_DIR, "E14_mass_measured.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
ks = [x["kappa"] for x in rows if x["kappa"] is not None]
print("完成 %d 组，%.1f s；κ n=%d 中位 %.3f 范围 %.2f–%.2f" %
      (len(rows), time.time() - t0, len(ks), float(np.median(ks)), min(ks), max(ks)))