# Paper packaging

What the preprint (a public copy posted before peer review) and a datasets-track
submission (a conference section for dataset and benchmark papers) need, and
where each piece comes from in this repository. One rule keeps the numbers
trustworthy: **a figure reads reports, never a stack** (never the raw coherence
data). Every number in the paper traces to a report written by `understory-bench`,
`understory-compare`, `understory-inject` or `understory-evidence`, and every
figure records the sha256 fingerprint of each report it read.

## Commands

```bash
make geometry-bench reference-bench injection-bench priors-bench   # write the reports
make paper                                                          # figures + Croissant
```

`make paper` writes these under `paper/` (generated, not committed to git):

- `figures/<name>.svg`: the figure, a plain SVG image made with no plotting
  library. The same reports give byte-identical files on any machine.
- `figures/<name>.csv`: exactly the values the figure plots.
- `figures/manifest.json`: per figure, the title, caption, inputs and their sha256.
- `croissant.json`: Croissant 1.0 metadata for the benchmark suite (Croissant is
  a standard format for describing a machine-learning dataset).

With `--require-all`, a missing report stops the run instead of producing a
figure set with a hole in it.

## Figures

| Figure | Reads | What it shows |
|---|---|---|
| `detector-comparison` | each scene's `comparison.json` | For every scored run, precision (share of flags that are real events) and recall (share of real events flagged): the geometry stress test and its control, v1 against OPERA DIST-ALERT-S1, and built-in against fitted priors (the model's starting values). |
| `injection-detectability` | `synthetic-injection/reports/injection.json` | How often a planted, fully cleared patch is detected, by its area. Shown for a clearing that stays bare and one that regrows, with the standard filters and with a one-pass persistence rule. |
| `threshold-sweep` | same | Recall of planted patches at each filter setting, with the false-alarm rate on untouched background beside it. |
| `polygon-evidence` | `synthetic-geometry/reports/evidence-stress.json` | For labelled plot outlines, pair by pair: ring contrast (the plot against the ring of land around it) and median residual z (how far coherence is from the model's prediction, in units of expected noise). |

On the synthetic (computer-made) scenes these already make the paper's points
about method. The standing caveat applies: synthetic numbers are scaffolding,
not claims about any forest.

- With two-pass persistence (a cell must look changed in two pairs in a row), a
  clearing whose coherence goes back to the bare-ground level is almost never
  reported by either detector. With one-pass persistence, v1-physics finds every
  size while v0 finds almost none.
- After a clearing, the v1 residual fades as the rolling baseline (the running
  estimate of normal) absorbs the change, while the ring contrast stays high.
  Rain that hits one pair makes both jump, and the persistence rule rejects it.
  This is the case for the ring-based statistic on the roadmap.

The real-data versions come from the same commands once the first real stack is
scored. No figure code changes.

## Croissant metadata (datasets-track readiness)

`understory-paper croissant` lists, for every benchmark with an AOI (study area):

- each label file as a `FileObject` with its sha256. A file tracked by git gets
  its repository URL. A generated file is named by its path in a local copy, so
  the metadata never points to a URL that would not serve it;
- each coherence stack as a `FileSet` (a Zarr store is a folder);
- one `RecordSet` of events per label file, with fields read by JSON path
  (id, class, status, date window, area, evidence source).

The responsible-AI fields come from [`paper/rai.yaml`](../paper/rai.yaml). It
states how data was collected, synthetic data, limits, biases, intended and
unsuitable uses, social impact and personal information. The command exits with
an error on a structural problem, including a missing responsible-AI field.

The NeurIPS 2026 Evaluations and Datasets track requires a Croissant file with
responsible-AI metadata. It points authors to two Hugging Face tools: an online
RAI editor and the Croissant checker
([NeurIPS blog, May 2026](https://blog.neurips.cc/2026/05/04/responsible-ai-metadata-requirements-for-the-evaluations-and-datasets-track-neurips-2026/)).
Our check is only a first pass. Run the official checker on the release file
before submitting.

## Preprint checklist (EarthArXiv)

From the submission guide EarthArXiv shares with EcoEvoRxiv
([eScholarship help](https://help.escholarship.org/support/solutions/articles/9000222892-submit-your-preprint-to-eartharxiv-ecoevorxiv)),
and where each item comes from here:

- [ ] **PDF of the paper.** Figures from `make paper` run on the real reports.
- [ ] **Title and plain-text abstract.**
- [ ] **License for the preprint.** A Creative Commons license or none. The
  code stays Apache-2.0 either way.
- [ ] **Subjects and keywords.** Start from the `CITATION.cff` keywords.
- [ ] **Conflict of interest statement.** Made public once accepted.
- [ ] **Data links, or a reason for leaving them out.** Link the repository
  release and the Croissant file. The NISAR files are public at the DAAC
  (NASA's data archive).
- [ ] **Author list with affiliations.** The submitter cannot change it after
  submitting, so settle it first. An ORCID iD (researcher ID) is optional.
- [ ] **Published DOI.** Only if the paper is already published.

Before either submission:

- [ ] Every number in the text traced to a report listed in a figure manifest.
- [ ] Methodology version in every report equals `docs/METHODOLOGY.md`
  (a test enforces this).
- [ ] Wherever archive results appear, state that the data is not yet fully
  calibrated.
- [ ] `CITATION.cff` version and date match the release tag.
