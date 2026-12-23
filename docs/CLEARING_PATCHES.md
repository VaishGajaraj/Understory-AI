# Which clearings a radar watch sees: size, distance to earlier loss, and timing

Researchers and reserve rangers study forest loss in Central America,
including loss that published work ties to drug trafficking. That work
treats each clearing as a "patch": a group of touching cleared map
squares. This note asks, using public data only: can a 2020 radar watch
supply the patch features that work uses?

A radar satellite sends microwaves down and records what bounces back,
so it sees through cloud. This note uses Sentinel-1, a free European radar
satellite. "The watch" checks each map square every season and flags it if
that season looks unusual against the winter before. The answer key is
Hansen: the University of Maryland's yearly map of tree loss, made from
camera (optical) satellite images.

## Why patches

Published studies of illegal forest loss work on patches, not single
pixels. Sesnie et al. (2017) grouped Hansen loss into patches in Honduras,
Guatemala and Nicaragua and sorted them on 15 measures of place and time.
The patches they tied to cocaine trafficking differed from the rest in
size, in when the loss happened and in how fast it went. They estimate
that trafficking could account for 15–30 % of yearly national forest loss in those
three countries in the decade before the study, and 30–60 % of the loss
inside protected areas. Tellman et al. (2020) link trafficking measures to
forest loss across 50 regions within countries. McSweeney et al. (2014)
describe how it happens: clearing for roads and landing strips, and
turning drug money into farmland and pasture.

Those features come from yearly optical loss maps. A radar watch could add
a date within the year and could see through cloud. This note checks which
patches the watch actually sees before anyone builds on it.

## What was measured

The study covers twelve tiles (squares of land 1° on a side). Each tile is
split into cells on the ~90 m GSSIC grid. A cell is about 0.8 ha in the
tropics, so a 20-cell patch is about 16 ha. Cells where Hansen marks most
of the cell as lost in 2020 (in land that was forest in 2000) were grouped
into patches of touching cells, counting diagonal neighbours (eight-way).
Patches are built from the whole clearing, so a clearing that crosses a
strip of earlier loss or of missing radar data stays one patch.

Detection is then measured only on a patch's "watched" cells: those with
at least 70 % tree canopy in 2000, no more than 5 % of the cell lost in
2001–2019, and radar data in every season. Every large patch at every tile
has watched cells. "Large" means 20 or more cells.

For each patch the note records:

- its size;
- the distance from its nearest cell to loss recorded in 2001–2019;
- how many of its watched cells were flagged by the cleaned 2020 watch
  (whitepaper section 4.19), whose cut-off is set so that 1 % of stable
  forest (forest the answer key says was not cut) is wrongly flagged per
  year;
- the earliest season in which it flagged any of them.

A patch counts as found if at least one watched cell was flagged.

A big patch has more cells, so it gets more chances to be found even if
each cell is equally likely to be flagged. To tell a real size effect
apart from this, the note adds two checks: the share of watched cells
flagged in each size band, and the share of large patches that would be
found if each cell were flagged independently at the site's overall
rate.

Results are reported per site and per size band only. The output has no
coordinates and no list of patches.

## Results

<!-- patch-table:start -->
| Site | 2020 patches | 20+ cell patches | Their share of 2020 clearing | 20+ found | 20+ found if cells were independent | Cells flagged: 1-cell patches | Cells flagged: 20+ patches | Found 20+ first seen in spring / summer / fall |
|---|---|---|---|---|---|---|---|---|
| Petén, Guatemala | 2,859 | 138 | 65 % | 49 % | 94 % | 9.3 % | 7.1 % | 49 % / 37 % / 15 % |
| Mosquitia, Honduras | 2,606 | 90 | 33 % | 94 % | >99 % | 8.8 % | 34 % | 53 % / 41 % / 5.9 % |
| Pará, Brazil | 1,199 | 87 | 88 % | 78 % | >99 % | 7.0 % | 29 % | 41 % / 34 % / 25 % |
| Chiquitania, Bolivia | 1,117 | 113 | 68 % | 87 % | 100 % | 21 % | 58 % | 38 % / 43 % / 19 % |
| Riau, Indonesia | 1,284 | 56 | 77 % | 59 % | 98 % | 15 % | 11 % | 58 % / 18 % / 24 % |
| Central Kalimantan, Indonesia | 1,566 | 39 | 56 % | 79 % | 100 % | 17 % | 66 % | 71 % / 23 % / 6.5 % |
| Congo basin, DRC | 1,498 | 1 | 1.0 % | 100 % | 100 % | 51 % | 59 % | – |
| Oregon, USA | 853 | 171 | 71 % | 95 % | 100 % | 16 % | 42 % | 49 % / 31 % / 20 % |
| Virginia, USA | 958 | 114 | 58 % | 98 % | 100 % | 14 % | 57 % | 54 % / 34 % / 12 % |
| Georgia, USA | 1,184 | 76 | 41 % | 79 % | >99 % | 10 % | 27 % | 42 % / 32 % / 27 % |
| Alberta, Canada | 406 | 144 | 89 % | 94 % | 100 % | 10 % | 39 % | 59 % / 24 % / 17 % |
| Boreal Sweden | 1,951 | 112 | 34 % | 75 % | >99 % | 4.5 % | 32 % | 57 % / 24 % / 19 % |
<!-- patch-table:end -->

Seasons are shown only where at least 10 large patches were found.

## What the results show

**Size matters per cell, not only by count, at nine of the twelve tiles.**
At those nine, a cell inside a 20+ cell patch is flagged 2.6–6.9 times as
often as a lone cleared cell (for example 29 % against 7.0 % at Pará and
34 % against 8.8 % at Mosquitia). Large patches hold 33–89 % of 2020
clearing at eleven tiles. The exception is the Congo basin at 1.0 %,
where clearing is small and scattered. The watch finds 75 % or more of
large patches at nine tiles.

**Detection comes in whole patches.** At every tile, fewer large patches
are found than independent cells would give (for example 78 % against
nearly 100 % at Pará). The watch tends to flag many cells of a clearing or
none of them. That is what a patch-level signal should do. It also means a
missed large patch is usually missed completely, not partly seen.

**Petén is the weak case, and the cause is at the cell level.** Petén has
138 large patches holding 65 % of its 2020 clearing, but the watch finds
only 49 % of them. At Mosquitia, the other Central American tile, it finds
94 %. The per-cell check shows this is not a counting effect: a cell inside
a large Petén patch is flagged 7.1 % of the time, slightly less than a lone
cleared cell (9.3 %). Riau shows the same reversal (11 % against 15 %). At
these two tiles, large clearings look no different to the radar than small
ones. Why is open: candidates are clearing in the dry season before the
radar's spring window, burning that leaves dead trunks standing, and each
tile's mix of forest types. That is the question for the next study, not a
result.

**Distance to earlier loss could not be tested.** Of 1,141 large patches
across all twelve tiles, 1,097 (96.1 %) come within 2 cells (~180 m) of
loss recorded in 2001–2019. 44 lie more than 2 and up to 10 cells away,
and none lies more than 10 cells away. Distance is measured to earlier
loss outside the patch. A 2020 clearing cell can include up to 10 % loss
from other years. An earlier run counted the patch's own sliver of that
loss, which put the patch at distance 0 from itself (1,104, 37 and none
then). Loss under a neighbouring 2020 patch still counts. The prediction
about remote patches could not be scored at Petén or Mosquitia, because
fewer than five large patches there lie away from earlier loss. Part of
this is shape: a large patch has a long edge, so its nearest cell is close
to something. At 90 m and one year, distance to earlier loss does not
separate patches.

**Timing: spring, not summer.** The prediction was that most found large
patches in Petén and Mosquitia would first be flagged in summer. It failed
at both: spring came first (49 % at Petén, 53 % at Mosquitia), summer
second. Section 4.8 found Central American clearings most visible in
June–August, cell by cell. But a patch is flagged as soon as any of its
cells is, which favours the earlier season. The useful fact is that the
watch dates most large patches it finds to a three-month window, which a
yearly loss map cannot.

**The committed size prediction says less than it seems.** Prediction (a)
was that large patches are found at least twice as often as single cells.
It held at all eleven testable tiles, including Petén. A code review after
the run pointed out that the "any cell flagged" rule makes this close to
certain. So it is kept as committed (written down before the run) but not
used as evidence. The per-cell check above is the result to rely on.

## Is Petén's miss about timing?

The watch compares each 2020 growing season with the winter before it
(December 2019 to February 2020). If a clearing were made in that winter,
the baseline would already include it, and the watch would see no change.
To test this, the note uses Sentinel-2, a free European camera satellite.
Its "scene class" labels each look at a spot, for example as vegetated or
not vegetated. For each watched cell of a large patch, the note finds the
first 2020 month in which the cell looks mostly bare (not-vegetated looks
at least as often as vegetated ones) and stays so (at least half of its
later months with a look are also mostly bare, so one stray look cannot
date a clearing). A patch's month is the median over its watched cells. A
patch whose cells mostly had no clear look in January–February is set
apart, because a winter clearing there could not have been seen.

<!-- timing-table:start -->
| Site | Large patches found / missed | Jan-Feb: found / missed | Sep-Nov: found / missed | Never stays bare: found / missed | No clear winter look: found / missed |
|---|---|---|---|---|---|
| Petén, Guatemala | 68 / 70 | 1.5 % / 0 % | 1.5 % / 2.9 % | 82 % / 93 % | 0 % / 0 % |
| Mosquitia, Honduras | 85 / 5 | 2.4 % / – | 0 % / – | 68 % / – | 0 % / – |
| Pará, Brazil | 68 / 19 | 1.5 % / 0 % | 38 % / 68 % | 5.9 % / 21 % | 0 % / 0 % |
| Chiquitania, Bolivia | 98 / 15 | 2.0 % / 0 % | 18 % / 80 % | 6.1 % / 0 % | 0 % / 0 % |
| Riau, Indonesia | 33 / 23 | 6.1 % / 0 % | 15 % / 43 % | 21 % / 43 % | 6.1 % / 4.3 % |
| Central Kalimantan, Indonesia | 31 / 8 | 19 % / – | 13 % / – | 13 % / – | 0 % / – |
| Congo basin, DRC | 1 / 0 | – / – | – / – | – / – | – / – |
| Oregon, USA | 162 / 9 | 8.6 % / – | 43 % / – | 2.5 % / – | 0.6 % / – |
| Virginia, USA | 112 / 2 | 49 % / – | 23 % / – | 0 % / – | 0 % / – |
| Georgia, USA | 60 / 16 | 8.3 % / 6.2 % | 23 % / 62 % | 13 % / 12 % | 0 % / 0 % |
| Alberta, Canada | 135 / 9 | 24 % / – | 6.7 % / – | 0.7 % / – | 63 % / – |
| Boreal Sweden | 84 / 28 | 19 % / 0 % | 43 % / 86 % | 0 % / 7.1 % | 0 % / 0 % |
<!-- timing-table:end -->

Groups of fewer than 10 patches are shown as "–". At the cold northern
(boreal) and temperate tiles, a "bare" look in January–February can mean
fallen leaves or low winter light rather than clearing, so read that
column for the tropical tiles.

**Timing does not explain Petén.** Hardly any large Petén clearing turns
bare in January–February (1.5 % of found and 0 % of missed patches).
Clouds are not hiding winter clearing either: every large patch had clear
winter looks. Both committed predictions failed. Missed patches at Petén
and Riau were not first bare in January–February more often than found
ones. Petén's winter share is not higher than at the tropical tiles where
the watch does well.

**Central American clearings do not stay bare.** At Petén, 82 % of found
and 93 % of missed large patches never stay mostly bare in 2020; at
Mosquitia, 68 % of found ones. The ground is bare for a short time and
then looks green again. That fits burning followed by quick regrowth into
pasture or crops. In Pará and the Chiquitania most large clearings stay
bare (6 % and 6 % of found patches never do). This is a difference in what
the clearings look like, not in when they happen. It holds at both Central
American tiles, so on its own it does not explain why Mosquitia's are
found and Petén's are not.

**Missed patches elsewhere are late clearings.** At the five other tiles
with at least 10 missed large patches, missed patches first look bare in
September–November far more often than found ones: Pará (68 % against
38 %), Chiquitania (80 % against 18 %), Riau (43 % against 15 %), Georgia
(62 % against 23 %) and Boreal Sweden (86 % against 43 %). A clearing made
in October or November has only the end of the last radar season to show
up in, which fits a miss. Petén does not show this (3 % against 1.5 %).
This is a pattern in the run, not a tested prediction.

So Petén's gap is still open. With winter timing ruled out, the next
candidates are the radar signal itself (how much coherence and VH
backscatter change on a Petén clearing that turns green again, compared
with one at Mosquitia) and the forest and land use on each tile.

## Does the radar signal separate Petén from Mosquitia?

The watch uses two radar signals. Coherence is how alike two images of
the same spot, taken 12 days apart, are; moving leaves make forest score
low. Backscatter is how much signal bounces back; the VH drop is the fall
in its cross-polarised part (VH) when trees are removed.

The watch flags a cell when its 12-day coherence, or its VH backscatter
drop from the December–February baseline, ranks above almost all of the
site's forest. The table ranks clearing cells among stable forest (no
Hansen loss in 2001–2023) in each season. A rank of 0.5 means no different
from stable forest; 1 means above all of it. The first two columns give
the rank in each group's best season, for cells of large clearings (20+
cells) and for lone cleared cells. The third counts how many of the six
season-and-signal pairs have large-clearing cells ranking below lone
cells. The fourth takes each large patch's best-season coherence rank and
gives the median for found and for missed patches (groups under 10
patches shown as "–"). These are ranks against stable forest, not the
exact ranks of the cleaned watch.

<!-- contrast-table:start -->
| Site | Coherence rank, large / lone | VH-drop rank, large / lone | Seasons x signals with large below lone | Large patches, coherence rank: found / missed | Stable forest spring VH drop, dB (IQR) |
|---|---|---|---|---|---|
| Petén, Guatemala | 0.78 / 0.81 | 0.78 / 0.88 | 6 of 6 | 0.96 / 0.81 | -0.67 (0.45) |
| Mosquitia, Honduras | 0.93 / 0.77 | 0.80 / 0.75 | 0 of 6 | 0.95 / – | 0.05 (0.43) |
| Pará, Brazil | 0.99 / 0.81 | 0.99 / 0.91 | 1 of 6 | 0.99 / 0.96 | -0.17 (0.28) |
| Chiquitania, Bolivia | 0.94 / 0.83 | 0.98 / 0.94 | 0 of 6 | 0.98 / 0.84 | -0.06 (0.39) |
| Riau, Indonesia | 0.82 / 0.84 | 0.38 / 0.57 | 5 of 6 | 0.99 / 0.97 | -0.07 (0.30) |
| Central Kalimantan, Indonesia | 0.96 / 0.80 | 0.82 / 0.54 | 2 of 6 | 0.99 / – | -0.04 (0.41) |
| Congo basin, DRC | – / 0.67 | – / 0.91 | 0 of 6 | – / – | -0.05 (0.37) |
| Oregon, USA | 0.98 / 0.89 | 0.83 / 0.78 | 1 of 6 | 0.99 / – | 0.10 (0.62) |
| Virginia, USA | 0.97 / 0.86 | 0.86 / 0.61 | 1 of 6 | 0.99 / – | 0.01 (0.50) |
| Georgia, USA | 0.88 / 0.79 | 0.67 / 0.58 | 3 of 6 | 0.98 / 0.78 | 0.47 (0.92) |
| Alberta, Canada | 0.98 / 0.94 | 0.86 / 0.74 | 1 of 6 | 0.99 / – | -2.17 (0.54) |
| Boreal Sweden | 0.98 / 0.90 | 0.85 / 0.75 | 1 of 6 | 0.99 / 0.96 | -0.03 (0.31) |
<!-- contrast-table:end -->

**At Petén, large clearings stand out less than lone cleared cells in
every season and both signals (6 of 6).** Riau comes close (5 of 6). At
the other tiles this reversal is the exception (0 to 3 of 6). In their
best season, Petén's large-clearing cells rank 0.78 in coherence, against
0.93 at Mosquitia, while Petén's lone cells rank 0.81.

**Missed Petén patches are changed, but not enough.** The median missed
large patch at Petén ranks 0.81 in coherence in its best season, against
0.96 for found ones. A rank of 0.81 is well above stable forest but far
from the top 1 % that the watch flags. Missed patches rank lower than
found ones at every tile where both groups are large enough, so this is
how the watch misses everywhere. What sets Petén apart is how many of its
large clearings fall in that middle range.

**Petén's forest does not lose backscatter in spring.** The committed
prediction was that Petén's forest would show a larger spring VH drop
than Mosquitia's. It failed: Petén's stable forest backscatter rose by a
median 0.67 dB (decibels, a unit of signal strength) from winter to
spring, while Mosquitia's barely moved. Of the other two predictions, one
held: large clearings ranked lower at Petén than at Mosquitia for both
signals. The other failed: Petén's best-season rank did not stay below
0.75 (0.78 in both). A code review before merge changed the comparison
group from all forest to stable forest; the committed prediction said
forest.

These ranks are averages over cells and describe what the radar saw, not
why. Together with the scene-class result that Petén's clearings
rarely stay bare, they fit clearings that are cut and turn green again
within the year. The data here cannot say whether that is regrowth, crops
or something else.

## What did the land look like a year later?

The radar result above says what the watch saw, not what was on the
ground. ESA WorldCover 2021, a separate 10 m land-cover map made from
Sentinel-1 and Sentinel-2, gives one public answer for the year after the
clearing. For each large patch, the table takes its watched cells and
gives:

- the share that WorldCover 2021 maps as tree cover (the most common class
  in each 90 m cell);
- the mean share of each cell's 30 m pixels that Hansen marks as lost in
  2020;
- the mean Hansen tree cover in 2000.

Each pair is the median over found and over missed patches (groups under
10 patches shown as "–"). The last column gives the tree-cover share for
all large-patch cells and for lone cleared cells.

<!-- cover-table:start -->
| Site | Large patches found / missed | Tree cover in 2021: found / missed | 2020 loss share: found / missed | 2000 tree cover, %: found / missed | Tree cover in 2021: all large-patch cells / lone cells |
|---|---|---|---|---|---|
| Petén, Guatemala | 68 / 70 | 58 % / 99 % | 90 % / 89 % | 94 / 95 | 83 % / 70 % |
| Mosquitia, Honduras | 85 / 5 | 72 % / – | 91 % / – | 98 / – | 71 % / 75 % |
| Pará, Brazil | 68 / 19 | 97 % / 100 % | 98 % / 97 % | 100 / 100 | 92 % / 97 % |
| Chiquitania, Bolivia | 98 / 15 | 38 % / 80 % | 96 % / 96 % | 85 / 86 | 48 % / 76 % |
| Riau, Indonesia | 33 / 23 | 88 % / 94 % | 98 % / 94 % | 89 / 91 | 86 % / 92 % |
| Central Kalimantan, Indonesia | 31 / 8 | 72 % / – | 94 % / – | 95 / – | 63 % / 86 % |
| Congo basin, DRC | 1 / 0 | – / – | – / – | – / – | – / 97 % |
| Oregon, USA | 162 / 9 | 81 % / – | 94 % / – | 96 / – | 75 % / 89 % |
| Virginia, USA | 112 / 2 | 57 % / – | 92 % / – | 96 / – | 55 % / 83 % |
| Georgia, USA | 60 / 16 | 84 % / 98 % | 95 % / 95 % | 91 / 92 | 79 % / 87 % |
| Alberta, Canada | 135 / 9 | 35 % / – | 92 % / – | 82 / – | 36 % / 65 % |
| Boreal Sweden | 84 / 28 | 100 % / 100 % | 91 % / 86 % | 86 / 85 | 99 % / 99 % |
<!-- cover-table:end -->

**Petén's missed large clearings were mapped as tree cover a year
later.** The median missed large patch at Petén has 99 % of its watched
cells in WorldCover 2021's tree-cover class, against 58 % for found
patches. Hansen counts all these cells as at least half cleared in 2020.
On the other two measures the two groups look alike: about nine in ten
30 m pixels lost (89 % missed, 90 % found) and closed forest in 2000
(95 % and 94 % tree cover).

**Within a tile the split repeats; across tiles the label means
little.** At the six tiles with at least 10 found and 10 missed large
patches, missed patches are mapped as tree cover in 2021 at least as
often as found ones: Petén (99 % against 58 %), Chiquitania (80 % against
38 %), Georgia (98 % against 84 %), Riau (94 % against 88 %), Pará (100 %
against 97 %) and Boreal Sweden (100 % in both). But at several tiles the
map labels most cleared cells as tree cover, found ones included (Pará
97 %, Sweden 100 %), as whitepaper section 4.20 found cell by cell. So
"tree cover" here sorts finds from misses within a tile, but it is weak
evidence that forest still stands. Petén's large-patch cells are tree
cover in 2021 more often than Mosquitia's (83 % against 71 %), but Pará,
Riau and Sweden are higher still.

**Prediction.** Two of the three committed predictions held clearly.
Missed Petén patches are tree cover in 2021 more often than found ones.
Petén's large-patch cells are tree cover more often than Mosquitia's (a
mean weighted by cell, so the biggest patches count most). The third,
that missed patches have a lower 2020 loss share, held by about one
percentage point (89 % against 90 %), too small to count as a difference.
The comparison only covers cells at least half cleared, so it cannot rule
out partial clearing in cells below that line.

**What this does and does not say.** WorldCover's tree-cover class covers
any area dominated by trees with at least 10 % cover, so it does not mean
the tree canopy closed again. WorldCover is also built partly from
Sentinel-1, the radar the watch uses, so it is not an independent check
on the watch. Two readings fit the Petén result: the cleared ground
greened up with woody regrowth within the year, or the clearing left
enough standing trees and cut debris (slash) to look like trees to both.
The data here cannot tell these apart. It also does not make Hansen's 2020
loss record for these patches any less reliable.

**Why Chiquitania differs from section 4.20.** The whitepaper's
cell-by-cell breakdown found Chiquitania the one site where missed loss is
less often tree cover in 2021. That study counts only cells WorldCover
mapped as tree cover in 2020, and it scores a different watch (a fixed 1 %
false-alarm rate per site). This one counts every watched cell in large
patches and uses the section 4.19 cleaned watch. Chiquitania's result
depends on which cells are counted, so it should not be read as settled
either way.

## What this means for patch-based studies

- Patch size from radar is usable for large clearings at nine of the
  twelve tiles, where a cell in a large clearing is flagged 2.6–6.9 times
  as often as a lone cell. At Petén and Riau it is not: counts of large
  patches from radar would come out too low there.
- For most large patches the watch finds, it gives a season within the
  year. A yearly map does not give this, and it is the measure a timing
  feature would use.
- Distance to earlier loss, at this grid size and over one year, does not
  split patches into near and remote groups. It should not stand in for
  remoteness without a finer grid or a longer record.

## Use and limits

- This is a result about method. A patch's size, distance or season is
  not evidence that a clearing was illegal, and nothing here identifies
  who cleared any place. No protected-area boundaries were used, so the
  note says nothing about loss inside reserves.
- Patches are built from cells where Hansen marks most of the cell as lost
  in 2020, in land that was forest in 2000. Detection is measured on their
  watched cells only (at least 70 % canopy in 2000, no more than 5 % lost
  in 2001–2019, radar data in every season).
- On a 90 m grid, neighbouring clearings can merge into one patch, and a
  thin clearing can break into several. Patch counts depend on the grid.
- Counts of large patches are small at some sites (39 at Central
  Kalimantan, 1 at the Congo basin), so their shares move a lot with a few
  patches.
- One year (2020) and one watch setting. The prediction written down
  before the run, its outcome and the check added after review are in
  `results/public-coherence/clearing-patches.json`.
- A first version of this note (merged as #126) built patches only from
  watched cells and called the size prediction strong evidence. A code
  review found both problems, and this version fixes them.

## Reproduce

```
uv run understory-clearing-patches --dir results/public-coherence
uv run understory-clearing-timing --dir results/public-coherence
uv run understory-radar-contrast --dir results/public-coherence
uv run understory-patch-cover --dir results/public-coherence
```

The runs rewrite `results/public-coherence/clearing-patches.json`,
`clearing-timing.json`, `radar-contrast.json`, `patch-cover.json` and the
four tables above;
each takes `--table-only` to rewrite its table from the last run.

## Sources

- Kellndorfer, J., et al. (2022). Global seasonal Sentinel-1 interferometric
  coherence and backscatter data set. *Scientific Data* 9, 73.
  https://doi.org/10.1038/s41597-022-01189-6
- Hansen, M. C., et al. (2013). High-resolution global maps of
  21st-century forest cover change. *Science* 342, 850–853. Global Forest
  Change 2000–2023 v1.11.
  https://doi.org/10.1126/science.1244693
- Zanaga, D., et al. (2022). ESA WorldCover 10 m 2021 v200.
  https://doi.org/10.5281/zenodo.7254221
- Sesnie, S. E., et al. (2017). A spatio-temporal analysis of forest loss
  related to cocaine trafficking in Central America. *Environmental
  Research Letters* 12, 054015. https://doi.org/10.1088/1748-9326/aa6fff
- Tellman, B., et al. (2020). Illicit drivers of land use change:
  narcotrafficking and forest loss in Central America. *Global
  Environmental Change* 63.
- McSweeney, K., et al. (2014). Drug policy as conservation policy:
  narco-deforestation. *Science* 343, 489–490.
