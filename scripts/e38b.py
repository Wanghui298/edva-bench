"""E38b.py：归因核验（干净版）——分别对「旧 45 文件」与「新增文件」跑同一 6 组网格。

A 旧文件 × N{20,37}
B 旧文件 × N{12,20,37}
C 新文件 × N{20,37}
D 全部   × N{12,20,37}
"""
import concurrent.futures as cf
import glob
import json
import os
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
PY = sys.executable
OUT = os.path.join(W, "out_check", "librecad_all")

# 旧文件：E22_ext_* 目录里的源 DXF 副本
old_files = {}
for p in glob.glob(os.path.join(D, "E22_ext_*", "*.dxf")):
    tag = os.path.basename(os.path.dirname(p)).replace("E22_ext_", "")
    old_files[tag] = p
# 新文件：librecad_all 下、不在旧集合里的
new_files = {}
for p in glob.glob(os.path.join(OUT, "*.dxf")):
    tag = os.path.splitext(os.path.basename(p))[0][:60]
    if tag not in old_files:
        new_files[tag] = p
print("旧文件 %d ｜ 新文件 %d" % (len(old_files), len(new_files)))


def run(item):
    tag, f = item
    odir = os.path.join(D, "E38_%s" % tag[:50])
    jf = os.path.join(odir, "e3d.json")
    if not os.path.exists(jf):
        subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "e3d_measure.py")), "--dxf", f, "--out", odir,
                        "--ppm", "6", "--Ns", "12,20,37", "--widths", "0.25,0.5"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if not os.path.exists(jf):
        return (tag, [])
    dd = json.load(open(jf, encoding="utf-8"))
    rows = dd if isinstance(dd, list) else dd.get("rows", [])
    return (tag, [(x["N"], x["w"], x["ratio"]) for x in rows if isinstance(x.get("ratio"), (int, float))])


res_old, res_new = {}, {}
with cf.ThreadPoolExecutor(max_workers=6) as ex:
    for tag, rows in ex.map(run, list(old_files.items())):
        if rows:
            res_old[tag] = rows
with cf.ThreadPoolExecutor(max_workers=6) as ex:
    for tag, rows in ex.map(run, list(new_files.items())):
        if rows:
            res_new[tag] = rows
print("旧文件有数据 %d ｜ 新文件有数据 %d" % (len(res_old), len(res_new)))


def med(pairs, Ns):
    v = [r for (N, w, r) in pairs if N in Ns]
    return (float(np.median(v)) if v else None), len(v)


def pool(d):
    return [(N, w, r) for rows in d.values() for (N, w, r) in rows]


A, na = med(pool(res_old), {20, 37})
B, nb = med(pool(res_old), {12, 20, 37})
C, nc = med(pool(res_new), {20, 37})
Dd, nd = med(pool(res_old) + pool(res_new), {12, 20, 37})
print("\nA 旧文件 × N{20,37}      n=%4d 中位 %.4f" % (na, A))
print("B 旧文件 × N{12,20,37}   n=%4d 中位 %.4f" % (nb, B))
print("C 新文件 × N{20,37}      n=%4d 中位 %.4f" % (nc, C))
print("D 全部   × N{12,20,37}   n=%4d 中位 %.4f" % (nd, Dd))
print("\n总降幅 A→D        %+0.4f" % (Dd - A))
print("  加 N=12（A→B）  %+0.4f" % (B - A))
print("  换语料（A→C）   %+0.4f" % (C - A))
print("  交互项          %+0.4f" % ((Dd - A) - (B - A) - (C - A)))

print("\n=== 半径结构 ===")
for name, d in (("旧文件", old_files), ("新文件", new_files)):
    rs = []
    for t, f in d.items():
        try:
            ms = ezdxf.readfile(f).modelspace()
            rs += [e.dxf.radius for e in ms if e.dxftype() == "CIRCLE" and 3.0 <= e.dxf.radius <= 50.0]
        except Exception:
            pass
    if rs:
        a = np.array(rs)
        print("  %s：%d 个圆，中位半径 %.1f mm，P10 %.1f，P90 %.1f" %
              (name, a.size, np.median(a), np.percentile(a, 10), np.percentile(a, 90)))

json.dump(dict(A=A, nA=na, B=B, nB=nb, C=C, nC=nc, D=Dd, nD=nd,
               files_old=len(res_old), files_new=len(res_new)),
          open(os.path.join(D, "E38_attribution.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n写入 E38_attribution.json")