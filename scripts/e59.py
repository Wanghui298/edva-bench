"""e59.py：用**逐条 u** 直接预测 κ(u)，与实测逐条对比——闭环的最终版。

κ_pred(u) = E[min(u·4t(1−t), 1)] / min(u, 1)，t ~ U(0,1)，解析积分：
    N1 = ∫₀^{1/2} 4t(1−t) dt = 1/3
    E[min(u·g, 1)] = u·(1/3 + 1/3) − u·∫_{t*}^{1−t*} (4t(1−t) − 1/u) dt  ... 直接数值积分更快
"""
import glob
import json
import math
import os

import numpy as np
from scipy.optimize import brentq

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
T = np.linspace(0, 1, 4001)
G = 4 * T * (1 - T)


def kappa_pred(u):
    if u <= 0:
        return None
    num = float(np.mean(np.minimum(u * G, 1.0)))
    return num / min(u, 1.0)


def solve_r(da, w, N):
    f = lambda r: 2 * math.pi * r * 2 * min(r * (1 - math.cos(math.pi / N)), w) - da
    lo, hi = 1e-3, 1e5
    if f(lo) > 0 or f(hi) < 0:
        return None
    try:
        return brentq(f, lo, hi, xtol=1e-6)
    except Exception:
        return None


recs = []
for p in glob.glob(os.path.join(D, "E3d_*.json")) + glob.glob(os.path.join(D, "*", "e3d.json")):
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception:
        continue
    rows = d if isinstance(d, list) else d.get("rows", [])
    for r in rows:
        if isinstance(r, dict) and isinstance(r.get("ratio"), (int, float)) \
                and r.get("N") and isinstance(r.get("delta_analytic"), (int, float)):
            recs.append(dict(w=float(r.get("w", 0.25)), N=int(r["N"]), k=float(r["ratio"]),
                             da=float(r["delta_analytic"])))

rows = []
for x in recs:
    rad = solve_r(x["da"], x["w"], x["N"])
    if rad is None:
        continue
    s = rad * (1 - math.cos(math.pi / x["N"]))
    u = s / x["w"]
    pred = kappa_pred(u)
    if pred:
        rows.append(dict(u=u, k=x["k"], pred=pred, w=x["w"]))

print("可用 %d 条" % len(rows))
obs = np.array([r["k"] for r in rows])
pred = np.array([r["pred"] for r in rows])
print("实测 κ：中位 %.4f ｜ IQR [%.4f, %.4f]" % (np.median(obs), *np.percentile(obs, [25, 75])))
print("预测 κ：中位 %.4f ｜ IQR [%.4f, %.4f]" % (np.median(pred), *np.percentile(pred, [25, 75])))
rel = (obs - pred) / pred
print("逐条相对误差：中位 %+.1f%% ｜ 25–75%% 分位 [%+.1f%%, %+.1f%%]"
      % (100 * np.median(rel), 100 * np.percentile(rel, 25), 100 * np.percentile(rel, 75)))

print("\n按 u 分档（实测中位 / 预测中位 / 相对误差中位）：")
out = {"n": len(rows), "observed_median": round(float(np.median(obs)), 4),
       "predicted_median": round(float(np.median(pred)), 4),
       "rel_error_median_pct": round(100 * float(np.median(rel)), 1), "by_regime": {}}
for lo, hi, nm in ((0, 0.2, "u<0.2"), (0.2, 0.5, "0.2≤u<0.5"), (0.5, 1.0, "0.5≤u<1"), (1.0, 1e9, "u≥1")):
    sel = [r for r in rows if lo <= r["u"] < hi]
    if not sel:
        continue
    o = float(np.median([r["k"] for r in sel]))
    p_ = float(np.median([r["pred"] for r in sel]))
    e = float(np.median([(r["k"] - r["pred"]) / r["pred"] for r in sel]))
    out["by_regime"][nm] = dict(n=len(sel), obs=round(o, 4), pred=round(p_, 4),
                                rel_pct=round(100 * e, 1))
    print("  %-10s n=%5d ｜ 实测 %.4f ｜ 预测 %.4f ｜ 误差 %+.1f%%" % (nm, len(sel), o, p_, 100 * e))

json.dump(out, open(os.path.join(D, "E59_kappa_pred_vs_obs.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E59_kappa_pred_vs_obs.json")
