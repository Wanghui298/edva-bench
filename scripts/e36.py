"""E36.py：真实几何退化网格——对全部可得的真实图纸，按 N 网格算 ΔIoU 与 N*。

（1）对 D、E 两张图补跑 e3d_measure（此前未测）；
（2）对 A–G 七张图，用同一 δ 公式在 N∈{8..96} 网格上算 ΔIoU(解析) 与逐图 N*。
"""
import json
import math
import os
import subprocess
import sys

import ezdxf

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)


W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
PY = sys.executable

MAP = {
    "A": r"out_check\交付_L4\ANON_A_L4.dxf",
    "B": r"out_check\RL_ANON_P1\ANON_ORGANON_P1_w.dxf",
    "C": r"out_check\RL_ANON_P2\ANON_B(1-2)-ANON_P2（右）_w.dxf",
    "D": r"out_check\RL_ANON_P3\ANON_C.02-1 KNIFE TABLE unFIX 移动侧下ANON_P3_w.dxf",
    "E": r"out_check\RL_ANON_E\ANON_D--ANON_E_w.dxf",
    "F": r"out_check\REAL_spindle\A0ANON_P4(2)_w.dxf",
    "G": r"out_check\REAL_combo\A0ANON_P5(1)_w.dxf",
}

# ---- (1) 补跑 D、E ----
for code in ("D", "E"):
    p = os.path.join(W, MAP[code])
    if not os.path.exists(p):
        print("缺文件，跳过", code)
        continue
    odir = os.path.join(D, "E36_xdraw_%s" % code)
    if not os.path.exists(os.path.join(odir, "e3d.json")):
        subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "e3d_measure.py")), "--dxf", p, "--out", odir,
                        "--ppm", "6", "--Ns", "8,12,20,37,48", "--widths", "0.25,0.5"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    jf = os.path.join(odir, "e3d.json")
    print(code, "e3d 完成" if os.path.exists(jf) else "e3d 失败")

# ---- (2) 逐图 N*（解析口径 + 已有实测口径） ----
def page_L(path):
    d = ezdxf.readfile(path)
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


def radii(path, lo=3.0, hi=50.0):
    d = ezdxf.readfile(path)
    return [e.dxf.radius for e in d.modelspace() if e.dxftype() == "CIRCLE" and lo <= e.dxf.radius <= hi]


out = {}
NS = list(range(8, 97, 4))
for code, rel in MAP.items():
    p = os.path.join(W, rel)
    if not os.path.exists(p):
        continue
    L = page_L(p)
    rs = radii(p)
    entry = dict(path=rel, L_mm=round(L, 1), n_circles=len(rs))
    for w in (0.25, 0.50):
        seq = []
        for N in NS:
            d = sum(2 * math.pi * r * 2 * min(r * (1 - math.cos(math.pi / N)), w) for r in rs)
            seq.append((N, 100 * d / (L * w)))
        entry["w%.2f" % w] = dict(seq=[(n, round(v, 4)) for n, v in seq],
                                  nstar={("%.1f%%" % t): max([n for n, v in seq if v >= t], default=None)
                                         for t in (1.0, 0.5, 0.2, 0.1)})
    out[code] = entry
    print("%s：L=%.0f mm，圆 %d ｜ w0.50 N* = %s" %
          (code, L, len(rs), entry["w0.50"]["nstar"]))

json.dump(out, open(os.path.join(D, "E36_real_grid.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E36_real_grid.json")