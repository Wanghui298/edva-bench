"""E39.py：墨长 L 的完整性核查。

对每个文件计算：
  L_counted = Σ LINE/ARC/CIRCLE/LWPOLYLINE 的长度（本文口径）
  L_spline  = SPLINE 扁平化后的折线长度
  L_ellipse = ELLIPSE 采样后的周长（取参与的弧段比例）
  L_insert  = INSERT 展开（virtual_entities）后的长度
  L_other   = 其余类型（TEXT/MTEXT/HATCH/DIMENSION/...）无法估长，只记个数
  coverage  = L_counted / (L_counted + L_spline + L_ellipse + L_insert)
输出 paper_data/E39_L_coverage.json，并给出覆盖率与实测/解析比值的分档关系。
"""
import glob
import json
import math
import os

import ezdxf
import numpy as np

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
ALL = os.path.join(W, "out_check", "librecad_all")

INTERNAL = {
    "A": r"out_check\交付_L4\ANON_A_L4.dxf",
    "B": r"out_check\RL_ANON_P1\ANON_ORGANON_P1_w.dxf",
    "C": r"out_check\RL_ANON_P2\ANON_B(1-2)-ANON_P2（右）_w.dxf",
    "D": r"out_check\RL_ANON_P3\ANON_C.02-1 KNIFE TABLE unFIX 移动侧下ANON_P3_w.dxf",
    "E": r"out_check\RL_ANON_E\ANON_D--ANON_E_w.dxf",
    "F": r"out_check\REAL_spindle\A0ANON_P4(2)_w.dxf",
    "G": r"out_check\REAL_combo\A0ANON_P5(1)_w.dxf",
}


def ent_len(e):
    t = e.dxftype()
    try:
        if t == "LINE":
            return math.dist((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))
        if t == "CIRCLE":
            return 2 * math.pi * e.dxf.radius
        if t == "ARC":
            return e.dxf.radius * abs(math.radians(e.dxf.end_angle - e.dxf.start_angle))
        if t == "LWPOLYLINE":
            pts = [(p[0], p[1]) for p in e.get_points("xy")]
            L = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
            if e.closed and pts:
                L += math.dist(pts[-1], pts[0])
            return L
    except Exception:
        return 0.0
    return None


def measure(path):
    res = dict(counted=0.0, spline=0.0, ellipse=0.0, insert=0.0, other_entities=0, other_types={})
    try:
        doc = ezdxf.readfile(path)
    except Exception:
        return None
    for e in doc.modelspace():
        t = e.dxftype()
        L = ent_len(e)
        if L is not None:
            res["counted"] += L
            continue
        try:
            if t == "SPLINE":
                pts = list(e.flattening(0.1))
                res["spline"] += sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
            elif t == "ELLIPSE":
                import math as m
                a, b = e.dxf.major_axis.magnitude, e.dxf.major_axis.magnitude * e.dxf.ratio
                p0, p1 = e.dxf.start_param, e.dxf.end_param
                n = 200
                prev, tot = None, 0.0
                for k in range(n + 1):
                    th = p0 + (p1 - p0) * k / n
                    x, y = a * m.cos(th), b * m.sin(th)
                    if prev:
                        tot += math.dist(prev, (x, y))
                    prev = (x, y)
                res["ellipse"] += tot
            elif t == "INSERT":
                for v in e.virtual_entities():
                    Lv = ent_len(v)
                    if Lv:
                        res["insert"] += Lv
            else:
                res["other_entities"] += 1
                res["other_types"][t] = res["other_types"].get(t, 0) + 1
        except Exception:
            res["other_entities"] += 1
    tot = res["counted"] + res["spline"] + res["ellipse"] + res["insert"]
    res["total_est"] = tot
    res["coverage"] = (res["counted"] / tot) if tot > 0 else None
    return res


# ---- 内部 7 张 ----
print("=== 内部图纸 ===")
internal = {}
for k, rel in INTERNAL.items():
    p = os.path.join(W, rel)
    if not os.path.exists(p):
        continue
    r = measure(p)
    if r:
        internal[k] = r
        print("  %s 覆盖率 %.3f ｜ 计 %.0f mm ｜ 样条 %.0f ｜ 椭圆 %.0f ｜ 块 %.0f ｜ 其它实体 %d %s"
              % (k, r["coverage"], r["counted"], r["spline"], r["ellipse"], r["insert"],
                 r["other_entities"], list(r["other_types"].items())[:3]))

# ---- 外部 116 个（E35f 那批） ----
src = {os.path.splitext(os.path.basename(p))[0][:50]: p for p in glob.glob(os.path.join(ALL, "*.dxf"))}
tags = [os.path.basename(os.path.dirname(p)).replace("E35f_", "") for p in glob.glob(os.path.join(D, "E35f_*", "e3d.json"))]
print("\n=== 外部文件（%d 个标签）===" % len(tags))
ext = {}
covs = []
for t in tags:
    p = src.get(t)
    if not p:
        continue
    r = measure(p)
    if not r:
        continue
    ext[t] = r
    if r["coverage"] is not None:
        covs.append(r["coverage"])
covs = np.array(covs)
if covs.size:
    print("  覆盖率：中位 %.3f ｜ P10 %.3f ｜ P90 %.3f ｜ <0.90 的文件 %d 个"
          % (np.median(covs), np.percentile(covs, 10), np.percentile(covs, 90), int((covs < 0.90).sum())))

# ---- 覆盖率 vs 比值 ----
print("\n=== 覆盖率分档 vs 实测/解析比值 ===")
rows = []
for t, r in ext.items():
    jf = os.path.join(D, "E35f_%s" % t, "e3d.json")
    if not os.path.exists(jf):
        continue
    dd = json.load(open(jf, encoding="utf-8"))
    recs = dd if isinstance(dd, list) else dd.get("rows", [])
    rs = [x["ratio"] for x in recs if isinstance(x.get("ratio"), (int, float))]
    if rs and r["coverage"] is not None:
        rows.append((r["coverage"], float(np.median(rs)), len(rs), t))
arr = np.array([[a[0], a[1]] for a in rows], float)
if arr.size:
    for lo, hi in ((0.0, 0.9), (0.9, 0.99), (0.99, 1.01)):
        m = (arr[:, 0] >= lo) & (arr[:, 0] < hi)
        if m.sum() >= 3:
            print("  覆盖率 %.2f–%.2f：%3d 文件，比值中位 %.3f" % (lo, hi, m.sum(), np.median(arr[m][:, 1])))
    print("  相关系数 r(覆盖率, 比值) = %.3f" % (np.corrcoef(arr[:, 0], arr[:, 1])[0, 1] if arr.shape[0] > 2 else float("nan")))

json.dump(dict(internal=internal, external=ext,
               buckets=[{"lo": lo, "hi": hi,
                         "n": int(((arr[:, 0] >= lo) & (arr[:, 0] < hi)).sum()),
                         "median_ratio": (float(np.median(arr[(arr[:, 0] >= lo) & (arr[:, 0] < hi)][:, 1]))
                                          if ((arr[:, 0] >= lo) & (arr[:, 0] < hi)).sum() else None)}
                        for lo, hi in ((0.0, 0.9), (0.9, 0.99), (0.99, 1.01))],
               corr=float(np.corrcoef(arr[:, 0], arr[:, 1])[0, 1]) if arr.shape[0] > 2 else None),
          open(os.path.join(D, "E39_L_coverage.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n写入 E39_L_coverage.json")
