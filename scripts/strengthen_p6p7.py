"""strengthen_p6p7.py：P6 外部公开图纸全量复核 + P7 参数覆盖分析。

P6：对 out_check/qcad 与 out_check/librecad 中所有含 3–50 mm 圆的 DXF 跑 e3d_measure，
    统计可用的实测/解析比值，扩大小样本外部证据。
P7：统计真实图纸中圆半径落在扫描区间的比例、以及各扫描参数的覆盖情况。
"""
import glob
import json
import os
import statistics
import subprocess
import sys

import ezdxf
import numpy as np

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)


W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
OUT = os.path.join(W, "out_check")
PY = sys.executable
out = {}

# ---------- P6 ----------
cands = []
for sub in ("qcad", "librecad"):
    for f in sorted(glob.glob(os.path.join(OUT, sub, "*.dxf"))):
        try:
            ms = ezdxf.readfile(f).modelspace()
            rs = [e.dxf.radius for e in ms if e.dxftype() == "CIRCLE" and 3.0 <= e.dxf.radius <= 50.0]
            if rs:
                cands.append((len(rs), f))
        except Exception:
            continue
cands.sort(reverse=True)
print("含 3–50 mm 圆的外部文件:", len(cands))
rows, files_ok = [], 0
for n, f in cands[:45]:
    tag = os.path.splitext(os.path.basename(f))[0]
    odir = os.path.join(D, "E22_ext_%s" % tag)
    if not os.path.exists(os.path.join(odir, "e3d.json")):
        subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "e3d_measure.py")), "--dxf", f, "--out", odir,
                        "--ppm", "6", "--Ns", "20,37", "--widths", "0.25,0.5"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    jf = os.path.join(odir, "e3d.json")
    if not os.path.exists(jf):
        continue
    d = json.load(open(jf, encoding="utf-8"))
    recs = d if isinstance(d, list) else d.get("rows", [])
    rs = [x["ratio"] for x in recs if isinstance(x.get("ratio"), (int, float))]
    if rs:
        files_ok += 1
        rows += rs
print("成功文件 %d ｜ 比值组数 %d" % (files_ok, len(rows)))
if rows:
    a = np.array(rows)
    rng = np.random.default_rng(11)
    meds = np.median(rng.choice(a, size=(4000, a.size), replace=True), axis=1)
    lo, hi = np.percentile(meds, [2.5, 97.5])
    out["P6_external_full"] = dict(files=files_ok, groups=int(a.size),
                                   median=round(float(np.median(a)), 4),
                                   p5=round(float(np.percentile(a, 5)), 4),
                                   p95=round(float(np.percentile(a, 95)), 4),
                                   ci_lo=round(float(lo), 4), ci_hi=round(float(hi), 4),
                                   min=round(float(a.min()), 4), max=round(float(a.max()), 4))
    print("外部全量：中位 %.3f ｜ P5 %.3f ｜ P95 %.3f ｜ CI [%.3f, %.3f]" %
          (np.median(a), np.percentile(a, 5), np.percentile(a, 95), lo, hi))

# ---------- P7 参数覆盖 ----------
cov = {}
for name, fp in (("librecad", os.path.join(D, "E18_library_stats.json")),
                 ("qcad", os.path.join(D, "E19_qcad_stats.json"))):
    if not os.path.exists(fp):
        continue
    d = json.load(open(fp, encoding="utf-8"))
    tot = sum(x.get("n_circles", 0) for x in d)
    band = sum(x.get("n_band", x.get("n_circles_band", 0)) for x in d)
    files = len(d)
    withc = sum(1 for x in d if x.get("n_circles", 0))
    cov[name] = dict(files=files, files_with_circles=withc, circles=tot, in_band=band,
                     pct_in_band=(round(100 * band / tot, 1) if tot else 0))
out["P7_coverage"] = cov
out["P7_sweep_ranges"] = dict(r_mm=[3, 50], N=[8, 96], w_mm=[0.13, 0.25, 0.50],
                              note="扫描区间与参数取值（用于与真实图纸参数对照）")
for k, v in cov.items():
    print("覆盖 %s: 文件 %d（含圆 %d）圆 %d，落在 3–50 mm %d (%.1f%%)" %
          (k, v["files"], v["files_with_circles"], v["circles"], v["in_band"], v["pct_in_band"]))

json.dump(out, open(os.path.join(D, "E22_p6p7_strengthen.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E22_p6p7_strengthen.json")