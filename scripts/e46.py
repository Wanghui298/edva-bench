"""E46.py：七图 N* 网格的实测口径（每圆单独渲染，实测 ΔIoU → 反解 N*）。

对 A–G 七张图各跑 N ∈ {12,20,37,48} × w ∈ {0.25,0.50}；由实测 ΔIoU 反解四档阈值下的 N*，
与 E36 的解析 N* 并排比较。
"""
import json
import os
import subprocess
import sys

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
THR = (1.0, 0.5, 0.2, 0.1)

measured = {}
for code, rel in MAP.items():
    p = os.path.join(W, rel)
    if not os.path.exists(p):
        print("缺文件:", code)
        continue
    odir = os.path.join(D, "E46_%s" % code)
    jf = os.path.join(odir, "e3d.json")
    if not os.path.exists(jf):
        subprocess.run([PY, os.path.join(W, _os.path.join(_HERE, "e3d_measure.py")), "--dxf", p, "--out", odir,
                        "--ppm", "6", "--Ns", "12,20,37,48", "--widths", "0.25,0.5"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if not os.path.exists(jf):
        print(code, "e3d 失败")
        continue
    d = json.load(open(jf, encoding="utf-8"))
    recs = d if isinstance(d, list) else d.get("rows", [])
    measured[code] = {("N%d_w%.2f" % (x["N"], x["w"])): dict(
        meas=x.get("dIoU_measured_pct"), ana=x.get("dIoU_analytic_pct"), ratio=x.get("ratio"))
        for x in recs}
    print("%s：%d 组实测" % (code, len(recs)))

# ---- 反解实测 N* 与解析 N* ----
grid = json.load(open(os.path.join(D, "E36_real_grid.json"), encoding="utf-8"))
out = {}
for code in MAP:
    if code not in measured:
        continue
    row = {"w0.25": {}, "w0.50": {}}
    for wtag, wkey in (("w0.25", "w0.25"), ("w0.50", "w0.50")):
        seq = []
        for N in (12, 20, 37, 48):
            v = measured[code].get("N%d_%s" % (N, wkey), {}).get("meas")
            if v is not None:
                seq.append((N, v))
        seq.sort()
        star = {}
        for t in THR:
            cand = [n for n, v in seq if v >= t]
            star["%.1f%%" % t] = max(cand) if cand else None
        row[wtag] = dict(seq=seq, nstar=star)
    ana = grid.get(code, {}).get("w0.50", {}).get("nstar", {})
    out[code] = dict(measured=row, analytic_w050=ana)

print("\n=== 实测 N*（w=0.50）与解析并排 ===")
print("图  阈值1.0%  0.5%  0.2%  0.1%   ｜解析 1.0%  0.5%  0.2%  0.1%")
for code, v in out.items():
    m = v["measured"]["w0.50"]["nstar"]
    a = v["analytic_w050"]
    fmt = lambda d, k: ("%s" % d.get(k)) if d.get(k) is not None else "无解"
    print("%-2s  %-7s %-5s %-5s %-5s ｜ %-7s %-5s %-5s %-5s" % (
        code, fmt(m, "1.0%"), fmt(m, "0.5%"), fmt(m, "0.2%"), fmt(m, "0.1%"),
        fmt(a, "1.0%"), fmt(a, "0.5%"), fmt(a, "0.2%"), fmt(a, "0.1%")))

json.dump(out, open(os.path.join(D, "E46_grid_measured.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E46_grid_measured.json")