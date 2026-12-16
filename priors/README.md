# Decorrelation priors

Versioned prior sets for the `v1-physics` detector: per land-cover class, the
temporal decorrelation constant `tau_days` and the zero-lag coherence
`ceiling`, plus the environmental noise term. The model is
`ceiling · exp(−Δt/tau_days)` with no long-lag floor (γ∞) term, so it predicts
coherence decaying toward zero; the global Sentinel-1 coherence data set
behind [results/public-coherence](../results/public-coherence/README.md) fits
`(1 − ρ∞)·exp(−t/τ) + ρ∞` instead. A detector config names one with
`priors: <path>`, and every report records its `version`.

- `v0-literature-priors.yaml`: the built-in starting points
  (`understory_core.decorrelation.CLASS_PRIORS`), written out so a fit has
  something to be compared against. All 11 classes are uncited placeholder
  values pending citation or fitting; the name says "literature" but no
  source is recorded for any value. A test keeps it identical to the code.

- `c-band-gssic-2020/<site>.yaml`: the first fits to real data, one per
  public-coherence site, written by `understory-cband-priors` from the
  Sentinel-1 seasonal coherence at 6–48 days (Kellndorfer et al. 2022) with
  WorldCover classes and tree cover limited to Hansen stable forest. They are
  C-band, so forest decays far faster than at L-band, and gate 4 fails at ten
  of the twelve sites: use a forest value only where its `gate4` is PASS
  (whitepaper section 4.35).

A real fit is written here by `understory-priors fit` (METHODOLOGY §3c), with
each class's fit record: the temporal baselines it used, whether tau was
identifiable, the fit residual, the per-pair distributions and the gate-4
verdict. Name a fit after the stack and season it came from, and never
overwrite one: a new stack gets a new file.
