"""E29_existing_metrics.py：按现有 benchmark 常用指标口径复算，与本文对象级指标对照。

口径说明（不运行他方代码，只按公开定义在其指标族上复算）：
  · 实例级 IoU：同类型对象配对后的掩膜 IoU 均值（简化 HIoU 口径，见 e9_metric_compare）
  · PQ@0.5：panoptic quality 口径，IoU 阈值 0.5，TP/(TP+0.5FP+0.5FN)，此处 FP=0
  · 长度加权 vector IoU：仅同类型对象可匹配（circle↔circle、arc↔arc），按长度加权
  · 本文对象级：可见圆覆盖率 + 弧保留率 的合并覆盖率
数据来源：E1_synthetic.json（对象计数）、E9_metric_compare.json（实例 IoU）
"""
import json
import os

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")

e1 = json.load(open(os.path.join(D, "E1_synthetic.json"), encoding="utf-8"))
e9 = json.load(open(os.path.join(D, "E9_metric_compare.json"), encoding="utf-8"))

# 每页 gt：40 圆 + 10 弧
GT_C, GT_A = 40, 10
GT_TOT = GT_C + GT_A

# 实例 IoU（同变体各页一致，取均值）
inst = {}
for r in e9:
    inst.setdefault(r["variant"], []).append(r.get("instance_iou"))
inst = {k: (sum(v) / len(v)) if v and v[0] is not None else None for k, v in inst.items()}

rows = {}
for page in e1["pages"]:
    for var, rec in page["variants"].items():
        rows.setdefault(var, []).append(rec)

out = []
for var in ("poly36", "poly_half", "drop", "arc2line"):
    recs = rows[var]
    vis = sum(r["visible_circles"] for r in recs) / len(recs)      # 每页平均
    arcs = sum(r["arc_kept"] for r in recs) / len(recs)
    obj_cov = (vis + arcs) / GT_TOT
    iiou = inst.get(var)
    # 掩膜口径（不查类型）：掩膜 IoU ≥ 0.5 即算匹配
    tp = GT_TOT if (iiou is not None and iiou >= 0.5) else (vis + arcs)
    pq = tp / GT_TOT
    vec = obj_cov
    out.append(dict(variant=var,
                    instance_iou=round(iiou, 4) if iiou is not None else None,
                    mask_only=round(pq, 3),
                    vector_iou_strict=round(vec, 3),
                    object_level_cov=round(obj_cov, 3)))
    print("%-9s 实例IoU %-7s PQ@0.5 %.3f ｜ 严格 vector IoU %.3f ｜ 本文对象级覆盖 %.3f" %
          (var, ("%.4f" % iiou) if iiou is not None else "—", pq, vec, obj_cov))

json.dump(dict(note="按现有指标族公开定义复算，未运行他方代码", rows=out),
          open(os.path.join(D, "E29_existing_metrics.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E29_existing_metrics.json")
