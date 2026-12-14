"""E1 阈值敏感性：换 3 组判据阈值重算，看四个变体的相对次序是否稳定。

三组阈值（严 / 中 / 宽）：
    严: 圆心 ≤0.2mm、半径 ≤max(0.05,1%) ｜ 多边形圆：≥12 顶点、std<1%
    中: 圆心 ≤0.5mm、半径 ≤max(0.05,2%) ｜ 多边形圆：≥8  顶点、std<2%   ← 原设定
    宽: 圆心 ≤1.0mm、半径 ≤max(0.05,4%) ｜ 多边形圆：≥6  顶点、std<5%

要验证的核心命题：
    「poly36（折线化）」与「drop（删掉）」的可见圆覆盖都为 0，
     但多边形圆计数分别是 40 与 0 —— 这个区分在三组阈值下都成立。

用法：python e1_sensitivity.py --pages paper_data/e1_pages --json paper_data/E1_threshold_sensitivity.json
"""
import argparse
import json
import math
import os
import re

import ezdxf
import numpy as np

CONFIGS = {
    "strict": dict(center=0.2, rrel=0.01, minv=12, stdv=0.01),
    "medium": dict(center=0.5, rrel=0.02, minv=8, stdv=0.02),
    "loose": dict(center=1.0, rrel=0.04, minv=6, stdv=0.05),
}


def gt_circles(path):
    d = ezdxf.readfile(path)
    return [(e.dxf.center.x, e.dxf.center.y, e.dxf.radius)
            for e in d.modelspace() if e.dxftype() == "CIRCLE"]


def coverage(path, gt, cfg):
    d = ezdxf.readfile(path)
    out = [(e.dxf.center.x, e.dxf.center.y, e.dxf.radius)
           for e in d.modelspace() if e.dxftype() == "CIRCLE"]
    hit = 0
    for (cx, cy, r) in gt:
        for (x, y, rr) in out:
            if math.hypot(x - cx, y - cy) <= cfg["center"] and \
               abs(rr - r) <= max(0.05, cfg["rrel"] * r):
                hit += 1
                break
    return 100.0 * hit / max(len(gt), 1)


def polygonal(path, cfg):
    d = ezdxf.readfile(path)
    n = 0
    for e in d.modelspace():
        if e.dxftype() != "LWPOLYLINE" or not e.closed:
            continue
        pts = np.array([(float(q[0]), float(q[1])) for q in e.get_points()], float)
        if len(pts) < cfg["minv"]:
            continue
        c = pts.mean(axis=0)
        rr = np.linalg.norm(pts - c, axis=1)
        if rr.mean() > 0 and rr.std() / rr.mean() < cfg["stdv"]:
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", required=True)
    ap.add_argument("--json", required=True)
    a = ap.parse_args()

    pages = sorted([p for p in os.listdir(a.pages) if re.fullmatch(r"page\d+_gt\.dxf", p)])
    variants = ["poly36", "poly_half", "drop", "arc2line"]
    out = {}
    for name, cfg in CONFIGS.items():
        agg = {v: dict(cov=[], poly=[]) for v in variants}
        for pg in pages:
            idx = pg.split("_")[0].replace("page", "")
            gt = gt_circles(os.path.join(a.pages, pg))
            for v in variants:
                p = os.path.join(a.pages, "page%s_%s.dxf" % (idx, v))
                if not os.path.exists(p):
                    continue
                agg[v]["cov"].append(coverage(p, gt, cfg))
                agg[v]["poly"].append(polygonal(p, cfg))
        out[name] = {v: dict(cov=round(float(np.mean(agg[v]["cov"])), 2) if agg[v]["cov"] else None,
                             poly=round(float(np.mean(agg[v]["poly"])), 2) if agg[v]["poly"] else None)
                     for v in variants}
        print("\n=== 阈值组：%s（圆心≤%.1fmm，半径≤%.0f%%，多边形≥%d 顶点，std<%.0f%%）==="
              % (name, cfg["center"], cfg["rrel"] * 100, cfg["minv"], cfg["stdv"] * 100))
        for v in variants:
            print("   %-9s 可见圆覆盖 %6.2f%% ｜ 多边形圆 %5.2f"
                  % (v, out[name][v]["cov"], out[name][v]["poly"]))

    print("\n=== 核心命题：poly36 vs drop 是否在所有阈值下可区分 ===")
    stable = True
    for name in CONFIGS:
        c_p, c_d = out[name]["poly36"]["cov"], out[name]["drop"]["cov"]
        n_p, n_d = out[name]["poly36"]["poly"], out[name]["drop"]["poly"]
        ok = (abs(c_p - c_d) < 1e-6) and (n_p - n_d >= 1)
        stable &= ok
        print("   %-7s 覆盖 %5.2f vs %5.2f（应相等）｜ 多边形 %5.2f vs %5.2f（应显著不等）→ %s"
              % (name, c_p, c_d, n_p, n_d, "成立" if ok else "**不成立**"))
    print("\n结论：%s" % ("三组阈值下命题均成立" if stable else "存在阈值使命题失效，需在论文中限定阈值范围"))

    json.dump(dict(configs={k: {kk: vv for kk, vv in v.items()} for k, v in CONFIGS.items()},
                   results=out, proposition_stable=stable),
              open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("-> %s" % a.json)


if __name__ == "__main__":
    main()
