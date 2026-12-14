"""E61.py：两个"更严谨"的补充实验（回答"还能怎么作证"）。

A. **安慰剂校准（detection floor）**：把真值页的圆换成 360 边形——弦高仅 0.0004 mm（约等于零的几何改动），
   若它的 ΔIoU 与 arc2line 同量级，则说明 arc2line 的读数落在**数值噪声地板**上，"看不见"就不只是"低于阈值"，
   而是"与零改动的读数无法区分"。这是比阈值比较更强的证据。
B. **二值化阈值敏感性**：墨迹判定阈值取 128 / 200 / 240，看四条主结论的读数是否稳定。
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
import ezdxf
import fitz

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)


W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
TMP = os.path.join(W, "out_check", "e61")
os.makedirs(TMP, exist_ok=True)
PY = sys.executable
PPM_LIST = (6.0, 12.0)


def build_placebo(src_gt, out_dxf, n_seg=360):
    """把页面里的每个 CIRCLE 换成 n_seg 边形（几何上等价，弦高 ~1e-4 mm）。"""
    doc = ezdxf.readfile(src_gt)
    msp = doc.modelspace()
    circles = [(e.dxf.center, e.dxf.radius, e.dxf.get("lineweight", 25)) for e in msp if e.dxftype() == "CIRCLE"]
    for e in [e for e in msp if e.dxftype() == "CIRCLE"]:
        msp.delete_entity(e)
    for c, r, lw in circles:
        pts = [(c.x + r * math.cos(2 * math.pi * t), c.y + r * math.sin(2 * math.pi * t))
               for t in np.linspace(0, 2 * np.pi, n_seg + 1)]
        msp.add_lwpolyline(pts, dxfattribs={"lineweight": lw})
    doc.saveas(out_dxf)
    return len(circles)


def render(dxf, impl, ppm):
    if impl == "p7_full":
        pdf = os.path.join(TMP, "%s_%s_%.0f.pdf" % (impl, os.path.basename(dxf).replace(".dxf", ""), ppm))
        if os.path.exists(pdf):
            os.remove(pdf)
        r = subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "p7_render_full.py")), "--dxf", dxf, "--out", pdf, "--lw", "0.25"],
                           capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if r.returncode != 0 or not os.path.exists(pdf):
            return None
        doc = fitz.open(pdf)
        zoom = ppm * 25.4 / 72.0
        pix = doc[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
        a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].mean(axis=2)
        doc.close()
        return a
    # mupdf 后端
    from ezdxf.addons.drawing import RenderContext, Frontend
    from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy, ColorPolicy, LineweightPolicy
    from ezdxf.addons.drawing.pymupdf import PyMuPdfBackend
    from ezdxf.addons.drawing.layout import Page, Settings
    doc = ezdxf.readfile(dxf)
    import ezdxf.bbox as bx
    e = bx.extents(doc.modelspace())
    wid, hei = max(1.0, e.extmax.x - e.extmin.x), max(1.0, e.extmax.y - e.extmin.y)
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK,
                        lineweight_policy=LineweightPolicy.ABSOLUTE, lineweight_scaling=1.0)
    be = PyMuPdfBackend()
    Frontend(RenderContext(doc), be, config=cfg).draw_layout(doc.modelspace(), finalize=True)
    data = be.get_pdf_bytes(Page(width=wid, height=hei),
                            settings=Settings(fit_page=True, scale=1.0, fixed_stroke_width=0.25))
    pdf = os.path.join(TMP, "mu_%s_%.0f.pdf" % (os.path.basename(dxf).replace(".dxf", ""), ppm))
    open(pdf, "wb").write(data)
    dd = fitz.open(pdf)
    zoom = ppm * 25.4 / 72.0
    pix = dd[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].mean(axis=2)
    dd.close()
    return a


def diou(a, b, thr=200):
    if a is None or b is None:
        return None
    h = min(a.shape[0], b.shape[0]); w = min(a.shape[1], b.shape[1])
    A, B = a[:h, :w] < thr, b[:h, :w] < thr
    u = (A | B).sum()
    return 100.0 * (1 - (A & B).sum() / u) if u else None


out = {"placebo": {}, "threshold_sweep": {}}

print("=== A. 安慰剂（圆 → 360 边形，弦高 0.0004 mm）===")
for ppm in PPM_LIST:
    for impl in ("p7_full", "mupdf"):
        rows = []
        for pi in range(5):
            gt = os.path.join(D, "e1_pages", "page%d_gt.dxf" % pi)
            pl = os.path.join(TMP, "page%d_placebo.dxf" % pi)
            if not os.path.exists(pl):
                build_placebo(gt, pl)
            d = diou(render(gt, impl, ppm), render(pl, impl, ppm))
            if d is not None:
                rows.append(round(d, 4))
        med = float(np.median(rows)) if rows else None
        out["placebo"]["%.0f_%s" % (ppm, impl)] = dict(per_page=rows, median=med)
        print("  %2.0f px/mm %-8s 逐页 %s ｜ 中位 %.4f%%" % (ppm, impl, rows, med or 0))

print("\n=== B. 二值化阈值敏感性（page0，五个变体）===")
gt0 = os.path.join(D, "e1_pages", "page0_gt.dxf")
for thr in (128, 200, 240):
    row = {}
    for var in ("poly36", "drop", "arc2line"):
        vp = os.path.join(D, "e1_pages", "page0_%s.dxf" % var)
        d = diou(render(gt0, "p7_full", 6.0), render(vp, "p7_full", 6.0), thr)
        row[var] = None if d is None else round(d, 3)
    out["threshold_sweep"][str(thr)] = row
    print("  阈值 <%d：poly36 %s ｜ drop %s ｜ arc2line %s" % (thr, row["poly36"], row["drop"], row["arc2line"]))

json.dump(out, open(os.path.join(D, "E61_placebo_threshold.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E61_placebo_threshold.json")