# Pilot report: a cut-off-year radar check for EUDR plot screening

This report turns results already in this repository into what one kind of
buyer would need to judge a pilot. Every number in it comes from real public
data, listed under Sources; nothing is simulated. The table is written by
`understory-pilot-report` from the result files, and a test fails if the two
drift apart. This is a technical report, not legal advice.

## Who this is for

EU operators and traders who place cattle, cocoa, coffee, oil palm, rubber,
soya or wood products on the EU market, and the traceability and compliance
teams who screen plots for them. Under the EU Deforestation Regulation
(EUDR, Regulation (EU) 2023/1115) they must show that each plot a commodity
came from was not deforested after **31 December 2020**, and they must give
the plot's location: a point for a plot under 4 ha, a polygon above that.

- **When:** large and medium operators from 30 December 2026, micro and
  small ones from 30 June 2027 (Regulation (EU) 2025/2650). The
  Commission's simplification review of 4 May 2026 kept those dates.
- **Where the work is:** the US, Canada and EU member states are low risk,
  with simplified due diligence. Brazil, Indonesia, Bolivia, Honduras,
  Guatemala and DR Congo are on neither list, so they are standard risk and
  need full due diligence (Implementing Regulation (EU) 2025/1093). Seven
  of this repository's twelve study sites are in those six countries.

## The plots a loss map handles badly

A screening team usually starts from a free annual forest-loss map. Three
kinds of plot give it trouble, and each costs the operator either a wrong
clearance or a blocked shipment:

1. **Clearing near the cut-off.** An annual map dates a clearing to the
   year Landsat first saw it. Clearing done late in 2020 under cloud can
   be dated 2021 (whitepaper section 4.48), which reads as deforestation
   after the cut-off.
2. **No clear image before the cut-off.** In the wet tropics the last
   months of 2020 are often cloudy, so an analyst who wants an image of a
   plot's 2020 state may have none (section 4.66).
3. **Forest flagged wrongly.** Every alert on standing forest is a plot
   someone has to clear by hand.

The radar data set this repository uses, the public Sentinel-1 seasonal
coherence (Kellndorfer et al. 2022), covers December 2019 to November
2020. That is the EUDR reference year itself, and radar sees through cloud.

## What the results show

The first five numeric columns are the season watch of section 4.19, at a
1 % yearly budget. The last column is the two-signal watch of section 4.17
at 1 %, the one section 4.48 used to look at 2021 loss. "Clearing" and
"loss" are Hansen et al.'s Global Forest Change; images are Sentinel-2's
scene classification. Standard-risk sites come first.

<!-- pilot-table:start -->
| Site | EU risk class | 2020 clearing the watch finds | Forest it flags wrongly | Alerts that are real clearing | Found clearing with no clear image by 31 Dec 2020 | The same, fall alerts | 2021-dated loss flagged in 2020 (first flagged Sep–Nov) |
|---|---|---|---|---|---|---|---|
| Pará, Brazil | standard | 28 % | 0.2 % | 78 % | 21 % | 47 % | 2.3 % (59 %) |
| Riau, Sumatra, Indonesia | standard | 12 % | 0.2 % | 87 % | 23 % | 73 % | 2.3 % (78 %) |
| Central Kalimantan, Indonesia | standard | 48 % | 0.2 % | 73 % | 14 % | 39 % | 4.8 % (68 %) |
| Congo basin, DR Congo | standard | 57 % | 0.9 % | 10 % | 0 % | – | 1.9 % (–) |
| Chiquitania, Bolivia | standard | 52 % | 0.4 % | 60 % | <0.1 % | <0.1 % | 1.0 % (26 %) |
| Mosquitia, Honduras | standard | 25 % | 0.5 % | 53 % | 6.5 % | 30 % | 0.2 % (–) |
| Petén, Guatemala | standard | 9.4 % | 0.5 % | 43 % | 3.8 % | 22 % | 0.4 % (–) |
| Oregon Coast Range, United States | low | 38 % | 0.4 % | 65 % | 8.7 % | 25 % | 1.1 % (55 %) |
| Virginia, United States | low | 49 % | 0.2 % | 78 % | <0.1 % | 0.1 % | 0.9 % (73 %) |
| Alberta, Canada | low | 37 % | 0.2 % | 85 % | 34 % | 90 % | 5.2 % (75 %) |
| Boreal Sweden | low | 20 % | 0.5 % | 52 % | 39 % | 98 % | 2.3 % (87 %) |
| Georgia pine, United States | low | 22 % | 0.4 % | 68 % | 0 % | 0 % | <0.1 % (–) |
<!-- pilot-table:end -->

How to read the columns:

- **2020 clearing the watch finds:** the share of forest cells Hansen
  records as cleared in 2020 that the watch alerted on.
- **Forest it flags wrongly:** the share of forest Hansen records as
  standing through 2023 that it alerted on.
- **Alerts that are real clearing:** of the alerts on either of those two
  kinds of cell, the share on 2020 clearing.
- **No clear image by 31 Dec 2020:** of the clearing the watch found, the
  share with no clear Sentinel-2 look at the cell between the end of the
  alert's season and the end of 2020. "Fall alerts" are those raised at the
  end of November.
- **2021-dated loss flagged in 2020:** of forest Hansen first records as
  cleared in 2021, the share the watch flagged in 2020; in brackets, of
  those, the share first flagged in September to November (– where fewer
  than 50 cells).

## What this means for a screening team

- **It is a second opinion, not a screen.** At the seven standard-risk
  sites the watch finds 9–57 % of 2020 clearing. A plot with no radar
  alert has not been shown to be clean. Use it next to a loss map, never
  in place of one.
- **It gives a 2020 reading where the sky gave none.** In Pará and Riau,
  about a fifth of the clearing the watch found (21 % and 23 %) had no
  clear Sentinel-2 image left in 2020. For alerts raised at the end of
  November the shares are 47 % and 73 %. For those plots the radar
  season is the only 2020 image-like evidence in this data.
- **Some loss dated 2021 was already moving in 2020.** In Pará, Riau and
  Central Kalimantan the two-signal watch flagged 2–5 % of the forest
  Hansen dates to 2021, and 59–78 % of what it flagged was first flagged
  in September to November. That pattern fits clearing that began before
  the cut-off and was dated after it [inferred, section 4.48]. These are
  the plots where a dated radar reading could change a decision, but they
  are few, and each needs a person to check it.
- **It is the wrong tool in the Congo basin, as set up here.** Only 10 %
  of its alerts there are real clearing, and it flags 0.9 % of standing
  forest. In the Chiquitania nearly every alert had a clear image, so
  optical evidence is enough there.
- **Most wrong flags are not hidden clearing.** Section 4.76 found that
  only 0–6 % of false alarms at the standard-risk sites look like open
  ground in 2020 images. They are radar noise under closed canopy, so a
  reviewer can usually clear them on the image.

## How it sits next to what screeners already use

- **The EU Forest Observatory** (Joint Research Centre) publishes the
  EU's forest-change maps. This work does not replace them.
- **RADD** (Wageningen University & Research) issues Sentinel-1 radar
  alerts at 10 m with a 0.1 ha minimum, every 6 to 12 days, but only for
  primary humid tropical forest in 50 countries. Its makers list swamp
  forest and late-dated large clearings as weak spots. Understory's watch
  is coarser (about 90 m cells) and seasonal, but it has been scored in
  dry forest (the Chiquitania), plantation landscapes (Riau) and
  temperate and boreal forest, which RADD's stated coverage leaves out.

The pilot's claim is narrow: for plots in cloudy standard-risk regions
whose status turns on late 2020, a cut-off-year radar reading adds dated
evidence that a free annual map and a cloudy image archive do not.

## A pilot a buyer could run

- **What the buyer gives:** plot locations for one region, points or
  polygons, ideally the plots its loss map dates to 2021 or that have no
  clear 2020 image.
- **What the buyer gets, per plot:** the Hansen loss year inside the plot;
  whether the 2020 radar watch flagged it, and in which season; whether
  Sentinel-2 had a clear look between that season and 31 December 2020;
  and one of four plain statuses: no change seen in 2020, change seen in
  2020, loss after 2020 with change seen in 2020 (check), or no clear
  2020 image (radar only). Each sheet lists its sources.
- **How to judge it:** compare the statuses with the buyer's own reviewed
  decisions on a sample. Section 4.70 found that about 25 checked alerts
  were enough to choose between two graders, so a first sample can be
  small.
- **What is built:** the readers for the radar, loss, land-cover and
  Sentinel-2 data, the watch, every number above, and the plot screener
  below are in `understory-core`. What is missing is a buyer's real plot
  file to run it on.

## Screening a plot file

`understory-screen-plots` reads a GeoJSON FeatureCollection of points or
polygons and writes `plots.html` (a one-page report to open or print, plots
listed most urgent first with what to do next), `plots.md` (a summary table and one sheet per plot),
`plots.csv` and `plots.json` into the folder given with `--out`:

```
uv run understory-screen-plots plots.geojson --out data/scratch/screen
```

`plots.geojson` in the same folder holds each plot's outline with its sheet;
open it in the viewer (`apps/viewer`,
`?screen=/data/scratch/screen/plots.geojson`) to review the plots on a map,
most urgent first. `data/scratch/` is ignored by git, which keeps a buyer's
plot outlines out of the repository.

Each sheet gives the plot's area, the Hansen loss inside it in four bands
(2001-2019, 2020, 2021, 2022-2023) read at the map's own 30 m pixels, the
radar cells it touches and how many are watched forest, the first 2020
season the watch flagged any of them, whether Sentinel-2 had a clear look
over a flagged cell before 31 December 2020, and the status. A point
stands for the ~90 m radar cell that holds it, because the plot's outline
is not known. A plot outside the twelve study tiles is listed as outside
the screened tiles rather than dropped. The watch covers only cells with
at least 70 % tree cover in 2000 and no more than 5 % of the cell lost in
2001-2019, so a plot with none of those says "no watched forest in the
plot" instead of reading as unchanged.

The status is a second opinion for a reviewer, not a compliance
decision. Two statuses go beyond the four above: a plot where Hansen maps
loss in 2020 or later but the radar saw no change reads "Hansen loss in
2020 or later, no radar change: check", and a plot in a tile whose radar
data could not be read is listed as such, with the reason, while the
other tiles are still screened. Loss inside a plot is read from every
Hansen pixel its outline covers, and a sliver smaller than one pixel never
reports more loss than its own area.

The screener was checked end to end on real data at the Pará tile: four
radar cells taken from the study's own cell classes, two that Hansen marks
as 2020 clearing and the watch flagged, and two on stable forest the watch
left alone. The first two came back "change seen in 2020" with 0.85 and
0.69 ha of 2020 loss and a clear Sentinel-2 look after the alert; the
other two came back "no change seen in 2020" with no loss. That check is a
test of the code, not a pilot result, and no screen output is committed
until a buyer's real plots are run.

## Limits

- **2020 and C-band only.** The public coherence data set covers one year
  in seasonal composites. It cannot watch plots after the cut-off; that
  needs RADD, optical alerts or NISAR, and NISAR L-band has not yet been
  tested on real data here.
- **Cell size.** About 90 m cells cover roughly 0.8 ha each, so a plot
  given as a single point sits in one or two cells, and edges are coarse.
- **Twelve sites.** Each site is one tile. A buyer's region may differ;
  section 4.11 shows how much labelled forest a region needs to set its
  own threshold.
- **The reference has errors.** Hansen's map is the yardstick, and
  sections 4.73 to 4.75 show where it and Sentinel-2 disagree.
- **The 2021 reading is an inference.** A radar change in fall 2020 on
  forest dated 2021 fits early clearing, but it is not proof of when the
  forest was cleared.

## Reproduce

```
uv run understory-pilot-report          # rewrite the table and pilot-eudr.json
uv run understory-pilot-report --check  # fail if the table is out of date
```

The table reads `confirm-watch.json`, `hidden-alerts.json`,
`optical-wait.json`, `later-clearing.json` and `false-alarm-looks.json` in
`results/public-coherence`, which the studies in whitepaper sections 4.19,
4.48, 4.66, 4.67 and 4.76 wrote.

## Sources

Data:

- Kellndorfer et al. 2022, Global Seasonal Sentinel-1 Interferometric
  Coherence and Backscatter, Scientific Data 9:73,
  doi:10.1038/s41597-022-01189-6 (CC BY 4.0).
- Hansen et al. 2013, Global Forest Change 2000–2023 v1.11, Science
  342:850, doi:10.1126/science.1244693 (CC BY 4.0).
- Zanaga et al. 2021, ESA WorldCover 2020 v100,
  doi:10.5281/zenodo.5571936 (CC BY 4.0).
- ESA Copernicus Sentinel-2 Level-2A scene classification, 2020 and 2021,
  Google Cloud public data.

Regulation and context:

- Regulation (EU) 2023/1115 on deforestation-free products:
  <https://eur-lex.europa.eu/eli/reg/2023/1115/oj>
- Regulation (EU) 2025/2650 amending it, application dates as summarised
  by Stibbe: <https://www.stibbe.com/publications-and-insights/the-amended-eudr-what-has-changed-and-what-has-remained>
- Commission simplification review of 4 May 2026, as summarised by Baker
  McKenzie: <https://www.bakermckenzie.com/en/insight/publications/2026/05/eu-commission-publishes-simplification-review-of-eudr>
- Commission Implementing Regulation (EU) 2025/1093, country risk classes:
  <https://eur-lex.europa.eu/eli/reg_impl/2025/1093/oj>, with the country
  list as summarised by Ropes & Gray:
  <https://www.ropesgray.com/en/insights/viewpoints/102kcln/european-commission-sets-country-risk-classifications-for-eu-deforestation-regula>
- Geolocation (point under 4 ha, polygon above) and the 31 December 2020
  cut-off, European Forest Institute factsheet:
  <https://efi.int/sites/default/files/files/flegtredd/Sustainable-cocoa-programme/Factsheets/Geolocation_FactSheet-2026.pdf>
- RADD forest disturbance alert, Wageningen University & Research:
  <https://www.wur.nl/en/research/products-services/radd-forest-disturbance-alert>
