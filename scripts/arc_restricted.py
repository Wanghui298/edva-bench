"""arc_restricted.py：按可测度分层报告弧的比值（s_eff 阈值扫描）。"""
import math
import os
import sys

import ezdxf
import numpy as np

W = r"./\user\Documents\deepseek-harness\default-workspace"
sys.path.insert(0, W)
from e3d_arc import render_arc  # noqa: E402

DXF = os.path.join(W, "out_check", "交付_L4", "ANON_A_L4.dxf")
PPM = 6.0
doc = ezdxf.readfile(DXF)
arcs = []
for e in doc.modelspace():
    if e.dxftype() != "ARC":
        continue
    r = e.dxf.radius
    if not (3.0 <= r <= 50.0):
        continue
    a0, a1 = e.dxf.start_angle % 360, e.dxf.end_angle % 360
    if a1 <= a0:
        a1 += 360
    arcs.append((r, a0, a1))

out = {"n_arcs": len(arcs), "ppm": PPM, "by_threshold": {}}
for W_MM in (0.25, 0.50):
    for N in (12, 20, 37):
        recs = []
        for (r, a0, a1) in arcs:
            b = render_arc(r, a0, a1, PPM, W_MM)
            o = render_arc(r, a0, a1, PPM, W_MM, as_poly=True, n_sides=N)
            m = min(o.shape[0], b.shape[0])
            d_meas = float(np.logical_xor(b[:m, :m], o[:m, :m]).sum()) / (PPM * PPM)
            theta = math.radians(a1 - a0)
            ms = max(1, int(math.ceil(theta / (2 * math.pi / N))))
            s_eff = r * (1 - math.cos(theta / (2 * ms)))
            d_ana = r * theta * 2 * min(s_eff, W_MM)
            recs.append((s_eff, d_meas, d_ana))
        for thr in (0.05, 0.10, 0.15, 0.25, 0.50):
            sel = [x for x in recs if x[0] >= thr and x[0] <= W_MM]
            if not sel:
                continue
            dm = sum(x[1] for x in sel)
            da = sum(x[2] for x in sel)
            key = "w%.2f_N%d_thr%.2f" % (W_MM, N, thr)
            out["by_threshold"][key] = dict(n=len(sel), d_meas=round(dm, 2), d_ana=round(da, 2),
                                            ratio=round(dm / da, 3) if da else None)
            print("%-18s n=%2d δ实测 %7.2f δ解析 %7.2f 比值 %.3f" % (key, len(sel), dm, da, dm / da if da else 0))

import json
json.dump(out, open(os.path.join(W, "paper_data", "E24_arc_restricted.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E24_arc_restricted.json")
