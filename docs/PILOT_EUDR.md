# Pilot report: a radar check of the cut-off year for EUDR plot screening

This report takes results already in this repository and lays them out for one
kind of buyer: an EU company deciding whether to try a pilot. Every number
comes from real public data, listed under Sources. Nothing is simulated. The
table is written by `understory-pilot-report` from the result files, and a test
fails if the two stop matching. This is a technical report, not legal advice.

## Who this is for

Companies that sell cattle, cocoa, coffee, oil palm, rubber, soya or wood
products on the EU market, and the teams that check farm plots for them. The EU
Deforestation Regulation (EUDR, Regulation (EU) 2023/1115) bans selling these
products if they were grown on land that was turned from forest into farmland
after **31 December 2020**, or, for wood, cut in a way that degraded the forest
after that date. So for each plot a product came from, the company must show the plot
was not cleared after that date. It must also give the plot's location: a
single point for a plot under 4 ha, an outline (polygon) for a bigger one, and
a single point for any place where cattle were kept.

- **When:** large and medium companies from 30 December 2026, micro and small
  ones from 30 June 2027, except for wood products already covered by the EU's
  older timber law, where they too start on 30 December 2026 (Regulation (EU)
  2025/2650). The EU Commission's
  simplification review of 4 May 2026 kept those dates.
- **Where:** the EU sorts countries by risk. The US, Canada and EU member
  states are low risk, with lighter checks ("simplified due diligence").
  Brazil, Indonesia, Bolivia, Honduras, Guatemala and DR Congo are on neither
  the low-risk nor the high-risk list, so they are standard risk and need full
  checks (Implementing Regulation (EU) 2025/1093). Seven of this repository's
  twelve study sites are in those six countries.

## The plots a loss map handles badly

Screening teams usually start from a free yearly map of where trees were lost.
The main one is Hansen et al.'s Global Forest Change from the University of
Maryland, made from Landsat camera (optical) satellite images. Three kinds of
plot give such a map trouble. Each one costs the company either a wrong
approval or a blocked shipment:

1. **Clearing near the cut-off.** A yearly map dates a clearing to the year
   Landsat first saw it. Forest cut late in 2020 under cloud can be dated 2021
   (whitepaper section 4.48). That looks like clearing after the cut-off.
2. **No clear picture before the cut-off.** In the wet tropics the last months
   of 2020 are often cloudy. An analyst who wants a picture of a plot as it was
   in 2020 may have none (section 4.66).
3. **Forest flagged by mistake.** Every alert on standing forest is a plot
   someone has to check by hand.

The radar data this repository uses is the public Sentinel-1 seasonal
coherence data set (Kellndorfer et al. 2022). Sentinel-1 is a free European
radar satellite: it sends microwaves down and records what bounces back, so it
sees through cloud and works at night. Coherence measures how alike two radar
images of the same spot are when taken days apart. Moving leaves make forest
score low; bare, still ground scores higher. The data set covers December 2019
to November 2020, the EUDR cut-off year itself, in seasonal composites (one
combined reading per season). Sentinel-1 uses short C-band radar waves. NISAR,
a newer NASA and Indian (ISRO) radar satellite, uses longer L-band waves that
reach further through leaves.

## What the results show

Each of the twelve study sites is one tile, a square of land. Each tile is
split into map cells about 90 m across, roughly 0.8 ha each. All the number
columns use one radar check, the two-signal watch (section 4.17). For each
season it looks at two things: coherence, and how far backscatter (the
strength of the signal that bounces back) has dropped, which happens when
trees are removed. It flags a cell if either looks unusual in any season.

"Unusual" needs a cut-off. We know today which forest was still standing after
2020, so we set the cut-off on that forest: the watch may flag 1 % of its
cells by mistake, and no more. "Clearing" and "loss" come from Hansen et al.'s
Global Forest Change, used as the answer key (the reference). Whether a cell
had a clear picture comes from the free European camera satellite Sentinel-2
and its own labels for the cloudy and clear parts of each image ("scene
classification"). Standard-risk sites come first.

**Correction, December 2026.** Until now this table and the plot screener used
a different radar check (section 4.19), made for a year that is still going on,
when nobody has a loss map yet. It may flag only 1 % of *all* the forest. Where
more than 1 % of the forest was cleared in a year, it runs out of flags before it
runs out of clearings. In Pará it found 28 % of the clearing; with the cut-off
set on standing forest, the same radar data finds 92 %. The price is more wrong
flags: 1 % of standing cells instead of 0.2–0.9 %.

<!-- pilot-table:start -->
| Site | EU risk class | 2020 clearing the watch finds | Alerts that are real clearing | Standing 25-cell plots with a wrong flag | Found clearing with no clear image by 31 Dec 2020 | The same, fall alerts | Loss dated 2021, flagged in 2020 (first flagged Sep–Nov) | All forest standing at the end of 2020, flagged |
|---|---|---|---|---|---|---|---|---|
| Pará, Brazil | standard | 92 % | 74 % | 9.4 % | 12 % | 27 % | 2.3 % (59 %) | 1.3 % |
| Riau, Sumatra, Indonesia | standard | 43 % | 80 % | 12 % | 17 % | 83 % | 2.3 % (78 %) | 1.1 % |
| Central Kalimantan, Indonesia | standard | 59 % | 45 % | 11 % | 8.7 % | 38 % | 4.8 % (68 %) | 1.2 % |
| Congo basin, DR Congo | standard | 60 % | 9.0 % | 20 % | 0 % | – | 1.9 % (–) | 1.0 % |
| Chiquitania, Bolivia | standard | 79 % | 48 % | 2.9 % | <0.1 % | 0.1 % | 1.0 % (26 %) | 1.1 % |
| Mosquitia, Honduras | standard | 40 % | 46 % | 1.4 % | 3.8 % | 28 % | 0.2 % (–) | 1.1 % |
| Petén, Guatemala | standard | 19 % | 45 % | 0.6 % | 1.8 % | 28 % | 0.4 % (–) | 1.2 % |
| Oregon Coast Range, United States | low | 61 % | 52 % | 9.3 % | 9.0 % | 28 % | 1.1 % (57 %) | 1.0 % |
| Virginia, United States | low | 67 % | 53 % | 19 % | <0.1 % | 0.3 % | 0.9 % (73 %) | 1.0 % |
| Alberta, Canada | low | 75 % | 67 % | 8.2 % | 20 % | 83 % | 5.2 % (74 %) | 1.2 % |
| Boreal Sweden | low | 42 % | 54 % | 1.8 % | 34 % | 97 % | 2.3 % (87 %) | 1.0 % |
| Georgia pine, United States | low | 39 % | 60 % | 14 % | 0 % | 0 % | <0.1 % (–) | 0.9 % |
<!-- pilot-table:end -->

How to read the columns:

- **2020 clearing the watch finds:** of the forest cells Hansen marks as
  cleared in 2020, the share the watch flagged.
- **Alerts that are real clearing:** of all alerts on cleared cells and on
  forest that stood through 2023, the share on cleared cells. Another 8–26 %
  of alerts fall on cells that are neither, mostly cells that were only partly
  cleared.
- **Standing 25-cell plots with a wrong flag:** a plot of 25 cells is about
  20 ha in the tropics. The watch flags 1 % of standing cells by mistake, but a
  bigger plot has more cells and so more chances of a mistake. This is the share
  of such plots, with all their forest still standing, where at least one cell
  was flagged.
- **No clear image by 31 Dec 2020:** of the clearing the watch found, the share
  where Sentinel-2 got no clear look at the cell between the end of the alert's
  season and the end of 2020. "Fall alerts" are alerts raised at the end of
  November (– where there were fewer than 50).
- **Loss dated 2021, flagged in 2020:** of forest Hansen first marks as cleared
  in 2021, the share the watch flagged in 2020. In brackets: of those, the
  share first flagged in September to November (– where there were fewer than
  50 cells).
- **All forest standing at the end of 2020, flagged:** the chance level for the
  column before it. If the two are about the same, the flags on 2021 loss mean
  nothing.

## What this means for a screening team

- **Use it as a second opinion, not as the screen.** At the seven
  standard-risk sites the watch finds 19–92 % of 2020 clearing. It is
  strong in Pará (92 %) and the Chiquitania (79 %) and weak in Petén (19 %).
  A plot with no radar flag has not been shown to be clean. Use it next to a
  loss map, never instead of one.
- **A flag is a reason to look, not a finding.** Outside the Congo basin,
  45–80 % of alerts are real clearing, so many are not. The bigger the
  plot, the more likely one stray flag: at the standard-risk sites 0.6–20 %
  of standing 25-cell plots get at least one. Each sheet says how many of the
  plot's cells were flagged. One in 25 is weak evidence; most of them is strong.
- **It gives a 2020 reading when clouds blocked the cameras.** In Pará and Riau,
  12 % and 17 % of the clearing the watch found had no clear Sentinel-2
  image for the rest of 2020. For alerts raised at the end of November the
  shares are 27 % and 83 %. For those plots, the radar season is the only
  2020 image-like evidence in this data.
- **Some loss dated 2021 may have started in 2020.** In Pará, Riau and Central
  Kalimantan the watch flagged 2–5 % of the forest Hansen dates to 2021, against
  1.1–1.3 % of all forest then standing, and 59–78 % of what it flagged was
  first flagged in September to November. That fits a little clearing that began
  before the cut-off but was dated after it [inferred, section 4.48]. In the
  Chiquitania the two shares are the same, so there is no sign of it there.
  These plots are few, and each needs a person to check it.
- **It is the wrong tool in the Congo basin.** Only 9 % of its alerts
  there are real clearing, because so little forest is cleared there. In the
  Chiquitania nearly every alert had a clear image, so camera images are enough
  there.
- **Most wrong flags are not hidden clearing.** Section 4.76 checked the older
  radar check's wrong flags: only 0–6 % of them at the standard-risk sites look
  like open ground in 2020 images. In the Mosquitia, Petén and the Chiquitania
  many sit on land that one public map calls forest and another calls grass or
  shrub (section 4.51), so look at an image before dismissing one.

## How it fits with tools screeners already use

- **The EU Forest Observatory** (Joint Research Centre) publishes the EU's own
  forest-change maps. This work does not replace them.
- **RADD** (Wageningen University & Research) sends Sentinel-1 radar alerts at
  10 m detail, down to 0.1 ha, every 6 to 12 days, but for primary humid tropical forest in 50 countries, and since
  March 2026 for Europe. Its makers name swamp forest and large
  clearings that get dated late as weak spots. Understory's watch is coarser
  (about 90 m cells) and checks once a season. But it has been tested in dry
  forest (the Chiquitania), plantation areas (Riau) and temperate and boreal
  forest in North America, which RADD's stated coverage leaves out.

The pilot's claim is narrow. For plots in cloudy standard-risk regions whose
status depends on what happened late in 2020, a radar reading from the cut-off
year adds dated evidence that a free yearly map and a cloudy image archive do
not.

## A pilot a buyer could run

- **What the buyer gives:** plot locations for one region, as points or
  outlines. Best are the plots its loss map dates to 2021, or that have no
  clear 2020 image.
- **What the buyer gets, per plot:** the Hansen loss year inside the plot;
  whether the 2020 radar watch flagged it, and in which season; whether
  Sentinel-2 had a clear look between that season and 31 December 2020; and
  one of four plain statuses: no change seen in 2020, change seen in 2020, loss
  after 2020 with change seen in 2020 (check), or no clear 2020 image (radar
  only). Each sheet lists its sources.
- **How to judge it:** compare the statuses with the buyer's own reviewed
  decisions on a sample of plots. Section 4.70 found that about 25 checked
  alerts were enough to choose between two graders, so a first sample can be
  small.
- **What is built:** the code that reads the radar, loss, land-cover and
  Sentinel-2 data, the watch, every number above, and the plot screener below
  are all in `understory-core`. What is missing is a buyer's real plot file to
  run it on.

## Screening a plot file

`understory-screen-plots` reads a GeoJSON FeatureCollection (a standard map
file) of points or outlines. Into the folder given with `--out` it writes
`plots.html` (a one-page report to open or print, with the most urgent plots
first and what to do next), `plots.md` (a summary table and one sheet per
plot), `plots.csv` and `plots.json`:

```
uv run understory-screen-plots plots.geojson --out data/scratch/screen
```

`plots.geojson` in the same folder holds each plot's outline with its sheet;
open it in the viewer (`apps/viewer`,
`?screen=/data/scratch/screen/plots.geojson`) to review the plots on a map,
most urgent first. `data/scratch/` is ignored by git, which keeps a buyer's
plot outlines out of the repository.

Each sheet gives the plot's area, the Hansen loss inside it in four bands
(2001-2019, 2020, 2021, 2022-2025) read at the map's own 30 m pixels from
the newest release (v1.13, loss through 2025), the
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

The screener was checked end to end on real data at the Pará tile, on 120
single-point plots drawn at random: 60 radar cells that Hansen marks as cleared
in 2020 and 60 on forest that still stood at the end of 2023. It flagged 54 of
the 60 cleared cells, and marked the other 6 "check" because the loss map shows
their loss. It flagged none of the 60 standing cells, but marked 6 of them
"check" because the newest loss map shows clearing in 2024 or 2025. That check
is a test of the code, not a pilot result, and no screen output is committed
until a buyer's real plots are run.

## Limits

- **The EU's forest is wider than this one.** The law counts land of 0.5 ha or
  more with trees over 5 m and at least 10 % canopy. The radar check watches
  only cells with at least 70 % canopy, so open forest needs other evidence.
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

The table reads `plot-watch.json`, written by `understory-plot-watch`, and
`later-clearing.json` (section 4.48), both in `results/public-coherence`.

## Sources

Data:

- Kellndorfer et al. 2022, Global Seasonal Sentinel-1 Interferometric
  Coherence and Backscatter, Scientific Data 9:73,
  doi:10.1038/s41597-022-01189-6 (CC BY 4.0).
- Hansen et al. 2013, Global Forest Change, Science 342:850,
  doi:10.1126/science.1244693 (CC BY 4.0). The table uses v1.11 (loss through
  2023); the plot screener reads loss years from v1.13 (through 2025).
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
