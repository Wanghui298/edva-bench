"""E49c.py：第三方后端图元覆盖（修正版）——matplotlib 用与主链一致的 Configuration，mupdf 用 layout.Page。

三后端：
  A p7_render_pdf4.py（本文渲染器）
  B ezdxf + matplotlib Agg（Configuration: 白底黑线）
  C ezdxf + PyMuPDF（PyMuPdfBackend.get_pdf_bytes(Page(...), settings=Settings(fixed_stroke_width=...))）
"""
import json
import os
import subprocess
import sys

import numpy as np

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import ezdxf
from ezdxf.addons.drawing import RenderContext, Frontend
from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy, ColorPolicy
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
from ezdxf.addons.drawing.pymupdf import PyMuPdfBackend
from ezdxf.addons.drawing.layout import Page, Settings
import fitz

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)




W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
TMP = os.path.join(W, "out_check", "e49")
os.makedirs(TMP, exist_ok=True)
PY = sys.executable
PPM = 6.0
MM = 25.0
KINDS = ["LINE", "CIRCLE", "ARC", "SPLINE", "ELLIPSE", "HATCH", "INSERT"]


def fx(kind):
    return os.path.join(TMP, "%s.dxf" % kind)


def count_ink_from_gray(a):
    return int((a < 200).sum())


def p7_ink(kind):
    pdf = os.path.join(TMP, "%s_p7c.pdf" % kind)
    if os.path.exists(pdf):
        os.remove(pdf)
    r = subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "p7_render_pdf4.py")), "--dxf", fx(kind), "--out", pdf],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if r.returncode != 0 or not os.path.exists(pdf):
        return 0
    doc = fitz.open(pdf)
    zoom = PPM * 25.4 / 72.0
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].mean(axis=2)
    doc.close()
    return count_ink_from_gray(a)


def mpl_ink(kind):
    doc = ezdxf.readfile(fx(kind))
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)
    dpi = PPM * 25.4
    fig = plt.figure(figsize=(MM / 25.4, MM / 25.4), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(doc.modelspace(), finalize=True)
    ax.set_xlim(0, MM)
    ax.set_ylim(0, MM)
    png = os.path.join(TMP, "%s_mplc.png" % kind)
    fig.savefig(png, dpi=dpi, facecolor="white")
    plt.close(fig)
    from PIL import Image
    return count_ink_from_gray(np.array(Image.open(png).convert("L")))


def mupdf_ink(kind):
    doc = ezdxf.readfile(fx(kind))
    be = PyMuPdfBackend()
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)
    Frontend(RenderContext(doc), be, config=cfg).draw_layout(doc.modelspace(), finalize=True)
    page = Page(width=MM, height=MM)
    data = be.get_pdf_bytes(page, settings=Settings(fit_page=True, scale=1.0))
    pdf = os.path.join(TMP, "%s_muc.pdf" % kind)
    open(pdf, "wb").write(data)
    d2 = fitz.open(pdf)
    zoom = PPM * 25.4 / 72.0
    pix = d2[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].mean(axis=2)
    d2.close()
    return count_ink_from_gray(a)


print("=== 图元覆盖（墨迹像素；<20 视为整类丢失）===")
res = {}
for kind in KINDS:
    if not os.path.exists(fx(kind)):
        print("  缺 fixture:", kind)
        continue
    row = {}
    for name, fn in (("p7", p7_ink), ("matplotlib", mpl_ink), ("mupdf", mupdf_ink)):
        try:
            row[name] = fn(kind)
        except Exception as e:
            row[name] = "ERR:%s" % type(e).__name__
    res[kind] = row
    print("  %-8s p7=%-6s matplotlib=%-6s mupdf=%-6s" % (kind, row["p7"], row["matplotlib"], row["mupdf"]))

lost = {be: [k for k in res if not isinstance(res[k][be], str) and res[k][be] < 20]
        for be in ("p7", "matplotlib", "mupdf")}
print("\n=== 整类丢失 ===")
for be, ks in lost.items():
    print("  %-11s %d 类：%s" % (be, len(ks), ks))

json.dump(dict(coverage=res, lost=lost), open(os.path.join(D, "E49_backend_coverage.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E49_backend_coverage.json")