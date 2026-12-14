"""e11_overlap_dense.py：造高重叠合成页 + 两种新退化变体。

1) 高重叠页 dense1–dense5：圆心距刻意压到 0.5–0.9 倍半径和，另加密集交叉直线
2) 新退化变体：text_drop（删文字）、spline_approx（样条降为折线）
"""
import math
import os

import ezdxf
import numpy as np

W = r"./\user\Documents\deepseek-harness\default-workspace"
OUT = os.path.join(W, "paper_data")
DENSE = os.path.join(OUT, "e11_dense")
CORE = os.path.join(OUT, "e1_pages")
W_MM, H_MM = 420.0, 297.0


def build_dense(path, seed, overlap):
    rng = np.random.default_rng(seed)
    doc = ezdxf.new("R2010", setup=True)
    msp = doc.modelspace()
    # 密集交叉直线：4 组斜线贯穿页面
    for k in range(28):
        x0 = rng.uniform(-50, W_MM)
        y0 = rng.uniform(0, H_MM)
        ang = math.radians(rng.uniform(20, 70))
        msp.add_line((x0, y0), (x0 + 520 * math.cos(ang), y0 + 520 * math.sin(ang)))
    placed = []
    tries = 0
    while len(placed) < 30 and tries < 50000:
        tries += 1
        r = float(rng.uniform(6, 16))
        cx, cy = float(rng.uniform(40, W_MM - 40)), float(rng.uniform(40, H_MM - 40))
        ok = True
        for (a, b, rr) in placed:
            d = math.hypot(cx - a, cy - b)
            if d < overlap * (r + rr):
                ok = False
                break
        if ok:
            placed.append((cx, cy, r))
            msp.add_circle((cx, cy), r)
    doc.saveas(path)
    return len(placed)


def make_variants():
    n = 0
    for p in range(1, 6):
        src = os.path.join(CORE, "page%d_gt.dxf" % p)
        if not os.path.exists(src):
            continue
        doc = ezdxf.readfile(src)
        msp = doc.modelspace()
        # text_drop：删掉 TEXT/MTEXT
        d2 = ezdxf.readfile(src)
        m2 = d2.modelspace()
        for e in list(m2):
            if e.dxftype() in ("TEXT", "MTEXT"):
                m2.delete_entity(e)
        d2.saveas(os.path.join(CORE, "page%d_text_drop.dxf" % p))
        # spline_approx：把已有 SPLINE 换成 8 段折线（无则跳过）
        sp = [e for e in msp if e.dxftype() == "SPLINE"]
        if sp:
            d3 = ezdxf.readfile(src)
            m3 = d3.modelspace()
            for e in list(m3):
                if e.dxftype() == "SPLINE":
                    pts = [(q[0], q[1]) for q in e.control_points]
                    if len(pts) >= 2:
                        m3.add_lwpolyline(pts, close=False)
                    m3.delete_entity(e)
            d3.saveas(os.path.join(CORE, "page%d_spline_approx.dxf" % p))
        n += 1
    return n


if __name__ == "__main__":
    os.makedirs(DENSE, exist_ok=True)
    for i, ov in enumerate((0.55, 0.65, 0.75, 0.85, 0.95), 1):
        p = os.path.join(DENSE, "dense%d.dxf" % i)
        c = build_dense(p, seed=3000 + i, overlap=ov)
        print("dense%d 重叠系数 %.2f 圆 %d" % (i, ov, c))
    print("变体生成页数:", make_variants())
