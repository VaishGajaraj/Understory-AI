# Decorrelation priors

Versioned prior sets for the `v1-physics` detector: per land-cover class, the
temporal decorrelation constant `tau_days` and the asymptotic coherence
`ceiling`, plus the environmental noise term. A detector config names one with
`priors: <path>`, and every report records its `version`.

- `v0-literature-priors.yaml`: the built-in literature-scale starting points
  (`understory_core.decorrelation.CLASS_PRIORS`), written out so a fit has
  something to be compared against. A test keeps it identical to the code.

A real fit is written here by `understory-priors fit` (METHODOLOGY §3c), with
each class's fit record: the temporal baselines it used, whether tau was
identifiable, the fit residual, the per-pair distributions and the gate-4
verdict. Name a fit after the stack and season it came from, and never
overwrite one: a new stack gets a new file.
