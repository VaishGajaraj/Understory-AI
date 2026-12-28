# Real coherence after real forest loss (C-band, public data)

**These results come from real data.** None of it comes from the project's
synthetic (made-up) test sets. The data is C-band (Sentinel-1: short radar
waves), not L-band (NISAR, long radar waves). Read the limits at the end
before treating these as NISAR numbers.

A radar satellite sends microwaves down and records what bounces back. It
sees through cloud. Coherence measures how alike two radar images of the
same spot, taken days apart, are: 0 means nothing alike, 1 means identical.
Moving leaves keep forest low; bare, still ground scores higher. These files
test whether coherence can find forest clearing.

## What was measured

Four sites were studied, each a 1° × 1° square of land (about 100 km
across). Every ~90 m map cell (3 arcseconds) of the
[Global Seasonal Sentinel-1 Interferometric Coherence](https://doi.org/10.1038/s41597-022-01189-6)
data set (Kellndorfer et al. 2022; December 2019 to November 2020; VV;
images 6 to 48 days apart) got two labels:

- its main land-cover type in [ESA WorldCover 2020](https://esa-worldcover.org),
  counted over every 10 m pixel in the cell; and
- its forest-loss history from
  [Hansen et al. Global Forest Change v1.11](https://glad.earthengine.app/view/global-forest-change),
  the University of Maryland's yearly map of tree loss (its 30 m pixels
  are combined into each cell):
  - `stable-forest`: ≥ 70 % tree cover in 2000 and no loss in 2001–2023;
  - `forest-cut-later`: closed forest, ≥ 50 % of the cell lost in 2022–23
    and almost nothing earlier. These cells were still forest in the year
    studied, in places people cleared later. **This is the control** (the
    group the clearings are compared with).
  - `cut-during-2020`: closed forest, ≥ 50 % of the cell lost in 2020;
  - `cut-2016-2018`: closed forest, ≥ 50 % of the cell lost in 2016–18.

Each JSON file holds, for each class, season and gap between images: the
number of cells, the mean, the quartiles and the share of cells above 0.1,
0.2 and 0.3. It also holds a fit of `γ(t) = (1 − ρ∞)·exp(−t/τ) + ρ∞` to the
class's median curve (τ is the decay time, how fast coherence fades as the
gap grows), and the medians of the data set's own per-pixel ρ∞, τ and fit
error (RMSE). `clearing_contrast` subtracts the control from the 2020
clearings.

To rebuild the files (reads parts of public cloud-optimised GeoTIFF map
files over the web; no sign-in):

```bash
make public-coherence        # all thirteen tiles, the transfer test and the summary, about an hour
uv run understory-public-coherence amazon-para   # one site
```

## Findings

Mean coherence of images 12 days apart (in brackets, the share of cells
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
Sierra Madre site has only 32 cells cleared in 2020, too few to compare.

1. **Clearing raises C-band coherence; it does not lower it.** At all
   three sites with enough clearings, cells cleared in 2020 are more
   coherent than the control by the end of the year, at every gap from 6
   to 48 days.
2. **The control looks like untouched forest.** Places cleared two years
   later have the same coherence as forest never cleared. So the
   difference comes from the clearing, not from the kind of place where
   clearing happens.
3. **At C-band, closed forest sits at the lowest value the measurement can
   show (the "floor") after 12 days in the growing season.** Mean 12-day
   coherence over trees is 0.04–0.05 in Pará all year, and 0.07–0.08 in
   Oregon and Virginia in summer. The data set's per-pixel decay time τ
   has a median of 1.3–2.1 days in Pará, about 3 days in Oregon, and
   2.9–5.7 days in Virginia. Values under the 6-day shortest gap come from
   extending the fitted curve, not from measurement.
4. **Deciduous forest with no leaves is coherent.** Virginia forest
   reaches a mean of 0.27 at 12 days in December–February, against 0.07 in
   summer. A fixed forest baseline would mistake the season for a change.
5. **In Pará the timing matches the clearing season.** The difference is
   zero in December–February and grows through June–November, when most
   clearing there happens. In Oregon the difference already shows in
   December–February. Hansen puts a loss in the year Landsat first sees
   it, so harvests in late 2019 and patch edges near older clear-cuts can
   land in the 2020 group.

## Can a detector find them?

Each JSON file's `detection` block scores how well one 12-day coherence
value per cell separates the 2020 clearings from forest. There are two
scores. `level` is the season's coherence itself, with one fixed threshold
(cut-off) for all forest. `change` is that season minus the same cell's
December–February value, taken before most 2020 clearing. False alarms are
counted on every stable-forest cell. The threshold is set so that 1 % of
them, or 0.1 %, are flagged.

AUC is a 0-to-1 score of how well clearings rank above stable forest (0.5
is guessing, 1 is perfect). Recall is the share of real clearings flagged.
12-day coherence, September–November 2020, `level` score:

| Site | AUC vs stable forest | Recall at 1 % false alarms | Recall at 0.1 % |
|---|---|---|---|
| Pará | 0.97 | 86 % (threshold 0.07) | 62 % (0.10) |
| Oregon Coast Range | 0.97 | 72 % (0.13) | 26 % (0.24) |
| Virginia | 0.96 | 66 % (0.22) | 23 % (0.34) |

Coherence is stored in steps of 0.01, so many stable-forest cells have
exactly the threshold value. These tied cells are counted in the share
that makes the false-alarm rate exactly the target
(`understory_core.thresholds`). Before December 19, 2026 they were never
flagged, so this study ran at 0.39–0.84 % and understated recall by 3–5
points at 1 %.

6. **By the end of the clearing year, real C-band coherence separates most
   2020 clearings from standing forest.** AUC is 0.96–0.97 at all three
   sites. It is just as good (0.96–0.97) against the cleared-later
   control, so the method sees the clearing, not the kind of place.
7. **Earlier in the year it is much weaker.** In June–August, AUC falls to
   0.85–0.87 and recall at 1 % false alarms to 45–54 %. Part of the reason
   is likely that many cells marked as cleared in 2020 had not been
   cleared yet.
8. **Comparing a cell with its own winter value does not help.** In Pará
   the `change` score costs a little (AUC 0.94 against 0.97 for `level`).
   In Oregon (0.77) and Virginia (0.85) it costs a lot: winter coherence varies from
   cell to cell (and Virginia's leafless winter is itself high), so
   subtracting it adds noise. A better baseline would be the same season a
   year earlier, which this one-year data set does not have.

### Partly cleared cells

The cells above are at least half cleared. `detection.by_loss_share`
keeps the same threshold (1 % of stable forest flagged) and counts how
many closed-forest cells are found, grouped by how much of each cell
Hansen records as lost in 2020 (September–November, 12-day coherence):

| Share of cell cleared | Pará | Oregon | Virginia |
|---|---|---|---|
| 75–100 % | 89 % | 78 % | 75 % |
| 50–75 % | 40 % | 36 % | 30 % |
| 30–50 % | 29 % | 23 % | 15 % |
| 15–30 % | 21 % | 16 % | 8 % |
| 5–15 % | 19 % | 10 % | 3 % |

False alarms are 1 % at each site. Each group has at least 1,100 cells.

9. **The signal comes from cells that are almost fully cleared.** Recall
   falls from 75–89 % for cells 75–100 % cleared to 30–40 % for cells
   50–75 % cleared. A cell 30–50 % cleared (a median of 0.2–0.3 ha lost)
   is found 15–29 % of the time, and smaller losses less often. Selective
   logging (taking only some trees) and small gaps inside a cell mostly
   cannot be seen in a ~90 m seasonal C-band summary.
10. **Partly cleared cells are still found well above chance in Pará and
    Oregon** (10–29 % against a 1 % false-alarm rate). Some of this may
    come from cleared cells next door, because coherence was worked out
    over windows of up to 7 × 7 cells. This data set cannot tell the two
    apart.

### Coherence against backscatter

Most radar clearing alerts use backscatter (how much of the signal bounces
back), mainly the drop in the cross-polarised (VH) part when the tree
canopy goes. The same data set has seasonal VH and VV backscatter
(terrain-flattened γ0, dB), so `backscatter_fusion` compares the two on
the same cells and labels. Each set of inputs is fitted the same way (a
class-balanced logistic regression, a simple statistical model, on the
season and the winter baseline). It is fitted on one half of the tile and
scored on the other half, then the other way round, because cells next to
each other are alike.

September–November, recall at 1 % false alarms on the half not used for
fitting (east half / west half):

| Site | Coherence | Backscatter (VH + VV) | Both |
|---|---|---|---|
| Pará | 79 % / 88 % | 92 % / 92 % | 92 % / 96 % |
| Oregon Coast Range | 67 % / 82 % | 37 % / 40 % | 69 % / 84 % |
| Virginia | 77 % / 66 % | 63 % / 64 % | 80 % / 77 % |

AUC on the same halves: Pará 0.96–0.97 / 0.98 / 0.99; Oregon 0.97–0.98 /
0.84–0.88 / 0.97–0.98; Virginia 0.95–0.97 / 0.93–0.94 / 0.97–0.98
(coherence / backscatter / both).

11. **Which signal works depends on the forest.** In Pará the VH drop
    since winter, used alone and without fitting, separates the clearings
    as well as coherence does (AUC 0.97–0.98). In the Oregon conifer
    forest it does not (AUC 0.74–0.79), and coherence finds about twice as
    many clearings at the same false-alarm rate.
12. **Using both is never worse.** In all 12 season-and-half cases (June–
    August and September–November, two halves, three sites), the combined
    model has the highest AUC. Its recall at 1 % false alarms is the
    highest or within half a point of it.

### Does a fitted model carry to another forest?

`transfer-fall.json` and `transfer-summer.json` (from
`understory-public-transfer`) fit the same models at one or two sites and
test them at the third. Two thresholds are scored. **Local** is set on the
test site's own stable forest (possible wherever a forest map exists).
**Carried** is the one that gave 1 % false alarms where the model was
fitted.

September–November, model fitted on the other two sites together:

| Test site | Coherence AUC | Recall, local threshold | False alarms, carried threshold | Both: AUC / recall / false alarms |
|---|---|---|---|---|
| Pará | 0.97 | 86 % | 0.02 % | 0.98 / 90 % / 0.07 % |
| Oregon Coast Range | 0.92 | 75 % | 0.8 % | 0.94 / 71 % / 1.1 % |
| Virginia | 0.96 | 72 % | 21 % | 0.96 / 78 % / 22 % |

13. **The ranking carries over; the threshold does not.** A coherence
    model fitted elsewhere ranks clearings at AUC 0.92–0.97. With a
    threshold set on the new site's stable forest it finds 62–86 % of
    clearings (fits on one site and on two together), about what a model
    fitted at that site finds. Carrying the threshold over instead gives
    anywhere from 0.01 % to 90 % false alarms: a coherence threshold from
    Pará flags 24 % of Oregon's stable forest and 90 % of Virginia's.
14. **Backscatter carries over less well.** Its AUC at a new site is
    0.75–0.95, lowest in Oregon (0.75–0.78). A combined model fitted in
    Pará or Virginia scores lower in Oregon (AUC 0.93–0.94) than a
    coherence-only model fitted at the same place (0.97).
15. **June–August is weaker everywhere** (AUC 0.83–0.90 for coherence and
    for the combination), with the same pattern.

What a 1 % false-alarm rate means on the ground: about 10 km² of false
alarms for every 1,000 km² of standing forest, each season. For a
monitoring service that is still too many to give to a person without a
second filter (the change lasting over several pairs, a minimum size, or
a second sensor).

### Twelve forests

Nine more tiles (1° × 1° squares) went through the same analysis: Riau
and Central Kalimantan (Indonesia), the Congo basin (DR Congo),
Chiquitania (Bolivia), Alberta and Sweden (boreal, far-north forest),
Georgia (pine), and Mosquitia (Honduras) and Petén (Guatemala).
`understory-public-summary` writes the table across sites to
`summary.json`; section 4.8 of the whitepaper prints it.

16. **Full clearing is found almost everywhere it happens.** Sep–Nov AUC
    is 0.92–0.98 at seven of twelve sites (Alberta, Pará, Oregon,
    Virginia, Sweden, Central Kalimantan, Chiquitania).
17. **The best measurement depends on the kind of disturbance.** In
    Chiquitania a fitted backscatter model finds 83 % of 2020 clearings at
    1 % false alarms and a coherence model 34 %; in Sweden it is 6 % and
    55 %.
18. **Central American clearings fade within the year.** In Mosquitia,
    2020 clearings average 0.17 coherence in Jun–Aug and 0.10 in Sep–Nov,
    against 0.06 for stable forest. The best AUC is in Jun–Aug (0.87 in
    Mosquitia, 0.79 in Petén) and falls to 0.75 and 0.62 by Sep–Nov.
19. **Riau's 2020 loss was already disturbed in Dec 2019–Feb 2020**
    (coherence 0.09 against 0.04 for stable forest), so Hansen's year of
    loss is likely late for many cells.
20. **The Congo basin site is a failure case.** Cells Hansen records as
    75–100 % cleared in 2020 are found 8 % of the time at 1 % false
    alarms; the best season reaches AUC 0.73.
21. **Training on many forests helps set the threshold but does not
    remove the need to set it locally.** Fitted on the other eleven
    sites, a coherence threshold set for 1 % false alarms gives 0–13 % at
    a new site in Sep–Nov; fitted on one other site, 0–93 %
    (`transfer-all-fall.json`).

### Reading along lines

`line-reading.json` (`understory-line-reading`) scores every cell three
ways at each site's best season: the cell alone, the mean of the 3 × 3
cells around it, and the best line of 5 cells through it. It holds each
score to exactly 1 % false alarms on stable forest (tied cells counted in
proportion) and splits cells 5–30 % cleared by the loss around them.

22. **Reading along lines is no better than a plain average.** Over the
    eleven sites with at least 50 such cells, cells 5–30 % cleared on a
    thin line of loss (2,748 cells) are found 8.9 % of the time one at a
    time, 11.0 % with a 3 × 3 mean and 10.6 % with the best 5-cell line.
    For cells 75–100 % cleared, recall drops from 55.8 % to 54.0 % and
    48.2 %. The line clearly helps only in the Congo basin (5 % to 22 %,
    179 cells) and Georgia (6 % to 12 %, 78 cells), and it halves recall
    in Oregon and Sweden. At ~90 m the cell size is the limit.

### Watching every season

`season-watch.json` (`understory-season-watch`) ranks each season's
12-day coherence against that season's own stable forest. It compares the
Sep–Nov rank with a watch over Mar–Nov, which keeps each cell's highest
rank across seasons. Both are held to exactly 1 % false alarms.

23. **Watching every season doubles recall where loss is seasonal or
    small.** All 2020 clearings: Mosquitia 11 % to 24 %, Petén 5 % to
    11 %, Riau 30 % to 57 %, the Congo basin 6 % to 23 %, Chiquitania
    27 % to 34 %. At the seven sites where Sep–Nov is already the best
    season, it costs 0–8 points (Sweden 53 % to 45 %). Mean over twelve
    sites: 44 % at year end, 48 % with the watch, 48 % for the best single
    season picked after the fact.

### Setting a threshold locally

`local-calibration.json` (`understory-local-calibration`) sets the 1 %
threshold from a sample of stable forest (200 draws per sampling design)
and measures the false alarms it gives over all of the site's stable
forest.

24. **Spread the sample out; do not take one block.** 850–1,600 stable
    cells drawn at random across the tile land within 0.5–2 % false
    alarms in 96–100 % of draws at every site. A single 7–14 km² block of
    mostly stable forest gives a median of 3–11 % at nine sites, and a
    130–220 km² block barely helps. Under one threshold for the whole
    tile, stable cells within two cells of any Hansen loss since 2001 are
    flagged 1.1–3.2 % of the time, against 0–0.4 % beyond ten cells, at
    eight sites. Virginia and the Congo basin show no such pattern.

### A stricter threshold next to old clearings

`edge-threshold.json` (`understory-edge-threshold`) compares one 1 %
threshold with a separate 1 % threshold for each band of distance to
Hansen loss from 2001–2019 (within 2, 2–5, 5–10 and beyond 10 cells), at
each site's best season.

25. **Splitting the threshold loses clearings.** It finds 1–7 points
    fewer 2020 clearings at seven sites (Chiquitania 27 % to 20 %, Petén
    13 % to 10 %) and changes recall by less than 1.5 points at the other
    five. 34–93 % of 2020 clearings lie within two cells of earlier loss,
    1.8 to 12 times the share of stable forest there at six sites. So the
    stricter band is where most new clearing is.

### How much new clearing lies next to old

`frontier.json` (`understory-frontier`) uses Hansen labels only. For bands
1–20 cells wide around all loss before a target year, it reports the share
of that year's clearing inside the band and the share of standing forest
the band covers (weighted by area), for 2020 and again for 2021.

26. **Where small farmers clear in rotation, new clearing clusters next to
    old; in managed forest it does not.** At the Congo basin site, 90 % of
    each year's clearing lies within one cell of earlier loss, in 12 % of
    the standing forest (2020 and 2021 alike). On the Pará, Chiquitania,
    Mosquitia and Petén frontiers (where farmland is spreading into
    forest), covering 90 % of clearing needs a band spanning 47–87 % of
    the forest. In Sweden, Alberta, Georgia, Riau and Central Kalimantan
    it needs 83–98 %.

### A threshold set next door

`held-out.json` (`understory-held-out`) splits each tile into east and
west halves. It sets the year-end threshold and the season watch from
1,000 random stable cells in one half (50 draws) and scores the other
half, both ways round.

27. **Thresholds carry 50 km at half the sites.** Oregon, Virginia, Riau,
    Central Kalimantan, the Congo basin and Sweden stay at 0.5–2.1 % false
    alarms against a 1 % target in both directions. Pará, Chiquitania,
    Alberta, Georgia, Mosquitia and Petén reach 2.5–8.2 % in one
    direction, mostly when the threshold comes from the half with less
    forest near earlier loss. The season watch still raises recall from
    32 % to 61 % in Riau and from 6 % to 24 % in the Congo basin.

### Fixing the threshold for the watched forest

`matched-calibration.json` (`understory-matched-calibration`) repeats the
east–west splits with three fixes that need no labels: a sample matched to
the watched half's share of forest near old loss; the plain threshold
shifted by each season's trimmed mean (the average after dropping extreme
values); and a threshold set on the watched forest itself.

28. **Only the threshold set on the watched forest itself holds.**
    Matching and shifting leave the worst-direction false alarms at
    1.1–6.4 % (Petén improves; the Congo basin gets worse when shifted).
    The self-set threshold stays at 0.0–1.0 % at every site but lowers
    mean recall from 46 % to 29 %, because the year's clearings are inside
    its sample.

### A self-set watch that drops what it already flagged

`sequential-calibration.json` (`understory-sequential-calibration`) sets
each season's threshold on forest still standing at the end of 2019,
using a third of a 1 % yearly budget, with and without first dropping
cells flagged in earlier seasons.

29. **Dropping already-flagged cells helps, but labels help more.** Mean
    recall rises from 20 % to 28 %, the same as the self-set year-end
    value, against 48 % for a watch set on labelled stable forest. False
    alarms stay at 0.19–0.93 %, under budget, most of all where forest is
    being cleared fast.
30. **Coherence and backscatter watched together find what each misses.**
    Ranking each season's VV coherence and VH backscatter drop against
    stable forest, and keeping each cell's highest rank, raises mean
    recall at 1 % false alarms from 48 % (coherence watch) to 56 %. The
    Congo basin site goes from 23 % to 61 %, while forest cleared there
    only in later years is flagged 1.3 % of the time. Managed conifer
    forest loses 10–11 points (`two-signal-watch.json`).
31. **The second signal's gain holds on forest it never saw.** On
    held-out halves, the two-signal watch raises mean recall from 51 % to
    60 % with a borrowed threshold and from 28 % to 34 % with a self-set
    one. The self-set watch keeps false alarms at 0.2–1.1 % at all twelve
    sites, and the Congo basin is found 61 % of the time with no labels.
    Borrowed thresholds still overshoot (`two-signal-held-out.json`).
32. **The two no-label gains add up.** A self-set season watch over
    coherence and the VH drop that also drops cells already flagged finds
    33 % of 2020 clearings on average, against 20 % for a plain self-set
    coherence watch, 28 % with dropping alone and 25 % with the second
    signal alone. False alarms stay at 0.16–0.85 %
    (`two-signal-sequential.json`).
33. **A third signal adds little on average.** Adding the VV backscatter
    drop to the two-signal watch moves mean recall from 56.5 % to 57.0 %:
    up 10 points in Riau and 7 in the Congo basin, down 2–4 in Oregon,
    Georgia and Alberta (`two-signal-watch.json`, `three watch`).
34. **Where the watch misses, the forest is mostly still standing.** Loss
    cells that WorldCover maps as grassland, cropland or shrubland in 2020
    are found 69–99 % of the time at nine of the ten sites with enough of
    them (Riau 48 %). In Petén, 89 % of 2020 loss is still mapped as tree
    cover and 13 % of it is found. Patches of 100+ cells hold 47 % of the
    loss and are found 10 % of the time, and almost none of it looked
    open before the year began. Large fires in the tile's reserve that
    spring are the likely cause, but this was not measured
    (`miss-anatomy.json`). WorldCover 2021 still maps 93–99 % of 2020 loss
    as tree cover in Pará and Sweden, so this label is weak evidence that
    forest stands. Within Petén it keeps 90 % of missed loss as tree cover
    against 46 % of found loss (`tree cover 2020, still tree cover 2021`).
35. **In Riau a third of 2020 loss was open before 2020 began.** 37 % of
    it is more coherent, or darker in VH, in Dec–Feb than 99 % of stable
    forest, against 1 % of forest cut in 2022–2023. The watch finds 12 %
    of that part and 61 % of the rest. Alberta has an early part just as
    large (36 %) and finds 75 % of both. At the managed-forest sites,
    early cuts are found more often (`opened early, either signal`).
36. **How long a clearing stays visible depends on land use.** Each
    Hansen loss year from 2001 to 2023 is scored in the same 2019–2020
    winter images ("open" means more coherent or darker in VH than 99 % of
    stable forest; about 2 % by chance). Land cleared before 2019 reads
    open 1–7 % of the time in Mosquitia and the Congo basin, and 55–61 %
    for 2001–2010 in Pará and Chiquitania. In Oregon, Alberta, Virginia
    and Georgia it reads open 56–77 % for 2011–2015 and falls to 12–39 %
    for 2001–2010. Forest cut in 2021–2023 reads open 0–3 % (Virginia
    7 %). Petén's old clearings behave like pasture (51 % for 2001–2010),
    while its 2020 loss reads open 22 % of the time in summer
    (`clearing-persistence.json`).
37. **Across a whole tile, few alerts are on 2020 loss unless a forest
    mask is used.** (A forest mask is a map that limits the watch to
    forest.) With the two-signal watch's threshold (1 % false alarms on
    stable forest) applied to every cell, 3–14 % of alerts fall on 2020
    loss at eleven sites (Congo basin 37 %). Old clearings take 16–65 %,
    and land that was not forest in 2000 takes 18–69 %. A forest mask
    (70 %+ cover in 2000, at most a tenth lost 2001–2019) raises that to
    40–73 % with no 2020 clearing lost, but drops 84 % of the Congo
    basin's alerts on 2020 loss: land cleared again after resting as
    fallow. Dropping cells open in Dec–Feb, with no map, raises it to
    7–41 % (`alert-anatomy.json`). Watching forest in 2000 and dropping
    cells open in Dec–Feb keeps regrown fallow: in the Congo basin it
    keeps 97 % of the alerts on 2020 loss at a 38 % share, and elsewhere
    46–90 % at 14–50 %.
38. **One year of radar dates managed-forest harvests to 2–3 years.** A
    straight-line fit of the Hansen loss year on seasonal coherence, VH
    and VV, fitted on the west half of each tile and tested on the east,
    separates 2016–2019 cuts from 2001–2010 cuts with AUC 0.83–0.98 in
    Oregon, Alberta, Virginia, Sweden and Georgia. It dates 48–67 % of
    cuts within 3 years, against 33–40 % for the median guess. At the
    seven tropical and frontier sites it is no better than the guess
    (`harvest-age.json`).
39. **A minimum patch size helps at seven sites and hurts at five.**
    Keeping only alerts in groups of 4–8 touching cells (about 3–6 ha),
    with the threshold lowered to hold 1 % false alarms on stable forest,
    finds 2–14 points more 2020 clearing in Riau, Virginia, Oregon,
    Kalimantan, Georgia, Alberta and Pará, and 1–11 points less in
    Chiquitania, Petén, Sweden, Mosquitia and the Congo basin. It helps
    where a 4-cell minimum removes 27–59 % of stable-forest false alarms
    at the plain threshold. It does not help where it removes 8–22 %, or
    where clearings are tiny (Congo basin) (`patch-filter.json`).
40. **A model does not sort alerts better than the winter rule.** A
    straight-line fit of "has 2020 loss" on twelve seasonal scores
    (coherence, VH, VV against stable forest), trained on the other
    eleven sites, separates alerts on 2020 loss from alerts on old open
    land with AUC 0.69–0.93 (Congo basin 0.56). At the same recall as the
    rule "drop cells open in Dec–Feb", it keeps a share of new loss within
    4 points of the rule at ten sites. Trained on the west half of the
    same tile, it is 5–32 points better at eight (`alert-sorting.json`).
41. **At ~90 m, the Congo basin's clearing mostly does not fill a cell.**
    Grouping Hansen's ~30 m 2020 loss into square cells of 83–111 m, the
    share of loss area in cells at least half lost is 70–90 % at nine
    sites (62–70 % in Kalimantan and Mosquitia), but 31–41 % in the Congo
    basin. At 56 m it is 88–97 %, and 76 % in the Congo basin
    (`cell-size.json`).
42. **Counted by loss area, the watch finds less than by cell.** Weighting
    each cell by its 2020 loss share, the watch at 1 % false alarms flags
    23–82 % of each site's loss area, 5–14 points below its cell recall at
    ten sites. It flags 10–58 % of the loss in cells less than half lost
    (`loss-area.json`).
43. **One ring around each alert finds more of the clearing edges.**
    Flagging cells that touch an alert at a looser threshold, with the
    strict one raised to keep 1 % false alarms, finds 1–10 more points of
    loss area at nine sites and loses 4–9 in Oregon, Sweden and Petén.
    Classic hysteresis (letting alerts grow through all touching cells
    above the looser threshold) cannot hold the rate at eight sites
    (`grow-alerts.json`).
44. **Labels on half a tile pick the clean-up step for the other half.**
    Choosing among no step, a 4-cell minimum and a one-cell ring on one
    half gains 3.9 points of the other half's loss area on average and
    never loses more than 1.0. Always using the ring gains 2.4 and can
    lose 16.7 (`clean-up-choice.json`).
45. **Without labels, the clean-up step cannot yet be chosen safely.** A
    rule based on the share of top-1 % alerts that are lone cells, with
    its cut-off tuned on the other sites, gains 3.1 points of loss area on
    average (patch filter alone 2.6) and loses up to 10.9 (Sweden). Only
    the Congo basin stands out, at 31–48 % lone cells
    (`label-free-choice.json`).
46. **Twelve days is the right gap at C-band.** Sep–Nov coherence at 12
    days finds the most 2020 clearings at 1 % false alarms, or comes
    within 2 points, at ten of twelve sites. 24 days finds 4–36 points
    less at eight, and 6 days loses to 12 on the same cells at three of
    five. The fitted decay time finds 40 % in Riau against 30 %
    (`repeat-interval.json`).
47. **Ranges from 9 km blocks are 2–17 times the naive ones.** A block
    bootstrap (re-running the numbers many times on random 9 km squares
    of the map) of recall at 1 % false alarms gives, for the two-signal
    watch, 36–72 % in Central Kalimantan and 58–65 % in the Congo basin.
    The range of its gain over year-end coherence does not include zero
    at six sites (nor does the range of its loss at two), but it does at
    Virginia, Kalimantan, Alberta and Georgia (`block-bootstrap.json`).
48. **The fitted decay time helps where clearing is total.** Adding each
    growing season's τ to the two-signal watch, with the threshold reset
    to hold 1 % false alarms, gains 1–25 points at six sites (Riau 43 % to
    68 %, its 9 km range clear of zero) and loses 1–3 at five
    (the Congo basin, Chiquitania, Alberta, Mosquitia, Petén); mean recall goes from 56 %
    to 59 % (`decay-signal.json`).
49. **Labels on half a tile cannot choose the signals.** Choosing among
    the seven sets of coherence, VH drop and τ on one half of each tile
    and scoring on the other does no better than using all three: both
    find 60 % on average over 24 trials. The halves agree at four sites,
    and a bad choice can cost 9–12 points (`signal-choice.json`).
50. **Gate 4 fails at seven of twelve sites at C-band.** The project's own
    prior fit and gate, run on each season's 6–48-day medians with
    WorldCover classes, find 83–99 % of tropical moist stable forest at
    the floor on the shortest pair. Only Alberta and Sweden pass for the
    whole year. Forest decay times that can be measured are 19–29 days
    (Alberta, and the Chiquitania's dry season) or 46–56 (Sweden's summer
    and autumn, leafless temperate forest). Prior sets per site are in `priors/c-band-gssic-2020/`
    (`cband-priors.json`).
51. **Coherence adds to a backscatter watch at nine of twelve sites.**
    With 9 km block-bootstrap ranges on the paired gain, adding 12-day
    coherence to the VH-drop watch finds 2–28 points more at nine sites,
    none at two, and 6 fewer in Petén. Watching every season holds up at
    four sites, is undecided at five and costs 1–12 points in Pará,
    Oregon and Sweden (`finding-ranges.json`).
52. **At 1 % false alarms, about half the alerts are false.** Reading the
    two-signal watch at 0.3 %, 0.1 % and 0.03 % false alarms, with 9 km
    ranges: at 0.1 %, mean recall falls from 56 % to 34 % and the median
    share of alerts on 2020 clearing rises from 54 % to 86 %. Seven sites
    keep 59–87 % of their recall; Oregon, Sweden, Mosquitia and Petén keep
    17–32 %, and Georgia 40 % (`operating-points.json`).
53. **A stricter rate does not replace a forest mask.** Flagging every
    cell of each tile at the same four rates: with no mask, the share of
    alerts on 2020 loss stays at 2–16 % at nine sites at 0.1 % (Pará 10 %
    at every rate). Inside the section 4.22 mask it rises from 51–79 % at
    1 % to 72–96 % at 0.1 % (`tile-alert-rates.json`).
54. **A watch with no labels cannot be made stricter by lowering its
    budget.** The section 4.19 self-set two-signal watch at yearly budgets
    of 1 %, 0.3 %, 0.1 % and 0.03 %: at 1 % its false alarms on stable
    forest are 0.16–0.85 %, and at 0.1 % its mean recall is 6 % against
    34 % for the labelled watch. The budget caps the number of alerts and
    is spent on the year's clearing first (`self-set-rates.json`).
55. **Last year's clearing sets the budget's recall, not its false
    alarms.** The same watch, with the target plus 2019's clearing share:
    at a 1 % target, mean recall rises from 33 % to 57 % and false alarms
    on stable forest to 1.06–3.6 % at nine sites; at 0.1 % they are 2–29
    times the target (`forecast-budget.json`).
56. **A strict rate needs more labelled forest.** Drawing 250–16,000
    stable cells to rank and set the threshold of the two-signal watch,
    100 times for each sample size: 1,000 cells hold 1 % and 16,000 hold
    0.1 % within a factor of two in 93–100 % of draws at every site;
    1,000 cells at 0.1 % give 3.6–4.6 times the target
    (`label-budget.json`).
57. **Labels from last year's forest map include this year's clearing.**
    Setting the watch's threshold on 16,000 cells of forest standing at
    the end of 2019: mean recall falls from 57 % to 31 % at 1 % and from
    35 % to 6 % at 0.1 %, compared with clean labels. Raising the rate by
    2019's clearing brings recall to 44 % with false alarms of 0.26–3.0 %
    (`standing-labels.json`).
58. **Labels far from old clearing are clean but quiet.** Drawing the
    16,000 labels at least 3 cells from 2001–2019 loss raises mean recall
    at 0.1 % from 6 % to 12 % (35 % with clean labels). At 10 or more
    cells the labels hold almost no 2020 clearing, but false alarms are
    0.3–55 times the target (`distant-labels.json`).
59. **Checking the top of the labels is enough.** Ranking 16,000 labels
    from last year's forest and dropping cells visibly cleared among the
    top 1,024 brings mean recall at 0.1 % from 6 % to 31 % (35 % with
    clean labels), with false alarms 0.7–1.2 times the target. At 1 %,
    the top 640 give 54 % against 56 % (`label-audit.json`).
60. **A rough eye is enough for the label check.** At 0.1 %, a checker
    who can only spot cells three-quarters cleared keeps a mean recall of
    26 %, against 31 % for one who can spot a quarter cleared, 34 % with
    clean labels and 6 % unchecked (`audit-sensitivity.json`).
61. Removed on December 16, 2026: it relied on simulated cloud.
    Finding 80 measures real cloud.
62. Removed on December 16, 2026: it relied on simulated cloud.
63. **False alarms are a weak, short-term warning at some sites.** Forest
    flagged at 1 % in 2020 is cleared in 2021 1.5–4.7 times as often as
    unflagged forest the same distance from old clearing in Pará, Riau,
    Central Kalimantan, the Congo basin, Alberta and Sweden, and 0.1–0.2
    times as often in Georgia, the Mosquitia and Petén. The watch flags
    0.1–5.2 % of 2021's clearing. At those sites 57–87 % of the flagged
    forest cut in 2021 was first flagged in September–November, against
    17–28 % of false alarms that stay false (`later-clearing.json`).
64. **Hansen's dating lag matters at a strict rate where clearing is
    fast.** (Hansen can record a clearing in the year after it happened.)
    Scored against forest standing at the end of 2020, as a one-year check
    would be, false alarms are 0.9–1.6 times the target. Counting fall
    alerts on forest Hansen dates to 2021 as hits takes Riau from 1.62 to
    1.22 and Alberta from 1.20 to 0.99 times the target at 0.1 %, and
    moves the other sites by 0.1 or less. 57–98 % of the false alarms are
    on forest with no loss through 2023 (`dating-lag.json`).
65. **False alarms crowd into a few square kilometres.** At eleven sites,
    half of the 1 % false alarms sit in 1.3–6.2 % of the 1 km forest
    blocks, 2.3–8.7 times fewer blocks than chance would give. At 0.1 %,
    half sit in 8–75 blocks. The Congo basin's are spread almost as
    chance would spread them (1.2–1.3 times)
    (`false-alarm-hotspots.json`).
66. **Many false alarms are where the two forest maps disagree.** In
    Petén, the Mosquitia, the Chiquitania and Central Kalimantan, 16–70 %
    of the 1 % false alarms sit on Hansen stable forest that WorldCover
    2020 maps as open, against 0.4–5.2 % of the stable forest. Setting the
    threshold on forest both maps agree on takes Petén's recall at 1 %
    from 20 % to 33 % and the Mosquitia's from 40 % to 49 %
    (`hotspot-cover.json`).
67. **A map from the same year is the wrong mask for a watch.** Running
    the no-label watch of section 4.19 only on forest that WorldCover 2020
    also maps as tree cover drops 29–61 % of the 2020 clearings in Riau,
    Central Kalimantan, the Chiquitania and Alberta, and cuts recall in
    the Chiquitania from 52 % to 17 %. Petén and the Mosquitia get about a
    fifth fewer false alarms at the same recall
    (`agreed-forest-watch.json`).
68. **The radar's own winter images make a safer mask.** Dropping the 3 %
    of forest that looked most open in winter VH and 12-day coherence cuts
    the no-label watch's false alarms by 15–24 % in Petén, the Mosquitia,
    the Chiquitania and Pará, raises recall by 1–4 points and drops at
    most 6 % of their 2020 clearings. In Alberta it drops 32 % and costs
    6 points (`radar-forest-mask.json`).
69. **The radar alone gives no warning.** Dropped cells sit next to the
    watch's flags 9–11 times as often as kept forest, both in the
    Chiquitania, where the mask helps, and in Alberta, where it hurts.
    The rank correlation with the labelled answer is −0.06, close to no
    link (`mask-warning.json`).
70. **About 200 labelled clearings decide the mask.** Choosing the winter
    mask when it finds more of a random 200 of the 2020 clearings makes
    the same choice as the full labels in at least 90 % of draws at ten
    sites. Pará and Central Kalimantan, where the mask moves recall by
    about a point, stay close calls (`mask-label-check.json`).
71. **Open woodland needs its own watch.** Woodland with 30–70 % tree
    cover holds 6–27 % of the 2020 clearing at nine sites. Watched with
    its own 1 % budget, its false alarms are 0.6–1.1 % and its mean recall
    16 %, against 31 % for forest. Pooled with forest, woodland false
    alarms reach 1.1–18 % and forest recall falls by up to 11 points
    (`woodland-watch.json`).
72. **Terrain moves the false alarms, not the recall.** With one
    threshold, forest on slopes has 1.8–5.8 times the false-alarm rate of
    level ground at six sites (Petén 5.8 times on ground tilted toward
    the radar). A threshold for each slope class moves recall by −1.2 to
    +0.5 points (`terrain-watch.json`).
73. **Most false alarms last as long as clearings.** At the top-5 %
    level, a later 2020 season confirms 88–100 % of spring and summer
    alerts on clearing and 73–100 % of false alarms at eleven sites. At
    the top-1 % level, keeping confirmed alerts and fall alerts cuts false
    alarms by 75 % in Pará and 67 % in Alberta for a point of recall, and
    costs the Congo basin 20 points (`confirm-watch.json`).
74. **The decay time grades alerts at eight sites.** Splitting each
    site's alerts at their median VV decay time τ, from the season the
    alert was raised, gives a high grade that is 71–98 % clearing against
    31–79 % for the low grade. The high grade holds 53–71 % of found
    clearings and 6–35 % of false alarms. It fails in the Congo basin,
    Petén, the Mosquitia and the Chiquitania (`decay-grade.json`).
75. **The decay-time grade held at new sites.** At six tiles never used
    before, with predictions written down first, it worked in Finland
    (AUC 0.71) and Mississippi (0.73) and failed in Liberia (0.48), as
    predicted. Rondônia scored 0.69 against a pass mark of 0.70. The Chaco
    and Côte d'Ivoire tiles had too little forest to test
    (`decay-grade-new-sites.json`).
76. **The watch kept its promise at six more new tiles.** With
    predictions written down first, false alarms stayed at 0.47–0.94 %
    and mean recall was 31 % (Sabah 72 %, Madagascar 8 %). In the
    Cameroon and Madagascar tiles, where under a third of a percent of
    forest was cleared, 3 % of alerts are real. The decay grade held at
    five of six and failed in Mato Grosso (AUC 0.57)
    (`watch-new-sites.json`).
77. **Last year's loss map forecasts the share of real alerts.** Using the
    study sites' mean recall (33 %) and false-alarm rate (0.38 %) and the
    2019 cleared share of closed forest, the forecast calls whether most
    alerts are real at 19 of 23 tiles, with a mean miss of 14 points.
    Where under half a percent was cleared it forecast 3–28 % and the
    watch gave 3–10 % (`precision-forecast.json`).
78. **Fewer alerts, not a smaller map, make alerts worth reading.**
    Watching only forest within 2 cells of pre-2020 loss raises the real
    share (Congo basin 10 % to 70 %, Sabah 33 % to 63 %). But a watch over
    the whole forest, cut to the same number of alerts, comes within 3
    points or does better at 21 of 23 tiles with alerts (Congo 53 %, Sabah
    76 %). Recall falls, often by half (`edge-watch.json`).
79. **The decay grade picks better alerts, not just fewer.** Against a
    whole-forest watch cut to send as many alerts, the high-grade half is
    6–19 points more real at 11 of the 13 tiles where the grade works
    (Pará 98 % against 79 %) and finds more clearing at 12. Where the
    grade fails, the cut budget wins (Mato Grosso 66 % against 49 %), and
    in Sabah it wins by 8 points (`grade-vs-budget.json`).
80. **Real cloud barely affects the yearly label check.** Using 2020
    scene classes from Sentinel-2 (a camera satellite that cannot see
    through cloud; its scene class labels each pixel, for example as
    cloud or vegetation) over the twelve sites, at least 99.8 % of label
    cells had a clear look in each half of the year. The recall of the
    checker who spots a quarter cleared, at 0.1 %, moved by at most half a
    point. A clear look every month came for 2–23 % of label cells in the
    wet tropics and boreal forest (`cloud-audit.json`).
81. **Waiting for a clear camera image after an alert is a year-end
    problem.** A clear Sentinel-2 look came in the month after 83–100 % of
    spring and summer alerts at eleven of twelve sites, but after only 2 %
    of fall alerts in Sweden, 10 % in Alberta and 27 % in Riau
    (`optical-wait.json`).
82. **The alerts hidden by cloud are often the best ones.** Alerts with
    no clear Sentinel-2 look before the end of 2020 were on 2020 clearing
    99 % of the time in Pará, 100 % in Alberta and 92 % in Riau, against
    73 %, 79 % and 86 % for the visible ones. The decay-time grade scored
    0.88–0.95 on them in Oregon, Riau, Central Kalimantan and Sweden
    (`hidden-alerts.json`).
83. **Sentinel-2's scene class confirms alerts by a majority of looks,
    never by one.** 47–97 % of untouched forest got one "not vegetated"
    look in 2020. A majority of not-vegetated looks after the alert came
    for 66–90 % of alerts on clearing and 4–14 % of false alarms at six
    sites, and scored 0.92 in the Chiquitania, where the radar grade
    fails (`scene-check.json`).
84. **Radar and camera grade best together where both work.** The mean
    rank on decay time and not-vegetated share scored 0.87–0.95 in Pará,
    Oregon, Riau and Georgia, 0.03–0.07 above either alone, but cost 0.15
    in the Chiquitania, where the radar grade fails
    (`combined-grade.json`).
85. **Twenty-five checked alerts choose the grader.** Keeping whichever
    grade sorts 25 hand-checked alerts better lost at most 0.016 in AUC on
    average, against 0.15 for always combining (`grade-choice.json`).
86. **Hidden alerts get a clear look the next spring.** 97–100 % of the
    alerts with no clear 2020 look had one by June 2021. In Oregon, Sweden
    and Alberta, most looks on 75–94 % of those on clearing read not
    vegetated, against 0–14 % of false alarms, but in Pará's wet season
    one in 1,341 did (`next-year-look.json`).
87. **The camera check stays possible for a year in the north, not in the
    tropics.** On every clear look of 2021 the majority rule scored
    0.88–0.94 in five northern forests but 0.77 in Pará and 0.73 in the
    Chiquitania. Months picked without labels gained most in the
    Chiquitania and lost up to 0.13 elsewhere (`season-window.json`).
88. **Scene labels confirm clearings but cannot score false alarms.**
    Scored on Sentinel-2 scene labels from 2020 alone, the watch's
    precision (the share of alerts that are real) fell 15–82 points below
    its Hansen precision, because 19–99.6 % of Hansen clearing reads as
    standing forest in most looks. Recall was higher at 9 of 12 sites
    (`optical-labels.json`).
89. **Scene-class clearings that Hansen never records need a second
    source.** In Central Kalimantan, the Congo basin and Riau the radar
    alerts on them at 1 to 3.4 times its standing-forest rate, and they
    read green in 2021. In Pará, Oregon, the Chiquitania and the Mosquitia
    it alerts on 24–51 % of them (`disputed-clearing.json`).
90. **Section 4.73's gap holds under other labelling choices.** Across
    four month thresholds and two clearing rules, scene-label precision
    was 14.9–82.3 points below Hansen's in 64 of 66 site-and-setting pairs
    (`optical-label-sensitivity.json`).
91. **To Sentinel-2, the watch's false alarms look like closed canopy.**
    At eleven sites 0.1–6 % of them read open in 2020's scene class, while
    real clearings read open 25–57 % of the time where the scene class
    sees clearing well. False alarms off WorldCover tree cover are the
    exception (19–37 % open at six sites), but they are 4–28 % of the
    false alarms there (`false-alarm-looks.json`).

## What this means for the detector

The `v1-physics` detector in this repository at first scored only a
**loss** of coherence (`z = (γ_pred − γ_obs)/σ`: how far the measured
value falls below the predicted one, in units of noise). Where forest
coherence is already at the floor, as at C-band in all three forests in
summer, there is no loss left to see; the real sign of a clearing is a
**gain**. `v1-physics` 0.2.0 adds `direction: gain | both` for this. The
numbers above are for one seasonal summary, not for the detector itself.
The detector works pair by pair, where noise is higher, and adds
persistence and size filters, which lower false alarms.

## Limits

- **C-band, not L-band.** NISAR's L-band (24 cm) reaches further into the
  canopy and loses coherence more slowly over forest. These decay times
  are a lower bound for what NISAR will see, not an estimate of it.
  Whether forest coherence at L-band stays high enough for a loss
  detector to work at 12 days is the question NISAR data will answer.
  That data needs an Earthdata sign-in.
- **Seasonal medians, not single pairs.** Each value is the median of all
  pairs with that gap in a season. A single pair after a clearing may be
  more or less coherent than these numbers.
- **The year of loss, not the date.** Hansen gives only the year, so a
  season's value for the 2020 clearings mixes cells cleared before,
  during and after that season.
- **Neighbouring cells are alike.** Coherence was worked out with windows
  of up to 7 × 7 cells, so neighbouring cells are not independent; the
  cell counts overstate the number of independent samples.
- **Coherence is stored in steps of 0.01**, with a floor near 0.04 (at
  least 324 looks); means are given next to medians for that reason.
- **The fusion model is simple on purpose.** One logistic regression on
  six seasonal values. Findings 13-15 come from the first three sites;
  `transfer-all-*.json` holds all twelve.
- **Twelve scored sites, one year.** These are case studies picked by
  hand, not a global result.
- **Detection scores are per cell, on seasonal medians.** A cell counts as
  cleared when at least half of its 30 m pixels were lost in 2020. So
  partly cleared cells, and cells cleared in December 2020 (after the last
  season), are left out or count as misses. Recall on small or partial
  clearings will be lower.

## Sources and licences

Coherence: Kellndorfer, J., Cartus, O., Lavalle, M. et al. *Global seasonal
Sentinel-1 interferometric coherence and backscatter data set.* Sci Data 9,
73 (2022), CC BY 4.0. Land cover: Zanaga, D. et al. *ESA WorldCover 10 m
2020 v100* (2021), doi:10.5281/zenodo.5571936, CC BY 4.0. Forest loss:
Hansen, M. C. et al. *High-resolution global maps of 21st-century
forest cover change.* Science 342, 850–853 (2013), v1.11, CC BY 4.0.
