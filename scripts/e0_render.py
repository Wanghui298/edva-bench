"""E0 渲染：同一份 DXF，用三个独立实现渲染成 PNG（同一 ppm、同一线宽口径）。

实现：
  R0  ours      ：p7_render_pdf4.py（我们自己写的那套）
  R1  ezdxf-mpl ：ezdxf.addons.drawing + matplotlib 后端
  R2  ezdxf-pdf ：ezdxf.addons.drawing + PyMuPDF 后端

用法：
  python e0_render.py --dxf out_check/e0/fixture.dxf --outdir out_check/e0 --ppm 6
"""
import argparse
import json
import os
import subprocess
import sys

import ezdxf
from ezdxf.addons.drawing import Frontend, RenderContext, layout, config
from ezdxf.addons.drawing.config import Configuration, ColorPolicy, BackgroundPolicy

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)




CFG = Configuration(
    background_policy=BackgroundPolicy.WHITE,
    color_policy=ColorPolicy.BLACK,
    lineweight_scaling=1.0,
)


def render_ours(dxf, out_png, ppm):
    import tempfile
    pdf = os.path.join(tempfile.gettempdir(), "_e0_ours.pdf")
    subprocess.run([sys.executable, _os.path.join(_HERE, "p7_render_pdf4.py"), "--dxf", dxf, "--out", pdf],
                   check=True, capture_output=True)
    import fitz
    d = fitz.open(pdf)
    pg = d[0]
    zoom = ppm * 25.4 / 72.0
    pix = pg.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
    pix.save(out_png)
    d.close()
    return out_png


def _render_with(backend_name, dxf, out_png, ppm):
    doc = ezdxf.readfile(dxf)
    msp = doc.modelspace()
    backend_mod = __import__("ezdxf.addons.drawing." + backend_name, fromlist=["*"])
    if backend_name == "matplotlib":
        from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
        import matplotlib.pyplot as plt
        fig = plt.figure(figsize=(12, 8), dpi=ppm * 25.4)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_axis_off()
        ctx = RenderContext(doc)
        Frontend(ctx, MatplotlibBackend(ax), config=CFG).draw_layout(msp, finalize=True)
        fig.savefig(out_png, dpi=ppm * 25.4, facecolor="white")
        plt.close(fig)
        return out_png
    if backend_name == "pymupdf":
        from ezdxf.addons.drawing.pymupdf import PyMuPdfRenderBackend
        page = layout.Page(200.0, 100.0, layout.Units.mm, margins=layout.Margins.all(0))
        settings = layout.Settings(fit_page=True)
        backend = PyMuPdfRenderBackend(page, settings)
        ctx = RenderContext(doc)
        Frontend(ctx, backend, config=CFG).draw_layout(msp, finalize=True)
        pix = backend.get_pixmap(dpi=int(round(ppm * 72.0)))   # 该后端把模型单位当 pt：px/mm = dpi/72
        # 该后端输出上下翻转（MuPDF 坐标系），此处翻转回来；翻转本身作为缺陷记录
        import numpy as _np, PIL.Image as _Im
        _a = _np.frombuffer(pix.samples, dtype=_np.uint8).reshape(pix.height, pix.width, pix.n)
        _Im.fromarray(_np.flipud(_a)[:, :, :3]).save(out_png)
        return out_png
    raise ValueError(backend_name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dxf", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--ppm", type=float, default=6.0)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)

    done = {}
    for name, fn in (("ours", render_ours),
                     ("ezdxf-matplotlib", lambda d, o, p: _render_with("matplotlib", d, o, p)),
                     ("ezdxf-pymupdf", lambda d, o, p: _render_with("pymupdf", d, o, p))):
        out = os.path.join(a.outdir, "fixture_%s_%gdpi.png" % (name, a.ppm * 25.4))
        try:
            fn(a.dxf, out, a.ppm)
            done[name] = dict(ok=True, png=out)
            print("  %-16s -> %s" % (name, os.path.basename(out)))
        except Exception as ex:
            done[name] = dict(ok=False, error=str(ex)[:200])
            print("  %-16s 失败: %s" % (name, ex))
    if a.json:
        json.dump(done, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()




