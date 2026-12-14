"""E50.py：包自足性测试——把数据包解压到临时目录、清空 PYTHONPATH、以包内 README 的复算命令跑。

若包内脚本引用了包外路径，或依赖解释器环境里的隐式资源，这里会失败。
另在第二解释器（.venv-cad）上重复一次，作为「换解释器」的对照。
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)


W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
PKG = None
for f in sorted(os.listdir(os.path.join(W, "paper_bench"))):
    if f.startswith("scienceDB_v") and f.endswith(".zip"):
        PKG = os.path.join(W, "paper_bench", f)
print("包:", os.path.basename(PKG))

PY1 = sys.executable
PY2 = os.path.join(W, ".venv-cad", "Scripts", "python.exe")

tmp = tempfile.mkdtemp(prefix="pkgclean_")
zipfile.ZipFile(PKG).extractall(tmp)
print("解压到:", tmp)

env = dict(os.environ)
env["PYTHONPATH"] = ""
env["PYTHONIOENCODING"] = "utf-8"
env.pop("PYTHONHOME", None)

res = {}
for name, py in (("主解释器", PY1), ("venv-cad", PY2)):
    if not os.path.exists(py):
        res[name] = "解释器不存在"
        print("%-10s 跳过（解释器不存在）" % name)
        continue
    # 依赖探测
    probe = subprocess.run([py, "-c", "import numpy, ezdxf, fitz; print('deps-ok')"],
                           capture_output=True, text=True, encoding="utf-8", errors="ignore", env=env, cwd=tmp)
    deps = probe.stdout.strip() or probe.stderr.strip().splitlines()[-1][:80]
    r = subprocess.run([py, os.path.join(tmp, "scripts", _os.path.join(_HERE, "verify_facts.py"))],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore", env=env, cwd=tmp, timeout=1800)
    import re as _re
    m = _re.search(r"PASS\s+(\d+)\s*｜\s*FAIL\s+(\d+)\s*｜\s*SKIP\s+(\d+)", (r.stdout or "") + (r.stderr or ""))
    ok = bool(m) and m.group(2) == "0"
    res[name] = dict(interpreter=py, deps=deps, exit=r.returncode, ok=bool(ok),
                     tail="\n".join((r.stdout or r.stderr or "").strip().splitlines()[-3:])[:400])
    print("%-10s 依赖: %-12s ｜ verify_facts 退出码 %s ｜ %s" %
          (name, deps[:12], r.returncode, "PASS" if ok else "FAIL"))
    print("           尾行:", res[name]["tail"].replace("\n", " | ")[:160])

shutil.rmtree(tmp, ignore_errors=True)
json.dump(res, open(os.path.join(D, "E50_package_selfsufficiency.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n写入 E50_package_selfsufficiency.json")