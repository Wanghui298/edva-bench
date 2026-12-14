#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""render_reference.py —— 仓库自带的**参考渲染器**（ezdxf + matplotlib 后端）。

它存在的意义：让 `s5_calibrate.py --renderer` 开箱即用，任何人都能在没有任何私有代码的情况下
把五步协议跑起来（并亲眼看到 S2 不过）。

注意：这**不是**论文里那个 「ours」渲染器。论文的 ours 属于作者的私有流水线，未随仓库发布
（见 docs/数据边界.md）；本脚本只是把 ezdxf 的 matplotlib 后端包了一层，行为对应论文表 30 的
`ezdxf+matplotlib` 一行。

用法：
    python scripts/render_reference.py --dxf data/fixture.dxf --out out/fx.png --ppm 6 --lw 0.25
"""
import argparse
import os

import matplotlib
matplotlib.use("Agg")          # 无显示环境
import matplotlib.pyplot as plt   # noqa: E402
import ezdxf                      # noqa: E402
from ezdxf.addons.drawing import Frontend, RenderContext, config, layout   # noqa: E402
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend              # noqa: E402


def render(dxf_path, png_path, ppm=6.0, lw_mm=None):
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()

    # 图幅：按 DXF 实际范围 + ppm 换算英寸
    bbox = ezdxf.bbox.extents(msp)
    w_mm = max((bbox.extmax.x - bbox.extmin.x), 1.0)
    h_mm = max((bbox.extmax.y - bbox.extmin.y), 1.0)
    fig_w_in = w_mm / 25.4
    fig_h_in = h_mm / 25.4
    fig = plt.figure(figsize=(fig_w_in, fig_h_in),
                     dpi=ppm * 25.4)      # ppm 像素/毫米 → dpi
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()

    ctx = RenderContext(doc)
    backend = MatplotlibBackend(ax)
    cfg = config.Configuration(
        background_policy=config.BackgroundPolicy.WHITE,
        color_policy=config.ColorPolicy.BLACK,
        # 线宽策略：按 DXF 的 lineweight 属性（若指定 lw_mm 则统一覆盖）
        lineweight_policy=(config.LineweightPolicy.ABSOLUTE if lw_mm is None
                           else config.LineweightPolicy.ABSOLUTE),
    )
    Frontend(ctx, backend, config=cfg).draw_layout(msp, finalize=True)

    if lw_mm is not None:
        # 统一覆盖线宽（mm → pt）。ezdxf 的图元会落到 lines / patches / collections 三类容器里，
        # 三类都要设，否则部分图元仍用 DXF 自带 lineweight，导致 S2 读成"三档相同"。
        lw_pt = lw_mm / 25.4 * 72.0
        for ln in ax.get_lines():
            ln.set_linewidth(lw_pt)
        for pt in ax.patches:
            pt.set_linewidth(lw_pt)
        for col in ax.collections:
            try:
                col.set_linewidth(lw_pt)
            except Exception:
                pass

    os.makedirs(os.path.dirname(os.path.abspath(png_path)) or ".", exist_ok=True)
    fig.savefig(png_path, dpi=ppm * 25.4, facecolor="white")
    plt.close(fig)
    return png_path


def main():
    ap = argparse.ArgumentParser(description="参考渲染器：DXF → PNG（ezdxf + matplotlib）")
    ap.add_argument("--dxf", required=True)
    ap.add_argument("--out", required=True, help="输出 PNG 路径")
    ap.add_argument("--ppm", type=float, default=6.0, help="像素/毫米")
    ap.add_argument("--lw", type=float, default=None, help="统一线宽（mm）；不给则用 DXF 自带 lineweight")
    a = ap.parse_args()
    p = render(a.dxf, a.out, a.ppm, a.lw)
    print("已渲染：", p)


if __name__ == "__main__":
    main()
