"""bulk_qcad.py：下载 QCAD 官方零件库（Mechanics/Hydraulics 等），统计并做外部 κ。"""
import json
import os
import statistics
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
OUT = os.path.join(W, "out_check", "qcad")
os.makedirs(OUT, exist_ok=True)
PY = sys.executable

u = "http.//repos/qcad/qcad/git/trees/master?recursive=1"
d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60))
paths = [x["path"] for x in d["tree"] if x["path"].lower().endswith(".dxf")
         and (x["path"].startswith("libraries/") or x["path"].startswith("examples/"))]
print("QCAD 库/样例 DXF:", len(paths))

stats = []
cands = []
for p in paths:
    dst = os.path.join(OUT, os.path.basename(p))
    if not os.path.exists(dst):
        try:
            url = "http.//gh/qcad/qcad@master/" + p
            data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}),
                                          timeout=40).read()
            open(dst, "wb").write(data)
        except Exception:
            continue
    try:
        ms = ezdxf.readfile(dst).modelspace()
        cnt = {"entities": 0, "CIRCLE": 0, "ARC": 0, "LINE": 0, "LWPOLYLINE": 0}
        radii = []
        for e in ms:
            cnt["entities"] += 1
            t = e.dxftype()
            if t in cnt:
                cnt[t] += 1
            if t == "CIRCLE":
                radii.append(e.dxf.radius)
        band = [r for r in radii if 3.0 <= r <= 50.0]
        stats.append(dict(file=os.path.basename(p), **cnt, n_circles=len(radii),
                          n_band=len(band), r_min=(min(radii) if radii else None),
                          r_max=(max(radii) if radii else None)))
        if len(band) >= 3:
            cands.append((len(band), dst))
    except Exception:
        continue

json.dump(stats, open(os.path.join(W, "paper_data", "E19_qcad_stats.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("统计 %d 个文件；总实体 %d；含圆 %d；圆 %d；弧 %d" %
      (len(stats), sum(s["entities"] for s in stats),
       sum(1 for s in stats if s["n_circles"]), sum(s["n_circles"] for s in stats),
       sum(s["ARC"] for s in stats)))

cands.sort(reverse=True)
print("≥3 个 3–50 mm 圆的文件:", len(cands), [os.path.basename(f) for _, f in cands[:10]])

rows = []
for n, f in cands[:20]:
    out = os.path.join(W, "paper_data", "E19_k_%s" % os.path.splitext(os.path.basename(f))[0])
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
        print("  %-30s 圆%2d 比值 %.3f–%.3f" % (os.path.basename(f)[:30], n, min(rs), max(rs)))

allr = [r for x in rows for r in x["ratios"]]
print("\nQCAD 外部 κ：%d 文件、%d 组；中位 %.3f；范围 %.3f–%.3f" %
      (len(rows), len(allr), statistics.median(allr) if allr else 0,
       min(allr) if allr else 0, max(allr) if allr else 0))
json.dump(rows, open(os.path.join(W, "paper_data", "E19_qcad_kappa.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)