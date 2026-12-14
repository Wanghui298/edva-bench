"""rebuild_diag.py：诊断重建后 DXF 字节差异的来源（几何是否一致）。"""
import glob
import hashlib
import json
import os

import ezdxf

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
BAK = os.path.join(W, "out_check", "rebuild")

PAIRS = [(os.path.join(D, "e1_pages_scale"), os.path.join(BAK, "scale_bak")),
         (os.path.join(D, "e1_pages_blind_scale"), os.path.join(BAK, "blind_bak"))]


def geom_hash(path):
    """几何指纹：按实体类型+四舍五入到 1e-6 的坐标排序后取 md5。"""
    try:
        d = ezdxf.readfile(path)
    except Exception:
        return None
    rows = []
    for e in d.modelspace():
        t = e.dxftype()
        try:
            if t == "LINE":
                rows.append((t, round(e.dxf.start.x, 6), round(e.dxf.start.y, 6),
                             round(e.dxf.end.x, 6), round(e.dxf.end.y, 6)))
            elif t == "CIRCLE":
                rows.append((t, round(e.dxf.center.x, 6), round(e.dxf.center.y, 6), round(e.dxf.radius, 6)))
            elif t == "ARC":
                rows.append((t, round(e.dxf.center.x, 6), round(e.dxf.center.y, 6), round(e.dxf.radius, 6),
                             round(e.dxf.start_angle, 6), round(e.dxf.end_angle, 6)))
            elif t == "LWPOLYLINE":
                pts = tuple((round(p[0], 6), round(p[1], 6)) for p in e.get_points("xy"))
                rows.append((t, bool(e.closed), pts))
            else:
                rows.append((t,))
        except Exception:
            rows.append((t,))
    rows.sort()
    return hashlib.md5(repr(rows).encode()).hexdigest(), len(rows)


rep = {}
for now_dir, bak_dir in PAIRS:
    name = os.path.basename(now_dir)
    now = {os.path.basename(p): p for p in glob.glob(os.path.join(now_dir, "*.dxf"))}
    old = {os.path.basename(p): p for p in glob.glob(os.path.join(bak_dir, "*.dxf"))}
    common = sorted(set(now) & set(old))
    size_diff = [f for f in common if os.path.getsize(now[f]) != os.path.getsize(old[f])]
    geom_diff = []
    for f in common:
        h1 = geom_hash(now[f])
        h2 = geom_hash(old[f])
        if h1 != h2:
            geom_diff.append((f, h1, h2))
    print("%s：共 %d 个文件 ｜ 字节不同 %d 个 ｜ **几何不同 %d 个**" % (name, len(common), len(size_diff), len(geom_diff)))
    if geom_diff[:3]:
        for f, h1, h2 in geom_diff[:3]:
            print("   差异文件:", f, "实体数", h1[1] if h1 else None, h2[1] if h2 else None)
    rep[name] = dict(n=len(common), size_diff=len(size_diff), geom_diff=len(geom_diff),
                     geom_diff_files=[x[0] for x in geom_diff[:20]])

json.dump(rep, open(os.path.join(D, "E47_rebuild_diag.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n写入 E47_rebuild_diag.json")
