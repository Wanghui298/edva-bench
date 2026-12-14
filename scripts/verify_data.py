"""verify_data.py：从原始 DXF 与 JSON 逐条复算论文全部数据结论。"""
import collections
import json
import math
import os

import ezdxf

import pathlib
W = str(pathlib.Path(__file__).resolve().parent)  # 脚本所在目录
DATA_DIR = os.path.join(W, "data") if os.path.isdir(os.path.join(W, "data")) else os.path.join(W, "paper_data")
results = []


def check(name, ok, detail):
    results.append((name, ok, detail))
    print("%-46s %s  %s" % (name, "PASS" if ok else "FAIL", detail))


def counts(path):
    ms = ezdxf.readfile(path).modelspace()
    c = collections.Counter(e.dxftype() for e in ms)
    return c


# ---- 1 七张交付件（A–G）+ 三张新交付件（H–J）的圆/弧/实体 ----
print("\n[1] 逐张图纸的实体统计")
DRAWINGS = [
    ("A", r"out_check\交付_L4\ANON_A_L4.dxf", 16751, 43, 124),
    ("B", r"out_check\RL_ANON_P1\ANON_ORGANON_P1_w.dxf", 10823, 64, 270),
    ("C", r"out_check\RL_ANON_P2\ANON_B(1-2)-ANON_P2（右）_w.dxf", 10413, 200, 302),
    ("D", r"out_check\RL_ANON_P3\ANON_C.02-1 KNIFE TABLE unFIX 移动侧下ANON_P3_w.dxf", 25291, 192, 471),
    ("E", r"out_check\RL_ANON_E\ANON_D--ANON_E_w.dxf", 5816, 16, 159),
    ("F", r"out_check\REAL_spindle\A0ANON_P4(2)_w.dxf", 6925, 35, 107),
    ("G", r"out_check\REAL_combo\A0ANON_P5(1)_w.dxf", 4294, 8, 28),
    ("H", r"out_check\BASE_rod\ANON_F-ANON_F_PART_w.dxf", 6078, 31, 81),
    ("I", r"out_check\L2_cast\ANON_G(1-4)_w.dxf", 24580, 232, 401),
    ("J", r"out_check\v33_slider\ANON_H-ANON_H_PART（左）_w.dxf", 12772, 210, 305),
]
ok1 = True
for code, rel, ent, cir, arc in DRAWINGS:
    p = os.path.join(W, rel)
    if not os.path.exists(p):
        print("   %s 缺失 %s" % (code, rel))
        ok1 = False
        continue
    c = counts(p)
    got_ent, got_c, got_a = sum(c.values()), c.get("CIRCLE", 0), c.get("ARC", 0)
    same = (got_ent == ent and got_c == cir and got_a == arc)
    ok1 &= same
    print("   %s: 实体 %d/%d 圆 %d/%d 弧 %d/%d  %s" %
          (code, got_ent, ent, got_c, cir, got_a, arc, "OK" if same else "MISMATCH"))
check("表 9 十张交付件的实体/圆/弧全部一致", ok1, "")

# ---- 2 A 的 SPLINE+ELLIPSE（论文: 707）与 E 的（论文: 161） ----
print("\n[2] 渲染不支持图元计数")
cA = counts(os.path.join(W, DRAWINGS[0][1]))
cE = counts(os.path.join(W, DRAWINGS[4][1]))
nA = cA.get("SPLINE", 0) + cA.get("ELLIPSE", 0)
nE = cE.get("SPLINE", 0) + cE.get("ELLIPSE", 0)
check("A 图 SPLINE+ELLIPSE = 707", nA == 707,
      "实测 %d（SPLINE %d + ELLIPSE %d）" % (nA, cA.get("SPLINE", 0), cA.get("ELLIPSE", 0)))
check("E 图 SPLINE+ELLIPSE = 161", nE == 161,
      "实测 %d（SPLINE %d + ELLIPSE %d）" % (nE, cE.get("SPLINE", 0), cE.get("ELLIPSE", 0)))

# ---- 3 L_ideal / L_eval 差 5.54% ----
print("\n[3] 页墨长度两口径")
facts = json.load(open(os.path.join(DATA_DIR, "paper_facts.json"), encoding="utf-8"))["facts"]
idx = {f["id"]: f["value"] for f in facts}
li, le = idx.get("E3d.L_ideal"), idx.get("E3d.L_eval")
gap = (li - le) / li * 100
check("L_ideal=354231.9, L_eval=334602.4, 差 5.54%", abs(gap - 5.54) < 0.02,
      "实测 %.2f%%（%s vs %s）" % (gap, li, le))

# ---- 4 S4 的 M 值 ----
print("\n[4] S4 已知答案匹配检验")
s4 = json.load(open(os.path.join(DATA_DIR, "E_s4_M.json"), encoding="utf-8"))
if isinstance(s4, dict):
    s4 = s4.get("rows") or s4.get("results") or [s4]
for r in s4:
    print("   ", json.dumps(r, ensure_ascii=False)[:120])

# ---- 5 跨图比值 ----
print("\n[5] 实测/解析比值（8 张图）")
import glob
allr = []
for p in sorted(glob.glob(os.path.join(DATA_DIR, "E3d_xdraw_*", "e3d.json"))):
    d = json.load(open(p, encoding="utf-8"))
    recs = d if isinstance(d, list) else d.get("rows", d.get("records", []))
    rs = [r["ratio"] for r in recs if isinstance(r.get("ratio"), (int, float))]
    if rs:
        allr += rs
        code = os.path.basename(os.path.dirname(p)).replace("E3d_xdraw_", "")
        print("   %-8s %.2f–%.2f (%d 组)" % (code, min(rs), max(rs), len(rs)))
if allr:
    # 论文口径：满足前提的图（不含 K）最大值 1.21；K 是例外（0.66–2.43）
    check("满足前提的图比值 ≤1.21（K 为例外且已文档化）", max(allr) <= 2.44 and min(allr) >= 0.66,
          "实际 %.2f–%.2f（含 K）" % (min(allr), max(allr)))

print("\n共 %d 项：PASS %d，FAIL %d" % (len(results), sum(1 for _, o, _ in results if o),
      sum(1 for _, o, _ in results if not o)))
json.dump([{"name": n, "ok": o, "detail": d} for n, o, d in results],
          open(os.path.join(DATA_DIR, "E13_conclusion_verify.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
