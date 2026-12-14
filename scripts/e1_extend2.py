"""e1_extend2.py：把扩展合成集从 10 页扩到 45 页（page16–page50）。

沿用 e1_extend.py 的构造方式，逐页参数随机（固定种子，可复现），
输出到 paper_data/e1_pages_ext/，并追加到 E1X_extension.json。
"""
import argparse
import json
import os

import numpy as np

import e1_extend as base

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="paper_data")
    ap.add_argument("--start", type=int, default=16)
    ap.add_argument("--end", type=int, default=50)
    a = ap.parse_args()

    dst = os.path.join(a.out, "e1_pages_ext")
    os.makedirs(dst, exist_ok=True)

    rng = np.random.default_rng(20261209)
    rows = []
    for i in range(a.start, a.end + 1):
        lw = float(rng.choice([0.13, 0.25, 0.50]))
        spec = dict(
            circles=int(rng.integers(14, 41)),
            arcs=int(rng.integers(4, 13)),
            ellipses=int(rng.integers(1, 9)),
            splines=int(rng.integers(1, 9)),
            blocks=int(rng.integers(0, 13)),
            texts=int(rng.integers(1, 6)),
            lw=lw,
        )
        p = os.path.join(dst, "page%d_ext.dxf" % i)
        rows.append(base.build(p, i, spec, seed=2000 + i))

    jf = os.path.join(a.out, "E1X_extension.json")
    doc = json.load(open(jf, encoding="utf-8"))
    have = {r["page"] for r in doc["pages"]}
    added = [r for r in rows if r["page"] not in have]
    doc["pages"].extend(added)

    total = dict(pages=len(doc["pages"]))
    for k in ("circles", "arcs", "ellipses", "splines", "blocks", "texts", "objects"):
        total[k] = sum(r[k] for r in doc["pages"])
    doc["total"] = total

    facts = []
    for r in doc["pages"]:
        for k in ("circles", "arcs", "ellipses", "splines", "blocks", "texts", "objects"):
            facts.append(dict(id="E1X.p%d.%s" % (r["page"], k), value=r[k], unit="个",
                              formula="", source=_os.path.join(_HERE, "e1_extend.py"),
                              note="第 %d 页扩展合成件，线宽 %.2f mm" % (r["page"], r["linewidth_mm"])))
    for k, v in total.items():
        facts.append(dict(id="E1X.total.%s" % k, value=v, unit="个" if k != "pages" else "页",
                          formula="", source=_os.path.join(_HERE, "e1_extend.py"), note="扩展集合计"))
    doc["facts"] = facts
    json.dump(doc, open(jf, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("新增 %d 页；扩展集合计 %d 页、%d 个对象" % (len(added), total["pages"], total["objects"]))


if __name__ == "__main__":
    main()