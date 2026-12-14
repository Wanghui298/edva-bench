"""E51c.py：补 S5（分辨率敏感度）到三实现对照，并汇总成表。

S5：合成页 0 的 gt vs poly36，在 3 / 6 / 12 px/mm 下算 ΔIoU，看各实现的读数随分辨率怎么变。
（S2 不在跨实现表里比：线宽语义各实现不同，本文 S2 只在固定口径内比较，见 4.2/表 13。）
"""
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
spec = importlib.util.spec_from_file_location("e51b", os.path.join(W, _os.path.join(_HERE, "e51b.py")))
m = importlib.util.module_from_spec(spec)
# 只借用函数，不执行主流程
src = open(os.path.join(W, _os.path.join(_HERE, "e51b.py")), encoding="utf-8").read()
head = src.split("# ---------- S1 ----------")[0]
ns = {}
exec(compile(head, "e51b_head", "exec"), ns)
render_gray = ns["render_gray"]
iou = ns["iou"]

gt = os.path.join(D, "e1_pages", "page0_gt.dxf")
poly = os.path.join(D, "e1_pages", "page0_poly36.dxf")

rows = {}
for impl in ("p7", "mpl", "mupdf"):
    rows[impl] = []
    for ppm in (3.0, 6.0, 12.0):
        try:
            g = render_gray(gt, impl, ppm)
            p = render_gray(poly, impl, ppm)
            i_ = iou(g, p)
            val = None if i_ is None else round(100 * (1 - i_), 3)
        except Exception as e:
            val = "ERR:%s" % type(e).__name__
        rows[impl].append(dict(ppm=ppm, dIoU_pct=val))
    vals = [r["dIoU_pct"] for r in rows[impl] if isinstance(r["dIoU_pct"], (int, float))]
    print("%-6s ΔIoU：%s%s" % (impl, [r["dIoU_pct"] for r in rows[impl]],
                               "" if len(vals) < 2 else "  ｜ 波动 %.1f%%" % (100 * (max(vals) - min(vals)) / max(vals))))

json.dump(dict(S5=rows), open(os.path.join(D, "E51b_resolution.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E51b_resolution.json")