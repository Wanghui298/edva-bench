"""e12_fig_vars.py：画变量关系图（图 4）并写入论文。"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

W = r"./\user\Documents\deepseek-harness\default-workspace"
OUT = os.path.join(W, "paper_bench", "figures")
os.makedirs(OUT, exist_ok=True)

plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DengXian']
plt.rcParams['axes.unicode_minus'] = False

fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=300)
ax.set_xlim(0, 10)
ax.set_ylim(0, 6)
ax.axis("off")


def box(x, y, w, h, text, color="#eef3fb"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08",
                                fc=color, ec="#33507a", lw=1.2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=9)


def arrow(x1, y1, x2, y2, label="", dx=0.1, dy=0.15):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                                 mutation_scale=11, lw=1.1, color="#33507a"))
    if label:
        ax.text((x1 + x2) / 2 + dx, (y1 + y2) / 2 + dy, label, fontsize=8, color="#7a4b00")


box(0.3, 4.4, 2.5, 1.1, "页墨长度\n$L_{ideal}$（全实体）\n$L_{eval}$（可渲染）")
box(0.3, 2.6, 2.5, 1.1, "笔宽 $w$\n（mm → px）")
box(0.3, 0.8, 2.5, 1.1, "退化量 $\\delta(N)$\n$=2\\pi r\\cdot2\\min(s,w)$")

box(3.6, 2.7, 2.4, 1.1, "页级指标\n$\\Delta IoU=\\delta/(L\\cdot w)$")
box(6.7, 2.7, 2.4, 1.1, "临界边数\n$N^*(\\delta_{thr},w)$")
box(6.7, 0.8, 2.4, 1.1, "判定结论\n合格 / 不合格", color="#f6ecec")
box(3.6, 0.8, 2.4, 1.0, "校准系数 $\\kappa$\n实测/解析 ≈ 0.7–1.2", color="#eef7ee")

arrow(2.9, 4.9, 3.6, 3.5, "$1/L$", -0.55, 0.15)
arrow(2.9, 3.1, 3.6, 3.2, "$1/w$", -0.55, 0.1)
arrow(2.9, 1.4, 3.6, 2.8, "$\\delta$", -0.45, 0.05)
arrow(6.0, 3.25, 6.7, 3.25, "", 0, 0.2)
arrow(7.9, 2.7, 7.9, 1.9, "$N>N^*$", 0.15, 0)
arrow(6.0, 1.3, 6.7, 1.3, "修正", 0, 0.2)

ax.text(0.3, 5.85, "图 4　变量关系：分母口径（$L$）、笔宽、退化量与临界边数如何共同决定判定",
        fontsize=9.5, weight="bold")

p = os.path.join(OUT, "fig4_vars.png")
fig.savefig(p, bbox_inches="tight", facecolor="white")
plt.close(fig)
print("已生成", p, os.path.getsize(p) // 1024, "KB")
