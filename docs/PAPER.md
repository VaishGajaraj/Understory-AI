# Paper packaging

What the preprint and a datasets-track submission need, and where each piece
comes from in this repository. The rule that makes the numbers defensible:
**a figure reads reports, never a stack.** Every number in the paper traces
to a report that `understory-bench`, `understory-compare`, `understory-inject`
or `understory-evidence` wrote, and every figure records the sha256 of the
reports it read.

## Commands

```bash
make geometry-bench reference-bench injection-bench priors-bench   # write the reports
make paper                                                          # figures + Croissant
```

`make paper` writes, under `paper/` (generated, not committed):

- `figures/<name>.svg`: the figure, plain SVG with no plotting dependency;
  the same reports give byte-identical files on any machine.
- `figures/<name>.csv`: exactly the values the figure plots.
- `figures/manifest.json`: title, caption, inputs and their sha256 per figure.
- `croissant.json`: Croissant 1.0 metadata for the benchmark suite.

`--require-all` makes a missing report fail the run instead of producing a
figure set with a hole in it.

## Figures

| Figure | Reads | What it shows |
|---|---|---|
| `detector-comparison` | each scene's `comparison.json` | Event precision and recall for every scored run: geometry stress and control, v1 against OPERA DIST-ALERT-S1, built-in against fitted priors. |
| `injection-detectability` | `synthetic-injection/reports/injection.json` | Probability of detecting an implanted full-fill blob against its area, for a clearing that stays bare and one that regrows, under the reference filters and with one-pass persistence. |
| `threshold-sweep` | same | Implant recall per filter setting, with the background alarm rate beside it. |
| `polygon-evidence` | `synthetic-geometry/reports/evidence-stress.json` | Ring contrast and median residual z, pair by pair, for labelled polygons. |

On the synthetic scenes these already make the paper's methodological
points, with the standing caveat that synthetic numbers are scaffolding and
not claims about any forest:

- Under two-pass persistence a clearing that regrows to bare-ground
  coherence is almost never reported by either detector; with one-pass persistence
  v1-physics finds every size while v0 finds almost none.
- After a clearing, the v1 residual fades as the rolling baseline absorbs it
  while the ring contrast stays high. A one-pair rain event spikes both and
  is rejected by persistence. This is the case for the ring-referenced
  statistic on the roadmap.

The real-data versions come from the same commands once the first real
stack is scored; no figure code changes.

## Croissant metadata (datasets-track readiness)

`understory-paper croissant` lists, for every benchmark with an AOI:

- each label file as a `FileObject` with its sha256. A file git tracks gets
  its repository URL; a generated one is named by its path in a checkout,
  so the metadata never points at a URL that would not serve it;
- each coherence stack as a `FileSet` (a Zarr store is a directory);
- one `RecordSet` of events per label file, fields extracted by JSON path
  (id, class, status, date window, area, evidence source).

The responsible-AI fields come from [`paper/rai.yaml`](../paper/rai.yaml),
which states collection, synthetic data, limitations, biases, intended and
unsuitable uses, social impact and personal information. The command exits
non-zero on a structural problem, including a missing responsible-AI field.

The NeurIPS 2026 Evaluations and Datasets track requires a Croissant file
with responsible-AI metadata and points authors to two Hugging Face tools:
an online RAI editor and the Croissant checker
([NeurIPS blog, May 2026](https://blog.neurips.cc/2026/05/04/responsible-ai-metadata-requirements-for-the-evaluations-and-datasets-track-neurips-2026/)).
The structural check here is a first pass. Run the official checker on the
release file before submitting.

## Preprint checklist (EarthArXiv)

From the submission guide EarthArXiv shares with EcoEvoRxiv
([eScholarship help](https://help.escholarship.org/support/solutions/articles/9000222892-submit-your-preprint-to-eartharxiv-ecoevorxiv)),
and where each item comes from here:

- [ ] **PDF of the manuscript.** Figures from `make paper` on the real reports.
- [ ] **Title and plain-text abstract.**
- [ ] **License for the preprint.** A Creative Commons license or none; the
  code stays Apache-2.0 regardless.
- [ ] **Subjects and keywords.** Start from `CITATION.cff` keywords.
- [ ] **Conflict of interest statement.** Public once accepted.
- [ ] **Data links, or a reason for omitting them.** Link the repository
  release and the Croissant file; the NISAR granules are public at the DAAC.
- [ ] **Author list with affiliations.** It cannot be changed by the
  submitter after submission, so settle it first. An ORCID iD is optional.
- [ ] **Published DOI.** Only if the paper is already published.

Before either submission:

- [ ] Every number in the text traced to a report listed in a figure manifest.
- [ ] Methodology version in every report equals `docs/METHODOLOGY.md`
  (a test enforces this).
- [ ] Pre-calibration caveat stated wherever archive results appear.
- [ ] `CITATION.cff` version and date match the release tag.
