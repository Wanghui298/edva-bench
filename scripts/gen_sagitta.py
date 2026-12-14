"""gen_sagitta.py：由 A 图 32 个圆直接算弦高范围，写入 E_sagitta.json。"""
import json
import math
import os

import ezdxf

W = r"os.path.dirname(os.path.abspath(__file__))"
DXF = os.path.join(W, "out_check", "交付_L4", "ANON_A_L4.dxf")
N = 37
d = ezdxf.readfile(DXF)
rs = sorted(e.dxf.radius for e in d.modelspace()
            if e.dxftype() == "CIRCLE" and 3 <= e.dxf.radius <= 50)
s = [r * (1 - math.cos(math.pi / N)) for r in rs]
res = dict(dxf=os.path.basename(DXF), N=N, n_circles=len(rs),
           r_min=round(rs[0], 2), r_max=round(rs[-1], 2),
           sagitta_min_mm=round(min(s), 4), sagitta_max_mm=round(max(s), 4),
           sagitta_at_6ppm_min_px=round(min(s) * 6, 2), sagitta_at_6ppm_max_px=round(max(s) * 6, 2),
           formula="s = r (1 - cos(pi/N))")
json.dump(res, open(os.path.join(W, "paper_data", "E_sagitta.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print(res)
