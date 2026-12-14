"""gen_facts.py：把论文要引用的每一个数字抽成账本 paper_facts.json。

原则：
    · 只从**已有产物**（JSON）里取值，不手抄
    · 每个数字带：值、口径、公式、来源文件 + 字段路径
    · 派生量（如 ΔIoU、N*）显式写出公式，verify_facts.py 会按公式独立复算

用法：python gen_facts.py --out paper_data
"""
import argparse
import json
import math
import os

# ---- 路径自适配：本地 paper_data/ 或公开包 data/ ----
def _data_dir():
    for c in ('paper_data', 'data'):
        if os.path.isdir(c):
            return c
    return 'paper_data'
DATA_DIR = _data_dir()


def load(p):
    return json.load(open(p, encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", dest="outdir", required=True)
    a = ap.parse_args()
    d = a.outdir

    facts = []

    def add(fid, value, unit, formula, source, note=""):
        facts.append(dict(id=fid, value=value, unit=unit, formula=formula,
                          source=source, note=note))

    # ---------- E3d ----------
    if os.path.exists(os.path.join(d, "E3d_analytic_vs_measured.json")):
        e3d = load(os.path.join(d, "E3d_analytic_vs_measured.json"))
        L = e3d["L_page_definitions"]
        add("E3d.L_ideal", L["ideal_all_entities"], "mm",
            "全部实体展平后中心线总长（含 SPLINE/ELLIPSE）",
            "E3d_analytic_vs_measured.json#L_page_definitions.ideal_all_entities")
        add("E3d.L_eval", L["evaluator_supported"], "mm",
            "仅渲染器支持的实体类型（LINE/LWPOLYLINE/CIRCLE/ARC）",
            "E3d_analytic_vs_measured.json#L_page_definitions.evaluator_supported")
        add("E3d.n_circles", e3d["n_circles"], "个", "3≤r≤50mm 的 CIRCLE 计数",
            "E3d_analytic_vs_measured.json#n_circles")
        for row in e3d["rows"]:
            w, N = row["w"], row["N"]
            tag = "w%g.N%d" % (w, N)
            add("E3d.%s.delta_measured" % tag, row["delta_measured"], "mm²",
                "圆多边形化后渲染，比较真圆与 N 边形的 XOR 面积",
                "E3d_analytic_vs_measured.json#rows[%g,%d].delta_measured" % (w, N))
            add("E3d.%s.delta_analytic" % tag, row["delta_analytic"], "mm²",
                "Σ 2πr·2·min(r(1−cos(π/N)), w)",
                "E3d_analytic_vs_measured.json#rows[%g,%d].delta_analytic" % (w, N))
            add("E3d.%s.dIoU_ideal" % tag, row["dIoU_measured_pct_ideal"], "%",
                "100·δ_measured/(L_ideal·w)",
                "E3d_analytic_vs_measured.json#rows[%g,%d].dIoU_measured_pct_ideal" % (w, N))
            add("E3d.%s.dIoU_eval" % tag, row["dIoU_measured_pct_eval"], "%",
                "100·δ_measured/(L_eval·w)",
                "E3d_analytic_vs_measured.json#rows[%g,%d].dIoU_measured_pct_eval" % (w, N))
            add("E3d.%s.dIoU_analytic" % tag, row["dIoU_analytic_pct_ideal"], "%",
                "100·δ_analytic/(L_ideal·w)",
                "E3d_analytic_vs_measured.json#rows[%g,%d].dIoU_analytic_pct_ideal" % (w, N))
            add("E3d.%s.ratio" % tag, row["ratio"], "比例", "δ_measured/δ_analytic",
                "E3d_analytic_vs_measured.json#rows[%g,%d].ratio" % (w, N))

    # ---------- E8 ----------
    if os.path.exists(os.path.join(d, "E8_detection_curve.json")):
        e8 = load(os.path.join(d, "E8_detection_curve.json"))
        for w, blk in e8["by_width"].items():
            for thr, nstar in blk["Nstar"].items():
                add("E8.Nstar.w%s.thr%s" % (w, thr), nstar, "边",
                    "max{N : ΔIoU(N;w) ≥ thr}",
                    "E8_detection_curve.json#by_width[%s].Nstar[%s]" % (w, thr))

    # ---------- E6 ----------
    if os.path.exists(os.path.join(d, "E6_baseline.json")):
        e6 = load(os.path.join(d, "E6_baseline.json"))
        add("E6.visible_pipeline", e6["visible_circles_pipeline"], "个", "交付件中 r≥1mm 的 CIRCLE 数",
            "E6_baseline.json#visible_circles_pipeline")
        add("E6.visible_naive", e6["visible_circles_naive"], "个",
            "把所有 CIRCLE/ARC 拆成 36 段折线后的 CIRCLE 数",
            "E6_baseline.json#visible_circles_naive")

    # ---------- E1 ----------
    if os.path.exists(os.path.join(d, "E1_synthetic.json")):
        e1 = load(os.path.join(d, "E1_synthetic.json"))
        for k, v in e1["aggregate"].items():
            add("E1.%s.cov" % k, v["visible_cov_pct_mean"], "%",
                "5 页可见圆覆盖率均值", "E1_synthetic.json#aggregate.%s.visible_cov_pct_mean" % k)
            add("E1.%s.poly" % k, v["polygonal_mean"], "个",
                "5 页多边形圆计数均值", "E1_synthetic.json#aggregate.%s.polygonal_mean" % k)

    # ---------- E2 ----------
    if os.path.exists(os.path.join(d, "E2_three_biases.json")):
        e2 = load(os.path.join(d, "E2_three_biases.json"))
        for k in ("lw_0.13_ink", "lw_0.25_ink", "lw_0.50_ink"):
            add("E2.%s" % k, e2["B2_linewidth"][k], "px",
                "同一 DXF 以该笔宽渲染后的墨迹像素数", "E2_three_biases.json#B2_linewidth.%s" % k)
        add("E2.dropped_entities", e2["B3_entities"]["dropped"], "个",
            "SPLINE+ELLIPSE+HATCH 实体数", "E2_three_biases.json#B3_entities.dropped")

    # ---------- E0b ----------
    if os.path.exists(os.path.join(d, "E0b3_five_implementations.json")):
        e0 = load(os.path.join(d, "E0b3_five_implementations.json"))
        for impl, r in e0.items():
            for key in ("spline", "ellipse", "hatch", "nested_block", "mtext"):
                if key in r:
                    add("E0b.%s.%s" % (impl, key), r[key], "命中率",
                        "沿预期几何采样，1.5px 内有墨的比例",
                        "E0b3_five_implementations.json#%s.%s" % (impl, key))
            for key in ("w013_px", "w025_px", "w050_px"):
                if key in r:
                    add("E0b.%s.%s" % (impl, key), r[key], "px",
                        "该列最长连续墨迹像素（中位）",
                        "E0b3_five_implementations.json#%s.%s" % (impl, key))

    # ---------- E3b ----------
    if os.path.exists(os.path.join(d, "E3b_layout_real.json")):
        b = load(os.path.join(d, "E3b_layout_real.json"))
        add("E3b.uniform.dIoU", b["uniform"]["dIoU_pct"], "%", "整页渲染 1−IoU",
            "E3b_layout_real.json#uniform.dIoU_pct")
        add("E3b.random.dIoU", b["random"]["dIoU_pct"], "%", "整页渲染 1−IoU",
            "E3b_layout_real.json#random.dIoU_pct")
        add("E3b.layout_gap", b["layout_gap_pp"], "pp", "|uniform−random|",
            "E3b_layout_real.json#layout_gap_pp")

    # ---------- E3b2 ----------
    if os.path.exists(os.path.join(d, "E3b2_overlap_measured.json")):
        o = load(os.path.join(d, "E3b2_overlap_measured.json"))
        cors = [r["corr_measured"] for r in o]
        add("E3b2.corr_min", min(cors), "比例", "重叠实测修正系数最小值",
            "E3b2_overlap_measured.json#[*].corr_measured")
        add("E3b2.corr_max", max(cors), "比例", "重叠实测修正系数最大值",
            "E3b2_overlap_measured.json#[*].corr_measured")

    # ---------- E3a ----------
    if os.path.exists(os.path.join(d, "E3a_flip_rate.json")):
        e3a = load(os.path.join(d, "E3a_flip_rate.json"))
        for row in e3a:
            fid = "E3a.r%g.N%d.w%g.f" % (row["r"], row["N"], row["w_mm"])
            add(fid, row["f"], "翻转率",
                "δ_sym / L_px，L_px = 2πr·ppm",
                "E3a_flip_rate.json#[r=%g,N=%d,w=%g].f" % (row["r"], row["N"], row["w_mm"]))
            add("E3a.r%g.N%d.w%g.dIoU" % (row["r"], row["N"], row["w_mm"]),
                row["dIoU"], "%", "1 − IoU（单圆局部）",
                "E3a_flip_rate.json#[r=%g,N=%d,w=%g].dIoU" % (row["r"], row["N"], row["w_mm"]))

    # ---------- E3c ----------
    if os.path.exists(os.path.join(d, "E3b_E3C_layout_ppm.json")):
        bc = load(os.path.join(d, "E3b_E3C_layout_ppm.json"))
        for row in bc:
            if row.get("kind") == "ppm扫描":
                add("E3c.ppm%g.dIoU" % row["ppm"], row["dIoU_pct"], "%",
                    "整页模型 ΔIoU = Σδ/(L_page·w)",
                    "E3b_E3C_layout_ppm.json#[ppm=%g].dIoU_pct" % row["ppm"])

    # ---------- 派生常量与失败实验 ----------
    add("E3d.L_ratio_pct", 100 * (354231.9 - 334602.4) / 354231.9, "%",
        "100·(L_ideal−L_eval)/L_ideal", "verify_data.py 输出")
    if os.path.exists(os.path.join(d, "..", "out_check", "e2", "e2b.json")):
        b = load(os.path.join(d, "..", "out_check", "e2", "e2b.json"))
        add("E2b.ioU", b.get("ioU_between_evaluators"), "比例", "两台渲染器同图 IoU（对齐失败）",
            "out_check/e2/e2b.json#ioU_between_evaluators")

    # ---------- E2 派生比 ----------
    if os.path.exists(os.path.join(d, "E2_three_biases.json")):
        e2b = load(os.path.join(d, "E2_three_biases.json"))["B2_linewidth"]
        add("E2.ink_ratio_025_013", round(e2b["lw_0.25_ink"] / e2b["lw_0.13_ink"], 3), "倍",
            "墨量(0.25mm)/墨量(0.13mm)", "E2_three_biases.json#B2_linewidth 派生")

    # ---------- E2 线宽（多分辨率，修正版）----------
    if os.path.exists(os.path.join(d, "E2_linewidth_resolution.json")):
        for row in load(os.path.join(d, "E2_linewidth_resolution.json"))["rows"]:
            add("E2.lw.ppm%g.w%g.ink" % (row["ppm"], row["lw"]), row["ink"], "px",
                "该分辨率/笔宽下渲染后的墨迹像素数",
                "E2_linewidth_resolution.json#rows[ppm=%g,lw=%g].ink" % (row["ppm"], row["lw"]))

    # ---------- E2 线宽派生比 ----------
    if os.path.exists(os.path.join(d, "E2_linewidth_resolution.json")):
        lwj = load(os.path.join(d, "E2_linewidth_resolution.json"))["rows"]
        by = {}
        for r in lwj:
            by.setdefault(r["ppm"], {})[r["lw"]] = r
            add("E2.lw.exp_px.ppm%g.w%g" % (r["ppm"], r["lw"]), round(r["lw"] * r["ppm"], 2), "px",
                "lw(mm) × ppm", "E2_linewidth_resolution.json#rows[ppm=%g,lw=%g]" % (r["ppm"], r["lw"]))
        for ppm, dct in by.items():
            if 0.13 in dct and 0.25 in dct and 0.50 in dct:
                b = dct[0.13]["ink"]
                add("E2.lw.ratio.ppm%g.w025" % ppm, round(dct[0.25]["ink"] / b, 2), "倍",
                    "墨量(0.25)/墨量(0.13)", "E2_linewidth_resolution.json 派生")
                add("E2.lw.ratio.ppm%g.w050" % ppm, round(dct[0.50]["ink"] / b, 2), "倍",
                    "墨量(0.50)/墨量(0.13)", "E2_linewidth_resolution.json 派生")
    add("E2.lw.theory_ratio.w025", round(0.25 / 0.13, 2), "倍", "0.25/0.13", "恒等换算")
    add("E2.lw.theory_ratio.w050", round(0.50 / 0.13, 2), "倍", "0.50/0.13", "恒等换算")

    # ---------- E1 阈值敏感性 ----------
    if os.path.exists(os.path.join(d, "E1_threshold_sensitivity.json")):
        s = load(os.path.join(d, "E1_threshold_sensitivity.json"))
        for cfg, vals in s["results"].items():
            for v, m in vals.items():
                add("E1.sens.%s.%s.cov" % (cfg, v), m["cov"], "%",
                    "该阈值组下的可见圆覆盖均值", "E1_threshold_sensitivity.json#results.%s.%s.cov" % (cfg, v))
                add("E1.sens.%s.%s.poly" % (cfg, v), m["poly"], "个",
                    "该阈值组下的多边形圆均值", "E1_threshold_sensitivity.json#results.%s.%s.poly" % (cfg, v))
        add("E1.sens.proposition_stable", 1 if s["proposition_stable"] else 0, "布尔",
            "三组阈值下 poly36 与 drop 是否可区分", "E1_threshold_sensitivity.json#proposition_stable")

    # ---------- E0b4：每类 5 个实例的分布 ----------
    if os.path.exists(os.path.join(d, "E0b4_five_instances.json")):
        e4 = load(os.path.join(d, "E0b4_five_instances.json"))
        for impl, kinds in e4.items():
            for kind, m in kinds.items():
                if kind == "mtext":
                    continue   # 采样不可靠，不报告
                add("E0b4.%s.%s" % (impl, kind), m["mean"], "命中率",
                    "5 个实例的命中率均值（±%s）" % m["sd"],
                    "E0b4_five_instances.json#%s.%s.mean" % (impl, kind))

    # ---------- 真实图纸指标 ----------
    if os.path.exists(os.path.join(d, "E_real_drawings.json")):
        for r in load(os.path.join(d, "E_real_drawings.json")):
            tag = r["file"].replace(".dxf", "").replace("(", "_").replace(")", "")
            add("REAL.%s.entities" % tag, r["entities"], "个", "DXF 实体总数",
                "E_real_drawings.json#[%s].entities" % r["file"])
            add("REAL.%s.circles" % tag, r["circles"], "个", "CIRCLE 数量",
                "E_real_drawings.json#[%s].circles" % r["file"])
            add("REAL.%s.arcs" % tag, r["arcs"], "个", "ARC 数量",
                "E_real_drawings.json#[%s].arcs" % r["file"])
            add("REAL.%s.L_ideal" % tag, r["L_ideal_mm"], "mm", "全部实体中心线总长",
                "E_real_drawings.json#[%s].L_ideal_mm" % r["file"])

    # ---------- E6b：与现成工具 pdf2dxf 的对比 ----------
    if os.path.exists(os.path.join(d, "E6b_vs_pdf2dxf.json")):
        for i, pair in enumerate(load(os.path.join(d, "E6b_vs_pdf2dxf.json"))):
            for side in ("ours", "pdf2dxf"):
                s = pair[side]
                tag = "%s.%s" % (i, side)
                for k in ("entities", "circle", "arc", "insert", "circles_r_ge_1mm",
                          "polygonal_circles", "L_page_mm"):
                    add("E6b.%s.%s" % (tag, k), s[k], "个" if k != "L_page_mm" else "mm",
                        "同一 PDF 的 DXF 实体统计",
                        "E6b_vs_pdf2dxf.json#[%d].%s.%s" % (i, side, k))

    # ---------- 多张真实图（匿名） ----------
    if os.path.exists(os.path.join(d, "E_real_drawings_multi.json")):
        for r in load(os.path.join(d, "E_real_drawings_multi.json")):
            tag = r["id"]
            for k in ("entities", "circles", "arcs", "splines", "ellipses", "hatches", "inserts"):
                add("MULTI.%s.%s" % (tag, k), r[k], "个", "该图的实体统计",
                    "E_real_drawings_multi.json#[%s].%s" % (tag, k))
            add("MULTI.%s.L_ideal" % tag, r["L_ideal_mm"], "mm", "全部实体中心线总长",
                "E_real_drawings_multi.json#[%s].L_ideal_mm" % tag)

    # ---------- 第 3 节用到的一个具体算例 ----------
    add("SEC3.chord_r19.72_N37", round(19.72 * (1 - math.cos(math.pi / 37)), 4), "mm",
        "r(1−cos(π/N))，r=19.72mm、N=37", "恒等换算（math）")

    # ---------- 跨图纸验证 ----------
    for tag in ("B", "C", "F"):
        fp = os.path.join(d, "E3d_xdraw_%s.json" % tag)
        if not os.path.exists(fp):
            continue
        x = load(fp)
        add("X.%s.n_circles" % tag, x["n_circles"], "个", "3≤r≤50mm 圆数",
            "E3d_xdraw_%s.json#n_circles" % tag)
        add("X.%s.L_page" % tag, x["L_page_mm"], "mm", "页墨中心线总长",
            "E3d_xdraw_%s.json#L_page_mm" % tag)
        for row in x["rows"]:
            add("X.%s.w%g.N%d.ratio" % (tag, row["w"], row["N"]), row["ratio"], "比例",
                "δ_measured/δ_analytic", "E3d_xdraw_%s.json#rows[%g,%d].ratio" % (tag, row["w"], row["N"]))
            add("X.%s.w%g.N%d.dIoU" % (tag, row["w"], row["N"]), row["dIoU_measured_pct"], "%",
                "100·δ/(L·w)", "E3d_xdraw_%s.json#rows[%g,%d].dIoU_measured_pct" % (tag, row["w"], row["N"]))

    # ---------- ppm 扫描（统一到 L_ideal）----------
    if os.path.exists(os.path.join(d, "E_ppm_on_A.json")):
        for r in load(os.path.join(d, "E_ppm_on_A.json"))["rows"]:
            add("PPM.p%s.delta" % r["ppm"], r["delta_measured"], "mm²", "该分辨率下的实测对称差",
                "E_ppm_on_A.json#rows[ppm=%s].delta_measured" % r["ppm"])
            add("PPM.p%s.dIoU" % r["ppm"], r["dIoU_pct"], "%", "100·δ/(L_ideal·w)",
                "E_ppm_on_A.json#rows[ppm=%s].dIoU_pct" % r["ppm"])
            add("PPM.p%s.ratio" % r["ppm"], r["ratio"], "比例", "δ_measured/δ_analytic",
                "E_ppm_on_A.json#rows[ppm=%s].ratio" % r["ppm"])

    # ---------- S4：M 与精确率 ----------
    if os.path.exists(os.path.join(d, "E_s4_M.json")):
        s4 = load(os.path.join(d, "E_s4_M.json"))["aggregate"]
        for name, v in s4.items():
            add("S4.%s.M" % name, v["M"], "比例", "判对对象数/对象总数",
                "E_s4_M.json#aggregate.%s.M" % name)
            add("S4.%s.precision" % name, v["precision"], "比例", "判对数/检出数",
                "E_s4_M.json#aggregate.%s.precision" % name)

    # ---------- 弦高范围（A 图 32 圆，N=37）----------
    if os.path.exists(os.path.join(d, "E_sagitta.json")):
        sg = load(os.path.join(d, "E_sagitta.json"))
        for k in ("sagitta_min_mm", "sagitta_max_mm", "sagitta_at_6ppm_min_px", "sagitta_at_6ppm_max_px"):
            add("SEC3.%s" % k, sg[k], "mm" if k.endswith("mm") else "px",
                "s = r(1-cos(pi/N))，N=37，r 取 3-50mm 的 32 个圆", "E_sagitta.json#%s" % k)

    # ---------- 逐图：渲染器不支持的实体数（SPLINE + ELLIPSE）----------
    rp = os.path.join(d, "E_real_drawings_multi.json")
    if os.path.exists(rp):
        for r in load(rp):
            lost = int(r.get("splines") or 0) + int(r.get("ellipses") or 0)
            add("TD.lost.%s" % r["id"], lost, "个", "splines + ellipses（渲染器不支持的实体）",
                "E_real_drawings_multi.json#%s.splines+ellipses" % r["id"])

    # ---------- 解析口径 N* ----------
    np_ = os.path.join(d, "E_nstar_analytic.json")
    if os.path.exists(np_):
        for wkey, obj in load(np_)["result"].items():
            for thr, v in obj["nstar"].items():
                if v is None:
                    continue
                add("E8.analytic.Nstar.w%s.thr%s" % (wkey, thr), v, "边",
                    "解析 ΔIoU 达到阈值 δ_thr 的最大 N",
                    "E_nstar_analytic.json#result[%s].nstar[%s]" % (wkey, thr))

    # ---------- 生成 ----------
    out = dict(generated_by="gen_facts.py", n_facts=len(facts), facts=facts)
    p = os.path.join(d, "paper_facts.json")
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("账本条目 %d -> %s" % (len(facts), p))
    groups = {}
    for f in facts:
        groups[f["id"].split(".")[0]] = groups.get(f["id"].split(".")[0], 0) + 1
    print("分组：", groups)


if __name__ == "__main__":
    main()




















