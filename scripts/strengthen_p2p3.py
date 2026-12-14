"""strengthen_p2p3.py（修正版）：P2 留一图交叉验证 + P3 逐图 N*。

修正：A 图的 ΔIoU 账本键为 dIoU_ideal / dIoU_eval / dIoU_analytic；
B/C/F 只有 N=20,37 两档，不足以定 N*，单独标注。
"""
import glob
import json
import os
import traceback

import numpy as np

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
out = {}
facts = {f["id"]: f["value"] for f in json.load(open(os.path.join(D, "paper_facts.json"), encoding="utf-8"))["facts"]}

rows = {}
for p in sorted(glob.glob(os.path.join(D, "E3d_xdraw_*", "e3d.json"))):
    code = os.path.basename(os.path.dirname(p)).replace("E3d_xdraw_", "").replace(".json", "")
    d = json.load(open(p, encoding="utf-8"))
    recs = d if isinstance(d, list) else d.get("rows", [])
    rows[code] = [(x["w"], x["N"], x.get("ratio"), x.get("dIoU_measured_pct"), x.get("dIoU_analytic_pct"))
                  for x in recs if isinstance(x.get("ratio"), (int, float))]
for c in ("B", "C", "F"):
    fp = os.path.join(D, "E3d_xdraw_%s.json" % c)
    if os.path.exists(fp):
        d = json.load(open(fp, encoding="utf-8"))
        rows[c] = [(x["w"], x["N"], x.get("ratio"), x.get("dIoU_measured_pct"), x.get("dIoU_analytic_pct"))
                   for x in d.get("rows", []) if isinstance(x.get("ratio"), (int, float))]
a_rows = []
for w_ in ("0.25", "0.5"):
    for n_ in ("8", "12", "20", "37", "48"):
        wf = float(w_)
        a_rows.append((wf, int(n_),
                       facts["E3d.w%s.N%s.ratio" % (w_, n_)],
                       facts.get("E3d.w%s.N%s.dIoU_ideal" % (w_, n_)),
                       facts.get("E3d.w%s.N%s.dIoU_analytic" % (w_, n_))))
rows["A"] = a_rows
print("逐图数据:", {k: len(v) for k, v in sorted(rows.items())})

KAPPA = 0.844
p2a = {}
for code, rs in rows.items():
    ratios = np.array([x[2] for x in rs])
    rel = np.abs(ratios - KAPPA) / ratios
    p2a[code] = dict(n=int(ratios.size), median=round(float(np.median(ratios)), 3),
                     rel_err_median=round(float(np.median(rel)), 3),
                     rel_err_p90=round(float(np.percentile(rel, 90)), 3))
out["P2a_global_kappa_predict"] = p2a
print("\nP2a 全局 κ=0.844 逐图预测误差:")
for k, v in p2a.items():
    print("  %-3s n=%2d 实测中位 %.3f 误差中位 %5.1f%% P90 %5.1f%%" %
          (k, v["n"], v["median"], 100 * v["rel_err_median"], 100 * v["rel_err_p90"]))

codes = sorted(rows.keys())
p2b = {}
for held in codes:
    errs = []
    others = [c for c in codes if c != held]
    for (w_, n_, ratio, _, _) in rows[held]:
        cand = [r for c in others for (w2, n2, r, _, _) in rows[c] if w2 == w_ and n2 == n_]
        pred = float(np.median(cand)) if cand else float(np.median([r for c in others for (_, _, r, _, _) in rows[c]]))
        errs.append(abs(pred - ratio) / ratio)
    errs = np.array(errs)
    p2b[held] = dict(n=int(errs.size), rel_err_median=round(float(np.median(errs)), 4),
                     rel_err_p90=round(float(np.percentile(errs, 90)), 4))
out["P2b_leave_one_drawing_out"] = p2b
print("\nP2b 留一图交叉验证:")
for k, v in p2b.items():
    print("  留出 %-3s n=%2d 误差中位 %5.1f%% P90 %5.1f%%" %
          (k, v["n"], 100 * v["rel_err_median"], 100 * v["rel_err_p90"]))
valid = [v["rel_err_median"] for k, v in p2b.items() if k != "K"]
out["P2b_summary_excluding_K"] = dict(n_drawings=len(valid),
                                      median_of_medians=round(float(np.median(valid)), 4),
                                      max_of_medians=round(float(np.max(valid)), 4))
print("  剔除 K：%d 张图，误差中位数的中位数 %.1f%%，最差 %.1f%%" %
      (len(valid), 100 * np.median(valid), 100 * max(valid)))


def nstar(seq, thr):
    ok = [n for n, v in seq if v is not None and v >= thr]
    return max(ok) if ok else None


p3 = {}
for code, rs in rows.items():
    ns = sorted({x[1] for x in rs})
    if len(ns) < 3:
        p3[code] = dict(note="N 档位不足（仅 %s），无法定 N*" % ns)
        continue
    entry = {}
    for w_ in sorted({x[0] for x in rs}):
        seq_m = sorted([(x[1], x[3]) for x in rs if x[0] == w_ and x[3] is not None])
        seq_a = sorted([(x[1], x[4]) for x in rs if x[0] == w_ and x[4] is not None])
        entry["w%.2f" % w_] = dict(
            measured={("%.1f%%" % t): nstar(seq_m, t) for t in (1.0, 0.5, 0.2, 0.1)},
            analytic={("%.1f%%" % t): nstar(seq_a, t) for t in (1.0, 0.5, 0.2, 0.1)})
    p3[code] = entry
out["P3_nstar_by_drawing"] = p3
print("\nP3 逐图 N*（w=0.50mm，实测/解析）:")
for code in sorted(p3):
    e = p3[code]
    if "note" in e:
        print("  %-3s %s" % (code, e["note"]))
    else:
        k = e.get("w0.50", {})
        print("  %-3s 实测 %s ｜解析 %s" % (code, k.get("measured"), k.get("analytic")))

json.dump(out, open(os.path.join(D, "E21_p2p3_strengthen.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E21_p2p3_strengthen.json")
