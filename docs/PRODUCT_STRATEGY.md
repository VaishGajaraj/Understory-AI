# Product strategy: one shared software layer, many NISAR signals

NISAR is a NASA and Indian (ISRO) radar satellite. Understory should become reusable software
without turning into a pile of unsupported science claims. The product is a small, reproducible
shared layer that turns an area of interest (AOI, a study area) into versioned NISAR evidence.
Forest-disturbance detection is its first application pack (a self-contained add-on for one use)
and is still the only one built.

## What NISAR makes possible

NISAR is not one dataset. Its official product families measure different physical things and
need different checks:

| Product | What it measures | Uses it can credibly support | Understory's stance |
|---|---|---|---|
| **GCOV** | Radar backscatter (how much signal bounces back) in several polarisations, corrected for terrain | Biomass, crop area, flooding, soil and vegetation condition, disturbance | Best next data reader to add; do not reuse the coherence detector unchanged |
| **GSLC** | The full radar signal, placed on a map | Custom backscatter change maps and interferograms users make themselves | Expert add-on once the GCOV path is understood |
| **GUNW** | Interferometric phase, coherence (how alike two images are) and quality layers, placed on a map | Current coherence experiment; sinking ground, landslides, volcanoes, earthquakes | Coherence is built; ground movement needs a separate phase time-series application |
| **GOFF** | Dense pixel offsets (how far each patch moved between images), placed on a map | Glacier and ice-sheet flow, large surface movement | Separate offset-processing application |
| **SME2** | Field-scale soil-moisture estimates | Drought, irrigation, reservoir management, crop forecasting | Integrate the Level 3 product; do not rebuild the mission algorithm |

ASF (NASA's radar data archive) describes GCOV as the main Level 2 product for estimating biomass
and soil moisture, detecting disturbance, mapping flooding and outlining crop areas. It describes
GUNW as mainly for ground-surface movement, GOFF as mainly for ice and snow (cryosphere) uses, and
SME2 as a Level 3 farm soil-moisture product. This product map, not a shared marketing label, sets
the software boundaries.

Primary product reference: [ASF NISAR Data Products](https://nisar-docs.asf.alaska.edu/products-overview/).

## Opportunity map

### 1. Forest disturbance and managed timber - validate now

**Decision:** finish the current GUNW coherence benchmark before adding another detector. Then
compare it with a GCOV backscatter baseline on the same held-out events (events kept aside for
testing).

Possible users include forest managers, conservation groups, teams checking where commodities come
from, and programs that monitor territories. NASA's forest application paper lists harvest, fire,
storms, development, disease and illegal logging as disturbance cases, and stresses the value of
steady observation that clouds do not block.

Evidence: [NASA timber and forest disturbance white paper](https://assets.science.nasa.gov/content/dam/science/missions/nisar/nisar-jpl/pdf/NISAR_Applications_Timber_and_Forest_Disturbance.pdf).

### 2. Flooded forests, wetlands, and flood extent - closest adjacent product

**Decision:** add as a separate `inundation` application pack after GCOV reading exists. Reuse
study areas, inventory, source records, terrain masks and GeoJSON output; add water-history
features, flood labels and flood-specific quality rules.

L-band (long-wave) radar fits this unusually well: open water, and the way plants and water
interact, can be seen through cloud and, in some conditions, under the canopy. The output should
be flood extent and duration, not a generic "unusual" score.

Evidence: [NASA timely maps of flooding white paper](https://assets.science.nasa.gov/content/dam/science/missions/nisar/nisar-jpl/pdf/NISAR_Applications_Floods.pdf).

### 3. Crop area and seasonal condition - valuable, different model

**Decision:** use GCOV time series in several polarisations for crop-area and growth-stage
(phenology) features. Check results by crop, region and season. Do not present a threshold built
for forest structure change as crop intelligence.

The first believable product is regional crop-area and growth-stage evidence for analysts, not
farm-level advice. Combining it with camera (optical) data is likely to help rather than conflict.

Evidence: [NASA food-security white paper](https://assets.science.nasa.gov/content/dam/science/missions/nisar/nisar-jpl/pdf/NISAR_Applications_Food_Security1.pdf).

### 4. Biomass and carbon evidence - high value, high validation burden

**Decision:** treat biomass as an estimate that must be calibrated against outside data, not an
automatic add-on to disturbance alerts. It needs field plots, analysis of where the signal stops
rising (saturation) and how uncertain it is, allometry (equations linking tree size to mass), and a
clear split between evidence of activity and carbon-accounting claims.

Understory can first provide change evidence and source records for MRV (measurement, reporting
and verification) work. It should not claim tonnes of carbon until an independently reviewed
biomass method exists.

### 5. Subsidence, landslides, volcanoes, and infrastructure - separate phase stack

**Decision:** build a sister `deformation` application only after the ecosystem benchmark. Reuse
search, study areas, run records and output, but add phase unwrapping and quality checks,
atmospheric correction, choice of reference points, line-of-sight velocity, time-series inversion
and expert review.

Slow landslides and sinking ground (subsidence) are strong NISAR uses, but a coherence-loss
detector does not measure movement. Outputs about high-risk infrastructure must stay as decision
support and carry quality flags, not automated safety conclusions.

Evidence: [NASA landslide hazards white paper](https://assets.science.nasa.gov/content/dam/science/missions/nisar/nisar-jpl/pdf/NISAR_Applications_Landslides.pdf) and [NASA subsidence white paper](https://assets.science.nasa.gov/content/dam/science/missions/nisar/nisar-jpl/pdf/NISAR_Applications_Subsidence.pdf).

### 6. Glacier and ice motion - separate offset stack

**Decision:** use GOFF/ROFF dense offsets and filtering built for ice. Share only the common
layer. Ice motion differs in what is measured, the geometry, how time is read, and how results are
checked.

### 7. Soil moisture and drought - integrate before reinventing

**Decision:** read SME2 and show it next to each study area's history. Add local checks and
decision rules only when a named farm or water-management user defines the question.

## The production architecture

```text
AOI + time window
       |
       v
archive inventory ----> frozen product/frame selection
       |                            |
       v                            v
retrieval/cache ------------> immutable run manifest
       |
       +--> GUNW coherence --> forest disturbance (implemented)
       +--> GCOV backscatter -> inundation / crops / biomass (future packs)
       +--> GUNW phase ------> deformation (separate future pack)
       +--> GOFF offsets ----> ice motion (separate future pack)
       +--> SME2 ------------> soil-moisture history (future integration)
                                      |
                                      v
                       GeoJSON + JSON report + review state
```

The shared layer owns study-area checks, archive inventory, download, caching, source records,
quality flags, settings versions and output formats. Each application pack owns its signal model,
labels, thresholds, uncertainty, benchmark and kill criteria (pre-set results that would stop it).

## Production decisions

1. **One command-line tool, stable machine output.** `understory doctor`, `understory inventory`,
   `understory build-stack` and `understory run` are the supported entry points. Human-readable
   output is for operators; `--json` is for automation.
2. **Version every format.** Inventory and benchmark settings currently use schema version `1`.
   Reports include the settings hash, software version, time made, application name and stack
   identity.
3. **All-or-nothing files.** Reports and alert layers replace whole files in one step, so an
   interrupted run never leaves a partial output that looks valid.
4. **Never print credentials.** Diagnostics only report whether an Earthdata netrc entry exists.
   They do not print user names, tokens or passwords.
5. **Local batch runs before a service.** Keep the tested unit of work as one study area on one
   machine. Add a queue or API only after a partner sets needs for parallel jobs, response time
   and data retention.
6. **Review is part of the data model.** Production alerts need `unreviewed`, `confirmed` and
   `rejected` states plus a record of the evidence behind them. A map with no way to give feedback
   is a demo, not a product.

## Release gates

| Gate | Evidence required |
|---|---|
| Developer preview | Synthetic end-to-end test, format checks, settings that give the same result every run |
| Engineering preview | One real PROVISIONAL product taken through every stage; quality flags checked |
| Research preview | Fixed frame with enough history, held-out labels, machine-generated benchmark report |
| Partner pilot | Named user, review process, service expectations, a path to report problems and reach us |
| Production | Rerun on validated NISAR data, versioned release, rollback procedure, data-retention policy, cost and failures monitored |

PROVISIONAL is NISAR's calibrated but not fully validated data level.

## Sources and freshness

- [ASF NISAR product overview](https://nisar-docs.asf.alaska.edu/products-overview/) - current product levels, what each contains, maturity guidance and intended uses.
- [NASA NISAR applications](https://science.nasa.gov/mission/nisar/applications/) - how the mission frames uses and works with stakeholders.
- [NASA NISAR science](https://science.nasa.gov/mission/nisar/science-behind-the-mission/) - ecosystems, solid Earth, ice and snow, and coastal science areas.
- [NASA NISAR data](https://science.nasa.gov/mission/nisar/data/) - current mission data resources and coverage material.

The application white papers are mission-planning documents from 2017. They describe user
problems, not current service guarantees. Check current product maturity and availability with ASF
before every production release.
