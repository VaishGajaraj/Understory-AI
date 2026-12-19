# Which clearings a radar watch sees: size, distance to earlier loss, and timing

A methods note for researchers and reserve monitors who study forest loss
in Central America, including loss that published work ties to drug
trafficking. It asks one question with public data only: for the patch
features that study uses, can a 2020 Sentinel-1 radar watch supply them?

## Why patches

Published studies of illicit forest loss work on patches, not pixels.
Sesnie et al. (2017) grouped Hansen loss into patches in Honduras,
Guatemala and Nicaragua, clustered them on 15 spatial and temporal
measures, and found that the patches they tied to cocaine trafficking
differed from the background in size, in when the loss happened and in
how fast it went. They estimate that trafficking accounts for 15–30 % of
yearly national forest loss in those three countries over the decade
before the study, 30–60 % of it inside protected areas. Tellman et al.
(2020) link trafficking measures to forest loss across 50 sub-national
units, and McSweeney et al. (2014) describe the mechanism: clearing for
roads and landing strips, and turning drug money into farmland and
pasture.

Those features come from yearly optical loss maps. A radar watch could
add a date within the year and a look through cloud. This note checks
which patches the watch actually sees before anyone builds on it.

## What was measured

At each of the twelve study tiles (1° each), the cells Hansen marks as
cleared in 2020 were grouped into patches of touching cells (eight-way) on
the ~90 m GSSIC grid. A cell is about 0.8 ha in the tropics, so a 20-cell
patch is about 16 ha. For each patch, the note records its size, the
distance from its nearest cell to loss recorded in 2001–2019, and the
earliest season in which the cleaned 2020 watch (whitepaper section 4.19,
1 % yearly false-alarm budget) flagged any of its cells. A patch counts as
found if at least one of its cells was flagged.

Results are reported per site and per band only. The output holds no
coordinates and no list of patches.

## Results

<!-- patch-table:start -->
| Site | 2020 patches | 20+ cell patches | Their share of 2020 clearing | Found: 1 cell | Found: 5-19 cells | Found: 20+ cells | Found 20+ first seen in spring / summer / fall |
|---|---|---|---|---|---|---|---|
| Petén, Guatemala | 2,739 | 126 | 64 % | 10 % | 35 % | 44 % | 46 % / 38 % / 16 % |
| Mosquitia, Honduras | 2,409 | 82 | 33 % | 9.3 % | 63 % | 96 % | 53 % / 41 % / 6.3 % |
| Pará, Brazil | 1,108 | 86 | 88 % | 7.6 % | 45 % | 79 % | 41 % / 34 % / 25 % |
| Chiquitania, Bolivia | 1,062 | 105 | 67 % | 25 % | 68 % | 87 % | 40 % / 43 % / 18 % |
| Riau, Indonesia | 1,158 | 48 | 77 % | 16 % | 41 % | 58 % | 64 % / 21 % / 14 % |
| Central Kalimantan, Indonesia | 1,429 | 33 | 57 % | 18 % | 57 % | 76 % | 72 % / 20 % / 8.0 % |
| Congo basin, DRC | 1,225 | 1 | 1.1 % | 52 % | 100 % | 100 % | – |
| Oregon, USA | 848 | 162 | 70 % | 19 % | 72 % | 95 % | 47 % / 32 % / 20 % |
| Virginia, USA | 948 | 106 | 56 % | 14 % | 82 % | 98 % | 53 % / 34 % / 13 % |
| Georgia, USA | 1,128 | 61 | 37 % | 11 % | 49 % | 82 % | 38 % / 32 % / 30 % |
| Alberta, Canada | 420 | 142 | 88 % | 9.8 % | 53 % | 94 % | 59 % / 24 % / 17 % |
| Boreal Sweden | 1,900 | 104 | 33 % | 5.0 % | 41 % | 75 % | 62 % / 22 % / 17 % |
<!-- patch-table:end -->

Seasons are shown only where at least 10 large patches were found.

## What the results show

**Large patches are found; small ones mostly are not.** At every site with
at least 10 large patches, the watch finds 20+ cell patches at least twice
as often as single cells, as predicted. Patches of 20 or more cells hold
33–88 % of 2020 clearing at eleven sites (the Congo basin, where clearing
is small and scattered, is the exception at 1.1 %). So a watch that finds
large patches covers most of the cleared area, but it says little about
the small clearings that make up most patches by count.

**Petén is the weak case.** Petén has the most 2020 patches of any tile
(2,739) and 126 large ones holding 64 % of its 2020 clearing, but the watch
finds only 44 % of those large patches, the lowest of all twelve sites.
At Mosquitia, the other Central American tile, it finds 96 %. Section 4.10 had
already shown that a year-end view undercounts the two Central American
tiles; this note shows the gap at Petén sits in large patches too, not only
in small ones. Why is open: candidates are clearing done in the dry season
before the radar's spring window, and the tile's mix of forest types. That
is a question for the next study, not a result.

**Distance to earlier loss could not be tested.** Of 1,056 large patches
across all twelve tiles, 1,019 (96.5 %) come within 2 cells (~180 m) of
loss recorded in 2001–2019, 37 lie 3–10 cells away, and none lies more
than 10 cells away. The prediction that remote large patches are found as
often as near ones could not be scored at Petén or Mosquitia, because fewer
than five large patches there lie away from earlier loss. Part of this is
geometry: a large patch has a long edge, so its nearest cell is close to
something. At 90 m and one year, remoteness from earlier loss does not
separate patches.

**Timing: spring, not summer.** The prediction that most found large
patches in Petén and Mosquitia would first be flagged in summer failed at
both: spring came first (46 % at Petén, 53 % at Mosquitia), summer second.
Section 4.8 found Central American clearings most visible in June–August
cell by cell; a patch is flagged as soon as any of its cells is, which
favours the earlier season. For a researcher, the useful fact is that the
watch dates most large patches to a three-month window, which a yearly loss
map cannot.

## What this means for patch-based studies

- The watch finds 75 % or more of large patches at nine of the twelve
  tiles; Riau (58 %) and Petén (44 %) are lower, and the Congo basin has a
  single large patch. Small-patch counts from radar alone would be biased
  low everywhere, and large-patch counts would be biased low at Petén.
- A season date within the year is available for most large patches the
  watch finds. That is new information relative to a yearly map, and it is
  the measure a timing feature would use.
- Distance to earlier loss, at this grid and over one year, does not split
  patches into near and remote groups, so it should not be used as a
  stand-in for remoteness without a finer grid or a longer record.

## Use and limits

- This is a methods result. A patch's size, distance or season is not
  evidence that a clearing was illicit, and nothing here identifies who
  cleared any place. No protected-area boundaries were used, so the note
  says nothing about loss inside reserves.
- Patches are built from cells where Hansen's 2020 loss dominates and the
  2000 canopy was at least 70 %, with no more than 5 % of the cell lost in
  2001–2019. Clearing in already broken forest is left out.
- On a 90 m grid, neighbouring clearings can merge into one patch and a
  thin clearing can break into several; patch counts are grid-dependent.
- Large patch counts are small at some sites (33 at Central Kalimantan, 1 at
  the Congo basin), so their shares move a lot with a few patches.
- One year (2020) and one watch setting. The pre-registered prediction and
  its outcome are in `results/public-coherence/clearing-patches.json`.

## Reproduce

```
uv run understory-clearing-patches --dir results/public-coherence
```

The run rewrites `results/public-coherence/clearing-patches.json` and the
table above. `--table-only` rewrites the table from the last run.

## Sources

- Kellndorfer, J., et al. (2022). Global seasonal Sentinel-1 interferometric
  coherence and backscatter data set. *Scientific Data* 9, 73.
  https://doi.org/10.1038/s41597-022-01189-6
- Hansen, M. C., et al. (2013). High-resolution global maps of
  21st-century forest cover change. *Science* 342, 850–853. Global Forest
  Change 2000–2023 v1.11.
  https://doi.org/10.1126/science.1244693
- Sesnie, S. E., et al. (2017). A spatio-temporal analysis of forest loss
  related to cocaine trafficking in Central America. *Environmental
  Research Letters* 12, 054015. https://doi.org/10.1088/1748-9326/aa6fff
- Tellman, B., et al. (2020). Illicit drivers of land use change:
  narcotrafficking and forest loss in Central America. *Global
  Environmental Change* 63.
- McSweeney, K., et al. (2014). Drug policy as conservation policy:
  narco-deforestation. *Science* 343, 489–490.
