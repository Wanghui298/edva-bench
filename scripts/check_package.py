"""check_package.py：离线自检——校验清单、账本条数与关键算术，不需要私有图纸。"""
import hashlib, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main():
    ok = True
    man = os.path.join(ROOT, "MANIFEST.sha256")
    bad = 0
    if os.path.exists(man):
        for line in open(man, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            h, rel = line.split("  ", 1)
            p = os.path.join(ROOT, rel.replace("/", os.sep))
            if not os.path.exists(p) or sha256(p) != h:
                bad += 1
    print("清单校验：%d 个不一致" % bad)
    ok &= bad == 0

    facts = json.load(open(os.path.join(ROOT, "data", "paper_facts.json"), encoding="utf-8"))
    n = len(facts["facts"])
    print("账本条目：%d" % n)
    ok &= n == 491

    idx = {f["id"]: f["value"] for f in facts["facts"]}
    calc = 100 * idx["E3d.w0.5.N37.delta_measured"] / (idx["E3d.L_ideal"] * 0.5)
    print("ΔIoU(复算) = %.4f%%  账本值 = %.4f%%" % (calc, idx["E3d.w0.5.N37.dIoU_ideal"]))
    ok &= abs(calc - idx["E3d.w0.5.N37.dIoU_ideal"]) < 1e-3

    print("自检", "通过" if ok else "失败")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
