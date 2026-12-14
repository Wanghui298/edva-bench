"""freeze_data.py：冻结实验数据 —— 给 paper_data 全部 JSON 与账本记指纹。

产出 paper_data/FREEZE.json：
  - 每个 JSON 的 sha256、字节数、mtime
  - 账本条数与内容哈希
  - 冻结时间

用法：python freeze_data.py            # 生成/更新冻结清单
      python freeze_data.py --check    # 校验当前数据是否与冻结时一致
"""
import argparse
import hashlib
import json
import os
import sys
import time

W = r"./\user\Documents\deepseek-harness\default-workspace"
DATA = os.path.join(W, "paper_data")
FREEZE = os.path.join(DATA, "FREEZE.json")


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot():
    items = {}
    for name in sorted(os.listdir(DATA)):
        if not name.endswith(".json") or name == "FREEZE.json":
            continue
        p = os.path.join(DATA, name)
        items[name] = dict(sha256=digest(p), size=os.path.getsize(p))
    facts = json.load(open(os.path.join(DATA, "paper_facts.json"), encoding="utf-8"))
    n = facts.get("n_facts") or len(facts["facts"])
    return dict(frozen_at=time.strftime("%Y-%m-%d %H:%M:%S"), n_files=len(items),
                n_facts=n, files=items)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    snap = snapshot()
    if a.check:
        if not os.path.exists(FREEZE):
            print("尚未冻结，请先运行 python freeze_data.py")
            return 1
        old = json.load(open(FREEZE, encoding="utf-8"))
        changed = [k for k in old["files"] if k not in snap["files"]
                   or old["files"][k]["sha256"] != snap["files"][k]["sha256"]]
        added = [k for k in snap["files"] if k not in old["files"]]
        print("冻结时间：%s（%d 个文件，%d 条账本）" % (old["frozen_at"], old["n_files"], old["n_facts"]))
        print("内容变动：%d 个 %s" % (len(changed), changed or ""))
        print("新增文件：%d 个 %s" % (len(added), added or ""))
        if changed:
            print("★ 冻结后实验数据被改动，需人工确认来源")
            return 2
        print("✓ 实验数据与冻结时完全一致")
        return 0

    json.dump(snap, open(FREEZE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("已冻结 %d 个文件、%d 条账本 → %s" % (snap["n_files"], snap["n_facts"], FREEZE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
