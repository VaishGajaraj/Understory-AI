# NISAR archive status - first contact notes

**As of 2026-07-30.** What we found when we first searched the NISAR archive, and how it shaped
the code. This is not a live count: run `understory inventory` for that.

NISAR is a NASA and Indian (ISRO) radar satellite. Each of its "GUNW" files holds one pair of
radar images of the same place, placed on a map, with a coherence layer (how alike the two images
are). Files come at three quality levels: BETA (earliest), PROVISIONAL (calibrated, partly
checked) and validated V1.

## Provisional-stream update - 30 July 2026

- The `NISAR_L2_GUNW_PROVISIONAL_V1` collection (fully calibrated, partly validated) is
  searchable for images taken from 17 June 2026 on.
- Pará (`amazon-para`) returns 9 GUNW pairs. 2 are 12-day pairs (images 12 days apart), but in
  different frame groups (fixed sections of an orbit path). The longest usable series in one
  frame is still 1 pair.
- Eastern woodland returns 6 pairs (1 usable 12-day pair). Amazon mining returns 12 pairs
  (4 usable), again with only 1 pair per frame group.
- `NISAR_L2_GUNW_V1` (validated) is still empty over Pará. No benchmark study area yet has the
  6 pairs in a row needed to learn what is normal and then check that a change lasts.

The archive is no longer empty, so quick real-data tests on one pair are now possible. A
scientific verdict still needs more pairs over time.

## What the archive actually looks like

- **Each GUNW file is one pair.** The dates of both images are in the file's scene name. Our
  search code reads that pairing; it does not build it.
- **The three quality levels are separate collections in NASA's catalog (CMR):** BETA,
  PROVISIONAL and validated V1. Never mix them in one time series.
- **`asf_search` works when you search by `shortName=`.** A general dataset search can return
  side products instead of images.
- **Files come over HTTPS or straight from Amazon S3 cloud storage.** Reading S3 from inside the
  same cloud region is the production goal. Local download is the tested path.
- **Useful fields:** path/track (orbit path), frame, flight direction, both image times, download
  URLs, scene name, file size, and an MD5 checksum when the catalog publishes one.

## Product-quality false-alarm sources

These data flaws can look like forest change:

- BETA files can have stripes of wrong signal strength. This matters most where the radar return
  is even over a wide area, such as tropical forest.
- Radio interference (RFI) can make streaks of low coherence that look like roads or other
  straight-line clearing.
- Leftover effects of the ionosphere (the charged upper atmosphere) can also lower coherence in
  patches, especially at L-band (long radar waves).
- Processing changes between quality levels can look like changes on the ground.

These are detector inputs and quality flags, not footnotes. Stack-building code refuses to mix
quality levels, and final benchmark results must be rerun on validated files.

## Earlier BETA probe

- Amazon coverage was sparse, mostly one pair per frame.
- Track 99, frames 76/77 over northwest Mexico had six 12-day BETA pairs in a row. It is still
  useful for testing the software, but it has no forest answer key, so it cannot answer the
  benchmark question.

## Implications for sequencing

1. Use one PROVISIONAL pair for the first real test of download, extraction and resuming a run.
2. Keep checking the archive (no login needed) until one target frame has at least six pairs in a
   row.
3. Fix the exact product version before any trial benchmark.
4. Treat anything learned from BETA files as evidence about the software only.
5. Re-check every published result on validated V1 files.

## Update — 2026-07-31

The PROVISIONAL (calibrated) level arrived: `NISAR_L2_GUNW_PROVISIONAL_V1`
went from empty to **24,134 files worldwide, 585 over the Amazon basin**,
for images taken 2026-06-17 → 2026-07-15. Validated V1 is still empty;
BETA is not changing (~10,220).

- **First Amazon forest series we can stack**: track 89 frames 174–176
  ascending (satellite moving north), each with 3 12-day pairs in a row
  (2026-06-20 → 07-26), over closed-canopy forest in western Amazonas. The
  `benchmarks/amazonas-first-light` run uses frame 175. (An earlier count said
  6: it counted coverage versions of the same pair, not separate pairs.)
- This probe forced two code fixes. Cutting the time gap to whole days made
  half of the archive's real 12-day pairs read as 11 days (fixed: rounded from
  seconds). The same pair ships as a full-coverage and a partial-coverage file
  (fixed: duplicates matched by date, full coverage kept).
- **The Pará benchmark area has its first coverage**: 2 provisional 12-day
  pairs (tracks 103 and 111, one each). Not enough to stack yet. At the
  mission's normal repeat rate, the 8-pair window for learning what is normal
  fills around October 2026. `understory-watch
  benchmarks/amazon-para/aoi.yaml --tier provisional --fail-on-new` is the
  trigger.
