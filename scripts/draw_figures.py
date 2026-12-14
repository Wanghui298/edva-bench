"""draw_figures.py：画论文的三张图（英文标注，避免中文字体缺失）。

图 1  五台评价器 × 五类图元的命中率矩阵（热力图）
图 2  ΔIoU–N 曲线：实测 vs 解析（两种笔宽）
图 3  临界边数 N* 随阈值变化（两种笔宽）

用法：python draw_figures.py --dir paper_data --out paper_v2/figures
"""
import argparse
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def fig1(data, out):
    impls = ["ours", "ezdxf-matplotlib", "ezdxf-pymupdf", "custom"]
    kinds = ["spline", "ellipse", "hatch", "block", "line50"]
    labels = ["SPLINE", "ELLIPSE", "HATCH", "NESTED BLOCK", "LINE"]
    M = np.array([[data[i][k]["mean"] for k in kinds] for i in impls])
    fig, ax = plt.subplots(figsize=(6.4, 3.2), dpi=300)
    im = ax.imshow(M, cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(labels))); ax.set_xticklabels(labels, fontsize=9)
    ax.set_yticks(range(len(impls))); ax.set_yticklabels(impls, fontsize=9)
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            ax.text(j, i, "%.2f" % M[i, j], ha="center", va="center",
                    fontsize=9, color="black")
    ax.set_title("Entity hit rate by evaluator (mean of 5 instances)", fontsize=10)
    fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print("图1 ->", out, "｜矩阵", M.shape)


def fig2(e3d, out):
    rows = e3d["rows"]
    fig, ax = plt.subplots(figsize=(6.4, 3.6), dpi=300)
    for w, style in ((0.25, "o-"), (0.5, "s-")):
        sel = sorted([r for r in rows if abs(r["w"] - w) < 1e-9], key=lambda r: r["N"])
        xs = [r["N"] for r in sel]
        ys = [r["dIoU_measured_pct_ideal"] for r in sel]
        ya = [r["dIoU_analytic_pct_ideal"] for r in sel]
        ax.plot(xs, ys, style, label="measured, w=%.2f mm" % w, markersize=5)
        ax.plot(xs, ya, "--", alpha=0.7, label="analytic, w=%.2f mm" % w)
    ax.set_xlabel("polygon edge count N"); ax.set_ylabel("page-level $\\Delta$IoU (%)")
    ax.set_title("Measured versus analytic $\\Delta$IoU (industrial drawing, 32 circles)", fontsize=10)
    ax.legend(fontsize=7, frameon=False)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print("图2 ->", out)


def fig3(e8, out):
    thrs = [0.1, 0.2, 0.5, 1.0]
    fig, ax = plt.subplots(figsize=(6.0, 3.4), dpi=300)
    width = 0.35
    x = np.arange(len(thrs))
    for k, w in enumerate(["0.25", "0.5"]):
        vals = []
        for t in thrs:
            v = e8["by_width"][w]["Nstar"].get(str(t))
            vals.append(v if v is not None else 48)
        bars = ax.bar(x + (k - 0.5) * width, vals, width, label="w = %s mm" % w)
        for b, v, t in zip(bars, vals, thrs):
            note = "≥48" if (t == 0.1) else "%d" % v
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.6, note,
                    ha="center", fontsize=7)
    ax.set_xticks(x); ax.set_xticklabels(["%.1f%%" % t for t in thrs])
    ax.set_xlabel("detection threshold $\\delta_{thr}$")
    ax.set_ylabel("critical edge count $N^*$")
    ax.set_title("Critical edge count versus detection threshold", fontsize=10)
    ax.legend(fontsize=8, frameon=False)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print("图3 ->", out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    d = a.dir

    fig1(json.load(open(os.path.join(d, "E0b4_five_instances.json"), encoding="utf-8")),
         os.path.join(a.out, "fig1_coverage.png"))
    fig2(json.load(open(os.path.join(d, "E3d_analytic_vs_measured.json"), encoding="utf-8")),
         os.path.join(a.out, "fig2_delta_iou.png"))
    fig3(json.load(open(os.path.join(d, "E8_detection_curve.json"), encoding="utf-8")),
         os.path.join(a.out, "fig3_nstar.png"))


if __name__ == "__main__":
    main()

