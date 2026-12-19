# Understory Benchmark Methodology

**Version 0.1.12 (draft)** — this document is versioned alongside the code because, for a benchmark project, the method is the citable artifact. Reviewers must be able to point at a frozen version; results reports record the methodology version they were produced under.

## 1. Question

> Can NISAR L-band coherence detect documented forest degradation events — how early, at what minimum event size, and at what false-alarm rate?

## 2. Signal

Repeat-pass interferometric coherence change detection on NISAR L2 products, 12-day repeat cycle, consecutive-pass pairs only (longer temporal baselines decorrelate too heavily in forest to be usable in v0).

## 2b. Product provenance

Every emitted coherence product carries the metadata required to interpret it —
effective looks, per-pair baseline geometry, DEM identity, and a predicted
coherence band — under report/stack schema 2. Field-by-field rationale and the
two ingest gates are in [`PROVENANCE.md`](PROVENANCE.md). The normalized
residual `z = (gamma_pred - gamma_obs) / sigma_gamma` defined there is the
statistic the v1 physics-normalized detector is built on; the v0 detector below
remains the raw-coherence baseline it is compared against.

## 3. Detector under test (v0)

1. **Baseline**: per-pixel rolling robust mean/spread of coherence over the trailing ~8 pairs, computed strictly from prior observations (no leakage). A candidate is a pixel whose coherence falls more than `anomaly_sigma` (default 3.0) robust standard deviations below expectation. This is a loss-only test. At C-band the first real-data result found that clearing *raised* coherence relative to a control, with closed forest near the estimator floor ([results/public-coherence/README.md](../results/public-coherence/README.md)); whether L-band behaves the same is untested.
2. **Persistence filter**: candidate recurs in ≥ 2 consecutive pairs.
3. **Spatial clustering**: connected components ≥ 12 pixels.
4. **Geometry**: linearity/elongation score reported per event; threshold disabled by default in v0.
5. **Scene guard**: when more than `max_scene_fraction` (default 10%) of scored pixels goes anomalous in one pass, the pass is suppressed wholesale as environmental (rain, soil moisture, ionosphere) before persistence filtering — the diffuse-vs-bounded separation enforced without weather data. A genuine disturbance persisting into clean later passes still confirms there.

All thresholds are serialized in benchmark config files and copied into reports. Code defaults
exist only to make detector construction ergonomic; a publishable benchmark uses the frozen config.

## 3b. Detector under test (v1-physics)

`v1-physics` changes only the statistic; stages 2–5 (persistence, an optional
one-pixel gap bridge, clustering, geometry, scene guard) are the same code as
v0 (`filters.filter_and_extract`), so any difference between the two is the
statistic and nothing else.

1. **Pair factor**: each pair's expected coherence scale
   `f = γ_geo(B_perp) · γ_temporal(Δt; class τ)` from the provenance block
   (`understory_core.decorrelation.pair_decorrelation_factor`). The ceiling
   (`γ_SNR · γ_reg · γ_vol`, unknown per pixel) is deliberately *not* modeled:
   it is learned per pixel by the baseline in step 2. Pairs whose geometry is
   not computed from orbit ephemeris are refused, not defaulted. The critical
   baseline in `γ_geo` (`CRITICAL_BASELINE_M = 6000`) was derived from pixel
   posting rather than from range bandwidth and incidence geometry. It is a
   placeholder to recompute from NISAR's range bandwidth and geometry.
2. **Normalized baseline**: the v0 rolling robust baseline is computed on
   `γ_obs / f`, so a long-baseline or skipped-acquisition pair no longer looks
   like a drop. Its median is the pixel's ceiling estimate.
3. **Residual**: `z = (γ_pred − γ_obs) / σ_null` with
   `γ_pred = clip(ceiling · f, 0, 1)` and
   `σ_null = sqrt(σ_est²·(1 + π/(2n)) + σ_env²)`,
   `σ_est = (1 − γ_pred²)/sqrt(2 L_eff)`, `n` the number of valid history
   pairs. `L_eff` is the measured effective looks (provenance) and wins over any
   configured value. `σ_env` (default 0.03) is the floor for everything the
   estimator variance does not cover — residual soil-moisture and canopy-water
   change — and must be positive.
4. Candidates are `z > anomaly_sigma`, exactly as v0.

**Known limits.** The estimator is biased upward at low coherence (a fully
decorrelated cell reads about 0.886/√L, so ≈0.13–0.20 at L≈20–50), so `σ_est`
understates spread there and drops toward the floor are compressed. The model
assumes a clearing stays decorrelated; a real clear-cut can drop for one pair
and then return to coherent bare ground, which persistence ≥ 2 would miss.
Both are characterized in Stage 3 (`docs/BUILD_PLAN.md`), not assumed away.
The statistic scores only a loss; at C-band, real clearings raised coherence
instead (see §3), and the two-sided option `direction: both` is now in `v1-physics` 0.2.0.

The per-pixel model `γ = ceiling · γ_geo · exp(−Δt/τ)` has no long-lag floor
(γ∞) term: its ceiling is a zero-lag ceiling, and predicted coherence decays
toward zero at long lags. The global Sentinel-1 coherence data set used in
[results/public-coherence](../results/public-coherence/README.md) instead fits
`(1 − ρ∞)·exp(−t/τ) + ρ∞`, so its τ values are not directly comparable with
the τ priors here.

**Geometry-stress benchmark** (`benchmarks/synthetic-geometry`, CI gate
`make geometry-bench`): one missed acquisition (a 24-day pair) and two
consecutive ~1.5 km-baseline pairs in an otherwise quiet 16-pair stack, with
events planted on the stressed passes, plus a control stack with a clean
orbit. On synthetic data v0 loses three passes to its scene guard and scores
P = R = 0.33; v1 loses none and scores 1.0/1.0; both score 1.0/1.0 on the
control. Synthetic, therefore scaffolding: it shows the statistic does what
it says, not how it performs on NISAR.

## 3c. Re-fitting the priors from a stack

The tau and ceiling values behind §3b (the 11 `CLASS_PRIORS` in
`understory_core.decorrelation`, also `priors/v0-literature-priors.yaml`) are
uncited placeholder values pending citation or fitting. `understory-priors
fit` replaces them with values measured on a stack and writes a versioned
prior set (`priors/`) that a v1-physics config names with `priors:`. Every
v1 report records the prior set's version and the environmental term it used.

- **De-biasing.** Sample coherence over L looks reads high: a fully
  decorrelated cell reads about 0.886/√L. Each class's per-pair median is
  mapped back to true coherence by inverting the estimator's exact expected
  value (Touzi et al. 1999), then divided by the pair's geometric factor.
- **Fit.** Per class, log(level) against temporal baseline by weighted least
  squares gives tau and the ceiling. This needs pairs of at least two
  temporal baselines. With 12-day pairs only, tau and the ceiling are not
  separable: the prior tau is kept and the ceiling fitted, and if the prior
  tau would need a ceiling above 1, tau is raised to the smallest value
  consistent with the data. A class with half or more of its pixels at the
  estimator floor on the shortest pairs (gate 4's failure line) keeps the
  prior tau too: a slope through medians at the floor measures noise, and on
  the public C-band data it gave forest decay times of 534 and 5,000 days.
  The fit record says which happened.
- **Environmental term.** Per pixel, the variance over the shortest pairs
  minus the estimator's exact variance at that pixel's level; the class value
  is the square root of the mean excess, with the top 5% of pixels dropped.
- **Gate 4.** The fraction of forest pixels indistinguishable from fully
  decorrelated ground (below the 95th percentile of the zero-coherence
  estimator, closed form since |γ̂|² ~ Beta(1, L−1)) on the shortest pairs:
  PASS at 25% or less, FAIL at 50% or more, MARGINAL between. These
  thresholds are fixed here before any real stack is fitted.

**Synthetic gate** (`make priors-bench`): a forest with tau = 40 days (the
prior says 18) observed with 12- to 48-day pairs and three clearings that
start on long pairs. The fit must recover tau within 10%, and v1-physics must
find more clearings with the fitted priors than with the built-in ones. On
this synthetic scene it does: tau 39.4 days, and recall 1 of 3 clearings
(0.33) with the built-in priors against 2 of 3 (0.67) with the fitted ones.
Three synthetic events are too few to read as an effect size. The clearing
missed by both starts on a 48-day pair, where
forest and clearing both sit near the estimator floor, and two-pass
persistence then needs two more passes.

**For the first real stack.** Standard NISAR GUNW pairs are mostly 12-day
nearest neighbours, so tau is identifiable only where acquisitions were
missed or skip pairs exist. Processing a few 24- and 36-day pairs over the
first AOI is the cheapest way to measure tau rather than assume it.

## 4. Scoring

- **Event-level matching**: greedy one-to-one, detections in descending score order, matched to confirmed labels by centroid distance ≤ 500 m within a temporal window of ± 36 days around the label's date window. Spatial IoU is reported (`mean_match_iou`) but not required in v0.
- **Metrics**: event precision, recall, F1; median detection latency (first anomalous pair midpoint minus event window start; this counts from the first anomalous pair, not the later pair on which persistence confirms the detection, so with two-pass persistence an alert could be issued at least one 12-day cycle later than the reported latency suggests, and lead is measured from the same first pair); median lead over the optical alert record (GLAD/RADD/DETER dates for the same events, where available); minimum-detectable-size curve (recall binned by event area).
- **The lead baseline is the *earliest* alert from any operational system, not GLAD alone.** Global Forest Watch has fused GLAD-L, GLAD-S2, RADD and (since January 2026) DIST-ALERT into a single integrated product, and reports that the integration detects roughly 9 days earlier than any single contributing system (citation to verify). Scoring lead against one stream would therefore flatter Understory by about that margin, and a fifth alert stream that only beats the weakest of four is not worth contributing. Where a label carries alert dates from more than one system, the earliest is the comparator; where only one is available, the report says which, because a lead measured against GLAD-L alone is not the same claim as a lead measured against the integrated product.

  **The label schema cannot yet express this.** `optical_alert_date` is a single date with no system attribution (schema 0.1.0), so today a contributor can record *an* alert date but not *whose*, and the harness cannot tell a GLAD-L date from an integrated-alerts date. Until the schema carries the system — a 0.2.0 change, which also touches `apps/viewer/src/types.ts` — every lead figure must be read as "against whichever system the contributor happened to record". Closing this is a prerequisite for the lead kill criterion to mean what §5 says it means, and it should be closed before any real-data lead number is published.
- Only `confirmed` labels count as positives. Detections matching `rejected` labels are false positives — verified natural decorrelation is exactly what the detector must not fire on.
- Every run emits a machine-readable JSON report. Published tables are generated from reports, never hand-assembled.

## 4b. Reference products scored through the harness

Operational alert products publish validation on their own samples. To compare
like with like, Understory replays them as detectors (`reference-replay`) and
scores them on the same labels, tolerances and metrics as its own detectors.
The first is **OPERA DIST-ALERT-S1** (C-band backscatter change), the nearest
operational radar comparator.

- **Reader** (`understory_core.opera_dist`): one reader for the STATUS and
  DATE layers of DIST-ALERT-S1 and DIST-ALERT-HLS. The status table (codes
  1–8: first / provisional / confirmed / finished × low / high confidence; 255
  no data) is copied from the producer's source, and any value outside it
  raises. Dates are days since 2020-12-31.
- **Alerts → events**: pixels selected by an explicit policy (default: high
  confidence, at least provisional, finished included) are grouped into
  8-connected components and split where disturbance dates differ by more
  than 30 days; components under 0.5 ha are dropped. Only the newest granule
  per MGRS tile is read (the layers are cumulative), and the same alert
  published on two overlapping tiles is merged once.
- **Detection date** is the product's first-detection date, so latency and
  lead are the product's own.
- **Score** is an ordinal of stage × confidence, not a probability; the
  calibration table shows how far it is from one.

**OPERA DIST-ALERT-HLS as labels.** Confirmed HLS alerts import as `confirmed`
records (an institutional record under the label library's evidence standard,
like DETER); first and provisional alerts import as `candidate`. HLS is
optical, so these labels bound recall from below, and `optical_alert_date`
names DIST-ALERT-HLS as the comparator. Radar alerts are never used as labels
for radar detectors.

**Synthetic gate** (`make reference-bench`): a DIST-ALERT-S1 archive written in
the real file layout with known answers (two tiles overlapping one alert, an
older granule per tile, one missed event, one alert on a rejected natural
transient, one low-confidence alert) must score exactly TP 2, FP 1, FN 1.

## 4c. Injection characterization

`understory-inject` plants clearings of known size, shape, sub-pixel fill and
onset into any coherence stack, real or synthetic, and runs every registered
detector on the result. It answers two questions a label set cannot: how
small a clearing each detector reliably finds, and what a looser threshold
costs in false alarms.

- **Physics of an implant.** A cell holding a clearing of fill *f* is the
  backscatter-weighted mix of cleared and standing forest. The cleared part
  returns less power (ratio *r*, default 0.2, about −7 dB), so its weight is
  *w = f·r / (f·r + 1 − f)*. A half-filled cell is weighted 1/6, not 1/2.
  Two recovery models: **persistent** (the cleared part stays decorrelated
  at 0.05 after onset) and **drop-recover** (only the pair spanning the cut
  decorrelates; later pairs see coherent bare ground at 0.7). When the stack
  carries its effective looks, implanted values are re-estimated from
  simulated complex looks, so they carry the estimator's bias floor
  (about 0.886/√L) and its noise. Otherwise the deficit is applied as a shift.
- **Placement.** One implant per grid cell (default 20 px), away from every
  detection the untouched stack already raises and from invalid pixels.
  Onsets cycle across the pairs where every detector has full history. The
  same implants are shared by every detector and setting, so differences
  between them are paired.
- **Scoring.** A detection on the untouched stack is background and is never
  credited to an implant. Implants are matched with the harness tolerances.
  Reported per class: detection probability and median latency. Minimum
  detectable area is the smallest area from which every larger class reaches
  P ≥ 0.9. The threshold sweep reports implant recall beside background
  detections per 100 km² per pass, which is the false-alarm side of an ROC.
- **Caveat.** On real stacks this is still characterization bounded by the
  eval-mirror caveat: the implant model is the same one the detector assumes,
  so it measures sensitivity to that model, not the truth. Implants are
  coherence drops; at C-band, real clearings raised coherence (see §3).
  Latency here counts from the first anomalous pair, as in §4.

**Synthetic gate** (`make injection-bench`, 120 px quiet stack, 2,160
implant trials, about 30 s): what it shows at the reference settings
(3σ, two-pass persistence, 12-pixel cluster minimum). All of these are
synthetic results, scaffolding rather than evidence about real forests:

- v1-physics finds every full-fill persistent line from 2.6 ha and every
  full-fill persistent blob from 3.5 ha. The cluster minimum of 12 pixels at
  about 46 m (0.216 ha each) is 2.6 ha, and 3.5 ha is the smallest blob in
  the grid (4 × 4 px) above it. These are filter floors, not measured
  detection limits.
- A clean cut that decorrelates for one pair and then recovers is almost
  never found under two-pass persistence (recall 0 to 0.07). With one-pass
  persistence and a 6-pixel cluster minimum, v1-physics finds 87% of them at
  0.23 background detections per 100 km² per pass. v0 at the same setting
  loses whole passes to its scene guard and finds almost nothing.
- Partial-fill implants (50% and 25%) are not reliably found at any size in
  the grid. Backscatter weighting dilutes them more than the linear mixing in
  §5b's size sweep, so §5b's partial-fill floors are optimistic.
- The cluster minimum, not the sigma threshold, bounds small-clearing recall.

These are properties of the detectors' design, and the gate fails if they
change.

## 4d. Per-polygon evidence

`understory-evidence` extracts, for any polygons (labels, detections, plots
handed over by a partner), the record behind a claim about them: per pair,
coherence inside the polygon (median, IQR), the median of a ring of forest
around it (default 3 px wide, 1 px out, other polygons excluded), their
contrast, the v1-physics prediction and residual, the share of inside pixels
above the detection threshold, and the pair's temporal and perpendicular
baseline and granule. An onset is reported where at least half the inside
pixels exceed the threshold for two consecutive pairs: the detection rule
applied to the polygon as a whole. JSON for review, long-format CSV for
figures; the polygon file's SHA-256, the prior set and the noise term are
recorded. Evidence describes; it never says a clearing happened.

What it already shows on the synthetic geometry-stress scene (scaffolding, not evidence about real forests): on the 24-day pair a
clearing starts on, the clearing's contrast with its ring is 0.20 while its
median z is 1.8. On a long pair the temporal prediction is uncertain enough to
hide a drop that the spatial comparison shows plainly. A ring-referenced
statistic for long pairs is the next detector change worth testing. A
labelled road drawn as a bounding box shows 7% anomalous pixels: evidence is
only as sharp as the polygon it is given.

## 5. Success and kill criteria (stated before building)

- Precision ≥ 70% against external ground truth at operationally useful recall.
- Events ≤ 2 ha detectable.
- Median detection lead over optical alerts in cloudy-season tropics ≥ 21 days, measured against the earliest available operational alert (see §4) rather than any single system. Lead over optical is hard to show in open canopy, where optical alerts are fast; the paper's primary AOI (dry pine-oak, `benchmarks/sierra-madre-t99`) is fairly open, so this criterion may not be testable there.

These thresholds live in code (`understory_detect.kill_criteria`), are evaluated on every benchmark run, and the go/no-go verdict is embedded in every report — PASS, FAIL, or INSUFFICIENT_DATA per criterion on real data. A synthetic benchmark gives no verdict: each criterion reports SYNTHETIC, with the status the same numbers would have given kept beside it as `scaffold_status`. If the numbers land short on real data, the failure analysis is published anyway.

## 5b. Confidence calibration

Every report includes a calibration table: detections binned by score, with the confirmed-match rate per bin and the expected calibration error. Calibration has not yet been measured on real data. The standard the detector is held to: of detections emitted at ~0.8 score, ~80% should confirm. An overconfident score costs a partner a wasted field trip and is treated as a defect of the same severity as a missed detection.

Known v0 synthetic bounds (`scripts/size_sweep.py`, now swept by width and sub-pixel fill, not just area; synthetic scaffolding, not evidence about real forests): with default thresholds (12-pixel cluster minimum, 3σ anomaly), the floor is ~3.7 ha for fully-filling features regardless of width. That is the cluster minimum of 12 pixels at ~55 m (0.305 ha each), a filter floor, not a measured detection limit. At 50% fill the floors are ~4.9 ha (2 px wide) and ~7.3 ha (1 px wide); and at 25% fill **nothing is detected at any size**, because the diluted coherence drop (0.70 → ~0.58) sits inside the 3σ envelope. A 25% fill in a ~55 m cell is a feature about 14 m wide; a 5 m skid trail fills only about 9% of the cell width, so it is diluted further still. Sub-pixel dilution, not cluster support, is the binding constraint for narrow linear features; the minimum-detectable-size claim must therefore be qualified by feature width. The real benchmark explicitly selects the delivered 20 m GUNW coherence grid; silently selecting the 80 m grid would make the 2 ha criterion physically incompatible with the default cluster threshold. For a linear feature the fill fraction is its width divided by the cell size, so it scales linearly with width: a 5 m trail fills about 9% of a 55 m cell and 25% of a 20 m cell. That is the strongest single argument for the 20 m grid, though even 25% fill was not detected on the synthetic sweep.

## 6. Known caveats

- **Pre-calibration artifacts**: NISAR products before the calibrated July 2026 stream carry documented radiometric banding. Re-validation on calibrated data is a mandatory gate before any number is treated as final.
- **Ionosphere**: L-band is more susceptible than shorter wavelengths; split-spectrum correction is a v1 item.
- **Terrain**: steep-slope geometric distortion is masked, not modeled, in v0 (`understory_core.masks.terrain_mask`).
- **Forest constraint**: candidates outside forest land cover are suppressed when a WorldCover (or compatible) mask is joined onto the stack (`valid` variable; see `scripts/apply_masks.py`).
- **Latency floor**: the 12-day revisit is a hard floor on detection latency; the project never promises faster than the physics allows.

## Changelog

- **0.1.12** (2026-12): the scene guard divides each pass's anomalous
  pixels by the pixels that pass actually scored, not by every pixel in the
  area, so a weather pass over part of the area is not diluted; a pass that
  scored under half the valid area (`guard_min_scored_share`) keeps the
  whole-area denominator, so one clearing at a swath edge is not read as
  weather. Masked pixels that gap bridging joins into an event keep it
  connected but no longer count toward its area. A pair at or past the
  critical baseline is left out of the series and reported
  (`skipped_passes`), and persistence and evidence onset step over it,
  rather than the whole stack stopping. Per-plot evidence counts anomalies
  in the detector's own direction, reports a plot off the stack as outside
  it rather than reading the nearest edge pixel, and keeps an id of 0. The
  synthetic benchmarks give the same results as under 0.1.11.
- **0.1.11** (2026-12): scoring medians (detection latency, lead over
  optical) average the two middle values for an even count; until now the
  upper one was taken. A benchmark scores only the labels its area and dates
  could contain: a label counts when it lies within the matching distance
  (500 m) of the area and its date window, widened by the matching window,
  overlaps the benchmark's dates. The report records how many labels were
  left out and the median lead's sample size. Kill criteria (§5) wording:
  precision shows recall but does not gate on it, since no recall figure was
  stated; a real run with confirmed events and no detections fails
  precision; one find passes the size criterion.

- **0.1.10** (2026-12): the prior fit (§3c) keeps the prior decay time for
  a class with half or more of its pixels at the estimator floor on the
  shortest pairs, gate 4's failure line, since a slope through medians there
  measures noise.

- **0.1.9** (2026-12): per-polygon evidence (§4d). Reports now carry this
  version; 0.1.5 to 0.1.8 were documented without the code constant moving,
  so reports produced under them say 0.1.4.

- **0.1.8** (2026-12): priors re-fit from a stack (§3c): de-biased per-class
  decay fit, environmental term, gate-4 verdict as code, versioned prior sets
  recorded in every v1 report; synthetic gate.

- **0.1.7** (2026-12): injection characterization (§4c): implanted clearings
  with backscatter-weighted sub-pixel fill and two recovery models, minimum
  detectable area and a threshold sweep with background false alarms; CI gate.

- **0.1.6** (2026-12): reference products scored through the harness
  (§4b): OPERA DIST-ALERT-S1 replayed as a detector, DIST-ALERT-HLS imported
  as labels, with a known-answer synthetic gate.

- **0.1.5** (2026-12): second detector `v1-physics` (§3b) registered
  through the same harness; per-pass diagnostics (passes lost to the scene
  guard) added to every report; geometry-stress synthetic benchmark and
  `understory-compare` side-by-side table; optional `bridge_pixels` gap
  closing before clustering (default 0, i.e. v0 behaviour unchanged).

- **0.1.4** (2026-08): every coherence product carries the metadata needed to
  interpret it — report schema 2 and stack schema 2 add a provenance block
  (`docs/PROVENANCE.md`): effective looks measured empirically over a
  zero-coherence reference rather than assumed from window size, per-pair
  perpendicular baseline at near/mid/far computed from orbit ephemeris, the DEM
  identifier asserted identical across each pair, and a predicted-coherence
  band `gamma_pred` supporting the normalized residual
  `z = (gamma_pred - gamma_obs) / sigma_gamma` with
  `sigma_gamma = (1 - gamma^2)/sqrt(2 L_eff)`. Two ingest gates disqualify
  pairs with a recorded reason: DEM mismatch, and `|B_perp| > 1 km` — which on
  this mission's orbital tube is a pairing/parsing defect, not data.

- **0.1.3** (2026-08): report schema change — the never-enforced `tolerances.min_spatial_iou` field is removed from reports (spatial IoU is reported via `mean_match_iou`, not gated); document the scene-wide anomaly guard as detector stage 5; `max_scene_fraction` joins the serialized thresholds in every benchmark config; comparison-baseline plan (optical alert record + Sentinel-1 coherence) recorded in RESEARCH.md.

- **0.1.2** (2026-07): explicitly select the 20 m coherence grid; preserve raster CRS through detection and export alert geometry as EPSG:4326; serialize detector thresholds in benchmark configs and reports.
- **0.1.1** (2026-07): document forest/terrain mask join; reports include mean match IoU and a Markdown twin.
- **0.1.0** (2026-07): initial draft; matching tolerances and v0 detector defined ahead of first data contact — expect revision on contact.
