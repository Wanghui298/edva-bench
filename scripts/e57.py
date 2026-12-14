"""e57.py：区分 S2 的两种读法，各自测一遍（12 px/mm）。

读法 A（响应 DXF 线宽属性）：画三条 lineweight = 13/25/50 的线，各实现**按其默认路径**渲染，
    看宽度是否随属性变化。→ 回答"能不能读 DXF 里的线宽"。
读法 B（用各自主参数能否分出三档）：同一批线，但把宽度**显式告诉**实现
    （本文 --lw；PyMuPDF fixed_stroke_width），看三档能否分开。→ 回答"控制得住吗"。

测法统一为面积法（本会话已证：面积法与中位法比值 1.00–1.20，差异可忽略）。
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
TMP = os.path.join(W, "out_check", "e57")
os.makedirs(TMP, exist_ok=True)
PY = sys.executable
PPM = 12.0
LEN = 100.0
WIDTHS = (0.13, 0.25, 0.50)


def make(w):
    p = os.path.join(TMP, "lw_%.2f.dxf" % w)
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_line((10, 20), (10 + LEN, 20), dxfattribs={"lineweight": int(round(w * 100))})
    msp.add_line((10, 15), (10.01, 15), dxfattribs={"lineweight": 25})
    msp.add_line((10, 26), (10.01, 26), dxfattribs={"lineweight": 25})
    doc.saveas(p)
    return p


def render(dxf, impl, mode, w):
    """mode='attr' 按默认路径（不告诉宽度）；mode='native' 显式给宽度。"""
    if impl in ("p7_old", "p7_full"):
        script = _os.path.join(_HERE, "p7_render_pdf4.py") if impl == "p7_old" else _os.path.join(_HERE, "p7_render_full.py")
        lw = 0.25 if mode == "attr" else w
        pdf = os.path.join(TMP, "%s_%s_%.2f.pdf" % (impl, mode, w))
        if os.path.exists(pdf):
            os.remove(pdf)
        r = subprocess.run([PY, os.path.join(W, script), "--dxf", dxf, "--out", pdf, "--lw", str(lw)],
                           capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if r.returncode != 0 or not os.path.exists(pdf):
            return None
        doc = fitz.open(pdf)
        zoom = PPM * 25.4 / 72.0
        pix = doc[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
        a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].mean(axis=2)
        doc.close()
        return a
    import ezdxf.bbox as _bx
    doc = ezdxf.readfile(dxf)
    _e = _bx.extents(doc.modelspace())
    x0, y0, x1, y1 = _e.extmin.x, _e.extmin.y, _e.extmax.x, _e.extmax.y
    wid, hei = max(1.0, x1 - x0), max(1.0, y1 - y0)
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK,
                        lineweight_policy=LineweightPolicy.ABSOLUTE, lineweight_scaling=1.0)
    if impl == "mupdf":
        be = PyMuPdfBackend()
        Frontend(RenderContext(doc), be, config=cfg).draw_layout(doc.modelspace(), finalize=True)
        st = Settings(fit_page=True, scale=1.0)
        if mode == "native":
            st = Settings(fit_page=True, scale=1.0, fixed_stroke_width=w)
        data = be.get_pdf_bytes(Page(width=wid, height=hei), settings=st)
        pdf = os.path.join(TMP, "mu_%s_%.2f.pdf" % (mode, w))
        open(pdf, "wb").write(data)
        dd = fitz.open(pdf)
        zoom = PPM * 25.4 / 72.0
        pix = dd[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
        a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].mean(axis=2)
        dd.close()
        return a
    dpi = PPM * 25.4
    fig = plt.figure(figsize=(wid / 25.4, hei / 25.4), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_axis_off()
    Frontend(RenderContext(doc), MatplotlibBackend(ax, adjust_figure=False), config=cfg).draw_layout(
        doc.modelspace(), finalize=True)
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1)
    png = os.path.join(TMP, "mpl_%s_%.2f.png" % (mode, w))
    fig.savefig(png, dpi=dpi, facecolor="white"); plt.close(fig)
    return np.array(Image.open(png).convert("L"), dtype=float)


def width_mm(a):
    if a is None:
        return None
    ink = int((a < 200).sum())
    return round(ink / (LEN * PPM) / PPM, 3) if ink else 0.0


out = {"ppm": PPM, "attr": {}, "native": {}}
print("=== 读法 A：响应 DXF 线宽属性（各实现默认路径）===")
for impl in ("p7_old", "p7_full", "mpl", "mupdf"):
    vals = [width_mm(render(make(w), impl, "attr", w)) for w in WIDTHS]
    out["attr"][impl] = vals
    print("  %-8s 0.13/0.25/0.50 → %s mm ｜ 是否随属性变化：%s"
          % (impl, vals, "是" if len({round(v, 2) for v in vals if v}) == 3 else "否/部分"))

print("\n=== 读法 B：用各自主参数显式给宽度 ===")
for impl in ("p7_old", "p7_full", "mpl", "mupdf"):
    vals = [width_mm(render(make(w), impl, "native", w)) for w in WIDTHS]
    out["native"][impl] = vals
    print("  %-8s 0.13/0.25/0.50 → %s mm ｜ 三档可分：%s"
          % (impl, vals, "是" if len({round(v, 2) for v in vals if v}) == 3 else "否"))

json.dump(out, open(os.path.join(D, "E57_s2_two_readings.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E57_s2_two_readings.json")