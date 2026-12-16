# Coherence product provenance

**Report schema 2 / stack schema 2.** A coherence number on its own is not
interpretable. `gamma = 0.45` over pine-oak means something different on a
12-day pair than on a 48-day one; a 3-sigma drop means one thing at 4 looks and
another at 60. (Perpendicular baseline matters much less: with the current
placeholder critical baseline of 6 km, a 300 m and a 40 m baseline change
expected coherence by only about 4%.) So every coherence product the pipeline emits carries the
metadata needed to read it, in the product itself rather than in a lab
notebook. This page is one entry per field: what it is, how it is obtained, and
what goes wrong without it.

The governing rule for all of them: **null is a claim, and it comes with a
reason.** A field that was not measured is null *and* carries a `*_reason`
string. It is never absent, never zero, and never quietly backfilled with a
plausible substitute — the substitution is exactly how a wrong number acquires
the authority of a measured one.

## Where the fields live

| Artifact | Location |
|---|---|
| Coherence stack (Zarr) | group attributes; `stack_schema_version: "2"` |
| Benchmark report (JSON) | `run.stack.provenance`; `run.report_schema_version: "2"` |
| Viewer | `StackProvenance` in `apps/viewer/src/types.ts` |

## Radiometry

### `looks_nominal`

Azimuth looks × range looks, as recorded by the processor
(`understory_core.ingest.read_nominal_looks`, walked up from the coherence
layer because the path differs across maturity tiers). Provenance only — it is
never used as the denominator of a statistic.

**Why it exists:** to be comparable against `looks_effective`. The gap between
the two is the oversampling factor, and seeing it is how you know the grid is
oversampled at all.

### `looks_effective` — the one that statistics use

Estimated empirically by inverting the zero-coherence bias of the sample
coherence magnitude over a fully decorrelated reference region (open water),
via `CoherenceStack.with_effective_looks`. Over water the true coherence is
known *a priori* to be zero, which is what makes this an inversion rather than
an assumption.

The exact relation for `L` looks is

```
E[|gamma_hat|] = (sqrt(pi)/2) * Gamma(L) / Gamma(L + 1/2)
```

whose large-`L` limit is the familiar `0.886 / sqrt(L)`. The limit is
optimistic at small `L` — it recovers 3.74 looks from a true 4 — so
`understory_core.radiometry` inverts the exact expression numerically by
bisection and keeps `0.886` only as documentation of the limit.

**Why not the window size:** a multilook window on an oversampled grid produces
correlated neighbours. Counting them as independent overstates the information
content by roughly 1.4× on typical GUNW grids, which understates
`sigma_gamma` and inflates every z-score built on it — turning ordinary speckle
into a detection. The estimator is deliberately blind to window dimensions;
`test_radiometry.py::test_oversampling_is_visible_as_fewer_effective_looks`
pins the behaviour by duplicating samples and asserting the estimate does not
move.

Refuses rather than guesses when the reference region is thinner than 1000
samples (relative error scales as `1/sqrt(n)`), or when the observed mean is
outside `(0, 1)`.

### `sigma_gamma`

```
sigma_gamma = (1 - gamma^2) / sqrt(2 * L_eff)
```

The Cramér–Rao spread of a coherence estimate, always computed from
`looks_effective`. `coherence_sigma` raises on a non-positive look count rather
than returning a huge z — the failure this module exists to prevent.

## Predicted coherence (`gamma_pred`)

`understory_core.decorrelation` predicts the decorrelation budget a pair is
expected to spend, from metadata the product already carries:

```
gamma_pred = gamma_geometric * gamma_temporal * gamma_class
z          = (gamma_pred - gamma_obs) / sigma_gamma
```

- **Geometric** — `max(0, 1 - |B_perp| / B_critical)`. At L-band `B_critical`
  is kilometres, so on NISAR's orbital tube this is a small correction; that is
  also why a kilometre-scale baseline is a defect signal rather than a hard
  modelling case. The code's value (`CRITICAL_BASELINE_M = 6000`) was derived
  from pixel posting rather than range bandwidth; it is a placeholder to
  recompute from NISAR's range bandwidth and geometry.
- **Temporal** — `exp(-dt / tau)` with a per-land-cover time constant. Forest
  decorrelates in weeks, bare ground in months.
- **Class ceiling** — volume scattering in canopy never reaches the coherence
  of bare rock, however short the baseline. This is a zero-lag ceiling: the
  model has no long-lag floor (γ∞) term, unlike the
  `(1 − ρ∞)·exp(−t/τ) + ρ∞` fit of the global Sentinel-1 coherence data set
  ([results/public-coherence](../results/public-coherence/README.md)).

Reported as a **band** (`gamma_pred_low/high`), not a point value: predicting
coherence exactly would be a physics claim this project has not earned. Every
record names its `land_cover_class` and `priors_version`, because the v0
coefficients are uncited placeholder values, pending citation or fitting, to
be re-fit against the real benchmark — that fit is the paper's contribution, and a report must say which
priors produced its numbers.

`gamma_pred` is computed at **report** time rather than stored on the stack: it
is derived, and a stack built last month must not silently carry last month's
physics.

**Why it exists:** it converts the detection statistic from a raw level into a
normalized residual, so a pixel is judged against what its own geometry and
land cover predict rather than against a global threshold.

## Geometry

### `pair_geometry`: `b_perp_near_m`, `b_perp_mid_m`, `b_perp_far_m`

Perpendicular baseline at three ground targets across the swath, computed from
the granule's **own orbit state vectors** — reference and secondary positions
at closest approach to each target, with the line-of-sight component removed
and a sign from the `(LOS × velocity)` normal.

**Why computed, not read:** a summary baseline field inherits whatever
pairing or parsing bug produced it, so trusting it makes the gate below
unable to fire on the very defect it exists to catch. Ephemeris plus a ground
target is checkable arithmetic, verified in `test_geometry.py` against an
analytic orbit whose perpendicular baseline is known exactly.

**Why three:** baseline varies across the swath, so a pair can sit inside the
tube at mid-range and outside it at far range. The gate uses the worst corner.

State vectors are interpolated with cubic Hermite rather than linearly: linear
interpolation of a curved orbit sags by ~100 m over a 10 s state-vector gap,
which is two orders of magnitude larger than the quantity being measured.

### `dem_id` / `dem_ids`

The DEM identifier each granule was processed against. Where the product
records it per acquisition, reference and secondary **must agree**; a mismatch
means the interferogram mixes two topographic models, and the pair is
disqualified with `dem-mismatch: ...` recorded in `disqualified_pairs`.

## Ingest gates

Both gates record a reason in `disqualified_pairs` and exclude the pair from
the stack. Neither is a tuning knob.

| Gate | Threshold | Meaning when it fires |
|---|---|---|
| `b_perp` | `|B_perp| > 1000 m` at any of near/mid/far | **A defect, not data.** NISAR flies a ~350 m orbital tube; a kilometre-scale baseline can only be a pairing or parsing bug. Every firing is worth investigating as a code or catalog problem. |
| `dem` | reference DEM ≠ secondary DEM | Processing inconsistency; the pair's topographic reference is not single-valued. |

Screening runs twice. The first pass reads only granules the ingest manifest
already vouches for, so a metadata question can never trigger a download. The
second pass runs after the build, when every granule is local: geometry that
was unavailable becomes computable, and a defect that was invisible up front
fails the build loudly rather than leaving a stack that silently contains a bad
pair. The granule is cached by then, so re-running the build excludes it.

**Absence of metadata is not a defect.** A granule with no readable ephemeris
is stacked with `source: "unavailable"` recorded — punishing missing metadata
would discard good coherence for a documentation gap.

## Synthetic products

Generated scenes answer the same questions, and for them every answer is
"there is no instrument here": looks null with a reason naming the Gaussian
noise model, `pair_geometry` entries marked `no-ephemeris`, empty `dem_ids`.
This is what stops a synthetic stack from being read as though its coherence
carried a real error model. The toy benchmark's CI assertion checks the fields
are present and honestly null (`scripts/assert_toy_report.py`).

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
