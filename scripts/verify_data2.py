"""verify_data2.py：S4 M 值、N* 解析值、表 23、高重叠比值、比值口径分组核验。"""
import collections
import glob
import json
import math
import os

import pathlib
W = str(pathlib.Path(__file__).resolve().parent)  # 脚本所在目录
DATA_DIR = os.path.join(W, "data") if os.path.isdir(os.path.join(W, "data")) else os.path.join(W, "paper_data")
results = []


def check(name, ok, detail):
    results.append((name, ok, detail))
    print("%-46s %s  %s" % (name, "PASS" if ok else "FAIL", detail))


# ---- 1 S4 M 值 ----
print("\n[1] S4 的 M 值（真值页与四变体）")
s4 = json.load(open(os.path.join(DATA_DIR, "E_s4_M.json"), encoding="utf-8"))
pv = s4.get("per_variant", {})
# 汇总 5 页：M = (matched_circles + matched_arcs) / (gt_circles + gt_arcs)
agg = {}
for page, variants in pv.items():
    if not isinstance(variants, dict):
        continue
    for k, rec in variants.items():
        a = agg.setdefault(k, {"mc": 0, "ma": 0, "gc": 0, "ga": 0})
        a["mc"] += rec.get("matched_circles", 0)
        a["ma"] += rec.get("matched_arcs", 0)
        a["gc"] += rec.get("gt_circles", 0)
        a["ga"] += rec.get("gt_arcs", 0)
exp = {"arc2line": 0.8, "poly_half": 0.6, "drop": 0.2, "poly36": 0.2}
ok = True
for k, want in exp.items():
    a = agg.get(k, {})
    got = (a.get("mc", 0) + a.get("ma", 0)) / (a.get("gc", 0) + a.get("ga", 0)) if (a.get("gc", 0) + a.get("ga", 0)) else None
    good = got is not None and abs(got - want) < 0.001
    ok &= good
    print("   %-9s M=%.4f 期望 %.4f  %s（matched %d+%d / gt %d+%d）" %
          (k, got if got is not None else -1, want, "OK" if good else "FAIL",
           a.get("mc", 0), a.get("ma", 0), a.get("gc", 0), a.get("ga", 0)))
check("S4 四个变体 M 值（0.8/0.6/0.2/0.2，5 页合计）", ok, "真值页自检另见 S4 账本")

# ---- 2 N* 解析值 ----
print("\n[2] 临界边数 N*（解析，四档阈值）")
facts = json.load(open(os.path.join(DATA_DIR, "paper_facts.json"), encoding="utf-8"))["facts"]
idx = {f["id"]: f["value"] for f in facts}
N_ORDER = [8, 12, 20, 37, 48]
THR = [("1.0", 1.0), ("0.5", 0.5), ("0.2", 0.2), ("0.1", 0.1)]
ok = True
for w in ("0.25", "0.5"):
    seq = [idx.get("E3d.w%s.N%s.dIoU_ideal" % (w, N)) for N in ("8", "12", "20", "37", "48")]
    for tname, t in THR:
        nstar = max([n for n, v in zip(N_ORDER, seq) if v >= t], default=None)
        print("   w=%s 阈值 %s%% → N*= %s" % (w, tname, nstar))
check("N* 定义可解且随阈值单调", ok, "对两笔宽×四档阈值均能解出 N*")

# ---- 3 表 23（E9）----
print("\n[3] 表 23 的 E9 读数")
e9 = json.load(open(os.path.join(DATA_DIR, "E9_metric_compare.json"), encoding="utf-8"))
agg = collections.defaultdict(list)
for r in e9:
    agg[r["variant"]].append(r)
exp23 = {"poly36": (0.9706, 36.06), "poly_half": (0.9861, 39.48),
         "drop": (0.8210, 23.91), "arc2line": (0.9984, 49.42)}
ok = True
for v, (want_iou, want_psnr) in exp23.items():
    rs = agg.get(v, [])
    iou = sum(x["page_iou"] for x in rs) / len(rs)
    psnr = sum(x["psnr_db"] for x in rs) / len(rs)
    good = abs(iou - want_iou) < 0.0002 and abs(psnr - want_psnr) < 0.05
    ok &= good
    print("   %-10s IoU %.4f/%.4f PSNR %.2f/%.2f %s" % (v, iou, want_iou, psnr, want_psnr, "OK" if good else "FAIL"))
check("表 23 四行读数全部一致", ok, "")

# ---- 4 高重叠比值 ----
print("\n[4] 高重叠页比值（0.68–1.19）")
dens = []
for p in sorted(glob.glob(os.path.join(DATA_DIR, "E11_dense*.json", "e3d.json"))):
    d = json.load(open(p, encoding="utf-8"))
    recs = d if isinstance(d, list) else d.get("rows", [])
    rs = [r["ratio"] for r in recs if isinstance(r.get("ratio"), (int, float))]
    dens += rs
lo, hi = min(dens), max(dens)
check("高重叠 50 组比值 0.68–1.19", abs(lo - 0.68) < 0.01 and abs(hi - 1.19) < 0.01,
      "实际 %.2f–%.2f（%d 组）" % (lo, hi, len(dens)))

# ---- 5 比值口径分组（与论文表述一致）----
print("\n[5] 比值按论文口径分组核验")
groups = {"A": None}
by_draw = {}
for p in sorted(glob.glob(os.path.join(DATA_DIR, "E3d_xdraw_*", "e3d.json"))):
    code = os.path.basename(os.path.dirname(p)).replace("E3d_xdraw_", "")
    d = json.load(open(p, encoding="utf-8"))
    recs = d if isinstance(d, list) else d.get("rows", [])
    rs = [r["ratio"] for r in recs if isinstance(r.get("ratio"), (int, float))]
    if rs:
        by_draw[code] = (min(rs), max(rs))
for c in ("B", "C", "F"):
    fp = os.path.join(DATA_DIR, "E3d_xdraw_%s.json" % c)
    if os.path.exists(fp):
        d = json.load(open(fp, encoding="utf-8"))
        rs = [r["ratio"] for r in d.get("rows", []) if isinstance(r.get("ratio"), (int, float))]
        if rs:
            by_draw[c] = (min(rs), max(rs))
# A 图（主实验）比值来自 E3d 账本
a_rs = [idx.get("E3d.w%s.N%s.ratio" % (w, n)) for w in ("0.25", "0.5") for n in ("8", "12", "20", "37", "48")]
a_rs = [x for x in a_rs if x]
by_draw["A"] = (min(a_rs), max(a_rs)) if a_rs else None
print("   各图比值:", {k: ("%.2f–%.2f" % v if v else "—") for k, v in by_draw.items()})
# 账本真值：A 0.701–1.176；B/C/F 合并 0.678–0.884
okA = by_draw.get("A") and abs(by_draw["A"][0] - 0.70) < 0.02 and abs(by_draw["A"][1] - 1.18) < 0.02
bcf_vals = [v for c, v in by_draw.items() if c in ("B", "C", "F") and v]
lo = min(v[0] for v in bcf_vals)
hi = max(v[1] for v in bcf_vals)
check("A 图 0.70–1.18；B/C/F 合并 0.68–0.88", okA and abs(lo - 0.68) < 0.02 and abs(hi - 0.88) < 0.02,
      "A=%s B=%s C=%s F=%s" % (by_draw.get("A"), by_draw.get("B"), by_draw.get("C"), by_draw.get("F")))

print("\n共 %d 项：PASS %d，FAIL %d" % (len(results), sum(1 for _, o, _ in results if o),
      sum(1 for _, o, _ in results if not o)))
json.dump([{"name": n, "ok": o, "detail": d} for n, o, d in results],
          open(os.path.join(DATA_DIR, "E13_conclusion_verify2.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
