# Paper notes and boundaries — a one-page guide for users

> Full derivation: DOI [10.5281/zenodo.25172915](https://doi.org/10.5281/zenodo.25172915) (Chinese and English full texts).
> Chinese original: [`论文要点与边界.md`](论文要点与边界.md).
> This page is an **index**: which paper section answers which question, and which script reproduces it.

---

## 1. What the paper claims (three sentences)

1. **The evaluator is itself a mapping that carries implementation choices**, `E: (S, D) → R`.
   Change the implementation and `R` moves — in a definite direction and by a definite magnitude.
2. **Even when calibrated, pixel metrics have a detection limit known in closed form**:
   `δ(N) = Σ 2πr·2·min(s(r,N), w)`, `ΔIoU ≈ δ/(L·w)`,
   `N*(δ_thr, w) = max{N : ΔIoU(N;w) ≥ δ_thr}`.
3. **Acceptance should be recast as "object-level indicators + five-step calibration"**, not a single page-level similarity.

---

## 2. Derivation chain (paper → repository)

| Quantity | Expression / value | Paper | Repository |
|---|---|---|---|
| evaluator mapping | `E:(S,D)→R` | §3.1 | `docs/five-step-protocol-en.md` §0 |
| sagitta (max radial deviation of an inscribed N-gon) | `s(r,N) = r(1−cos(π/N)) ≈ rπ²/(2N²)` | §3.7 | `scripts/gen_sagitta.py` |
| page-level symmetric difference | `δ(N) = Σ 2πr·2·min(s,w)` | §3.7 Eq. (2) | `scripts/e3d_measure.py` |
| page-level ΔIoU | `ΔIoU(N) ≈ δ(N)/(L·w)` | §3.7 Eq. (3) | `scripts/e3d_measure.py` |
| critical edge count | `N* = max{N : ΔIoU ≥ δ_thr}` | §3.9 | `scripts/gen_nstar_analytic.py` |
| calibration coefficient κ | closed form in the unclamped band = 2/3 = 0.667; median over 100 000 = **0.844** | §5.20 / Table 28 | `scripts/e55.py`, `mass100k_render.py` |
| three circle conventions | 32 / 43 / 37 circles | §5.1.2 | Table 9 and `docs/reproduce-en.md` |
| five-step protocol | S1–S5 criteria | §§3.11–3.18 / Table 7 | `scripts/s5_calibrate.py` + `docs/five-step-protocol-en.md` |

**Empirical anchoring**: the measured-to-analytic ratio is **0.70–1.18** for drawing A (median 0.85) and
**0.68–0.88** for B/C/F; drawing K is excluded separately because it violates the model's premises
(its arcs had already been polygonised).

---

## 3. Boundaries (Section 5.12 — seven items, verbatim)

1. **Absolute page-level IoU is not reported** — not comparable across renderers; only ΔIoU is used;
2. **Completeness is uneven** — only one of seven deliverables reaches L4 (dimensions, title block, scale);
3. **No quantitative comparison with commercial software** — implementation details are private;
4. **Out of scope** — bitmap PDFs (only 16 paths left) and the oversized drawing (page width 5 m);
5. **The M of S4 can only be computed on the synthetic set** — real drawings have no object-level ground truth;
6. **The MTEXT hit rate is left blank** — sample points do not land on glyphs (a measurement-method issue);
7. **Ecological validity** — the controlled degradation is uniform polygonisation of the whole circle,
   whereas real degradation is local and non-uniform; **classifying and localising it is beyond this paper**.

Two further conditions must always be quoted together:

- **Every conclusion is conditional**: change the resolution, the stroke width or the threshold, and `N*` —
  and "can it be seen" — change with them;
- **Absolute ΔIoU depends on the rasterisation path**: an independent implementation differs by 2–6% on large
  degradations but by **56–83% (poly36)** and **116–140% (arc2line)** on small ones.

---

## 4. The two easiest misreadings

1. **"Pixel metrics cannot see arc2line" ≠ "pixel metrics are useless".**
   `drop` (whole-class deletion) shows a page-level IoU of 0.8210 and 23.9 dB — **any threshold alarms**.
   Pixel metrics are good at "a large block is missing", bad at "the shape is there, the object is gone".
2. **The placebo floor**: replacing circles with 360-gons (geometrically a no-op) reads
   **1.24% (ours) / 1.65% (PyMuPDF)**, above the **0.18–0.27%** of the real `arc2line` —
   so under the pixel convention that degradation is **indistinguishable from a zero change**.

---

## 5. Licence and citation

| Content | Licence | What you must do |
|---|---|---|
| Code `scripts/`, `tests/` | **Apache-2.0** | keep copyright and licence notices; state your changes; keep the `NOTICE` |
| Data/docs `data/`, `docs/`, `figures/` | **CC BY 4.0** | **credit the source and authors** (a licence term) |

```
WANG H, ZHAO Z C, ZHANG C L. Benchmark for Engineering-Drawing Vectorization Acceptance:
Evaluator Calibration and Detection Limit. Zenodo, 2026. DOI: 10.5281/zenodo.25172915
Dataset: 10.57760/sciencedb.01dtj | CSTR: 31253.11.sciencedb.01dtj
```

> **On citation**: entirely voluntary — you may use, modify and commercialise without citing.
> The DOI is given at the top of the README and every formula here is indexed to a paper section,
> simply as a door for whoever wants to dig deeper:
> *why we measure this way, and where the measurement stops working, is in the paper, not in the code.*
