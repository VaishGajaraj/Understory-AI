# Build plan — December 2026

**Written 2026-12-15.** What to build next, why, and in what order. This
plan sits under [RESEARCH.md](RESEARCH.md) (the paper is still the goal) and
breaks its "build next" list into stages. Each stage can land as one reviewed
pull request with tests. Everything here can be built without an Earthdata
login (NASA's data account). Each stage that needs real data comes with a
download script the maintainer runs locally, plus a synthetic (computer-made)
version that the automated tests (CI) run.

Background: Understory tests whether radar coherence (how alike two radar
images of the same spot are, taken days apart) can spot forest clearing. The
target is NISAR, a NASA and Indian (ISRO) radar satellite with long (L-band)
waves. Sentinel-1 is a European radar satellite with shorter (C-band) waves.

## Where the field is (December 2026)

Findings that changed the plan, with sources:

1. **The compliance deadline is real now.** The EU Deforestation Regulation
   (EUDR, the EU law that bans selling products grown on land cleared of
   forest after 2020) applies to large and medium companies from 30 December
   2026 and to micro and small non-timber companies from 30 June 2027. The
   European Commission's May 2026 simplification package says there is no
   third delay
   ([Hogan Lovells summary](https://www.hlc.com/en/publications/eu-deforestation-regulation-commission-publishes-simplification-package-ahead-of-december-2026)
   (citation to verify: Hogan Lovells normally publishes at hoganlovells.com, not hlc.com),
   [Council, Dec 2025](https://www.consilium.europa.eu/en/press/press-releases/2025/12/18/deforestation-council-signs-off-targeted-revision-to-simplify-and-postpone-the-regulation/)).
   Companies need evidence, plot by plot, that land was not deforested after
   31 Dec 2020. Persistent tropical cloud is the cited weak spot of camera
   (optical) evidence, and **radar's cited weak spots are false alarms and
   results that are hard to interpret**
   ([FoodNavigator, Mar 2026](https://www.foodnavigator.com/Article/2026/03/26/eudr-technology-for-seeing-through-cloud-cover)).
   The open reference tool is Whisp, from FAO and WRI
   ([WRI](https://www.wri.org/update/supporting-eudr-compliance-whisp)).
   Understory will not become a compliance product (see GOVERNANCE.md and the
   "no application layer without a named user" rule). But the two problems
   buyers name, false alarms and unclear confidence, are what a physics-based
   score with a calibration table is designed to address. Whether it does is
   untested on real data, and calibration has not been measured. That is the
   story the paper can test for an applied audience.

2. **A free radar disturbance product now exists.** OPERA DIST-ALERT-S1
   (built from Sentinel-1 C-band *backscatter*, the share of signal that
   bounces back, and validated by the University of Maryland's GLAD lab)
   started production at ASF (NASA's radar data archive) on 27 Oct 2026
   ([Earthdata notice](https://www.earthdata.nasa.gov/data/alerts-outages/opera-dist-alert-s1-data-released-earthdata-production-collection),
   [OPERA DIST suite](https://www.jpl.nasa.gov/go/opera/products/dist-product-suite/)).
   This has two effects. It is the natural C-band comparison for the paper
   (cheaper and easier to defend than first building our own Sentinel-1
   coherence pipeline). And it uses the same file format as DIST-ALERT-HLS
   (the optical version), so one reader serves both the optical reference and
   the radar comparison.

3. **The closest earlier work uses C-band coherence, and it is honest about
   recall** (the share of real clearings found). Ceccherini et al.
   (*Remote Sensing* 18(19):3338, Sep 2026; citation to verify) ran 12-day
   Sentinel-1 VV coherence through CCDC (a time-series change-detection
   method) over Estonia and checked it against forest-loss maps from airborne
   lidar: precision (share of flags that were real) about 77%, recall about
   41%, and a third of patches at or under 1 ha detected
   ([MDPI](https://www.mdpi.com/2072-4292/18/19/3338)). Their list of limits is
   our methods section: raw coherence moves with moisture, snow and *baseline
   effects* (the distance between the two satellite positions), and needs a
   forest mask to stay usable. A detector that corrects each pair for its
   baseline and time gap, and reports calibrated confidence, is meant to
   answer this; that is untested on real data. Note also that at C-band our
   own first real-data result found that clearing *raises* coherence over
   closed forest
   ([results/public-coherence/README.md](../results/public-coherence/README.md)).

4. **NISAR results on ecosystems are starting to appear** (AGU25 abstracts on
   ecosystem performance and timber disturbance). The risk, noted in
   RESEARCH.md, of someone publishing first ("scoop risk") is live. The
   physics-based score plus an open, rerunnable benchmark is the part that is
   hard to scoop.

## Gaps a part-time builder can actually fill

| Gap | Who has it today | What Understory adds |
|---|---|---|
| A detection score that does not raise false alarms when a pair's geometry or time gap changes | None found for L-band in a non-systematic search (the review of earlier work in RESEARCH.md is still to do); the C-band work cited above uses raw coherence | `v1-physics` detector (Stage 1) |
| Fair scoring of public alert products and new detectors on the same labels | Each product publishes its own checks, on its own samples | Reference-product adapters scored by our harness (Stage 2) |
| Minimum-detectable-size and ROC on *real* noise, not synthetic | Synthetic tests only (ours included) | Injection into real stacks (Stage 3) |
| Early-mission L-band coherence statistics by land cover | NISAR science team, not published | Characterization and prior-refit tool (Stage 4) |
| Coherence evidence for each plot, with a record of where it came from | Commercial, closed | Per-polygon evidence extraction in core (Stage 5), application layer gated on a named user |

ROC is a curve of detection rate against false-alarm rate. "Injection" means
planting known fake clearings in the data. "Priors" are the model's starting
values for each land-cover type.

## Stages

Each stage is one branch and one pull request (PR), merged only when the
automated tests pass.

### Stage 1 — `v1-physics` detector and a geometry-stress benchmark

- Synthetic scenes get realistic radar statistics. Coherence is *estimated*
  from simulated samples, L looks (samples averaged) at a time, so it carries
  the real measurement bias and noise whose size changes with coherence.
  Every pair carries a perpendicular baseline (sideways distance between the
  two satellite positions) and a time gap, and both lower the true coherence
  through the same model the detector uses.
- `v1-physics`: divide each measurement by the geometry x time-gap factor
  predicted for its pair; estimate each pixel's coherence ceiling from its
  own past (the same piece-by-piece rolling baseline as v0, so memory limits
  and bit-identity tests still apply); predict this pair's coherence; and
  score the gap (residual) against the known measurement noise
  sigma = (1 - gamma^2) / sqrt(2 L_eff), widened for uncertainty in the
  ceiling estimate and an environmental term. Later filters are shared with
  v0, so a comparison isolates the score itself.
- `benchmarks/synthetic-geometry`: a scene with a missed image (one 24-day
  pair) and a baseline that jumps far from normal, with real events starting
  *on* the stressed pass. `understory-bench compare` runs several detectors
  on one stack and writes a side-by-side table.
- **Exit test:** v1 finds the events v0 misses or flags late on the stressed
  pass, with no loss on the toy benchmark; all numbers machine-generated and
  marked synthetic. Passing shows the scaffolding works. It is not a finding
  about real forests.

### Stage 2 — OPERA DIST reference adapters (HLS and S1)

- One reader for DIST-ALERT GeoTIFF status layers (HLS and S1 share a
  format), with the table of status codes in one place.
- Two uses of that reader: (a) alerts in a study area (AOI) and time window
  become label records with `evidence_source: published-record` (the optical
  reference), and (b) a `reference-replay` detector turns an alert product
  into `Detection`s, so DIST-ALERT-S1 is scored by our harness on our labels,
  including how early it detects.
- `scripts/fetch_opera_dist.py`: the download, with Earthdata login, that the
  maintainer runs locally. CI uses a generated test GeoTIFF.

### Stage 3 — Injection into real stacks

*Built: `understory-inject` (METHODOLOGY §4c). On the synthetic injection
scene (scaffolding, not evidence about real forests): two-pass persistence (a
change must show in two pairs in a row) misses clean cuts that recover after
one pair, which argues for testing a one-pass step-change mode in
v1-physics. And under the planting model, weighting by backscatter makes
pixels only partly covered by a clearing far harder to detect than simple
linear mixing suggests.*

- Plant known coherence drops (size, shape, depth, share of the pixel
  covered, start date) into any stack, real or synthetic, and record the
  truth; run every registered detector; output ROC and
  minimum-detectable-size curves.
- Reported as a description limited by the eval-mirror caveat: the planted
  drops follow the model the detector assumes, so planting measures
  sensitivity to that model, not the truth (METHODOLOGY §4c).

### Stage 4 — Coherence characterization and prior refit

*Built: `understory-priors fit` and versioned prior sets (METHODOLOGY §3c).
On the synthetic priors scene the fit recovers tau (how fast coherence fades
as the gap between images grows) as 39.4 days against a true 40, and
v1-physics recall went from 1 of 3 clearings with the built-in priors to 2
of 3 with the fitted ones. Three synthetic events are too few to read as an
effect size. Real stacks need pairs with more than one time gap for tau to
be measured.*

- Coherence spread per land-cover type for each pair (median, IQR or middle
  half of values, share near the estimator floor, the value measured even when
  true coherence is zero), with the gate-4 verdict as
  code.
- Fit `tau` and the ceiling per class from a real stack, and write a
  versioned priors file the `v1-physics` detector can load (`priors_version`
  already travels in reports).

### Stage 5 — Per-polygon evidence extraction (core)

*Built: `understory-evidence` (METHODOLOGY §4d), in the detect package
because it reports the v1-physics residual. On the synthetic geometry-stress
scene, on a long pair the ring contrast (the plot against the land ring
around it) shows a clearing that the residual does not (one clearing;
scaffolding, not evidence).*

- Given plot outlines (labels, or any GeoJSON), pull out each pair's
  coherence, predicted range and residual as a time series, with a record of
  sources. This serves the paper figures and the label review standard first.
- An EUDR-facing "plot dossier" is **not** built until a named user asks for
  it (README principle). This stage is the reusable half.

### Stage 6 — Paper packaging

- Figure scripts driven only by reports; benchmark packaging with Croissant
  metadata (a standard dataset description, needed for the NeurIPS Datasets
  and Benchmarks track); EarthArXiv checklist.
- *Built:* `understory-paper figures` draws four SVG figures from the bench
  reports, each with the CSV it plots and the sha256 fingerprint of every
  report it read; `understory-paper croissant` writes Croissant 1.0 metadata
  with the responsible-AI fields from `paper/rai.yaml` and checks it;
  `make paper` runs both and is a CI step. The submission checklist is
  [docs/PAPER.md](PAPER.md). The real-data figures arrive with the first real
  stack, through the same commands.

## What this plan deliberately does not do

- No compliance verdicts and no carbon numbers.
- No machine-learning detector until the benchmark shows v1 losing to
  something a model could learn.
- No Sentinel-1 coherence pipeline until Stage 2 shows DIST-ALERT-S1 is not
  enough as the C-band comparison.
