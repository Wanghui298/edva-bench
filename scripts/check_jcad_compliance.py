"""check_jcad_compliance.py：按《数据集和Benchmark论文栏目投稿要求》逐项检查 v24。"""
import re

import docx

W = r"./\user\Documents\deepseek-harness\default-workspace"
d = docx.Document(W + r"\paper_bench\Benchmark稿_JCAD.docx")
ps = [p.text.strip() for p in d.paragraphs if p.text.strip()]
b = "\n".join(ps)

def has(*keys):
    return all(k in b for k in keys)

checks = []
def add(name, ok, note=""):
    checks.append((name, ok, note))

# 前置部分
add("题名（中英）", "Benchmark for Engineering-Drawing Vectorization" in b)
add("作者+单位（中英）", "石嘴山工贸职业技术学院" in b and "Shizuishan Vocational College" in b)
add("通信作者工作邮箱", "wh2980460933@163.com" in b)
add("作者贡献（逐人）", "作者贡献" in b)
add("摘要（中文）", "摘  要：" in b or "摘要：" in b)
add("摘要（英文）", "Abstract:" in b)
add("关键词 3–5 个（中文）", "关键词：" in b)
add("关键词（英文）", "Key words:" in b)
add("中图分类号", "中图法分类号" in b or "中图分类号" in b)
add("基金项目（如有）", "基金" in b, "文中未写基金，如无应可省略")

# 正文九节
for name, key in [("引言", "引言"), ("相关工作", "相关工作"), ("方法与技术细节", "方法与技术细节"),
                  ("核心内容描述", "核心内容描述"), ("验证与评估", "验证与评估"),
                  ("使用说明", "使用说明"), ("价值与局限", "价值与局限"),
                  ("可用性说明", "可用性说明"), ("工具与代码可用性", "工具与代码可用性")]:
    add("正文：" + name, key in b)

# 后置
add("共享约定", "共享约定" in b)
add("伦理与利益冲突声明", "伦理" in b and "利益冲突" in b)
add("附录", "附录" in b)

# 参考文献
refs = [t for t in ps if re.match(r"^\[\d+\]", t)]
add("参考文献条目数 ≥8", len(refs) >= 8, "共 %d 条" % len(refs))
add("文献含 DOI 或 URL 的比例", sum(1 for t in refs if "DOI" in t or "http" in t) >= len(refs) * 0.5,
    "%d/%d" % (sum(1 for t in refs if "DOI" in t or "http" in t), len(refs)))

# 数据可用性（关键）
add("列出数据集名称", "EDVA-Bench" in b)
add("给出唯一标识（DOI/CSTR）", "10.57760" in b and "31253.11" in b)
add("给出可公开访问地址", bool(re.search(r"https?://\S*scidb", b)), "文中未给出 scidb 记录页 URL")
add("关联数据集/历史版本", "v1.0" in b and "v1.1" in b, "仅正文提及，无独立『关联数据集』条目")

print("=== JCAD 数据集/Benchmark 栏目 合规检查（v24）===")
fails = [c for c in checks if not c[1]]
for name, ok, note in checks:
    print("%s %-26s %s" % ("✅" if ok else "❌", name, note))
print()
print("未通过项：%d / %d" % (len(fails), len(checks)))
for name, _, note in fails:
    print("  -", name, note)
