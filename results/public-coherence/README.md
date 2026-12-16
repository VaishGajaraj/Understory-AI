# Real coherence after real forest loss (C-band, public data)

**These are real-data results.** Nothing here comes from the synthetic
benchmarks. They are C-band (Sentinel-1), not L-band (NISAR); see the
limits below before reading them as NISAR numbers.

## What was measured

For four 1° × 1° sites, every 3-arcsecond (~90 m) cell of the
[Global Seasonal Sentinel-1 Interferometric Coherence](https://doi.org/10.1038/s41597-022-01189-6)
data set (Kellndorfer et al. 2022; December 2019 to November 2020; VV;
6- to 48-day repeat intervals) was labelled with

- its majority [ESA WorldCover 2020](https://esa-worldcover.org) class,
  counted from every 10 m pixel in the cell; and
- its forest-loss history from
  [Hansen et al. Global Forest Change v1.11](https://glad.earthengine.app/view/global-forest-change)
  (30 m pixels aggregated to the cell):
  - `stable-forest`: ≥ 70 % canopy in 2000 and no loss 2001–2023;
  - `forest-cut-later`: closed forest, ≥ 50 % of the cell lost in 2022–23
    and almost nothing earlier. Still forest during the coherence year, in
    places that people later cleared. **This is the control.**
  - `cut-during-2020`: closed forest, ≥ 50 % of the cell lost in 2020;
  - `cut-2016-2018`: closed forest, ≥ 50 % of the cell lost in 2016–18.

Each JSON file holds, per class, season and interval: the number of cells,
mean, quartiles and the share of cells above 0.1, 0.2 and 0.3; a fit of
`γ(t) = (1 − ρ∞)·exp(−t/τ) + ρ∞` to the class median curve; and the median
of the data set's own per-pixel ρ∞, τ and fit RMSE. `clearing_contrast`
subtracts the control from the 2020 clearings.

Regenerate (reads windows of public cloud-optimised GeoTIFFs over HTTPS; no sign-in):

```bash
make public-coherence        # all four sites, about 2 minutes
uv run understory-public-coherence amazon-para   # one site
```

## Findings

Mean 12-day coherence (3-arcsecond cells; in brackets, the share of cells
above 0.2):

| Site | Season | Stable forest | Control: cleared 2022–23 | Cleared during 2020 |
|---|---|---|---|---|
| Pará, Brazil (tropical moist) | Dec–Feb | 0.040 | 0.044 (0.0 %) | 0.044 (0.0 %) |
| | Sep–Nov | 0.040 | 0.043 (0.0 %) | **0.135 (14 %)** |
| Oregon Coast Range (conifer) | Dec–Feb | 0.069 | 0.070 (2 %) | 0.130 (18 %) |
| | Sep–Nov | 0.057 | 0.055 (0.1 %) | **0.186 (36 %)** |
| Virginia (broadleaf) | Dec–Feb | 0.229 | 0.199 (41 %) | 0.232 (50 %) |
| | Sep–Nov | 0.102 | 0.102 (0.8 %) | **0.269 (70 %)** |

Cell counts: Pará 746,400 stable / 31,736 control / 23,318 cleared in 2020;
Oregon 521,420 / 20,182 / 9,702; Virginia 443,776 / 13,825 / 7,960. The
Sierra Madre site has only 32 cells cleared in 2020, too few for a contrast.

1. **Clearing raises C-band coherence; it does not lower it.** In all
   three sites with enough clearings, cells cleared during 2020 are more
   coherent than the control by the end of the year, at every interval
   from 6 to 48 days.
2. **The control looks like undisturbed forest.** Places that were cleared
   two years later have the same coherence as forest that was never
   cleared, so the contrast is about the clearing, not about where
   clearings happen.
3. **Closed forest at C-band sits at the estimator floor after 12 days in
   the growing season.** Mean 12-day coherence over tree cover is 0.04–0.05
   in Pará all year, and 0.07–0.08 in Oregon and Virginia in summer. The
   data set's per-pixel decay time τ has a median of 1.3–2.1 days in Pará,
   about 3 days in Oregon, and 2.9–5.7 days in Virginia; values under the
   6-day minimum repeat are extrapolated by the fit.
4. **Leaf-off deciduous forest is coherent.** Virginia forest reaches a
   mean of 0.27 at 12 days in December–February, against 0.07 in summer, so
   a fixed forest baseline would mistake the season for a change.
5. **The timing matches the clearing season in Pará.** The contrast is
   zero in December–February and grows through June–November, when most
   clearing in the region happens. In Oregon the contrast is already
   present in December–February; Hansen assigns a loss to the year in which
   Landsat first sees it, so late-2019 harvests and patch edges near older
   clearcuts can land in the 2020 class.

## What this means for the detector

The `v1-physics` detector in this repository scores only **loss** of
coherence (`z = (γ_pred − γ_obs)/σ`, flagged when `z` is large). Where
forest coherence is already at the floor, as at C-band in all three
forests in summer, there is no loss left to see, and the real signal of a
clearing is a **gain**. A detector that reads both directions is needed;
this is now on the build plan.

## Limits

- **C-band, not L-band.** NISAR's L-band (24 cm) penetrates the canopy
  further and decorrelates more slowly over forest. These decay constants
  are a lower bound for what NISAR will see, not an estimate of it. Whether
  forest coherence at L-band stays high enough for a loss detector to work
  at 12 days is the question that NISAR data, which needs an Earthdata
  sign-in, will answer.
- **Seasonal medians, not single pairs.** Each value is the median of all
  pairs with that interval in a season. A single post-clearing pair may be
  more or less coherent than these numbers.
- **The year of loss, not the date.** Hansen gives only the year, so a
  season's value for the 2020 clearings mixes cells cleared before, during
  and after that season.
- **Spatially correlated cells.** Coherence was estimated with windows of
  up to 7 × 7 cells, so neighbouring cells are not independent; the cell
  counts overstate the number of independent samples.
- **Coherence is stored in steps of 0.01** with an estimator floor near
  0.04 (at least 324 looks); means are given alongside medians for that
  reason.
- **Four sites, one year.** These are case studies, not a global result.

## Sources and licences

Coherence: Kellndorfer, J., Cartus, O., Lavalle, M. et al. *Global seasonal
Sentinel-1 interferometric coherence and backscatter data set.* Sci Data 9,
73 (2022), CC BY 4.0. Land cover: Zanaga, D. et al. *ESA WorldCover 10 m
2020 v100* (2021), doi:10.5281/zenodo.5571936, CC BY 4.0. Forest loss:
Hansen, M. C. et al. *High-resolution global maps of 21st-century
forest cover change.* Science 342, 850–853 (2013), v1.11, CC BY 4.0.
