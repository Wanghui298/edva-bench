"""E28.py：A 图上部分退化（50%/25% 的圆）可加性检验 + E25 图级 CI 公平对比。

产物：paper_data/E28_partial.json
"""
import json
import math
import os
import subprocess
import sys

import ezdxf
import numpy as np
from PIL import Image

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)




W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
TMP = os.path.join(W, "out_check", "e28")
os.makedirs(TMP, exist_ok=True)
PY = sys.executable
SRC = os.path.join(W, "out_check", "交付_L4", "ANON_A_L4.dxf")
PPM = 6.0
N_SIDES = 37
W_MM = 0.50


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


def make_variant(frac, out):
    """把 frac 比例的 3–50 mm 圆替换成 N_SIDES 边形。"""
    doc = ezdxf.readfile(SRC)
    msp = doc.modelspace()
    circles = [e for e in msp if e.dxftype() == "CIRCLE" and 3.0 <= e.dxf.radius <= 50.0]
    circles.sort(key=lambda e: -e.dxf.radius)          # 大的先改，退化更显著
    k = max(1, int(round(len(circles) * frac)))
    chosen = circles[:k]
    d_used = 0.0
    for c in chosen:
        r = c.dxf.radius
        cx, cy = c.dxf.center.x, c.dxf.center.y
        pts = [(cx + r * math.cos(2 * math.pi * i / N_SIDES), cy + r * math.sin(2 * math.pi * i / N_SIDES))
               for i in range(N_SIDES)]
        msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": c.dxf.layer})
        d_used += 2 * math.pi * r * 2 * min(r * (1 - math.cos(math.pi / N_SIDES)), W_MM)
        msp.delete_entity(c)
    doc.saveas(out)
    return k, d_used


base_png = page_ink(SRC, "base")
Lb = page_L(SRC)
print("基准页 L = %.1f mm" % Lb)

rows = []
for frac in (1.0, 0.5, 0.25):
    out = os.path.join(TMP, "part%.2f.dxf" % frac)
    k, d_used = make_variant(frac, out)
    vp = page_ink(out, "part%.2f" % frac)
    H = min(base_png.shape[0], vp.shape[0]); Wd = min(base_png.shape[1], vp.shape[1])
    A, B = base_png[:H, :Wd], vp[:H, :Wd]
    inter = (A & B).sum(); union = (A | B).sum()
    iou = inter / union if union else 0.0
    dIoU_page = 100 * (1 - iou)
    Lv = page_L(out)
    dIoU_fold = 100 * d_used / (Lv * W_MM)
    rows.append(dict(frac=frac, k_circles=k, L_mm=round(Lv, 1),
                     dIoU_page_pct=round(float(dIoU_page), 4),
                     dIoU_folded_pct=round(float(dIoU_fold), 4),
                     ratio=round(float(dIoU_page / dIoU_fold), 3) if dIoU_fold else None))
    print("改 %2d 个圆(%.0f%%)：整页 ΔIoU %.4f%% ｜ 折算 %.4f%% ｜ 比值 %.2f" %
          (k, 100 * frac, dIoU_page, dIoU_fold, dIoU_page / dIoU_fold if dIoU_fold else 0))

# 可加性：50% 与 25% 相对 100% 的比例
full = rows[0]["dIoU_page_pct"]
add = [dict(frac=r["frac"], share_of_full=round(r["dIoU_page_pct"] / full, 3)) for r in rows]
print("\n可加性（相对 100% 的实测比例）:", add)

json.dump(dict(w_mm=W_MM, N=N_SIDES, ppm=PPM, rows=rows, additivity=add),
          open(os.path.join(D, "E28_partial.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("写入 E28_partial.json")