# Roadmap / next steps

Honest sequencing for the **open** NISAR forest-degradation benchmark. Dates are approximate; archive fill rate and partner response dominate the critical path.

## Done (repo state)

- [x] Monorepo scaffold: `understory-core`, `understory-detect`, `understory-labels`, toy benchmark CI
- [x] v0 detector E2E on synthetic toy data (baseline → persistence → cluster → score → kill criteria)
- [x] Real NISAR GUNW discovery (`asf_search` + calibration tiers) and first-contact notes ([`ARCHIVE_STATUS.md`](ARCHIVE_STATUS.md))
- [x] GUNW coherence extraction from HDF5 with local granule cache
- [x] Kill criteria, calibration table, and synthetic size sweeps as code
- [x] `CoherenceStack.build` — clip/align/stack pairs → Zarr (`understory build-stack`)
- [x] Forest / terrain / ERA5 join APIs on local rasters (`understory_core.masks`, `scripts/apply_masks.py`)
- [x] Markdown twin of every machine-readable benchmark report
- [x] Unified operator CLI for environment diagnostics, JSON archive inventory, and benchmark runs
- [x] Versioned run manifest with config hash, software version, application, and stack provenance
- [x] Resumable range downloads, catalog size/checksum verification, and a durable ingest manifest
- [x] Incremental, resumable Zarr stack construction with bounded spatial chunks
- [x] Synthetic NISAR-scale capacity/SLO harness and a local report/alert review viewer
- [x] Production and NISAR opportunity strategy grounded in official product boundaries

Staged build plan with industry research and sources: [`BUILD_PLAN.md`](BUILD_PLAN.md).

## Now — THE short-term goal: the JSTARS paper ([RESEARCH.md](RESEARCH.md))

Primary AOI: `benchmarks/sierra-madre-t99` (Golden Triangle pine-oak, track 99 live-verified in August; gate 2 still pending, see RESEARCH.md). The Amazon is future work; `amazonas-first-light` stays as the engineering shakeout.

1. **Gate 3** — overlay OPERA DIST-ALERT + Hansen GFC on the sierra-madre AOI, Jun–Aug 2026; confirm real events exist in-window. Kill/repick if quiet. *Open: a credential-free browse-image check (2026-12-14) is preliminary evidence the AOI is not quiet; closing it needs the georeferenced GeoTIFFs and an Earthdata login.*
2. **First real stack** (needs Earthdata `~/.netrc`) — *the per-land-cover fit and the gate-4 verdict are now code (`understory-priors fit`, METHODOLOGY §3c); process a few 24- and 36-day pairs so tau is measured, not assumed.* build track 99 frame 75; gates 4–5 (pine-oak coherence vs the estimator floor, about 0.13–0.20 for 20 to 50 looks; ionosphere check at 26°N) + per-land-cover coherence statistics (the characterization spine, and an AGU/CCAI abstract on its own).
3. **Physics-normalized detector (v1)** — *first cut merged as `v1-physics` (geometric + temporal terms; ceiling learned per pixel; METHODOLOGY §3b). SNR/volume terms from metadata still open.* predicted-coherence budget (γ_SNR·γ_geom·γ_reg·γ_vol·γ_temporal) from granule metadata; residual z-score vs σ_γ=(1−γ²)/√(2L); registered as a second detector through the same harness. *The methods contribution.*
4. **DIST-ALERT ground-truth join** — *tooling merged (METHODOLOGY §4b): HLS alerts → labels, S1 alerts replayed as a detector; needs a real download for the AOI.* AOI/window events → label records (`published-record`), confusion tables in scoring.
5. **Sentinel-1 C-band baseline** through the same harness — *DIST-ALERT-S1 replay is the first C-band comparator; a coherence chain only if it proves insufficient;* raw-coherence and intensity baselines from what exists.
6. **Synthetic injection into real granules** — *tool merged (`understory-inject`, METHODOLOGY §4c); runs on any stack, waiting on the first real one.* ROC / minimum-detectable-clearing-size, presented as characterization bounded by the eval-mirror caveat.
7. **Write + ship** — *figure and Croissant tooling merged (`make paper`, [PAPER.md](PAPER.md)); the real-data figures come from the first real reports.* figures, benchmark packaging, one recognized co-author review, EarthArXiv preprint, JSTARS submission (~week 16 from first stack).

## Next (after first real report)

- Eastern-woodland controlled disturbances for the ≤2 ha kill criterion. On the synthetic v0 sweep, the 12-pixel cluster minimum at ~55 m pixels (0.305 ha each) is ~3.7 ha; this is a filter floor, not a measured detection limit.
- Mining as a second **benchmark config** (same pipeline; class `mining` already in the label schema) — only once labels exist.
- Weather-conditioned baseline if the unconditioned v0 fails on real tropics.
- OPERA watch: if NASA ships an official NISAR disturbance product, build on it rather than compete ([`DATA_ACCESS.md`](DATA_ACCESS.md)).
- One-pass step-change mode and a ring-referenced statistic for long pairs in v1-physics: on synthetic scenes, injection (METHODOLOGY §4c) shows two-pass persistence missing clean cuts that recover after one pair, and evidence extraction (§4d) shows ring contrast catching a clearing on a long pair that the residual misses. These are synthetic results, not evidence about real forests.
- Two-sided statistic (loss, gain or both): at C-band, real clearings raised coherence rather than lowering it ([results/public-coherence/README.md](../results/public-coherence/README.md)); added as `direction: both` in `v1-physics` 0.2.0.
- Ionosphere / split-spectrum corrections — v1 item; document failures honestly until then.

## Explicitly out of scope for this repo

- Defense product identity, CoT/TAK delivery, SBIR scaffolding — companion note only: [`WORKING_DEFENSE.md`](WORKING_DEFENSE.md).
- Phase-based deformation stacks (tailings, subsidence, permafrost) — different processing chain.
- Application layers without a named user; features in `understory-core` that only one app needs.
