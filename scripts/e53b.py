"""e53b.py：把 p7_full 推到更高分辨率，看 arc2line 的 ΔIoU 是否趋近 0.5%。"""
import importlib.util
import json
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
src = open(os.path.join(W, _os.path.join(_HERE, "e53.py")), encoding="utf-8").read()
head = src.split("results = {}")[0]
ns = {}
exec(compile(head, "e53_head", "exec"), ns)
render, iou = ns["render"], ns["iou"]

rows = []
for ppm in (6.0, 12.0, 24.0, 36.0):
    vals = []
    for pi in range(5):
        gt = os.path.join(D, "e1_pages", "page%d_gt.dxf" % pi)
        vp = os.path.join(D, "e1_pages", "page%d_arc2line.dxf" % pi)
        try:
            i_ = iou(render(gt, "p7_full", ppm), render(vp, "p7_full", ppm))
        except Exception:
            i_ = None
        if i_ is not None:
            vals.append(round(100 * (1 - i_), 3))
    med = float(np.median(vals)) if vals else None
    rows.append(dict(ppm=ppm, per_page=vals, median=med,
                     detected=bool(med is not None and med >= 0.5)))
    print("  %2.0f px/mm：逐页 %s ｜ 中位 %.3f%% ｜ 0.5%% 阈值下 %s"
          % (ppm, vals, med if med else 0, "检出" if (med or 0) >= 0.5 else "未检出"))

json.dump(rows, open(os.path.join(D, "E53b_arc2line_ppm.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("写入 E53b_arc2line_ppm.json")