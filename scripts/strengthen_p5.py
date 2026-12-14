"""strengthen_p5.py：P5 敏感性三维网格 —— ppm × 二值化阈值 × 笔宽。"""
import json
import math
import os

import numpy as np
from PIL import Image, ImageDraw

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")

SS = 4
PAD_MM = 3.0


def render_gray(r_mm, n_sides, ppm, w_mm):
    size_mm = 2 * r_mm + 2 * PAD_MM
    Wpx = int(round(size_mm * ppm * SS))
    img = Image.new("L", (Wpx, Wpx), 255)
    dr = ImageDraw.Draw(img)
    c = size_mm / 2.0
    n = n_sides if n_sides >= 3 else 4000
    pts = [((c + r_mm * math.cos(2 * math.pi * k / n)) * ppm * SS,
            (c + r_mm * math.sin(2 * math.pi * k / n)) * ppm * SS) for k in range(n + 1)]
    dr.line(pts, fill=0, width=max(1, int(round(w_mm * ppm * SS))), joint="curve")
    Ws = max(8, int(round(size_mm * ppm)))
    return np.asarray(img.resize((Ws, Ws), Image.BOX), dtype=np.float32)


R_LIST = [6.0, 20.0, 45.0]
N_LIST = [8, 12, 20, 37]
W_LIST = [0.13, 0.25, 0.50]
PPM_LIST = [3.0, 6.0, 12.0]
THR_LIST = [150, 180, 200, 220]

rows = []
for ppm in PPM_LIST:
    for w in W_LIST:
        for r in R_LIST:
            base = render_gray(r, 0, ppm, w)
            for N in N_LIST:
                poly = render_gray(r, N, ppm, w)
                m = min(base.shape[0], poly.shape[0])
                b, p = base[:m, :m], poly[:m, :m]
                s = r * (1 - math.cos(math.pi / N))
                d_ana = 4 * math.pi * r * min(s, w)
                for thr in THR_LIST:
                    x = float(np.logical_xor(b < thr, p < thr).sum())
                    d_meas = x / (ppm * ppm)
                    rows.append(dict(ppm=ppm, w=w, r=r, N=N, thr=thr,
                                     d_meas=round(d_meas, 3), d_ana=round(d_ana, 3),
                                     ratio=round(d_meas / d_ana, 4) if d_ana else None))
ok = [x for x in rows if x["ratio"]]
print("网格组数 %d（有效 %d）" % (len(rows), len(ok)))

summary = {}
for key, vals in (("by_ppm", PPM_LIST), ("by_thr", THR_LIST), ("by_w", W_LIST), ("by_N", N_LIST)):
    summary[key] = {}
    for v in vals:
        sub = [x["ratio"] for x in ok if x[key.replace("by_", "")] == v]
        if sub:
            summary[key][str(v)] = dict(n=len(sub), median=round(float(np.median(sub)), 4),
                                        p5=round(float(np.percentile(sub, 5)), 4),
                                        p95=round(float(np.percentile(sub, 95)), 4))

allr = np.array([x["ratio"] for x in ok])
summary["overall"] = dict(n=int(allr.size), median=round(float(np.median(allr)), 4),
                          p5=round(float(np.percentile(allr, 5)), 4),
                          p95=round(float(np.percentile(allr, 95)), 4),
                          frac_below_1=round(float((allr < 1).mean()), 4),
                          max=round(float(allr.max()), 4), min=round(float(allr.min()), 4))

# 单调性：同一 (ppm,w,r,thr) 下 ratio 随 N 是否下降
viol = 0
groups = {}
for x in ok:
    groups.setdefault((x["ppm"], x["w"], x["r"], x["thr"]), []).append((x["N"], x["ratio"]))
for k, seq in groups.items():
    seq.sort()
    for (n1, r1), (n2, r2) in zip(seq, seq[1:]):
        if r2 > r1 + 1e-9:
            viol += 1
summary["monotonic_violations"] = viol
summary["n_groups_for_monotonic"] = len(groups)

print("总体: n=%d 中位 %.3f [P5 %.3f, P95 %.3f] ｜ ratio<1 占比 %.1f%%" %
      (allr.size, np.median(allr), np.percentile(allr, 5), np.percentile(allr, 95), 100 * (allr < 1).mean()))
for k in ("by_ppm", "by_thr", "by_w", "by_N"):
    print(k, summary[k])
print("随 N 单调下降的违例数:", viol, "/", len(groups), "组")

json.dump(dict(summary=summary, rows=rows), open(os.path.join(D, "E23_p5_sensitivity.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("写入 E23_p5_sensitivity.json")
