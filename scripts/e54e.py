"""E54e.py：稀释实验（用真实页墨量）——证明"看不见"由页墨量决定，与"谁不画什么"无关。

ΔIoU = δ/(L·w)，δ = 2πr·2·min(s,w) 与页墨量 L 无关；L 越大，读数越小。
退化取 n 边形（n = 8 / 36 / 48），圆 r=10 mm、w=0.25 mm、20 个圆。
三种页墨量：
  孤立页      L = 20·2πr                     （只有这些圆）
  合成真值页  L = 15 457 mm（e1_pages 实测量级）
  工业图 A    L = 354 232 mm（本包 A_aggregates 实测）
"""
import json
import math
import os

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")

R, N_CIRC, W_LINE = 10.0, 20, 0.25
THR = 0.5
circ_len = N_CIRC * 2 * math.pi * R
pages = {"isolated(孤立页)": circ_len,
         "synthetic(合成页)": 15457.0,
         "industrial_A(工业图)": 354231.9}

rows = []
for n in (8, 36, 48):
    s = R * (1 - math.cos(math.pi / n))
    delta = circ_len * 2 * min(s, W_LINE)
    for page, L in pages.items():
        d_iou = 100.0 * delta / (L * W_LINE)
        rows.append(dict(n=n, page=page, sagitta_mm=round(s, 5), delta_mm2=round(delta, 2),
                         L_mm=round(L, 1), circle_ink_share=round(circ_len / L, 5),
                         dIoU_pct=round(d_iou, 4), below_thr=bool(d_iou < THR)))
        print("n=%2d %-22s 弦高 %.5f mm ｜ δ %7.1f mm² ｜ L %8.1f mm ｜ ΔIoU %8.4f%% %s"
              % (n, page, s, delta, L, d_iou, "＜0.5%（看不见）" if d_iou < THR else "＞0.5%"))

json.dump(dict(w_mm=W_LINE, r_mm=R, n_circles=N_CIRC, pages=pages, rows=rows),
          open(os.path.join(D, "E54_dilution.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n写入 E54_dilution.json")
