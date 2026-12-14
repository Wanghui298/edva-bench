"""audit_numbers2.py：改进版数字审计（容差匹配 + 排除参考文献/编号/日期）。"""
import json
import os
import re

import docx

W = r"./\user\Documents\deepseek-harness\default-workspace"
D = os.path.join(W, "paper_data")

doc = docx.Document(os.path.join(W, "paper_bench", "Benchmark稿_JCAD.docx"))
paras = [p.text for p in doc.paragraphs]
for tb in doc.tables:
    for row in tb.rows:
        for c in row.cells:
            paras.append(c.text)

# 排除参考文献、编号、日期行
EXCL = ("10.57760", "31253.11", "sciencedb", "doi.org", "cstr.cn", "http", "2026 年", "2026-",
        "GREC 2005", "Lecture Notes", "Springer", "IEEE", "ACM Trans", "Pattern Analysis")
body = []
for t in paras:
    if t.strip().startswith("[") and "]" in t[:4]:
        continue
    if any(k in t for k in EXCL):
        continue
    body.append(t)
text = "\n".join(body)

vals = []


def walk(o):
    if isinstance(o, dict):
        for v in o.values():
            walk(v)
    elif isinstance(o, list):
        for v in o:
            walk(v)
    elif isinstance(o, (int, float)) and not isinstance(o, bool):
        try:
            vals.append(float(o))
            vals.append(float(o) * 100)
        except Exception:
            pass


skip = {"e1_pages", "e1_pages_scale", "e1_pages_blind_scale", "e1_pages_ext"}
for root, dirs, files in os.walk(D):
    dirs[:] = [d for d in dirs if d not in skip]
    for f in files:
        if f.endswith(".json") and os.path.getsize(os.path.join(root, f)) < 40 * 1024 * 1024:
            try:
                walk(json.load(open(os.path.join(root, f), encoding="utf-8")))
            except Exception:
                continue
vals.sort()
print("载入数值 %d 个" % len(vals))

NUM = re.compile(r"(?<![\w.])(\d{1,3}(?:[ ,]\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![\w%])")
orph, seen = [], set()
for m in NUM.finditer(text):
    tok = m.group(1).replace(" ", "").replace(",", "")
    try:
        f = float(tok)
    except ValueError:
        continue
    if f < 2:
        continue
    tol = max(0.5, abs(f) * 0.002)
    import bisect
    i = bisect.bisect_left(vals, f - tol)
    ok = False
    while i < len(vals) and vals[i] <= f + tol:
        ok = True
        break
    if ok:
        continue
    ctx = text[max(0, m.start() - 50):m.end() + 50].replace("\n", " ")
    key = (tok, ctx[:50])
    if key in seen:
        continue
    seen.add(key)
    orph.append(dict(value=f, raw=m.group(0), context=ctx))

print("正文数字 token（排除文献/编号）：待查 %d 条" % len(orph))
for o in orph[:30]:
    print("  %-12s …%s…" % (o["raw"], o["context"][:95]))
json.dump(orph, open(os.path.join(D, "AUDIT_numbers2.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n写入 AUDIT_numbers2.json")
