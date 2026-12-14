# The five-step protocol — how to tell whether a renderer / evaluator is trustworthy

> Companion document to `scripts/s5_calibrate.py`. Mirrors Sections 3.11–3.18 and Tables 7 and 30 of the paper.
> Chinese original: [`五步协议.md`](五步协议.md).
>
> **In one sentence**: before acceptance begins, find something whose answer is known and measure your own
> ruler against it once. If it measures badly, fix the ruler — do not touch the algorithm.

---

## 0. Why this step is needed

Acceptance in engineering-drawing vectorization is, in substance, a mapping:

```
E: (S, D) → R
```

- `S` — the source image (raster rendered from the source PDF)
- `D` — the output under acceptance (raster rendered from the reconstructed DXF)
- `R` — the metric result (ΔIoU, gap ratio, object-level coverage …)

Writing `R(D) ≥ θ` silently assumes **E is fixed**. What we measured says the opposite:
**change the implementation and R moves — in a definite direction and by a definite magnitude** (Table 30).
Among four implementations the failure sites coincide at exactly one point (HATCH); everywhere else they differ.
So "switch to a mature library" does not secure reliability.

Such error has a second, nastier property: **it raises no alarm.** No exception, no warning —
it quietly drops a few thousand entities and hands you an inflated score.
The 707 SPLINE/ELLIPSE entities of industrial drawing A were never drawn, yet deleting them and
re-rendering leaves the ink at **143 870 → 143 870, a difference of 0.00%**.

---

## 1. What each step checks

| Step | Name | What it checks | Pass criterion | What breaks if skipped |
|---|---|---|---|---|
| **S1** | List the inventory | Which entity classes the file contains, and how many the renderer can draw | 100% of drawable classes, **or the missing ones explicitly declared** | An entire class vanishes silently (drawing A: 707 entities never entered the comparison) |
| **S2** | Assert the line width | How millimetres become pixels | The thinnest line **≥ 1 pixel**, and the three nominal widths **distinguishable** (otherwise report the clamped ratio) | Widths are flattened: at 6 px/mm, 0.13 mm and 0.25 mm are indistinguishable |
| **S3** | Flatten to the bottom | To what depth blocks (INSERT) are expanded | With INSERTs: expand until no nested block remains, **gain > 0 recorded**; without: record **N/A** | A whole title block is charged as missing ink |
| **S4** | Measure a known answer first | The evaluator itself | Ground-truth page **M ≥ 0.99 and P ≥ 0.99**, **and** the four degradation variants **M < 0.99** (negative controls) | Measuring real drawings with a broken ruler |
| **S5** | Report the sensitivity | The metric's dependence on parameters | Metric values at **at least three** parameter levels | Numbers without error bars; the conclusion is not reusable |

**S1–S3 ask "can it draw everything", S4 asks "does it draw correctly", S5 asks "is the conclusion stable".**

> ⚠️ **S2 has two readings; this repository uses only the first.** S2 here is a **separability** criterion
> (can the three levels be told apart), **not** a fidelity criterion. Under a fidelity convention
> (measured/nominal within 1 ± 0.2) all four implementations fail — effective/nominal widths are
> 2.56 / 1.34 / 1.34 (our old renderer), 1.28 / 0.67 / 0.33 (ezdxf+matplotlib), 1.28 / 1.33 / 1.00 (ezdxf+PyMuPDF).
> **Mixing the two conventions produces the false conclusion that "nobody can pass S2".**

---

## 2. How to run it

### 2.1 Calibrate your own renderer

```bash
# out of the box: use the bundled reference renderer (ezdxf + matplotlib)
python scripts/s5_calibrate.py \
    --renderer "python scripts/render_reference.py --dxf {dxf} --out {png} --ppm {ppm} --lw {lw}" \
    --ppm 6 --out out/calib.json

# or plug in your own renderer
python scripts/s5_calibrate.py \
    --renderer "python my_render.py {dxf} {png} --ppm {ppm} --lw {lw}" \
    --ppm 6
```

- `{dxf}` / `{png}` / `{ppm}` / `{lw}` are substituted with the fixture path, the output PNG path,
  the resolution and the stroke width;
- **the reference renderer is not the paper's `ours`**: `render_reference.py` wraps ezdxf's matplotlib backend,
  so it behaves like the `ezdxf+matplotlib` row of Table 30. The paper's `ours` belongs to the authors'
  private pipeline and is not distributed (see `data-boundary-en.md`);
- live S2 measured here at 6 px/mm: the three levels read **0.167 / 0.500 / 0.500 mm → only 2 distinguishable → FAIL**,
  in the same direction as "matplotlib offers only 1–2 levels at 6 px/mm".

### 2.2 Single step

```bash
python scripts/s5_calibrate.py --recorded        # reproduce Table 30 (0 of 4 pass)
python scripts/s5_calibrate.py --derive          # derive S1/S2 from data/E0b3 (different convention; cross-check only)
```

---

## 3. What "failing" looks like (our own measurements)

### S1 — whole classes disappear (4/7)

The deliverable of industrial drawing A contains seven entity classes; the old renderer draws four.
**707 SPLINE/ELLIPSE entities were never drawn**, and:
- deleting them and re-rendering leaves the ink at **143 870 → 143 870 (−0.00%)**;
- both full-page renderings count **3 091 888 ink pixels**, a difference of 0.00%.

**Only S1 can catch this.** The pixel metrics never see it, because no pixel is ever produced.

### S2 — three width levels collapse into one

| px/mm | 0.13 mm | 0.25 mm | 0.50 mm | Theoretical ratio |
|---|---|---|---|---|
| 2 | 1.00 | 7.51 | 11.20 | 1 : 1.92 : 3.85 |
| **6** | 1.00 | **1.00** | 1.81 | 1 : 1.92 : 3.85 |
| 12 | 1.00 | 1.69 | 2.38 | 1 : 1.92 : 3.85 |

- At **6 px/mm, 0.25 mm and 0.13 mm are indistinguishable** (both 1.00);
- at 2 px/mm the rendering is *thicker*, not thinner — **the error direction flips with resolution**,
  which is why the main experiments fix the convention at **≥ 6 px/mm**;
- for 0.13 mm to occupy one pixel the resolution must be at least **7.7 px/mm**; **12 px/mm** is recommended.

### S3 — two different questions

- **Capability** (Table 30): given a three-level nested-block fixture, the old renderer leaves **zero ink**;
  the fixed version expands to the third level, **whole-page IoU = 1.0000**.
- **Applicability** (Table 8): the seven deliverables contain **zero INSERTs** (the frame was exploded during
  conversion), so the step is recorded as **N/A**.

"Does this batch need expansion" and "can it expand blocks at all" are two questions; both readings coexist.

### S4 — a perfect truth side does not make a useful metric

- Ground-truth self-check: 250/250 judged correctly, **M = P = 1.0000**;
- four degradation variants: M = 0.8000 (arc2line) / 0.6000 (poly_half) / 0.2000 (poly36) / 0.2000 (drop), precision 1.0000.

**S4 passing is two-sided**: truth side `M ≥ 0.99 and P ≥ 0.99`, **and** negative controls `M < 0.99`.
The truth side alone proves nothing — any deterministic renderer is isomorphic to itself.

### S5 — all four fluctuate

ΔIoU fluctuation from 3 → 6 → 12 px/mm: **48.8% / 49.2% / 75.8% / 41.4%**.
Declaring the resolution is not optional; reporting a single setting amounts to cherry-picking.

---

## 4. Why nothing passes

| Implementation | Steps failed | Failure mode |
|---|---|---|
| Renderer here (old) | S1, S2, S3, S4 | drops whole classes; constant width; no block expansion; blind to arc2line |
| Renderer here (fixed) | S2 (6 px/mm), S4 | two width levels at 6 px/mm; arc2line 0.18–0.20% |
| ezdxf + matplotlib | S2, S4 | one or two width levels; arc2line 0.27–0.52% |
| ezdxf + PyMuPDF | S4 | widths separable, but arc2line 0.27–0.32% |

The fixed version passes S1, S2, S3 and S5 at 12 px/mm, falling short on S4 only in `arc2line`.
Sweeping 6 → 12 → 24 → 36 px/mm:

```
0.182%  →  0.196%  →  0.251%  →  0.233%
```

**never reaching half the 0.5% threshold** — untestable in principle, not an implementation defect.

Changing the metric does not rescue it either:

| Metric | poly36 | arc2line |
|---|---|---|
| ΔIoU (area) | 3.19% | **0.182%** |
| Chamfer (distance, px) | 0.016 px | **0.001 px** |
| Boundary F1 (1.5 px tolerance) | 1.0000 | **1.0000** |

Distance-type metrics go blind earlier than area-type ones; **none of the three sees `arc2line`.**

The sharpest control: replacing every circle by a **360-gon** (sagitta 0.0004 mm — geometrically a no-op,
merely CIRCLE → LWPOLYLINE) makes the pixel convention read **1.24% (renderer here) / 1.65% (PyMuPDF)** —
**an order of magnitude above the 0.18–0.27% of the real degradation**.

> In other words, under the pixel convention `arc2line` is **indistinguishable from "changing nothing"**.
> That is much stronger than "below the threshold", and it is the direct basis for "object-level indicators are mandatory".

---

## 5. Boundaries and disclaimers

1. The protocol delivers **criteria**, not advice, and it is not a leaderboard — it states who omitted what, and by how much.
2. It **does not replace** your vectorization or fitting algorithm; it calibrates the **measuring instrument**.
3. Every threshold (0.99, 0.5%, 1.5 px, 2%, 0.05 mm …) is an **operational definition chosen here**;
   changing one requires re-running the sensitivity analysis (Section 5.20 of the paper, `docs/reproduce-en.md`).
4. The conclusions are **conditional**: change the resolution, the stroke width or the threshold, and N* — and
   "can it be seen" — change with them.
