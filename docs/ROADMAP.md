# Roadmap / next steps

The order of work for the **open** NISAR forest-damage benchmark (a public test anyone can rerun). NISAR is a NASA and Indian (ISRO) radar satellite. Dates are rough: how fast the NISAR archive fills and how fast partners reply set the pace.

## Done (repo state)

- [x] One repository with the packages `understory-core`, `understory-detect` and `understory-labels`, plus automated tests (CI) on a toy benchmark
- [x] v0 detector working end to end on synthetic (computer-made) toy data (baseline → persistence → cluster → score → kill criteria)
- [x] Search of the real NISAR GUNW archive (`asf_search` plus the data quality levels) and first-contact notes ([`ARCHIVE_STATUS.md`](ARCHIVE_STATUS.md))
- [x] Reading GUNW coherence (how alike two radar images are) out of HDF5 files, with a local cache of downloaded files
- [x] Kill criteria (pre-set results that would stop the project), calibration table and synthetic size tests written as code
- [x] `CoherenceStack.build`: crop, align and stack pairs into a Zarr store (`understory build-stack`)
- [x] Joins to forest, terrain and ERA5 weather maps on local files (`understory_core.masks`, `scripts/apply_masks.py`)
- [x] A Markdown copy of every machine-readable benchmark report
- [x] One command-line tool for environment checks, JSON archive inventory and benchmark runs
- [x] Versioned run record with settings hash, software version, application and stack source
- [x] Downloads that resume, file-size and checksum checks against the catalog, and a lasting download record
- [x] Zarr stack building that adds data step by step, resumes, and keeps map chunks a bounded size
- [x] A synthetic NISAR-scale load and service-level test harness, and a local viewer to review reports and alerts
- [x] Production and NISAR opportunity strategy based on the official product boundaries

Staged build plan with industry research and sources: [`BUILD_PLAN.md`](BUILD_PLAN.md).

## Narrowed question (Dec 2026)

A September 2026 paper already measured C-band coherence for forest loss (Estonia: about 41 % of real clearing found). Understory now asks one narrower question: over tropical forest, does NISAR L-band coherence catch clearing that C-band misses, and does it beat NASA's own brightness method? The plan, the open-water noise-floor result and what is still unknown are in [`NISAR_QUESTION.md`](NISAR_QUESTION.md). The steps below still hold where they serve that question.

## Now — THE short-term goal: the JSTARS paper ([RESEARCH.md](RESEARCH.md))

Main study area (AOI): `benchmarks/sierra-madre-t99` (Golden Triangle pine-oak forest in Mexico; track 99 checked live in August; gate 2 still pending, see RESEARCH.md). The Amazon is future work; `amazonas-first-light` stays as a software test run.

1. **Gate 3.** Lay OPERA DIST-ALERT and Hansen GFC (two optical forest-loss maps used as the answer key) over the Sierra Madre area for Jun–Aug 2026 and confirm real clearing happened in that window. If it is quiet, drop it or pick another area. *Open: a check of preview images that needed no login (2026-12-14) is early evidence the area is not quiet. Closing the gate needs the map-aligned GeoTIFFs and an Earthdata login.*
2. **First real stack** (needs an Earthdata login in `~/.netrc`). *The per-land-cover fit and the gate-4 verdict are now code (`understory-priors fit`, METHODOLOGY §3c). Process a few 24- and 36-day pairs so tau (how fast coherence fades as the gap between images grows) is measured, not assumed.* Build track 99 frame 75. Run gates 4–5: pine-oak coherence against the estimator floor (the value measured even when true coherence is zero; about 0.13–0.20 for 20 to 50 looks, the number of samples averaged), and the ionosphere check at 26°N. Add coherence statistics per land-cover type (the core of describing the data, and worth an AGU/CCAI conference abstract by itself).
3. **Physics-based detector (v1).** *First version merged as `v1-physics` (geometry and time-gap terms; the coherence ceiling is learned per pixel; METHODOLOGY §3b). The SNR and volume terms from metadata are still open.* Predict coherence (γ_SNR·γ_geom·γ_reg·γ_vol·γ_temporal) from file metadata; score the gap as a z-score against σ_γ=(1−γ²)/√(2L); run it as a second detector through the same harness. *This is the paper's new method.*
4. **Answer-key link to DIST-ALERT.** *Tools merged (METHODOLOGY §4b): HLS (optical) alerts become labels, and S1 (radar) alerts are replayed as if they were a detector. Needs a real download for the area.* Events in the area and time window become label records (`published-record`), with tables of hits, misses and false alarms in scoring.
5. **Sentinel-1 C-band comparison** through the same harness (Sentinel-1 is a European radar satellite with shorter waves). *Replaying DIST-ALERT-S1 is the first C-band comparison; build a C-band coherence pipeline only if that proves not enough.* Raw-coherence and intensity comparisons come from what already exists.
6. **Planting fake clearings in real files.** *Tool merged (`understory-inject`, METHODOLOGY §4c); it runs on any stack and waits for the first real one.* Gives ROC curves (detection rate against false-alarm rate) and smallest-detectable-clearing curves, presented as a description limited by the eval-mirror caveat (the planted drops follow the detector's own model).
7. **Write and ship.** *Figure and Croissant tools merged (`make paper`, [PAPER.md](PAPER.md)); the real-data figures come from the first real reports.* Figures, benchmark packaging, review by one well-known co-author, EarthArXiv preprint, JSTARS submission (~week 16 after the first stack).

## Next (after first real report)

- Controlled cuts in the eastern woodland site to test the ≤2 ha kill criterion. On the synthetic v0 test, the minimum cluster of 12 pixels at ~55 m pixels (0.305 ha each) is ~3.7 ha. That is a floor set by the filter, not a measured detection limit.
- Mining as a second **benchmark setup** (same pipeline; the class `mining` is already in the label format), only once labels exist.
- A weather-aware baseline, if the v0 baseline that ignores weather fails on real tropical data.
- OPERA watch: if NASA releases an official NISAR disturbance product, build on it instead of competing ([`DATA_ACCESS.md`](DATA_ACCESS.md)).
- A one-pass step-change mode, and a ring-based statistic for long pairs, in v1-physics. On synthetic scenes, planting tests (METHODOLOGY §4c) show two-pass persistence (a change must show in two pairs in a row) missing clean cuts that recover after one pair, and evidence extraction (§4d) shows ring contrast (a plot compared with the ring of land around it) catching a clearing on a long pair that the residual misses. These are synthetic results, not evidence about real forests.
- A two-sided score (loss, gain or both): at C-band, real clearings raised coherence instead of lowering it ([results/public-coherence/README.md](../results/public-coherence/README.md)); added as `direction: both` in `v1-physics` 0.2.0.
- Ionosphere / split-spectrum corrections (fixes for distortion from the charged upper atmosphere): a v1 item. Until then, record failures honestly.

## Explicitly out of scope for this repo

- Defense product identity, CoT/TAK delivery (military situational-awareness tools), SBIR grant scaffolding: companion note only, [`WORKING_DEFENSE.md`](WORKING_DEFENSE.md).
- Phase-based deformation stacks (measuring ground movement for mine tailings, sinking ground, permafrost): a different processing chain.
- Application layers without a named user; features in `understory-core` that only one app needs.
