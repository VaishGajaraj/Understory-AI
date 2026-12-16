"""A fair test of the section 4.19 watch and the section 4.59 grade at six new sites.

Every number in sections 4.1–4.60 for the no-label watch comes from the
twelve study sites the watch was built on. This module names six more
one-degree tiles, used nowhere else in this work (not in section 4.60
either), and writes down what we expect before any of them is read. The
predictions are committed before the first run, so the git history shows
they came first.

Predictions for the cleaned two-signal watch of section 4.19, at every
tile the data covers:

1. It keeps its false-alarm promise: at most 1 % of stable forest is
   flagged over the year (0.16–0.85 % at the twelve study sites).
2. Mean recall over the new tiles lands within 12 points of the study
   sites' 33 %.

Predictions for the decay-time grade of section 4.59, scored by the rule
in ``decay_grade_new_sites``: it works where clearing is wholesale (soy and
pasture, timber clear-cuts, pulp and oil-palm plantations) and fails where
it is smallholder farming.

Data: the same public sources as every other study here (the Global
Seasonal Sentinel-1 Interferometric Coherence data set, ESA WorldCover and
Hansen Global Forest Change), read for new tiles.
"""

from __future__ import annotations

from understory_core.public_coherence import Site

NEW_SITES = {
    "mato-grosso": Site(
        "mato-grosso", -11, -56, "tropical forest, soy and pasture, northern Mato Grosso, Brazil"
    ),
    "new-brunswick": Site(
        "new-brunswick", 47, -67, "Acadian managed forest, New Brunswick, Canada"
    ),
    "chile-plantation": Site(
        "chile-plantation", -37, -73, "pine and eucalyptus plantations, Biobio, Chile"
    ),
    "sabah": Site("sabah", 5, 117, "tropical forest, logging and oil palm, Sabah, Malaysia"),
    "cameroon-east": Site(
        "cameroon-east", 4, 14, "tropical moist forest, logging and smallholder farms, Cameroon"
    ),
    "madagascar-east": Site(
        "madagascar-east", -15, 49, "humid forest and smallholder shifting farming, Madagascar"
    ),
}

GRADE_PREDICTIONS = {
    "mato-grosso": "works",
    "new-brunswick": "works",
    "chile-plantation": "works",
    "sabah": "works",
    "cameroon-east": "fails",
    "madagascar-east": "fails",
}

MAX_FALSE_ALARM = 0.01
STUDY_MEAN_RECALL = 0.33
RECALL_TOLERANCE = 0.12
