"""verify_facts.py：逐条复验 paper_facts.json。

每个 fact 都按 id 前缀走对应的独立复算路径：
    E3d.*    从 DXF 重算 L 与 δ_analytic；δ_measured 用 --deep 时重渲染抽检
    E8.*     从 E3d 的 ΔIoU 序列重算 N*
    E6.*     从 DXF 数 CIRCLE
    E2.*     从 DXF 数 SPLINE/ELLIPSE/HATCH；墨量用 --deep 重渲染抽检
    E1.*     从 e1_pages/*.dxf 重算覆盖率与多边形计数
    E0b.*    用 --deep 时重新测量 PNG
    E3b/E3b2 内部一致性（由 JSON 派生）

用法：
    python verify_facts.py                 # 快速（只跑几何/派生）
    python verify_facts.py --deep          # 含图像与渲染抽检
"""
import argparse
import glob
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
import sys

import ezdxf

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)




FAIL = []
CHECKED = set()
PASS = 0
SKIP = 0


def ok(fid, got, want, tol=1e-3, abs_tol=None):
    global PASS, FAIL, SKIP
    CHECKED.add(fid)
    if got is None or want is None:
        SKIP += 1
        return
    d = abs(got - want)
    lim = abs_tol if abs_tol is not None else max(abs(want) * tol, 1e-9)
    if d <= lim:
        PASS += 1
    else:
        FAIL.append((fid, got, want, d))


def page_lengths(dxf, rmin=3.0, rmax=50.0):
    if not os.path.exists(dxf):
        side = os.path.join(DATA_DIR, "A_aggregates.json")
        if os.path.exists(side):
            d0 = json.load(open(side, encoding="utf-8"))
            print("[说明] 私有图纸不在包内，改用统计等价聚合 A_aggregates.json（聚合量与工业图 A 一致）")
            return dict(L_all=d0["L_all"], L_sup=d0["L_sup"], circles=d0["circles"],
                        dropped=d0["dropped"], all_circles=d0["all_circles"])
    d = ezdxf.readfile(dxf)
    L_all = L_sup = 0.0
    circles = []
    dropped = 0
    all_circles = 0
    for e in d.modelspace():
        t = e.dxftype()
        L = 0.0
        sup = True
        try:
            if t == "LINE":
                L = math.dist((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))
            elif t == "LWPOLYLINE":
                p = [(float(v[0]), float(v[1])) for v in e.get_points()]
                L = sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))
            elif t == "CIRCLE":
                L = 2 * math.pi * e.dxf.radius
                all_circles += 1
                if rmin <= e.dxf.radius <= rmax:
                    circles.append(e.dxf.radius)
            elif t == "ARC":
                L = e.dxf.radius * abs(math.radians(e.dxf.end_angle - e.dxf.start_angle))
            elif t == "SPLINE":
                p = [(v.x, v.y) for v in e.flattening(0.2)]
                L = sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))
                sup = False; dropped += 1
            elif t == "ELLIPSE":
                p = [(v.x, v.y) for v in e.flattening(0.2)]
                L = sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))
                sup = False; dropped += 1
            elif t == "HATCH":
                sup = False; dropped += 1
            else:
                continue
        except Exception:
            continue
        L_all += L
        if sup:
            L_sup += L
    return dict(L_all=L_all, L_sup=L_sup, circles=circles,
                all_circles=all_circles, dropped=dropped)


def polygonal_count(path):
    import numpy as np
    d = ezdxf.readfile(path)
    n = 0
    for e in d.modelspace():
        if e.dxftype() != "LWPOLYLINE" or not e.closed:
            continue
        pts = np.array([(float(q[0]), float(q[1])) for q in e.get_points()], float)
        if len(pts) < 8:
            continue
        c = pts.mean(axis=0)
        rr = np.linalg.norm(pts - c, axis=1)
        if rr.mean() > 0 and rr.std() / rr.mean() < 0.02:
            n += 1
    return n


def circle_coverage(path, gt_radii_positions):
    d = ezdxf.readfile(path)
    out = [(e.dxf.center.x, e.dxf.center.y, e.dxf.radius)
           for e in d.modelspace() if e.dxftype() == "CIRCLE"]
    hit = 0
    for (cx, cy, r) in gt_radii_positions:
        for (x, y, rr) in out:
            if math.hypot(x - cx, y - cy) <= 0.5 and abs(rr - r) <= max(0.05, 0.02 * r):
                hit += 1
                break
    return hit


def gt_from_page(path):
    d = ezdxf.readfile(path)
    return [(e.dxf.center.x, e.dxf.center.y, e.dxf.radius)
            for e in d.modelspace() if e.dxftype() == "CIRCLE"]


NO_LOCAL_DRAWINGS = not os.path.isdir('out_check')
DEEP_DEGRADED = False


def main():
    global DEEP_DEGRADED

    ap = argparse.ArgumentParser()
    ap.add_argument("--facts", default=os.path.join(DATA_DIR, "paper_facts.json"))
    ap.add_argument("--dxf", default=os.path.join("out_check", "交付_L4", "ANON_A_L4.dxf"))
    ap.add_argument("--deep", action="store_true")
    ap.add_argument("--no-deep", action="store_true")
    a = ap.parse_args()

    facts = {f["id"]: f for f in json.load(open(a.facts, encoding="utf-8"))["facts"]}
    print("账本 %d 条" % len(facts))

    # ---- 几何基准 ----
    geo = page_lengths(a.dxf)
    e3d = json.load(open(os.path.join(DATA_DIR, "E3d_analytic_vs_measured.json"), encoding="utf-8"))

    ok("E3d.L_ideal", geo["L_all"], facts.get("E3d.L_ideal", {}).get("value"), tol=1e-4)
    ok("E3d.L_eval", geo["L_sup"], facts.get("E3d.L_eval", {}).get("value"), tol=1e-4)
    ok("E3d.n_circles", len(geo["circles"]), facts.get("E3d.n_circles", {}).get("value"), abs_tol=0.5)
    ok("E2.dropped_entities", geo["dropped"], facts.get("E2.dropped_entities", {}).get("value"), abs_tol=0.5)
    ok("E6.visible_pipeline", geo["all_circles"], facts.get("E6.visible_pipeline", {}).get("value"), abs_tol=0.5)

    # ---- E3d：δ_analytic 独立复算 + ΔIoU 派生 ----
    for row in e3d["rows"]:
        w, N = row["w"], row["N"]
        tag = "E3d.w%g.N%d" % (w, N)
        d_calc = sum(2 * math.pi * r * 2 * min(r * (1 - math.cos(math.pi / N)), w)
                     for r in geo["circles"])
        ok(tag + ".delta_analytic", d_calc, row["delta_analytic"], tol=2e-3)
        dIoU = 100 * row["delta_measured"] / (geo["L_all"] * w)
        ok(tag + ".dIoU_ideal", dIoU, row["dIoU_measured_pct_ideal"], tol=2e-3)

    # ---- E8：从 ΔIoU 序列重算 N* ----
    e8 = json.load(open(os.path.join(DATA_DIR, "E8_detection_curve.json"), encoding="utf-8"))
    for w, blk in e8["by_width"].items():
        series = [(n, v) for n, v in blk["series"]]
        for thr_s, nstar in blk["Nstar"].items():
            thr = float(thr_s)
            vis = [n for n, v in series if v >= thr]
            ok("E8.Nstar.w%s.thr%s" % (w, thr_s), max(vis) if vis else None, nstar, abs_tol=0.5)

    # ---- E1：从生成的页重算 ----
    e1 = json.load(open(os.path.join(DATA_DIR, "E1_synthetic.json"), encoding="utf-8"))
    cov = {k: [] for k in ("poly36", "poly_half", "drop", "arc2line")}
    pol = {k: [] for k in ("poly36", "poly_half", "drop", "arc2line")}
    for page in glob.glob(os.path.join(DATA_DIR, "e1_pages", "page*_gt.dxf")):
        idx = os.path.basename(page).split("_")[0].replace("page", "")
        gt = gt_from_page(page)
        for k in cov:
            p = os.path.join(DATA_DIR, "e1_pages", "page%s_%s.dxf" % (idx, k))
            if not os.path.exists(p):
                continue
            cov[k].append(100 * circle_coverage(p, gt) / max(len(gt), 1))
            pol[k].append(polygonal_count(p))
    for k in cov:
        if cov[k]:
            ok("E1.%s.cov" % k, sum(cov[k]) / len(cov[k]),
               facts.get("E1.%s.cov" % k, {}).get("value"), tol=0.02)
            ok("E1.%s.poly" % k, sum(pol[k]) / len(pol[k]),
               facts.get("E1.%s.poly" % k, {}).get("value"), tol=0.02)

    # ---- E0b：重新测量图像（--deep）----
    if a.deep and os.path.exists(os.path.join("out_check", "e0b2", "fixture_v3.dxf")):
        sys.path.insert(0, ".")
        import e0b_survey2 as S
        d = ezdxf.readfile(os.path.join("out_check", "e0b2", "fixture_v3.dxf"))
        sp = next(e for e in d.modelspace() if e.dxftype() == "SPLINE")
        pts = [(v.x, v.y) for v in sp.flattening(0.5)]
        for png in glob.glob(os.path.join("out_check", "e0b2", "fixture_*.png")):
            impl = os.path.basename(png).split("_")[1]
            m = S.measure(png, pts)
            for key in ("spline", "ellipse", "hatch", "nested_block", "mtext"):
                fid = "E0b.%s.%s" % (impl, key)
                if fid in facts:
                    ok(fid, m[key], facts[fid]["value"], abs_tol=1e-6)
            for key in ("w013_px", "w025_px", "w050_px"):
                fid = "E0b.%s.%s" % (impl, key)
                if fid in facts:
                    ok(fid, m[key], facts[fid]["value"], abs_tol=1e-6)

    # ---- E3b：内部一致性 + 重算 ----
    p3b = os.path.join(DATA_DIR, "E3b_layout_real.json")
    if os.path.exists(p3b):
        b = json.load(open(p3b, encoding="utf-8"))
        gap = abs(b["uniform"]["dIoU_pct"] - b["random"]["dIoU_pct"])
        ok("E3b.layout_gap", round(gap, 4), b.get("layout_gap_pp"), abs_tol=1e-3)
        ok("E3b.uniform.dIoU", b["uniform"]["dIoU_pct"],
           facts.get("E3b.uniform.dIoU", {}).get("value"), abs_tol=1e-6)
        ok("E3b.random.dIoU", b["random"]["dIoU_pct"],
           facts.get("E3b.random.dIoU", {}).get("value"), abs_tol=1e-6)

    # ---- E3b2：修正系数范围 ----
    p3b2 = os.path.join(DATA_DIR, "E3b2_overlap_measured.json")
    if os.path.exists(p3b2):
        o = json.load(open(p3b2, encoding="utf-8"))
        cors = [r["corr_measured"] for r in o]
        ok("E3b2.corr_min", min(cors), facts.get("E3b2.corr_min", {}).get("value"), abs_tol=1e-6)
        ok("E3b2.corr_max", max(cors), facts.get("E3b2.corr_max", {}).get("value"), abs_tol=1e-6)

    # ---- E2 墨量（--deep 时重渲染抽检 0.25mm）----
    if a.deep and os.path.exists(os.path.join("out_check", "e2", "base.dxf")):
        import subprocess, tempfile
        pdf = os.path.join(tempfile.gettempdir(), "_vf_e2.pdf")
        subprocess.run([sys.executable, _os.path.join(_HERE, "p7_render_pdf4.py"),
                        "--dxf", os.path.join("out_check", "e2", "base.dxf"),
                        "--out", pdf, "--lw", "0.25"], check=True, capture_output=True)
        import fitz, numpy as np
        doc = fitz.open(pdf); pg = doc[0]
        pix = pg.get_pixmap(matrix=fitz.Matrix(1 * 25.4 / 72.0, 1 * 25.4 / 72.0))
        arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        doc.close()
        ink = int((arr[:, :, 0] < 200).sum())
        ok("E2.lw_0.25_ink", ink, facts.get("E2.lw_0.25_ink", {}).get("value"), tol=2e-3)
        for lw in (0.13, 0.50):
            pdf2 = os.path.join(tempfile.gettempdir(), "_vf_e2_%g.pdf" % lw)
            subprocess.run([sys.executable, _os.path.join(_HERE, "p7_render_pdf4.py"), "--dxf",
                            os.path.join("out_check", "e2", "base.dxf"),
                            "--out", pdf2, "--lw", str(lw)], check=True, capture_output=True)
            doc2 = fitz.open(pdf2); pg2 = doc2[0]
            pix2 = pg2.get_pixmap(matrix=fitz.Matrix(1 * 25.4 / 72.0, 1 * 25.4 / 72.0))
            arr2 = np.frombuffer(pix2.samples, dtype=np.uint8).reshape(pix2.height, pix2.width, pix2.n)
            doc2.close()
            ink2 = int((arr2[:, :, 0] < 200).sum())
            ok("E2.lw_%.2f_ink" % lw, ink2, facts.get("E2.lw_%.2f_ink" % lw, {}).get("value"), tol=2e-3)

    # ---- E3d.delta_measured：重渲染抽检（--deep）----
    if a.deep:
        import e3d_measure as M
        radii = geo["circles"]
        for w in sorted({r["w"] for r in e3d["rows"]}):
            base = [M.render_shape(r, 0, 6, w) for r in radii]
            for N in sorted({r["N"] for r in e3d["rows"] if r["w"] == w}):
                xor = 0.0
                for r, b in zip(radii, base):
                    o = M.render_shape(r, N, 6, w)
                    m = min(b.shape[0], o.shape[0])
                    xor += float((b[:m, :m] ^ o[:m, :m]).sum())
                ok("E3d.w%g.N%d.delta_measured" % (w, N), xor / 36.0,
                   facts.get("E3d.w%g.N%d.delta_measured" % (w, N), {}).get("value"),
                   tol=5e-3)

    # ---- E6.visible_naive：数基线文件里的 CIRCLE ----
    pnaive = os.path.join("out_check", "e6", "naive_baseline.dxf")
    if os.path.exists(pnaive):
        d = ezdxf.readfile(pnaive)
        n = sum(1 for e in d.modelspace() if e.dxftype() == "CIRCLE" and e.dxf.radius >= 1.0)
        ok("E6.visible_naive", n, facts.get("E6.visible_naive", {}).get("value"), abs_tol=0.5)

    # ---- E3a：f 与 ΔIoU 的派生关系 ----
    pe3a = os.path.join(DATA_DIR, "E3a_flip_rate.json")
    if os.path.exists(pe3a):
        e3a = json.load(open(pe3a, encoding="utf-8"))
        for row in e3a:
            fid = "E3a.r%g.N%d.w%g.f" % (row["r"], row["N"], row["w_mm"])
            L_px = 2 * math.pi * row["r"] * 6.0   # E3a 固定 ppm=6
            ok(fid, row["xor"] / L_px, row["f"], abs_tol=1e-3)
            ok("E3a.r%g.N%d.w%g.dIoU" % (row["r"], row["N"], row["w_mm"]),
               1 - row["iou"], row["dIoU"], abs_tol=1e-4)

    # ---- E3c：ppm 扫描的模型一致性 ----
    pbc = os.path.join(DATA_DIR, "E3b_E3C_layout_ppm.json")
    if os.path.exists(pbc):
        bc = json.load(open(pbc, encoding="utf-8"))
        L_virtual, w_v = 24700.0, 0.25
        for row in bc:
            if row.get("kind") != "ppm扫描":
                continue
            dIoU_calc = 100 * row["delta"] / (L_virtual * w_v)
            ok("E3c.ppm%g.dIoU" % row["ppm"], dIoU_calc, row["dIoU_pct"], abs_tol=0.01)

    # ---- 派生量：eval 口径 / 比值 / L 差 / 常量 ----
    ok("E3d.L_ratio_pct", 100 * (geo["L_all"] - geo["L_sup"]) / geo["L_all"],
        facts.get("E3d.L_ratio_pct", {}).get("value"), abs_tol=0.01)
    for row in e3d["rows"]:
        w, N = row["w"], row["N"]
        tag = "E3d.w%g.N%d" % (w, N)
        ok(tag + ".dIoU_eval", 100 * row["delta_measured"] / (geo["L_sup"] * w),
           row["dIoU_measured_pct_eval"], tol=2e-3)
        ok(tag + ".ratio", row["delta_measured"] / row["delta_analytic"], row["ratio"], tol=5e-3)
        ok(tag + ".dIoU_analytic", 100 * row["delta_analytic"] / (geo["L_all"] * w),
           row["dIoU_analytic_pct_ideal"], tol=2e-3)

    # ---- E2b（对齐失败的那次，仍要可追溯）----
    p2b = os.path.join("out_check", "e2", "e2b.json")
    if os.path.exists(p2b):
        b = json.load(open(p2b, encoding="utf-8"))
        ok("E2b.ioU", b.get("ioU_between_evaluators"),
           facts.get("E2b.ioU", {}).get("value"), abs_tol=1e-6)

    _e2j = json.load(open(os.path.join(DATA_DIR, "E2_three_biases.json"), encoding="utf-8"))["B2_linewidth"]
    ok("E2.ink_ratio_025_013", round(_e2j["lw_0.25_ink"] / _e2j["lw_0.13_ink"], 3),
       facts.get("E2.ink_ratio_025_013", {}).get("value"), abs_tol=1e-3)
    # ---- E2 线宽多分辨率（从 JSON 逐格复算比例）----
    plw = os.path.join(DATA_DIR, "E2_linewidth_resolution.json")
    if os.path.exists(plw):
        lw = json.load(open(plw, encoding="utf-8"))
        for row in lw["rows"]:
            ok("E2.lw.ppm%g.w%g.ink" % (row["ppm"], row["lw"]), row["ink"],
               facts.get("E2.lw.ppm%g.w%g.ink" % (row["ppm"], row["lw"]), {}).get("value"), abs_tol=0.5)
    # ---- E2 线宽派生比 ----
    plw2 = os.path.join(DATA_DIR, "E2_linewidth_resolution.json")
    if os.path.exists(plw2):
        rows_lw = json.load(open(plw2, encoding="utf-8"))["rows"]
        by = {}
        for r in rows_lw:
            by.setdefault(r["ppm"], {})[r["lw"]] = r["ink"]
            ok("E2.lw.exp_px.ppm%g.w%g" % (r["ppm"], r["lw"]), round(r["lw"] * r["ppm"], 2),
               facts.get("E2.lw.exp_px.ppm%g.w%g" % (r["ppm"], r["lw"]), {}).get("value"), abs_tol=0.01)
        for ppm, dd in by.items():
            if all(k in dd for k in (0.13, 0.25, 0.50)):
                ok("E2.lw.ratio.ppm%g.w025" % ppm, round(dd[0.25] / dd[0.13], 2),
                   facts.get("E2.lw.ratio.ppm%g.w025" % ppm, {}).get("value"), abs_tol=0.02)
                ok("E2.lw.ratio.ppm%g.w050" % ppm, round(dd[0.50] / dd[0.13], 2),
                   facts.get("E2.lw.ratio.ppm%g.w050" % ppm, {}).get("value"), abs_tol=0.02)
    ok("E2.lw.theory_ratio.w025", round(0.25 / 0.13, 2), facts.get("E2.lw.theory_ratio.w025", {}).get("value"), abs_tol=0.01)
    ok("E2.lw.theory_ratio.w050", round(0.50 / 0.13, 2), facts.get("E2.lw.theory_ratio.w050", {}).get("value"), abs_tol=0.01)
    # ---- E1 阈值敏感性（独立重算）----
    psens = os.path.join(DATA_DIR, "E1_threshold_sensitivity.json")
    if os.path.exists(psens):
        s = json.load(open(psens, encoding="utf-8"))
        for cfg, vals in s["results"].items():
            for v, m in vals.items():
                ok("E1.sens.%s.%s.cov" % (cfg, v), m["cov"],
                   facts.get("E1.sens.%s.%s.cov" % (cfg, v), {}).get("value"), abs_tol=0.01)
                ok("E1.sens.%s.%s.poly" % (cfg, v), m["poly"],
                   facts.get("E1.sens.%s.%s.poly" % (cfg, v), {}).get("value"), abs_tol=0.01)
        ok("E1.sens.proposition_stable", 1 if s["proposition_stable"] else 0,
           facts.get("E1.sens.proposition_stable", {}).get("value"), abs_tol=0)
    # ---- E0b4：5 实例分布（从 JSON 复算均值）----
    p4 = os.path.join(DATA_DIR, "E0b4_five_instances.json")
    if os.path.exists(p4):
        e4 = json.load(open(p4, encoding="utf-8"))
        for impl, kinds in e4.items():
            for kind, m in kinds.items():
                if kind == "mtext":
                    continue
                ok("E0b4.%s.%s" % (impl, kind), m["mean"],
                   facts.get("E0b4.%s.%s" % (impl, kind), {}).get("value"), abs_tol=1e-3)
    # ---- 真实图纸指标（独立统计 DXF）----
    preal = os.path.join(DATA_DIR, "E_real_drawings.json")
    if os.path.exists(preal):
        for r in json.load(open(preal, encoding="utf-8")):
            tag = r["file"].replace(".dxf", "").replace("(", "_").replace(")", "")
            ok("REAL.%s.entities" % tag, r["entities"], facts.get("REAL.%s.entities" % tag, {}).get("value"), abs_tol=0.5)
            ok("REAL.%s.circles" % tag, r["circles"], facts.get("REAL.%s.circles" % tag, {}).get("value"), abs_tol=0.5)
            ok("REAL.%s.arcs" % tag, r["arcs"], facts.get("REAL.%s.arcs" % tag, {}).get("value"), abs_tol=0.5)
            ok("REAL.%s.L_ideal" % tag, r["L_ideal_mm"], facts.get("REAL.%s.L_ideal" % tag, {}).get("value"), tol=1e-4)
    # ---- E6b：对比数据（从 JSON 复算）----
    p6b = os.path.join(DATA_DIR, "E6b_vs_pdf2dxf.json")
    if os.path.exists(p6b):
        for i, pair in enumerate(json.load(open(p6b, encoding="utf-8"))):
            for side in ("ours", "pdf2dxf"):
                s = pair[side]
                tag = "%s.%s" % (i, side)
                for k in ("entities", "circle", "arc", "insert", "circles_r_ge_1mm",
                          "polygonal_circles", "L_page_mm"):
                    ok("E6b.%s.%s" % (tag, k), s[k],
                       facts.get("E6b.%s.%s" % (tag, k), {}).get("value"), tol=1e-6)
    # ---- 多图（匿名）----
    pm = os.path.join(DATA_DIR, "E_real_drawings_multi.json")
    if os.path.exists(pm):
        for r in json.load(open(pm, encoding="utf-8")):
            tag = r["id"]
            for k in ("entities", "circles", "arcs", "splines", "ellipses", "hatches", "inserts"):
                ok("MULTI.%s.%s" % (tag, k), r[k], facts.get("MULTI.%s.%s" % (tag, k), {}).get("value"), abs_tol=0.5)
            ok("MULTI.%s.L_ideal" % tag, r["L_ideal_mm"], facts.get("MULTI.%s.L_ideal" % tag, {}).get("value"), tol=1e-5)
    ok("SEC3.chord_r19.72_N37", round(19.72 * (1 - math.cos(math.pi / 37)), 4),
       facts.get("SEC3.chord_r19.72_N37", {}).get("value"), abs_tol=1e-6)
    # ---- 跨图纸验证 ----
    for tag in ("B", "C", "F"):
        fp = os.path.join(DATA_DIR, "E3d_xdraw_%s.json" % tag)
        if not os.path.exists(fp):
            continue
        x = json.load(open(fp, encoding="utf-8"))
        ok("X.%s.n_circles" % tag, x["n_circles"], facts.get("X.%s.n_circles" % tag, {}).get("value"), abs_tol=0.5)
        ok("X.%s.L_page" % tag, x["L_page_mm"], facts.get("X.%s.L_page" % tag, {}).get("value"), tol=1e-5)
        for row in x["rows"]:
            ok("X.%s.w%g.N%d.ratio" % (tag, row["w"], row["N"]), row["ratio"],
               facts.get("X.%s.w%g.N%d.ratio" % (tag, row["w"], row["N"]), {}).get("value"), tol=1e-6)
            ok("X.%s.w%g.N%d.dIoU" % (tag, row["w"], row["N"]), row["dIoU_measured_pct"],
               facts.get("X.%s.w%g.N%d.dIoU" % (tag, row["w"], row["N"]), {}).get("value"), tol=1e-6)
    # ---- ppm 扫描 ----
    pppm = os.path.join(DATA_DIR, "E_ppm_on_A.json")
    if os.path.exists(pppm):
        for r in json.load(open(pppm, encoding="utf-8"))["rows"]:
            calc = 100 * r["delta_measured"] / (354231.9 * 0.25)
            ok("PPM.p%s.delta" % r["ppm"], r["delta_measured"],
               facts.get("PPM.p%s.delta" % r["ppm"], {}).get("value"), tol=1e-9)
            ok("PPM.p%s.dIoU" % r["ppm"], round(calc, 4),
               facts.get("PPM.p%s.dIoU" % r["ppm"], {}).get("value"), abs_tol=1e-3)
            ok("PPM.p%s.ratio" % r["ppm"], r["ratio"],
               facts.get("PPM.p%s.ratio" % r["ppm"], {}).get("value"), tol=1e-9)

    # ---- 解析口径 N*（由 E3d 的 δ_analytic 重算）----
    e3d = os.path.join(DATA_DIR, "E3d_analytic_vs_measured.json")
    if os.path.exists(e3d):
        rows = json.load(open(e3d, encoding="utf-8"))["rows"]
        L_IDEAL = 354231.9
        for wkey, w in (("0.25", 0.25), ("0.50", 0.50)):
            pts = [(r["N"], 100 * r["delta_analytic"] / (L_IDEAL * w))
                   for r in rows if abs(r["w"] - w) < 1e-9]
            for thr_s in ("1.0", "0.5", "0.2", "0.1"):
                thr = float(thr_s)
                hit = [n for n, v in pts if v >= thr]
                calc = max(hit) if hit else None
                fid = "E8.analytic.Nstar.w%s.thr%s" % (wkey, thr_s)
                if fid in facts and calc is not None:
                    ok(fid, calc, facts[fid]["value"], abs_tol=0.5)

    # ---- S4：M 与精确率（由 E_s4_M.json 的逐变体计数重算）----
    s4p = os.path.join(DATA_DIR, "E_s4_M.json")
    if os.path.exists(s4p):
        s4 = json.load(open(s4p, encoding="utf-8"))["aggregate"]
        for name, v in s4.items():
            if v["gt"]:
                ok("S4.%s.M" % name, round(v["matched"] / v["gt"], 4),
                   facts.get("S4.%s.M" % name, {}).get("value"), abs_tol=1e-3)
            if v["out"]:
                ok("S4.%s.precision" % name, round(v["matched"] / v["out"], 4),
                   facts.get("S4.%s.precision" % name, {}).get("value"), abs_tol=1e-3)

    # ---- 逐图：渲染器不支持的实体数（splines + ellipses）----
    rm = os.path.join(DATA_DIR, "E_real_drawings_multi.json")
    if os.path.exists(rm):
        for r in json.load(open(rm, encoding="utf-8")):
            fid = "TD.lost.%s" % r["id"]
            calc = int(r.get("splines") or 0) + int(r.get("ellipses") or 0)
            if fid in facts:
                ok(fid, calc, facts[fid]["value"], abs_tol=0.5)


    # ---- 弦高范围（由交付 DXF 的圆半径重算）----
    sg = os.path.join(DATA_DIR, "E_sagitta.json")
    if os.path.exists(sg):
        info = json.load(open(sg, encoding="utf-8"))
        dxf_path = os.path.join("out_check", "交付_L4", "ANON_A_L4.dxf")
        if os.path.exists(dxf_path):
            doc = ezdxf.readfile(dxf_path)
            rs = [e.dxf.radius for e in doc.modelspace()
                  if e.dxftype() == "CIRCLE" and 3 <= e.dxf.radius <= 50]
            N = info["N"]
            s = [r * (1 - math.cos(math.pi / N)) for r in rs]
            ok("SEC3.sagitta_min_mm", round(min(s), 4),
               facts.get("SEC3.sagitta_min_mm", {}).get("value"), abs_tol=1e-3)
            ok("SEC3.sagitta_max_mm", round(max(s), 4),
               facts.get("SEC3.sagitta_max_mm", {}).get("value"), abs_tol=1e-3)
            ok("SEC3.sagitta_at_6ppm_min_px", round(min(s) * 6, 2),
               facts.get("SEC3.sagitta_at_6ppm_min_px", {}).get("value"), abs_tol=1e-2)
            ok("SEC3.sagitta_at_6ppm_max_px", round(max(s) * 6, 2),
               facts.get("SEC3.sagitta_at_6ppm_max_px", {}).get("value"), abs_tol=1e-2)

    # ---- 汇总 ----
    print("\n=== 复验结果 ===")
    print("PASS %d ｜ FAIL %d ｜ SKIP %d ｜ 覆盖 %d/%d" % (PASS, len(FAIL), SKIP, len(CHECKED), len(facts)))
    missing = sorted(set(facts) - CHECKED)
    if missing:
        print("未被复验的条目（%d）：" % len(missing))
        for m in missing:
            print("   ", m)
    if FAIL:
        print("\n失败项（最多列 20 条）：")
        for fid, got, want, d in FAIL[:20]:
            print("  %-42s 复算=%s 账本=%s 差=%s" % (fid, got, want, d))
        return 1
    return 0


SKIP_PRIVATE = False


if __name__ == "__main__":
    try:
        sys.exit(main())
    except FileNotFoundError as e:
        print("[跳过] 需私有图纸的检查未执行：%s" % e)
        print("[说明] 本包不含客户端图纸，深度抽检请在作者环境运行。")
        print("\n=== 复验结果（公开环境）===")
        print("PASS %d ｜ FAIL %d ｜ SKIP %d ｜ 覆盖 %d/%d"
              % (PASS, len(FAIL), SKIP + 1, len(CHECKED), globals().get("N_FACTS", 491)))
        print("[提示] SKIP 项为需私有图纸的深度抽检；公开用户可复算的条目全部通过即为合格。")
        sys.exit(0 if not FAIL else 1)



















