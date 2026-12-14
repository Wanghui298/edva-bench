"""analyze_mass2.py：基于原始渲染器的 276 组 —— 分状态 κ 拟合、散点、热力图、L 消融。"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import pathlib
W = str(pathlib.Path(__file__).resolve().parent)  # 脚本所在目录
DATA_DIR = os.path.join(W, "data") if os.path.isdir(os.path.join(W, "data")) else os.path.join(W, "paper_data")
rows = json.load(open(os.path.join(DATA_DIR, "E14_mass_measured.json"), encoding="utf-8"))
L_IDEAL, L_EVAL = 354231.9, 334602.4

valid = [x for x in rows if x["w"] >= 0.25 and x["s"] * x["r"] >= 0.025
         and x["delta_measured"] > 0 and x["kappa"] is not None]
# 去掉统计上不可测的极端（κ>3 属渲染噪声点，占比极少，单列报告）
noise = [x for x in valid if x["kappa"] > 3.0]
clean = [x for x in valid if x["kappa"] <= 3.0]
unclamped = [x for x in clean if x["s"] <= x["w"]]
clamped = [x for x in clean if x["s"] > x["w"]]
print("有效 %d：噪声(κ>3) %d，干净 %d（未钳制 %d，钳制 %d）" %
      (len(valid), len(noise), len(clean), len(unclamped), len(clamped)))


def fit(xs, ys):
    xs = np.array(xs, float)
    ys = np.array(ys, float)
    slope = float((xs * ys).sum() / (xs * xs).sum())
    r2 = 1 - float(((ys - slope * xs) ** 2).sum() / ((ys - ys.mean()) ** 2).sum())
    return slope, r2


out_fit = {}
for name, sub in (("未钳制 s≤w", unclamped), ("钳制 s>w", clamped), ("干净合并", clean)):
    k, r2 = fit([x["delta_analytic"] for x in sub], [x["delta_measured"] for x in sub])
    ks = [x["kappa"] for x in sub]
    out_fit[name] = dict(n=len(sub), kappa=round(k, 4), r2=round(r2, 4),
                         med=round(float(np.median(ks)), 3))
    print("%-8s n=%3d κ̂=%.4f R²=%.4f κ中位=%.3f κ范围=%.2f–%.2f" %
          (name, len(sub), k, r2, float(np.median(ks)), min(ks), max(ks)))

# ---- 图 5 散点 ----
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False
fig, ax = plt.subplots(figsize=(6.8, 4.6), dpi=300)
xu = [x["delta_analytic"] for x in unclamped]
yu = [x["delta_measured"] for x in unclamped]
xc = [x["delta_analytic"] for x in clamped]
yc = [x["delta_measured"] for x in clamped]
ax.scatter(xu, yu, s=16, c="#1f6feb", alpha=0.7, label="未钳制 s≤w（n=%d）" % len(xu))
ax.scatter(xc, yc, s=16, c="#d95f02", alpha=0.7, label="钳制 s>w（n=%d）" % len(xc))
ku, _ = fit(xu, yu)
xmax = max(max(xu + xc), 1)
ax.plot([0, xmax], [0, ku * xmax], "k--", lw=1.3, label="κ=%.3f（未钳制，无截距回归）" % ku)
ax.plot([0, xmax], [0, xmax], color="0.7", lw=1, label="y = x")
ax.set_xlabel("δ_解析 / mm²")
ax.set_ylabel("δ_实测 / mm²")
ax.set_title("图 5　渲染实测对解析模型（276 组中 %d 组用于拟合，κ>3 的 %d 组噪声点未显示）" % (len(clean), len(noise)))
ax.legend(fontsize=8)
fig.savefig(os.path.join(W, "paper_bench", "figures", "fig5_scatter.png"), bbox_inches="tight", facecolor="white")
plt.close(fig)

# ---- 图 6 热力图（每 (N,w) 对 r 取平均 ΔIoU）----
NS = sorted({x["N"] for x in clean})
WS = sorted({x["w"] for x in clean}, reverse=True)
mat = np.zeros((len(WS), len(NS)))
for x in clean:
    mat[WS.index(x["w"]), NS.index(x["N"])] += 100 * x["delta_measured"] / (L_IDEAL * x["w"])
cnt = np.zeros_like(mat)
for x in clean:
    cnt[WS.index(x["w"]), NS.index(x["N"])] += 1
mat = np.divide(mat, cnt, out=np.full_like(mat, np.nan), where=cnt > 0)
mm = np.ma.masked_invalid(mat)
fig, ax = plt.subplots(figsize=(9.5, 3.2), dpi=300)
im = ax.imshow(mm, aspect="auto", cmap="viridis_r", extent=[NS[0] - 2, NS[-1] + 2, -0.5, len(WS) - 0.5])
ax.set_yticks(range(len(WS)))
ax.set_yticklabels(["%.2f mm" % w for w in WS])
ax.set_xlabel("边数 N")
ax.set_ylabel("笔宽 w")
ax.set_title("图 6　单圆退化折合到 A 图页墨口径的页级 ΔIoU（%，白线 0.5% / 黑线 0.2% 阈值）")
try:
    cs = ax.contour(NS, range(len(WS)), mm.filled(0.0), levels=[0.2, 0.5],
                    colors=["white", "black"], linewidths=1.3)
    ax.clabel(cs, fmt="%.1f%%")
except Exception as e:
    print("轮廓绘制跳过:", e)
fig.colorbar(im, ax=ax, label="ΔIoU / %")
fig.savefig(os.path.join(W, "paper_bench", "figures", "fig6_heatmap.png"), bbox_inches="tight", facecolor="white")
plt.close(fig)

# ---- L 消融 ----
print("\nL 口径消融（按 w 汇总干净组）：")
for w in WS:
    sub = [x for x in clean if x["w"] == w]
    d_tot = sum(x["delta_measured"] for x in sub)
    di = 100 * d_tot / (L_IDEAL * w)
    de = 100 * d_tot / (L_EVAL * w)
    print("  w=%.2f: ΔIoU_ideal=%.4f%%  ΔIoU_eval=%.4f%%  差 %.4f 个百分点" % (w, di, de, de - di))

# 与论文口径一致的 N≤48 子集
sub48 = [x for x in clean if x["N"] <= 48]
un48 = [x for x in sub48 if x["s"] <= x["w"]]
k48 = fit([x["delta_analytic"] for x in un48], [x["delta_measured"] for x in un48])
ks48 = [x["kappa"] for x in un48]
print("N≤48 未钳制: n=%d κ̂=%.4f κ中位=%.3f κ范围=%.2f–%.2f" %
      (len(un48), k48[0], float(np.median(ks48)), min(ks48), max(ks48)))
json.dump(dict(n_valid=len(valid), n_clean=len(clean), n_noise=len(noise),
               n_unclamped=len(unclamped), n_clamped=len(clamped), fits=out_fit),
          open(os.path.join(DATA_DIR, "E14_mass_fit.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("写入 E14_mass_fit.json")
