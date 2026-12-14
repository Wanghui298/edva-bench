"""E25E27.py：①整群 bootstrap（按文件/按图） ②折算量 vs 整页量对照。

产物：
  paper_data/E25_cluster_boot.json
  paper_data/E27_page_vs_folded.json
"""
import glob
import json
import math
import os
import subprocess
import sys

import ezdxf
import numpy as np
from PIL import Image

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)




W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
TMP = os.path.join(W, "out_check", "e25")
os.makedirs(TMP, exist_ok=True)
PY = sys.executable

# ================= E25 整群 bootstrap =================
def boot_naive(a, n=4000, seed=1):
    rng = np.random.default_rng(seed)
    meds = np.median(rng.choice(a, size=(n, a.size), replace=True), axis=1)
    lo, hi = np.percentile(meds, [2.5, 97.5])
    return float(np.median(a)), float(lo), float(hi)


def boot_cluster(clusters, n=4000, seed=2):
    """按群重抽样：每次有放回抽取同样数量的群，再取群内全部值。"""
    rng = np.random.default_rng(seed)
    k = len(clusters)
    meds = []
    for _ in range(n):
        idx = rng.integers(0, k, k)
        vals = np.concatenate([clusters[i] for i in idx])
        meds.append(np.median(vals))
    meds = np.array(meds)
    allv = np.concatenate(clusters)
    lo, hi = np.percentile(meds, [2.5, 97.5])
    return float(np.median(allv)), float(lo), float(hi)


# 外部：按文件聚群
ext_clusters, ext_names = [], []
for p in sorted(glob.glob(os.path.join(D, "E22_ext_*", "e3d.json"))):
    d = json.load(open(p, encoding="utf-8"))
    recs = d if isinstance(d, list) else d.get("rows", [])
    rs = [x["ratio"] for x in recs if isinstance(x.get("ratio"), (int, float))]
    if rs:
        ext_clusters.append(np.array(rs))
        ext_names.append(os.path.basename(os.path.dirname(p)))

ext_all = np.concatenate(ext_clusters)
n_na, lo_na, hi_na = boot_naive(ext_all)
n_cl, lo_cl, hi_cl = boot_cluster(ext_clusters)
print("外部 180 组：naive CI [%.3f, %.3f] 宽 %.3f ｜ cluster CI [%.3f, %.3f] 宽 %.3f（%d 群）" %
      (lo_na, hi_na, hi_na - lo_na, lo_cl, hi_cl, hi_cl - lo_cl, len(ext_clusters)))

# 图级：按图聚群
draw_clusters = {}
for p in sorted(glob.glob(os.path.join(D, "E3d_xdraw_*", "e3d.json"))):
    code = os.path.basename(os.path.dirname(p)).replace("E3d_xdraw_", "").replace(".json", "")
    d = json.load(open(p, encoding="utf-8"))
    recs = d if isinstance(d, list) else d.get("rows", [])
    rs = [x["ratio"] for x in recs if isinstance(x.get("ratio"), (int, float))]
    if rs:
        draw_clusters[code] = np.array(rs)
for c in ("B", "C", "F"):
    fp = os.path.join(D, "E3d_xdraw_%s.json" % c)
    if os.path.exists(fp):
        d = json.load(open(fp, encoding="utf-8"))
        rs = [x["ratio"] for x in d.get("rows", []) if isinstance(x.get("ratio"), (int, float))]
        if rs:
            draw_clusters[c] = np.array(rs)
facts = {f["id"]: f["value"] for f in json.load(open(os.path.join(D, "paper_facts.json"), encoding="utf-8"))["facts"]}
draw_clusters["A"] = np.array([facts["E3d.w%s.N%s.ratio" % (w_, n_)] for w_ in ("0.25", "0.5")
                               for n_ in ("8", "12", "20", "37", "48")])
draw_all = np.concatenate(list(draw_clusters.values()))
d_na = boot_naive(draw_all)
clusters_noK = [v for k, v in draw_clusters.items() if k != "K"]
d_cl = boot_cluster([v for k, v in draw_clusters.items() if k != "K"])
print("图级 112 组：naive CI [%.3f, %.3f] ｜ cluster(除K, %d 群) CI [%.3f, %.3f]" %
      (d_na[1], d_na[2], len(clusters_noK), d_cl[1], d_cl[2]))

# ================= E27 折算量 vs 整页量 =================
def page_ink(dxf, png, ppm=6.0):
    pdf = os.path.join(TMP, os.path.splitext(os.path.basename(png))[0] + ".pdf")
    subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "p7_render_pdf4.py")), "--dxf", dxf, "--out", pdf],
                   check=True, capture_output=True)
    import fitz
    doc = fitz.open(pdf)
    zoom = ppm * 25.4 / 72.0
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].mean(axis=2)
    doc.close()
    Image.fromarray(a.astype(np.uint8)).save(png)
    return a < 200


def page_L(dxf):
    d = ezdxf.readfile(dxf)
    L = 0.0
    for e in d.modelspace():
        t = e.dxftype()
        try:
            if t == "LINE":
                L += math.dist((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))
            elif t == "CIRCLE":
                L += 2 * math.pi * e.dxf.radius
            elif t == "ARC":
                L += e.dxf.radius * abs(math.radians(e.dxf.end_angle - e.dxf.start_angle))
            elif t == "LWPOLYLINE":
                pts = [(p[0], p[1]) for p in e.get_points("xy")]
                L += sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
                if e.closed and pts:
                    L += math.dist(pts[-1], pts[0])
        except Exception:
            continue
    return L


def radii(dxf, lo=3.0, hi=50.0):
    d = ezdxf.readfile(dxf)
    return [e.dxf.radius for e in d.modelspace() if e.dxftype() == "CIRCLE" and lo <= e.dxf.radius <= hi]


rows = []
for page in range(5):
    gt = os.path.join(D, "e1_pages", "page%d_gt.dxf" % page)
    for var, N in (("poly36", 36), ("poly_half", 36)):
        vp = os.path.join(D, "e1_pages", "page%d_%s.dxf" % (page, var))
        if not (os.path.exists(gt) and os.path.exists(vp)):
            continue
        A = page_ink(gt, os.path.join(TMP, "p%d_gt.png" % page))
        B = page_ink(vp, os.path.join(TMP, "p%d_%s.png" % (page, var)))
        H = min(A.shape[0], B.shape[0]); Wd = min(A.shape[1], B.shape[1])
        A2, B2 = A[:H, :Wd], B[:H, :Wd]
        inter = (A2 & B2).sum(); union = (A2 | B2).sum()
        iou = inter / union if union else 0.0
        dIoU_page = 100 * (1 - iou)
        Lg = page_L(gt)
        rs = radii(gt)
        # poly_half 只改 20 个圆
        used = rs if var == "poly36" else rs[:len(rs) // 2]
        w = 0.25
        d_fold = sum(2 * math.pi * r * 2 * min(r * (1 - math.cos(math.pi / N)), w) for r in used)
        dIoU_fold = 100 * d_fold / (Lg * w)
        rows.append(dict(page=page, variant=var, N=N, L_mm=round(Lg, 1), n_circles=len(used),
                         iou_page=round(float(iou), 5), dIoU_page_pct=round(float(dIoU_page), 4),
                         dIoU_folded_pct=round(float(dIoU_fold), 4),
                         ratio_page_vs_folded=round(float(dIoU_page / dIoU_fold), 3) if dIoU_fold else None))
        print("页%d %-9s 整页 ΔIoU %.3f%% ｜ 折算 %.3f%% ｜ 比值 %.2f" %
              (page, var, dIoU_page, dIoU_fold, dIoU_page / dIoU_fold if dIoU_fold else 0))

json.dump(dict(E25=dict(external=dict(naive=dict(median=n_na, ci=[lo_na, hi_na], n=int(ext_all.size)),
                                  cluster=dict(median=n_cl, ci=[lo_cl, hi_cl], groups=len(ext_clusters))),
                     drawing=dict(naive=dict(median=float(np.median(draw_all)), ci=[d_na[1], d_na[2]], n=int(draw_all.size)),
                                  cluster_noK=dict(median=d_cl[0], ci=[d_cl[1], d_cl[2]], groups=len(clusters_noK)))),
           E27=rows),
          open(os.path.join(D, "E25E27.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n写入 E25E27.json")