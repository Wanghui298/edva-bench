# Release checklist (executed 2026-12-14)

> Chinese original: [`发布检查单.md`](发布检查单.md).
> This file records the checks that were **actually run** before release — it is not a template.

## 1. Privacy and licensing

| Check | Method | Result |
|---|---|---|
| Client organisation names, drawing numbers, part names | full-text scan (.py/.md/.json/.txt/.cff/.yml) | **0 hits** (originally 348 occurrences in 97 files, replaced by `ANON_A`…`ANON_H`, `ANON_ORG`, `ANON_P1`…`ANON_P5`) |
| Local absolute paths (user home, drive-letter paths) | same scan + regex cleanup | **0 hits** |
| The red-line directory (never written into the repository) | same scan | **0 hits** |
| Client-drawing DXFs | full `*.dxf` inventory | **100 files, all synthetic**: `page*_ext`×45, anonymised copies `S#`×25, variants (gt/arc2line/drop/poly36/poly_half/text_drop)×25, `fixture.dxf`×1 |
| Public library names (LibreCAD / QCAD) | kept | these are **public** part libraries used for the external re-check; kept so the numbers can be traced |

## 2. Reproducibility (the promise of Section 5.17)

In the repository root, with `PYTHONPATH` cleared:

```
python scripts/verify_facts.py
→ PASS 440 | FAIL 0 | SKIP 0 | coverage 440/491
```

**Consistent with the paper**: 440 entries are independently reproducible in public; the remaining 51
= 45 MANUAL + 6 AUTO entries that need private drawings. The anonymisation (consistent renaming) does not
change any number — confirmed by the run quoted above.

## 3. Consistency with the paper

| Paper | Repository |
|---|---|
| Table 30 (four implementations × five steps) | `data/table30_verdicts.json` (**verbatim transcription**) + `scripts/s5_calibrate.py --recorded` |
| Tables 11/12 (five-implementation survey) | `data/E0b3_five_implementations.json`, `scripts/e0b_survey4.py` |
| Tables 5/14/15 (analytic vs measured) | `scripts/e3d_measure.py` + `data/E3d*.json` |
| Tables 27–29 (κ calibration) | `scripts/e55.py`, `e58.py`, `e59.py` + `data/E14/E17*.json` |
| Tables 24/25 (metric families) | `scripts/e64.py`, placebo `e61.py`, thresholds `e60.py` |
| Table 8 (self-assessment fails) | the two "renderer here" rows of `s5_calibrate.py --recorded` |

Actual output of `scripts/s5_calibrate.py --recorded` (excerpt):

```
Renderer here (old, frozen)  4/7 ✗  2 lv ✗ / 3 lv ✓  zero ink ✗  3.12%  0.18% ✗/0.19% ✗  48.8%  FAIL
Renderer here (fixed)        7/7    2 lv ✗ / 3 lv ✓  IoU 1.00    3.19%  0.18% ✗/0.20% ✗  49.2%  FAIL
ezdxf+matplotlib             7/7    1 lv ✗ / 2 lv ✗  IoU 1.00    4.70%  0.27% ✗/0.52%     75.8%  FAIL
ezdxf+PyMuPDF                7/7    3 lv ✓ / 3 lv ✓  IoU 1.00    4.44%  0.27% ✗/0.32% ✗  41.4%  FAIL
Verdict: 0 / 4 implementations pass all five steps
```

## 3.5 Runtime verification (executed, Python 3.12, `PYTHONPATH` cleared)

| # | Command | Result |
|---|---|---|
| 1 | `python scripts/verify_facts.py` | **PASS 440 ｜ FAIL 0 ｜ SKIP 0 ｜ coverage 440/491** |
| 2 | `python scripts/s5_calibrate.py --recorded` | prints Table 30; verdict **0/4 pass**; exit code 0 |
| 3 | `python scripts/s5_calibrate.py --derive` | derives S1/S2 from `E0b3`, same direction as Table 30; exit code 0 |
| 4 | `python scripts/s5_calibrate.py --renderer "python scripts/render_reference.py --dxf {dxf} --out {png} --ppm {ppm} --lw {lw}" --ppm 6` | widths read **0.167 / 0.500 / 0.500 mm** → **2 levels → S2 FAIL** (same direction as the matplotlib row); exit code 0 |
| 5 | `python scripts/render_reference.py --dxf data/fixture.dxf --out out/x.png --ppm 6 --lw 0.25` | renders normally |
| 6 | `python scripts/e0b_survey4.py --outdir out/survey --ppm 12` | four implementations run; `custom` hatch **0.00**, nested block **0.82**; matplotlib / pymupdf **1.00** (same direction as Table 11); MTEXT 0.05 (sampling does not land on glyphs, as stated in the paper) |
| 7 | `python tests/smoke.py` | 4 checks PASS |

**Known non-runnable item**: the `ours` branch of `e0_render.py` needs the authors' private renderer
`p7_render_pdf4.py` (not shipped). That branch reports an error and is skipped; the other two implementations
render normally. This is **expected** and documented in `data-boundary-en.md`.

**Portability fix made for this**: 41 scripts invoked sibling scripts by bare filename, which breaks once
absolute paths are removed; they now resolve siblings from `__file__`.

## 4. Self-check

```
python tests/smoke.py
→ key files, synthetic-set count, five-step driver and ledger re-check: all PASS
```

## 5. Deliberately not included

- the 13 client drawings (only `data/A_aggregates.json` is provided);
- the 300-page and 40-page extension sets (~86 MB; rebuildable by script);
- bitmap PDFs and the oversized drawing.

## 7. AI involvement

The text and code were prepared with AI assistance; the division of work is in the README
section *AI assistance disclosure*. Key points: **conclusions are the authors'; all 491 ledger entries were
re-checked by the authors; every number is recomputable by the scripts.**

## 6. Decisions taken before release

1. Platform: **GitHub**;
2. Repository name: `edva-bench`;
3. Licence: **code Apache-2.0, data CC BY 4.0** (decided 2026-12-14).
