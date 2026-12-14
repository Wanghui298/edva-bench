"""E35f.py：把合并后的 116 个文件统一到 6 组网格（N=12/20/37 × w=0.25/0.50），再统计。

输出 paper_data/E35_final.json
"""
import concurrent.futures as cf
import glob
import json
import os
import subprocess
import sys

import numpy as np

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)


W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
PY = sys.executable
OUT = os.path.join(W, "out_check", "librecad_all")

# 收集文件：既有 E22_ext_* 45 个 + E35_k_* 71 个
files = {}
for p in sorted(glob.glob(os.path.join(D, "E22_ext_*", "e3d.json"))):
    tag = os.path.basename(os.path.dirname(p)).replace("E22_ext_", "")
    files.setdefault(tag, None)
for p in sorted(glob.glob(os.path.join(D, "E35_k_*", "e3d.json"))):
    tag = os.path.basename(os.path.dirname(p)).replace("E35_k_", "")
    files.setdefault(tag, None)
print("待统一文件:", len(files))

# 用各自的源 DXF：E22_ext_* 目录里存了源文件副本
src = {}
for p in glob.glob(os.path.join(D, "E22_ext_*", "*")):
    if p.lower().endswith(".dxf"):
        dname = os.path.basename(os.path.dirname(p))
        src[dname.split("E22_ext_")[-1]] = p
for p in glob.glob(os.path.join(OUT, "*.dxf")):
    tag = os.path.splitext(os.path.basename(p))[0][:60]
    src.setdefault(tag, p)
print("可定位源文件:", len(src))


def run(tag):
    f = src.get(tag)
    if not f or not os.path.exists(f):
        return (tag, [])
    odir = os.path.join(D, "E35f_%s" % tag)
    jf = os.path.join(odir, "e3d.json")
    if not os.path.exists(jf):
        subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "e3d_measure.py")), "--dxf", f, "--out", odir,
                        "--ppm", "6", "--Ns", "12,20,37", "--widths", "0.25,0.5"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if not os.path.exists(jf):
        return (tag, [])
    dd = json.load(open(jf, encoding="utf-8"))
    recs = dd if isinstance(dd, list) else dd.get("rows", [])
    return (tag, [x["ratio"] for x in recs if isinstance(x.get("ratio"), (int, float))])


per_file = {}
with cf.ThreadPoolExecutor(max_workers=6) as ex:
    for tag, rs in ex.map(run, list(files)):
        if rs:
            per_file[tag] = rs
a = np.array([v for rs in per_file.values() for v in rs])
print("统一网格后：文件 %d ｜ 组 %d ｜ 中位 %.4f ｜ IQR %.3f–%.3f ｜ P5 %.3f ｜ P95 %.3f"
      % (len(per_file), a.size, np.median(a), np.percentile(a, 25), np.percentile(a, 75),
         np.percentile(a, 5), np.percentile(a, 95)))

rng = np.random.default_rng(21)
meds = np.median(rng.choice(a, size=(8000, a.size), replace=True), axis=1)
ci = [float(np.percentile(meds, 2.5)), float(np.percentile(meds, 97.5))]
# 整群（按文件）
vals = list(per_file.values())
cl = []
for _ in range(4000):
    idx = rng.integers(0, len(vals), len(vals))
    cl.append(np.median(np.concatenate([vals[i] for i in idx])))
cli = [float(np.percentile(cl, 2.5)), float(np.percentile(cl, 97.5))]
print("naive CI [%.3f, %.3f] ｜ 整群 CI [%.3f, %.3f]" % (ci[0], ci[1], cli[0], cli[1]))

json.dump(dict(files=len(per_file), groups=int(a.size),
               median=round(float(np.median(a)), 4),
               iqr=[round(float(np.percentile(a, 25)), 3), round(float(np.percentile(a, 75)), 3)],
               p5=round(float(np.percentile(a, 5)), 3), p95=round(float(np.percentile(a, 95)), 3),
               ci_naive=[round(ci[0], 3), round(ci[1], 3)], ci_cluster=[round(cli[0], 3), round(cli[1], 3)],
               unique_values=int(len(set(a.tolist()))), per_file=per_file),
          open(os.path.join(D, "E35_final.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("写入 E35_final.json")