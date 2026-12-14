"""E35c.py：真实语料扩容（contents API 版）——避开大 tree 请求。

步骤：
 1) 列 librecad/support/library 下的子目录（contents API，单次响应很小）
 2) 逐个列子目录内容，收集 .dxf 的 download_url（raw.githubusercontent）
 3) 下载全部 DXF → 统计实体与 3–50 mm 圆
 4) 对含圆的文件跑 e3d_measure（最多 120 个），汇总外部 κ
"""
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


def get_json(url, tries=4):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            print("  JSON 失败(%s) %s" % (type(e).__name__, url))
            time.sleep(2 + 2 * k)
    return []


subs = [x for x in get_json(API + LIB + "?ref=master") if x.get("type") == "dir"]
print("库子目录:", [x["name"] for x in subs])

files = []
for sd in subs:
    items = get_json(API + sd["path"] + "?ref=master")
    got = [x for x in items if x.get("name", "").lower().endswith(".dxf")]
    files += [(x["path"], x["download_url"]) for x in got]
    print("  %-14s %d 个 DXF" % (sd["name"], len(got)))
print("合计 DXF:", len(files))

import ezdxf

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)


stats, cands, fail = [], [], 0
for i, (path, url) in enumerate(files):
    dst = os.path.join(OUT, path.replace("/", "__"))
    if not os.path.exists(dst):
        ok = False
        for _ in range(2):
            try:
                req = urllib.request.Request(url, headers=UA)
                with urllib.request.urlopen(req, timeout=40) as r:
                    data = r.read()
                open(dst, "wb").write(data)
                ok = True
                break
            except Exception:
                time.sleep(0.4)
        if not ok:
            fail += 1
            continue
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
        stats.append(dict(file=path, **cnt, n_circles=len(radii), n_band=len(band)))
        if band:
            cands.append((len(band), dst))
    except Exception:
        continue
    if (i + 1) % 200 == 0:
        print("  已处理 %d/%d（失败 %d）" % (i + 1, len(files), fail))

print("统计 %d ｜ 下载失败 %d ｜ 含 3–50mm 圆文件 %d" % (len(stats), fail, len(cands)))
json.dump(stats, open(os.path.join(D, "E35_librecad_all_stats.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

cands.sort(reverse=True)
rows, ok_files = [], 0
for n, f in cands[:120]:
    tag = os.path.splitext(os.path.basename(f))[0][:60]
    odir = os.path.join(D, "E35_k_%s" % tag)
    if not os.path.exists(os.path.join(odir, "e3d.json")):
        subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "e3d_measure.py")), "--dxf", f, "--out", odir,
                        "--ppm", "6", "--Ns", "20,37", "--widths", "0.25,0.5"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    jf = os.path.join(odir, "e3d.json")
    if not os.path.exists(jf):
        continue
    dd = json.load(open(jf, encoding="utf-8"))
    recs = dd if isinstance(dd, list) else dd.get("rows", [])
    rs = [x["ratio"] for x in recs if isinstance(x.get("ratio"), (int, float))]
    if rs:
        ok_files += 1
        rows += rs
print("外部 κ：文件 %d ｜ 组 %d" % (ok_files, len(rows)))
json.dump(dict(files_total=len(stats), files_with_band=len(cands), kappa_files=ok_files,
               groups=len(rows), ratios=rows),
          open(os.path.join(D, "E35_librecad_all_kappa.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
if rows:
    import numpy as np
    a = np.array(rows)
    print("中位 %.3f ｜ P5 %.3f ｜ P95 %.3f" % (np.median(a), np.percentile(a, 5), np.percentile(a, 95)))