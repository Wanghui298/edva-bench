"""e9_metric_compare.py：在同一批合成页上比较像素指标与对象级指标的区分度（直绘版）。

不依赖 ezdxf 绘图后端，直接把实体画到 matplotlib 画布上：
  · 页级 IoU（像素，墨迹掩膜）
  · PSNR（dB，灰度）
  · 实例级 IoU 均值（简化的 HIoU 口径：逐对象配对后算掩膜 IoU）
"""
import argparse
import json
import math
import os

import ezdxf
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Arc as MplArc, Circle as MplCircle, Ellipse as MplEllipse, Polygon

DPI = 152.4          # 6 px/mm
W_MM, H_MM = 420.0, 297.0
LW_MM = 0.25         # 统一笔宽


def _lw_pt(mm):
    return max(0.4, mm * 6.0 * 72.0 / DPI)


def render(dxf_path, out_png):
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()
    fig = plt.figure(figsize=(W_MM / 25.4, H_MM / 25.4), dpi=DPI)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W_MM)
    ax.set_ylim(0, H_MM)
    ax.set_aspect("equal")
    ax.set_axis_off()
    ax.set_facecolor("white")
    kw = dict(color="black", linewidth=_lw_pt(LW_MM), fill=False)

    for e in msp:
        t = e.dxftype()
        try:
            if t == "CIRCLE":
                c = e.dxf.center
                ax.add_patch(MplCircle((c.x, c.y), e.dxf.radius, **kw))
            elif t == "ARC":
                c = e.dxf.center
                ax.add_patch(MplArc((c.x, c.y), 2 * e.dxf.radius, 2 * e.dxf.radius,
                                    theta1=e.dxf.start_angle, theta2=e.dxf.end_angle, **kw))
            elif t == "LINE":
                s, en = e.dxf.start, e.dxf.end
                ax.plot([s.x, en.x], [s.y, en.y], color="black", linewidth=_lw_pt(LW_MM))
            elif t == "LWPOLYLINE":
                pts = [(p[0], p[1]) for p in e.get_points()]
                if e.closed:
                    ax.add_patch(Polygon(pts, closed=True, **kw))
                else:
                    xs, ys = zip(*pts)
                    ax.plot(xs, ys, color="black", linewidth=_lw_pt(LW_MM))
            elif t == "ELLIPSE":
                c = e.dxf.center
                major = e.dxf.major_axis
                rx = math.hypot(major.x, major.y)
                ry = rx * e.dxf.ratio
                ang = math.degrees(math.atan2(major.y, major.x))
                ax.add_patch(MplEllipse((c.x, c.y), 2 * rx, 2 * ry, angle=ang, **kw))
            elif t == "SPLINE":
                pts = [(p[0], p[1]) for p in e.control_points]
                if len(pts) > 2:
                    xs, ys = zip(*pts)
                    ax.plot(xs, ys, color="black", linewidth=_lw_pt(LW_MM))
            elif t == "INSERT":
                # 展开一层块引用
                blk = e.dxf.name
                for be in doc.blocks[blk]:
                    if be.dxftype() == "CIRCLE":
                        c = be.dxf.center
                        ax.add_patch(MplCircle((e.dxf.insert.x + c.x, e.dxf.insert.y + c.y),
                                               be.dxf.radius, **kw))
                    elif be.dxftype() == "LINE":
                        s, en = be.dxf.start, be.dxf.end
                        ax.plot([e.dxf.insert.x + s.x, e.dxf.insert.x + en.x],
                                [e.dxf.insert.y + s.y, e.dxf.insert.y + en.y],
                                color="black", linewidth=_lw_pt(LW_MM))
        except Exception:
            continue

    fig.savefig(out_png, dpi=DPI, facecolor="white")
    plt.close(fig)
    return out_png


def load_gray(png):
    from PIL import Image
    return np.asarray(Image.open(png).convert("L"), dtype=np.float32)


def page_iou(a, b):
    ma, mb = a < 200, b < 200
    u = np.logical_or(ma, mb).sum()
    return float(np.logical_and(ma, mb).sum() / u) if u else 1.0


def psnr(a, b):
    mse = float(np.mean((a - b) ** 2))
    return 99.0 if mse == 0 else float(10 * np.log10(255.0 ** 2 / mse))


def instance_iou(gt_dxf, var_dxf):
    g = ezdxf.readfile(gt_dxf).modelspace()
    v = ezdxf.readfile(var_dxf).modelspace()
    gcir = [(e.dxf.center.x, e.dxf.center.y, e.dxf.radius) for e in g if e.dxftype() == "CIRCLE"]
    vpoly = []
    for e in v:
        if e.dxftype() == "LWPOLYLINE" and e.closed:
            pts = [(p[0], p[1]) for p in e.get_points()]
            if len(pts) >= 8:
                cx = sum(p[0] for p in pts) / len(pts)
                cy = sum(p[1] for p in pts) / len(pts)
                rad = float(np.mean([math.hypot(p[0] - cx, p[1] - cy) for p in pts]))
                vpoly.append((cx, cy, rad))
    if not gcir:
        return None
    n = 36
    ratio = (n / (2 * math.pi)) * math.sin(2 * math.pi / n)
    vals = []
    for (gx, gy, gr) in gcir:
        if not vpoly:
            vals.append(0.0)
            continue
        best = min(vpoly, key=lambda p: (p[0] - gx) ** 2 + (p[1] - gy) ** 2)
        if math.hypot(best[0] - gx, best[1] - gy) > 1.0:
            vals.append(0.0)
            continue
        r = min(gr, best[2])
        inter = ratio * math.pi * r * r
        union = math.pi * gr * gr + math.pi * best[2] ** 2 - inter
        vals.append(inter / union if union > 0 else 0.0)
    return float(np.mean(vals)) if vals else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="paper_data/e1_pages")
    ap.add_argument("--out", default="paper_data/E9_metric_compare.json")
    ap.add_argument("--tmp", default="out_check/e9_render")
    a = ap.parse_args()
    os.makedirs(a.tmp, exist_ok=True)

    rows = []
    for p in range(1, 6):
        gt = os.path.join(a.dir, "page%d_gt.dxf" % p)
        if not os.path.exists(gt):
            continue
        gpng = os.path.join(a.tmp, "p%d_gt.png" % p)
        render(gt, gpng)
        A = load_gray(gpng)
        for var in ("poly36", "poly_half", "drop", "arc2line"):
            vp = os.path.join(a.dir, "page%d_%s.dxf" % (p, var))
            if not os.path.exists(vp):
                continue
            vpng = os.path.join(a.tmp, "p%d_%s.png" % (p, var))
            render(vp, vpng)
            B = load_gray(vpng)
            r = dict(page=p, variant=var, page_iou=round(page_iou(A, B), 4),
                     psnr_db=round(psnr(A, B), 2), ink_a=int((A < 200).sum()), ink_b=int((B < 200).sum()))
            if var in ("poly36", "poly_half"):
                ii = instance_iou(gt, vp)
                r["instance_iou"] = None if ii is None else round(ii, 4)
            rows.append(r)
    json.dump(rows, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    import collections
    agg = collections.defaultdict(list)
    for r in rows:
        agg[r["variant"]].append(r)
    print("%-10s %-9s %-8s %-9s %s" % ("变体", "页IoU", "PSNR", "实例IoU", "墨迹(gt/变体)"))
    for v in ("poly36", "poly_half", "drop", "arc2line"):
        rs = agg.get(v, [])
        if not rs:
            continue
        ii = [x["instance_iou"] for x in rs if x.get("instance_iou") is not None]
        print("%-10s %-9.4f %-8.2f %-9s %d/%d" % (
            v, np.mean([x["page_iou"] for x in rs]), np.mean([x["psnr_db"] for x in rs]),
            ("%.4f" % np.mean(ii)) if ii else "—",
            np.mean([x["ink_a"] for x in rs]), np.mean([x["ink_b"] for x in rs])))
    print("写入", a.out)


if __name__ == "__main__":
    main()
