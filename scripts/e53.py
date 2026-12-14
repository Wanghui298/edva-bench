"""E53.py：四个实现（旧 p7 / 新 p7full / matplotlib / PyMuPDF）× 五步协议，两种分辨率。

判据
  S1：7 类图元各单独成页，墨迹 ≥20 px 记为画出；统计丢失类数。
  S2：0.13/0.25/0.50 mm 三档线，有效宽度 = 墨迹面积/线长/ppm；三档互不相同即通过。
  S3：3 层嵌套块 vs 手工展开版，整页 IoU ≥0.98 即"展开到底"。
  S4：5 页真值 × 4 变体，整页 ΔIoU；阈值为 0.5% 时是否检出。
  S5：3/6/12 px/mm 的 ΔIoU 波动（只上报，不设通过线）。
"""
import concurrent.futures as cf
import json
import os
import subprocess
import sys

import numpy as np
import ezdxf
import fitz
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from ezdxf.addons.drawing import RenderContext, Frontend
from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy, ColorPolicy, LineweightPolicy
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
from ezdxf.addons.drawing.pymupdf import PyMuPdfBackend
from ezdxf.addons.drawing.layout import Page, Settings
from PIL import Image

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)




W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
TMP = os.path.join(W, "out_check", "e53")
os.makedirs(TMP, exist_ok=True)
PY = sys.executable
IMPLS = ("p7_old", "p7_full", "mpl", "mupdf")
KINDS = ["LINE", "CIRCLE", "ARC", "SPLINE", "ELLIPSE", "HATCH", "INSERT"]
LEN = 100.0


def render(dxf, impl, ppm=6.0, lw_mm=0.25):
    if impl in ("p7_old", "p7_full"):
        script = _os.path.join(_HERE, "p7_render_pdf4.py") if impl == "p7_old" else _os.path.join(_HERE, "p7_render_full.py")
        tag = "%s_%s_%.0f_%.2f" % (impl, os.path.basename(dxf).replace(".dxf", ""), ppm, lw_mm)
        pdf = os.path.join(TMP, tag + ".pdf")
        if os.path.exists(pdf):
            os.remove(pdf)
        r = subprocess.run([PY, os.path.join(W, script), "--dxf", dxf, "--out", pdf, "--lw", str(lw_mm)],
                           capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if r.returncode != 0 or not os.path.exists(pdf):
            return None
        doc = fitz.open(pdf)
        zoom = ppm * 25.4 / 72.0
        pix = doc[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
        a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].mean(axis=2)
        doc.close()
        return a
    doc = ezdxf.readfile(dxf)
    try:
        x0, y0, x1, y1 = doc.bbox.extmin.x, doc.bbox.extmin.y, doc.bbox.extmax.x, doc.bbox.extmax.y
    except Exception:
        x0, y0, x1, y1 = 0, 0, 420, 320
    wid, hei = max(1.0, x1 - x0), max(1.0, y1 - y0)
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK,
                        lineweight_policy=LineweightPolicy.ABSOLUTE, lineweight_scaling=1.0)
    if impl == "mupdf":
        be = PyMuPdfBackend()
        Frontend(RenderContext(doc), be, config=cfg).draw_layout(doc.modelspace(), finalize=True)
        data = be.get_pdf_bytes(Page(width=wid, height=hei),
                                settings=Settings(fit_page=True, scale=1.0, fixed_stroke_width=lw_mm))
        pdf = os.path.join(TMP, "mu_%s.pdf" % os.path.basename(dxf))
        open(pdf, "wb").write(data)
        dd = fitz.open(pdf)
        zoom = ppm * 25.4 / 72.0
        pix = dd[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
        a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].mean(axis=2)
        dd.close()
        return a
    dpi = ppm * 25.4
    fig = plt.figure(figsize=(wid / 25.4, hei / 25.4), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_axis_off()
    Frontend(RenderContext(doc), MatplotlibBackend(ax, adjust_figure=False), config=cfg).draw_layout(
        doc.modelspace(), finalize=True)
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1)
    png = os.path.join(TMP, "mpl_%s_%.0f.png" % (os.path.basename(dxf).replace(".dxf", ""), ppm))
    fig.savefig(png, dpi=dpi, facecolor="white"); plt.close(fig)
    return np.array(Image.open(png).convert("L"), dtype=float)


def iou(a, b):
    if a is None or b is None:
        return None
    h = min(a.shape[0], b.shape[0]); w = min(a.shape[1], b.shape[1])
    A, B = a[:h, :w] < 200, b[:h, :w] < 200
    u = (A | B).sum()
    return float((A & B).sum() / u) if u else None


def ink(a):
    return int((a < 200).sum()) if a is not None else 0


results = {}
for ppm in (6.0, 12.0):
    tag = "%.0f" % ppm
    results[tag] = {"S1": {}, "S2": {}, "S3": {}, "S4": {}, "S5": {}}
    print("\n########## %d px/mm ##########" % ppm)

    # S1
    print("=== S1 图元覆盖（%d px/mm）===" % ppm)
    for impl in IMPLS:
        lost = []
        for kind in KINDS:
            fx = os.path.join(W, "out_check", "e49", "%s.dxf" % kind)
            if not os.path.exists(fx):
                continue
            try:
                v = ink(render(fx, impl, ppm))
            except Exception:
                v = 0
            if v < 20:
                lost.append(kind)
        results[tag]["S1"][impl] = dict(lost=lost, n_covered=len(KINDS) - len(lost), total=len(KINDS))
        print("  %-8s 覆盖 %d/%d ｜ 丢失 %s" % (impl, len(KINDS) - len(lost), len(KINDS), lost or "无"))

    # S2
    print("=== S2 线宽三档（%d px/mm）===" % ppm)
    for impl in IMPLS:
        vals = []
        for w in (0.13, 0.25, 0.50):
            p = os.path.join(TMP, "lw_%.2f.dxf" % w)
            if not os.path.exists(p):
                doc = ezdxf.new("R2010")
                doc.modelspace().add_line((10, 20), (10 + LEN, 20), dxfattribs={"lineweight": int(round(w * 100))})
                doc.saveas(p)
            a = render(p, impl, ppm, lw_mm=w)
            n = ink(a) if a is not None else 0
            eff = (n / (LEN * ppm) / ppm) if n else None
            vals.append(None if eff is None else round(eff, 3))
        distinct = len({round(v, 2) for v in vals if v is not None})
        results[tag]["S2"][impl] = dict(values=vals, distinct_tiers=distinct, passed=bool(distinct == 3))
        print("  %-8s 0.13/0.25/0.50 = %s ｜ 可分 %d 档 ｜ %s"
              % (impl, vals, distinct, "通过" if distinct == 3 else "不通过"))

    # S3
    print("=== S3 嵌套块（%d px/mm）===" % ppm)
    nested = os.path.join(TMP, "nested.dxf")
    flat = os.path.join(TMP, "flat.dxf")
    if not os.path.exists(nested):
        doc = ezdxf.new("R2010")
        b3 = doc.blocks.new("L3"); b3.add_lwpolyline([(0, 0), (10, 0), (10, 10), (0, 10)], close=True)
        b2 = doc.blocks.new("L2"); b2.add_blockref("L3", (0, 0))
        b1 = doc.blocks.new("L1"); b1.add_blockref("L2", (0, 0))
        for i in range(3):
            doc.modelspace().add_blockref("L1", (20 * i, 0))
        doc.saveas(nested)
    if not os.path.exists(flat):
        doc = ezdxf.new("R2010")
        for i in range(3):
            x = 20 * i
            doc.modelspace().add_lwpolyline([(x, 0), (x + 10, 0), (x + 10, 10), (x, 10)], close=True)
        doc.saveas(flat)
    for impl in IMPLS:
        i_ = iou(render(nested, impl, ppm), render(flat, impl, ppm))
        ok = bool(i_ is not None and i_ >= 0.98)
        results[tag]["S3"][impl] = dict(iou=None if i_ is None else round(i_, 4), passed=ok)
        print("  %-8s IoU %s ｜ %s" % (impl, ("%.4f" % i_) if i_ is not None else "—",
                                       "通过" if ok else "不通过"))

    # S4
    print("=== S4 已知答案（%d px/mm，5 页 × 4 变体）===" % ppm)
    for impl in IMPLS:
        per = {}
        for var in ("poly36", "poly_half", "drop", "arc2line"):
            vals = []
            for pi in range(5):
                gt = os.path.join(D, "e1_pages", "page%d_gt.dxf" % pi)
                vp = os.path.join(D, "e1_pages", "page%d_%s.dxf" % (pi, var))
                if not (os.path.exists(gt) and os.path.exists(vp)):
                    continue
                try:
                    i_ = iou(render(gt, impl, ppm), render(vp, impl, ppm))
                except Exception:
                    i_ = None
                if i_ is not None:
                    vals.append(round(100 * (1 - i_), 3))
            if vals:
                per[var] = dict(median=float(np.median(vals)), detected=bool(np.median(vals) >= 0.5))
        results[tag]["S4"][impl] = per
        print("  %-8s %s" % (impl, {k: ("%.3f%%%s" % (v["median"], "检出" if v["detected"] else "未检出"))
                                    for k, v in per.items()}))

    # S5
    print("=== S5 分辨率敏感度（page0 poly36，%d px/mm 口径下同表）===" % ppm)
    gt0 = os.path.join(D, "e1_pages", "page0_gt.dxf")
    vp0 = os.path.join(D, "e1_pages", "page0_poly36.dxf")
    for impl in IMPLS:
        v = results["6"]["S5"].get(impl)
        if v is None:
            vals5 = {}
            for p in (3.0, 6.0, 12.0):
                try:
                    i_ = iou(render(gt0, impl, p), render(vp0, impl, p))
                except Exception:
                    i_ = None
                vals5["%.0f" % p] = None if i_ is None else round(100 * (1 - i_), 3)
            arr = [x for x in vals5.values() if x is not None]
            fl = (100 * (max(arr) - min(arr)) / max(arr)) if len(arr) >= 2 else None
            results["6"]["S5"][impl] = dict(by_ppm=vals5, fluctuation=round(fl, 1) if fl else None)
    for impl in IMPLS:
        print("  %-8s %s ｜ 波动 %s%%" % (impl, results["6"]["S5"][impl]["by_ppm"],
                                          results["6"]["S5"][impl]["fluctuation"]))

json.dump(results, open(os.path.join(D, "E53_full_renderer.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E53_full_renderer.json")