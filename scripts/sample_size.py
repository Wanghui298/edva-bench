"""sample_size.py：用现有实测数据做样本量/功效分析，回答“要多少张图纸才够”。"""
import glob
import json
import os

import numpy as np

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")

draw = []
for p in sorted(glob.glob(os.path.join(D, "E3d_xdraw_*", "e3d.json"))):
    d = json.load(open(p, encoding="utf-8"))
    recs = d if isinstance(d, list) else d.get("rows", [])
    draw += [r["ratio"] for r in recs if isinstance(r.get("ratio"), (int, float))]
for c in ("B", "C", "F"):
    fp = os.path.join(D, "E3d_xdraw_%s.json" % c)
    if os.path.exists(fp):
        d = json.load(open(fp, encoding="utf-8"))
        draw += [r["ratio"] for r in d.get("rows", []) if isinstance(r.get("ratio"), (int, float))]
facts = {f["id"]: f["value"] for f in json.load(open(os.path.join(D, "paper_facts.json"), encoding="utf-8"))["facts"]}
draw += [facts["E3d.w%s.N%s.ratio" % (w, n)] for w in ("0.25", "0.5") for n in ("8", "12", "20", "37", "48")]
for p in sorted(glob.glob(os.path.join(D, "E11_dense*.json", "e3d.json"))):
    d = json.load(open(p, encoding="utf-8"))
    recs = d if isinstance(d, list) else d.get("rows", [])
    draw += [r["ratio"] for r in recs if isinstance(r.get("ratio"), (int, float))]

draw = np.array(draw)
ext = []
pp = os.path.join(D, "E16_external_kappa.json")
if os.path.exists(pp):
    for x in json.load(open(pp, encoding="utf-8")):
        ext += x["ratios"]
ext = np.array(ext)

print("图级实测 n=%d 中位 %.3f IQR %.3f–%.3f" % (len(draw), np.median(draw),
      np.percentile(draw, 25), np.percentile(draw, 75)))
if len(ext):
    print("外部零件 n=%d 中位 %.3f" % (len(ext), np.median(ext)))

rng = np.random.default_rng(7)
pool = np.concatenate([draw, ext]) if len(ext) else draw
print("\n自助法中位数 95%% CI（重抽样基线 n=%d）：" % len(pool))
for n in (10, 20, 50, 100, 200, 500, 1000):
    meds = []
    for _ in range(1500):
        s = rng.choice(pool, size=n, replace=True)
        meds.append(np.median(s))
    lo, hi = np.percentile(meds, [2.5, 97.5])
    print("  n=%5d → CI 宽度 ≈ %.3f  [%.3f, %.3f]" % (n, hi - lo, lo, hi))

print("\n换算成图纸数（每图约 10 组读数，正态近似）：")
sd = float(np.std(pool))
for width in (0.10, 0.05, 0.03):
    for n in (10, 20, 50, 100, 200, 400, 800, 1600, 3200):
        if 2 * 1.96 * sd / np.sqrt(n) <= width:
            print("  目标 CI 宽度 %.2f → 约 %d 组 ≈ %d 张图纸" % (width, n, int(np.ceil(n / 10))))
            break
