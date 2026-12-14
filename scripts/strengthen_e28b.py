"""E28b.py：干净版整页对照——两侧都用折线渲染（真圆用 7200 段密折线），
只让「37 边形 vs 密折线」这一个差别留下，排除 CIRCLE/LWPOLYLINE 图元渲染差异。

产物：paper_data/E28b_page_clean.json
"""
import json
import math
import os
import subprocess
import sys

import ezdxf
import numpy as np

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)




W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
TMP = os.path.join(W, "out_check", "e28b")
os.makedirs(TMP, exist_ok=True)
PY = sys.executable
PPM = 6.0


def page_ink(dxf, tag):
    pdf = os.path.join(TMP, tag + ".pdf")
    subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "p7_render_pdf4.py")), "--dxf", dxf, "--out", pdf],
                   check=True, capture_output=True)
    import fitz
    doc = fitz.open(pdf)
    zoom = PPM * 25.4 / 72.0
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].mean(axis=2)
    doc.close()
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


def convert(src, nseg, out, rmin=3.0, rmax=50.0):
    """把 rmin–rmax 的圆替换成 nseg 段折线；返回(替换个数, 这些圆的解析 δ)。"""
    doc = ezdxf.readfile(src)
    msp = doc.modelspace()
    circles = [e for e in msp if e.dxftype() == "CIRCLE" and rmin <= e.dxf.radius <= rmax]
    d_ana = 0.0
    for c in circles:
        r = c.dxf.radius
        cx, cy = c.dxf.center.x, c.dxf.center.y
        pts = [(cx + r * math.cos(2 * math.pi * i / nseg), cy + r * math.sin(2 * math.pi * i / nseg))
               for i in range(nseg)]
        msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": c.dxf.layer})
        d_ana += 2 * math.pi * r * 2 * min(r * (1 - math.cos(math.pi / nseg)), 0.50)
        msp.delete_entity(c)
    doc.saveas(out)
    return len(circles), d_ana


rows = []
CASES = [("A图", os.path.join(W, "out_check", "交付_L4", "ANON_A_L4.dxf")),
         ("合成页0", os.path.join(D, "e1_pages", "page0_gt.dxf"))]
for name, src in CASES:
    if not os.path.exists(src):
        print("跳过（缺文件）:", name)
        continue
    dense = os.path.join(TMP, "%s_dense.dxf" % name)
    poly = os.path.join(TMP, "%s_poly37.dxf" % name)
    n1, _ = convert(src, 7200, dense)     # 基准：7200 段 ≈ 真圆
    n2, d_ana37 = convert(src, 37, poly)  # 变体：37 边形
    A = page_ink(dense, "%s_dense" % name)
    B = page_ink(poly, "%s_poly37" % name)
    H = min(A.shape[0], B.shape[0]); Wd = min(A.shape[1], B.shape[1])
    a, b = A[:H, :Wd], B[:H, :Wd]
    inter = (a & b).sum(); union = (a | b).sum()
    iou = inter / union if union else 0.0
    dIoU_page = 100 * (1 - iou)
    Lb = page_L(dense)
    dIoU_fold = 100 * d_ana37 / (Lb * 0.50)
    rows.append(dict(case=name, n_circles=n1, L_mm=round(Lb, 1),
                     dIoU_page_pct=round(float(dIoU_page), 4),
                     dIoU_folded_pct=round(float(dIoU_fold), 4),
                     ratio=round(float(dIoU_page / dIoU_fold), 3) if dIoU_fold else None))
    print("%-6s 改 %d 圆 ｜ 整页 ΔIoU %.4f%% ｜ 折算 %.4f%% ｜ 比值 %.2f" %
          (name, n1, dIoU_page, dIoU_fold, dIoU_page / dIoU_fold if dIoU_fold else 0))

json.dump(dict(ppm=PPM, w_mm=0.50, rows=rows), open(os.path.join(D, "E28b_page_clean.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("写入 E28b_page_clean.json")