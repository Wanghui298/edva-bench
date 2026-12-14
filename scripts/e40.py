"""E40.py：量化「文字墨量」对 L 的漏计（渲染器会画 TEXT/MTEXT/DIMENSION 文字，但 L 不计）。

估算：单行文字墨长 ≈ 字符数 × 0.6 × 字高（经验系数，作为量级估计）
输出 paper_data/E40_text_ink.json
"""
import json
import math
import os

import ezdxf

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")

INTERNAL = {
    "A": r"out_check\交付_L4\ANON_A_L4.dxf",
    "B": r"out_check\RL_ANON_P1\ANON_ORGANON_P1_w.dxf",
    "C": r"out_check\RL_ANON_P2\ANON_B(1-2)-ANON_P2（右）_w.dxf",
    "D": r"out_check\RL_ANON_P3\ANON_C.02-1 KNIFE TABLE unFIX 移动侧下ANON_P3_w.dxf",
    "E": r"out_check\RL_ANON_E\ANON_D--ANON_E_w.dxf",
    "F": r"out_check\REAL_spindle\A0ANON_P4(2)_w.dxf",
    "G": r"out_check\REAL_combo\A0ANON_P5(1)_w.dxf",
}


def geom_L(doc):
    L = 0.0
    for e in doc.modelspace():
        t = e.dxftype()
        try:
            if t == "LINE":
                L += math.dist((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))
            elif t == "CIRCLE":
                L += 2 * math.pi * e.dxf.radius
            elif t == "ARC":
                L += e.dxf.radius * abs(math.radians(e.dxf.end_angle - e.dxf.start_angle))
            elif t == "LWPOLYLINE":
                p = [(q[0], q[1]) for q in e.get_points("xy")]
                L += sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))
                if e.closed and p:
                    L += math.dist(p[-1], p[0])
        except Exception:
            continue
    return L


rows = {}
for k, rel in INTERNAL.items():
    p = os.path.join(W, rel)
    if not os.path.exists(p):
        continue
    doc = ezdxf.readfile(p)
    Lg = geom_L(doc)
    txt_len = 0.0
    n_txt = 0
    for e in doc.modelspace():
        t = e.dxftype()
        try:
            if t in ("TEXT", "MTEXT"):
                s = e.plain_text() if t == "MTEXT" else e.dxf.text
                h = float(getattr(e.dxf, "height", 3.5))
                txt_len += max(1, len(s.strip())) * 0.6 * h
                n_txt += 1
            elif t == "DIMENSION":
                # 尺寸文字一般 3–7 个字符
                h = 3.5
                txt_len += 5 * 0.6 * h
                n_txt += 1
        except Exception:
            continue
    share = txt_len / (Lg + txt_len) if (Lg + txt_len) else 0.0
    rows[k] = dict(L_geom=round(Lg, 1), L_text=round(txt_len, 1), n_text_items=n_txt,
                   text_share_pct=round(100 * share, 3),
                   dIoU_overestimate_pct=round(100 * (1 / (1 - share) - 1), 3) if share < 1 else None)
    print("%s：L_geom %.0f mm ｜ 文字墨长约 %.0f mm（%d 条，占 %.2f%%）｜ 若计入，ΔIoU 会下降约 %.2f%%"
          % (k, Lg, txt_len, n_txt, 100 * share, 100 * (1 / (1 - share) - 1) if share < 1 else 0))

json.dump(rows, open(os.path.join(D, "E40_text_ink.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n写入 E40_text_ink.json")
