"""E35e.py：把 elektro / plan 等含子目录的分支递归拉全，并与既有结果去重合并。

输出：
  paper_data/E35_librecad_all_stats.json（覆盖为全量统计）
  paper_data/E35_librecad_all_kappa.json（全量 κ，含文件清单）
  paper_data/E35_merged.json（与既有 E22_ext_* 去重合并后的总数、中位、CI）
"""
import concurrent.futures as cf
import glob
import json
import os
import subprocess
import sys
import time
import urllib.request

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
OUT = os.path.join(W, "out_check", "librecad_all")
os.makedirs(OUT, exist_ok=True)
PY = sys.executable
UA = {"User-Agent": "Mozilla/5.0"}
API = "http.//repos/LibreCAD/LibreCAD/contents/"
LIB = "librecad/support/library"
CDN = "http.//gh/LibreCAD/LibreCAD@master/"


def get_json(url, tries=4):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            time.sleep(2 + 2 * k)
    return []


def walk(path, depth=0, acc=None):
    if acc is None:
        acc = []
    if depth > 3:
        return acc
    items = get_json(API + path + "?ref=master")
    for x in items:
        t = x.get("type")
        if t == "file" and x.get("name", "").lower().endswith(".dxf"):
            acc.append(x["path"])
        elif t == "dir":
            walk(x["path"], depth + 1, acc)
    return acc


paths = walk(LIB)
print("递归后 DXF 总数:", len(paths))


def dl(path):
    dst = os.path.join(OUT, path.replace("/", "__"))
    if os.path.exists(dst) and os.path.getsize(dst) > 200:
        return True
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(CDN + path, headers=UA), timeout=30) as r:
                data = r.read()
            if len(data) > 100:
                open(dst, "wb").write(data)
                return True
        except Exception:
            time.sleep(0.2)
    return False


t0 = time.time()
ok = 0
with cf.ThreadPoolExecutor(max_workers=10) as ex:
    for r in ex.map(dl, paths):
        ok += 1 if r else 0
print("下载成功 %d / %d（%.1f s）" % (ok, len(paths), time.time() - t0))

import ezdxf

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)



def stat(path):
    dst = os.path.join(OUT, path.replace("/", "__"))
    try:
        ms = ezdxf.readfile(dst).modelspace()
        cnt = dict(entities=0, CIRCLE=0, ARC=0, LINE=0, LWPOLYLINE=0)
        radii = []
        for e in ms:
            cnt["entities"] += 1
            t = e.dxftype()
            if t in cnt:
                cnt[t] += 1
            if t == "CIRCLE":
                radii.append(e.dxf.radius)
        band = [x for x in radii if 3.0 <= x <= 50.0]
        return dict(file=path, **cnt, n_circles=len(radii), n_band=len(band), _dst=dst)
    except Exception:
        return None


stats = []
with cf.ThreadPoolExecutor(max_workers=10) as ex:
    for r in ex.map(stat, paths):
        if r:
            stats.append(r)
cands = sorted([(x["n_band"], x["_dst"]) for x in stats if x["n_band"] > 0], reverse=True)
print("统计 %d ｜ 含 3–50mm 圆 %d" % (len(stats), len(cands)))
for x in stats:
    x.pop("_dst", None)
json.dump(stats, open(os.path.join(D, "E35_librecad_all_stats.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)


def run_e3d(item):
    n, f = item
    tag = os.path.splitext(os.path.basename(f))[0][:60]
    odir = os.path.join(D, "E35_k_%s" % tag)
    jf = os.path.join(odir, "e3d.json")
    if not os.path.exists(jf):
        subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "e3d_measure.py")), "--dxf", f, "--out", odir,
                        "--ppm", "6", "--Ns", "20,37", "--widths", "0.25,0.5"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if not os.path.exists(jf):
        return (tag, [])
    dd = json.load(open(jf, encoding="utf-8"))
    recs = dd if isinstance(dd, list) else dd.get("rows", [])
    return (tag, [x["ratio"] for x in recs if isinstance(x.get("ratio"), (int, float))])


per_file = {}
with cf.ThreadPoolExecutor(max_workers=4) as ex:
    for tag, rs in ex.map(run_e3d, cands):
        if rs:
            per_file[tag] = rs
rows = [v for rs in per_file.values() for v in rs]
print("外部 κ：文件 %d ｜ 组 %d" % (len(per_file), len(rows)))
json.dump(dict(files_total=len(stats), files_with_band=len(cands), kappa_files=len(per_file),
               groups=len(rows), per_file=per_file),
          open(os.path.join(D, "E35_librecad_all_kappa.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

# ---- 与既有 E22_ext_* 去重合并 ----
old = {}
for p in sorted(glob.glob(os.path.join(D, "E22_ext_*", "e3d.json"))):
    tag = os.path.basename(os.path.dirname(p)).replace("E22_ext_", "")
    dd = json.load(open(p, encoding="utf-8"))
    recs = dd if isinstance(dd, list) else dd.get("rows", [])
    rs = [x["ratio"] for x in recs if isinstance(x.get("ratio"), (int, float))]
    if rs:
        old[tag] = rs

merged = dict(old)
for k, v in per_file.items():
    merged.setdefault(k, v)          # 同名优先保留既有（口径一致），新增才并入

import numpy as np
allv = np.array([v for rs in merged.values() for v in rs])
rng = np.random.default_rng(11)
naive = np.median(rng.choice(allv, size=(4000, allv.size), replace=True), axis=1)
print("\n合并：文件 %d ｜ 组 %d ｜ 中位 %.3f ｜ naive CI [%.3f, %.3f] ｜ P5 %.3f ｜ P95 %.3f" %
      (len(merged), allv.size, np.median(allv), np.percentile(naive, 2.5), np.percentile(naive, 97.5),
       np.percentile(allv, 5), np.percentile(allv, 95)))
json.dump(dict(files=len(merged), groups=int(allv.size), median=round(float(np.median(allv)), 4),
               ci=[round(float(np.percentile(naive, 2.5)), 4), round(float(np.percentile(naive, 97.5)), 4)],
               p5=round(float(np.percentile(allv, 5)), 4), p95=round(float(np.percentile(allv, 95)), 4),
               new_files=len(per_file), new_groups=len(rows), old_files=len(old),
               old_groups=int(sum(len(v) for v in old.values()))),
          open(os.path.join(D, "E35_merged.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)