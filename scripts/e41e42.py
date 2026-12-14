"""E41/E42.py：②300 页扩展集的像素侧；③七图 N* 网格的解析-实测抽查。

E41：对 300 页参数化页，算解析 ΔIoU（N=12/20/37 × w=0.25/0.50），给出分布与超阈值比例
E42：对 A/D/E 三张已测图，逐 (N,w) 比较「网格解析值」与「e3d 实测/解析」，量化偏差
"""
import glob
import json
import math
import os

import ezdxf
import numpy as np

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
SCALE = os.path.join(D, "e1_pages_scale")


def page_stats(path):
    d = ezdxf.readfile(path)
    L = 0.0
    radii = []
    for e in d.modelspace():
        t = e.dxftype()
        try:
            if t == "LINE":
                L += math.dist((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))
            elif t == "CIRCLE":
                L += 2 * math.pi * e.dxf.radius
                if 3.0 <= e.dxf.radius <= 50.0:
                    radii.append(e.dxf.radius)
            elif t == "ARC":
                L += e.dxf.radius * abs(math.radians(e.dxf.end_angle - e.dxf.start_angle))
            elif t == "LWPOLYLINE":
                p = [(q[0], q[1]) for q in e.get_points("xy")]
                L += sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))
                if e.closed and p:
                    L += math.dist(p[-1], p[0])
        except Exception:
            continue
    return L, radii


rows = []
for p in sorted(glob.glob(os.path.join(SCALE, "*_gt.dxf"))):
    L, radii = page_stats(p)
    if not radii or L <= 0:
        continue
    rec = dict(page=os.path.basename(p), L_mm=round(L, 1), n_circles=len(radii))
    for N in (12, 20, 37):
        for w in (0.25, 0.50):
            dlt = sum(2 * math.pi * r * 2 * min(r * (1 - math.cos(math.pi / N)), w) for r in radii)
            rec["dIoU_N%d_w%.2f" % (N, w)] = round(100 * dlt / (L * w), 4)
    rows.append(rec)

print("=== ② 300 页扩展集的像素侧（解析 ΔIoU，%）===")
summary = {}
for N in (12, 20, 37):
    for w in (0.25, 0.50):
        key = "dIoU_N%d_w%.2f" % (N, w)
        v = np.array([r[key] for r in rows])
        summary[key] = dict(median=round(float(np.median(v)), 4),
                            p10=round(float(np.percentile(v, 10)), 4),
                            p90=round(float(np.percentile(v, 90)), 4),
                            above_0_5=round(float((v > 0.5).mean()), 3))
        print("  N=%-2d w=%.2f：中位 %.3f%% ｜ P10 %.3f ｜ P90 %.3f ｜ 超过 0.5%% 阈值的页占 %.1f%%"
              % (N, w, np.median(v), np.percentile(v, 10), np.percentile(v, 90), 100 * (v > 0.5).mean()))

json.dump(dict(pages=len(rows), summary=summary, rows=rows),
          open(os.path.join(D, "E41_scale_pixel.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("写入 E41_scale_pixel.json")

# ---------------- ③ 七图 N* 网格：解析 vs 实测 ----------------
print("\n=== ③ 网格解析值与实测对照 ===")
MAP = {
    "A": (r"out_check\交付_L4\ANON_A_L4.dxf", os.path.join(D, "E3d_5x5")),
    "D": (r"out_check\RL_ANON_P3\ANON_C.02-1 KNIFE TABLE unFIX 移动侧下ANON_P3_w.dxf",
          os.path.join(D, "E36_xdraw_D")),
    "E": (r"out_check\RL_ANON_E\ANON_D--ANON_E_w.dxf", os.path.join(D, "E36_xdraw_E")),
}
grid = json.load(open(os.path.join(D, "E36_real_grid.json"), encoding="utf-8"))
chk = []
for code, (rel, odir) in MAP.items():
    jf = os.path.join(odir, "e3d.json")
    if not os.path.exists(jf):
        # A 图实测在 E3d 目录，尝试另一路径
        alt = glob.glob(os.path.join(D, "E3d*", "e3d.json"))
        jf = None
        for a in alt:
            dd = json.load(open(a, encoding="utf-8"))
            recs = dd if isinstance(dd, list) else dd.get("rows", [])
            if any(abs(x["delta_analytic"] - 359.6) < 1 for x in recs if "delta_analytic" in x):
                jf = a
                break
        if not jf:
            print("  %s：无实测数据，跳过" % code)
            continue
    dd = json.load(open(jf, encoding="utf-8"))
    recs = dd if isinstance(dd, list) else dd.get("rows", [])
    for x in recs:
        N, w = x["N"], x["w"]
        ana_m = x.get("delta_analytic")
        mea_m = x.get("delta_measured")
        if ana_m and mea_m:
            chk.append(dict(drawing=code, N=N, w=w, ratio=x.get("ratio"),
                            delta_ana=round(ana_m, 1), delta_mea=round(mea_m, 1)))
    print("  %s：%d 组实测" % (code, len([c for c in chk if c["drawing"] == code])))

if chk:
    rr = np.array([c["ratio"] for c in chk if c.get("ratio")])
    print("  实测/解析比值：中位 %.3f ｜ 范围 %.3f–%.3f（%d 组）"
          % (np.median(rr), rr.min(), rr.max(), rr.size))
    print("  → 网格表为解析口径时，实测 ΔIoU 应为解析值 × 该比值（中位偏差约 %.0f%%）"
          % (100 * abs(np.median(rr) - 1)))
json.dump(dict(checks=chk), open(os.path.join(D, "E42_grid_check.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("写入 E42_grid_check.json")
