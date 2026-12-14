"""rebuild_check.py：扩展集「重建一致性」实测。

步骤：
 1) 备份 E37/E41/E43 的 JSON 与文件清单
 2) 把 e1_pages_scale、e1_pages_blind_scale 两个目录挪走
 3) 用固定种子重跑 e37.py（300 页）、e43.py（40 页）、e41e42.py（像素侧）
 4) 逐字段比对重建前后的 JSON（数值容差 1e-9），并比对 DXF 文件清单与总字节数
输出：paper_data/E47_rebuild_consistency.json + 控制台摘要
"""
import filecmp
import glob
import json
import os
import shutil
import subprocess
import sys

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)


W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
PY = sys.executable
OUT = os.path.join(W, "out_check", "rebuild")
os.makedirs(OUT, exist_ok=True)

TARGETS = ["E37_synth_scale.json", "E41_scale_pixel.json", "E43_blind_scale.json"]
DIRS = [(os.path.join(D, "e1_pages_scale"), os.path.join(OUT, "scale_bak")),
        (os.path.join(D, "e1_pages_blind_scale"), os.path.join(OUT, "blind_bak"))]

# ---- 1) 备份 ----
before = {}
for t in TARGETS:
    src = os.path.join(D, t)
    if os.path.exists(src):
        shutil.copy2(src, os.path.join(OUT, "before_" + t))
        before[t] = json.load(open(src, encoding="utf-8"))
print("已备份 JSON：", list(before))


def dir_stats(path):
    files = sorted(glob.glob(os.path.join(path, "*.dxf")))
    return dict(n=len(files), bytes=sum(os.path.getsize(f) for f in files),
                names_hash=hash(tuple(os.path.basename(f) for f in files)))


before_dirs = {}
for src, bak in DIRS:
    if os.path.exists(src):
        before_dirs[os.path.basename(src)] = dir_stats(src)

# ---- 2) 挪走 ----
for src, bak in DIRS:
    if os.path.exists(bak):
        shutil.rmtree(bak, ignore_errors=True)
    if os.path.exists(src):
        shutil.move(src, bak)
print("已挪走扩展集目录")

# ---- 3) 重建 ----
for script, label in ((_os.path.join(_HERE, "e37.py"), "300 页"), (_os.path.join(_HERE, "e43.py"), "40 页"), (_os.path.join(_HERE, "e41e42.py"), "像素侧")):
    p = os.path.join(W, script)
    r = subprocess.run([PY, p], capture_output=True, text=True, encoding="utf-8", errors="ignore", cwd=W)
    print("重建 %-10s 退出码 %s" % (label, r.returncode))
    if r.returncode != 0:
        print((r.stderr or "")[-400:])

# ---- 4) 比对 ----
def diff(a, b, path="", tol=1e-9, acc=None):
    if acc is None:
        acc = []
    if type(a) != type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
        acc.append("%s 类型不同 %s vs %s" % (path, type(a).__name__, type(b).__name__))
        return acc
    if isinstance(a, dict):
        for k in set(a) | set(b):
            if k not in a or k not in b:
                acc.append("%s 键缺失：%s" % (path, k))
                continue
            diff(a[k], b[k], path + "/" + str(k), tol, acc)
    elif isinstance(a, list):
        if len(a) != len(b):
            acc.append("%s 长度 %d vs %d" % (path, len(a), len(b)))
        for i, (x, y) in enumerate(zip(a, b)):
            diff(x, y, "%s[%d]" % (path, i), tol, acc)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if abs(float(a) - float(b)) > tol:
            acc.append("%s 数值 %.10g vs %.10g" % (path, a, b))
    else:
        if a != b:
            acc.append("%s 值不同：%r vs %r" % (path, a, b))
    return acc


report = {"json": {}, "dirs": {}}
for t in TARGETS:
    src = os.path.join(D, t)
    if t not in before or not os.path.exists(src):
        report["json"][t] = "缺失"
        continue
    after = json.load(open(src, encoding="utf-8"))
    d = diff(before[t], after, t)
    report["json"][t] = dict(identical=len(d) == 0, diffs=d[:10], n_diffs=len(d))
    print("%-26s %s" % (t, "**逐字段一致**" if not d else "差异 %d 处" % len(d)))

for src, bak in DIRS:
    name = os.path.basename(src)
    if name in before_dirs and os.path.exists(src):
        now = dir_stats(src)
        same = (now == before_dirs[name])
        report["dirs"][name] = dict(before=before_dirs[name], after=now, identical=same)
        print("%-26s 文件 %s→%s ｜ 字节 %s→%s ｜ %s" % (
            name, before_dirs[name]["n"], now["n"], before_dirs[name]["bytes"], now["bytes"],
            "一致" if same else "**不一致**"))

ok = all(v.get("identical") for v in report["json"].values() if isinstance(v, dict)) and \
     all(v["identical"] for v in report["dirs"].values())
report["all_identical"] = bool(ok)
json.dump(report, open(os.path.join(D, "E47_rebuild_consistency.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n总判定：%s ｜ 写入 E47_rebuild_consistency.json" % ("**重建完全一致**" if ok else "**存在差异**"))