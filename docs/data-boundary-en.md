# Data boundaries — what is shipped, what is not, and why

> Chinese original: [`数据边界.md`](数据边界.md).

## 1. Three classes of drawings, three treatments

| Class | Content | In repo | Note |
|---|---|---|---|
| ① Synthetic | core ground-truth set: 5 pages × (1 truth + 4 variants) = 25 DXFs; 4 `text_drop` supplements | ✅ **all provided** | `data/e1_pages/` |
| ② Public practice drawings | practice drawings F and G (public practice library) | ✅ provided | consistent with Table 9 |
| ③ Client drawings | industrial A–E, H–J (client drawings, anonymised) plus K–O (PDF-converted) — 13 in total | ❌ **no drawing content** | commercial licence; only `data/A_aggregates.json` (page-ink length, multiset of circle radii, number of lost entities) |

Also:
- **Extension sets** (300 medium-format pages, 40 large-format pages, ~86 MB) are not distributed;
  they are **rebuilt by scripts with fixed random seeds**: `scripts/e1_extend.py`, `scripts/strengthen_e26.py`.
  Rebuild consistency is verified in Section 5.17 of the paper (zero differing geometric fingerprints).
- **Bitmap PDFs and the oversized drawing** (5 m page width) are outside the scope of the method and chain.

## 2. Does withholding 13 drawings hinder reproduction?

**Not for anything derived from aggregates.** The ledger has 491 entries:

| State | Entries | Note |
|---|---|---|
| AUTO | 446 | **440** independently reproducible in a public environment (`verify_facts.py` → `PASS 440 | FAIL 0`), **6** need private drawings |
| MANUAL | 45 | 32 survey indicators + 10 `E3d.*.delta_measured` + 3 `E2.lw_*_ink`; list in Appendix A |
| Uncovered total | **51** | = 45 MANUAL + 6 (AUTO that need private drawings) |

Of these, **13** entries (`E3d.*` ×10 and `E2.lw_*` ×3) read client-drawing pixels directly and
**cannot be reproduced by public users**; the authors can provide verification material at the editors' request.
The other 38 MANUAL entries **can** be re-run with the shipped data — only the verdict requires looking at the image.

> In one sentence: **what can be given is given; what cannot be given is stated precisely** — which 13 entries, why, and how to verify them.

## 3. Hard constraints (author-side commitments)

1. No drawing image, drawing name or coordinate of a client drawing appears in this repository, its logs, docs or figures;
2. No client organisation name or client drawing number appears — such identifiers were replaced by the
   anonymous tokens `ANON_A` … `ANON_H`, `ANON_ORG`, `ANON_P1` … `ANON_P5` before publication;
3. The commit history contains none of the above (a full-tree scan was performed before release;
   see `release-checklist-en.md`);
4. Users **must not** attempt to reconstruct the original drawings from `A_aggregates.json`.

## 5. Contributing data

**You do not need to hand over the drawing.** Run locally:

```bash
python scripts/contribute_aggregates.py --dxf your.dxf --out agg.json
```

Send us the resulting JSON (aggregates only: entity counts, multiset of radii, `L_ideal`/`L_eval`).
Alternatively publish a dataset you own on Zenodo and give us the DOI; we only link it.
**Client drawings and classified material are not accepted through any channel** — we have no right to hold them.

## 4. Citation and acknowledgement

If you use this data, please reference:
- the preprint DOI `10.5281/zenodo.25172915` (concept DOI `10.5281/zenodo.25158355`);
- the dataset DOI `10.57760/sciencedb.01dtj` / CSTR `31253.11.sciencedb.01dtj`;
- and obey the original licence of practice drawings F and G if you reuse them.

Citing is **voluntary** — nothing in the licence conditions it.
