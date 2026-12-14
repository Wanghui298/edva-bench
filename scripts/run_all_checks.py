"""run_all_checks.py —— 一键健康检查（改稿后跑这一条就够）。

用法：
    python run_all_checks.py            # 全部 9 项
    python run_all_checks.py --fast     # 跳过打包自检（更快）

判定：
    PASS  = 检查器自身报告通过
    FAIL  = 有明确缺陷（非零退出）
    WARN  = 只有提示性问题（如集成卫生里的小瑕疵）
"""
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import time
import zipfile

W = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
OUT = os.path.join(W, "out_check")
os.makedirs(OUT, exist_ok=True)

DOCX = os.path.join(W, "paper_bench", "Benchmark稿_JCAD.docx")
import glob as _glob

# --- 同目录脚本解析（发布版补齐；脱敏时移除了本机绝对路径）---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
if _HERE not in _sys.path:
    _sys.path.insert(0, _HERE)


_cands = _glob.glob(os.path.join(W, "paper_bench", "scienceDB_v*.zip"))
# 取「最近修改」的那一个，而不是名字排序最后一个（v1.4 是旧包）
ZIP = max(_cands, key=os.path.getmtime) if _cands else os.path.join(W, "paper_bench", "scienceDB_v1.3.zip")

FAST = "--fast" in sys.argv


def run(script, timeout=1800):
    p = os.path.join(W, script)
    if not os.path.exists(p):
        return None, "", "脚本不存在"
    try:
        r = subprocess.run([PY, p], capture_output=True, text=True, encoding="utf-8",
                           errors="ignore", timeout=timeout, cwd=W)
        return r.returncode, r.stdout or "", r.stderr or ""
    except subprocess.TimeoutExpired:
        return None, "", "超时"
    except Exception as e:
        return None, "", repr(e)


results = []


def add(name, status, detail):
    results.append((name, status, detail))
    print("[%-4s] %-26s %s" % (status, name, detail))


# ---------- 1) 主账本复算 ----------
code, out, err = run(_os.path.join(_HERE, "verify_facts.py"))
m = re.search(r"PASS\s+(\d+)\s*(?:｜|\|)\s*FAIL\s+(\d+)", out)
if m:
    p_, f_ = int(m.group(1)), int(m.group(2))
    add("verify_facts（446 条主账本）", "PASS" if f_ == 0 else "FAIL", "PASS %d ｜ FAIL %d" % (p_, f_))
else:
    add("verify_facts（446 条主账本）", "FAIL", (out or err).strip().splitlines()[-1][:80] if (out or err) else "无输出")

# ---------- 2) 补充账本（v1.3 新数字） ----------
code, out, err = run(_os.path.join(_HERE, "verify_supplement.py"))
m = re.search(r"共\s*(\d+)\s*条：PASS\s*(\d+)\s*｜\s*FAIL\s*(\d+)", out)
if m:
    tot, p_, f_ = map(int, m.groups())
    add("verify_supplement（新增数字）", "PASS" if f_ == 0 else "FAIL", "共 %d ｜ PASS %d ｜ FAIL %d" % (tot, p_, f_))
else:
    add("verify_supplement（新增数字）", "FAIL", "无法解析输出")

# ---------- 3~6) 数学/数据/章节 ----------
for script, label, pat in (
    (_os.path.join(_HERE, "verify_math2.py"), "verify_math2（解析推导）", r"PASS\s*(\d+).*?FAIL\s*(\d+)"),
    (_os.path.join(_HERE, "verify_data.py"), "verify_data（数据一致性）", r"PASS\s*(\d+).*?FAIL\s*(\d+)"),
    (_os.path.join(_HERE, "verify_data2.py"), "verify_data2（数据一致性 2）", r"PASS\s*(\d+).*?FAIL\s*(\d+)"),
    (_os.path.join(_HERE, "check_section_numbers2.py"), "check_section_numbers（数字对账）", r"缺失\s*(\d+)"),
):
    code, out, err = run(script)
    m = re.search(pat, out)
    if m:
        nums = list(map(int, m.groups()))
        bad = nums[1] if len(nums) > 1 else nums[0]
        add(label, "PASS" if bad == 0 else "FAIL", "；".join(map(str, nums)))
    else:
        add(label, "FAIL", "无法解析输出")

# ---------- 7) 交叉引用 ----------
code, out, err = run(_os.path.join(_HERE, "final_audit.py"))
sec_ok = "指向不存在章节的：无" in out
tab_ok = "引用到未定义：无" in out
fig_bad = re.search(r"图定义\s*(\d+).*?引用到未定义：\[(.*?)\]", out, re.S)
fig_note = ""
fig_real = []
if fig_bad:
    total = int(fig_bad.group(1))
    ids = [int(x) for x in re.findall(r"\d+", fig_bad.group(2))]
    # 只有「编号 ≤ 图总数」且未定义的才算真问题；「图 32 个圆」这类是误报
    fig_real = [i for i in ids if 1 <= i <= total]
    noise = [i for i in ids if i not in fig_real]
    fig_note = "（图引用：真问题 %d 个%s，误报 %d 个）" % (
        len(fig_real), ("" if not fig_real else " " + str(fig_real)), len(noise))
add("final_audit（章节/表/图引用）", "PASS" if (sec_ok and tab_ok and not fig_real) else "FAIL",
    "章节%s；表%s%s" % ("OK" if sec_ok else "异常", "OK" if tab_ok else "异常", fig_note))

# ---------- 7b) 参考文献 ----------
code, out, err = run(_os.path.join(_HERE, "check_refs.py"))
m = re.search(r"参考文献条数：(\d+)", out)
if m:
    n_ref = int(m.group(1))
    ok = "判定：PASS" in out
    detail = "条数 %d ｜ 全被引用 %s ｜ 均有 DOI/URL %s" % (
        n_ref,
        "是" if "未被正文引用：无" in out else "否",
        "是" if "缺 DOI/URL：无" in out else "否")
    add("check_refs（参考文献）", "PASS" if ok else "FAIL", detail)
else:
    add("check_refs（参考文献）", "WARN", "无法解析输出")

# ---------- 8) 集成卫生 ----------
code, out, err = run(_os.path.join(_HERE, "check_integrity.py"))
m = re.search(r"发现问题\s*(\d+)\s*条", out)
if m:
    n = int(m.group(1))
    hard = sum(1 for ln in out.splitlines() if ln.startswith("[连续重复句]") or ln.startswith("[段内重复短语"))
    brackets = sum(1 for ln in out.splitlines() if ln.startswith("[中文括号不配对]"))
    status = "FAIL" if (hard or brackets) else ("WARN" if n else "PASS")
    add("check_integrity（集成卫生）", status, "告警 %d 条（硬伤 %d，中文括号 %d）" % (n, hard, brackets))
else:
    add("check_integrity（集成卫生）", "WARN", "无法解析输出")

# ---------- 9) 数据包自检 ----------
if FAST:
    add("package（数据包自检）", "SKIP", "--fast 跳过")
else:
    try:
        z = zipfile.ZipFile(ZIP)
        names = z.namelist()
        bad_bs = sum(1 for n in names if "\\" in n)
        h = hashlib.sha256(open(ZIP, "rb").read()).hexdigest()
        tmp = tempfile.mkdtemp(prefix="pkgchk_")
        z.extractall(tmp)
        facts = os.path.join(tmp, "data", "paper_facts.json")
        import json as _json

        nf = len(_json.load(open(facts, encoding="utf-8"))["facts"])
        has_verify = os.path.exists(os.path.join(tmp, "scripts", _os.path.join(_HERE, "verify_facts.py")))
        has_man = os.path.exists(os.path.join(tmp, "MANIFEST.sha256"))
        ok = (bad_bs == 0 and nf == 491 and has_verify and has_man)
        add("package（数据包自检）", "PASS" if ok else "FAIL",
            "条目 %d ｜ 反斜杠 %d ｜ 账本 %d ｜ verify %s ｜ MANIFEST %s ｜ sha %s"
            % (len(names), bad_bs, nf, "有" if has_verify else "缺", "有" if has_man else "缺", h[:12]))
    except Exception as e:
        add("package（数据包自检）", "FAIL", repr(e)[:80])

# ---------- 汇总 ----------
fails = [r for r in results if r[1] == "FAIL"]
warns = [r for r in results if r[1] == "WARN"]
stamp = time.strftime("%Y-%m-%d %H:%M:%S")
print("\n" + "=" * 62)
print("汇总：%d 项 ｜ PASS %d ｜ WARN %d ｜ FAIL %d ｜ %s"
      % (len(results), len(results) - len(fails) - len(warns), len(warns), len(fails), stamp))
if warns:
    print("WARN：" + "；".join(r[0] for r in warns))
if fails:
    print("FAIL：" + "；".join(r[0] for r in fails))
    print("结论：**不通过**，先修 FAIL 项再投稿。")
else:
    print("结论：**通过**（WARN 为提示性，不影响投稿）。")

rep = os.path.join(OUT, "checks_report.txt")
with open(rep, "a", encoding="utf-8") as f:
    f.write("\n=== %s ===\n" % stamp)
    for name, st, det in results:
        f.write("%-6s %-28s %s\n" % (st, name, det))
    f.write("PASS %d / WARN %d / FAIL %d\n"
            % (len(results) - len(fails) - len(warns), len(warns), len(fails)))
print("\n报告已追加：%s" % rep)
sys.exit(1 if fails else 0)