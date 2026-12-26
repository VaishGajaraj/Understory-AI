# Understory Benchmark Methodology

**Version 0.1.14 (draft)**. How Understory tests its forest-clearing detectors. A benchmark is a fixed, repeatable test, and its method is what others cite, so this file is versioned with the code. Reviewers can point at a frozen version, and every results report records the version that produced it.

A radar satellite sends microwaves down and records what bounces back, so it sees through cloud. NISAR is a NASA and Indian (ISRO) radar satellite that uses long L-band waves (about 24 cm), which reach further through tree leaves. It passes over the same spot every 12 days. "Coherence" is how alike two radar images of the same spot, taken days apart, are (0 = nothing alike, 1 = identical). A pixel is one square of the map.

## 1. Question

> Can NISAR's L-band coherence find recorded cases of forest damage? How early, how small, and with how many false alarms?

## 2. Signal

The signal is a change in coherence between repeat passes in NISAR's processed (L2) products, 12 days apart. Only back-to-back pairs are used: in forest, coherence over longer gaps falls too low to use in v0.

## 2b. Product provenance

Every coherence product carries the facts needed to read it (report/stack schema 2): the effective looks (how many independent samples
were averaged into each coherence value), how far apart the satellite was on the
two passes of each pair (baseline geometry), which elevation map (DEM) was used,
and a predicted coherence band. The reason for each field, and the two checks
that can reject a pair on intake, are in [`PROVENANCE.md`](PROVENANCE.md). The
score defined there, `z = (gamma_pred - gamma_obs) / sigma_gamma`, measures how
far observed coherence falls below the prediction. The v1 physics-based detector
uses it; the v0 detector below stays the plain-coherence baseline v1 is compared against.

## 3. Detector under test (v0)

1. **Baseline**: for each pixel, keep a running typical value and spread of coherence over roughly the last ~8 pairs, using only earlier images, in a way outliers do not skew. A pixel becomes a candidate when its coherence falls more than `anomaly_sigma` (default 3.0) standard deviations below what is expected. Only drops count. At C-band (the shorter waves of the European Sentinel-1 satellite), the first real-data result found that clearing *raised* coherence compared with nearby control areas, while closed forest sat near the lowest value the measurement can give ([results/public-coherence/README.md](../results/public-coherence/README.md)). Whether L-band behaves the same way is untested.
2. **Persistence filter**: a candidate must show up in ≥ 2 back-to-back pairs.
3. **Spatial clustering**: touching candidate pixels are grouped, and only groups of ≥ 12 pixels are kept.
4. **Geometry**: each event gets a score for how long and thin (line-like) it is. In v0 this is reported only; no cut-off is applied by default.
5. **Scene guard**: if more than `max_scene_fraction` (default 10%) of the scored pixels look unusual in one pass, the whole pass is thrown out as weather or environment (rain, soil moisture, the ionosphere, which is the charged upper atmosphere) before the persistence filter runs. This separates widespread change from local change without weather data. A thrown-out pass counts as a pass the satellite missed: it leaves the rolling baseline and the persistence count, so rain before or after a clearing does not hide it. If more than `max_weather_run_pairs` (default 2) passes in a row look unusual, that is a change of season, and those passes stay in the baseline so it can follow. A real disturbance that continues into later clean passes is still confirmed there.

All thresholds are written into benchmark config files and copied into reports. Defaults in the code
exist only to make detectors easy to set up; a publishable benchmark uses the frozen config.

## 3b. Detector under test (v1-physics)

`v1-physics` changes only the score. Stages 2–5 (persistence, an optional
bridge across one-pixel gaps, clustering, geometry, scene guard) run the same
code as v0 (`filters.filter_and_extract`), so any difference comes from the score alone.

1. **Pair factor**: for each pair, the expected scale of coherence,
   `f = γ_geo(B_perp) · γ_temporal(Δt; class τ)`, taken from the provenance block
   (`understory_core.decorrelation.pair_decorrelation_factor`). Coherence is
   expected to fall as the satellite's two positions get further apart and as
   the time gap grows; τ (tau) is how fast it fades with time for each land
   class. The ceiling, the highest coherence a pixel can reach
   (`γ_SNR · γ_reg · γ_vol`, unknown per pixel), is deliberately *not* modeled:
   the baseline in step 2 learns it for each pixel. Pairs whose geometry was not
   computed from the satellite's recorded orbit are refused, not given a
   default. The critical baseline in `γ_geo` (`CRITICAL_BASELINE_M = 6000`) was
   worked out from pixel spacing, not from range bandwidth and viewing angle. It
   is a placeholder, to be recomputed from NISAR's range bandwidth and geometry.
2. **Normalized baseline**: the v0 running baseline is computed on
   `γ_obs / f` (observed coherence divided by the pair factor). So a pair with a
   long baseline or a skipped image no longer looks like a drop. The median of
   this baseline is the estimate of the pixel's ceiling.
3. **Residual**: `z = (γ_pred − γ_obs) / σ_null` with
   `γ_pred = clip(ceiling · f, 0, 1)` and
   `σ_null = sqrt(σ_est²·(1 + π/(2n)) + σ_env²)`,
   `σ_est = (1 − γ_pred²)/sqrt(2 L_eff)`, and `n` the number of valid past
   pairs. `L_eff` is the measured effective looks (from provenance) and
   overrides any configured value. `σ_env` (default 0.03) is a floor that
   covers spread the measurement noise does not explain, such as leftover
   changes in soil moisture and in water in the canopy. It must be positive.
4. Candidates are `z > anomaly_sigma`, exactly as in v0.

**Known limits.** The coherence measurement reads too high when true coherence
is low (a cell with no coherence left reads about 0.886/√L, so ≈0.13–0.20 at
L≈20–50 looks). So `σ_est` understates the spread
there, and drops toward that floor are squeezed. The model also assumes a
clearing stays at low coherence. A real clear-cut can drop for one pair and
then return to high-coherence bare ground, which persistence ≥ 2 would miss.
Both limits are measured in Stage 3 (`docs/BUILD_PLAN.md`), not assumed away.
The score counts only a drop; at C-band, real clearings raised coherence
instead (see §3). A two-sided option, `direction: both`, is now in `v1-physics` 0.2.0.

The per-pixel model `γ = ceiling · γ_geo · exp(−Δt/τ)` has no long-gap floor
(γ∞) term, meaning no level that coherence settles at after a long time. Its
ceiling is the ceiling at zero time gap, and predicted coherence falls toward
zero for long gaps. The global Sentinel-1 coherence data set used in
[results/public-coherence](../results/public-coherence/README.md) instead fits
`(1 − ρ∞)·exp(−t/τ) + ρ∞`, so its τ values cannot be compared directly with
the starting τ values (priors) here.

**Geometry-stress benchmark** (`benchmarks/synthetic-geometry`, automatic
check `make geometry-bench` that runs on code changes): a computer-made stack of
16 quiet pairs with one missed image (giving a 24-day pair) and two
back-to-back pairs with ~1.5 km baselines. Events are planted on those
stressed passes. A control stack has a clean orbit. On this synthetic data v0
loses three passes to its scene guard and scores P = R = 0.33 (P is precision,
R is recall); v1 loses none and scores 1.0/1.0; both score 1.0/1.0 on the
control. Synthetic, so scaffolding: it shows the score does
what it claims, not how it performs on NISAR.

## 3c. Re-fitting the priors from a stack

The tau and ceiling values behind §3b (the 11 `CLASS_PRIORS` in
`understory_core.decorrelation`, also `priors/v0-literature-priors.yaml`) are
placeholders with no source yet, waiting to be cited or fitted. `understory-priors
fit` replaces them with values measured on a stack of real pairs and writes a
versioned prior set (`priors/`), which a v1-physics config names with `priors:`.
Every v1 report records the prior set's version and the environmental term it used.

- **Removing the bias.** Coherence measured from L looks reads high: a cell
  with no coherence left reads about 0.886/√L. Each class's median for each
  pair is mapped back to true coherence by inverting the exact expected value
  of the measurement (Touzi et al. 1999), then divided by the pair's geometry factor.
- **Fit.** For each class, a weighted straight-line fit of log(level) against
  time gap gives tau and the ceiling. This needs pairs with at least two
  different time gaps. With 12-day pairs only, tau and the ceiling cannot be
  told apart: the prior tau is kept and only the ceiling is fitted. If the
  prior tau would need a ceiling above 1, tau is raised to the smallest value
  that fits the data. A class with half or more of its pixels at the
  measurement floor on the shortest pairs (gate 4's fail line) also keeps the
  prior tau, because a slope drawn through medians at the floor measures noise.
  On the public C-band data such a slope gave forest decay times of 534 and
  5,000 days. The fit record says which case happened.
- **Environmental term.** For each pixel: the variance over the shortest pairs,
  minus the measurement's exact variance at that pixel's level. The class value
  is the square root of the average excess, after dropping the top 5% of pixels.
- **Gate 4.** The share of forest pixels on the shortest pairs that cannot be
  told apart from ground with no coherence at all (below the 95th percentile of
  the measurement at zero coherence, which has an exact formula since
  |γ̂|² ~ Beta(1, L−1)): PASS at 25% or less, FAIL at 50% or more, MARGINAL in
  between. These limits are fixed here before any real stack is fitted.

**Synthetic check** (`make priors-bench`): a made-up forest with tau = 40 days
(the prior says 18), seen through 12- to 48-day pairs, with three clearings
that start on long pairs. The fit must recover tau within 10%, and v1-physics
must find more clearings with the fitted priors than with the built-in ones. On
this synthetic scene it does: tau 39.4 days, and recall 1 of 3 clearings
(0.33) with the built-in priors against 2 of 3 (0.67) with the fitted ones.
Three synthetic events are too few to judge how large the effect is. The
clearing that both miss starts on a 48-day pair, where forest and clearing both
sit near the measurement floor, and two-pass persistence then needs two more passes.

**For the first real stack.** NISAR's standard ready-made pairs (GUNW) are
mostly 12 days apart, so tau can only be measured where images were missed or
pairs that skip an image exist. Processing a few 24- and 36-day pairs over the
first area of interest (AOI) is the cheapest way to measure tau rather than assume it.

## 4. Scoring

- **Matching events**: one-to-one, taking detections from highest score down. A detection matches a confirmed label (a recorded real clearing) if their centres are ≤ 500 m apart and it falls within ± 36 days of the label's date window. Spatial overlap (IoU: shared area divided by combined area) is reported (`mean_match_iou`) but not required in v0.
- **Metrics**: precision (share of detections that are real), recall (share of real events found), and F1 (one score combining the two); median detection delay (the midpoint of the first unusual pair minus the start of the event window). The delay counts from the first unusual pair, not the later pair where persistence confirms the detection. So with two-pass persistence, an alert could come at least one 12-day cycle later than the reported delay suggests, and lead is measured from the same first pair. Also: median lead over the optical alert record (GLAD/RADD/DETER dates for the same events, where available), and a minimum-detectable-size curve (recall grouped by event area).
- **Lead is measured against the *earliest* alert from any operational system, not GLAD alone.** Global Forest Watch has merged GLAD-L, GLAD-S2, RADD and (since January 2026) DIST-ALERT into one combined product, and reports that the combined product detects roughly 9 days earlier than any single system in it (citation to verify). Scoring lead against one system would make Understory look better by about that margin, and a fifth alert system that only beats the weakest of four is not worth adding. Where a label has alert dates from more than one system, the earliest is used. Where only one is available, the report names it, because lead over GLAD-L alone is a different claim from lead over the combined product.

  **The label format cannot record this yet.** `optical_alert_date` is a single date with no system named (schema 0.1.0). So today a contributor can record *an* alert date but not *whose*, and the test code cannot tell a GLAD-L date from a combined-product date. Until the format records the system (a 0.2.0 change, which also touches `apps/viewer/src/types.ts`), every lead figure must be read as "against whichever system the contributor happened to record". This must be fixed for the lead kill criterion to mean what §5 says, and it should be fixed before any real-data lead number is published.
- Only `confirmed` labels count as real events. Detections that match `rejected` labels are false alarms: confirmed natural loss of coherence is exactly what the detector must not fire on.
- Every run writes a machine-readable JSON report. Published tables are generated from reports, never put together by hand.

## 4b. Reference products scored through the harness

Existing alert products publish accuracy checks on their own samples. To compare
like with like, Understory replays them as if they were detectors (`reference-replay`)
and scores them on the same labels, tolerances and metrics as its own detectors.
The first is **OPERA DIST-ALERT-S1** (alerts from changes in C-band backscatter,
which is how much radar signal bounces back), the closest operational radar product.

- **Reader** (`understory_core.opera_dist`): one reader for the STATUS and
  DATE layers of DIST-ALERT-S1 and DIST-ALERT-HLS. The status table (codes
  1–8: first / provisional / confirmed / finished × low / high confidence; 255
  no data) is copied from the producer's source, and any value outside it
  raises an error. Dates are days since 2020-12-31.
- **Alerts → events**: pixels picked by a stated rule (default: high
  confidence, at least provisional, finished included) are grouped into
  8-connected groups (pixels touching at sides or corners) and split where
  disturbance dates differ by more than 30 days; groups under 0.5 ha are
  dropped. Only the newest data file (granule) for each MGRS map tile is read
  (the layers build up over time), and the same alert published on two
  overlapping tiles is counted once.
- **Detection date** is the product's own first-detection date, so delay and
  lead are the product's own.
- **Score** is a rank of stage × confidence, not a probability; the
  calibration table shows how far it is from one.

**OPERA DIST-ALERT-HLS as labels.** Confirmed HLS alerts are imported as `confirmed`
records (an official record under the label library's evidence standard,
like DETER); first and provisional alerts are imported as `candidate`. HLS is
optical (camera-based), so these labels bound recall from below, and `optical_alert_date`
names DIST-ALERT-HLS as the comparison. Radar alerts are never used as labels
for radar detectors.

**Synthetic check** (`make reference-bench`): a DIST-ALERT-S1 archive written in
the real file layout with known answers (two tiles overlapping one alert, an
older granule per tile, one missed event, one alert on a rejected natural
short-lived change, one low-confidence alert) must score exactly TP 2, FP 1, FN 1 (true hits,
false alarms, misses).

## 4c. Injection characterization

`understory-inject` plants fake clearings of known size, shape, partial-pixel
fill and start date into any coherence stack, real or synthetic, and runs every
registered detector on the result. It answers two questions a set of labels
cannot: how small a clearing each detector reliably finds, and how many extra
false alarms a looser threshold costs.

- **How a planted clearing is modeled.** A cell where a clearing fills share *f*
  is a mix of cleared and standing forest, weighted by backscatter. The cleared
  part returns less signal (ratio *r*, default 0.2, about −7 dB), so its weight
  is *w = f·r / (f·r + 1 − f)*. A half-filled cell is weighted 1/6, not 1/2.
  Two recovery models: **persistent** (the cleared part stays at low coherence,
  0.05, after the start) and **drop-recover** (only the pair spanning the cut
  loses coherence; later pairs see high-coherence bare ground at 0.7). When the
  stack records its effective looks, planted values are re-measured from
  simulated raw looks, so they carry the measurement's bias floor
  (about 0.886/√L) and its noise. Otherwise the drop is applied as a simple shift.
- **Placement.** One planted clearing per grid cell (default 20 px), away from
  every detection the untouched stack already makes and from invalid pixels.
  Start dates rotate across the pairs where every detector has a full history.
  Every detector and setting gets the same planted clearings, so differences
  between them are paired.
- **Scoring.** A detection on the untouched stack is background and is never
  credited to a planted clearing. Planted clearings are matched with the
  standard test tolerances. Reported for each class: detection probability and
  median delay. Minimum detectable area is the smallest area from which every
  larger class reaches P ≥ 0.9. The threshold sweep reports recall on planted
  clearings beside background detections per 100 km² per pass, which is the
  false-alarm side of an ROC curve (hits against false alarms).
- **Caveat.** On real stacks this is still a characterization, limited in the
  same way as any self-check: the planting model is the same model the detector
  assumes, so it measures sensitivity to that model, not the truth. Planted
  clearings are coherence drops; at C-band, real clearings raised coherence (see
  §3). Delay here counts from the first unusual pair, as in §4.

**Synthetic check** (`make injection-bench`, 120 px quiet stack, 2,160
planted trials, about 30 s): what it shows at the reference settings
(3σ, two-pass persistence, 12-pixel cluster minimum). All of these are
synthetic results, scaffolding rather than evidence about real forests:

- v1-physics finds every fully filled, persistent line from 2.6 ha and every
  fully filled, persistent blob from 3.5 ha. The 12-pixel cluster minimum at
  about 46 m pixels (0.216 ha each) is 2.6 ha, and 3.5 ha is the smallest blob
  in the grid (4 × 4 px) above it. These are floors set by the filter, not
  measured detection limits.
- A clean cut that loses coherence for one pair and then recovers is almost
  never found under two-pass persistence (recall 0 to 0.07). With one-pass
  persistence and a 6-pixel cluster minimum, v1-physics finds 87% of them at
  0.23 background detections per 100 km² per pass. v0 at the same setting
  loses whole passes to its scene guard and finds almost nothing.
- Partly filled clearings (50% and 25%) are not reliably found at any size in
  the grid. Backscatter weighting dilutes them more than the simple linear
  mixing in §5b's size sweep, so §5b's partial-fill floors are optimistic.
- The cluster minimum, not the sigma threshold, limits recall of small clearings.

These are properties of the detectors' design, and the check fails if they change.

## 4d. Per-polygon evidence

`understory-evidence` pulls out the record behind a claim about any outlined
areas (polygons: labels, detections, or plots a partner hands over). For each
pair it gives: coherence inside the polygon (median and IQR, the spread of the
middle half), the median of a ring of forest around it (default 3 px wide, 1 px
out, other polygons left out), the contrast between the two, the v1-physics
prediction and residual, the share of inside pixels above the detection
threshold, and the pair's time gap, perpendicular baseline and granule. A start
is reported where at least half the inside pixels pass the threshold for two
back-to-back pairs: the detection rule applied to the polygon as a whole.
Output is JSON for review and long-format CSV for figures. The polygon file's
SHA-256, the prior set and the noise term are recorded. Evidence
describes; it never says a clearing happened.

What it already shows on the synthetic geometry-stress scene (scaffolding, not evidence about real forests): on the 24-day pair where a
clearing starts, the clearing's contrast with its ring is 0.20, while its
median z is 1.8. On a long pair the time-based prediction is uncertain enough to
hide a drop that the side-by-side comparison shows plainly. A score that
compares against the ring on long pairs is the next detector change worth
testing. A labelled road drawn as a box shows 7% unusual pixels: evidence is
only as sharp as the polygon it is given.

## 5. Success and kill criteria (stated before building)

Kill criteria: missing them means the approach does not work.

- Precision ≥ 70% against outside ground truth, at a recall that is useful in practice.
- Events ≤ 2 ha can be detected.
- Median detection lead over optical alerts in the cloudy season in the tropics ≥ 21 days, measured against the earliest available operational alert (see §4), not any single system. Lead over optical is hard to show in open canopy, where optical alerts are fast. The paper's main AOI (dry pine-oak, `benchmarks/sierra-madre-t99`) is fairly open, so this criterion may not be testable there.

**How sure a verdict must be (from 0.1.14).** A test with a few labels can hit any number by luck: one matched alert is 100 % precision, and one early alert is a median lead of whatever that alert's lead was. So the precision and lead criteria now ask for a 95 % range, not just the number:

- **PASS** only when the whole 95 % range is on the passing side of the line (at or above 70 %, at or above 21 days).
- **FAIL** only when the whole range is on the failing side.
- **INSUFFICIENT_DATA** when the range crosses the line, because more labels could still go either way.

Precision uses the Wilson range for a share (Wilson 1927), which Brown, Cai and DasGupta (2001) recommend for small samples. The lead uses the range between two ranked values that brackets a median without assuming any shape for the lead times (Conover 1999, section 3.2); it needs at least 6 matched leads. Olofsson et al. (2014) ask land-change accuracy reports to give such ranges rather than bare percentages. As a rough guide, at 80 % precision about 85 alerts are needed before precision can pass.

Sources: Wilson, E. B. (1927), *J. Am. Stat. Assoc.* 22(158):209-212. Brown, L. D., Cai, T. T. & DasGupta, A. (2001), *Statistical Science* 16(2):101-133. Conover, W. J. (1999), *Practical Nonparametric Statistics*, 3rd ed., Wiley. Olofsson, P. et al. (2014), *Remote Sensing of Environment* 148:42-57.

The thresholds themselves (70 %, 2 ha, 21 days) are unchanged. The size criterion states no number, only "can be detected", so it cannot be held against a range: one find still passes it. A recall floor for events of 2 ha or less should be set before real data arrives. Two limits remain: alerts and clearings come in clusters, so they are not fully independent and the ranges are somewhat too narrow; and a run with no alerts at all against confirmed events still reads FAIL on precision, as before.

These thresholds live in code (`understory_detect.kill_criteria`), are checked on every benchmark run, and the go/no-go verdict is written into every report: PASS, FAIL, or INSUFFICIENT_DATA per criterion on real data. A synthetic benchmark gives no verdict: each criterion reports SYNTHETIC, with the status the same numbers would have given kept beside it as `scaffold_status`. If the numbers fall short on real data, the analysis of the failure is published anyway.

## 5b. Confidence calibration

Every report includes a calibration table: detections grouped by score, with the share in each group that matched a confirmed label, and the expected calibration error. Calibration has not yet been measured on real data. The standard the detector is held to: of detections given a score of ~0.8, ~80% should be confirmed. An overconfident score costs a partner a wasted field trip, and is treated as a defect as serious as a missed detection.

Known v0 synthetic limits (`scripts/size_sweep.py`, now swept by width and partial-pixel fill, not just area; synthetic scaffolding, not evidence about real forests): with default thresholds (12-pixel cluster minimum, 3σ), the floor is ~3.7 ha for features that fill their pixels, whatever their width. That is the 12-pixel cluster minimum at ~55 m pixels (0.305 ha each), a floor set by the filter, not a measured detection limit. At 50% fill the floors are ~4.9 ha (2 px wide) and ~7.3 ha (1 px wide). At 25% fill **nothing is detected at any size**, because the diluted coherence drop (0.70 → ~0.58) stays inside the normal 3σ spread. A 25% fill in a ~55 m cell is a feature about 14 m wide; a 5 m logging (skid) trail fills only about 9% of the cell width, so it is diluted even more. For narrow line-like features, dilution within a pixel, not the cluster size, is the real limit, so any claim about the smallest detectable size must say what feature width it applies to. The real benchmark deliberately uses the 20 m GUNW coherence grid that NISAR delivers. Quietly using the 80 m grid instead would make the 2 ha criterion physically impossible to meet with the default cluster threshold. For a line-like feature, the fill share is its width divided by the cell size, so it grows in step with width: a 5 m trail fills about 9% of a 55 m cell and 25% of a 20 m cell. That is the strongest single argument for the 20 m grid, though even 25% fill was not detected in the synthetic sweep.

## 6. Known caveats

- **Errors before calibration**: NISAR products before the calibrated July 2026 data stream have known brightness stripes (radiometric banding). Re-checking on calibrated data is required before any number is treated as final.
- **Ionosphere**: L-band is more affected by it than shorter wavelengths; split-spectrum correction is planned for v1.
- **Terrain**: distortion on steep slopes is masked out, not modeled, in v0 (`understory_core.masks.terrain_mask`).
- **Forest only**: candidates outside forest land cover are dropped when a WorldCover (or compatible) land-cover map is joined onto the stack (`valid` variable; see `scripts/apply_masks.py`).
- **Delay floor**: the 12-day revisit is a hard lower limit on detection delay; the project never promises anything faster than the physics allows.

## Changelog

- **0.1.14** (2026-12): precision and lead now need a 95 % range on one side
  of their line to read PASS or FAIL; otherwise INSUFFICIENT_DATA (section 5).
  Before, one lucky matched alert passed the 70 % precision test and one lucky
  lead passed the 21-day test. Reports now also list each lead and how many
  events fall in each size bin. The thresholds are unchanged. No result on
  real data exists yet, so no verdict changes.
- **0.1.13** (2026-12): a pass the scene guard throws out no longer stays in
  the rolling baseline or restarts the persistence count (stage 5). Before,
  rain on two passes ahead of a clearing hid most of it, and rain on
  alternate passes hid all of it. Three more fixes in the code that reads real
  NISAR files: the name of the map-resampling method is no longer read as a
  second elevation model (that would have rejected every real pair), an
  unfinished stack can no longer be opened and scored, and the choice between
  two copies of one pair reads the file name's fields by position. No result
  on real data exists yet, so none changes.
- **0.1.12** (2026-12): the scene guard now divides each pass's unusual
  pixels by the pixels that pass actually scored, not by every pixel in the
  area, so a weather pass over part of the area is not diluted. A pass that
  scored under half the valid area (`guard_min_scored_share`) keeps the
  whole-area count, so one clearing at the edge of the image is not read as
  weather. Masked pixels that gap bridging joins into an event keep it
  connected but no longer count toward its area. A pair at or past the
  critical baseline is left out of the series and reported
  (`skipped_passes`), and persistence and evidence start dates step over it,
  instead of the whole stack stopping. Per-plot evidence counts unusual values
  in the detector's own direction, reports a plot outside the stack as outside
  it instead of reading the nearest edge pixel, and keeps an id of 0. The
  synthetic benchmarks give the same results as under 0.1.11.
- **0.1.11** (2026-12): scoring medians (detection delay, lead over
  optical) average the two middle values when the count is even; before, the
  upper one was taken. A benchmark scores only the labels its area and dates
  could contain: a label counts when it lies within the matching distance
  (500 m) of the area and its date window, widened by the matching window,
  overlaps the benchmark's dates. The report records how many labels were
  left out and how many events the median lead is based on. Kill criteria (§5)
  wording: precision shows recall but does not depend on it, since no recall
  figure was set; a real run with confirmed events and no detections fails
  precision; one find passes the size criterion.

- **0.1.10** (2026-12): the prior fit (§3c) keeps the prior decay time for
  a class with half or more of its pixels at the measurement floor on the
  shortest pairs (gate 4's fail line), since a slope through medians there
  measures noise.

- **0.1.9** (2026-12): per-polygon evidence (§4d). Reports now carry this
  version number; 0.1.5 to 0.1.8 were written up without the version number
  in the code changing, so reports made under them say 0.1.4.

- **0.1.8** (2026-12): priors re-fitted from a stack (§3c): bias-corrected
  decay fit per class, environmental term, gate-4 verdict in code, versioned
  prior sets recorded in every v1 report; synthetic check.

- **0.1.7** (2026-12): injection characterization (§4c): planted clearings
  with partial-pixel fill weighted by backscatter and two recovery models,
  minimum detectable area, and a threshold sweep with background false alarms;
  automatic check.

- **0.1.6** (2026-12): reference products scored through the test harness
  (§4b): OPERA DIST-ALERT-S1 replayed as a detector, DIST-ALERT-HLS imported
  as labels, with a synthetic check that has known answers.

- **0.1.5** (2026-12): second detector, `v1-physics` (§3b), run through the
  same harness; per-pass details (passes lost to the scene guard) added to
  every report; geometry-stress synthetic benchmark and the
  `understory-compare` side-by-side table; optional `bridge_pixels` gap
  closing before clustering (default 0, so v0 behaviour is unchanged).

- **0.1.4** (2026-08): every coherence product carries the facts needed to
  read it: report schema 2 and stack schema 2 add a provenance block
  (`docs/PROVENANCE.md`): effective looks measured over an area with no
  coherence instead of assumed from window size; the perpendicular baseline
  at the near, middle and far edge of each pair, computed from the recorded
  orbit; a check that both images of a pair used the same elevation map (DEM);
  and a predicted-coherence band `gamma_pred` that supports the score
  `z = (gamma_pred - gamma_obs) / sigma_gamma` with
  `sigma_gamma = (1 - gamma^2)/sqrt(2 L_eff)`. Two intake checks reject
  pairs and record why: DEM mismatch, and `|B_perp| > 1 km`, which for this
  mission's tight orbit means a pairing or reading bug, not real data.

- **0.1.3** (2026-08): report format change: the never-used `tolerances.min_spatial_iou` field is removed from reports (spatial overlap is reported as `mean_match_iou`, not required); the scene-wide guard is written up as detector stage 5; `max_scene_fraction` joins the thresholds written into every benchmark config; the plan for comparison baselines (optical alert record + Sentinel-1 coherence) is recorded in RESEARCH.md.

- **0.1.2** (2026-07): explicitly use the 20 m coherence grid; keep the map's coordinate system through detection and export alert shapes as EPSG:4326; write detector thresholds into benchmark configs and reports.
- **0.1.1** (2026-07): document joining the forest and terrain masks; reports include mean match IoU and a Markdown copy.
- **0.1.0** (2026-07): first draft; matching tolerances and the v0 detector set before first contact with data. Expect changes once data arrives.
