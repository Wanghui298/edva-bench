"""e56.py：笔宽权威表——同一口径、两种测法、两档分辨率、四台实现。

为什么要有这个脚本：正文表 12（沿法向采样、中位笔画高）与 4.2 的 κ 闭环（墨迹面积÷线长）
给出过相差 4 倍的 0.13 mm 有效宽度。本脚本把两种测法放在**同一批渲染结果**上同时算，
把差异定位到"测法"，而不是"数据"。

测法 A（面积法，主口径）：有效宽度 = 墨迹像素数 ÷ 线长(px) ÷ ppm
测法 B（中位法，复现表 12）：取线中段的竖直扫描列，量连续墨迹高度，取中位
"""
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
TMP = os.path.join(W, "out_check", "e56")
os.makedirs(TMP, exist_ok=True)
PY = sys.executable
LEN = 100.0
WIDTHS = (0.13, 0.25, 0.50)
PPMS = (6.0, 12.0)
IMPLS = ("p7_old", "p7_full", "mpl", "mupdf")


def make(w_mm):
    p = os.path.join(TMP, "line_%.2f.dxf" % w_mm)
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_line((10, 20), (10 + LEN, 20), dxfattribs={"lineweight": int(round(w_mm * 100))})
    msp.add_line((10, 15), (10.01, 15), dxfattribs={"lineweight": 25})
    msp.add_line((10, 26), (10.01, 26), dxfattribs={"lineweight": 25})
    doc.saveas(p)
    return p


def render(dxf, impl, ppm, lw_mm):
    if impl in ("p7_old", "p7_full"):
        script = _os.path.join(_HERE, "p7_render_pdf4.py") if impl == "p7_old" else _os.path.join(_HERE, "p7_render_full.py")
        pdf = os.path.join(TMP, "%s_%.0f_%.2f.pdf" % (impl, ppm, lw_mm))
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
        x0, y0, x1, y1 = 0, 0, 120, 30
    wid, hei = max(1.0, x1 - x0), max(1.0, y1 - y0)
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK,
                        lineweight_policy=LineweightPolicy.ABSOLUTE, lineweight_scaling=1.0)
    if impl == "mupdf":
        be = PyMuPdfBackend()
        Frontend(RenderContext(doc), be, config=cfg).draw_layout(doc.modelspace(), finalize=True)
        data = be.get_pdf_bytes(Page(width=wid, height=hei),
                                settings=Settings(fit_page=True, scale=1.0, fixed_stroke_width=lw_mm))
        pdf = os.path.join(TMP, "mu_%.0f_%.2f.pdf" % (ppm, lw_mm))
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
    png = os.path.join(TMP, "mpl_%.0f_%.2f.png" % (ppm, lw_mm))
    fig.savefig(png, dpi=dpi, facecolor="white"); plt.close(fig)
    return np.array(Image.open(png).convert("L"), dtype=float)


def width_area(a, ppm):
    if a is None:
        return None
    ink = int((a < 200).sum())
    return ink / (LEN * ppm) / ppm if ink else 0.0


def width_median(a, ppm):
    """中位法：在线的中段取若干列，量每列连续墨迹高度（最大的那段），取中位。"""
    if a is None:
        return None
    dark = a < 200
    cols = range(int(dark.shape[1] * 0.3), int(dark.shape[1] * 0.7), max(1, dark.shape[1] // 40))
    hs = []
    for c in cols:
        col = dark[:, c]
        best = cur = 0
        for v in col:
            cur = cur + 1 if v else 0
            best = max(best, cur)
        if best:
            hs.append(best / ppm)
    return float(np.median(hs)) if hs else 0.0


out = {}
print("=== 笔宽权威表（两种测法，同一批渲染）===")
for ppm in PPMS:
    tag = "%.0f" % ppm
    out[tag] = {}
    for impl in IMPLS:
        out[tag][impl] = {}
        for w in WIDTHS:
            p = make(w)
            a = render(p, impl, ppm, w)
            wa, wm = width_area(a, ppm), width_median(a, ppm)
            out[tag][impl]["%.2f" % w] = dict(area_mm=None if wa is None else round(wa, 3),
                                              median_mm=None if wm is None else round(wm, 3))
        row = out[tag][impl]
        print("  %2.0f px/mm %-8s 面积法 %s ｜ 中位法 %s"
              % (ppm, impl, [row["%.2f" % w]["area_mm"] for w in WIDTHS],
                 [row["%.2f" % w]["median_mm"] for w in WIDTHS]))

# 两种测法的系统性差异（同一条线）
print("\n=== 两种测法之差（面积法 ÷ 中位法，>1 表示面积法测得更宽）===")
for ppm in PPMS:
    for impl in IMPLS:
        rs = []
        for w in WIDTHS:
            d = out["%.0f" % ppm][impl]["%.2f" % w]
            if d["area_mm"] and d["median_mm"]:
                rs.append(d["area_mm"] / d["median_mm"])
        if rs:
            print("  %2.0f px/mm %-8s %s（均值 %.2f）" % (ppm, impl, [round(r, 2) for r in rs], float(np.mean(rs))))

json.dump(out, open(os.path.join(D, "E56_width_table.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E56_width_table.json")