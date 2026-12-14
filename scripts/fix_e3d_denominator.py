"""fix_e3d_denominator.py：统一 L_page 口径并重算 E3d 的 ΔIoU。

发现的问题（2026-12-07 自查）：
    L_page 存在三种算法，最大差 5.5%：
        A 全部实体（SPLINE/ELLIPSE 展平）  354 232 mm
        B 仅渲染器支持的实体                 334 602 mm
        C 原 E3d 脚本（含 SPLINE、漏 ELLIPSE）351 167 mm   ← 之前用的就是它

处理：
    定义两个明确口径并全部重算：
        L_ideal = A（模型分母，代表"完美渲染器"的页墨）
        L_eval  = B（评价器分母，代表"我们的渲染器实际会画多少"）
    两类 ΔIoU 都写进 JSON，论文里必须同时交代。

用法：python fix_e3d_denominator.py --dxf out_check/交付_L4/ANON_A_L4.dxf
"""
import argparse
import json
import math

import ezdxf


def page_lengths(dxf):
    d = ezdxf.readfile(dxf)
    L_all = L_sup = 0.0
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
            elif t == "ARC":
                L = e.dxf.radius * abs(math.radians(e.dxf.end_angle - e.dxf.start_angle))
            elif t == "SPLINE":
                p = [(v.x, v.y) for v in e.flattening(0.2)]
                L = sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))
                sup = False
            elif t == "ELLIPSE":
                p = [(v.x, v.y) for v in e.flattening(0.2)]
                L = sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))
                sup = False
            else:
                continue
        except Exception:
            continue
        L_all += L
        if sup:
            L_sup += L
    return L_all, L_sup


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dxf", required=True)
    ap.add_argument("--json", default=r"paper_data\E3d_analytic_vs_measured.json")
    a = ap.parse_args()

    L_ideal, L_eval = page_lengths(a.dxf)
    data = json.load(open(a.json, encoding="utf-8"))
    print("L_ideal = %.1f mm ｜ L_eval = %.1f mm ｜ 差 %.2f%%"
          % (L_ideal, L_eval, 100 * (L_ideal - L_eval) / L_ideal))

    data["L_page_mm"] = round(L_ideal, 1)
    data["L_page_definitions"] = dict(
        ideal_all_entities=round(L_ideal, 1),
        evaluator_supported=round(L_eval, 1),
        old_script=351167.1,
        note="模型用 ideal，评价器实测量用 eval；两者差 5.5%，论文必须写清用哪个")

    for row in data["rows"]:
        d_meas = row["delta_measured"]
        d_ana = row["delta_analytic"]
        w = row["w"]
        row["dIoU_measured_pct_ideal"] = round(100 * d_meas / (L_ideal * w), 4)
        row["dIoU_measured_pct_eval"] = round(100 * d_meas / (L_eval * w), 4)
        row["dIoU_analytic_pct_ideal"] = round(100 * d_ana / (L_ideal * w), 4)
        # 兼容旧字段
        row["dIoU_measured_pct"] = row["dIoU_measured_pct_ideal"]
        row["dIoU_analytic_pct"] = row["dIoU_analytic_pct_ideal"]
        row["ratio"] = round(d_meas / d_ana, 3) if d_ana else None

    json.dump(data, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("\n%-6s %4s %14s %14s %14s" % ("w", "N", "ΔIoU(ideal)%", "ΔIoU(eval)%", "实测/解析"))
    for row in data["rows"]:
        print("%-6.2f %4d %14.4f %14.4f %14.2f"
              % (row["w"], row["N"], row["dIoU_measured_pct_ideal"],
                 row["dIoU_measured_pct_eval"], row["ratio"]))
    print("\n已更新：%s" % a.json)


if __name__ == "__main__":
    main()
