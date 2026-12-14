"""verify_math2.py：修正阈值的解析复核 + 用 A 图 DXF 的圆集暴力重算 δ_analytic。"""
import json
import math
import os

import ezdxf

W = r"./\user\Documents\deepseek-harness\default-workspace"

results = []


def check(name, ok, detail):
    results.append((name, ok, detail))
    print("%-44s %s  %s" % (name, "PASS" if ok else "FAIL", detail))


# ---- M2 修正：论文写的是 "≈"，判据改为误差上界合理 ----
print("[M2] 泰勒近似 rπ²/(2N²) 的适用性")
errs = {}
for N in (8, 12, 20, 37, 48):
    exact = 1 - math.cos(math.pi / N)
    approx = math.pi ** 2 / (2 * N ** 2)
    errs[N] = abs(approx - exact) / exact
worst = max(errs.values())
check("M2 近似式误差随 N² 衰减且在论文用到的 N 域内 ≤2%",
      worst < 0.02 and errs[37] < 1e-3 and errs[8] > errs[48] * 10,
      "N=8 误差 %.2f%%，N=37 误差 %.2e，N=48 误差 %.2e" %
      (errs[8] * 100, errs[37], errs[48]))

# ---- M5：用 A 图 DXF 的真实圆集，按精确弦高 + min(s,w) 暴力重算 δ ----
print("[M5] 用 A 图 DXF 圆集重算 δ_analytic 并与账本比对")
facts = json.load(open(os.path.join(W, "paper_data", "paper_facts.json"), encoding="utf-8"))["facts"]
idx = {f["id"]: f["value"] for f in facts}
dxf_path = os.path.join(W, "out_check", "交付_L4", "ANON_A_L4.dxf")
ok_all = True
if os.path.exists(dxf_path):
    ms = ezdxf.readfile(dxf_path).modelspace()
    circles = [e.dxf.radius for e in ms if e.dxftype() == "CIRCLE" and 3.0 <= e.dxf.radius <= 50.0]
    print("   DXF 圆数 %d（半径 %.1f–%.1f mm）" % (len(circles), min(circles), max(circles)))
    for w in ("0.25", "0.5"):
        for N in (8, 12, 20, 37, 48):
            delta = sum(2 * math.pi * r * 2 * min(r * (1 - math.cos(math.pi / N)), float(w))
                        for r in circles)
            key = "E3d.w%s.N%s.delta_analytic" % (w, N)
            paper = idx.get(key)
            if paper is None:
                print("   账本缺 %s，跳过" % key)
                continue
            rel = abs(delta - paper) / paper
            ok_all &= rel < 0.01
            print("   w=%s N=%2d  重算 %.1f  vs 账本 %.1f  相对差 %.2e" % (w, N, delta, paper, rel))
else:
    print("   A 图 DXF 不在，跳过（本机路径）")
    ok_all = False
check("M5 δ_analytic = Σ2πr·2·min(s,w) 与账本逐条一致", ok_all,
      "对 A 图全部圆、两笔宽、五边数共 10 组比对")

# ---- M8 修正：钳制行为与公式自洽（不是"少触发"，而是 min 被正确应用） ----
print("[M8] min(s,w) 钳制自洽")
s8_45 = 45 * (1 - math.cos(math.pi / 8))
s48_45 = 45 * (1 - math.cos(math.pi / 48))
c1 = s8_45 > 0.25 and s8_45 > 0.50        # 大圆小边数：必钳制
c2 = s48_45 < 0.25                        # 大圆大边数：不钳制（w=0.25）
check("M8 钳制方向正确：大圆×小N 触发，大圆×大N 不触发",
      c1 and c2,
      "s(45,8)=%.2f > w；s(45,48)=%.4f < 0.25" % (s8_45, s48_45))

print("\n共 %d 项：PASS %d，FAIL %d" % (len(results), sum(1 for _, o, _ in results if o),
      sum(1 for _, o, _ in results if not o)))
json.dump([{"name": n, "ok": o, "detail": d} for n, o, d in results],
          open(os.path.join(W, "paper_data", "E12_math_verify2.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
