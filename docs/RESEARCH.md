# Research plan — THE short-term goal

**Version 0.2.0 (2026-08-02).** The project's short-term goal is one paper:

> **"Understory: Physics-Normalized L-Band Coherence Change Detection for
> Under-Canopy Forest Disturbance — First Results and an Open Benchmark from
> NISAR."**

The plan: one submission to IEEE JSTARS (a remote-sensing journal) on the
method and a first description of early-mission data; the open benchmark (a
public test anyone can rerun) released with it; an EarthArXiv preprint (a
public copy before peer review) at submission; and a short Climate Change AI
workshop paper that reuses the benchmark. Everything else in the repo serves
this until it ships.

## Thesis (abstract-level)

NISAR is a NASA and Indian (ISRO) radar satellite with long (L-band) waves.
Coherence is how alike two radar images of the same spot are, taken days
apart. Raw 12-day L-band coherence is a biased disturbance detector: many
things besides cutting lower it, and they vary across a scene (signal against
noise, or SNR; the pair's viewing geometry; scattering inside the canopy).
Understory is designed to predict coherence from each file's metadata
(γ_SNR x γ_geom x γ_reg x γ_vol x γ_temporal, one factor per cause), then
score the gap between measured and predicted (the residual) as a z-score
against the measurement's known noise (σ_γ ≈ (1−γ²)/√(2L), where L, the
"looks", is the number of samples averaged). The aim is a score that means
the same thing in any scene.

The current `v1-physics` detector includes the geometry and time-gap factors
and learns the rest per pixel. The plan: run it on back-to-back NISAR 12-day
pairs over the Sierra Madre Occidental in Mexico; check it against OPERA
DIST-ALERT (a NASA alert map from optical images) and Hansen GFC (the
University of Maryland's yearly forest-loss map); compare it with raw
coherence, raw signal strength (intensity) and Sentinel-1 C-band (a European
satellite with shorter waves); and report a curve of the smallest clearing it
can detect. None of this has been run on NISAR data yet.

As built, the score looks only for a coherence *drop*. The first real-data
result, at C-band, found the opposite: at three sites clearing raised
coherence compared with a control area, and closed forest sat near the
estimator floor (the value the measurement gives even when true coherence is
zero) ([results/public-coherence/README.md](../results/public-coherence/README.md)).
That says nothing yet about L-band, but it means the paper must test both
directions. The two-sided option `direction: both` is now in `v1-physics` 0.2.0.

## Primary AOI — corrected and checked live (2026-08-02)

*Coverage note (2026-12-14):* a later count of the validated data in
[`benchmarks/sierra-madre-t99/README.md`](../benchmarks/sierra-madre-t99/README.md)
finds 4 back-to-back pairs on tracks 99 and 48 and 5 on tracks 171 and 149.
The track history below is the August record. Which track the first stack
uses is not settled.

**The main study area (AOI) is the Sierra Madre Occidental "Golden Triangle":
pine-oak forest in Chihuahua and Durango with documented illegal logging,
under NISAR track 99 frames 74–76 descending.** (A track is an orbit path; a
frame is a fixed section of it; descending means the satellite is moving
south.) A live check found 3 back-to-back 12-day pairs per frame (2026-06-21,
07-03, 07-15), plus track 48 frames 14–16 ascending (3 pairs each) as a
second, independent viewing angle. None of the flagged calibration tracks
(161/174, 161/175, 169/090, 169/091) touch the area. At the mission's normal
repeat rate, ≥7 pairs are expected around October.

This is a dry forest with a fairly open canopy. Camera (optical) alerts are
fast where the canopy is open, so it will be hard to show here that radar
detects clearing sooner. The "detects sooner" test was written for the cloudy
season in the tropics and may not be testable in this area.

Correction: earlier notes said "track 99 = NW Mexico", based on a check over
Baja California Sur. That is desert, the wrong kind of land. Track 99 also
crosses the mainland pine-oak forest, and that crossing is the paper's study
area (`benchmarks/sierra-madre-t99`). **The Amazon is future work, not v1.**
The physics is harder (L-band coherence is low under humid canopy), coverage
is thinner, and the answer key is weaker. `amazonas-first-light` stays as a
software test run. The Pará benchmark waits for more archive data and for
labels from Imazon (a Brazilian research group) and IBAMA (Brazil's
environment agency).

## Ground truth (the 2026 answer)

The answer key is the map the detector is scored against.

- **Main: OPERA DIST-ALERT.** Worldwide, 30 m detail, made from HLS
  (combined Landsat and Sentinel-2 optical images), works in dry forest, and
  peer-reviewed (Pickens et al. 2025, *Nat. Commun.* 16:8948,
  DOI 10.1038/s41467-025-64014-9 (citation to verify); product DOI
  10.5067/SNWG/OPERA_L3_DIST-ALERT-HLS_V1.001). In Global Forest Watch (GFW)
  since Jan 2026. RADD (another alert system) does **not** cover NW Mexico.
  Free Planet/NICFI imagery ended in 2025.
- **Second: Hansen GFC v1.13** yearly loss map. It has more errors in dry
  forest and does not record degradation (damage short of full clearing). A
  reference, not the truth.
- Both are optical maps to be spot-checked, not ground truth in the sense of
  checks made on the ground. The paper says so plainly.

## De-risk gates (check before committing months)

"Validated-tier" is NISAR's final, checked data level. "Georeferenced" means
lined up with map coordinates.

| # | Gate | Status |
|---|---|---|
| 1 | Our extraction code agrees with the GUNW coherence layer | **By design.** The code reads NISAR's own GUNW `coherenceMagnitude` layer directly. Only the cropping and alignment are ours, and tests check they leave every value bit-for-bit the same |
| 2 | ≥5–7 usable pairs on a non-flagged track over the AOI | **Pending.** On 2026-08-02 there were 3 provisional pairs per track, below the 5 required. The 2026-12-14 validated-tier inventory shows 4 pairs on track 99 and 5 on tracks 171 and 149; no stack has been built, so "usable" is unchecked |
| 3 | DIST-ALERT shows real disturbance in the AOI during the window | **Open, preliminary evidence only.** On 2026-12-14 DIST-ALERT-HLS browse images showed flagged pixels rising Jun–Aug 2026 and Hansen showed recent annual loss, but the browse images are not georeferenced to the AOI and the palette is undocumented. Closing it needs the georeferenced GeoTIFFs (Earthdata login). See [`benchmarks/sierra-madre-t99/README.md`](../benchmarks/sierra-madre-t99/README.md) |
| 4 | Pine-oak coherence sits well above the ~0.18 estimator floor (0.886/√L at L=25) | Needs the first stack, which is blocked until we have an Earthdata login |
| 5 | Ionosphere does not dominate the residual at 26°N | **Not yet assessed.** Low latitude is a bad sign: disturbance from the ionosphere (the charged upper atmosphere), seen as scintillation and TEC gradients, is strongest near the magnetic equator and the equatorial anomaly crests, and worse near solar maximum. Check on the first stack |

## What the codebase already has vs what the paper needs

Built and paper-ready: reading NISAR's own coherence layer, with integrity
checks; fixed stacks (time series of coherence maps) that resume after an
interruption; a baseline (estimate of normal) computed piece by piece to bound
memory; a scene guard; kill criteria (pre-set results that would stop the
project) and calibration in every machine-written report; a synthetic
(computer-made) scene generator that varies clearing width and fill; joins to
WorldCover land cover, elevation (DEM) and ERA5 weather; and reproducibility
habits (versioned methods, frozen settings, automated tests or CI).

Build next, in order:
1. **Physics-based detector (v1).** Predict coherence from each file's
   metadata, then score the gap as a z-score against the σ_γ noise floor. Add
   it as a second detector that runs through the same test harness. *This is
   the paper's new method.*
2. **Answer-key link to DIST-ALERT.** Turn DIST-ALERT events in a study area
   and time window into label records (`evidence_source: published-record`),
   and add tables of hits, misses and false alarms (confusion tables) to
   scoring.
3. **Sentinel-1 C-band coherence for comparison.** Same study area and time
   windows through the same harness. (Its absence is the #2 reason reviewers
   would reject the paper.)
4. **Planting fake clearings in real files.** Add known coherence drops to
   real stacks to draw ROC curves (detection rate against false-alarm rate)
   and smallest-size curves. Present this as a description limited by the
   eval-mirror caveat: the planted drops follow the model the detector
   assumes, so planting measures sensitivity to that model, not the truth
   (METHODOLOGY §4c). The independent test of how well the method holds up is
   the DIST-ALERT check.
5. **Coherence statistics for each land-cover type** in the report. This is
   the core of describing early-mission data, and it also answers gate #4.

## Venues and mechanics

- **Main: IEEE JSTARS** (gold open access, article fee $1,800, preprints
  allowed, open to applied work, possible for one author with no
  institution).
- **Backup: Science of Remote Sensing** (Elsevier, open access). **Stretch:
  RSE** (the non-open-access route avoids the fee). MDPI only if speed
  becomes everything.
- **In parallel: Climate Change AI workshop** (at NeurIPS or ICLR, 4 pages,
  not a formal publication) for the benchmark. The NeurIPS Datasets and
  Benchmarks track is the machine-learning home if pursued (needs public
  code, the dataset and Croissant metadata).
- **EarthArXiv preprint at submission** (a dated public record of who had
  the idea first). Get an ORCID (a researcher ID).
- **Recruit one well-known co-author** (from the JPL/ASF ecosystems groups or
  a university radar lab) once early coherence statistics exist. This raises
  the odds of acceptance and turns the risk of being beaten to publication
  ("scooped") into a collaboration. Keep first authorship.
- Scoop watch: the JPL NISAR ecosystems team. If a NISAR forest-coherence
  paper comes out first, shift the emphasis to the physics-based score and
  the benchmark (an idea, not a dataset, so harder to scoop) and speed up the
  preprint.
- Provisional-data caveat: state the CRID (processing version ID) and present
  results as early-mission. The end-2026 reprocessing campaign replaces this
  data; rerunning on validated data is the upgrade during revision.

## Timeline from "first stack built" (~16 weeks)

- Weeks 0–2: sanity-check extraction and stacks on real pairs.
- Weeks 2–5: coherence statistics per land-cover type, plus the DIST-ALERT
  overlay (gates 3–4).
- Weeks 5–9: physics-based score and comparison methods.
- Weeks 9–12: planted-clearing ROC and smallest-size curves, plus
  false-alarm arithmetic over a full satellite swath (imaged strip).
- Weeks 12–16: writing, figures, benchmark packaging, co-author review.
- Week 16: preprint and JSTARS submission. First decision ~4–6 months.

## Standing prerequisites

An Earthdata login (NASA's data account) saved in `~/.netrc` (without it,
gates 4–5 and everything after are blocked); a systematic search of earlier
published work for the related-work section; an ORCID.
