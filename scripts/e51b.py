"""E51b.py：修正版——S1 把"渲染失败"计为丢失；S2 改用几何等价测试（同高度实心长条）。

S2 改造理由：DXF lineweight 各实现解释不一，直接测线宽会把"是否遵循 lineweight"混进来。
改为同一 0.13/0.25/0.50 mm 高的实心长条（几何相同），量各实现光栅化后的墨迹高度——
这才是可比的"S2 线宽映射"对照。
"""
import json
import os
import subprocess
import sys

import numpy as np
import fitz
import ezdxf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from ezdxf.addons.drawing import RenderContext, Frontend
from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy, ColorPolicy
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
TMP = os.path.join(W, "out_check", "e51")
os.makedirs(TMP, exist_ok=True)
PY = sys.executable
IMPLS = ("p7", "mpl", "mupdf")
CFG = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)


def render_gray(dxf, impl, ppm=6.0):
    if impl == "p7":
        pdf = os.path.join(TMP, "r_p7.pdf")
        if os.path.exists(pdf):
            os.remove(pdf)
        r = subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "p7_render_pdf4.py")), "--dxf", dxf, "--out", pdf],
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
    if impl == "mupdf":
        be = PyMuPdfBackend()
        Frontend(RenderContext(doc), be, config=CFG).draw_layout(doc.modelspace(), finalize=True)
        data = be.get_pdf_bytes(Page(width=wid, height=hei), settings=Settings(fit_page=True, scale=1.0))
        pdf = os.path.join(TMP, "r_mu.pdf")
        open(pdf, "wb").write(data)
        dd = fitz.open(pdf)
        zoom = ppm * 25.4 / 72.0
        pix = dd[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
        a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].mean(axis=2)
        dd.close()
        return a
    dpi = ppm * 25.4
    fig = plt.figure(figsize=(wid / 25.4, hei / 25.4), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    Frontend(RenderContext(doc), MatplotlibBackend(ax, adjust_figure=False), config=CFG).draw_layout(
        doc.modelspace(), finalize=True)
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1)
    png = os.path.join(TMP, "r_mpl.png")
    fig.savefig(png, dpi=dpi, facecolor="white")
    plt.close(fig)
    return np.array(Image.open(png).convert("L"), dtype=float)


def ink(a):
    return int((a < 200).sum()) if a is not None else None


def iou(a, b):
    if a is None or b is None:
        return None
    h = min(a.shape[0], b.shape[0]); w = min(a.shape[1], b.shape[1])
    A, B = a[:h, :w] < 200, b[:h, :w] < 200
    u = (A | B).sum()
    return float((A & B).sum() / u) if u else None


# ---------- S1 ----------
KINDS = ["LINE", "CIRCLE", "ARC", "SPLINE", "ELLIPSE", "HATCH", "INSERT"]
s1 = {i: {} for i in IMPLS}
for kind in KINDS:
    fx = os.path.join(W, "out_check", "e49", "%s.dxf" % kind)
    if not os.path.exists(fx):
        continue
    for impl in IMPLS:
        try:
            v = ink(render_gray(fx, impl))
            s1[impl][kind] = v
        except Exception as e:
            s1[impl][kind] = "ERR:%s" % type(e).__name__
lost = {i: [k for k in KINDS if not (isinstance(s1[i].get(k), int) and s1[i][k] >= 20)] for i in IMPLS}
print("=== S1 图元覆盖（丢失 = 墨迹<20 或渲染失败）===")
for i in IMPLS:
    print("  %-6s 丢失 %d 类：%s" % (i, len(lost[i]), lost[i]))

# ---------- S2（几何等价：实心长条） ----------
def bar_dxf(path, h_mm):
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    x0, x1, cy = 5.0, 20.0, 12.5
    msp.add_lwpolyline([(x0, cy - h_mm / 2), (x1, cy - h_mm / 2),
                        (x1, cy + h_mm / 2), (x0, cy + h_mm / 2)], close=True)
    msp.add_solid([(x0, cy - h_mm / 2), (x0, cy + h_mm / 2),
                   (x1, cy - h_mm / 2), (x1, cy + h_mm / 2)])
    doc.saveas(path)


def bar_height(a, ppm=6.0):
    if a is None:
        return None
    m = a < 200
    cols = m[:, int(m.shape[1] * 0.35):int(m.shape[1] * 0.65)]
    hs = cols.sum(axis=0)
    hs = hs[hs > 0]
    return float(np.median(hs)) if hs.size else 0.0


print("\n=== S2 线宽映射（几何等价：实心长条墨迹高度）===")
s2 = {}
for h_mm in (0.13, 0.25, 0.50):
    p = os.path.join(TMP, "bar_%.2f.dxf" % h_mm)
    if not os.path.exists(p):
        bar_dxf(p, h_mm)
    row = {}
    for impl in IMPLS:
        a = render_gray(p, impl)
        px = bar_height(a)
        row[impl] = dict(px=px, eff_mm=(px / 6.0) if px is not None else None,
                         ratio=((px / 6.0) / h_mm) if px else None)
        print("  %.2f mm ｜ %-6s 墨迹 %s px → %s mm（%s×）" %
              (h_mm, impl, ("%.1f" % px) if px is not None else "—",
               ("%.3f" % (px / 6.0)) if px is not None else "—",
               ("%.2f" % (px / 6.0 / h_mm)) if px else "—"))
    s2["%.2f" % h_mm] = row

# ---------- S4 ----------
print("\n=== S4 已知答案：同一批退化在三个实现下的读数 ===")
s4 = {}
for pi in range(3):
    gt = os.path.join(D, "e1_pages", "page%d_gt.dxf" % pi)
    if not os.path.exists(gt):
        continue
    for var in ("poly36", "drop", "arc2line"):
        vp = os.path.join(D, "e1_pages", "page%d_%s.dxf" % (pi, var))
        if not os.path.exists(vp):
            continue
        for impl in IMPLS:
            try:
                i_ = iou(render_gray(gt, impl), render_gray(vp, impl))
            except Exception:
                i_ = None
            s4.setdefault(impl, {}).setdefault(var, []).append(
                None if i_ is None else round(100 * (1 - i_), 3))
for impl in IMPLS:
    for var in ("poly36", "drop", "arc2line"):
        vals = [v for v in s4.get(impl, {}).get(var, []) if v is not None]
        if vals:
            print("  %-6s %-9s ΔIoU 中位 %.3f%%（%d 页）" % (impl, var, float(np.median(vals)), len(vals)))

json.dump(dict(S1=s1, S1_lost=lost, S2=s2, S4=s4),
          open(os.path.join(D, "E51_protocol_vs_implementations.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E51_protocol_vs_implementations.json")