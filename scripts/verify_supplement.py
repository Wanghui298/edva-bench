"""verify_supplement.py：v1.3 新增数字的自动对账（此前这些数字不在 491 条主账本覆盖范围内）。

做法：为每个新增关键数字登记「值 + 出处 + 正文中应出现的次数区间」，
逐条在 docx 里检索并核对出现次数；任何一条对不上就 FAIL 并打印上下文。
"""
import json
import os
import re

import docx

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")
SUP = os.path.join(D, "paper_facts_v13_supplement.json")

# 若补充账本不存在，先按登记表生成（值全部来自 E35–E43 产物）
REG = [
    # (id, 值, 允许出现次数下限, 上限, 说明)
    ("E37.pages", "300 页", 2, 99, "300 页扩展集"),
    ("E37.objects", "16 420", 2, 99, "对象总数"),
    ("E37.poly36_cov", "0%", 1, 99, "poly36 覆盖 0%"),
    ("E37.poly_half_cov", "49.4%", 1, 99, "poly_half 覆盖均值"),
    ("E43.pages", "40 页", 2, 99, "40 页大图幅集"),
    ("E43.L_median", "324 974", 1, 99, "大图幅页墨长度中位"),
    ("E43.dIoU_N37w50", "0.190%", 1, 99, "N=37,w=0.50 中位 ΔIoU"),
    ("E43.dIoU_N37w25", "0.380%", 1, 99, "N=37,w=0.25 中位 ΔIoU"),
    ("E43.below", "40/40", 0, 99, "40/40 页低于阈值（可写为「全部」）"),
    ("E35.files", "125", 2, 99, "外部含圆文件数"),
    ("E35.groups", "750", 2, 99, "外部比值组数"),
    ("E35.median", "0.745", 2, 99, "外部中位"),
    ("E35.ci_lo", "0.741", 1, 99, "整群 CI 下界"),
    ("E35.ci_hi", "0.758", 1, 99, "整群 CI 上界"),
    ("E35.N12", "0.678", 1, 99, "N=12 层中位"),
    ("E35.N20", "0.773", 1, 99, "N=20 层中位"),
    ("E35.N37", "0.927", 1, 99, "N=37 层中位"),
    ("E38.corpus", "0.798", 1, 99, "换语料同网格"),
    ("E38.share_corpus", "62%", 1, 99, "换语料贡献"),
    ("E38.share_grid", "41%", 1, 99, "换网格贡献"),
    ("E35.r_recursive", "607", 1, 99, "递归取全文件数"),
    ("E35.r_readable", "555", 1, 99, "可读文件数"),
    ("E42.ratio_med", "0.831", 1, 99, "实测/解析比值中位"),
    ("E42.ratio_max", "1.738", 1, 99, "比值上限"),
    ("E39.cov_lo", "0.925", 1, 99, "覆盖率下限"),
    ("E39.cov_hi", "0.972", 1, 99, "覆盖率上限"),
    ("E40.text_share", "0.50%", 1, 99, "文字漏计占比"),
    ("E39.corr", "0.088", 1, 99, "覆盖率-比值相关"),
    ("E28b.page", "2.582%", 1, 99, "合成页整页实测"),
    ("E28b.fold", "2.752%", 1, 99, "合成页折算值"),
    ("E30.mpl", "0.620", 1, 99, "matplotlib 路径中位"),
    ("E34.mupdf_lo", "0.740", 1, 99, "MuPDF 路径下界"),
    ("E34.mupdf_hi", "0.749", 1, 99, "MuPDF 路径上界"),
    ("E25.naive_w", "0.087", 1, 99, "naive CI 宽度"),
    ("E25.cluster_w", "0.080", 1, 99, "整群 CI 宽度"),
    ("E33.grid", "5 组", 0, 99, "阈值网格组数（可写为汉字）"),
]

if not os.path.exists(SUP):
    json.dump(dict(note="v1.3 新增数字（E35–E43）的登记表，供 verify_supplement.py 对账",
                   items=[dict(id=i, pattern=p, min_n=a, max_n=b, note=n) for i, p, a, b, n in REG]),
              open(SUP, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("已生成补充账本 paper_facts_v13_supplement.json")

sup = json.load(open(SUP, encoding="utf-8"))
doc = docx.Document(os.path.join(W, "paper_bench", "Benchmark稿_JCAD.docx"))
paras = [p.text for p in doc.paragraphs]
for tb in doc.tables:
    for row in tb.rows:
        for c in row.cells:
            paras.append(c.text)
text = "\n".join(paras)

fails = []
for it in sup["items"]:
    n = len(re.findall(re.escape(it["pattern"]), text))
    ok = it["min_n"] <= n <= it["max_n"]
    if not ok:
        fails.append((it["id"], it["pattern"], n, it["min_n"], it["max_n"], it["note"]))
    print("%-20s %-12s 出现 %2d 次  %s" % (it["id"], it["pattern"], n, "OK" if ok else "**FAIL**"))

print("\n共 %d 条：PASS %d ｜ FAIL %d" % (len(sup["items"]), len(sup["items"]) - len(fails), len(fails)))
for f in fails:
    print("  FAIL %s（%s）出现 %d 次，期望 %d–%d ｜ %s" % f)
