"""external_kappa2.py：放宽到 ≥2 个 3–50 mm 圆，在外部零件上复核 κ。"""
import json
import os
import subprocess
import sys

import ezdxf

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)


W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "out_check", "external_mech")
PY = sys.executable

cands = []
for f in sorted(os.listdir(D)):
    if not f.lower().endswith(".dxf"):
        continue
    try:
        ms = ezdxf.readfile(os.path.join(D, f)).modelspace()
        rs = [e.dxf.radius for e in ms if e.dxftype() == "CIRCLE" and 3.0 <= e.dxf.radius <= 50.0]
        if len(rs) >= 2:
            cands.append((len(rs), f))
    except Exception:
        pass
cands.sort(reverse=True)
print("≥2 个可用圆的文件:", len(cands), [c[1] for c in cands[:5]])

rows = []
for n, f in cands[:5]:
    out = os.path.join(W, "paper_data", "E16_ext2_%s" % os.path.splitext(f)[0])
    if not os.path.exists(out):
        subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "e3d_measure.py")), "--dxf", os.path.join(D, f),
                        "--out", out, "--ppm", "6", "--Ns", "12,20,37", "--widths", "0.25,0.5"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    jf = os.path.join(out, "e3d.json")
    if not os.path.exists(jf):
        print("  跳过（无输出）", f)
        continue
    d2 = json.load(open(jf, encoding="utf-8"))
    recs = d2 if isinstance(d2, list) else d2.get("rows", [])
    rs = [r["ratio"] for r in recs if isinstance(r.get("ratio"), (int, float))]
    if rs:
        rows.append(dict(file=f, n_circles=n, ratios=rs, min=min(rs), max=max(rs),
                         mean=round(sum(rs) / len(rs), 3)))
        print("  %-30s 圆%2d 比值 %.3f–%.3f（%d 组）" % (f[:30], n, min(rs), max(rs), len(rs)))

allr = [r for x in rows for r in x["ratios"]]
print("\n外部合计：%d 文件、%d 组；比值 %.3f–%.3f" %
      (len(rows), len(allr), min(allr) if allr else 0, max(allr) if allr else 0))
json.dump(rows, open(os.path.join(W, "paper_data", "E16_external_kappa.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)