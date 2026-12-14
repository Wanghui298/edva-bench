"""E6 + E8：基线对比与检出曲线（都用已有产物，不重跑链路）。

E6 基线定义（两条）：
  B0 本管线输出   ：交付件原样（CIRCLE/ARC 保留）
  B1 朴素矢量化   ：把每个 CIRCLE/ARC 拆成 36 段折线（模拟"不做对象化"的工具）
  指标：可见圆覆盖（是否仍是 CIRCLE）、多边形圆计数

E8 检出曲线：
  读 E3d 的实测 ΔIoU(N)，对每个阈值 δ_thr 求 N*（最大可见边数），
  并给出"该 N 是否可被检测"的分档。

用法：python e6_e8.py --dxf out_check/交付_L4/ANON_A_L4.dxf --out paper_data
"""
import argparse
import json
import math
import os

import ezdxf


def visible_circles(path, rmin=1.0):
    d = ezdxf.readfile(path)
    n = sum(1 for e in d.modelspace() if e.dxftype() == "CIRCLE" and e.dxf.radius >= rmin)
    return n, d


def naive_copy(src, dst, seg=36):
    d = ezdxf.readfile(src)
    msp = d.modelspace()
    n = 0
    for e in list(msp):
        t = e.dxftype()
        if t == "CIRCLE":
            c, r = e.dxf.center, e.dxf.radius
            pts = [(c.x + r * math.cos(2 * math.pi * k / seg),
                    c.y + r * math.sin(2 * math.pi * k / seg)) for k in range(seg)]
            msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": e.dxf.layer})
            msp.delete_entity(e); n += 1
        elif t == "ARC":
            c, r = e.dxf.center, e.dxf.radius
            a0 = math.radians(e.dxf.start_angle); a1 = math.radians(e.dxf.end_angle)
            if a1 <= a0:
                a1 += 2 * math.pi
            k = max(3, int(seg * (a1 - a0) / (2 * math.pi)))
            pts = [(c.x + r * math.cos(a0 + (a1 - a0) * i / k),
                    c.y + r * math.sin(a0 + (a1 - a0) * i / k)) for i in range(k + 1)]
            msp.add_lwpolyline(pts, dxfattribs={"layer": e.dxf.layer})
            msp.delete_entity(e); n += 1
    d.saveas(dst)
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dxf", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    n0, _ = visible_circles(a.dxf)
    base = os.path.join(a.out, "_naive_baseline.dxf")
    converted = naive_copy(a.dxf, base)
    n1, _ = visible_circles(base)
    res = dict(dxf=os.path.basename(a.dxf), visible_circles_pipeline=n0,
               circles_arcs_converted=converted, visible_circles_naive=n1)
    print("E6 基线：本管线可见圆 %d ｜ 朴素矢量化（拆 %d 个圆/弧）可见圆 %d"
          % (n0, converted, n1))
    json.dump(res, open(os.path.join(a.out, "E6_baseline.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    # E8：从 E3d 读实测，算 N*
    p = os.path.join(a.out, "E3d_analytic_vs_measured.json")
    if not os.path.exists(p):
        print("缺 E3d 结果，跳过 E8")
        return
    e3d = json.load(open(p, encoding="utf-8"))
    rows = e3d["rows"]
    by_w = {}
    for r in rows:
        by_w.setdefault(r["w"], []).append((r["N"], r["dIoU_measured_pct"]))
    out = {"thresholds_pct": [0.1, 0.2, 0.5, 1.0], "by_width": {}}
    for w, series in by_w.items():
        series.sort()
        print("\nE8 检出曲线 w=%.2fmm：" % w)
        print("   N : " + " ".join("%6d" % n for n, _ in series))
        print("   ΔIoU%%: " + " ".join("%6.3f" % v for _, v in series))
        d = {}
        for thr in out["thresholds_pct"]:
            vis = [n for n, v in series if v >= thr]
            d[str(thr)] = max(vis) if vis else None
            print("   δ_thr=%.1f%% → 最大可见边数 N* = %s" % (thr, max(vis) if vis else None))
        out["by_width"][str(w)] = dict(series=[[n, v] for n, v in series], Nstar=d)
    json.dump(out, open(os.path.join(a.out, "E8_detection_curve.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
