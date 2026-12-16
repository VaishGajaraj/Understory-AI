# sierra-madre-t99 — the paper's primary benchmark

The research paper's AOI ([docs/RESEARCH.md](../../docs/RESEARCH.md)):
Golden Triangle pine-oak, Chihuahua/Durango — documented illegal logging in
a dry open-canopy forest chosen because its L-band coherence is expected
(not yet measured; that is gate 4) to be high and stable, which would give a
clean decorrelation budget to normalize against. In open canopy, optical
alerts are fast, so a detection lead over optical will be hard to show here.

**Coverage (live-verified 2026-08-02, no credentials needed to re-check):**

```bash
uv run understory inventory benchmarks/sierra-madre-t99/aoi.yaml --tier provisional
```

- track 99, frames 74–76 DESC — 3 consecutive 12-day pairs (Jun 21, Jul 3, Jul 15)
- track 48, frames 14–16 ASC — 3 pairs (independent geometry for the paper's robustness checks)
- no flagged calibration tracks in the AOI; ≥7 pairs expected ~October 2026

## De-risk gates before heavy work (RESEARCH.md table)

Gate 3 is the next credential-free action: overlay OPERA DIST-ALERT and
Hansen GFC v1.13 loss on this AOI for Jun–Aug 2026 and confirm real
disturbance events exist in-window. If the AOI is quiet, repick before
building anything.

**Gate 3 result (run 2026-12-14): open, with preliminary evidence that the AOI is not quiet.**

```bash
uv run --with pillow --with rasterio --with numpy --with pyyaml \
    python scripts/gate3_reference_check.py benchmarks/sierra-madre-t99/aoi.yaml \
    --start 2026-06-01 --end 2026-08-31 --out benchmarks/sierra-madre-t99/reports/gate3.json
```

- OPERA DIST-ALERT-HLS: 332 granules over 7 MGRS tiles in Jun–Aug 2026.
  Coloured (non-grey) flagged pixels in the public browse images rose from
  11,997 on Jun 1 to 52,341 on Aug 30, up in every tile (2–30x).
- Hansen GFC v1.13, box-wide, pixels with >=30% tree cover in 2000
  (1.08 Mha): loss 452 ha (2023), 1,799 ha (2024), 10,031 ha (2025).
  Loss includes fire; annual, so it shows recent activity, not in-window events.

Limits: the browse palette is undocumented, so counts are per colour, not per
status class, and the browse images are not georeferenced to the AOI polygon
(tiles overhang it). Gate 3 is formally closed only by the georeferenced
VEG-DIST-STATUS/VEG-DIST-DATE GeoTIFFs, which need an Earthdata login: the
same login the first real stack needs.

**Validated-tier coverage (understory inventory, 2026-12-14):** track 171
frames 75/76 DESC and track 149 frames 14/15 ASC each have 5 contiguous
12-day pairs (Oct 10/12 → Dec 9/11); tracks 99 and 48 have 4. Six are
needed; the next acquisition should complete the first six-pair series.

## Run (once Earthdata creds exist in ~/.netrc)

```bash
uv run understory build-stack benchmarks/sierra-madre-t99/aoi.yaml \
    --out data/scratch/sierra-madre-t99.zarr \
    --tier provisional --track 99 --frame 75 --direction DESCENDING \
    --min-pairs 3

uv run understory-bench benchmarks/sierra-madre-t99/config.yaml -v
```

Until the DIST-ALERT label join lands, the label collection is empty and
every kill criterion honestly reads `INSUFFICIENT_DATA` — the run still
yields gate 4 (pine-oak coherence vs the estimator noise floor, about 0.886/√L
for L looks) and the
per-land-cover statistics that form the paper's characterization spine.
