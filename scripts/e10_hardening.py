"""e10_hardening.py：数据加固三件套。

A 双实现交叉核算：ezdxf 与自写 DXF 文本解析各算一遍实体/圆/弧，逐文件比对
B 重复运行一致性：计数连跑 3 次、几何哈希连跑 3 次，比对结果
C 变体匿名盲测：把核心集 25 个 DXF 打乱重命名为 S01–S25，另存映射表
"""
import hashlib
import json
import os
import random
import re
import shutil

import ezdxf

W = r"./\user\Documents\deepseek-harness\default-workspace"
CORE = os.path.join(W, "paper_data", "e1_pages")
OUT = os.path.join(W, "paper_data")


def own_parse(path):
    """自写 DXF 文本解析：统计 ENTITIES 段内的实体类型。"""
    cnt = {"entities": 0, "CIRCLE": 0, "ARC": 0, "LINE": 0, "LWPOLYLINE": 0}
    in_ent = False
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        lines = [ln.strip() for ln in f]
    i = 0
    while i + 1 < len(lines):
        code, val = lines[i], lines[i + 1]
        if code == "2" and val == "ENTITIES":
            in_ent = True
        elif code == "2" and val == "OBJECTS":
            in_ent = False
        elif in_ent and code == "0":
            if val in ("CIRCLE", "ARC", "LINE", "LWPOLYLINE"):
                cnt[val] += 1
                cnt["entities"] += 1
            elif val not in ("SEQEND",):
                cnt["entities"] += 1 if val in ("TEXT", "MTEXT", "INSERT", "ELLIPSE", "SPLINE", "HATCH", "POINT") else 0
        i += 2
    return cnt


def ez_parse(path):
    ms = ezdxf.readfile(path).modelspace()
    cnt = {"entities": 0, "CIRCLE": 0, "ARC": 0, "LINE": 0, "LWPOLYLINE": 0}
    for e in ms:
        cnt["entities"] += 1
        t = e.dxftype()
        if t in cnt:
            cnt[t] += 1
    return cnt


def geom_hash(path):
    """几何指纹：按类型+坐标排序后取 sha256（不含时间戳/句柄）。"""
    ms = ezdxf.readfile(path).modelspace()
    parts = []
    for e in ms:
        t = e.dxftype()
        if t == "CIRCLE":
            parts.append("C %.4f %.4f %.4f" % (e.dxf.center.x, e.dxf.center.y, e.dxf.radius))
        elif t == "ARC":
            parts.append("A %.4f %.4f %.4f %.4f %.4f" % (
                e.dxf.center.x, e.dxf.center.y, e.dxf.radius, e.dxf.start_angle, e.dxf.end_angle))
        elif t == "LINE":
            parts.append("L %.4f %.4f %.4f %.4f" % (e.dxf.start.x, e.dxf.start.y, e.dxf.end.x, e.dxf.end.y))
        elif t == "LWPOLYLINE":
            pts = ";".join("%.4f,%.4f" % (p[0], p[1]) for p in e.get_points())
            parts.append("P %d %s" % (e.closed, pts))
    parts.sort()
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:32]


def main():
    files = sorted(f for f in os.listdir(CORE) if f.endswith(".dxf"))
    rows = []
    for f in files:
        p = os.path.join(CORE, f)
        a, b = ez_parse(p), own_parse(p)
        rows.append(dict(file=f, ezdxf=a, own=b,
                         entities_match=a["entities"] == b["entities"],
                         circles_match=a["CIRCLE"] == b["CIRCLE"],
                         arcs_match=a["ARC"] == b["ARC"]))
    bad = [r for r in rows if not (r["entities_match"] and r["circles_match"] and r["arcs_match"])]
    json.dump(rows, open(os.path.join(OUT, "E10_dual.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("A 双实现：比对 %d 个文件，不一致 %d 个" % (len(rows), len(bad)))
    for r in bad[:5]:
        print("   ", r["file"], r["ezdxf"], r["own"])

    # B 三次重复
    runs = []
    for k in range(3):
        sig = hashlib.sha256(json.dumps(
            [(f, ez_parse(os.path.join(CORE, f))) for f in files], sort_keys=True).encode()).hexdigest()[:32]
        runs.append(sig)
    gh = []
    for k in range(3):
        gh.append(geom_hash(os.path.join(CORE, "page1_gt.dxf")))
    rep = dict(count_runs=runs, count_stable=len(set(runs)) == 1,
               geom_runs=gh, geom_stable=len(set(gh)) == 1)
    json.dump(rep, open(os.path.join(OUT, "E10_repeat.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("B 重复运行：计数一致 %s，几何指纹一致 %s" % (rep["count_stable"], rep["geom_stable"]))

    # C 盲测命名
    blind = os.path.join(OUT, "e1_pages_blind")
    if os.path.isdir(blind):
        shutil.rmtree(blind)
    os.makedirs(blind)
    random.seed(20261209)
    order = files[:]
    random.shuffle(order)
    mapping = {}
    for i, f in enumerate(order, 1):
        sid = "S%02d.dxf" % i
        shutil.copy(os.path.join(CORE, f), os.path.join(blind, sid))
        mapping[sid] = f
    json.dump(mapping, open(os.path.join(OUT, "E10_blind_map.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("C 盲测：%d 个文件已重命名为 S01–S%02d（映射表另存）" % (len(mapping), len(mapping)))


if __name__ == "__main__":
    main()
