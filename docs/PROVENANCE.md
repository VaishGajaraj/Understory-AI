# Coherence product provenance

**Report schema 2 / stack schema 2.** This page explains where each coherence number comes from
and what is stored with it. Coherence is how alike two radar images of the same spot are, taken
days apart (written gamma or γ). A coherence number on its own
cannot be read. `gamma = 0.45` over pine-oak means something different on a 12-day pair than on a
48-day one. A 3-sigma drop (three times the expected noise) means one thing at 4 looks and another
at 60 (looks are the independent samples averaged into one value). (The perpendicular baseline,
the sideways distance between the two satellite positions, matters much less: with the current
placeholder critical baseline of 6 km, a 300 m and a 40 m baseline change expected coherence by
only about 4%.) So every coherence product the pipeline writes carries the information needed to
read it, inside the product itself, not in a lab notebook. Below is one entry per field: what it
is, how we get it, and what goes wrong without it.

One rule covers all of them: **an empty value (null) is a statement, and it comes with a reason.**
A field that was not measured is null *and* has a `*_reason` text saying why. It is never left
out, never zero, and never quietly filled with a likely-looking stand-in. A stand-in is exactly how
a wrong number comes to be trusted like a measured one.

## Where the fields live

| Artifact | Location |
|---|---|
| Coherence stack (Zarr) | group attributes; `stack_schema_version: "2"` |
| Benchmark report (JSON) | `run.stack.provenance`; `run.report_schema_version: "2"` |
| Viewer | `StackProvenance` in `apps/viewer/src/types.ts` |

## Radiometry

These fields describe how noisy each coherence value is.

### `looks_nominal`

The look count the processing software reports: looks along the flight path (azimuth) × looks
across it (range). Read by `understory_core.ingest.read_nominal_looks`, which searches upward from
the coherence layer because its place in the file differs between data quality levels. For the
record only: it is never used to divide by in a statistic.

**Why it exists:** to compare with `looks_effective`. The gap between the two is the oversampling
factor (how much neighbouring pixels repeat each other), and seeing that gap is how you know the
grid is oversampled at all.

### `looks_effective` — the one that statistics use

Measured from the data. Over a region where the two images share nothing (open water), measured
coherence still comes out above zero, by an amount that depends on the number of looks.
`CoherenceStack.with_effective_looks` works backwards from that bias to the look count. Over water
the true coherence is known in advance to be zero, which makes this a calculation from a known
fact rather than an assumption.

The exact relation for `L` looks is

```
E[|gamma_hat|] = (sqrt(pi)/2) * Gamma(L) / Gamma(L + 1/2)
```

For large `L` this becomes the familiar `0.886 / sqrt(L)`. That shortcut is too optimistic at
small `L`: it gives 3.74 looks when the truth is 4. So `understory_core.radiometry` solves the exact
formula numerically (by bisection, repeatedly halving the search range) and keeps `0.886` only to
document the shortcut.

**Why not the window size:** averaging a window of pixels on an oversampled grid averages
neighbours that are not independent. Counting them as independent overstates the information by
roughly 1.4× on typical GUNW grids. That makes `sigma_gamma` too small and inflates every z-score
built on it, turning ordinary speckle (random grain in radar images) into a detection. The
estimate deliberately ignores window size.
`test_radiometry.py::test_oversampling_is_visible_as_fewer_effective_looks` locks this in: it
duplicates samples and checks that the estimate does not move.

It refuses to answer, rather than guess, when the reference region has fewer than 1000 samples
(relative error grows as `1/sqrt(n)`), or when the measured average is outside `(0, 1)`.

### `sigma_gamma`

```
sigma_gamma = (1 - gamma^2) / sqrt(2 * L_eff)
```

The expected spread (noise) of a coherence measurement, from the Cramér–Rao formula, always
computed from `looks_effective`. If the look count is zero or negative, `coherence_sigma` stops
with an error instead of returning a huge z-score: the very failure this module exists to prevent.

## Predicted coherence (`gamma_pred`)

`understory_core.decorrelation` predicts how much coherence a pair should lose, using information
the product already carries:

```
gamma_pred = gamma_geometric * gamma_temporal * gamma_class
z          = (gamma_pred - gamma_obs) / sigma_gamma
```

Here z is how far measured coherence falls below the prediction, in units of expected noise.

- **Geometric** — `max(0, 1 - |B_perp| / B_critical)`. `B_critical` is the baseline at which
  coherence would fall to zero. At L-band (long radar waves) `B_critical` is kilometres. NISAR keeps its
  orbit inside a narrow tube, so this is a small correction, which is also why a kilometre-scale
  baseline signals a bug rather than a hard case to model. The code's value
  (`CRITICAL_BASELINE_M = 6000`) was worked out from pixel spacing, not from range bandwidth (the
  width of the radar's frequency band). It is a placeholder, to be recomputed from NISAR's range
  bandwidth and geometry.
- **Temporal** — `exp(-dt / tau)`, where dt is the time gap and tau is a time constant for each
  land-cover type. Forest loses coherence in weeks, bare ground in months.
- **Class ceiling** — scattering inside a tree canopy (volume scattering) never reaches the
  coherence of bare rock, however short the baseline. This is the ceiling at zero time gap. The
  model has no floor for long gaps (γ∞ term), unlike the `(1 − ρ∞)·exp(−t/τ) + ρ∞` fit of the
  global Sentinel-1 coherence data set
  ([results/public-coherence](../results/public-coherence/README.md)).

The prediction is reported as a **band** (`gamma_pred_low/high`), not a single value: predicting
coherence exactly would be a physics claim this project has not earned. Every record names its
`land_cover_class` and `priors_version`, because the v0 model values (priors) are uncited
placeholders, waiting for a citation or a fit, to be re-fit on the real benchmark. That fit is the
paper's contribution, and a report must say which priors produced its numbers.

`gamma_pred` is computed when a **report** is made, not stored on the stack. It is derived, and a
stack built last month must not quietly carry last month's physics.

**Why it exists:** it turns the detection score from a raw coherence level into a normalized gap
(residual). Each pixel is judged against what its own geometry and land cover predict, not against
one threshold for everywhere.

## Geometry

### `pair_geometry`: `b_perp_near_m`, `b_perp_mid_m`, `b_perp_far_m`

The perpendicular baseline at three ground points across the imaged strip (the swath): near,
middle and far. It is computed from the file's **own orbit state vectors** (its record of the
satellite's position and velocity). For each point we take the first and second satellite
positions at closest approach, remove the part along the line of sight, and take the sign from the
`(LOS × velocity)` direction.

**Why computed, not read:** a ready-made baseline field carries any pairing or file-reading bug
that produced it. Trusting it would stop the gate below from catching the very bug it exists to
catch. Satellite positions (ephemeris) plus a ground point give arithmetic we can check;
`test_geometry.py` checks it against an orbit defined by formula, whose perpendicular baseline is
known exactly.

**Why three:** the baseline changes across the strip, so a pair can be inside the orbit tube in
the middle and outside it at the far edge. The gate uses the worst corner.

Positions between recorded points are filled in with a smooth curve (cubic Hermite), not straight
lines. A straight line across a curved orbit sags by ~100 m over a 10 s gap between records, about
a hundred times larger than the quantity being measured.

### `dem_id` / `dem_ids`

The ID of the elevation model (DEM) each file was processed with. Where the product records it per
image, the first and second images **must match**. If they do not, the pair mixes two height
models, so it is thrown out with `dem-mismatch: ...` recorded in `disqualified_pairs`.

## Ingest gates

These checks run as data comes in. Both record a reason in `disqualified_pairs` and leave the pair
out of the stack. Neither is a setting to tune.

| Gate | Threshold | Meaning when it fires |
|---|---|---|
| `b_perp` | `|B_perp| > 1000 m` at any of near/mid/far | **A defect, not data.** NISAR flies a ~350 m orbital tube; a kilometre-scale baseline can only be a pairing or parsing bug. Every firing is worth investigating as a code or catalog problem. |
| `dem` | reference DEM ≠ secondary DEM | Processing mismatch: the pair does not use a single height model (DEM). |

The checks run twice. The first pass reads only files the download record (ingest manifest)
already confirms, so a question about metadata can never start a download. The second pass runs
after the build, when every file is on the machine: geometry that was missing can now be computed,
and a bug that was hidden at the start makes the build fail loudly instead of leaving a stack that
quietly holds a bad pair. The file is stored locally by then, so rerunning the build leaves it out.

**Missing metadata is not a defect.** A file with no readable orbit record is still stacked, with
`source: "unavailable"` recorded. Punishing missing metadata would throw away good coherence over
a gap in the paperwork.

## Synthetic products

Computer-made (synthetic) scenes fill in the same fields, and every answer says "there is no real
instrument here": looks are null with a reason naming the Gaussian (bell-curve) noise model,
`pair_geometry` entries are marked `no-ephemeris`, and `dem_ids` is empty. This stops anyone
reading a synthetic stack as if its coherence had a real error model. An automated test on the toy
benchmark checks the fields are present and honestly null (`scripts/assert_toy_report.py`).

## Tests

| Field | Tests |
|---|---|
| `looks_nominal` | `test_stack_provenance.py::test_stack_carries_schema_2_geometry_and_looks`, `::test_absent_look_metadata_is_recorded_as_unknown` |
| `looks_effective` | `test_radiometry.py` (round-trip at L=4/12/36, oversampling, exact-vs-asymptotic, thin sample, implausible mean), `test_stack_provenance.py::test_with_effective_looks_measures_and_persists`, `::test_thin_water_reference_refuses_rather_than_guessing`, `::test_effective_looks_is_null_with_a_reason_until_measured` |
| `sigma_gamma` | `test_radiometry.py::test_sigma_follows_the_cramer_rao_form`, `::test_sigma_rejects_nonpositive_looks` |
| `gamma_pred` | `test_decorrelation.py` (term-by-term, band bracketing and clamping, class ordering, unknown-class fallback) |
| `z` residual | `test_decorrelation.py::test_residual_z_is_the_normalized_deficit`, `::test_residual_z_sign_matches_the_baseline_deficit_convention` |
| `b_perp_*` | `test_geometry.py` (known cross-track offset, zero for repeat track, signed, near/mid/far) |
| `dem_id` | `test_geometry.py::test_identical_dem_across_the_pair_is_asserted_not_assumed`, `::test_dem_mismatch_disqualifies_the_pair_with_a_reason` |
| B_perp gate | `test_geometry.py::test_baseline_over_a_kilometre_is_a_defect_not_data`, `::test_gate_fires_exactly_at_the_threshold`, `::test_gate_uses_the_worst_corner_not_the_midpoint`, `test_stack_provenance.py::test_kilometre_baseline_excludes_the_pair_as_a_defect` |
| DEM gate | `test_stack_provenance.py::test_dem_mismatch_excludes_the_pair_and_records_the_reason` |
