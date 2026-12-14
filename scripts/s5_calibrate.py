#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""s5_calibrate.py —— 五步协议（S1–S5）标定驱动。

English summary
---------------
Five-step protocol (S1–S5) calibration driver. Default mode `--recorded` prints Table 30 of the
paper verbatim (transcribed into data/table30_verdicts.json); `--derive` recomputes S1/S2 from the
shipped JSON (different convention, cross-check only); `--renderer` runs the live calibration
(S1 inventory + S2 three-level separability) against any renderer command you supply.

Bottom line this repository wants to be seen: NO open-source renderer passes the five-step
protocol — including ours. See docs/five-step-protocol-en.md.

设计原则
--------
1. **与论文一致**：默认 `--recorded` 模式打印的表来自 `data/table30_verdicts.json`，
   该文件是**论文表 30 的逐字转录**（含来源声明），不由脚本重新推算，避免与正文数字漂移。
2. **可复算**：`--derive` 模式从 `data/E0b3_five_implementations.json` 现场推导 S1/S2，
   用于核对转录值与原始产物的方向是否一致（两者口径不同，**以论文表 30 为准**）。
3. **能标定你自己的渲染器**：`--renderer` 模式跑 S1（清单）与 S2（三档可分性）。
4. 脚本不发明任何数字：所有读数来自 `data/` 下的 JSON 或你现场渲染的 PNG。

用法
----
    python scripts/s5_calibrate.py --recorded          # ① 复现论文表 30 的判定（推荐）
    python scripts/s5_calibrate.py --derive            # ② 从原始 JSON 推导 S1/S2（口径不同，仅作核对）
    python scripts/s5_calibrate.py --renderer "python my_render.py {dxf} {png} --ppm {ppm} --lw {lw}"

本仓库希望被看到的一条事实
--------------------------
    **目前没有任何一个开源渲染器能通过五步协议——包括本文自己的渲染器。**
    四个实现的最好成绩是「四步通过 + 一项原理性不可测」（本文修复版，12 px/mm）。
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")


def load(name):
    p = os.path.join(DATA, name)
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def print_table(rows):
    widths = [max(len(str(r[i])) for r in rows) for i in range(len(rows[0]))]
    for i, r in enumerate(rows):
        print("  ".join(str(c).ljust(widths[j]) for j, c in enumerate(r)))
        if i == 0:
            print("  ".join("-" * widths[j] for j in range(len(widths))))


# ------------------------------------------------------------------ 记录模式
def run_recorded():
    rec = load("table30_verdicts.json")
    if rec is None:
        print("！缺少 data/table30_verdicts.json")
        return 2

    print("=" * 92)
    print("五步协议 · 记录模式（数据源：data/table30_verdicts.json = 论文表 30 逐字转录）")
    print("=" * 92)
    rows = [["实现", "S1 覆盖", "S2 三档(6/12 px/mm)", "S3 嵌套块", "S4 poly36",
             "S4 arc2line", "S5 波动", "结论"]]
    for it in rec["implementations"]:
        rows.append([it["name"], it["S1"], it["S2"], it["S3"], it["S4_poly36"],
                     it["S4_arc2line"], it["S5"], it["verdict"]])
    print_table(rows)
    print()
    print("判据（详见 docs/五步协议.md）：")
    for k in ("S1", "S2", "S3", "S4", "S5"):
        print("  %s：%s" % (k, rec["_criteria"][k]))
    s = rec["summary"]
    print()
    print("结论：**%d / %d 个实现五步全过。**" % (s["passed_all_five"], s["total"]))
    print("  最好成绩：", s["best"])
    sweep = s["arc2line_resolution_sweep"]
    print("  arc2line 的分辨率扫描：", " → ".join("%s px/mm %s" % (k, sweep[k]) for k in ("6", "12", "24", "36")))
    print("     " + sweep["note"])
    print("=" * 92)
    return 0


# ------------------------------------------------------------------ 推导模式
def run_derive():
    e0b3 = load("E0b3_five_implementations.json")
    if e0b3 is None:
        print("！缺少 data/E0b3_five_implementations.json")
        return 2
    print("=" * 78)
    print("五步协议 · 推导模式（从 data/E0b3_five_implementations.json 现场推导）")
    print("注意：本表口径与论文表 30 不同（E0b3 只含部分实体类与 12 px/mm 的线宽像素值），")
    print("      因此**以论文表 30 为准**；本模式只用于核对产物方向是否一致。")
    print("=" * 78)
    rows = [["实现", "记录的指标项", "命中率>0 的项", "线宽像素值"]]
    for impl, rec in e0b3.items():
        keys = [k for k, v in rec.items() if isinstance(v, (int, float))]
        pos = [k for k in keys if rec[k] > 0]
        widths = [rec[k] for k in ("w013_px", "w025_px", "w050_px") if isinstance(rec.get(k), (int, float))]
        rows.append([impl, str(len(keys)), str(len(pos)), "/".join("%.1f" % x for x in widths) or "—"])
    print_table(rows)
    print()
    print("读法：线宽像素值三档互不相同 ⇒ 可区分；本文件是 12 px/mm 口径。")
    return 0


# ------------------------------------------------------------------ 现场模式
def inventory(dxf_path):
    import collections

    import ezdxf
    doc = ezdxf.readfile(dxf_path)
    return dict(collections.Counter(e.dxftype() for e in doc.modelspace()))


def measure_width(png_path, ppm):
    """测量有效笔画厚度（mm）：在**竖直方向**统计连续墨迹游程，取中位数。

    原理：fixture 里的线宽测试线是水平线，其竖直厚度即笔画宽度（像素）。
    只统计 ≤ 40 px 的短游程（排除竖线、填充块），取中位数后再除以 ppm 得毫米。

    这与论文 4.1.2 的「墨迹面积 ÷ 线长」口径不同，但同样只衡量**可分性**；
    绝对值不可与论文表 13 交叉引用——这也是 docs/五步协议.md 强调「口径必须声明」的原因。
    """
    from PIL import Image
    im = Image.open(png_path).convert("L")
    w, h = im.size
    px = im.load()
    runs = []
    for x in range(0, w, 2):            # 隔列采样，够稳且快
        run = 0
        for y in range(h):
            if px[x, y] < 200:
                run += 1
            else:
                if 1 <= run <= 40:
                    runs.append(run)
                run = 0
        if 1 <= run <= 40:
            runs.append(run)
    if not runs:
        return 0.0
    runs.sort()
    med = runs[len(runs) // 2]
    return med / ppm


def run_renderer_mode(cmd, ppm, out_json):
    fx = os.path.join(DATA, "fixture.dxf")
    if not os.path.exists(fx):
        print("！缺少 data/fixture.dxf")
        return 2
    print("S1 列清单（fixture 实体类型）：", inventory(fx))
    print()
    outdir = os.path.join(ROOT, "out", "s5")
    os.makedirs(outdir, exist_ok=True)
    res = {}
    for lw in ("0.13", "0.25", "0.50"):
        png = os.path.join(outdir, "fx_w%s.png" % lw.replace(".", ""))
        c = cmd.format(dxf=fx, png=png, ppm=ppm, lw=lw)
        print("渲染 lw=%-5s mm …" % lw, end=" ")
        r = subprocess.run(c, shell=True, capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(png):
            print("失败：", (r.stderr or r.stdout)[-200:].replace("\n", " "))
            return 2
        res[lw] = measure_width(png, ppm)
        print("有效线宽 ≈ %.3f mm" % res[lw])
    distinct = len({round(v, 3) for v in res.values()})
    verdict = "PASS" if distinct == 3 else "FAIL"
    print()
    print("S2 断言线宽：三档可分数 = %d ｜ 判定 = %s" % (distinct, verdict))
    print("   判据：三档必须互不相同；最细线 0.13 mm 在 %.1f px/mm 下应 ≥ 1 像素" % ppm)
    if out_json:
        os.makedirs(os.path.dirname(out_json) or ".", exist_ok=True)
        with open(out_json, "w", encoding="utf-8") as fh:
            json.dump({"ppm": ppm, "widths_mm": res, "distinct": distinct, "S2": verdict},
                      fh, ensure_ascii=False, indent=1)
        print("   明细已写入", out_json)
    print()
    print("S3–S5 的执行方式见 docs/五步协议.md 第 2 节。")
    return 0


def main():
    ap = argparse.ArgumentParser(description="五步协议（S1–S5）标定驱动")
    ap.add_argument("--recorded", action="store_true", help="打印论文表 30 的判定（默认行为）")
    ap.add_argument("--derive", action="store_true", help="从原始 JSON 推导 S1/S2（口径不同，仅核对）")
    ap.add_argument("--renderer", default=None, help="渲染命令模板，含 {dxf} {png} {ppm} {lw}")
    ap.add_argument("--ppm", type=float, default=6.0)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    if a.renderer:
        return run_renderer_mode(a.renderer, a.ppm, a.out)
    if a.derive:
        return run_derive()
    return run_recorded()


if __name__ == "__main__":
    sys.exit(main())
