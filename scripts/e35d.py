"""E35d.py：真实语料扩容（jsdelivr 并发版）——绕开 raw.githubusercontent 限速。

1) contents API 列目录（约 10 次请求，小响应）
2) jsdelivr CDN 并发下载（8 线程）
3) ezdxf 统计实体与 3–50 mm 圆
4) 含圆文件并发跑 e3d_measure（最多 120 个）
"""
import concurrent.futures as cf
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
        except Exception as e:
            print("  列表失败(%s)" % type(e).__name__)
            time.sleep(2 + 2 * k)
    return []


subs = [x for x in get_json(API + LIB + "?ref=master") if x.get("type") == "dir"]
paths = []
for sd in subs:
    items = get_json(API + sd["path"] + "?ref=master")
    got = [x["path"] for x in items if x.get("name", "").lower().endswith(".dxf")]
    paths += got
    print("  %-12s %d" % (sd["name"], len(got)))
print("合计 DXF:", len(paths))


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
with cf.ThreadPoolExecutor(max_workers=8) as ex:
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
with cf.ThreadPoolExecutor(max_workers=8) as ex:
    for r in ex.map(stat, paths):
        if r:
            stats.append(r)
cands = [(x["n_band"], x["_dst"]) for x in stats if x["n_band"] > 0]
print("统计 %d ｜ 含 3–50mm 圆文件 %d" % (len(stats), len(cands)))
for x in stats:
    x.pop("_dst", None)
json.dump(stats, open(os.path.join(D, "E35_librecad_all_stats.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

cands.sort(reverse=True)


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
        return []
    dd = json.load(open(jf, encoding="utf-8"))
    recs = dd if isinstance(dd, list) else dd.get("rows", [])
    return [x["ratio"] for x in recs if isinstance(x.get("ratio"), (int, float))]


rows, files_ok = [], 0
with cf.ThreadPoolExecutor(max_workers=4) as ex:
    for rs in ex.map(run_e3d, cands[:120]):
        if rs:
            files_ok += 1
            rows += rs
print("外部 κ：文件 %d ｜ 组 %d" % (files_ok, len(rows)))
json.dump(dict(files_total=len(stats), files_with_band=len(cands), kappa_files=files_ok,
               groups=len(rows), ratios=rows),
          open(os.path.join(D, "E35_librecad_all_kappa.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
if rows:
    import numpy as np
    a = np.array(rows)
    print("中位 %.3f ｜ P5 %.3f ｜ P95 %.3f" % (np.median(a), np.percentile(a, 5), np.percentile(a, 95)))