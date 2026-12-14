"""e_s4_M.py：在合成真值集上算 S4 的 M，并给出精确率/召回率。

口径（写进论文 2.4）：
  圆匹配：圆心距 ≤ 0.05 mm 且 |Δr| ≤ max(0.05 mm, 2%)，一对一贪心（按距离升序）
  弧匹配：在圆的判据之上，再要求起止角覆盖 ≥ 80%（角度重叠/真值弧跨度）
  对象总数 = 真值里的可见对象数；判对数 = 被匹配上的真值对象数
  M = 判对数 / 对象总数；精确率 = 判对数 / 检出对象数；召回率 = M

用法：python e_s4_M.py --dir paper_data/e1_pages --out paper_data/E_s4_M.json
"""
import argparse
import glob
import json
import math
import os
import re

import ezdxf


def circles_arcs(path):
    doc = ezdxf.readfile(path)
    ms = doc.modelspace()
    cs, arcs = [], []
    for e in ms:
        t = e.dxftype()
        if t == "CIRCLE":
            c = e.dxf.center
            cs.append((c.x, c.y, e.dxf.radius))
        elif t == "ARC":
            c = e.dxf.center
            arcs.append((c.x, c.y, e.dxf.radius, e.dxf.start_angle % 360, e.dxf.end_angle % 360))
    return cs, arcs


def match_points(gt, out, tol_c=0.05, tol_r=0.05, rel_r=0.02):
    """一对一贪心匹配圆。返回 (匹配数, 匹配对列表)。"""
    cand = []
    for i, (gx, gy, gr) in enumerate(gt):
        for j, (ox, oy, orr) in enumerate(out):
            d = math.hypot(gx - ox, gy - oy)
            dr = abs(gr - orr)
            if d <= tol_c and dr <= max(tol_r, rel_r * gr):
                cand.append((d + dr, i, j))
    cand.sort()
    used_g, used_o, pairs = set(), set(), []
    for _, i, j in cand:
        if i in used_g or j in used_o:
            continue
        used_g.add(i)
        used_o.add(j)
        pairs.append((i, j))
    return len(pairs), pairs


def span(a0, a1):
    return (a1 - a0) % 360


def overlap(a0, a1, b0, b1):
    """两段弧的角度重叠量（度）。"""
    def seg(x):
        s = span(x[0], x[1])
        return [(x[0], x[0] + s)] if s > 0 else [(0, 360)]
    tot = 0.0
    for s0, s1 in seg((a0, a1)):
        for t0, t1 in seg((b0, b1)):
            lo, hi = max(s0, t0), min(s1, t1)
            if hi > lo:
                tot += hi - lo
    return tot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cov", type=float, default=0.8)
    a = ap.parse_args()

    per_variant = {}
    for gt_path in sorted(glob.glob(os.path.join(a.dir, "*_gt.dxf"))):
        page = re.search(r"page(\d+)_gt", os.path.basename(gt_path)).group(1)
        gtc, gta = circles_arcs(gt_path)
        variants = {}
        for vp in sorted(glob.glob(os.path.join(a.dir, "page%s_*.dxf" % page))):
            name = re.search(r"page%s_(\w+)\.dxf" % page, os.path.basename(vp)).group(1)
            if name == "gt":
                continue
            oc, oa = circles_arcs(vp)
            n_c, _ = match_points(gtc, oc)
            # 弧：先按圆心/半径匹配，再看角度覆盖
            n_a = 0
            cand = []
            for i, (gx, gy, gr, g0, g1) in enumerate(gta):
                for j, (ox, oy, orr, o0, o1) in enumerate(oa):
                    d = math.hypot(gx - ox, gy - oy)
                    dr = abs(gr - orr)
                    if d <= 0.05 and dr <= max(0.05, 0.02 * gr):
                        cov = overlap(g0, g1, o0, o1) / max(span(g0, g1), 1e-6)
                        if cov >= a.cov:
                            cand.append((d + dr, i, j))
            cand.sort()
            used_g, used_o = set(), set()
            for _, i, j in cand:
                if i in used_g or j in used_o:
                    continue
                used_g.add(i)
                used_o.add(j)
                n_a += 1
            variants[name] = dict(gt_circles=len(gtc), out_circles=len(oc), matched_circles=n_c,
                                  gt_arcs=len(gta), out_arcs=len(oa), matched_arcs=n_a)
        per_variant[page] = variants

    # 汇总：以 gt 口径算 M / 精确率 / 召回率
    agg = {}
    for page, vs in per_variant.items():
        for name, v in vs.items():
            A = agg.setdefault(name, dict(gt=0, out=0, matched=0))
            A["gt"] += v["gt_circles"] + v["gt_arcs"]
            A["out"] += v["out_circles"] + v["out_arcs"]
            A["matched"] += v["matched_circles"] + v["matched_arcs"]

    res = {}
    for name, v in agg.items():
        M = v["matched"] / v["gt"] if v["gt"] else 0.0
        prec = v["matched"] / v["out"] if v["out"] else 0.0
        res[name] = dict(gt=v["gt"], out=v["out"], matched=v["matched"],
                         M=round(M, 4), precision=round(prec, 4),
                         extra=round(v["out"] - v["matched"], 0))
        print("%-10s 真值 %3d ｜ 检出 %3d ｜ 判对 %3d ｜ M=%.4f ｜ 精确率=%.4f ｜ 多画 %d"
              % (name, v["gt"], v["out"], v["matched"], M, prec, v["out"] - v["matched"]))

    json.dump(dict(per_variant=per_variant, aggregate=res,
                   criteria=dict(center_tol_mm=0.05, radius_tol_mm=0.05, radius_rel=0.02,
                                 arc_angular_coverage=a.cov)),
              open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("已写", a.out)


if __name__ == "__main__":
    main()
