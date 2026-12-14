"""gen_nstar_analytic.py：由 E3d 的解析 δ 计算解析口径的 N*，写入 E_nstar_analytic.json。"""
import json
import os

W = r"os.path.dirname(os.path.abspath(__file__))"
L = 354231.9
THR = [1.0, 0.5, 0.2, 0.1]
WS = [0.25, 0.50]

src = json.load(open(os.path.join(W, "paper_data", "E3d_analytic_vs_measured.json"), encoding="utf-8"))
rows = src["rows"]

out = {}
for w in WS:
    pts = sorted(((r["N"], 100 * r["delta_analytic"] / (L * w)) for r in rows if abs(r["w"] - w) < 1e-9))
    res = {}
    for thr in THR:
        ok = [n for n, v in pts if v >= thr]
        res[str(thr)] = max(ok) if ok else None
    out["%.2f" % w] = dict(points=[(n, round(v, 4)) for n, v in pts], nstar=res)
    print("w=%.2f 解析 ΔIoU：" % w, [(n, round(v, 3)) for n, v in pts])
    print("       解析 N*：", res)

json.dump(dict(L_ideal=L, thresholds=THR, result=out),
          open(os.path.join(W, "paper_data", "E_nstar_analytic.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("已写 E_nstar_analytic.json")
