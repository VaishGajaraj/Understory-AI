# Benchmarks

Each directory is one benchmark: an AOI, a date window, a detector, and a label set, wired together by a `config.yaml` that `understory-bench` runs end-to-end.

- [`toy/`](toy) — miniature synthetic stack + fixture labels, checked into the repo. CI runs this on every commit so "does the pipeline still work" is never a matter of memory. No credentials needed.
- [`synthetic-geometry/`](synthetic-geometry) — stack with hostile pair geometry; v1-physics must hold where v0 loses passes (`make geometry-bench`).
- [`synthetic-reference/`](synthetic-reference) — OPERA DIST-ALERT-S1 archive with known answers, replayed as a detector (`make reference-bench`).
- [`synthetic-injection/`](synthetic-injection) — quiet stack with implanted clearings: minimum detectable area and threshold sweep (`make injection-bench`). Point `stack_store` at a real stack to characterize it.
- [`synthetic-priors/`](synthetic-priors) — a forest that decorrelates more slowly than the prior says; the fit must recover tau and the fitted priors must help v1 (`make priors-bench`).
- [`synthetic-gain/`](synthetic-gain) — clearings that **raise** coherence above forest at the C-band estimator floor, at levels measured from real Sentinel-1 data ([`results/public-coherence`](../results/public-coherence)); loss-only `v1-physics` must find none, `direction: both` at least two of three with no false positive (`make gain-bench`). The scene is synthetic; only its levels are real.
- [`amazon-para/`](amazon-para) — Brazilian Amazon with externally documented degradation events (Imazon SAD, IBAMA records). The external ground truth nobody can accuse the project of curating. Labels scaffolded empty until transcription.
- [`eastern-woodland/`](eastern-woodland) — instrumented ground-truth sites with controlled disturbances of known date/size/type. Produces the minimum-detectable-event-size curve. Placeholder AOI until a site partner is confirmed.
- [`amazon-mining/`](amazon-mining) — second config for the same coherence pipeline, focused on artisanal/illegal mining. Config-only until labels exist; does not dilute the Pará logging benchmark.

Paper figures and the benchmark's Croissant metadata are drawn from these reports by `make paper` (see [docs/PAPER.md](../docs/PAPER.md)); a figure never reads a stack or reruns a detector.

Real benchmarks need NASA Earthdata credentials — see [docs/DATA_ACCESS.md](../docs/DATA_ACCESS.md). Build stacks with `uv run understory build-stack ...`; optionally join forest/terrain masks with `scripts/apply_masks.py`.

Results are re-validated on the calibrated (July 2026+) NISAR stream before being treated as final; pre-calibration archive numbers carry a documented caveat. Sequencing: [docs/ROADMAP.md](../docs/ROADMAP.md).
