# Which command reproduces which number

> Every result below was produced on Python 3.12 and needs **no client drawing**.
> Conventions: `L_ideal = 354 231.9 mm`, `L_eval = 334 602.4 mm` (industrial drawing A).
> The client drawings are not shipped, but their **aggregates** are (`data/A_aggregates.json`),
> so everything derived from them is recomputable.

## 0. Start here — the whole ledger

```bash
python scripts/verify_facts.py            # expect PASS 440 | FAIL 0 | coverage 440/491
python scripts/verify_facts.py --deep     # adds a re-rendering spot check (slower)
```

Corresponds to Sections 5.16–5.17 of the paper (availability and tooling).
**51 uncovered = 45 MANUAL + 6 AUTO entries that need private drawings** (list in Appendix A).

## 1. Metrics and the analytic expression (Sections 3.2–3.9)

| Paper | Number | Command / data |
|---|---|---|
| Table 5 / 14 | δ = 259.2 / 275.0 mm²; ΔIoU 0.2927% / 0.1553% | `scripts/e3d_measure.py`; `data/E3d*.json` |
| Table 6 / 16 | N* = 12 / 20 / 37 / ≥48 | `scripts/gen_nstar_analytic.py` (analytic), `scripts/e3d_measure.py` (measured) |
| Table 15 | ratio 0.68–0.88 (B/C/F) | `scripts/e3d_measure.py --all` |
| sagitta s = r(1−cos(π/N)) | 0.038 mm at r = 10, N = 36 | `scripts/gen_sagitta.py` |

## 2. Missing coverage and dilution (Section 5.1)

| Item | Number | Command |
|---|---|---|
| 707 SPLINE/ELLIPSE never compared | 143 870 → 143 870 (−0.00%) | `scripts/e3a_circle2.py`; `data/E30*.json` |
| if drawn, would trigger the alarm | 5.98 percentage points | same, analytic estimate |
| dilution (isolated page → page0 → drawing A) | 30.44% → 2.47% → 0.108% | `scripts/e3bc.py`; `data/E25E27.json` |

## 3. Line-width mapping (Section 5.1.2, Table 13)

```bash
python scripts/e0_render.py --dxf data/fixture.dxf --outdir out/e0 --ppm 6
python scripts/e0b_survey4.py --outdir out/ --ppm 12
```

| px/mm | relative ink at 0.13 / 0.25 / 0.50 mm |
|---|---|
| 2 | 1.00 / 7.51 / 11.20 |
| 6 | 1.00 / **1.00** / 1.81 |
| 12 | 1.00 / 1.69 / 2.38 |

> `e0_render.py` renders three implementations; its `ours` branch needs the authors' private renderer
> `p7_render_pdf4.py` (not shipped) and is skipped, while the two ezdxf backends render normally.

## 4. Five-implementation survey (Section 5.2, Tables 11/12)

```bash
python scripts/e0b_survey4.py --outdir out/survey --ppm 12
```

Outputs: `data/E0b_survey.json`, `data/E0b3_five_implementations.json`, `data/E0b2_coverage_matrix.json`.

## 5. κ calibration and the large-scale sweep (Section 5.20, Tables 27–29)

```bash
python scripts/e55.py        # banded κ (unclamped / sub-pixel / clamped)
python scripts/e58.py        # page0 re-measurement: κ = 0.670 / 0.675 / 0.658
python scripts/e59.py        # per-entry prediction vs measurement
python scripts/mass100k_render.py   # 100 000 renderings (~2005 s, optional)
```

| Quantity | Value | Data |
|---|---|---|
| median κ over 100 000 cases | 0.844 (IQR 0.661–2.340) | `data/E17_mass100k_render.json` |
| median over 112 drawing-level cases | 0.837, CI [0.784, 0.869] | `data/E14_mass_*.json` |
| median over 2 328 ledger entries | 0.785 | `data/E3d*.json` |
| closed form, unclamped | 2/3 = 0.667 (measured 0.691–0.712) | `scripts/e55.py` |

**Note**: the three medians are not the same quantity — always state the sample
(single-circle / drawing level / mixed level).

## 6. Threshold robustness and placebo (Section 5.21, Tables 24/25)

```bash
python scripts/e60.py     # four main conclusions across δ_thr ∈ {0.1, 0.2, 0.3, 0.5, 1.0}%
python scripts/e61.py     # placebo: CIRCLE → 360-gon
python scripts/e64.py     # three metric families (ΔIoU / Chamfer / boundary F1)
```

| Conclusion | Where it holds |
|---|---|
| C1 poly36 visible (≥ 3.125%) | whole 0.1–1.0% range |
| C2 drop visible (≥ 14.276%) | whole range |
| C3 **arc2line invisible** | 6 px/mm needs δ_thr ≥ 0.3%; 12 px/mm needs ≥ 1.0% (matplotlib 0.523%) |
| C4 the 707 entities would alarm if drawn (5.98 points) | whole range |

Placebo floor: **1.24% (renderer here) / 1.65% (PyMuPDF)** — above arc2line's 0.18–0.27%,
i.e. that degradation is **indistinguishable from a zero change** under the pixel convention.

## 7. Heavy overlap and non-additivity (Section 5.19, Table 26)

```bash
python scripts/e11_overlap_dense.py      # 5 high-overlap pages dense1–5
python scripts/e3b2_overlap.py           # centre distance squeezed to 0.6r: coefficient 0.917–1.000
```

## 8. Figures

```bash
python scripts/draw_figures.py --dir data --out figures      # Figures 1–3
python scripts/e12_fig_vars.py                               # Figure 4
python scripts/analyze_mass2.py                              # Figures 5–6
```

## 9. One-table summary

The four implementations × five steps verdict is in `README.md` and Table 30 of the paper;
`scripts/s5_calibrate.py --recorded` reproduces it in place.
