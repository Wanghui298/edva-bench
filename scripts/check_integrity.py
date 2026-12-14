"""check_integrity.py（v2）：集成卫生检查——过滤掉合法情形，只报真问题。

过滤规则：
  · 公式行（含 = 或 Σ 或 ΔIoU( 或 max{）不算「段尾缺标点」
  · 作者行、单位行、关键词行、英文题名/摘要行、参考文献条目不算
  · 脚注 1) 2) 的括号不算不配对
  · 合法的英文重复短语（同一短语在英文摘要中出现）不计
"""
import re

import docx

W = r"./\user\Documents\deepseek-harness\default-workspace"
doc = docx.Document(W + r"\paper_bench\Benchmark稿_JCAD.docx")
ps = [p.text.strip() for p in doc.paragraphs if p.text.strip()]

FORMULA = re.compile(r"[=＝]|Σ|ΔIoU\(|max\{|min\(|s\(r,N\)|π|≈")
SKIP_PREFIX = ("表 ", "Table ", "图 ", "Fig", "关键词", "Key words", "Abstract:", "摘要：",
               "WANG", "ZHAO", "ZHANG", "(通信作者", "1)", "（通信作者", "E-mail", "@")
issues = []

# 1) 连续重复句
for i in range(len(ps) - 1):
    if len(ps[i]) > 20 and ps[i] == ps[i + 1]:
        issues.append(("连续重复句", i, ps[i][:60]))

# 2) 中文段内重复短语（英文摘要允许常规重复，跳过非中文行）
for i, t in enumerate(ps):
    if len(t) < 40 or not re.search(r"[\u4e00-\u9fff]", t):
        continue
    for L in (26, 20):
        seen = set()
        for k in range(len(t) - L + 1):
            sub = t[k:k + L]
            if sub.strip() and sub in seen:
                issues.append(("段内重复短语(%d字)" % L, i, sub[:50]))
                break
            seen.add(sub)
        else:
            continue
        break

# 3) 括号配对（去掉脚注 1) 2) 后判断）
for i, t in enumerate(ps):
    tc = re.sub(r"(?<!\()\d\)", "", t)   # 仅移除脚注式 1) 2)，保留 (3) 这类
    if tc.count("（") != tc.count("）"):
        issues.append(("中文括号不配对", i, "（%d / ）%d：%s" % (tc.count("（"), tc.count("）"), t[:50])))
    if tc.count("(") != tc.count(")"):
        issues.append(("英文括号不配对", i, "( %d / ) %d：%s" % (tc.count("("), tc.count(")"), t[:50])))

# 4) 段尾标点（排除公式、标题、图表题注、作者与关键词行）
for i, t in enumerate(ps):
    if len(t) < 30 or FORMULA.search(t) or t.startswith(SKIP_PREFIX):
        continue
    if re.search(r"[。！？；：）】」”\.\)]$", t):
        continue
    issues.append(("段尾缺标点", i, t[-40:]))

# 5) 占位符（待填属已知项，单独提示）
for i, t in enumerate(ps):
    if any(k in t for k in ("TODO", "XXX", "待补")) or ("【待填" in t and "ScienceDB" not in t):
        issues.append(("占位符", i, t[:80]))

print("发现问题 %d 条" % len(issues))
from collections import Counter

for k, v in Counter(k for k, _, _ in issues).items():
    print("  %-18s %d 条" % (k, v))
for k, i, ctx in issues[:20]:
    print("[%s] 段%d：%s" % (k, i, ctx))
print("\n提示：正文含 1 处【待填：ScienceDB 记录页 URL】，属已知待补项（DOI 激活后填入）。")
