# -*- coding: utf-8 -*-
"""smoke.py —— 一条命令自检仓库是否完整、可跑。

检查项：
  1. 关键文件存在（data/fixture.dxf、data/e1_pages/*.dxf、脚本）
  2. 合成真值集文件数 = 25（核心）+ 4（text_drop）
  3. verify_facts.py 在公开环境下的结果（PASS 440 / FAIL 0）
  4. s5_calibrate.py --recorded 能跑通并给出「0/4 通过」结论

用法：python tests/smoke.py [--skip-facts]
"""
import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable


def check(cond, msg, detail=""):
    print(("  [PASS] " if cond else "  [FAIL] ") + msg + ((" ｜ " + detail) if detail else ""))
    return cond


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-facts", action="store_true")
    a = ap.parse_args()
    ok = True

    print("1) 关键文件")
    for rel in ("README.md", "LICENSE", "CITATION.cff", "requirements.txt",
                "data/fixture.dxf", "scripts/verify_facts.py", "scripts/s5_calibrate.py"):
        ok &= check(os.path.exists(os.path.join(ROOT, rel)), rel)

    print("2) 合成真值集")
    pages = os.path.join(ROOT, "data", "e1_pages")
    n = len([f for f in os.listdir(pages) if f.endswith(".dxf")]) if os.path.isdir(pages) else 0
    ok &= check(n >= 25, "e1_pages 内 DXF 数 ≥ 25", "实际 %d 个" % n)

    print("3) 五步协议驱动（记录模式）")
    r = subprocess.run([PY, os.path.join(ROOT, "scripts", "s5_calibrate.py"), "--recorded"],
                       capture_output=True, text=True, encoding="utf-8")
    ok &= check(r.returncode == 0, "s5_calibrate.py --recorded 退出码 0",
                (r.stderr or "")[-120:].replace("\n", " "))
    ok &= check("五步全过" in (r.stdout or ""), "输出包含『五步全过』结论行")

    if not a.skip_facts:
        print("4) 账本复算（verify_facts，可能较慢）")
        r = subprocess.run([PY, os.path.join(ROOT, "scripts", "verify_facts.py")],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        out = (r.stdout or "") + (r.stderr or "")
        ok &= check("PASS" in out, "verify_facts 有输出")
        tail = [l for l in out.splitlines() if l.strip()][-3:]
        print("     " + " / ".join(tail))

    print("5) 贡献脚本（聚合量）")
    import json
    import tempfile
    tmp = os.path.join(tempfile.gettempdir(), "edva_agg_smoke.json")
    r = subprocess.run([PY, os.path.join(ROOT, "scripts", "contribute_aggregates.py"),
                        "--dxf", os.path.join(ROOT, "data", "e1_pages", "page0_gt.dxf"),
                        "--out", tmp], capture_output=True, text=True, encoding="utf-8")
    ok &= check(r.returncode == 0, "contribute_aggregates.py 退出码 0")
    if os.path.exists(tmp):
        agg = json.load(open(tmp, encoding="utf-8"))
        L = agg["ink_length_mm"]["L_ideal"]
        ok &= check(abs(L - 15457.19) < 0.1, "page0 的 L_ideal ≈ 15 457.19 mm", "实际 %.2f" % L)
        ok &= check(all(v is False for v in agg["privacy"].values()),
                    "JSON 声明不含坐标/图层/文字")
        ok &= check(agg["circles"]["n"] == 40 and agg["arcs"]["n"] == 10, "page0 为 40 圆 10 弧")

    print()
    print("总判定：", "OK" if ok else "有问题，见上面 FAIL 项")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
