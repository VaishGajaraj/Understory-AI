# Build plan — December 2026

**Written 2026-12-15.** What to build next, why, and in what order. This
plan sits under [RESEARCH.md](RESEARCH.md) (the paper is still the goal) and
turns its "build next" list into stages that can each land as one reviewed
pull request with tests. Everything here is buildable without Earthdata
credentials; every stage that needs real data ships a fetch script the
maintainer runs locally and a synthetic path that CI runs.

## Where the field is (December 2026)

Findings that changed the plan, with sources:

1. **The compliance clock is real now.** The EU Deforestation Regulation
   applies to large and medium operators from 30 December 2026 and to micro
   and small non-timber operators from 30 June 2027; the Commission's May 2026
   simplification package says there is no third postponement
   ([Hogan Lovells summary](https://www.hlc.com/en/publications/eu-deforestation-regulation-commission-publishes-simplification-package-ahead-of-december-2026)
   (citation to verify: Hogan Lovells normally publishes at hoganlovells.com, not hlc.com),
   [Council, Dec 2025](https://www.consilium.europa.eu/en/press/press-releases/2025/12/18/deforestation-council-signs-off-targeted-revision-to-simplify-and-postpone-the-regulation/)).
   Operators need plot-level evidence that land was not deforested after
   31 Dec 2020. Persistent cloud in the tropics is the cited weak spot of
   optical evidence, and **radar's cited weaknesses are false positives and
   interpretability**
   ([FoodNavigator, Mar 2026](https://www.foodnavigator.com/Article/2026/03/26/eudr-technology-for-seeing-through-cloud-cover)).
   The open reference tool is FAO/WRI's Whisp
   ([WRI](https://www.wri.org/update/supporting-eudr-compliance-whisp)).
   Understory does not become a compliance product (see GOVERNANCE.md and the
   "no application layer without a named user" rule), but the two failure
   modes buyers name, false alarms and opaque confidence, are what a
   physics-normalized statistic with a calibration table is designed to
   address. Whether it does is untested on real data, and calibration has not
   been measured. That is the story the paper can test for an applied
   audience.

2. **A free radar disturbance product now exists.** OPERA DIST-ALERT-S1
   (Sentinel-1 C-band *backscatter*, validated by UMD GLAD) entered
   production at ASF on 27 Oct 2026
   ([Earthdata notice](https://www.earthdata.nasa.gov/data/alerts-outages/opera-dist-alert-s1-data-released-earthdata-production-collection),
   [OPERA DIST suite](https://www.jpl.nasa.gov/go/opera/products/dist-product-suite/)).
   Two consequences. It is the natural C-band comparator for the paper
   (cheaper and more defensible than building our own Sentinel-1 coherence
   chain first), and it shares DIST-ALERT-HLS's file conventions, so one
   reader serves both the optical reference and the radar comparator.

3. **The closest prior art is C-band coherence, and it is honest about
   recall.** Ceccherini et al. (*Remote Sensing* 18(19):3338, Sep 2026;
   citation to verify) ran
   12-day Sentinel-1 VV coherence through CCDC over Estonia against
   airborne-lidar loss maps: precision about 77%, recall about 41%, and a third
   of patches at or under 1 ha detected
   ([MDPI](https://www.mdpi.com/2072-4292/18/19/3338)). Their limitations
   list is our methods section: raw coherence is moved by moisture, snow and
   *baseline effects*, and needs a forest mask to stay usable. A detector that
   normalizes the baseline and temporal budget per pair, and reports
   calibrated confidence, is meant to answer this; that is untested on real
   data. Note also that at C-band our own first real-data result found
   clearing *raises* coherence over closed forest
   ([results/public-coherence/README.md](../results/public-coherence/README.md)).

4. **NISAR ecosystems results are starting to appear** (AGU25 abstracts on
   ecosystems performance and timber disturbance). The scoop risk in
   RESEARCH.md is live; the physics-normalized statistic plus an open,
   re-runnable benchmark is the part that is hard to scoop.

## Gaps a part-time builder can actually fill

| Gap | Who has it today | What Understory adds |
|---|---|---|
| A detection statistic that does not false-alarm when pair geometry or temporal baseline changes | None found for L-band in a non-systematic search (the prior-art sweep in RESEARCH.md is still to do); the C-band work cited above uses raw coherence | `v1-physics` detector (Stage 1) |
| Apples-to-apples scoring of public alert products and new detectors on the same labels | Products publish their own validation, on their own samples | Reference-product adapters scored by our harness (Stage 2) |
| Minimum-detectable-size and ROC on *real* noise, not synthetic | Synthetic sweeps only (ours included) | Injection into real stacks (Stage 3) |
| Early-mission L-band coherence statistics by land cover | NISAR science team, unpublished | Characterization and prior-refit tool (Stage 4) |
| Per-plot coherence evidence with provenance | Commercial, closed | Per-polygon evidence extraction in core (Stage 5), application layer gated on a named user |

## Stages

Each stage is one branch and one PR, merged only with CI green.

### Stage 1 — `v1-physics` detector and a geometry-stress benchmark

- Synthetic scenes gain realistic radar statistics: coherence is
  *estimated* from simulated L-look complex samples (so it carries the real
  estimator bias and heteroscedastic noise), and every pair carries a
  perpendicular baseline and temporal baseline that scale true coherence
  through the same decorrelation model the detector uses.
- `v1-physics`: divide each observation by its pair's predicted
  geometric x temporal factor, estimate each pixel's coherence ceiling from
  its own prior history (same tiled rolling baseline as v0, so memory bounds
  and bit-identity tests carry over), predict this pair's coherence, and
  score the residual against the analytic estimator noise
  sigma = (1 - gamma^2) / sqrt(2 L_eff), widened for ceiling-estimate
  uncertainty and an environmental term. Downstream filters are shared with
  v0, so a comparison isolates the statistic.
- `benchmarks/synthetic-geometry`: a scene with a missed acquisition (one
  24-day pair) and a baseline excursion, with real events starting *on* the
  stressed pass. `understory-bench compare` runs several detectors on one
  stack and writes a head-to-head table.
- **Exit:** v1 recovers the events v0 loses or delays on the stressed pass,
  with no loss on the toy benchmark; all numbers machine-generated and
  marked synthetic. Meeting this exit shows the scaffolding works; it is not
  a finding about real forests.

### Stage 2 — OPERA DIST reference adapters (HLS and S1)

- One reader for DIST-ALERT GeoTIFF status layers (HLS and S1 share
  conventions), with the status-code table in one place.
- Two uses of the same reader: (a) AOI/window alerts become label records
  with `evidence_source: published-record` (optical reference), and (b) a
  `reference-replay` detector turns an alert product into `Detection`s so
  DIST-ALERT-S1 is scored by our harness on our labels, including detection
  lead.
- `scripts/fetch_opera_dist.py`: the Earthdata-authenticated download the
  maintainer runs locally; CI uses a generated fixture GeoTIFF.

### Stage 3 — Injection into real stacks

*Built: `understory-inject` (METHODOLOGY §4c). On the synthetic injection
scene (scaffolding, not evidence about real forests): two-pass persistence
misses clean cuts that recover after one pair, which argues for testing a
one-pass step-change mode in v1-physics; and under the implant model,
backscatter weighting makes partial-fill pixels far harder than linear mixing
suggests.*

- Implant known coherence drops (size, shape, depth, sub-pixel fill, onset)
  into any stack, real or synthetic, recording truth; run every registered
  detector; emit ROC and minimum-detectable-size curves.
- Reported as characterization bounded by the eval-mirror caveat: the
  implant model is the one the detector assumes, so injection measures
  sensitivity to that model, not the truth (METHODOLOGY §4c).

### Stage 4 — Coherence characterization and prior refit

*Built: `understory-priors fit` and versioned prior sets (METHODOLOGY §3c).
On the synthetic priors scene the fit recovers tau 39.4 days against a true
40, and v1-physics recall went from 1 of 3 clearings with the built-in priors
to 2 of 3 with the fitted ones. Three synthetic events are too few to read as
an effect size. Real stacks need pairs of more than one temporal baseline for
tau to be measured.*

- Per-land-cover coherence distributions per pair (median, IQR, fraction
  near the estimator floor), gate-4 verdict as code.
- Fit `tau` and ceiling per class from a real stack and write a versioned
  priors file the `v1-physics` detector can load (`priors_version` already
  travels in reports).

### Stage 5 — Per-polygon evidence extraction (core)

*Built: `understory-evidence` (METHODOLOGY §4d), in the detect package
because it reports the v1-physics residual. On the synthetic
geometry-stress scene, on a long pair the ring contrast shows a clearing that
the residual does not (one clearing; scaffolding, not evidence).*

- Given polygons (labels, or any GeoJSON), extract the per-pair coherence,
  predicted band and residual time series with provenance. Serves the paper
  figures and the label review standard first.
- An EUDR-facing "plot dossier" is **not** built until a named user asks for
  it (README principle). This stage is the reusable half.

### Stage 6 — Paper packaging

- Figure scripts driven by reports only; benchmark packaging with Croissant
  metadata (NeurIPS D&B readiness); EarthArXiv checklist.
- *Built:* `understory-paper figures` draws four SVG figures from the bench
  reports, each with the CSV it plots and the sha256 of every report it read;
  `understory-paper croissant` writes Croissant 1.0 metadata with the
  responsible-AI fields from `paper/rai.yaml` and checks it; `make paper` runs
  both and is a CI step. The submission checklist is
  [docs/PAPER.md](PAPER.md). The real-data figures arrive with the first real
  stack, through the same commands.

## What this plan deliberately does not do

- No compliance verdicts and no carbon numbers.
- No ML detector until the benchmark shows v1 losing to something learnable.
- No Sentinel-1 coherence chain until Stage 2 shows DIST-ALERT-S1 is
  insufficient as the C-band comparator.
