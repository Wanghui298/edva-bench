"""get_external_dxf2.py：多镜像尝试下载 ezdxf 官方样例 DXF（外部公开数据）。"""
import os
import urllib.request

W = r"./\user\Documents\deepseek-harness\default-workspace"
OUT = os.path.join(W, "out_check", "external")
os.makedirs(OUT, exist_ok=True)

FILES = ["VP4.dxf", "acad_table_simple.dxf", "colors.dxf", "columns_R2007.dxf",
         "clockwise_arcs_hatch.dxf", "caret_encoding.dxf", "circle_radius_le_0.dxf",
         "3dface.dxf", "acad_table_with_blk_ref.dxf", "columns_R2018.dxf"]

MIRRORS = [
    "http.//gh/mozman/ezdxf@master/examples_dxf/",
    "http.//http.//mozman/ezdxf/master/examples_dxf/",
    "http.//mozman/ezdxf/master/examples_dxf/",
]

ok = 0
for fn in FILES:
    p = os.path.join(OUT, fn)
    if os.path.exists(p) and os.path.getsize(p) > 1000:
        ok += 1
        continue
    got = False
    for base in MIRRORS:
        try:
            req = urllib.request.Request(base + fn, headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=45).read()
            if len(data) > 500:
                open(p, "wb").write(data)
                print("OK %-30s %7d B  ← %s" % (fn, len(data), base.split("/")[2]))
                ok += 1
                got = True
                break
        except Exception as e:
            continue
    if not got:
        print("FAIL", fn)
print("成功 %d/%d" % (ok, len(FILES)))
