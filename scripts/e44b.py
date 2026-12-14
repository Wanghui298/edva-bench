"""E44b.py：正确的带重叠律 —— 对称差 = 2·min(d, w)（不是我先前口误的 3d−w）。

推导：两条宽 w 的笔画带，中心线相距 d（d ≤ w）。
  |A Δ B| = |A| + |B| − 2|A∩B| = 2w − 2(w − d) = **2d**
  ⇒ 单位长的对称差 = 2·min(d, w)，即本文 δ 的系数形式是**精确的**。

圆→N 边形时沿边的偏差按抛物线分布 d(t) = s·4t(1−t)（顶点 0、边中点 s），
于是 实测/解析 = E[ min(d(t), w) ] / min(s, w)，记 u = s/w：

  u ≤ 1 时：κ = E[4t(1−t)] = **2/3 = 0.6667**（与 s 无关！）
  u > 1 时：κ = E[ min(u·4t(1−t), 1) ] → 随 u 增大趋近 1

这解释了：过渡段实测 0.68–0.80（≈2/3）、钳制段 0.98–1.01（→1）、弧的 0.70（同为 2/3 平均偏差）。
"""
import json
import os

import numpy as np

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")


def kappa_pred(u, T=4001):
    t = (np.arange(T) + 0.5) / T
    dnorm = 4.0 * t * (1.0 - t)          # d/s
    d = u * dnorm                        # d/w
    return float(np.mean(np.minimum(d, 1.0)) / min(u, 1.0))


print("=== 带重叠律：κ(u) ===")
curve = []
for u in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.2, 1.5, 2.0, 3.0, 5.0):
    kp = kappa_pred(u)
    curve.append(dict(u=u, kappa=round(kp, 4)))
    print("  u = s/w = %.2f → κ 预测 %.4f" % (u, kp))

# ---- 与 E26 实测分箱对照 ----
e26 = json.load(open(os.path.join(D, "E26_kappa_regime.json"), encoding="utf-8"))
print("\n=== 实测分箱（E26）vs 预测 ===")
print("  u 区间          n     弦高(px)   实测κ   预测κ")
cmp_rows = []
for b in e26["bins"]:
    u_mid = (b["u_lo"] + b["u_hi"]) / 2
    kp = kappa_pred(max(0.05, u_mid))
    cmp_rows.append(dict(u_lo=b["u_lo"], u_hi=b["u_hi"], n=b["n"], px=b.get("px_median"),
                         k_meas=b["kappa_median"], k_pred=round(kp, 4)))
    print("  [%.2f, %.2f)  %5d   %5.2f    %.3f   %.3f" %
          (b["u_lo"], b["u_hi"], b["n"], b.get("px_median", 0), b["kappa_median"], kp))

# 统计：非亚像素分箱的平均偏差
sel = [c for c in cmp_rows if (c["px"] or 0) >= 0.1]
if sel:
    diffs = [abs(c["k_meas"] - c["k_pred"]) for c in sel]
    print("\n  非亚像素分箱（弦高 ≥0.1 px，%d 个）：实测与预测的平均绝对偏差 %.3f" %
          (len(sel), float(np.mean(diffs))))

json.dump(dict(law="XOR/单位长 = 2·min(d,w)；κ(u)=E[min(u·4t(1−t),1)]/min(u,1)",
               curve=curve, compare=cmp_rows),
          open(os.path.join(D, "E44_band_law.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n写入 E44_band_law.json")
