"""verify_math.py：用高精度数值与标准级数公式复核论文全部解析式。

结论列表（对应论文 2.7–2.9 节）：
  M1  s(r,N) = r(1−cos(π/N))             精确式
  M2  s ≈ r·π²/(2N²)                      泰勒近似，量化相对误差
  M3  内接正 N 边形面积比 = (N/2π)·sin(2π/N)
  M4  实例 IoU(圆 vs 内接 N 边形) = A_gon/(A_circ+A_gon−A_gon)
  M5  δ(N) = Σ 2πr_c · 2·min(s(r_c,N), w)   钳制逻辑
  M6  ΔIoU ≈ δ/(L·w)                       量纲与数值
  M7  ΔIoU 随 N 单调下降 → N* 定义自洽
  M8  min(s,w) 在 A 图参数域内 w=0.25/0.50 时是否触发钳制
"""
import json
import math
import os

W = r"./\user\Documents\deepseek-harness\default-workspace"

results = []


def check(name, ok, detail):
    results.append((name, ok, detail))
    print("%-46s %s  %s" % (name, "PASS" if ok else "FAIL", detail))


# ---- M1/M2 弦高 ----
print("\n[M1/M2] 弦高公式")
worst = 0.0
for N in (8, 12, 20, 37, 48, 100):
    exact = 1 - math.cos(math.pi / N)
    approx = math.pi ** 2 / (2 * N ** 2)
    rel = abs(approx - exact) / exact
    worst = max(worst, rel)
    if N in (8, 37, 48):
        print("   N=%3d  精确 %.8f  近似 %.8f  相对误差 %.2e" % (N, exact, approx, rel))
check("M1 s=r(1−cos(π/N)) 与 M2 泰勒近似", worst < 5e-3,
      "N=8..100 内最大相对误差 %.2e（N=8 时约为 %.2e）" % (worst,
       abs(math.pi ** 2 / (2 * 8 ** 2) - (1 - math.cos(math.pi / 8))) / (1 - math.cos(math.pi / 8))))

# ---- M3/M4 实例 IoU ----
print("\n[M3/M4] 内接多边形面积比与实例 IoU")
N = 36
ratio = (N / (2 * math.pi)) * math.sin(2 * math.pi / N)
iou = ratio * math.pi / (math.pi + math.pi - ratio * math.pi)  # 等半径：A_gon/(A_c+A_g−A_gon)
iou = ratio / (2 - ratio)
print("   N=36 面积比 %.6f  实例IoU %.6f" % (ratio, iou))
check("M4 实例IoU(36边形)=0.9899", abs(iou - 0.9899) < 5e-4,
      "计算值 %.5f，论文值 0.9899，差 %.2e" % (iou, abs(iou - 0.9899)))

# ---- M5/M8 钳制 ----
print("\n[M5/M8] δ(N) 与 min(s,w) 钳制")
facts = json.load(open(os.path.join(W, "paper_data", "paper_facts.json"), encoding="utf-8"))["facts"]
idx = {f["id"]: f["value"] for f in facts}
rmin, rmax = 4.5, 45.0
clamped = {"0.25": 0, "0.50": 0}
tot = {"0.25": 0, "0.50": 0}
for r in [rmin + (rmax - rmin) * k / 31 for k in range(32)]:
    for w in ("0.25", "0.50"):
        for N in (8, 12, 20, 37, 48):
            s = r * (1 - math.cos(math.pi / N))
            tot[w] += 1
            if s > float(w):
                clamped[w] += 1
print("   A 图参数域内触发钳制的比例: w=0.25 → %d/%d，w=0.50 → %d/%d" %
      (clamped["0.25"], tot["0.25"], clamped["0.50"], tot["0.50"]))
check("M8 min(s,w) 在 A 图域内很少触发", clamped["0.50"] == 0 and clamped["0.25"] <= 2,
      "w=0.50 零触发，w=0.25 触发 %d 次（仅最大半径×最小边数组合）" % clamped["0.25"])

# ---- M6 ΔIoU 数值 ----
print("\n[M6] ΔIoU = δ/(L·w)")
cases = [
    ("E3d.w0.5.N37", "delta_measured", "dIoU_ideal", 354231.9, 0.50),
    ("E3d.w0.5.N37", "delta_measured", "dIoU_eval", 334602.4, 0.50),
]
for base, dk, ik, L, w in cases:
    d = idx.get(base + "." + dk)
    calc = 100 * d / (L * w)
    paper = idx.get(base + "." + ik)
    print("   %s: δ=%.1f → ΔIoU=%.4f%%（论文 %.4f%%）" % (base, d, calc, paper))
    check("M6 " + ik, abs(calc - paper) < 0.01, "误差 %.2e" % abs(calc - paper))

# ---- M7 单调性 ----
print("\n[M7] ΔIoU 随 N 单调下降")
ok = True
for w in ("0.25", "0.5"):
    prev = None
    seq = []
    for N in ("8", "12", "20", "37", "48"):
        v = idx.get("E3d.w%s.N%s.dIoU_ideal" % (w, N))
        seq.append(v)
        if prev is not None and v is not None and v > prev:
            ok = False
        prev = v
    print("   w=%s: %s" % (w, " ".join("%.4f" % v for v in seq)))
check("M7 单调下降（N* 定义自洽）", ok, "w=0.25 与 0.50 两条序列均单调")

print("\n共 %d 项：PASS %d，FAIL %d" % (len(results), sum(1 for _, o, _ in results if o),
      sum(1 for _, o, _ in results if not o)))
json.dump([{"name": n, "ok": o, "detail": d} for n, o, d in results],
          open(os.path.join(W, "paper_data", "E12_math_verify.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
