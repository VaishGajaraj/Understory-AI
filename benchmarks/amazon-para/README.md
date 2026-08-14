# amazon-para — the first scoreable real-data benchmark

The BR-163 corridor around Novo Progresso, Pará: a documented selective-logging
and illegal-mining frontier, chosen because ground truth here is **external**.
The project does not get to curate its own test set.

## Verified coverage (2026-08-05)

Nine provisional GUNW granules intersect the AOI, across four frames. One is a
three-pair unbroken chain:

| Track | Frame | Direction | 12-day pairs | Contiguous | Span |
|---|---|---|---|---|---|
| **103** | **174** | **ASCENDING** | **3** | **3** | 2026-06-21 .. 2026-07-27 |
| 2 | 174 | ASCENDING | 2 | 2 | 2026-06-26 .. 2026-07-20 |
| 111 | 92 | DESCENDING | 2 | 2 | 2026-06-21 .. 2026-07-15 |
| 10 | 92 | DESCENDING | 2 | 2 | 2026-06-26 .. 2026-07-20 |

All full-coverage (`_N_F_`) products. Track 103 frame 174 is the frozen series.

This AOI previously read as **zero granules**. The cause was the tier default,
not the archive: `search_gunw_pairs` defaulted to `beta`, and the BETA
collection genuinely holds nothing here, while `NISAR_L2_GUNW_PROVISIONAL_V1`
holds the nine above. Provisional production begins at acquisitions from
2026-06-17, so any search window opening earlier looks like absence and is
actually an epoch mismatch. Discovery now defaults to provisional and warns on
both halves of that trap.

Three contiguous pairs is one short of the default `min_history_pairs: 4`, so
the rolling baseline cannot score yet. The series grows ~2 pairs/month per
frame; expect the fourth pair around mid-August 2026.

## Labels

`packages/understory-labels/data/events/amazon-para-imazon.geojson` is
deliberately empty until records clear the review standard in
`packages/understory-labels/CONTRIBUTING.md`.

The machine-generated path to real labels is INPE DETER, which
`CONTRIBUTING.md` names as an acceptable external institutional record:

```bash
# 1. Fetch the DETER release covering the window from TerraBrasilis
#    (https://terrabrasilis.dpi.inpe.br/downloads/) as GeoJSON.
# 2. Convert, clip to the AOI, and restrict to the stack window:
uv run understory-labels-import-deter deter-amz-2026-07.geojson \
    --aoi benchmarks/amazon-para/aoi.yaml \
    --out data/derived/amazon-para-deter.geojson \
    --release "DETER-Amz 2026-07" \
    --start 2026-06-21 --end 2026-07-27
# 3. Gate it through the same validator a hand-written contribution faces:
uv run understory-labels-validate data/derived/amazon-para-deter.geojson
```

Then point `labels:` in `config.yaml` at the derived file.

**Read this before quoting any recall number from DETER labels.** DETER is
optical. It cannot see under closed canopy, which is the exact gap this project
exists to measure. So a DETER-labelled score answers one question and
structurally cannot answer the other:

- *Answerable*: does L-band coherence catch what optical caught, and how many
  days earlier? Every DETER polygon carries a detection date, so
  `optical_alert_date` is populated and the lead-over-optical metric is real.
- *Not answerable*: does coherence catch what optical missed? Those events are
  absent from the label set by construction. Recall against DETER is a lower
  bound, and precision is inflated, because a coherence detection over a real
  under-canopy disturbance DETER never saw scores as a false positive.

Closing that second gap needs field verification or IBAMA enforcement records —
evidence tiers 1 and 2 in `CONTRIBUTING.md`. DETER gets the benchmark to
scoreable; it does not get it to honest on the headline claim.

Derived labels also inherit DETER's CC-BY-SA 4.0, which is not this library's
CC-BY 4.0, so the importer refuses to write into `data/events/` and
`data/derived/` is gitignored. The recipe is committed; the derived data is
regenerated.

## Run it

```bash
uv run understory doctor --require-earthdata

uv run understory inventory benchmarks/amazon-para/aoi.yaml \
    --tier provisional --start 2026-06-17

uv run understory build-stack benchmarks/amazon-para/aoi.yaml \
    --out data/scratch/amazon-para.zarr \
    --tier provisional --track 103 --frame 174 --direction ASCENDING \
    --start 2026-06-17 --min-pairs 3

uv run understory-bench benchmarks/amazon-para/config.yaml -v
```

`build-stack` stacks the longest contiguous chain within the chosen frame and
says so on stderr when it drops gapped pairs. The rolling baseline is per-pixel
along time and assumes even spacing; stacking across a missed pass compares a
24-day observation against a 12-day model without telling anyone.

Provisional-tier caveat applies: calibrated, not fully validated. Final numbers
re-run on `NISAR_L2_GUNW_V1` when the Q4 2026 campaign fills it.
