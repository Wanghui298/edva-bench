"""verify_math3.py：按 e3d_measure 的取圆口径（半径 3–50 mm）重算 δ_analytic。"""
import json
import math
import os

import ezdxf

W = r"./\user\Documents\deepseek-harness\default-workspace"
facts = json.load(open(os.path.join(W, "paper_data", "paper_facts.json"), encoding="utf-8"))["facts"]
idx = {f["id"]: f["value"] for f in facts}

dxf_path = os.path.join(W, "out_check", "交付_L4", "ANON_A_L4.dxf")
ms = ezdxf.readfile(dxf_path).modelspace()
all_c = sorted(e.dxf.radius for e in ms if e.dxftype() == "CIRCLE")
sel = [r for r in all_c if 3.0 <= r <= 50.0]
print("全部圆 %d 个（半径 %.1f–%.1f）；3–50 mm 口径选入 %d 个（%.1f–%.1f）" %
      (len(all_c), min(all_c), max(all_c), len(sel), min(sel), max(sel)))

ok = True
for w in ("0.25", "0.5"):
    for N in (8, 12, 20, 37, 48):
        delta = sum(2 * math.pi * r * 2 * min(r * (1 - math.cos(math.pi / N)), float(w)) for r in sel)
        key = "E3d.w%s.N%s.delta_analytic" % (w, N)
        paper = idx.get(key)
        if paper is None:
            print("   账本缺 %s" % key)
            continue
        rel = abs(delta - paper) / paper
        if rel > 0.01:
            ok = False
        print("   w=%s N=%2d  重算 %8.1f  账本 %8.1f  相对差 %.2e  %s" %
              (w, N, delta, paper, rel, "OK" if rel < 0.01 else "FAIL"))
print("结论:", "全部一致" if ok else "存在不一致")
