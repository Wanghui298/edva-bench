"""strengthen_p1.py：P1 批次 —— 百万组解析扫描 + κ 剔除阈值敏感性 + bootstrap 置信区间。

产物：paper_data/E20_p1_strengthen.json
"""
import glob
import json
import os
import time

import numpy as np

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
out = {}

# ---------- 1) 百万组解析扫描（向量化） ----------
t0 = time.time()
rng = np.random.default_rng(20261211)
N_RUNS = 1_000_000
r = rng.uniform(2.0, 100.0, N_RUNS)
N = rng.integers(8, 97, N_RUNS).astype(np.int64)
w = rng.choice(np.array([0.13, 0.25, 0.50]), N_RUNS)

s = r * (1 - np.cos(np.pi / N))
approx = r * np.pi ** 2 / (2 * N ** 2)
rel = np.abs(approx - s) / s
clamped = s > w
delta = 4 * np.pi * r * np.minimum(s, w)
d_prev = 4 * np.pi * r * np.minimum(r * (1 - np.cos(np.pi / (N - 1))), w)
nonmono_N = int((N > 8)[(delta > d_prev + 1e-12) & (N > 8)].sum())
out["P1_scan"] = dict(
    n=int(N_RUNS),
    seconds=round(time.time() - t0, 2),
    neg_sagitta=int((s <= 0).sum()),
    taylor_rel_max=float(rel.max()),
    taylor_over_2pct=int((rel > 0.02).sum()),
    clamped=int(clamped.sum()),
    clamp_pct=round(100 * clamped.mean(), 2),
    delta_min=float(delta.min()),
    monotonic_violations=nonmono_N,
)
print("百万组扫描: %.1f s ｜ 泰勒最大相对误差 %.4f%% ｜ 钳制 %.2f%% ｜ 单调违例 %d" %
      (out["P1_scan"]["seconds"], 100 * rel.max(), out["P1_scan"]["clamp_pct"], nonmono_N))

# ---------- 2) κ 剔除阈值敏感性 ----------
ks = np.load(os.path.join(D, "E17_kappas.npy"))
sens = {}
for cut in (None, 3.0, 5.0, 10.0, 20.0):
    a = ks if cut is None else ks[ks <= cut]
    sens["all" if cut is None else "lt%g" % cut] = dict(
        n=int(a.size), median=float(np.median(a)), p5=float(np.percentile(a, 5)),
        p95=float(np.percentile(a, 95)), mean=float(a.mean()))
print("κ 剔除阈值敏感性:")
for k, v in sens.items():
    print("  %-6s n=%6d 中位 %.4f P5 %.4f P95 %.4f" % (k, v["n"], v["median"], v["p5"], v["p95"]))
out["P1_kappa_cutoff"] = sens

# ---------- 3) bootstrap 置信区间 ----------
def collect_drawing():
    vals, groups = [], {}
    for p in sorted(glob.glob(os.path.join(D, "E3d_xdraw_*", "e3d.json"))):
        code = os.path.basename(os.path.dirname(p)).replace("E3d_xdraw_", "")
        d = json.load(open(p, encoding="utf-8"))
        recs = d if isinstance(d, list) else d.get("rows", [])
        rs = [x["ratio"] for x in recs if isinstance(x.get("ratio"), (int, float))]
        groups[code] = rs
        vals += rs
    for c in ("B", "C", "F"):
        fp = os.path.join(D, "E3d_xdraw_%s.json" % c)
        if os.path.exists(fp):
            d = json.load(open(fp, encoding="utf-8"))
            rs = [x["ratio"] for x in d.get("rows", []) if isinstance(x.get("ratio"), (int, float))]
            groups[c] = rs
            vals += rs
    facts = {f["id"]: f["value"] for f in json.load(open(os.path.join(D, "paper_facts.json"), encoding="utf-8"))["facts"]}
    rsA = [facts["E3d.w%s.N%s.ratio" % (w_, n_)] for w_ in ("0.25", "0.5") for n_ in ("8", "12", "20", "37", "48")]
    groups["A"] = rsA
    vals += rsA
    for p in sorted(glob.glob(os.path.join(D, "E11_dense*.json", "e3d.json"))):
        d = json.load(open(p, encoding="utf-8"))
        recs = d if isinstance(d, list) else d.get("rows", [])
        vals += [x["ratio"] for x in recs if isinstance(x.get("ratio"), (int, float))]
    return np.array(vals), groups


def boot_ci(a, n_boot=10000, seed=11):
    rng2 = np.random.default_rng(seed)
    meds = np.median(rng2.choice(a, size=(n_boot, a.size), replace=True), axis=1)
    lo, hi = np.percentile(meds, [2.5, 97.5])
    return dict(n=int(a.size), median=float(np.median(a)), ci_lo=float(lo), ci_hi=float(hi),
                ci_width=float(hi - lo))


draw, groups = collect_drawing()
out["P1_ci"] = dict(drawing_level=boot_ci(draw))
qk = []
qp = os.path.join(D, "E19_qcad_kappa.json")
if os.path.exists(qp):
    for x in json.load(open(qp, encoding="utf-8")):
        qk += x["ratios"]
if qk:
    out["P1_ci"]["external_qcad"] = boot_ci(np.array(qk))
    out["P1_ci"]["external_qcad"]["files"] = len(json.load(open(qp, encoding="utf-8")))
for code, rs in groups.items():
    if len(rs) >= 6:
        out["P1_ci"]["by_drawing_" + code] = boot_ci(np.array(rs), n_boot=4000)

print("\nbootstrap 95% CI（中位数）:")
for k, v in out["P1_ci"].items():
    print("  %-16s n=%4d 中位 %.3f  CI [%.3f, %.3f] 宽 %.3f" %
          (k, v["n"], v["median"], v["ci_lo"], v["ci_hi"], v["ci_width"]))

json.dump(out, open(os.path.join(D, "E20_p1_strengthen.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E20_p1_strengthen.json")
