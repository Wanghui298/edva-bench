"""e55.py：κ 的闭环分解（③）与 N 分层复算（⑤），一个脚本两件事。

定义先分清（这是审稿人最容易挑的地方）：
  κ        = δ_实测 / δ_解析，其中 δ_解析 用**最大弦高** s（本文 2.7 节的写法）
  κ_mean   = δ_实测 / δ_解析(mean)，δ_解析(mean) = (2/3)·δ_解析
           —— 它把"沿周长取平均"这一项除掉，剩下的就只是**渲染口径**造成的偏差
  理论：若渲染笔宽等于名义值，则 κ 应等于 2/3；κ_mean 应等于 1。
  实测：κ_mean ≈ w_eff / w（有效线宽比），可与 E48 的量测直接对账。

N 分层（⑤）：把包里所有带 (N, ratio) 的记录汇总，按 N 分组取中位。
"""
import glob
import json
import os

import numpy as np

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")

# ---------- 收集全部 (w, N, ratio) ----------
recs = []
for p in glob.glob(os.path.join(D, "E3d_*.json")) + glob.glob(os.path.join(D, "*", "e3d.json")):
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception:
        continue
    rows = d if isinstance(d, list) else d.get("rows", [])
    for r in rows:
        if isinstance(r, dict) and isinstance(r.get("ratio"), (int, float)) and r.get("N"):
            recs.append((float(r.get("w", 0.25)), int(r["N"]), float(r["ratio"])))
print("收集到 %d 条 (w, N, κ) 记录，来自 %d 个文件" % (len(recs), len(glob.glob(os.path.join(D, "*", "e3d.json")))))

kappa = np.array([r[2] for r in recs])
print("κ 全体：中位 %.4f ｜ IQR [%.4f, %.4f]" % (np.median(kappa), *np.percentile(kappa, [25, 75])))

# ---------- ③ 闭环分解 ----------
print("\n=== ③ κ 闭环分解 ===")
out3 = {"definitions": {
    "kappa": "δ_实测 / δ_解析(max sagitta)",
    "kappa_mean": "δ_实测 / ((2/3)·δ_解析) = κ / (2/3)",
}, "by_w": {}}
for w in sorted({r[0] for r in recs}):
    sub = np.array([r[2] for r in recs if abs(r[0] - w) < 1e-9])
    if sub.size == 0:
        continue
    k_med = float(np.median(sub))
    k_mean = k_med / (2.0 / 3.0)
    # 该笔宽下由像素量化得到的有效线宽比（6 px/mm；E48 实测同口径）
    px = w * 6.0
    w_eff_ratio = max(1.0, round(px)) / px
    out3["by_w"]["%.2f" % w] = dict(n=int(sub.size), kappa_median=round(k_med, 4),
                                    kappa_mean=round(k_mean, 4),
                                    w_eff_ratio_theory=round(w_eff_ratio, 3),
                                    residual_pct=round(100 * (k_mean / w_eff_ratio - 1), 1))
    print("  w=%.2f mm ｜ n=%4d ｜ κ 中位 %.4f ｜ κ_mean %.4f ｜ 量化预测 w_eff/w %.3f ｜ 残差 %+.1f%%"
          % (w, sub.size, k_med, k_mean, w_eff_ratio, 100 * (k_mean / w_eff_ratio - 1)))
out3["note"] = ("κ 与 2/3 的差，被拆成两个可分离因子："
                "①沿周长取平均（固定 2/3，几何结论）；"
                "②有效线宽相对名义值的放大（渲染口径，随 w 与 ppm 变化）。"
                "把 ①除掉后的 κ_mean 直接与 ②对账。")
json.dump(out3, open(os.path.join(D, "E55_kappa_closure.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

# ---------- ⑤ N 分层复算 ----------
print("\n=== ⑤ 按 N 分层 ===")
out5 = {}
for N in sorted({r[1] for r in recs}):
    sub = [r[2] for r in recs if r[1] == N]
    out5[str(N)] = dict(n=len(sub), median=round(float(np.median(sub)), 4))
for N, v in out5.items():
    print("  N=%-3s n=%5d 中位 %.4f" % (N, v["n"], v["median"]))
json.dump(out5, open(os.path.join(D, "E55_by_N.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n写入 E55_kappa_closure.json、E55_by_N.json")
