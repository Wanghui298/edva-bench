"""bulk_librecad.py：批量下载 LibreCAD 公开零件库图纸，跑统计与 κ 复核。

产出：
  E18_library_stats.json  全部下载文件的实体统计与圆集画像
  E18_library_kappa.json  含 ≥3 个 3–50 mm 圆的文件上的实测/解析比值
"""
import json
import os
import subprocess
import sys
import urllib.request

import ezdxf

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)


W = r"./\user\Documents\deepseek-harness\default-workspace"
OUT = os.path.join(W, "out_check", "librecad")
os.makedirs(OUT, exist_ok=True)
PY = sys.executable
MAX_FILES = 400

u = "http.//repos/LibreCAD/LibreCAD/git/trees/master?recursive=1"
d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60))
paths = [x["path"] for x in d["tree"]
         if x["path"].lower().endswith(".dxf") and "/library/" in x["path"]
         and "/algoritm/" not in x["path"] and "/templates/" not in x["path"]]
print("库文件（去算法示例/模板）:", len(paths), "下载上限", MAX_FILES)

stats = []
kappa_candidates = []
for p in paths[:MAX_FILES]:
    dst = os.path.join(OUT, os.path.basename(p))
    if not os.path.exists(dst):
        try:
            url = "http.//gh/LibreCAD/LibreCAD@master/" + p
            data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}),
                                          timeout=40).read()
            open(dst, "wb").write(data)
        except Exception:
            continue
    try:
        ms = ezdxf.readfile(dst).modelspace()
        cnt = {"entities": 0, "CIRCLE": 0, "ARC": 0, "LINE": 0, "LWPOLYLINE": 0, "INSERT": 0}
        radii = []
        for e in ms:
            cnt["entities"] += 1
            t = e.dxftype()
            if t in cnt:
                cnt[t] += 1
            if t == "CIRCLE":
                radii.append(e.dxf.radius)
        band = [r for r in radii if 3.0 <= r <= 50.0]
        stats.append(dict(file=os.path.basename(p), path=p, **cnt,
                          n_circles=len(radii), n_circles_band=len(band),
                          r_min=(min(radii) if radii else None), r_max=(max(radii) if radii else None)))
        if len(band) >= 3:
            kappa_candidates.append((len(band), dst))
    except Exception:
        continue

json.dump(stats, open(os.path.join(W, "paper_data", "E18_library_stats.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("统计完成：%d 个文件" % len(stats))
tot = sum(s["entities"] for s in stats)
print("总实体 %d ｜ 含圆文件 %d ｜ 圆总数 %d ｜ 弧总数 %d" %
      (tot, sum(1 for s in stats if s["n_circles"]), sum(s["n_circles"] for s in stats),
       sum(s["ARC"] for s in stats)))

kappa_candidates.sort(reverse=True)
print("≥3 个 3–50 mm 圆的文件：", len(kappa_candidates))
rows = []
for n, f in kappa_candidates[:25]:
    out = os.path.join(W, "paper_data", "E18_k_%s" % os.path.splitext(os.path.basename(f))[0])
    if not os.path.exists(out):
        subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "e3d_measure.py")), "--dxf", f, "--out", out,
                        "--ppm", "6", "--Ns", "12,20,37", "--widths", "0.25,0.5"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    jf = os.path.join(out, "e3d.json")
    if not os.path.exists(jf):
        continue
    d2 = json.load(open(jf, encoding="utf-8"))
    recs = d2 if isinstance(d2, list) else d2.get("rows", [])
    rs = [r["ratio"] for r in recs if isinstance(r.get("ratio"), (int, float))]
    if rs:
        rows.append(dict(file=os.path.basename(f), n_circles=n, ratios=rs,
                         min=min(rs), max=max(rs)))
        print("  %-28s 圆%2d 比值 %.3f–%.3f" % (os.path.basename(f)[:28], n, min(rs), max(rs)))

allr = [r for x in rows for r in x["ratios"]]
import statistics
print("\n外部零件库 κ：%d 文件、%d 组；中位 %.3f；范围 %.3f–%.3f" %
      (len(rows), len(allr), statistics.median(allr) if allr else 0,
       min(allr) if allr else 0, max(allr) if allr else 0))
json.dump(rows, open(os.path.join(W, "paper_data", "E18_library_kappa.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)