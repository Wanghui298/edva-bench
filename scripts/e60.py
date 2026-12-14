"""e60.py：阈值稳健性（②）——把每一条主结论的成立阈值区间算出来。

主结论（都以 ΔIoU 与阈值 δ_thr 比较）：
  C1 poly36 可见      ：四个实现的最小值 3.125%（6 px/mm）
  C2 drop 可见        ：最小值 14.276%
  C3 arc2line 不可见  ：最大值 0.523%（12 px/mm 的 matplotlib）/ 0.266%（6 px/mm）
  C4 707 整类缺失若被画出来：5.98 个百分点
对每个 δ_thr ∈ {0.1, 0.2, 0.3, 0.5, 1.0}% 判 C1–C4 是否仍成立。
"""
import json
import os

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
e = json.load(open(os.path.join(D, "E53_full_renderer.json"), encoding="utf-8"))

def vals(ppm, var):
    out = {}
    for impl, d in e[ppm]["S4"].items():
        if var in d and "median" in d[var]:
            out[impl] = d[var]["median"]
    return out

rows = []
THR = [0.1, 0.2, 0.3, 0.5, 1.0]
for ppm in ("6", "12"):
    poly = vals(ppm, "poly36")
    drop = vals(ppm, "drop")
    arc = vals(ppm, "arc2line")
    lo_poly, lo_drop = min(poly.values()), min(drop.values())
    hi_arc = max(arc.values())
    for t in THR:
        rows.append(dict(ppm=ppm, thr=t,
                         C1_poly_visible=bool(lo_poly >= t),
                         C2_drop_visible=bool(lo_drop >= t),
                         C3_arc_invisible=bool(hi_arc < t),
                         detail=dict(min_poly=lo_poly, min_drop=lo_drop, max_arc=hi_arc)))
        print("%2s px/mm δ_thr=%.1f%% ｜ C1 poly 可见 %-5s(min %.3f) ｜ C2 drop 可见 %-5s(min %.3f) ｜ C3 arc 不可见 %-5s(max %.3f)"
              % (ppm, t, rows[-1]["C1_poly_visible"], lo_poly, rows[-1]["C2_drop_visible"], lo_drop,
                 rows[-1]["C3_arc_invisible"], hi_arc))

# 707：若被画出来，ΔIoU 约 5.98 个百分点
for t in THR:
    print("707 整类缺失可见性：δ_thr=%.1f%% → %s（5.98%%）" % (t, "可见" if 5.98 >= t else "不可见"))

json.dump(dict(rows=rows, claim_707_pct=5.98, thresholds=THR),
          open(os.path.join(D, "E60_threshold_robustness.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E60_threshold_robustness.json")
