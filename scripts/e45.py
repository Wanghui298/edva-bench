"""E45.py：盲区集的渲染抽查——40 页大图幅里抽 5 页，用同渲染器实测整页 ΔIoU，
与解析值（0.190% 量级）对照，确认「像素看不见」不是纯模型结论。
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
SRC = os.path.join(D, "e1_pages_blind_scale")
TMP = os.path.join(W, "out_check", "e45")
os.makedirs(TMP, exist_ok=True)
PY = sys.executable
PPM = 6.0


def ink(dxf, tag):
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


def convert_dense(src, out, nseg):
    """把 3–50 mm 的圆替换成 nseg 段折线（两侧同口径，只留段数差异）。"""
    doc = ezdxf.readfile(src)
    msp = doc.modelspace()
    circles = [e for e in msp if e.dxftype() == "CIRCLE" and 3.0 <= e.dxf.radius <= 50.0]
    for c in circles:
        r, cx, cy = c.dxf.radius, c.dxf.center.x, c.dxf.center.y
        pts = [(cx + r * math.cos(2 * math.pi * k / nseg), cy + r * math.sin(2 * math.pi * k / nseg))
               for k in range(nseg)]
        msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": c.dxf.layer})
        msp.delete_entity(c)
    doc.saveas(out)
    return len(circles)


rows = []
pages = sorted([p for p in os.listdir(SRC) if p.endswith("_gt.dxf")])[:5]
for name in pages:
    src = os.path.join(SRC, name)
    dense = os.path.join(TMP, name.replace("_gt", "_dense7200"))
    poly = os.path.join(TMP, name.replace("_gt", "_poly37"))
    n = convert_dense(src, dense, 7200)
    convert_dense(src, poly, 37)
    A = ink(dense, name.replace("_gt", "_dense"))
    B = ink(poly, name.replace("_gt", "_poly"))
    H = min(A.shape[0], B.shape[0]); Wd = min(A.shape[1], B.shape[1])
    a, b = A[:H, :Wd], B[:H, :Wd]
    inter = (a & b).sum(); union = (a | b).sum()
    iou = inter / union if union else 0
    dIoU_meas = 100 * (1 - iou)
    rows.append(dict(page=name, circles=n, dIoU_measured_pct=round(float(dIoU_meas), 4)))
    print("%s：%d 个圆 ｜ 整页实测 ΔIoU %.4f%%" % (name, n, dIoU_meas))

if rows:
    v = np.array([r["dIoU_measured_pct"] for r in rows])
    print("\n5 页实测：中位 %.4f%% ｜ 范围 %.4f–%.4f%%" % (np.median(v), v.min(), v.max()))
    print("解析值（E43，N=37/w=0.50）中位 0.1900%% 、P90 0.2410%%")
json.dump(rows, open(os.path.join(D, "E45_blind_render_check.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("写入 E45_blind_render_check.json")