"""E52.py：三条实现 × 五步协议的完整对照（S1 复用 E49，S2/S3/S4/S5 本轮新做）。

量法约定
  S2：同一 100 mm 水平线，按两种线宽语义各画一次（LWPOLYLINE const_width / LINE lineweight），
      有效宽度 = 墨迹面积 ÷ 线长(px) ÷ ppm。判定：三档 (0.13/0.25/0.50) 的实测宽度是否互不相同。
  S3：3 层嵌套块 fixture vs 手工展开版，比整页 IoU 与墨迹比。判定：IoU ≥ 0.98 视为展开到底。
  S4：5 页真值 × 4 变体，比整页 IoU/ΔIoU，并以 0.5% 阈值判是否检出。
  S5：3 ppm × 4 阈值 的 ΔIoU 与检出判定。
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
TMP = os.path.join(W, "out_check", "e52")
os.makedirs(TMP, exist_ok=True)
PY = sys.executable
IMPLS = ("p7", "mpl", "mupdf")
PPM = 6.0
LEN = 100.0


# ---------------- 通用渲染 ----------------
def render(dxf, impl, ppm=PPM, lw_mm=0.25):
    if impl == "p7":
        pdf = os.path.join(TMP, "p7_%s.pdf" % os.path.basename(dxf))
        if os.path.exists(pdf):
            os.remove(pdf)
        r = subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "p7_render_pdf4.py")), "--dxf", dxf, "--out", pdf,
                            "--lw", str(lw_mm)], capture_output=True, text=True, encoding="utf-8", errors="ignore")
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
    png = os.path.join(TMP, "mpl_%s.png" % os.path.basename(dxf))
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
    return int((a < 200).sum()) if a is not None else None


# ---------------- S2 ----------------
def s2():
    rows = {}
    for w in (0.13, 0.25, 0.50):
        # 语义 A：const_width
        p = os.path.join(TMP, "cw_%.2f.dxf" % w)
        doc = ezdxf.new("R2010")
        doc.modelspace().add_lwpolyline([(10, 20), (10 + LEN, 20)], dxfattribs={"const_width": w})
        doc.saveas(p)
        # 语义 B：lineweight
        p2 = os.path.join(TMP, "lw_%.2f.dxf" % w)
        doc = ezdxf.new("R2010")
        doc.modelspace().add_line((10, 20), (10 + LEN, 20), dxfattribs={"lineweight": int(round(w * 100))})
        doc.saveas(p2)
        for impl in IMPLS:
            for mode, path in (("const_width", p), ("lineweight", p2)):
                a = render(path, impl, PPM, lw_mm=w)
                n = ink(a)
                eff = (n / (LEN * PPM) / PPM) if n else None
                rows.setdefault(impl, {}).setdefault(mode, {})["%.2f" % w] = (
                    None if eff is None else round(eff, 3))
    return rows


print("=== S2 线宽断言（有效宽度 mm；三档应互不相同）===")
rows = s2()
verdict = {}
for impl, modes in rows.items():
    verdict[impl] = {}
    for mode, d in modes.items():
        vals = [d.get("0.13"), d.get("0.25"), d.get("0.50")]
        distinct = len({round(v, 2) for v in vals if v is not None})
        verdict[impl][mode] = dict(values=vals, distinct_tiers=distinct, pass_=bool(distinct == 3))
        print("  %-6s %-12s 0.13/0.25/0.50 = %s / %s / %s ｜ 可分 %d 档 ｜ %s"
              % (impl, mode, d.get("0.13"), d.get("0.25"), d.get("0.50"),
                 distinct, "通过" if distinct == 3 else "**不通过**"))

# ---------------- S3 ----------------
def s3():
    # 嵌套块：L1 → L2 → L3 → 一个正方形
    p = os.path.join(TMP, "nested.dxf")
    doc = ezdxf.new("R2010")
    b3 = doc.blocks.new("L3"); b3.add_lwpolyline([(0, 0), (10, 0), (10, 10), (0, 10)], close=True)
    b2 = doc.blocks.new("L2"); b2.add_blockref("L3", (0, 0))
    b1 = doc.blocks.new("L1"); b1.add_blockref("L2", (0, 0))
    for i in range(3):
        doc.modelspace().add_blockref("L1", (20 * i, 0))
    doc.saveas(p)
    # 手工展开版（同样三个正方形）
    p2 = os.path.join(TMP, "flat.dxf")
    doc = ezdxf.new("R2010")
    for i in range(3):
        x = 20 * i
        doc.modelspace().add_lwpolyline([(x, 0), (x + 10, 0), (x + 10, 10), (x, 10)], close=True)
    doc.saveas(p2)
    res = {}
    for impl in IMPLS:
        a = render(p, impl)
        b = render(p2, impl)
        i_ = iou(a, b)
        res[impl] = dict(iou=None if i_ is None else round(i_, 4),
                         ink_nested=ink(a), ink_flat=ink(b),
                         pass_=bool(i_ is not None and i_ >= 0.98))
        print("  %-6s 嵌套 vs 展开：IoU %s ｜ 墨迹 %s vs %s ｜ %s"
              % (impl, res[impl]["iou"], res[impl]["ink_nested"], res[impl]["ink_flat"],
                 "通过（展开到底）" if res[impl]["pass_"] else "**不通过**"))
    return res


print("\n=== S3 拆到底（3 层嵌套块）===")
s3res = s3()

# ---------------- S4 ----------------
print("\n=== S4 已知答案（5 页 × 4 变体）===")
s4 = {}
THR = 0.5
for pi in range(5):
    gt = os.path.join(D, "e1_pages", "page%d_gt.dxf" % pi)
    if not os.path.exists(gt):
        continue
    for var in ("poly36", "poly_half", "drop", "arc2line"):
        vp = os.path.join(D, "e1_pages", "page%d_%s.dxf" % (pi, var))
        if not os.path.exists(vp):
            continue
        for impl in IMPLS:
            try:
                i_ = iou(render(gt, impl), render(vp, impl))
            except Exception:
                i_ = None
            if i_ is None:
                continue
            diou = 100 * (1 - i_)
            s4.setdefault(impl, {}).setdefault(var, []).append(round(diou, 3))
for impl in IMPLS:
    for var in ("poly36", "poly_half", "drop", "arc2line"):
        vals = s4.get(impl, {}).get(var, [])
        if vals:
            med = float(np.median(vals))
            print("  %-6s %-9s ΔIoU 中位 %.3f%%（5 页）｜阈值 0.5%% 下 %s"
                  % (impl, var, med, "检出" if med >= THR else "**未检出**"))

# ---------------- S5 ----------------
print("\n=== S5 敏感度（ppm × 阈值）===")
s5 = {}
gt0 = os.path.join(D, "e1_pages", "page0_gt.dxf")
vp0 = os.path.join(D, "e1_pages", "page0_poly36.dxf")
for impl in IMPLS:
    s5[impl] = {}
    for ppm in (3.0, 6.0, 12.0):
        i_ = iou(render(gt0, impl, ppm), render(vp0, impl, ppm))
        diou = None if i_ is None else round(100 * (1 - i_), 3)
        s5[impl]["%.0f" % ppm] = diou
    vals = [v for v in s5[impl].values() if v is not None]
    fl = (100 * (max(vals) - min(vals)) / max(vals)) if len(vals) >= 2 else None
    print("  %-6s ΔIoU @3/6/12 ppm = %s/%s/%s ｜ 波动 %s"
          % (impl, s5[impl]["3"], s5[impl]["6"], s5[impl]["12"],
             ("%.1f%%" % fl) if fl else "—"))

json.dump(dict(S2=dict(rows=rows, verdict=verdict), S3=s3res, S4=s4, S5=s5),
          open(os.path.join(D, "E52_protocol_5steps.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n写入 E52_protocol_5steps.json")