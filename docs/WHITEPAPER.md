# Understory: an open benchmark for forest disturbance from repeat-pass radar coherence

*Working paper, draft of 16 December 2026. Apache-2.0 code; results CC BY 4.0
where the source data allows.*

## How to read this paper

**The problem in one paragraph.** Forests are being cut, and governments, buyers
of farm goods and conservation groups need to know where and when. Camera
satellites cannot see through cloud, which covers tropical forest much of the
year. Radar satellites can: they send microwaves down and record what bounces
back. This paper tests one radar measurement, coherence (how alike two radar
images of the same spot look when taken days apart), as a sign of clearing. It
uses free Sentinel-1 radar data (C-band, short waves) over twelve forests and
checks it against the University of Maryland's map of where trees were lost
(called "Hansen" below). The aim is to be ready for NISAR, a NASA and Indian
(ISRO) radar satellite with longer L-band waves.

Every result here comes from real, public data. Two tags say what a statement
is, and the tag is part of it:

- **[REAL]** measured on real satellite data that anyone can download
  without a sign-in. Today that means C-band (Sentinel-1) coherence, not
  NISAR.
- **[PREDICTION]** an expectation, mostly about NISAR's L-band, that no
  data here has tested yet. It is never a result, and each one says what
  measurement would confirm or reject it.

The code also makes small artificial scenes to check that it works
(section 5). They are code checks, not findings: no number from them is
used as evidence, and the scoring code refuses to give them a pass or
fail. Earlier drafts had two sections, and part of a third, built on fake
cloud laid over real radar. They were removed on December 16, 2026
(sections 4.45–4.47); section 4.65 now measures real cloud.

On December 17, 2026 we checked the paper. Five studies and two core
sites, rerun from the public sources, gave exactly the saved results.
Every cited paper and data set exists; four sentences claimed more than
their source and now match it. Re-reading one site's 2020 Sentinel-2
(camera satellite) images from scratch found a bug: where two image
squares overlap on one day and both look clear, which one was kept
depended on an order that changed between runs. It touched 0.002–0.16 %
of cells. We fixed the order, rebuilt every image from Google's public
archive and reran the five studies that use them. No finding or
prediction outcome changed; four numbers in sections 4.70–4.72 moved by
a point or 0.01.

Nothing in this paper has been measured on NISAR data yet. Section 8 says
why and what it would take. For the practical upshot first, start with
the recipe in section 4.77.

## Abstract

NISAR, a radar satellite from NASA and India's space agency (ISRO)
launched in 2025, will image almost every forest on Earth every 12 days. A
radar satellite sends microwaves down and records what bounces back, so it
works through cloud and at night. NISAR uses long L-band waves, which reach
further through tree leaves. One of its mission goals is a yearly map of
where forest was disturbed, at the scale of about a hectare. Understory is
an open test bench, which anyone can re-run, for one way of making that
map. It watches "coherence": how alike two radar images of the same spot
are, taken days apart, scored from 0 for nothing alike to 1 for identical.
It looks for changes in coherence that natural causes, such as moving
leaves, do not explain. The bench has a data pipeline, two detectors, a
scoring tool with pass/fail rules written down before any data was read, a
library of labelled clearing events, a tool that tests how much data it can
handle, and tools for writing the paper.

We used real, public coherence data from Sentinel-1 (a free European radar
satellite that uses short C-band waves). The data covers 1.8 million forest
cells (a cell is one map square about 90 m across) at three sites: tropical
moist forest in Pará, Brazil; conifer forest in the Oregon Coast Range; and
broadleaf forest in Virginia. We find **[REAL]**:

1. At C-band, closed forest is already at the lowest coherence the
   measurement can report (its "floor") after 12 days in the growing season
   (average 0.04–0.08). There is no coherence left for a clearing to lose.
2. Clearing *raises* coherence. Cells cleared during 2020 are more coherent
   than stable forest (forest that was not cut) and than the same kind of
   forest cleared two years later.
3. By the end of the year of clearing, one coherence value (one season,
   images 12 days apart) separates 2020 clearings from stable forest with
   an AUC of 0.96–0.97 at all three sites. AUC is a 0-to-1 score of how well
   a method ranks clearings above stable forest (0.5 is guessing, 1 is
   perfect). It finds 66–86 % of cleared cells while wrongly flagging 1 % of
   stable-forest cells.
4. That signal comes from cells that are almost fully cleared. With the same
   cut-off score (the threshold), cells 75–100 % cleared are found 75–89 % of
   the time, but cells 30–50 % cleared only 15–29 % of the time. Partial
   clearing and selective logging inside a ~90 m cell are mostly invisible
   at C-band.
5. Coherence and backscatter (how much of the radar signal bounces back) see
   different things. In tropical Pará, the drop in the VH part of
   backscatter separates clearings as well as coherence does. In Oregon's
   conifer forest it does not, and coherence finds about twice as many
   clearings at the same false-alarm rate (the share of stable forest
   wrongly flagged). A model using both is never more than half a point
   worse than the better one.
6. A model fitted in one forest ranks clearings well in another (AUC
   0.92–0.97 for coherence), but its threshold does not transfer: at a new
   site it gives anywhere from 0.01 % to 90 % false alarms. Thresholds have
   to be set for each region using local stable forest.
7. Broadleaf forest with no leaves is coherent in winter (0.27 at 12 days in
   Virginia, against 0.07 in summer). So a single year-round forest baseline
   would mistake the season for a change.
8. Across twelve forests (section 4.8), the same single value works where
   whole areas are cleared, with AUC 0.92–0.98 at seven sites. It fails
   where loss is small, seasonal or caused by fire: by year end, AUC is 0.62
   in the Congo basin and in Guatemala's Petén, where 2020 clearings are
   visible in June–August and fade by autumn.
9. Reading along 5-cell lines to find narrow clearings such as roads is no
   better than a plain average over 3 × 3 cells (section 4.9). Both find
   cells 5–30 % cleared on a thin line of loss about 11 % of the time,
   against 9 % when cells are read one at a time. At ~90 m, the cell size,
   not the detector, is the limit.
10. Checking every season instead of only the end of the year (the "season
    watch") roughly doubles recall (the share of real clearings found) where
    loss is seasonal or small (Mosquitia 11 % to 24 %, Petén 5 % to 11 %,
    the Congo basin 6 % to 23 %). It costs 0–8 points where whole areas are
    cleared. Over twelve sites it matches the best single season without
    knowing that season in advance (section 4.10).
11. A local threshold needs about a thousand stable-forest cells picked at
    random across the region, edges included. A block of untouched forest of
    7–14 km² sets it too low and gives three to eleven times the intended
    false alarms at nine of twelve sites. Even a 200 km² block gives 1.8 to
    11 times at seven of the nine sites large enough to test it. The reason
    is that false alarms come from stable forest next to past clearing
    (section 4.11).
12. Making the threshold stricter next to old clearings finds 1–7 points
    fewer new clearings at seven sites, and changes recall by under 1.5
    points at the rest. This is because a third to nine-tenths of 2020
    clearings lie within about 180 m of earlier loss. The forest that causes
    false alarms is largely the forest that gets cleared next (section
    4.12).
13. Where farming rotates through small plots, as at the Congo basin site,
    90 % of a year's clearing lies within one cell of earlier loss, inside
    12 % of the standing forest, in both 2020 and 2021. On frontiers,
    watching edges first saves only a little, and in managed forest it saves
    nothing (section 4.13).
14. Tested from start to finish, a threshold set from a thousand stable
    cells in one half of a tile (a 1° by 1° square of land, about 100 km
    across) gives 0.5–2.1 % false alarms in the other half at six sites,
    against a 1 % target, and 2.5–8.2 % in one direction at the other six.
    The overshoot mostly happens going from the less broken-up half to the
    more broken-up half. The season watch keeps its gains in Riau and the
    Congo basin (section 4.14).
15. Two fixes do not remove that overshoot: matching the sample used to set
    the threshold to the watched forest's edges, or shifting the threshold
    by its typical level. Only a threshold set on the watched forest itself,
    with no labels, stays at or under 1 % false alarms everywhere. But it
    lowers average recall from 46 % to 29 %, because the year's clearings
    are inside the sample it is set from (section 4.15).
16. Dropping cells already flagged earlier in the year lifts a self-set
    season watch from 20 % to 28 % average recall. That is still far below
    the 48 % of a watch set on labelled forest. Each season can only drop as
    many cells as its budget (the share of cells it may flag) lets it flag,
    so where clearing outpaces the budget, as in Riau and Petén, the gain is
    small (section 4.16).
17. Watching the VH drop beside VV coherence, every season and with nothing
    fitted, lifts average recall at 1 % false alarms from 48 % to 56 %. At
    the Congo basin site, which coherence almost entirely misses, the VH
    watch finds 59 % of 2020 clearings while flagging forest cleared in
    later years 1.2 % of the time. The two-signal watch gives up 10–11
    points in managed conifer forest (section 4.17).
18. Run from start to finish on held-out halves of each tile, the second
    signal keeps its gain. Average recall rises from 51 % to 60 % with a
    threshold borrowed from the other half, and from 28 % to 34 % with one
    set on the watched forest itself. That self-set threshold still keeps
    false alarms at 0.2–1.1 % at all twelve sites. The second signal does
    not stop borrowed thresholds from overshooting (section 4.18).
19. With no labels for 2020, the two gains add up. A self-set season watch
    that reads both signals and drops cells already flagged finds 33 % of
    clearings on average, against 20 % for a plain self-set coherence watch,
    with false alarms at 0.16–0.85 % at every site (section 4.19).
20. Where the watch misses most, the loss may not be clearing. Loss cells
    that the WorldCover land-cover map shows as grassland, cropland or
    shrubland in 2020 are found 69–99 % of the time at nine of the ten sites
    with enough of them to measure. In Petén the biggest patches, nearly
    half the year's loss, are found 10 % of the time. It is the only site
    where 100-cell patches are harder to find than small ones (Riau shows a
    milder version for patches of 20 cells or more; section 6), and the
    radar barely changes over them. That fits large fires that kill or
    damage forest without removing it, which official records place in this
    tile in 2020, better than it fits clearing for pasture. A land-cover
    label cannot settle it: WorldCover 2021 still calls most 2020 loss tree
    cover at every site, even in clear-cut Pará (section 4.20).
21. A late year-of-loss label can make a detector look worse than it is. In
    Riau, 37 % of the loss that Hansen (the University of Maryland's yearly
    forest-loss map, used here as the answer key) dates to 2020 already
    looks open in December–February, against 1 % of forest cut in
    2022–2023. The watch finds 12 % of that part and 61 % of the rest.
    Elsewhere, loss that opened early is found about as often or more often
    (section 4.20).
22. How long a clearing stays visible depends on what the land becomes. In
    Mosquitia and the Congo basin, land cleared in any year from 2001 to
    2018 looks open in winter 2019–2020 1–7 % of the time, close to the 2 %
    of stable forest, so the evidence lasts months. In Pará and Chiquitania,
    land cleared in 2001–2010 is still open 55–61 % of the time, and managed
    forest stays open for 10–15 years until the replanted trees close over.
    Petén's old clearings stay open like pasture, but its 2020 loss does not
    (section 4.21).
23. A false-alarm rate on stable forest is not a monitor's precision (the
    share of its alerts that are real). Applied to every cell in a tile with
    no forest mask (a map that limits the watch to forest), the watch's
    alerts fall on 2020 loss 3–14 % of the time at eleven sites; most land
    on old clearings and farmland. A forest mask lifts that to 40–73 %
    without losing a 2020 clearing. But in the Congo basin it also drops
    84 % of the alerts on 2020 loss, because that loss is fallow land
    cleared again; a mask that keeps regrown fallow keeps 97 % of them
    there. The mask decides what counts as clearing (section 4.22).
24. In managed forest, one year of radar can roughly date a harvest. A
    straight-line fit on seasonal coherence and backscatter, tested on the
    half of each tile it never saw, tells cuts of 2016–2019 from cuts of
    2001–2010 with an AUC of 0.83–0.98, and dates half to two-thirds of them
    within three years. In tropical and frontier forest it does no better
    than a guess (section 4.23).
25. A minimum patch size is a choice to make site by site. Keeping only
    alerts in groups of 4–8 touching cells, and lowering the threshold to
    hold 1 % false alarms, finds 2–14 points more of the year's clearing at
    seven sites (Riau 43 % to 57 %) and 1–11 points less at five, most of
    all in the Congo basin, where 87 % of clearing sits in patches of 1–4
    cells. How much of the stable-forest false alarms a 4-cell minimum
    removes predicts which way it goes (section 4.24).
26. One year of radar cannot sort a site's alerts better than a simple rule.
    Trained on eleven other forests, a fit on twelve seasonal values tells
    alerts on 2020 loss from alerts on old open land with an AUC of
    0.69–0.93 (0.56 in the Congo basin). But at the same recall, at ten of
    twelve sites, it keeps a share of new loss within 4 points of what the
    simple rule keeps: dropping cells already open in winter. In the Congo
    basin neither can tell fallow land cleared again from older fields
    (section 4.25).
27. Cell size caps what any ~90 m detector can see. At nine sites, cells at
    least half lost in 2020 hold 70–90 % of the year's loss area; in the
    Congo basin they hold 31–41 %, so most of its clearing never fills a
    cell. With 56 m cells, the Congo basin's share rises to 76 % and the
    others' to 88–97 % (section 4.26).
28. Scored the way alert products are scored, by loss area, the watch finds
    less than its cell recall says. At 1 % false alarms it flags 23–82 % of
    each site's 2020 loss area, 5–14 points below the share of cleared cells
    it finds at ten sites. This is because 12–37 % of the loss (66 % in the
    Congo basin) lies in cells less than half cleared, and it flags 10–58 %
    of that (section 4.27).
29. Lowering the threshold only on cells that touch an alert finds more of
    the loss at the same 1 % false alarms at nine sites, by 1–10 points of
    loss area, partly cleared cells included. It loses 4–9 points in Oregon,
    Sweden and Petén. Following loose cells as far as they reach, the
    textbook way, cannot hold the false-alarm rate at eight sites (section
    4.28).
30. Labels for half a tile are enough to choose the clean-up step for the
    other half. Choosing among no step, a 4-cell minimum and a one-cell ring
    on one half finds 4 more points of the other half's loss area on
    average, at the same false alarms, and never loses more than 1 point.
    Using one step everywhere gains less and can lose up to 17 points
    (section 4.29).
31. Without any loss labels, the clean-up step cannot yet be chosen safely.
    A rule that reads how often the strongest alerts are lone cells, tuned
    on the other sites, gains 3.1 points of loss area on average, little
    more than always using the patch filter (2.6), and loses 10.9 on one half
    of Sweden. It does pick out the Congo basin, where more than 30 % of top
    alerts are lone cells and the ring is the right step (section 4.30).
32. At C-band, 12 days is the right gap for one pair of images. It finds the
    most clearings, or within 2 points of the most, at ten of twelve sites.
    A 24-day pair, which is what a missed pass leaves, finds 4–36 points less
    at eight. Shorter is not better: 6-day pairs lose to 12-day pairs at
    three of five sites that have them (section 4.31).
33. A recall from one tile is less certain than its cell count suggests.
    Re-running the numbers many times on random blocks of about 9 km, to see
    how much they could change by chance, gives ranges 2–17 times wider than
    doing the same with single cells: Central Kalimantan's recall could be
    36–72 %. The second signal's gains hold at six sites and its losses hold
    in Oregon and Sweden, but at four sites the range includes no change
    (section 4.32).
34. The fitted decay time (τ, how fast coherence fades as the gap between
    images grows) is a useful third signal where whole areas are cleared.
    Adding each season's τ to the watch gains 1–25 points at six sites, most
    in Riau (43 % to 68 %), and costs 1–3 points at five others; average
    recall rises from 56 % to 59 %. Most of the gain comes from τ fitted to
    12–48-day pairs alone (section 4.33).
35. Half a tile of labels cannot choose which signals to watch. The two
    halves agreed at three of twelve sites, and the chosen set found 59 % on
    the other half against 60 % for all three signals, losing up to 13
    points. Using all three signals is the safer default (section 4.34).
36. Run on real C-band image stacks, the project's gate 4, a pass/fail test
    fixed before any data was read, fails at ten of twelve sites: 90–100 % of
    tropical moist forest is already at the coherence floor on the shortest
    pair. Forest decay can be measured only in northern (boreal) forest and
    leaf-off seasons, at 6–14 or 38–48 days. The fit now refuses to give a
    decay time where a forest class is at the floor; at first it gave
    meaningless values there (section 4.35).
37. With 9 km ranges on each design choice, adding 12-day coherence to a VH
    backscatter watch gains 2–28 points at nine of twelve sites, with every
    range clear of zero, and costs points only in Petén. Neither signal is
    better everywhere: each wins clearly at five or seven sites, and using
    both gives up 2 points on average against the better one picked after
    the fact (section 4.36).
38. At 1 % false alarms, about half of the watch's alerts fall off clearing
    (median 54 % on it). At 0.1 %, seven sites keep 59–87 % of their recall,
    while managed conifer and Central American forest keep 17–40 %; over all
    twelve sites, the median share of alerts on clearing rises to 86 %. Where
    clearing is rare in a large forest, as in the Congo basin (11 % of
    alerts on clearing at 1 %), a stricter rate is what makes alerts worth
    acting on (section 4.37).
39. A stricter false-alarm rate does not replace a forest mask. With no
    mask, 2–16 % of the watch's alerts fall on 2020 loss at 0.1 % at nine
    sites, about the same as at 1 %, because pasture and farmland score as
    high as new clearing. Inside the mask the share rises from 51–79 % at
    1 % to 72–96 % at 0.1 % (section 4.38).
40. A watch with no labels cannot be made stricter by lowering its budget,
    because the budget caps the number of alerts and the year's clearing
    uses it up first. At a 1 % budget its false alarms on stable forest are
    already 0.16–0.85 %; at 0.1 % its average recall is 6 %, against 34 % for
    the labelled watch. Matching the labelled watch at 1 % takes a budget of
    about 1.1–3.7 % (section 4.39).
41. Adding last year's clearing share to a no-label watch's budget brings
    the clearings back (average recall 57 % at a 1 % target, close to the
    56 % with labels) but not the false-alarm promise: false alarms on
    stable forest rise to 1.06–3.6 % at nine sites, and at a 0.1 % target to
    2–29 times the target. A strict rate needs labelled stable forest
    (section 4.40).
42. A strict rate costs labelled forest: about 15 stable cells over the
    rate, so 1,000 at 1 % and 16,000 at 0.1 %. With 1,000 cells at 0.1 %,
    the two-signal watch's false alarms are 3.6–4.6 times the target,
    because labelled cells are ranked against themselves (section 4.41).
43. Labels from forest still standing last year include this year's
    clearing. At a strict rate, that is enough to put the threshold among
    the clearings: average recall falls from 57 % to 31 % at 1 % and from
    35 % to 6 % at 0.1 %. Strict-rate recall needs stable forest checked for
    the year being watched (section 4.42).
44. Picking labels far from old clearing does not replace that check. At 3
    or more cells away (about 270 m), average recall at 0.1 % only rises
    from 6 % to 12 %. At 10 or more cells (about 900 m) the labels are clean
    but quieter than the watched forest, and false alarms reach 9.5–55 times
    the target at three sites (section 4.43).
45. The check need not cover every label. Ranking the 16,000 labels with the
    watch and checking only the top 1,024 for this year's clearing brings
    average recall at 0.1 % from 6 % to 31 %, against 35 % with every label
    clean, with false alarms 0.7–1.2 times the target at every site. At 1 %,
    the top 640 are enough (section 4.44).
46. A rough check is enough. A checker who can spot only cells at least
    three-quarters cleared still gets an average recall of 26 % at 0.1 %,
    against 31 % for one who can spot cells a quarter cleared, and 6 % with
    no check (section 4.45).
47. Taken out: it rested on simulated cloud (section 4.46); section 4.65
    measures real cloud.
48. Taken out: it rested on simulated cloud (section 4.47).
49. A false alarm is at best a weak, short-lived sign of clearing to come.
    At six sites, forest the watch flags at 1 % is cleared in 2021 1.5–4.7
    times as often as forest left alone at the same distance from old
    clearing. But the watch flags only 0.1–5.2 % of 2021's clearing, the
    sign fades by 2022–2023, and at three sites flagged forest is cleared
    less often. Most of the sign comes from alerts in September–November,
    which points to clearing in late 2020 that Landsat dated to 2021
    (section 4.48).
50. Scoring a year's alerts against that year's optical (camera-based) loss
    map, as a checking team would, overstates false alarms by at most about
    half (1.6 times the target in Riau at 0.1 %). Counting autumn alerts on
    next year's loss as hits takes Riau to 1.22 and Alberta from 1.20 to
    0.99 at 0.1 %, and moves other rates by 0.1 or less; 57–98 % of the
    false alarms are on forest with no loss through 2023 (section 4.49).
51. False alarms cluster. At eleven sites, half of them sit in 1.3–6.2 % of
    the 1 km forest blocks at 1 %, 2.3–8.7 times fewer than chance would
    give; at 0.1 %, in 8–75 square kilometres per site. Only in the Congo
    basin are they spread about as chance would spread them (section 4.50).
52. In Petén, the Mosquitia, the Chiquitania and Central Kalimantan, most
    strict false alarms sit on cells that WorldCover 2020 maps as open land
    and Hansen maps as unbroken forest. Setting the threshold only on forest
    that both maps agree on takes Petén's recall at 1 % from 20 % to 33 %
    and the Mosquitia's from 40 % to 49 %, and moves the other ten sites
    by 2.5 points or less (section 4.51).
53. Masking a no-label watch with a land-cover map made in the watched year
    hides that year's clearings. WorldCover 2020 drops 29–61 % of the 2020
    clearings in Riau, Central Kalimantan, the Chiquitania and Alberta; the
    watch's recall there falls by up to 35 points and its false alarms rise,
    while Petén and the Mosquitia gain only a fifth fewer false alarms
    (section 4.52).
54. The radar's own first season makes a better mask. Dropping the 3 % of
    forest that looked most open in winter VH and coherence cuts
    stable-forest false alarms by 15–24 % in Petén, the Mosquitia, the
    Chiquitania and Pará, and loses at most 6 % of their 2020 clearings. In
    Petén, 85 % of the most open-looking 1 % is open on WorldCover too. In
    Alberta, where 32 % of the clearings already look open in winter, it
    costs 6 points of recall (section 4.53).
55. The radar alone cannot warn that such a mask hides clearings. How close
    the dropped cells sit to the watch's own flags is highest both where the
    mask helps most (the Chiquitania, 10.8 times the kept forest) and where
    it hurts most (Alberta, 9.2). Its rank correlation with how rich the
    dropped cells are in 2020 clearings is −0.06. The cutting calendar or a
    few labels have to decide (section 4.54).
56. About 200 labelled clearings settle the mask choice. With 200 random
    2020 clearings, the choice the full labels make is made in at least 90 %
    of draws at ten sites. With 10 or 25 most draws show no difference and
    keep the mask off, which costs at most the 4 points the Chiquitania would
    gain (section 4.55).
57. Open woodland needs its own watch. At nine sites, 6–27 % of 2020
    clearing is in woodland with 30–70 % tree canopy, which a forest-only
    watch never sees. Watched on its own budget, it is found about half as
    well as forest (average recall 16 % against 31 %). Pooled with forest,
    woodland false alarms reach 18 % and forest recall falls at every site
    (section 4.56).
58. Terrain moves the false alarms, not the recall. Level ground holds
    82–99 % of the forest at ten sites. Forest on slopes has 1.8–5.8 times
    the false-alarm rate of level ground at six sites, and a separate
    threshold for each slope class changes recall by at most 1.2 points
    (section 4.57).
59. Most false alarms last as long as clearings do. A later season of 2020
    confirms 73–100 % of spring and summer false alarms at eleven sites, so
    waiting for confirmation removes few of them. At a strict level it cuts
    them by a third to three-quarters at four sites for 2 points of recall
    or less, and costs the Congo basin 20 points (section 4.58).

60. The coherence data's own decay time grades alerts. Splitting a site's
    alerts at their median τ gives a high grade that is 71–98 % clearing,
    against 31–79 % for the low grade, at eight sites. It does nothing in
    the smallholder and fire frontiers, and τ was chosen after looking
    (section 4.59).
61. The decay-time grade held at new sites. Predictions written down before
    any data was read came true in Finland, Mississippi and Liberia;
    Rondônia fell 0.01 short of the bar, and two tiles had too little forest
    to test (section 4.60).
62. The watch kept its promise at six more new tiles: false alarms stayed at
    0.47–0.94 % and average recall was 31 %, as predicted before the data was
    read. Where under a third of a percent of the forest is cleared, 3 % of
    alerts are real. The decay grade held at five of six tiles and failed in
    Mato Grosso's soy and pasture (section 4.61).
63. Last year's loss map tells whether alerts will be mostly real. With
    recall and false alarms borrowed from the study sites and q from
    Hansen's 2019 loss, the forecast gets the majority right at 19 of 23
    tiles and misses the share by 14 points on average. Where under half a
    percent of forest was cut, 3–10 % of alerts were real (section 4.62).
64. Narrowing the watch to forest next to earlier clearing raises the share
    of real alerts mostly because it sends fewer alerts. A tighter budget
    over the whole forest comes within 3 points or does better at 21 of 23
    tiles with alerts. The edge zone leads in the Congo basin, 70 % real
    against 53 %, and in Oregon by 6 points. In Cameroon and Madagascar no
    run passes 8 % (section 4.63).
65. The decay-time grade picks better alerts, not just fewer. With the same
    number of alerts, its high grade is 6–19 points more real than a cut
    budget at 11 of the 13 tiles where the grade works, and finds more
    clearing at 12, as predicted before the run. Where the grade fails, a
    cut budget is better (Mato Grosso 66 % real against 49 %), and in
    Borneo's oil palm it adds nothing (section 4.64).
66. Real 2020 cloud barely affects the yearly label check. At all twelve
    sites, at least 99.8 % of label cells had a clear look from Sentinel-2 (a
    free European camera satellite that cannot see through cloud) in each
    half of the year, and recall at 0.1 % moved by at most half a point. A
    clear look every month came for only 10–23 % of label cells in the wet
    tropics and 2–5 % in the northern (boreal) sites (section 4.65).
67. Waiting for a clear image to confirm an alert is a problem at year end.
    Spring and summer alerts had a clear Sentinel-2 look in the next month
    for 83–100 % of alerts at eleven of twelve sites. Alerts raised at the
    end of November had one in December for only 2 % in Sweden, 10 % in
    Alberta, 27 % in Riau and 53 % in Pará (section 4.66).
68. The alerts that cloud hides are often the best ones. Alerts with no
    clear Sentinel-2 look before year end were on 2020 clearing 99 % of the
    time in Pará, 100 % in Alberta and 92 % in Riau, against 73 %, 79 % and
    86 % for the alerts an analyst could check. On hidden alerts, the
    decay-time grade scored 0.88–0.95 where it works (section 4.67).
69. Sentinel-2's free scene classification (its own label for what each
    look shows, such as "not vegetated") can confirm an alert, but only by a
    majority of looks. One "not vegetated" look in 2020 came for 47–97 % of
    untouched forest cells, so one look means nothing. A majority of such
    looks after the alert came for 66–90 % of alerts on clearing and 4–22 %
    of false alarms at seven sites. It fails in the Congo basin, Mosquitia
    and Petén (section 4.68).
70. Radar and optical grades work best together where both work. The
    average of an alert's rank on the radar decay time and on the Sentinel-2
    not-vegetated share scored 0.87–0.95 in Pará, Oregon, Riau and Georgia,
    0.03–0.07 above the better one alone. Where the radar grade is weak, the
    scene class alone is better (section 4.69).
71. Twenty-five checked alerts are enough to choose a grader. Keeping
    whichever grade sorts 25 hand-checked alerts better lost at most 0.015
    in AUC on average at any site, against 0.15 for always combining and
    0.08 for never combining (section 4.70).
72. The alerts that cloud hides get their clear look the next spring, and in
    the north that look confirms them: 75–94 % of hidden alerts on clearing
    in Oregon, Sweden and Alberta read not vegetated in most early-2021
    looks, against 0–14 % of false alarms. In the seasonal tropics the wet
    season turns cleared ground green, so in Pará one in 1,341 did (section
    4.71).
73. How long the optical check stays useful depends on the forest. Using
    every clear look of the next year, the scene class still scored
    0.88–0.94 in five northern forests, but fell from 0.90 to 0.77 in Pará
    and from 0.92 to 0.73 in the Chiquitania. A month filter picked without
    labels gained most in the Chiquitania (0.09) and lost up to 0.13
    elsewhere (section 4.72).
74. Sentinel-2's scene class cannot replace a loss map when scoring a watch.
    A cell it labels cleared is Hansen clearing 72–96 % of the time at seven
    sites, but 19–99.6 % of Hansen's clearing reads as standing forest. So
    precision scored on scene labels came out 15–82 points below precision
    scored on Hansen (section 4.73).
75. Where only the scene class sees a 2020 clearing, a second source shows
    which map is right. In Central Kalimantan, the Congo basin and Riau, the
    radar alerts on those cells about as often as on standing forest, and
    they read green a year later: the scene class is wrong. In Pará, Oregon,
    the Chiquitania and the Mosquitia, the radar alerts on 24–51 % of them
    and many still read bare in 2021 (section 4.74).
76. Finding 74 does not depend on how the scene labels were made. With the
    month threshold at 2 %, 5 %, 10 % or every month, and under a majority
    or a strict rule, scene-label precision fell 14.9–82.3 points below
    Hansen's in 64 of 66 site-and-setting pairs. The two exceptions are a
    site where Hansen precision is 10 % and leaf-off months that the scene
    class reads as bare (section 4.75).
77. Sentinel-2's images agree with the loss map about the watch's false
    alarms. At eleven sites 0.1–6 % of them read open in 2020, and 0–1.4 % of
    those on WorldCover tree cover, while the watch's real clearings read
    open 25–57 % of the time where the scene class sees clearing well. The
    exception is false alarms outside WorldCover tree cover: 19–37 % of them
    read open at six sites, but they are 4–28 % of those sites' false alarms
    (section 4.76).

These findings changed the software: the main detector now looks for a rise
in coherence as well as a fall. They also give the NISAR community ten
things it can use before NISAR results exist:

- a public C-band comparison point at close to the hectare scale and at the
  50 %-canopy threshold that NISAR's disturbance requirement uses, scored
  both by cleared cells and by loss area, the way alert products are judged
  (section 4.27);
- a testable prediction of how much more slowly forest coherence should
  fade at L-band;
- from a loss map alone, how much of each region's clearing a given cell
  size can score (section 4.26);
- a tested way to choose a region's clean-up step from labels for part of
  it (section 4.29);
- evidence that the longer pairs a 12-day mission collects anyway add a
  signal of their own (section 4.33);
- C-band decay times to expect, and a pass/fail gate, run on real data, to
  compare L-band against (section 4.35);
- a measured case, with ranges that show how much it could change by
  chance, that coherence adds clearings to a backscatter watch at nine of
  twelve sites (section 4.36);
- the recall each forest keeps when false alarms must be rarer than 1 %, and
  how many alerts are real at each rate, inside a forest mask that has to
  come first (sections 4.37 and 4.38);
- why a watch set on each scene's own data cannot promise a strict
  false-alarm rate, with or without a forecast of the year's clearing
  (sections 4.39 and 4.40), and how many labels a strict rate needs, why
  they must be checked for the year being watched, and how to check only
  the top thousand of them (sections 4.41–4.45);
- a measured C-band cost of a missed 12-day pass, with ranges that show how
  much every headline recall could change by chance (sections 4.31 and
  4.32).

## Why this matters, and to whom

Most forest loss happens in places that are hard to watch: under cloud for
half the year, far from roads, and often outside the law. Camera (optical)
satellites made the world map of forest loss, but they see only the tops of
the trees, and only on clear days. A radar satellite sends microwaves down
and records what bounces back, so it works through cloud and at night.
NISAR, a NASA and Indian (ISRO) radar satellite, is the first free radar
mission that will see almost every forest every 12 days in any weather. Its
long L-band waves reach into the tree canopy. Whether this becomes a working
alert for forest damage depends on details nobody has measured in public
yet. Understory measures them in public, with code anyone can rerun, before
people start to rely on the product.

The people who need the answer are:

- **managers of protected areas and conservation groups**, who need to know
  when forest inside a reserve is lost, in the wet season as well as the
  dry;
- **national forest-monitoring teams**, who report forest loss for climate
  funding and need numbers they can defend;
- **companies and auditors checking that supply chains are free of
  deforestation**, who need evidence that holds up in cloudy regions;
- **researchers and journalists studying illegal land use**, such as
  forest cleared to launder drug money, where published work already shows
  a measurable share of loss (section 6);
- **forestry regulators and certification bodies**, who check harvest and
  replanting records and need to know what one year of free radar can say
  about when a stand of trees was cut;
- **the NISAR science team and users**, who need an independent, public
  check of what L-band adds.

Terms used below:

- **Sentinel-1**: a free European radar satellite with shorter C-band waves.
- **Coherence**: how alike two radar images of the same spot are when taken
  days apart, from 0 (nothing alike) to 1 (identical). Moving leaves make
  forest score low; bare, still ground scores higher.
- **Backscatter**: how much of the radar signal bounces back.
- **Cell**: one square of the map, about 90 m across. **Tile**: one 1° by 1°
  square of land where a site sits.
- **Answer key**: Hansen's map, the University of Maryland's yearly world
  map of tree loss, made from optical images. **Labels**: cells whose true
  answer is known. **Stable forest**: forest the answer key says was not cut.
- **Recall**: the share of real clearings a method flags. **False-alarm
  rate**: the share of stable forest it wrongly flags. **Threshold**: the
  cut-off score above which a cell is flagged. **Points**: percentage points.
- **AUC**: a score from 0 to 1 of how well a method ranks clearings above
  stable forest (1 is perfect; guessing scores half).
- **The watch**: checks every season, not only the end of the year, and
  flags a cell if any season looks unusual.

Most of what the real data has shown so far is not obvious:

1. **At C-band, clearing makes coherence go up, not down.** Forest already
   scores as low as the measurement can go (the noise floor), so a detector
   that looks only for a fall misses clearings. The software now looks both
   ways.
2. **How the forest was removed decides which radar measurement sees it.**
   Clear-cuts in northern (boreal) and conifer forest show in coherence.
   Fire and conversion to other land use in Bolivia's dry forest show in
   backscatter (83 % against 34 % of clearings found). No single signal
   works everywhere. But watching both every season comes within two points
   of picking the right one for each forest in advance (section 4.17).
3. **Timing is half the problem.** In Honduras and Guatemala the 2020
   clearings stand out in June–August and have faded by September–November.
   One end-of-year value misses most of them. Watching every season instead
   doubles what is found there, at a cost of a few points where whole areas
   are cleared at once (section 4.10).
4. **Thresholds do not carry over between places, and the obvious local fix
   is wrong.** A model's ranking of cells carries from one forest to
   another; its threshold does not. So every region needs its own threshold,
   set on local data. Setting it on a clean block of untouched forest gives
   three to eleven times the intended false alarms. About a thousand stable
   cells spread across the region, including forest next to old clearings,
   gets it right. It must be the region being watched: a threshold set 50 km
   away gives up to eight times the intended false alarms at half the sites
   (section 4.14). Setting it on the watched forest itself, with no labels,
   never overshoots, but loses about a third of recall where forest is
   being cleared fast (section 4.15).
5. **Narrow and partial loss is mostly invisible at about 90 m, and a
   cleverer detector does not fix it.** This covers selective logging
   (taking only some trees) and the roads that open forest to everything
   else. A detector that reads along lines finds cells on thin lines of loss
   no better than a plain average does (11 % against 9 % one at a time), so
   the cell size is the limit. This is where L-band and NISAR's finer 20 m
   grid have to prove their worth.
6. **False alarms and future clearings come from the same place.** Stable
   forest next to old clearings causes most false alarms. It is also where
   a third to nine-tenths of new clearing happens. Making the detector
   stricter there loses clearings, so edges are where to look harder, not
   less. Where farmers rotate through small plots, watching an eighth of the
   forest would cover nine-tenths of a year's clearing.
7. **What looked like a place radar cannot see was a place coherence cannot
   see.** At the Congo basin site, no season of coherence separates 2020
   loss from standing forest better than AUC 0.73, and fully cleared cells
   are found 7 % of the time. Watching the VH drop (the fall in one part of
   the backscatter, VH, when trees are removed) every season finds 59 % of
   its 2020 clearings without fitting anything. It also flags forest cleared
   in later years about as rarely as stable forest. Watching both signals
   raises average recall over twelve forests from 48 % to 56 %
   (section 4.17).
8. **The hardest forest may not have been cleared at all.** In Petén, where
   the watch does worst, most of the 2020 loss sits in large patches that
   are still mapped as forest at the end of the year and barely move the
   radar. In that tile, Guatemala's protected-areas agency recorded tens of
   thousands of hectares burned that spring. A clearing detector is the
   wrong tool for forest that dies standing; a burned-area map is the right
   thing to compare with (section 4.20).
9. **How long the evidence lasts depends on what the land becomes.** Land
   cleared for small farms in Mosquitia and the Congo basin mostly looks
   like forest again to the radar within a year. Land cleared for pasture in
   Pará and Chiquitania still looks open twenty years later. Managed forest
   closes over 10–15 years as the replanted trees grow. A monitor has to
   look within months in the first case and can catch up later in the
   second (section 4.21).
10. **A false-alarm rate on stable forest is not a monitor's precision (the
    share of its alerts that are real), and the forest mask is part of the
    definition.** A forest mask is a map that limits the search to forest.
    Run over a whole tile with no mask, 3–14 % of the watch's alerts fall on
    the year's loss at eleven sites; the rest are old clearings and
    farmland. A forest mask fixes that. But a mask built from past loss also
    throws away fields cleared again after resting (fallow), which in the
    Congo basin is 84 % of the year's flagged loss. Anyone reporting forest
    loss, or checking a supply chain against a cut-off date, has to say
    which mask they used (section 4.22).
11. **One year of radar can roughly date a harvest in managed forest.**
    Fitted on half of each tile and tested on the other half, seasonal
    coherence and backscatter date half to two-thirds of cuts within three
    years in five managed forests. That is enough to catch a harvest record
    that is badly wrong. In tropical and frontier forest it does no better
    than a guess (section 4.23).
12. **A minimum patch size copied from optical products can help or
    hurt.** Dropping alerts smaller than 3–6 ha, as DETER and PRODES do,
    finds up to 14 points more clearing at the same false-alarm rate where
    clearings are plantation blocks or harvest units. In the Congo basin,
    where most clearing sits in patches under 4 ha, a 6 ha minimum finds a
    fifth less. A quick count on stable forest tells which case a site is
    (section 4.24).
13. **A smarter model does not replace a map.** Trained on eleven other
    forests, a model using a whole year of radar sorts a site's alerts into
    new and old clearing no better than one rule: drop what was already
    open before the year began. In the Congo basin, nothing in a year of
    C-band data tells land cleared again from fallow apart from older
    fields. So the place where a past-loss mask does the most harm is the
    place the radar cannot fill in (section 4.25).
14. **Part of a weak result in small-farm forest comes from the cell, not
    the detector.** At ~90 m, the cells a detector is scored on hold 70–90 %
    of the year's loss at most sites, but only a third in the Congo basin,
    where most clearing never fills half a cell. At 56 m that share is
    76 %. The finer cell gains most exactly where clearing is hardest to
    see. That is a measured case for NISAR's 20 m grid (section 4.26).
15. **Recall counted in cells is not the share of clearing a user sees.**
    Weighted by how much of each cell was lost, the watch flags 5–14 points
    less of the year's loss area than its cell recall at ten sites. This is
    because the edges of clearings sit in partly cleared cells. Any
    comparison with an alert product's accuracy report should use the area
    figure (section 4.27).
16. **Every clean-up rule helps somewhere and hurts somewhere else, so
    choose it on local labels.** A minimum patch size, and a ring of looser
    alerts around strong ones, each lose loss area in some forest: up to 17
    points for the ring on one half of Oregon. Choosing between them on half
    a tile of labels gains 4 points on average and never loses more than 1,
    which makes a modest labelled area the most useful thing a regional
    NISAR user can bring (sections 4.28 and 4.29).
17. **A missed pass costs more than a shorter gap gains.** At C-band the
    12-day pair (two images 12 days apart) finds the most clearings, or
    within 2 points of the most, at ten of twelve sites. A 24-day pair,
    which is what a skipped pass leaves, finds 4–36 points less at eight,
    because cleared ground also loses coherence within weeks. 6-day pairs
    beat 12-day pairs at only two of five sites (section 4.31).
18. **One tile holds fewer independent samples than its cell count.**
    Re-running the numbers many times on random blocks of about 9 km (a
    block bootstrap) widens recall ranges 2–17 times. Ten points between two
    plantation sites can be chance, and four of the twelve gains from
    watching backscatter beside coherence are too small to call
    (section 4.32).
19. **The longer pairs of a 12-day mission carry a signal of their own.**
    The decay time (how fast coherence fades as the gap between images
    grows), fitted to each season's 12–48-day pairs, adds 25 points of
    recall in Riau's peat and plantation forest and a few points at five
    other sites. So a watch should keep the longer pairs once it has the
    12-day one (section 4.33).
20. **Signals, unlike clean-up steps, should not be chosen per region on a
    little labelled ground.** Chosen on half a tile, the best set of signals
    swung from one half to the other and did no better than using all three,
    losing up to 13 points when the choice went wrong. With a few close
    options and wide ranges, such a choice is mostly noise (section 4.34).
21. **A pass/fail rule written before seeing the data is worth having.** Gate
    4, fixed in the method before any real data, fails C-band forest at ten
    of twelve sites. The first real fit showed why it matters: at the floor,
    the decay fit returned forest decay times of 5,000 days until it was
    made to respect the gate. Run on the first NISAR data, the same rule
    says where an L-band detector that looks for coherence drops can work at
    all (section 4.35).
22. **Report a design choice by its paired gain and range, not one number.**
    With 9 km ranges, watching every season is a clear gain at four sites, a
    clear loss at three and noise at five. Backscatter against coherence is
    never close. The choices that hold up are the ones to carry to NISAR;
    the rest need more tiles before anyone argues for them (section 4.36).
23. **A false-alarm rate is a decision about what an alert costs.** At the
    usual 1 %, about half the watch's alerts are false. How much recall
    survives a stricter rate depends on the forest, and how many alerts are
    real depends on how rare clearing is. So the rate should be set per
    region from the recall curve (section 4.37).
24. **Decide what counts as forest before deciding how sure to be.** A
    stricter rate cannot replace a forest mask: old clearings and farmland
    score as high as new clearing, so tightening the threshold removes them
    no faster. Mask first, then choose the rate (section 4.38).
25. **With no labels, a watch can keep its false-alarm promise or find the
    year's clearing, not both.** A budget set on the watched forest itself
    caps the alerts and spends them on clearing first, so lowering it finds
    almost nothing (section 4.39). Raising it by last year's clearing brings
    the clearing back but lets false alarms run past the target
    (section 4.40). A strict rate needs some labelled stable forest.
26. **A strict rate is only as good as this year's labels.** About 15
    labelled stable cells over the rate hold it: 1,000 at 1 %, 16,000 at
    0.1 % (section 4.41). But they must be forest known to have stood
    through the year being watched. Labels from last year's forest map
    include the year's clearing, and at 0.1 % that leaves the watch with
    the recall of one with no labels at all (section 4.42).
27. **Check the top of the labels, not all of them, and not their
    distance.** Picking labels away from old clearing trades this year's
    clearing for forest quieter than the forest being watched
    (section 4.43). Ranking the labels with the watch itself and checking
    the top 1,024 of 16,000 on this year's images gets back most of a 0.1 %
    rate's recall. This works because the clearings that spoil a strict
    threshold are the labels the watch scores highest (section 4.44).
28. **A rough eye is enough for the label check.** A checker who misses
    partly cleared cells costs little of a strict rate's recall
    (section 4.45), and real 2020 cloud over the checked cells costs almost
    nothing (section 4.65).
29. **Score late-year alerts against next year's loss too.** An optical
    loss map dates a clearing by when it was first seen, so clearing done in
    the last months of a year can land in the next year. At six sites up to
    a tenth of the watch's false alarms are such clearings, most of them
    flagged in September–November; beyond that, a false alarm does not
    predict later clearing (section 4.48). Counting them as hits matters at
    a strict rate where clearing is fast: at 0.1 % it takes Riau from 1.6 to
    1.2 times the target and Alberta to 1.0, and moves other sites little
    (section 4.49).
30. **Check false alarms where they bunch up.** At eleven of twelve sites,
    half of a strict watch's false alarms sit in 8–75 square kilometres.
    Checking those first finds what causes them and turns it into a mask or
    an explanation. In rotating small-farm land like the Congo basin's there
    is no such shortcut (section 4.50).
31. **Set the threshold only on forest two maps agree on.** In fire-prone
    and ranching frontiers, much of what one forest map calls unbroken
    forest another calls open land, and that is where a strict watch's false
    alarms gather. Setting the threshold on forest that both Hansen and
    WorldCover (the European Space Agency's land-cover map) call forest
    takes Petén's recall at 1 % from 20 % to 33 % and costs nothing
    elsewhere (section 4.51). Mask the watch itself only with maps made
    before the watched year: a same-year map hides up to 61 % of that year's
    clearings (section 4.52). The radar's own view in the season before the
    cutting season works better: a 3 % mask cuts false alarms by up to a
    quarter in the dry-season frontiers, but not where cutting is done in
    that season, as in the boreal forest (section 4.53).
32. **Watch woodland as its own class.** NISAR's requirement covers woody
    canopy, not just closed forest. Open woodland holds up to a quarter of a
    year's clearing and looks more open than forest to the radar, so it
    needs its own threshold and budget; mixed in with forest, it takes the
    forest's alarms (section 4.56).
33. **Tag alerts with the slope the radar saw.** The coherence data give
    each pass's local incidence angle (the angle at which the radar hits the
    ground). Alerts on slopes, above all those tilted toward the radar, are
    false two to six times as often at half the sites; a separate threshold
    for them does not find more (section 4.57).
34. **Grade alerts, but don't wait for confirmation.** A later season
    confirms clearings and most false alarms alike, because C-band false
    alarms sit on land that looks open all year. Confirmation is a useful
    grade in pasture and plantation frontiers; in small-farm land an
    unconfirmed alert is still likely real (section 4.58).
35. **Sort alerts by how slowly they lose coherence.** The decay time τ,
    which the coherence fit already gives, puts most real clearings in the
    top half of the alert list in timber, plantation, boreal and oil-palm
    frontiers. Use it to order an analyst's work, not to drop alerts, and
    not in small-farm, fire or ranching frontiers. Tested at tiles chosen
    after the rule was fixed, it worked at all five of the first kind and
    failed at all three small-farm tiles (sections 4.59–4.61).
36. **A false-alarm rate does not promise useful alerts.** Where little
    forest is cleared, 1 % false alarms outnumber real clearings more than
    thirty to one. Report the share of alerts that are real beside the
    false-alarm rate (section 4.61).
37. **Predict the share of real alerts before you start.** Last year's
    public loss map, with recall and false alarms from published tests, says
    whether a region's alerts will be mostly real at 19 of 23 tiles. Where
    well under half a percent of forest is cut a year, tighten the alert
    budget or narrow the area first (section 4.62).
38. **Cut the budget before you cut the map.** Sending fewer alerts, from
    the top of the ranking, raises their real share as much as watching only
    near old clearing, at a cost in recall either way. Narrow the area only
    in patchworks of small farms where new clearing hugs old plots
    (section 4.63).
39. **Choose which half to check by landscape.** Where the decay grade works
    (timber, pine, boreal), check its high grade first; it is both cleaner
    and finds more than sending fewer alerts. In small-farm and fire
    frontiers, soy and Borneo's oil palm, cut the budget instead
    (section 4.64).
40. **Check labels once a year; cloud only slows a fast check.** With both
    Sentinel-2 satellites (free European camera satellites), nearly every
    forest cell gets a clear look in each half of the year, even in the wet
    tropics. A clear look every month does not come, so do not plan on
    confirming single alerts on a clear image within weeks (section 4.65).
41. **Expect an optical backlog at year end.** Alerts raised in late
    November wait longest for a clear image, most of all in the boreal
    north; that is where a radar-only check matters most (section 4.66).
42. **Do not hold back the alerts the sky hides.** In Pará, Alberta, Riau
    and Central Kalimantan, alerts hidden by cloud are more often real than
    the alerts a clear image can check. Send them as radar-only alerts,
    ranked by decay time where that grade works (section 4.67).
43. **Never confirm on one optical look.** A single "not vegetated" pixel
    class is as common on untouched forest as on clearings; require it in at
    least half the clear looks after the alert. That rule works even in the
    Chiquitania, where the radar's own grade fails (section 4.68).
44. **Add the radar grade only where it works.** Averaging two graders helps
    when both are good and hurts when one is near a coin toss (the
    Chiquitania loses 0.15). Check the radar grade on a few labelled alerts
    first (section 4.69).
45. **A small check settles the big choices.** When one grader is far
    better, 25 checked alerts find it nearly every time; when they are
    close, picking wrong costs little. Rare clearing, as in the Congo basin,
    needs more checks (section 4.70).
46. **Read the scene class in its season.** The scene class is the land
    type an optical image gives each pixel. A late look confirms a hidden
    alert in temperate and boreal forest once the snow is gone. In winter,
    untouched forest reads bare, and in the wet season of the seasonal
    tropics, cleared ground reads green. Wait for late spring in the north
    and for the dry season in the tropics (section 4.71).
47. **In the tropics, confirm in the same dry season.** A northern clearing
    still reads bare a year later; a clearing in Pará mostly does not. Leave
    the months alone in the north, and send tropical alerts that stay hidden
    through the dry season on the radar grade alone (section 4.72).
48. **Do not score false alarms on the scene class.** A bare look confirms a
    clearing; a green one does not rule one out. Use the scene class to
    confirm alerts and to measure recall, and check a sample by eye to
    measure false alarms (section 4.73).
49. **Count a scene-class clearing only with a second source.** Keep it
    where the radar alerts on the cell or a later clear look still reads
    bare; drop it where neither does (section 4.74).

What comes next: section 8 gives a script that runs the first real NISAR
comparison on anyone's computer with a free NASA login. Section 6 lists the
measurements that would turn each lesson into a tested design rule.

## 1. The problem

Optical satellites cannot see through cloud, which covers tropical forest
for much of the year, and they see the treetops, not the ground below.
Radar sees through cloud. Coherence, written γ, compares the radar echo
from one ground cell on two passes of the satellite (its full name is
repeat-pass interferometric coherence). It runs from 0 (nothing in common)
to 1 (unchanged). Bare rock stays near 1. Water and moving canopy fall
toward 0. A disturbance changes what the radar bounces off, and so changes
γ.

The difficulty is that forests lose coherence on their own. Wind moves
leaves and branches. Rain and dew change how the trees reflect radar (their
dielectric constant). The pair's viewing geometry and time gap also set a
ceiling before the ground does anything. A detector has to tell "this cell
changed more than its kind of forest changes in 12 days" from "this was a
windy fortnight" or "this pair was 24 days apart".

NISAR's L-band waves (24 cm) are about four times longer than C-band's
(5.6 cm). Longer waves bounce off larger, steadier parts of the tree and
reach further in, so L-band coherence over forest should stay higher for
longer. Whether it stays high enough, often enough, to support a 12-day
disturbance alert is the open question this project is built to answer.

## 2. What the code does

The repository holds four Python packages and a TypeScript viewer in one
place (a monorepo).

| Part | What it does |
|---|---|
| `understory-core` | Finds and downloads NISAR GUNW products (processed radar pairs) from ASF. For each area of interest, builds a stack of coherence images over time, with each pair's perpendicular baseline (how far apart the satellite was on the two passes) and time gap, then cuts them into tiles and caches them. Holds the model of how coherence fades (`decorrelation.py`) and the public-data analysis behind every [REAL] result here (`public_coherence.py`). |
| `understory-detect` | Two detectors behind one interface, the scoring code, the kill criteria (pass/fail rules set in advance), generators of made-up test scenes, tests that plant fake changes (injection tests) and paper figures. |
| `understory-labels` | A versioned format for disturbance events (outline, date window, type, source, confidence), with importers for INPE DETER and OPERA DIST and a validator. |
| `understory-perf` | A load test that replays a 12-day cycle's work at real NISAR data sizes and reports whether it finishes before the next cycle. |
| `apps/viewer` | Reads benchmark reports and shows the review queue, map and kill-criteria table. |

**Detectors.**

- `v0-filters` compares each pixel with its own running median and flags
  drops that last and cluster together. It treats a 24-day pair or a large
  baseline as unusual everywhere, so a scene check then throws that pass
  away.
- `v1-physics` first predicts how much coherence each pair *should* lose: a
  geometry factor from the perpendicular baseline times a time factor that
  falls exponentially with the time gap. It divides the history by that
  prediction to estimate each pixel's own ceiling, then scores
  `z = (γ_pred − γ_obs) / σ_null`. Here σ_null is the expected spread of
  the coherence estimate for the stack's number of looks (samples averaged
  per cell), widened to allow for the ceiling estimate and for weather.
  Since version 0.2.0 it takes `direction: loss | gain | both`; `gain` and
  `both` exist because of the real result in section 4.

**Scoring and kill criteria.** The scoring code matches detected events to
labelled ones and reports event precision, recall, delay and the smallest
event it can detect. Three kill criteria were written down before any real
result: precision, smallest detectable event size, and how much earlier than
optical alerts it warns. A run on made-up (synthetic) data reports
`SYNTHETIC` for each of them. The pass or fail it *would* have given is kept
only to help debugging, so a synthetic benchmark can never be read as
evidence for the main claim.

**Reproducibility.** Every figure reads reports, never image stacks, and
records the sha256 fingerprint of what it read. `make paper` writes the
figures and Croissant 1.0 metadata for the benchmark suite. The same reports
give byte-identical figures on any machine.

## 3. Data

| Source | Band | Used for | Sign-in |
|---|---|---|---|
| Global Seasonal Sentinel-1 Interferometric Coherence (Kellndorfer et al. 2022) | C, VV | Seasonal median coherence at 6–48 days, Dec 2019–Nov 2020, 3″ grid, with a per-pixel decay fit | None |
| ESA WorldCover 2020 v100 | — | Land-cover class per cell (majority of 10 m pixels) | None |
| Hansen et al. Global Forest Change v1.11 | — | 2000 tree cover and year of loss per 30 m pixel, aggregated per cell | None |
| NISAR L2 GUNW (ASF) | L | The real benchmark | NASA Earthdata |
| OPERA DIST-ALERT-S1 | C | A reference detector to compare against | NASA Earthdata |

Every [REAL] number below comes from the first three rows, through
`uv run understory-public-coherence`, and is stored in
[`results/public-coherence/`](../results/public-coherence).

## 4. Real results at C-band [REAL]

**Method.** Each site is a 1° × 1° tile. Every 3-arcsecond cell in it
(about 93 m by 93 m × cos latitude; 0.4–0.9 ha at these sites) gets a land
cover and a forest-loss history:

- `stable-forest`: at least 70 % tree cover in 2000 and no loss through
  2023;
- `cut-during-2020`: closed forest with at least half its area lost in 2020;
- `forest-cut-later`: closed forest with at least half lost in 2022–23.
  This is still forest during the year the coherence data covers, in the
  kinds of places people clear. It is the control (the comparison group).

The control matters. Clearings happen near roads and forest edges, where
coherence may differ anyway. Comparing 2020 clearings with places cleared
two years later separates the effect of the clearing from the effect of the
place.

### 4.1 Clearing raises coherence

Mean 12-day coherence (share of cells above 0.2 in brackets):

| Site | Season | Stable forest | Control | Cleared in 2020 |
|---|---|---|---|---|
| Pará, Brazil | Dec–Feb | 0.040 | 0.044 (0 %) | 0.044 (0 %) |
| | Sep–Nov | 0.040 | 0.043 (0 %) | **0.135 (14 %)** |
| Oregon Coast Range | Dec–Feb | 0.069 | 0.070 (2 %) | 0.130 (18 %) |
| | Sep–Nov | 0.057 | 0.055 (0.1 %) | **0.186 (36 %)** |
| Virginia | Dec–Feb | 0.229 | 0.199 (41 %) | 0.232 (50 %) |
| | Sep–Nov | 0.102 | 0.102 (0.8 %) | **0.269 (70 %)** |

Cells (stable / control / cleared): Pará 746,400 / 31,736 / 23,318;
Oregon 521,420 / 20,182 / 9,702; Virginia 443,776 / 13,825 / 7,960. A fourth
site in the Sierra Madre Occidental had only 32 cells cleared in 2020 and is
left out of every comparison.

The control matches stable forest, so the difference comes from the
clearing. In Pará there is no difference in December–February; it grows
through the dry season, when most clearing there happens. The likely reason
is that bare or burned ground holds still between passes and tree canopy
does not.

![Mean 12-day coherence by season, for stable forest, forest cleared in 2022–23 and forest cleared in 2020, at three sites](figures/real-clearing-coherence.svg)

### 4.2 C-band forest sits at the floor

Over tree cover, mean 12-day coherence is 0.04–0.05 in Pará all year and
0.07–0.08 in Oregon and Virginia in summer. The data set's own per-pixel
decay time τ (how fast coherence fades) has a median of 1.3–2.1 days in
Pará, about 3 days in Oregon and 2.9–5.7 days in Virginia. (Values below the
6-day shortest repeat are extended from the fit, not measured.) With at
least 324 looks, the lowest value the estimate gives for ground with nothing
in common is about 0.04–0.05. So after 12 days most C-band forest cells have
nothing left to lose.

### 4.3 Detection: how well one value separates clearings from forest

For each cell and season we take one 12-day coherence value and ask how well
it ranks 2020 clearings above stable forest. The threshold is set so that
1 % (or 0.1 %) of stable-forest cells are flagged. Coherence is stored in
0.01 steps, so many cells tie at the threshold. As everywhere in this paper,
tied cells are counted in the share that makes the rate exactly 1 %.

September–November, coherence level as the score:

| Site | AUC vs stable forest | AUC vs control | Recall at 1 % false alarms | Recall at 0.1 % |
|---|---|---|---|---|
| Pará | 0.97 | 0.96 | 86 % | 62 % |
| Oregon Coast Range | 0.97 | 0.97 | 72 % | 26 % |
| Virginia | 0.96 | 0.96 | 66 % | 23 % |

What else the measurement shows:

- **Earlier in the year it is weaker.** In June–August, AUC is 0.85–0.87
  and recall at 1 % false alarms is 45–54 %. Some cells labelled as cleared
  in 2020 had likely not yet been cleared.
- **Subtracting each cell's own winter value helps only in Pará** (AUC
  0.94). It hurts in Oregon (0.77) and Virginia (0.85), where winter
  coherence varies a lot from cell to cell. A same-season value from the
  year before would be a better baseline; this one-year data set does not
  have it.
- **One percent is still a lot of forest.** It means about 10 km² of false
  alarms for every 1,000 km² of standing forest per season. A working alert
  system would need a second filter, such as requiring the change to last
  over several pairs, a minimum size, or a second sensor.

These are seasonal medians, not single pairs. The detector works pair by
pair, where noise is higher. So these numbers are an upper limit on what one
seasonal number can do, not the detector's score.

### 4.4 Partial clearing is the hard case

The cells in section 4.3 are at least half cleared. Keeping the same
threshold, we count how many closed-forest cells are found, grouped by the
share of each cell that Hansen records as lost in 2020 (September–November):

| Share of cell cleared | Pará | Oregon | Virginia |
|---|---|---|---|
| 75–100 % | 89 % | 78 % | 75 % |
| 50–75 % | 40 % | 36 % | 30 % |
| 30–50 % | 29 % | 23 % | 15 % |
| 15–30 % | 21 % | 16 % | 8 % |
| 5–15 % | 19 % | 10 % | 3 % |

![Share of cleared cells found at a 1 % false-alarm rate, by how much of the cell was cleared in 2020, at three sites](figures/real-partial-clearing.svg)

Recall falls by more than half between cells 75–100 % cleared and cells
50–75 % cleared. Below half, a cell is found 3 to 29 times more often than a
stable-forest cell is falsely flagged. That is a real but weak signal. Part
of it may come from cleared neighbours, since coherence was estimated over
windows of up to 7 × 7 cells. This is where L-band has the most to prove.
NISAR's disturbance requirement is set at more than 50 % canopy change,
which is the range where even C-band works; selective logging is not in
that range.

### 4.5 Coherence compared with backscatter

Backscatter is how much of the radar signal bounces back. Most radar alerts
for forest loss read backscatter, mainly the drop in its cross-polarised
part (VH) when trees are removed. Coherence is how alike two radar images
of the same spot, taken days apart, are. NISAR (a NASA and Indian radar
satellite) gives both, so the question is whether coherence adds anything.
The coherence data also include seasonal VH and VV backscatter
(terrain-flattened γ0). We fit the same simple model (class-balanced
logistic regression on each season and the winter baseline) to three sets
of inputs. We fit it on one half of each tile (a 1° by 1° square of land)
and score it on the other half, then swap the halves.

Results for September–November. Recall is the share of real clearings the
method finds. Here the cut-off is set so that 1 % of stable forest (forest
that was not cut) is wrongly flagged ("1 % false alarms"). Scores are on
the held-out half (east / west):

| Site | Coherence | Backscatter (VH + VV) | Both |
|---|---|---|---|
| Pará | 79 % / 88 % | 92 % / 92 % | 92 % / 96 % |
| Oregon Coast Range | 67 % / 82 % | 37 % / 40 % | 69 % / 84 % |
| Virginia | 77 % / 66 % | 63 % / 64 % | 80 % / 77 % |

AUC is a score from 0 to 1 of how well a method ranks clearings above
stable forest; 1 is perfect. In Pará, the VH drop since winter is a strong
signal by itself (AUC 0.97–0.98 with no model fitting). In Oregon it is
weak (0.74–0.79), and coherence does the detecting. Across both seasons,
both halves and all three sites (12 cases), the combined model has the
highest AUC, and its recall is the highest or within half a point of it. A
detector that reads backscatter alone would miss many conifer clearcuts
that coherence finds.

### 4.6 Does a model fitted in one forest work in another?

We fit the same models at one or two sites and test them at the third. We
use two thresholds (the cut-off score above which a cell is flagged). One
is set on the test site's own stable forest. The other is carried over from
where the model was fitted: the threshold that gave 1 % false alarms there.
Results for September–November, with the model fitted on the other two
sites together:

| Test site | Coherence AUC | Recall, local threshold | False alarms, carried threshold |
|---|---|---|---|
| Pará | 0.97 | 86 % | 0.02 % |
| Oregon Coast Range | 0.92 | 75 % | 0.8 % |
| Virginia | 0.96 | 72 % | 21 % |

The ranking carries over. With a local threshold, a coherence model fitted
elsewhere finds 62–86 % of clearings, about as many as a model fitted at
the site. The threshold does not carry over. A coherence threshold from
Pará flags 24 % of Oregon's stable forest and 90 % of Virginia's. One from
Virginia flags 0.01 % of Pará's and finds only a quarter of its clearings.
Backscatter carries over less well than coherence (AUC 0.75–0.95 at a new
site). A combined model fitted in Pará or Virginia does worse in Oregon
(AUC 0.93–0.94) than coherence alone fitted at the same place (0.97).

### 4.7 Seasons matter

Virginia's broadleaf forest has an average 12-day coherence (from two
images 12 days apart) of 0.27 in December–February and 0.07 in
June–August. A detector with one forest baseline for the whole year would
read every autumn leaf fall as widespread change. The baseline has to
change with the season, or the detector has to compare the same seasons.

### 4.8 Twelve forests: where it works and where it does not

Sections 4.3–4.7 cover the first three sites in detail. We then ran the
same analysis, unchanged, on nine more 1° tiles, picked for different kinds
of forest loss: oil-palm and pulpwood frontiers (where forest is being
cleared for new plantations) in Riau and Central Kalimantan (Indonesia),
small-farm clearing in the Congo basin (DR Congo), dry forest in Bolivia's
Chiquitania, managed northern (boreal) forest in Alberta and Sweden,
southern pine plantations in Georgia, and two Central American forest
frontiers that include protected areas, in Honduras's Mosquitia and
Guatemala's Petén. (A fourth original tile, in Mexico's Sierra Madre, has
too few 2020 clearings to score.) A cell is one square of the map, about
90 m across. The table gives one 12-day coherence value against stable
forest, recall at 1 % false alarms, and the combined
coherence-and-backscatter model of section 4.5 (average of the two
held-out halves):

| Site | Sep–Nov AUC | Sep–Nov recall | Best season (AUC, recall) | Recall, cells 75–100 % cleared | Combined model recall |
|---|---|---|---|---|---|
| Alberta, boreal | 0.98 | 74 % | Sep–Nov | 81 % | 91 % |
| Pará, Brazil | 0.97 | 86 % | Sep–Nov | 89 % | 94 % |
| Oregon Coast Range | 0.97 | 72 % | Sep–Nov | 78 % | 77 % |
| Virginia | 0.96 | 66 % | Sep–Nov | 75 % | 79 % |
| Sweden, boreal | 0.96 | 53 % | Sep–Nov | 63 % | 56 % |
| Central Kalimantan | 0.92 | 59 % | Sep–Nov | 69 % | 50 % |
| Chiquitania, Bolivia | 0.92 | 27 % | Sep–Nov | 29 % | 81 % |
| Georgia, pine | 0.87 | 39 % | Sep–Nov | 45 % | 62 % |
| Riau, Sumatra | 0.77 | 30 % | Mar–May (0.81, 36 %) | 32 % | 50 % |
| Mosquitia, Honduras | 0.75 | 11 % | Jun–Aug (0.87, 29 %) | 14 % | 26 % |
| Petén, Guatemala | 0.62 | 5 % | Jun–Aug (0.79, 13 %) | 6 % | 13 % |
| Congo basin, DR Congo | 0.62 | 6 % | Mar–May (0.73, 20 %) | 8 % | 10 % |

Four patterns:

- **Clearing of whole areas in managed and frontier forest is found.**
  Boreal, temperate and Amazon-frontier sites reach AUC 0.96–0.98 and find
  53–86 % of clearings at 1 % false alarms with a single value.
- **The measurement has to match the kind of damage.** In Chiquitania,
  coherence ranks clearings well (AUC 0.92) but finds only a quarter of
  them at 1 % false alarms. Fitted on half the tile, a backscatter model
  finds 83 % and a coherence model 34 %. In Sweden it is the reverse (6 %
  and 55 %). Chiquitania burned widely in 2019–2020, so much of its 2020
  loss is likely forest killed by fire. Fire may leave dead trees
  standing, which keep coherence low while VH backscatter falls. Hansen
  (the University of Maryland's forest-loss map, used here as the answer
  key) does not record the cause, so this is a likely explanation, not a
  measured one.
- **The timing of clearing within the year matters.** In Mosquitia, the
  average 12-day coherence of 2020 clearings is 0.06 in Dec–Feb, 0.17 in
  Jun–Aug and 0.10 in Sep–Nov, against 0.06 for stable forest all year.
  Petén shows the same rise and fall at lower levels. That fits the local
  practice of cutting trees in the dry season, burning them, then sowing
  pasture that grows back in the rains. But the labels do not record dates
  within the year. Section 4.20 finds that most of Petén's 2020 loss does
  not fit this pattern. Hurricanes Eta and Iota crossed Honduras in
  November 2020 and may add storm damage to the 2020 loss there. In Riau,
  2020 clearings are already twice as coherent as stable forest in Dec–Feb
  (0.09 against 0.04). So many were likely disturbed before 2020, and the
  label for the year of loss is late. Section 4.20 measures how much that
  costs.
- **Some loss is not seen at all.** At the Congo basin site, cells that
  Hansen records as 75–100 % cleared in 2020 are found 8 % of the time at
  1 % false alarms, and no season or set of inputs does much better. The
  reason is unknown. Possible causes: small plots that rotate, inside
  90 m cells; cut trees left where they fell; and loss after the last
  season in the data. Section 4.17 later finds that a season watch
  (checking every season, not only the year's end) on the VH drop finds
  59 % of the site's 2020 clearings. So what fails here is coherence, not
  radar.

The cross-site test of section 4.6 was rerun with all twelve sites
(`results/public-coherence/transfer-all-*.json`). In September–November, a
coherence model fitted on the other eleven sites together reaches AUC
0.94–0.98 at the five sites where a local fit also works well. Its
threshold, set for 1 % false alarms where it was fitted, gives 0–13 % at a
new site. A model fitted at any single other site gives 0–93 %: a third of
the 132 cases are above 5 % and another third below 0.2 %. Pooling many
forests shrinks the error but does not remove it, so each area still needs
its own threshold. The test also exposes label problems. In Riau, where
2020 loss was already visible in the winter baseline, the pooled coherence
model falls to AUC 0.58, against 0.77 for one value read locally. The
table above is `results/public-coherence/summary.json`, written by
`understory-public-summary`.

### 4.9 Does reading along lines find roads?

Section 4.4 shows that cells only partly cleared are rarely found one at a
time. A new road is the obvious case. It is long and thin, so it covers a
small share of every ~90 m cell it crosses. If the clearing is continuous,
the cells it crosses line up, and averaging along the line should lift a
faint signal above the noise. We tested this on all twelve sites, each in
its best season from section 4.8, with three scores per cell: the cell's
own 12-day coherence; the average over the 3 × 3 block around it, as a
check on plain smoothing; and the highest of four averages along 5-cell
lines through it (east-west, north-south and both diagonals). Each score's
threshold is set on stable forest at 1 % false alarms. Coherence is stored
in steps of 0.01, so some cells sit exactly at the threshold. We count
those tied cells in proportion, which holds every score to exactly 1 %.
That is why recall for the single value here is a few points higher than
in section 4.8, where tied cells were not counted.

The clearings tested are closed-forest cells cleared only in 2020, with
5–30 % of the cell cleared. They are split by the loss around them: on a
thin line (cleared neighbours on two opposite sides, uncleared neighbours
across them), on the edge of a larger clearing, or neither. The line test
finds cells on any thin line of loss: roads, but also strip clearings and
narrow edges. No road map is used. Recall is over all sites, each site
weighted by its number of cells. A site counts for a class only with at
least 50 such cells, so Alberta (41 thin-line cells) is left out of the
first row [REAL]:

| Cells | Count | One cell | 3 × 3 mean | Best 5-cell line |
|---|---|---|---|---|
| 5–30 % cleared, on a thin line | 2,748 | 8.9 % | 11.0 % | 10.6 % |
| 5–30 % cleared, on a clearing edge | 21,001 | 8.1 % | 10.2 % | 9.7 % |
| 5–30 % cleared, other | 27,039 | 7.0 % | 8.2 % | 7.6 % |
| 75–100 % cleared | 114,509 | 55.8 % | 54.0 % | 48.2 % |

Reading along lines is no better than plain averaging. Both lift partly
cleared cells by one to two points, about a fifth. Both lose recall on
fully cleared cells, because the clearing's own value is diluted by forest
around it; the line loses more. The 3 × 3 average is at least as good as
the line on thin-line cells at 8 of the 11 sites with enough of them. The
line clearly helps only where the single value is weakest: in the Congo
basin, thin-line cells are found 22 % of the time against 5 % one at a
time (179 cells), and in Georgia 12 % against 6 % (78 cells). In Oregon
and Sweden, where clearings are compact harvest areas, the line halves
recall on thin-line cells.

The lesson: at ~90 m, the limit is the cell, not the detector. A 10–15 m
road covers 11–16 % of a 93 m cell. No amount of averaging along the road
recovers what the cell has already averaged away. NISAR's wrapped
interferograms (images that compare two radar passes) have 20 m cells,
where the same road would cover half or more of each cell it crosses; at
that share, section 4.4 finds a quarter to a third of cells with C-band
(Sentinel-1's shorter waves) [PREDICTION, untested]. Smaller cells average
fewer radar samples ("looks"), so their coherence is noisier. Whether that
cancels the gain is open until 20 m data are tested. The result is
`results/public-coherence/line-reading.json`, written by
`understory-line-reading`.

### 4.10 Watching every season instead of reading the year's end

Section 4.8 found Central American clearings that show up in June–August
and fade by September–November. A detector that reads one value at the
end of the year misses them. One that watches every season should not, but
it pays a price: stable forest also gets more chances to look unusual. We
measured that trade-off on all twelve sites. Each season's 12-day
coherence is ranked against that season's own stable forest, so a winter
without leaves does not read as change. The watch takes each cell's
highest rank over March–May, June–August and September–November. Every
score's threshold is set on stable forest at exactly 1 % false alarms, so
the watch bears the full cost of looking three times. Recall for all
closed-forest cells cleared only in 2020 [REAL]:

| Site | Sep–Nov value | Three-season watch | Best single season, chosen after the fact |
|---|---|---|---|
| Pará, Brazil | 86 % | 83 % | 86 % (Sep–Nov) |
| Alberta, boreal | 74 % | 72 % | 74 % (Sep–Nov) |
| Oregon Coast Range | 72 % | 67 % | 72 % (Sep–Nov) |
| Virginia | 66 % | 65 % | 66 % (Sep–Nov) |
| Central Kalimantan | 59 % | 59 % | 59 % (Sep–Nov) |
| Sweden, boreal | 53 % | 45 % | 53 % (Sep–Nov) |
| Georgia, pine | 39 % | 39 % | 39 % (Sep–Nov) |
| Riau, Sumatra | 30 % | 57 % | 36 % (Mar–May) |
| Chiquitania, Bolivia | 27 % | 34 % | 29 % (Jun–Aug) |
| Mosquitia, Honduras | 11 % | 24 % | 29 % (Jun–Aug) |
| Petén, Guatemala | 5 % | 11 % | 13 % (Jun–Aug) |
| Congo basin, DR Congo | 6 % | 23 % | 20 % (Mar–May) |
| **Mean of the twelve** | **44 %** | **48 %** | **48 %** |

Three things follow:

- **Where loss is seasonal or small, watching doubles what is found.**
  Recall roughly doubles in Mosquitia, Petén and Riau, and nearly
  quadruples in the Congo basin, where a single value failed. In the Congo
  basin and Riau the watch beats every single season, because different
  clearings show up in different seasons.
- **Where whole areas are cleared, watching costs a little.** At the seven
  sites where September–November is already the best season, the watch
  finds 0–8 points fewer clearings at the same false-alarm rate (Sweden
  loses the most, 53 % to 45 %). That is the price of the higher
  threshold.
- **On average the watch matches the best season without knowing it in
  advance.** The best single season can only be picked after seeing the
  answers. The watch needs no such choice and averages 48 %, against 44 %
  for the year-end value. In Mosquitia and Petén it reaches about 80 % of
  what the best season finds.

Adding December–February to the watch changes little except in Riau, where
it lifts recall to 72 %. That is not a real detection gain. The winter
season is before 2020, and section 4.8 shows Riau's 2020 loss was already
visible then, so the label is late. Seasonal medians are smoother than
single 12-day pairs, so a real watch over every NISAR pass will face more
noise than this. The direction of the trade-off is the result, not the
exact numbers. The result is `results/public-coherence/season-watch.json`,
written by `understory-season-watch`.

### 4.11 How much known forest does a region need to set its own threshold?

Sections 4.6 and 4.8 show that thresholds must be set locally, against
forest known to be standing. Someone has to mark that forest, so the
practical question is how much, and where. At each site, in its best
season, we set the 1 % threshold from a sample of stable forest. Then we
measured the false-alarm rate it actually gives over all of the site's
stable forest. Each sampling design was drawn up to 200 times; a design
that fit fewer than 20 times is left out [REAL]:

| Reference forest | Stable cells | Draws within 0.5–2 % false alarms, range over sites | Median false alarms, range over sites |
|---|---|---|---|
| Cells scattered at random over the tile | 60–100 | 41–65 % | 0.7–1.3 % |
| Cells scattered at random over the tile | 230–400 | 71–90 % | about 1 % |
| Cells scattered at random over the tile | 850–1,600 | 96–100 % | about 1 % |
| One square block, 7–14 km², at least half stable forest | 850–1,600 | 6–90 % | 1.1–10.7 % |
| One square block, 130–220 km² (nine sites with room) | 13,000–25,000 | 3–97 % | 0.7–10.9 % |
| 64 small blocks of 10 × 10 cells spread over the tile (eleven sites with room) | 4,100–6,200 | 2–100 % | 0.95–3.4 % |

About a thousand stable cells, drawn at random across the region, set the
threshold within a factor of two of the target almost every time, at every
site. A block of intact forest does not, however large. At nine of the
twelve sites a 7–14 km² block gives a median of 3–11 % false alarms, three
to eleven times the target. Growing the block to 200 km² still leaves 1.8
to 11 times the target at seven of the nine sites large enough to test it.
Even 64 small blocks spread over the tile leave the median above twice the
target at five of the eleven sites with room for them.

The cause is where blocks can go. Blocks that are mostly stable forest lie
away from past clearing, and stable forest next to past clearing is where
false alarms come from. With one threshold for the whole tile, stable
cells within two cells (about 180 m) of any Hansen loss since 2001 are
flagged 1.1–3.2 % of the time at eight of the twelve sites, against
0–0.4 % for cells more than ten cells away. Alberta and Sweden show a
weaker version of the same pattern. Virginia and the Congo basin show
none, and they are the two sites where a block comes closest to the
target (median 1.1–1.2 %).

The design rule: the reference forest must look like the forest the
detector will watch, edges included. The inside of an untouched reserve,
the natural thing to mark as "known stable", is the wrong reference for a
landscape that is being cleared. These data do not settle why forest next
to old clearings looks more coherent. Possible causes: edge effects;
damage Hansen does not record; and coherence windows of up to 7 × 7 cells
that mix in nearby cleared ground. The result is
`results/public-coherence/local-calibration.json`, written by
`understory-local-calibration`.

### 4.12 Should the threshold be stricter next to old clearings?

Section 4.11 traced false alarms to stable forest next to past clearing.
The obvious fix is a separate threshold for each band of distance to
earlier loss: stricter near old clearings, looser deep in the forest. We
built it with four bands (within 2 cells, 2–5, 5–10 and more than 10 cells
of Hansen loss recorded in 2001–2019, so a 2020 clearing is never measured
against itself). Like the single threshold, it is held to exactly 1 %
false alarms over all stable forest. Each site is read in its best season
[REAL]:

| Site | 2020 clearings within 2 cells of earlier loss | Stable forest within 2 cells | One threshold | One threshold per band |
|---|---|---|---|---|
| Pará, Brazil | 34 % | 18 % | 86 % | 83 % |
| Oregon Coast Range | 64 % | 36 % | 72 % | 69 % |
| Virginia | 66 % | 47 % | 66 % | 67 % |
| Riau, Sumatra | 50 % | 47 % | 36 % | 36 % |
| Central Kalimantan | 55 % | 47 % | 59 % | 56 % |
| Congo basin, DR Congo | 93 % | 8 % | 20 % | 20 % |
| Chiquitania, Bolivia | 59 % | 23 % | 27 % | 20 % |
| Alberta, boreal | 45 % | 38 % | 74 % | 74 % |
| Sweden, boreal | 65 % | 58 % | 53 % | 53 % |
| Georgia, pine | 86 % | 68 % | 39 % | 38 % |
| Mosquitia, Honduras | 78 % | 40 % | 29 % | 26 % |
| Petén, Guatemala | 65 % | 25 % | 13 % | 10 % |

Splitting the threshold does not help. It finds 1–7 points fewer 2020
clearings at seven sites and changes recall by less than 1.5 points at the
other five. The reason is in the first two columns: new clearing sits next
to old clearing. Between a third (Pará) and nine-tenths (Congo basin) of
2020 clearings lie within two cells, about 180 m, of earlier loss. At six
sites they are 1.8 to 12 times as likely to be there as stable forest is.
A stricter threshold near old clearings is stricter exactly where most new
clearing happens.

So the forest that causes false alarms and the forest that gets cleared
next are largely the same: the edge of existing clearings. That fits
published work finding that road building came before or alongside most
local forest loss (Engert et al. 2024). It also means some "false alarms"
at edges may be disturbance Hansen does not record, though these data
cannot show that. For a monitoring programme, the practical lesson is the
opposite of the obvious one: look harder at edges, not less. The result is
`results/public-coherence/edge-threshold.json`, written by
`understory-edge-threshold`.

### 4.13 How much of a year's clearing lies next to earlier clearing?

Section 4.12 found most 2020 clearing close to earlier loss. If attention
is limited, a monitoring programme could watch a band around existing
clearings first. This needs no radar, only the public labels, so we
measured it directly. For a band of a given width around all loss Hansen
records before a target year, what share of that year's clearing falls
inside it, and what share of the remaining forest does it cover?
Everything is weighted by area on the ~90 m grid, for forest with at least
70 % tree cover in 2000. We ran it for 2020 and again for 2021, each year
using only earlier loss, as a check on a year not used before [REAL]:

| Site | 2020: clearing within 2 cells, in this share of forest | 2020: band holding 90 % of clearing, forest covered | 2021: clearing within 2 cells, in this share of forest | 2021: band holding 90 % of clearing, forest covered |
|---|---|---|---|---|
| Pará, Brazil | 49 % in 30 % | 10 cells, 78 % | 44 % in 31 % | 10 cells, 79 % |
| Oregon Coast Range | 69 % in 48 % | 5 cells, 77 % | 74 % in 49 % | 5 cells, 78 % |
| Virginia | 74 % in 61 % | 5 cells, 90 % | 76 % in 62 % | 5 cells, 91 % |
| Riau, Sumatra | 66 % in 70 % | 10 cells, 98 % | 77 % in 72 % | 5 cells, 90 % |
| Central Kalimantan | 71 % in 62 % | 10 cells, 95 % | 82 % in 64 % | 5 cells, 85 % |
| Congo basin, DR Congo | 98 % in 17 % | 1 cell, 12 % | 98 % in 16 % | 1 cell, 12 % |
| Chiquitania, Bolivia | 68 % in 33 % | 5 cells, 64 % | 53 % in 33 % | 10 cells, 87 % |
| Alberta, boreal | 48 % in 48 % | 10 cells, 96 % | 53 % in 49 % | 10 cells, 96 % |
| Sweden, boreal | 72 % in 69 % | 5 cells, 95 % | 74 % in 72 % | 5 cells, 96 % |
| Georgia, pine | 91 % in 83 % | 2 cells, 83 % | 87 % in 83 % | 3 cells, 92 % |
| Mosquitia, Honduras | 85 % in 60 % | 3 cells, 69 % | 80 % in 61 % | 5 cells, 80 % |
| Petén, Guatemala | 74 % in 46 % | 5 cells, 66 % | 93 % in 47 % | 2 cells, 47 % |

Three kinds of landscape show up, in both years:

- **Small farms that rotate: almost all new clearing is next to old.** At
  the Congo basin site, 98 % of the year's clearing lies within two cells
  of earlier loss, a band holding 16–17 % of the standing forest. And 90 %
  lies within one cell, in 12 % of the forest. Watching an eighth of the
  forest would cover nine-tenths of new clearing. The same pattern explains
  why this site defeats the single-value detector (section 4.8): new plots
  are small and sit among old ones.
- **Frontiers: a real but modest saving.** In Pará, Chiquitania, Mosquitia
  and Petén, the two-cell band holds 1.3–2.1 times its share of new
  clearing. But covering 90 % of it takes a band of 2–10 cells that spans
  47–87 % of the forest.
- **Managed forest: no shortcut.** In Sweden, Alberta, Georgia, Riau and
  Central Kalimantan, nearly all forest is already close to past harvest,
  so the band that holds 90 % of clearing covers 83–98 % of the forest.
  Oregon and Virginia sit between the frontiers and this group (77–91 %).

This describes where clearing happens across a 1° tile, using the labels
alone. It is not a forecast for any particular place and says nothing
about who clears. The result is `results/public-coherence/frontier.json`,
written by `understory-frontier`.

### 4.14 Does a threshold set nearby hold next door?

Sections 4.3–4.13 set each threshold on a site's own stable forest and
score on the same site. A real user would set it on forest they already
know and apply it to forest they are watching. We tested that end to end.
We split each 1° tile into an east half and a west half and drew 1,000
stable-forest cells at random in one half (the sample size section 4.11
recommends). From those cells alone we set both the year-end threshold and
the season watch (section 4.10), then scored the other half. Each
direction gets 50 draws; the target is 1 % false alarms. The halves are
about 50 km apart, centre to centre [REAL]:

| Site | Stable forest within 2 cells of earlier loss, east / west | Year-end false alarms, east sets west / west sets east | Season-watch false alarms, same | Year-end recall (median) | Season-watch recall (median) |
|---|---|---|---|---|---|
| Pará, Brazil | 32 % / 12 % | 0.1 % / 3.7 % | 0.2 % / 4.4 % | 85 % | 84 % |
| Oregon Coast Range | 47 % / 29 % | 0.5 % / 1.9 % | 0.7 % / 1.8 % | 73 % | 69 % |
| Virginia | 54 % / 42 % | 2.0 % / 0.5 % | 3.9 % / 0.8 % | 68 % | 71 % |
| Riau, Sumatra | 63 % / 38 % | 2.1 % / 0.5 % | 2.1 % / 0.7 % | 32 % | 61 % |
| Central Kalimantan | 41 % / 54 % | 1.1 % / 0.9 % | 1.8 % / 0.7 % | 47 % | 49 % |
| Congo basin, DR Congo | 11 % / 5 % | 1.2 % / 0.8 % | 1.5 % / 0.9 % | 6 % | 24 % |
| Chiquitania, Bolivia | 19 % / 26 % | 5.4 % / 0.0 % | 6.1 % / 0.1 % | 42 % | 46 % |
| Alberta, boreal | 40 % / 35 % | 0.3 % / 2.5 % | 1.0 % / 2.2 % | 77 % | 75 % |
| Sweden, boreal | 59 % / 56 % | 0.7 % / 1.6 % | 1.1 % / 1.3 % | 53 % | 45 % |
| Georgia, pine | 65 % / 72 % | 0.3 % / 3.5 % | 1.1 % / 2.1 % | 40 % | 41 % |
| Mosquitia, Honduras | 29 % / 57 % | 8.2 % / 0.1 % | 10.4 % / 0.1 % | 13 % | 25 % |
| Petén, Guatemala | 16 % / 63 % | 4.2 % / 0.2 % | 12.5 % / 0.2 % | 5 % | 13 % |

What this shows:

- **At half the sites a threshold does not carry 50 km.** At Oregon,
  Virginia, Riau, Central Kalimantan, the Congo basin and Sweden, the
  year-end threshold set in one half gives 0.5–2.1 % false alarms in the
  other, within about a factor of two of the target in both directions. At
  Pará, Chiquitania, Alberta, Georgia, Mosquitia and Petén, one direction
  gives 2.5–8.2 % and the other 0.0–0.3 %. The season watch behaves the
  same way and is worse in Petén (12.5 %), because it gets three chances at
  each cell. Section 4.11's thousand cells set the threshold well only when
  they come from the forest being watched.
- **Where the halves differ in how broken up the forest is, the error has
  a direction.** At five of the six failing sites, the overshoot happens
  when the threshold is set on the half with less forest next to earlier
  loss and used on the half with more. Petén's east half has 16 % of its
  stable forest near old loss and its west half 63 %, and the east half's
  threshold gives 4.2 % false alarms in the west. That is section 4.11's
  finding at the scale of a landscape. But section 4.15 shows that matching
  the share does not remove the overshoot except in Petén, so the share is
  more a symptom than the cause. It does not explain everything either:
  Georgia overshoots the other way, and Riau and Virginia have gaps as
  large as Pará's and still hold. Terrain, plantation type and look
  geometry (the angle the radar views from) also differ between halves,
  and we have not separated them.
- **The season watch's gains survive where its threshold does.** With
  nothing tuned on the scored cells, the watch still lifts median recall
  from 32 % to 61 % in Riau and from 6 % to 24 % in the Congo basin, at
  about 1 % false alarms in both directions. Its higher recall in Mosquitia
  and Petén comes partly from the direction that overshoots, so those two
  gains should not be taken at face value here.

For NISAR, this gives a design rule for anyone building a monitoring
system: set thresholds inside the area being watched, and check them
against the share of forest near earlier clearing before using them
anywhere else. The medians pool both directions and all 100 draws; the
results for each direction are in `results/public-coherence/held-out.json`,
written by `understory-held-out`.

### 4.15 Can the threshold be set for the forest being watched?

A threshold is the score above which a cell (one map square) is flagged
as cleared. It is set so a chosen share of stable forest (forest the
answer key says was not cut) is flagged by mistake: the false-alarm rate. Section 4.14 found that a threshold set on forest
50 km away gives too many false alarms at half the sites. We tried three
fixes on the same east–west splits of each site. None uses the answer key
("labels") for 2020.

- Matching: pick the 1,000 cells used to set the threshold so that the
  share of them near earlier loss equals the share in the watched half.
- Shifting: keep the plain threshold, but shift the watched half's values
  by the difference in each season's trimmed mean of forest (the mean of
  the middle 80 %).
- Self: pick the 1,000 cells from the watched half's own forest, as a
  forest map from the end of 2019 shows it. The few per cent of it cut in
  2020 stay in the sample.

Values are for the year's end, in the worse of the two directions, with a
1 % false-alarm target [REAL]:

| Site | False alarms: plain | Matched | Shifted | Self | Watched forest cleared in 2020 | Recall: plain → self (mean of both directions) |
|---|---|---|---|---|---|---|
| Pará, Brazil | 3.6 % | 3.5 % | 2.7 % | 0.1 % | 1.0–5.4 % | 85 % → 51 % |
| Oregon Coast Range | 1.9 % | 1.6 % | 1.7 % | 0.3 % | 1.5–1.7 % | 71 % → 48 % |
| Virginia | 2.1 % | 2.1 % | 1.8 % | 0.4 % | 1.2–1.7 % | 68 % → 47 % |
| Riau, Sumatra | 1.9 % | 3.3 % | 1.6 % | 0.3 % | 4.8–7.0 % | 37 % → 14 % |
| Central Kalimantan | 1.1 % | 1.1 % | 1.3 % | 0.8 % | 0.5–1.7 % | 52 % → 37 % |
| Congo basin, DR Congo | 1.2 % | 1.3 % | 3.2 % | 1.0 % | 0.1–0.3 % | 6 % → 6 % |
| Chiquitania, Bolivia | 5.5 % | 5.3 % | 6.4 % | 1.0 % | 0.8–1.2 % | 40 % → 32 % |
| Alberta, boreal | 2.7 % | 2.5 % | 2.7 % | 0.2 % | 1.7–2.7 % | 76 % → 42 % |
| Sweden, boreal | 1.6 % | 1.6 % | 1.2 % | 0.3 % | 1.9–2.5 % | 53 % → 29 % |
| Georgia, pine | 3.6 % | 3.3 % | 2.0 % | 0.2 % | 2.7–3.1 % | 42 % → 25 % |
| Mosquitia, Honduras | 8.1 % | 5.7 % | 6.4 % | 1.0 % | 1.7–1.9 % | 15 % → 13 % |
| Petén, Guatemala | 4.5 % | 2.1 % | 3.2 % | 0.8 % | 2.8–6.0 % | 6 % → 4 % |

What this shows:

- **Matching the sample does not fix it.** Picking the sample with the
  watched half's share of forest near old loss halves the excess in
  Petén (4.5 % to 2.1 %, and 14.8 % to 3.4 % for the season watch, which
  checks every season and flags a cell if any season looks unusual) and
  helps a little in Mosquitia. It leaves Pará, Chiquitania, Alberta and
  Georgia where they were and makes Riau worse. So the link to broken-up
  forest in section 4.14 is mostly a side effect, not the cause.
- **Shifting the level does not fix it either.** It helps in Georgia
  (3.6 % to 2.0 %) and a little in Petén and Mosquitia, and breaks the
  Congo basin (1.2 % to 3.2 %). The halves differ in forest's highest
  coherence values (coherence: how alike two radar images of a spot,
  days apart, are), where false alarms come from, not in the typical value.
- **Only a threshold set on the watched forest itself never overshoots.**
  Self-set thresholds give 0.0–1.0 % false alarms at every site in both
  directions, with no labels for the year being scored. The cost is
  recall, the share of real clearings found. The year's clearings are in
  the sample and have its highest scores, so the threshold rises above
  many of them. Mean recall over the twelve sites falls from 46 % to
  29 %, by 15–34 points at eight sites. Where little forest is cut (the
  Congo basin, 0.1–0.3 %) it costs nothing. The season watch behaves the
  same way (at most 1.1 % false alarms, recall down by up to 46 points in
  Riau).

This makes a monitoring programme's choice open instead of hidden.
A threshold brought in from nearby keeps recall but risks two to eight
times the intended false alarms, with no warning. A threshold set on the
watched forest keeps its false-alarm promise and gives up recall in
proportion to how fast the forest is being cut. A possible middle path,
not tested here: set the threshold on the watched forest after removing
cells already flagged in earlier passes, so fewer of the sample's top
scores are the clearings being looked for. The result is
`results/public-coherence/matched-calibration.json`, written by
`understory-matched-calibration`.

### 4.16 Can a self-set threshold win back what it misses?

Section 4.15 found that a threshold set on the watched forest keeps its
false-alarm promise but loses recall, because the year's clearings are in
its sample. A monitor that runs all year can drop cells it has already
flagged before setting the next threshold. We tested this on each whole
tile (the 1° by 1° square of land that holds a site), with no labels for
2020. Start from forest standing at the end of 2019. In March–May,
June–August and September–November in turn, set that season's threshold
on that forest so it uses a third of the 1 % yearly false-alarm budget,
and flag the cells above it. The plain self-set watch sets each season on
the whole forest. The cleaned watch first drops cells flagged in earlier
seasons. Labels are used only to score the result [REAL]:

| Site | Forest cleared in 2020 | Self-set, Sep–Nov only | Self-set watch | Cleaned watch | Cleaned watch false alarms |
|---|---|---|---|---|---|
| Pará, Brazil | 2.6 % | 37 % | 21 % | 29 % | 0.19 % |
| Oregon Coast Range | 1.6 % | 46 % | 27 % | 43 % | 0.29 % |
| Virginia | 1.5 % | 47 % | 28 % | 45 % | 0.34 % |
| Riau, Sumatra | 6.2 % | 12 % | 9 % | 12 % | 0.21 % |
| Central Kalimantan | 1.2 % | 46 % | 35 % | 47 % | 0.31 % |
| Congo basin, DR Congo | 0.2 % | 7 % | 24 % | 25 % | 0.93 % |
| Chiquitania, Bolivia | 1.0 % | 22 % | 24 % | 30 % | 0.66 % |
| Alberta, boreal | 2.2 % | 42 % | 25 % | 36 % | 0.22 % |
| Sweden, boreal | 2.2 % | 29 % | 12 % | 21 % | 0.51 % |
| Georgia, pine | 2.9 % | 25 % | 15 % | 23 % | 0.35 % |
| Mosquitia, Honduras | 1.8 % | 10 % | 14 % | 16 % | 0.68 % |
| Petén, Guatemala | 3.6 % | 4 % | 5 % | 7 % | 0.62 % |
| **Mean of the twelve** | | **27 %** | **20 %** | **28 %** | |

Recall is for all 2020 clearings in that forest; false alarms are counted
on its stable part.

- **Dropping flagged cells helps the watch, by up to 17 points.** It
  raises the self-set watch's mean recall from 20 % to 28 %. The gain is
  largest in Oregon, Virginia and Central Kalimantan, where early
  clearings had been hiding later ones.
- **It does not close the gap to a threshold set with labels.** On
  average the cleaned watch only matches the self-set year-end value. It
  wins where loss is seasonal or small (the Congo basin 7 % to 25 %,
  Chiquitania 22 % to 30 %, Mosquitia 10 % to 16 %) and loses up to 8
  points where whole areas are cleared at once (Pará, Sweden). Both are
  far below the 48 % a watch reaches when its threshold is set on
  labelled stable forest (section 4.10).
- **The limit is the budget.** Each season can flag only a third of 1 %
  of the forest, so it can drop at most that much before the next season.
  Where more of the forest than that is cut, as in Riau (6.2 %) and Petén
  (3.6 %), the top scores stay full of clearings and the gain is small.
  For the same reason the budget goes unspent: false alarms are
  0.19–0.35 % at seven sites, against the 1 % allowed. A self-set
  threshold is cautious by design, by an amount that depends on how fast
  the forest is being cut, which a user does not know in advance.

So the practical choice in section 4.15 stands: labelled stable forest in
the watched area is worth having. Without it, run the season watch with
flagged cells dropped, and expect about two-fifths fewer clearings found
than labels would give. The result is
`results/public-coherence/sequential-calibration.json`, written by
`understory-sequential-calibration`.

### 4.17 Watching coherence and backscatter together

Backscatter is how much of the radar signal bounces back. Section 4.5
found that the VH drop (the fall since winter in the cross-polarised, VH,
part of that signal) finds clearings that coherence misses, and the other
way round. But that section fitted a model on labels and used only
September–November. Section 4.10 found that watching every season beats
reading the year's end. We combined the two with nothing fitted. For
March–May, June–August and September–November, each cell's 12-day VV
coherence (from two images 12 days apart) and its VH drop since
December–February are ranked against that season's stable forest. The
watch keeps each cell's highest rank over the seasons, for one signal or
both. Every score is set at exactly 1 % false alarms on stable forest, so
a score that looks at more seasons and signals pays for it. VH coherence
would be the natural second signal, but the public data set has coherence
for VV only. To check that a score responds to clearing and not to
whatever makes forest likely to be cut, we also report the share it flags
of forest cut only in 2021–2023 [REAL]:

| Site | Coherence, Sep–Nov | Coherence watch | VH-drop watch | Both, Sep–Nov | Both watch | Both watch, forest cut later |
|---|---|---|---|---|---|---|
| Pará, Brazil | 86 % | 83 % | 89 % | 93 % | 92 % | 3.1 % |
| Oregon Coast Range | 72 % | 67 % | 34 % | 66 % | 62 % | 0.4 % |
| Virginia | 66 % | 65 % | 57 % | 69 % | 67 % | 0.5 % |
| Riau, Sumatra | 30 % | 57 % | 36 % | 26 % | 43 % | 0.5 % |
| Central Kalimantan | 59 % | 59 % | 47 % | 59 % | 58 % | 1.4 % |
| Congo basin, DR Congo | 6 % | 23 % | 59 % | 19 % | 61 % | 1.3 % |
| Chiquitania, Bolivia | 27 % | 34 % | 81 % | 82 % | 80 % | 1.4 % |
| Alberta, boreal | 74 % | 72 % | 48 % | 79 % | 75 % | 1.8 % |
| Sweden, boreal | 53 % | 45 % | 30 % | 44 % | 42 % | 0.4 % |
| Georgia, pine | 39 % | 39 % | 18 % | 40 % | 39 % | 0.2 % |
| Mosquitia, Honduras | 11 % | 24 % | 39 % | 26 % | 40 % | 0.5 % |
| Petén, Guatemala | 5 % | 11 % | 26 % | 10 % | 20 % | 0.8 % |
| **Mean of the twelve** | **44 %** | **48 %** | **47 %** | **51 %** | **56 %** | |

Recall is for all closed-forest cells cleared only in 2020, at 1 % false
alarms on stable forest.

- **The Congo basin site is not invisible to radar, only to coherence.**
  Watching the VH drop finds 59 % of its 2020 clearings, against 6 % for
  year-end coherence and 23 % for the coherence watch. The drop is
  largest in March–May (60 % found in that season alone) and falls to
  18 % by September–November. Forest cut there only in later years is
  flagged 1.2 % of the time, close to the 1 % on stable forest. So the
  signal comes from the 2020 clearing, not from places where farming
  moves from plot to plot. Lesson 7 is changed to match.
- **Watching both signals is the best rule that needs no choice per
  site.** Its mean recall is 56 %, against 48 % for the coherence watch
  and 51 % for both signals read at the year's end. Picking the better
  single-signal watch per site after the fact gives 58 %,
  so the combined watch gets nearly all of what knowing the forest in
  advance would give.
- **It costs most in managed conifer forest.** In Sweden and Oregon,
  where clear-cuts show in coherence and VH adds noise, the combined
  watch finds 42 % and 62 %, against 53 % and 72 % for year-end
  coherence. At the other ten sites it is within 1.5 points of year-end
  coherence or better.
- **Forest cut later is flagged more often in Pará, at 3.1 %.** There,
  some forest cut in 2021–2023 may already have been damaged or burned in
  2020, which neither signal can tell apart from clearing. At the other
  eleven sites the share is 0.2–1.8 %.
- **A third signal, the VV backscatter drop, adds half a point.**
  Watching it beside the other two moves mean recall from 56.5 % to
  57.0 %. It helps in Riau (43 % to 53 %), the Congo basin (61 % to 68 %)
  and Petén (20 % to 24 %), and costs 2–4 points in Oregon, Georgia and
  Alberta. Two signals are the better default. NISAR (a NASA and Indian
  radar satellite with longer L-band waves) uses HH, not VV, as its
  like-polarised channel over most land, so this says little about NISAR
  until HH is tested.

![Share of 2020 clearings found at each site by a season watch on VV coherence alone and with the VH drop, with and without labelled stable forest](figures/real-two-signal.svg)

The figure shows sections 4.17 and 4.19 side by side. Without labels every
number is lower, but the second signal moves the same sites the same way:
far up in Chiquitania and the Congo basin, a little down in managed
conifer.

So the second signal does what the season watch did for timing: it turns
the method's failures (the Congo basin, Mosquitia, Petén and Chiquitania)
into partial successes, at a cost only in managed conifer. NISAR measures
both coherence and backscatter at L-band. Over most land its
polarisations are HH and HV, so the cross-polarised drop there is in HV.
At L-band, HV responds more to woody biomass (the amount of wood) than at
C-band. The combined watch, with HV in place of VH, is the first rule to
rerun on NISAR data [PREDICTION,
untested]. The result is
`results/public-coherence/two-signal-watch.json`, written by
`understory-two-signal-watch`.

### 4.18 Does the two-signal watch hold on forest it never saw?

Section 4.17 set every threshold on all of a site's stable forest. We put
the coherence watch and the two-signal watch through the full test of
section 4.14. Split each tile into east and west halves. Pick 1,000
calibration cells (the cells used to set the threshold), rank every season
and signal against them, set the threshold on those cells at 1 %, and
score the other half. Do 50 draws each way. The cells come either from
stable forest in the other half (borrowed, which needs labels) or from any
forest standing at the end of 2019, in the watched half itself (self-set,
no 2020 labels, as in section 4.15). Each table entry gives false alarms
in the worse direction and mean recall of the two directions [REAL]:

| Site | Borrowed, coherence watch | Borrowed, both watch | Self-set, coherence watch | Self-set, both watch |
|---|---|---|---|---|
| Pará, Brazil | 4.9 % / 82 % | 5.8 % / 90 % | 0.3 % / 42 % | 0.4 % / 37 % |
| Oregon Coast Range | 1.9 % / 68 % | 3.4 % / 64 % | 0.4 % / 42 % | 0.5 % / 38 % |
| Virginia | 3.6 % / 69 % | 3.4 % / 71 % | 0.5 % / 42 % | 0.5 % / 48 % |
| Riau, Sumatra | 2.1 % / 63 % | 1.5 % / 51 % | 0.3 % / 15 % | 0.2 % / 16 % |
| Central Kalimantan | 1.8 % / 53 % | 3.1 % / 56 % | 0.8 % / 36 % | 0.9 % / 38 % |
| Congo basin, DR Congo | 1.5 % / 24 % | 1.4 % / 65 % | 1.0 % / 22 % | 1.1 % / 61 % |
| Chiquitania, Bolivia | 6.2 % / 49 % | 6.4 % / 82 % | 1.0 % / 34 % | 0.8 % / 52 % |
| Alberta, boreal | 2.3 % / 76 % | 5.5 % / 80 % | 0.4 % / 38 % | 0.4 % / 39 % |
| Sweden, boreal | 1.1 % / 43 % | 1.6 % / 41 % | 0.7 % / 20 % | 0.8 % / 22 % |
| Georgia, pine | 2.1 % / 43 % | 2.8 % / 44 % | 0.5 % / 24 % | 0.6 % / 24 % |
| Mosquitia, Honduras | 10.2 % / 30 % | 8.3 % / 44 % | 0.9 % / 20 % | 0.8 % / 27 % |
| Petén, Guatemala | 12.6 % / 19 % | 10.9 % / 34 % | 0.8 % / 6 % | 0.7 % / 9 % |
| **Mean recall** | **51 %** | **60 %** | **28 %** | **34 %** |

Each entry is false alarms (worse direction) / recall (mean of the two
directions), against a 1 % target.

- **The second signal's gain holds on forest it never saw.** With a
  borrowed threshold, mean recall rises from 51 % to 60 %; with a
  self-set one, from 28 % to 34 %. The Congo basin keeps nearly all of
  the gain either way (24 % to 65 %, and 22 % to 61 % with no labels),
  and Chiquitania goes from 34 % to 52 % with no labels.
- **It does not fix a borrowed threshold, and in places makes it
  worse.** Borrowed thresholds still go over 1 % at most sites. The
  second signal lowers the excess in Mosquitia, Petén and Riau, but
  raises it in Alberta (2.3 % to 5.5 %), Oregon (1.9 % to 3.4 %) and
  Central Kalimantan (1.8 % to 3.1 %). Backscatter, like coherence,
  varies from one half of a tile to the other.
- **With no labels, the combined watch keeps its promise everywhere.**
  Self-set false alarms stay at 0.2–1.1 % at all twelve sites, as they
  did for coherence alone. It costs up to 5 points where whole areas are
  cleared and coherence does most of the work (Pará, Oregon).

This adds to the no-labels advice in section 4.16. A self-set watch over
both signals finds 34 % of clearings on average here, against 28 % for the
coherence watch set the same way. Dropping already-flagged cells gave
coherence a gain of about the same size in section 4.16; section 4.19
finds that the two gains add up. The result is
`results/public-coherence/two-signal-held-out.json`, written by
`understory-two-signal-held-out`.

### 4.19 Do the two no-label gains add up?

Two things raised a self-set watch without labels: dropping cells flagged
earlier in the year (section 4.16) and reading the VH drop beside
coherence (section 4.18). We ran them together on each whole tile, as in
section 4.16. Start from forest standing at the end of 2019. In
March–May, June–August and September–November in turn, rank each signal
against the season's reference forest, keep each cell's higher rank, and
flag the cells above a threshold set on the same forest at a third of the
1 % yearly budget. The cleaned watch first drops cells flagged in earlier
seasons from the reference forest. Labels are used only to score the
result [REAL]:

| Site | Coherence, self-set watch | Coherence, cleaned watch | Both, self-set watch | Both, cleaned watch | Both, cleaned watch false alarms |
|---|---|---|---|---|---|
| Pará, Brazil | 21 % | 29 % | 20 % | 28 % | 0.24 % |
| Oregon Coast Range | 27 % | 43 % | 25 % | 38 % | 0.37 % |
| Virginia | 28 % | 45 % | 32 % | 49 % | 0.23 % |
| Riau, Sumatra | 9 % | 12 % | 9 % | 12 % | 0.16 % |
| Central Kalimantan | 35 % | 47 % | 33 % | 48 % | 0.24 % |
| Congo basin, DR Congo | 25 % | 24 % | 57 % | 57 % | 0.85 % |
| Chiquitania, Bolivia | 24 % | 30 % | 37 % | 52 % | 0.41 % |
| Alberta, boreal | 25 % | 36 % | 26 % | 37 % | 0.18 % |
| Sweden, boreal | 12 % | 21 % | 13 % | 20 % | 0.52 % |
| Georgia, pine | 15 % | 23 % | 17 % | 22 % | 0.40 % |
| Mosquitia, Honduras | 14 % | 16 % | 20 % | 25 % | 0.48 % |
| Petén, Guatemala | 5 % | 7 % | 8 % | 9 % | 0.53 % |
| **Mean of the twelve** | **20 %** | **28 %** | **25 %** | **33 %** | |

Recall is for all 2020 clearings in that forest; false alarms are counted
on its stable part. The coherence columns repeat section 4.16 on the
slightly smaller set of cells where VH backscatter is also valid.

- **The gains add up.** Dropping flagged cells adds 8 points to the
  coherence watch, the second signal adds 5, and both together add 13,
  from 20 % to 33 % mean recall. False alarms stay at 0.16–0.85 % at
  every site.
- **Each helps a different place.** Cleaning helps most where early
  clearings hide later ones (Oregon, Virginia, Central Kalimantan). The
  second signal helps most where coherence is blind (the Congo basin,
  25 % to 57 %). Chiquitania needs both: 24 % with neither, 52 % with
  both.
- **The second signal costs in managed conifer here too.** In Oregon the
  cleaned two-signal watch finds 38 %, against 43 % for cleaned
  coherence, and Pará, Sweden and Georgia lose about a point.

With no labels for 2020, this is now the best rule we have measured. It
keeps its false-alarm promise at all twelve sites and finds a third of the
year's clearings on average, against 56 % for the two-signal watch set on
labelled stable forest (section 4.17). The result is
`results/public-coherence/two-signal-sequential.json`, written by
`understory-two-signal-sequential`.

### 4.20 Where the watch misses, and why Petén is hardest

The watch checks every season, not only the end of the year, and flags a
cell if any season looks unusual. A cell is one square of the map, about
90 m across. Using both signals (coherence, which is how alike two radar
images of the same spot are, and the VH drop, the fall in returned radar
signal when trees go) and stable forest to set the cut-off, the watch finds
39–92 % of 2020 clearings at eleven sites and 20 % in Petén, Guatemala
(section 4.17). To see what it misses, we split each site's 2020 loss
cells three ways and counted how many of each part the watch finds. We
used exactly the cells and the threshold of section 4.17 [REAL]. The
splits are: by the cell's class in ESA's WorldCover 2020 land map (still
tree cover, or grassland, cropland or shrubland); by the size of the patch
of connected 2020 loss it belongs to (cells touching at edges or corners);
and by how much of the cell Hansen (the University of Maryland's yearly
tree-loss map, our answer key) marks as lost. Parts with fewer than 100
cells are shown as –.

| Site | Watch, both signals | Still tree cover: share / found | Grass, crop or shrub: share / found | Patches of 100+ cells: share / found | Patches of 1–4 cells: found | Best single score, picked after the fact |
|---|---|---|---|---|---|---|
| Pará, Brazil | 92 % | 99 % / 91 % | 1 % / 99 % | 78 % / 96 % | 64 % | VH drop, Sep–Nov: 91 % |
| Oregon Coast Range | 62 % | 97 % / 61 % | 3 % / 77 % | 0 % / – | 36 % | coherence, Sep–Nov: 72 % |
| Virginia | 67 % | 86 % / 63 % | 12 % / 92 % | 4 % / 75 % | 37 % | coherence, Sep–Nov: 66 % |
| Riau, Sumatra | 43 % | 70 % / 40 % | 29 % / 48 % | 65 % / 42 % | 42 % | VV drop, Sep–Nov: 45 % |
| Central Kalimantan | 58 % | 71 % / 45 % | 18 % / 90 % | 42 % / 81 % | 32 % | coherence, Sep–Nov: 59 % |
| Congo basin, DR Congo | 61 % | 99 % / 61 % | 1 % / – | 0 % / – | 59 % | VV drop, Mar–May: 60 % |
| Chiquitania, Bolivia | 80 % | 39 % / 54 % | 61 % / 96 % | 30 % / 80 % | 64 % | VH drop, Sep–Nov: 85 % |
| Alberta, boreal | 75 % | 54 % / 63 % | 21 % / 89 % | 45 % / 80 % | 42 % | coherence, Sep–Nov: 74 % |
| Sweden, boreal | 42 % | 100 % / 42 % | 0 % / – | 3 % / 70 % | 22 % | coherence, Sep–Nov: 53 % |
| Georgia, pine | 39 % | 94 % / 35 % | 6 % / 91 % | 3 % / 42 % | 26 % | coherence, Sep–Nov: 39 % |
| Mosquitia, Honduras | 40 % | 87 % / 35 % | 13 % / 69 % | 5 % / 38 % | 25 % | VH drop, Jun–Aug: 39 % |
| Petén, Guatemala | 20 % | 89 % / 13 % | 11 % / 76 % | 47 % / 10 % | 28 % | VV drop, Jun–Aug: 49 % |

- **Petén's clearings were not cut before the watch started.** If they
  had been, the December–February baseline would already show them as
  open ground. Only 0.3 % of them are as coherent in Dec–Feb as the top
  1 % of stable forest, and 0.4 % as dark in VH. That is what chance
  gives. The same check finds a large share already open in winter in
  Riau (30 % on both signals) and Alberta (19 % and 30 %). In Riau that
  fits the late year-of-loss label noted in section 4.8. In Alberta it
  fits winter logging on frozen ground, though the labels carry no dates.
- **Loss already open before the year began lowers recall only in Riau.**
  Recall is the share of real clearings the watch finds. We count a cell
  as already open when its Dec–Feb coherence is higher, or its VH darker,
  than 99 % of stable forest (this flags about 2 % of stable forest). By
  that test, 37 % of Riau's 2020 loss and 36 % of Alberta's is already
  open. The test picks out early opening, not the kind of place that gets
  cut: forest cut in 2022–2023 at the same sites is flagged 0.2–1 % of the
  time, and forest cut in 2016–2018 in Alberta 76 %. Then the two sites
  differ. In Riau the watch finds 12 % of the early part and 61 % of the
  rest, so a late label pulls its measured recall from about 61 % to
  43 %. In Alberta it finds 75 % of both. In Oregon, Virginia, Sweden and
  Georgia, where 6–16 % opened early, it finds the early part more often
  (72–80 % against 36–66 %), because a felled stand stays coherent
  through the growing season. Central Kalimantan (39 % against 61 %) and
  Chiquitania (44 % against 81 %, on 5 % of its loss) lose a little. The
  open part is picked using radar data, so this split helps explain
  misses but is not a fair recall. In Virginia, forest cut in later years
  is flagged 7 % of the time, so the test is looser there.
- **Land that has become something else is found.** Where WorldCover
  maps a 2020 loss cell as grassland, cropland or shrubland, the watch
  finds 69–99 % of them at nine of the ten sites with enough to measure.
  Riau, at 48 %, is the exception. Loss still mapped as tree cover is
  found 13–91 % of the time. The map label alone does not explain this:
  in Pará and the Congo basin nearly all loss is still mapped as tree
  cover, and the watch finds 91 % and 61 % of it.
- **A year later the map still says forest, even where forest was cut.**
  Take the cells WorldCover mapped as tree cover in 2020. Its 2021 map
  keeps 99–100 % of stable forest as tree cover, but also most 2020 loss:
  93 % in Pará and 99 % in Sweden, where clear-cuts dominate. At about
  90 m, the tree-cover label is weak evidence that forest still stands.
  Within a site it does separate finds from misses. In Petén, 46 % of the
  loss the watch found is still tree cover in 2021 against 90 % of the
  loss it missed. The gaps are as wide in Alberta (39 % against 87 %) and
  Virginia (57 % against 85 %). Missed loss is more often still tree
  cover at eleven of the twelve sites; Chiquitania is the exception. The
  2021 map uses a newer method than the 2020 one, so part of any
  difference comes from the method, not the land.
- **In Petén the big patches are the ones missed.** Everywhere else a
  bigger patch is at least as easy to find as a small one. Patches of
  100 cells or more are found 96 % of the time in Pará and 80–81 % in
  Chiquitania, Central Kalimantan and Alberta. In Petén they
  hold 47 % of the year's loss and are found 10 % of the time, against
  28 % for patches of 1–4 cells.
- **The radar barely changes.** Petén's 2020 loss cells are 0.7 dB
  darker (less signal returned; dB, decibels, measure signal strength)
  than stable forest in VH and in VV through March–August, and within
  0.15 dB of it by September–November. Their mean summer coherence is
  0.06 against 0.04. Cleared cells at the frontier sites, where forest is
  turned into pasture, change far more: 3.8 dB darker in VH by Sep–Nov in
  Chiquitania, and 1.9 dB in Pará, where their Sep–Nov coherence is 0.14
  against 0.04.
- **More scores can hide the one that works.** The single seasonal score
  that finds the most of Petén's loss, chosen after looking at the
  results, is the VV drop (VV is the other part of the returned radar
  signal) in Jun–Aug, at 49 %. Watching it together with the others
  lowers recall to 20 % for both signals and 24 % for all three. Each
  added score raises the rank every cell must reach to keep false alarms
  at 1 %. At the other eleven sites, the best single score picked after
  the fact beats the watch by at most 11 points, and at five it does no
  better. A score picked after looking is an upper limit, not a rule:
  chosen in advance, the same rule would be wrong elsewhere.

**What this likely means.** Large patches of loss that change the radar
this little fit forest that was burned or killed and left standing
better than forest cut down for pasture. The case rests on the patch
sizes, the small radar change and the fire record below. The land-cover
label adds little, as the 2021 check shows. The tile, the square of land
around the site (17–18° N, 90–91° W), takes in most of Laguna del Tigre
National Park, whose centre lies at 17.45° N, 90.87° W (Ramsar).
Guatemala's protected-areas agency CONAP recorded 47,185 ha burned in
that park in the January–May 2020 fire season. That was part of
104,415 ha across the Maya Biosphere Reserve, with the worst weeks from
mid-April to mid-May (CONAP 2021). The tile's 2020 loss cells cover
about 19,000 ha. Hansen does not record why tree cover was lost, so this
is a likely explanation, not a measured one. The direct test is GLAD's
map of forest loss due to fire (Tyukavina et al. 2022), which labels the
same Hansen loss pixels by cause. It is published for 2001–2019, so a
later update is needed for 2020. A burned-area map over the tile is
another test. GLAD's server could not be reached from here (section 8),
and no other burned-area source was tried.

If it holds, it changes what Petén's low recall means. A clearing
detector that misses forest dying where it stands is measuring the right
thing badly. Any count of 2020 loss in the tile that treats it as
conversion to other land use overstates clearing. For a reserve manager
the useful split is the one this section makes: converted land, which
the watch finds, and burned forest, which a fire map finds. Standing dead
trunks and large branches still reflect the long L-band waves of NISAR
(the new NASA and Indian radar satellite), so NISAR may find standing
burned forest hard too [PREDICTION, untested]. The result is
`results/public-coherence/miss-anatomy.json`, written by
`understory-miss-anatomy`.

### 4.21 How long a clearing stays visible

The watch in sections 4.10–4.20 scores one year at a time. A monitor
that looks only once a year, or late, needs to know how long the
evidence lasts. Every cell in the 2020 radar images has a Hansen year of
loss, so the same winter data can answer that question for clearings of
every age at once [REAL].

**Method.** For each year from 2001 to 2023, take the cells that were at
least 70 % tree cover in 2000, lost at least half their area that year,
and lost almost nothing in any other year. A cell looks open if its
December 2019 – February 2020 12-day VV coherence (from image pairs 12
days apart) is higher, or its VH backscatter (returned signal) darker,
than 99 % of stable forest at the site. About 2 % of stable forest passes
this test by chance. Forest cut in 2021–2023 was still standing then, so
its share is the control. It is 0–3 % everywhere except Virginia (7 %).

![For each site, the share of each year's clearings that looks open to Sentinel-1 in winter 2019–2020, with forest cut in 2021–2023 and stable forest for comparison](figures/real-clearing-persistence.svg)

Three patterns show up. They follow how the land is used, not the
climate:

| Pattern | Sites | Cleared in 2019 | Cleared 2011–2015 | Cleared 2001–2010 |
|---|---|---|---|---|
| Fades within one or two years | Mosquitia, Congo basin, Riau | 5–38 % | 3–11 % | 2–10 % |
| Fades over 10–15 years | Oregon, Alberta, Virginia, Georgia, Sweden | 39–81 % | 56–77 % | 12–39 % |
| Stays open for decades | Pará, Chiquitania | 42–60 % | 51–54 % | 55–61 % |

All values are the December–February share, against about 2 % for
stable forest. Central Kalimantan sits between the first and second
patterns: 55 % for 2019, 43 % for 2016–2018 and 19 % for older loss.

- **Small-farm and shifting-field clearing goes quiet fast.** In
  Mosquitia, land cleared in any single year from 2001 to 2019 reads open
  3–7 % of the time in winter, barely above chance. In the Congo basin it
  is 16 % for 2019 and 1–7 % for each earlier year. The same sites' own
  2020 loss reads open 32–36 % of the time in June–August. Crops and
  fallow (land left to rest) regrow within a season, so a monitor that
  looks a year late sees almost nothing. This is the finding of section
  4.10, measured directly: the season watch doubles recall at these
  sites because the evidence lasts months, not years.
- **Riau's 2019 loss is still open; its older loss is not.** 38 % of
  2019 loss reads open, against about 10 % for every earlier period. This
  fits plantation tree tops closing over within two or three years.
- **Managed forest stays open until the replanted trees close over.**
  Oregon's 2019 cuts read open 81 % of the time, its 2011–2015 cuts 70 %
  and its 2001–2010 cuts 12 %. Alberta, Georgia and Virginia follow the
  same curve but fade more slowly. Sweden is the exception: cuts from
  2011–2013 read most open (58–66 % in winter), and 2019 cuts less
  (39 %). This holds in summer as in winter, so snow is not the cause.
  This data does not say why.
- **Frontier pasture never closes.** In Pará and Chiquitania, land
  cleared in 2001–2010 is as open in 2020 as land cleared in 2019, or
  more. In Pará older clearings are more often open than recent ones
  (61 % for 2001–2010, 20 % for 2016–2018). Land kept as pasture stays
  open, while some recent loss is fire or damaged forest that grows back.
  The label does not record which.
- **Petén splits along the same line.** Its 2001–2010 clearings read
  open 51 % of the time in winter and 48 % in summer, like the frontier
  sites. Its 2020 loss reads open 22 % of the time in summer, against
  51 % in Pará. The old clearings in the tile behave like pasture; the
  2020 loss does not. This supports the reading in section 4.20 that
  much of it is burned forest left standing.

**What it means for a monitor.** How often to look depends on the land
use. Where clearing is for small-farm crops, a monitor has to look
within months, and a yearly map built from a single date misses most
of the year's clearing. NISAR's 12-day revisit is what makes this kind
of forest watchable [PREDICTION, untested]. Where clearing is for
pasture, it can be found years later. That also means a new alert there
has to be told apart from land cleared long ago. A list of what already
looks open, as in this section, is the baseline to subtract (section
4.22 measures what that does). In managed forest, a recent harvest can be
dated to within a few years from how open it still looks. The result is
`results/public-coherence/clearing-persistence.json`, written by
`understory-clearing-persistence`.

### 4.22 What the watch flags across a whole site

Every recall and false-alarm figure so far scores two kinds of cell:
2020 clearings and stable forest (forest the answer key says was not
cut). A monitor run over a real area scores every cell, including land
cleared years ago, partly cleared forest and land that was never forest.
This section applies the two-signal watch's threshold, set so that 1 %
of stable forest is wrongly flagged, to every cell with data at each
site, and asks where the alerts land [REAL].

**With no mask, most alerts are old clearings and farmland.** A mask is
a map that limits which cells the watch looks at. At eleven of the
twelve sites the watch flags 8–28 % of all cells, and only 3–14 % of
those alerts fall on cells with any 2020 loss. Land cleared in 2001–2019
takes 16–65 % of the alerts, and land that was not forest in 2000 takes
18–69 %. Stable forest, the false alarms the earlier sections count,
takes 1–5 %. Section 4.21 explains why: pasture, fields and young
plantations look as open in 2020 as a new clearing does. The Congo basin
is the exception. Its tile is mostly forest, so the watch flags 3 % of
cells and 37 % of alerts fall on 2020 loss.

![For each site, the share of the two-signal watch's alerts that fall on cells with 2020 loss, with no mask, dropping cells open in December–February, and inside a forest mask](figures/real-alert-share.svg)

We tried three fixes, and the first two together:

| Fix | Data needed | Alerts kept | Share of alerts on 2020 loss | 2020 clearings found |
|---|---|---|---|---|
| None | None | All | 3–14 % (Congo basin 37 %) | 20–92 % |
| Drop cells already open in December–February | The same radar | 11–59 % (Congo basin 96 %) | 7–41 % | 0–12 points fewer, Alberta 27 |
| Watch only a forest mask: 70 %+ tree cover in 2000, at most a tenth lost in 2001–2019 | A past-loss map | 2–13 % (Congo basin 34 %) | 40–73 % (Congo basin 17 %) | No change |
| Both | Both | 2–9 % (Congo basin 34 %) | 51–79 % (Congo basin 17 %) | Same as the radar-only fix |
| Forest in 2000, dropping cells open in December–February | A 2000 tree-cover map and the same radar | 6–40 % (Congo basin 95 %) | 14–50 % (Congo basin 38 %) | Same as the radar-only fix |

- **A forest mask does most of the work.** It removes the old clearings
  and farmland outright and loses no 2020 clearing, because a clearing
  in this test is forest in 2000 with no earlier loss. Inside the mask,
  40 % or more of the alerts are 2020 loss at every site but the Congo
  basin.
- **The radar-only fix helps where no map exists.** Dropping cells that
  already looked open before the year began cuts the alerts by half or
  more at ten sites and keeps 63–98 % of the alerts that were on 2020
  loss. It costs most in Alberta (75 % to 48 % of clearings found), where
  section 4.20 found a third of 2020 loss already open in winter.
- **A forest mask decides what counts as clearing.** It drops 20–72 %
  of the alerts that fell on cells with 2020 loss at eleven sites, and
  84 % in the Congo basin. Those cells had lost forest before 2020 and
  were cleared again. In the Congo basin that is most of the year's
  flagged loss, which fits fields cleared again after resting, the
  pattern section 4.13 found there. A mask built from past loss treats
  that as not deforestation. A programme that counts it has to keep
  those cells and accept the extra alerts. Neither choice is wrong, but
  the mask is part of the definition, not a detail.
- **Keeping regrown fallow suits the Congo basin and costs elsewhere.**
  Watching all forest in 2000 and dropping only the cells open in winter
  keeps in view resting land that has grown back. In the Congo basin it
  keeps 97 % of the alerts that fell on 2020 loss, with 38 % of its
  alerts on 2020 loss. That is better on both counts than the strict
  mask (16 % and 17 %). At the other sites it keeps 46–90 % of them, but
  only 14–50 % of its alerts are 2020 loss: old clearings that look
  closed in winter and open again in the growing season take 15–75 % of
  its alerts.

**What it means.** The "1 % false alarms" in the rest of this paper is
a rate on stable forest. It does not say what share of a monitor's
alerts miss the year's loss. Across a whole tile with no mask, that share
is 86–97 % at eleven sites. Anyone comparing a coherence detector with an
alert product has to apply the same mask first. Anyone building a NISAR
forest monitor has to choose a mask and say which. The result is
`results/public-coherence/alert-anatomy.json`, written by
`understory-alert-anatomy`.

### 4.23 Can one year of radar date a harvest?

Section 4.21 found that in managed forest a clearing looks less open each
year until the replanted trees close over. If that fading is regular, one
year of radar can say roughly when a stand was cut, with no archive of
older images. That matters to anyone checking a harvest record or a
reported replanting where no older images have been processed [REAL].

**Method.** Take every cell cleared in a single year from 2001 to 2019.
Fit two ways of reading age on the western half of each tile and test
them on the eastern half. The first cuts an openness score (the
season-by-season rank against stable forest in coherence or VH darkness,
whichever is larger, averaged) into tenths and gives each tenth its
median (middle) year. The second is a straight-line fit of the year of
loss on twelve values per cell: coherence, VH and VV backscatter in each
of the four seasons. Each is compared with dating every eastern cell at
the western median year. AUC below is a 0-to-1 score of how well a method
tells the two groups apart, where 1 is perfect.

| Forest | Recent (2016–2019) vs old (2001–2010) cuts, AUC | Median error | Dated within 3 years | Guessing the median: within 3 years |
|---|---|---|---|---|
| Oregon | 0.98 | 2.1 years | 67 % | 33 % |
| Alberta | 0.96 | 2.2 years | 64 % | 37 % |
| Virginia | 0.90 | 3.1 years | 48 % | 40 % |
| Sweden | 0.89 | 3.0 years | 50 % | 36 % |
| Georgia | 0.83 | 3.0 years | 50 % | 39 % |
| Tropical and frontier sites (7) | 0.64–0.81 | 2.4–4.3 years | 33–60 % | 34–77 % |

The table is for the straight-line fit, tested on the half of the tile
it never saw.

- **In managed forest it works roughly.** The fit tells a harvest of
  2016–2019 from one of 2001–2010 with an AUC of 0.83–0.98. It dates half
  to two-thirds of cuts within three years, against about a third for a
  guess. The median error is 2–3 years against 4–5.
- **The simple score is weaker.** The openness tenths reach an AUC of
  0.69–0.86 at the same sites except Sweden (0.57). Most cleared cells,
  old or new, rank above nearly all stable forest, so the rank stops
  telling them apart while the raw values still differ.
- **In the tropics it does not work.** At all seven tropical and
  frontier sites the fit dates no more cells within three years than
  the median guess. Pasture stays open and fallow closes within a year
  (section 4.21), so how open a cell looks says little about when it
  was first cleared.

**What it means.** Where forest is harvested and replanted, one year of
C-band (short-wave radar) data can sort cuts into recent and old and put
a rough date on them. That is enough to check a harvest record for large
errors, but not to date a stand to the year. NISAR's L-band, which sees
more of the young trees' stems, may keep the regrowth signal for longer
[PREDICTION,
untested]. The result is `results/public-coherence/harvest-age.json`,
written by `understory-harvest-age`.

### 4.24 Does a minimum patch size clean up the alerts?

Camera-based (optical) alert systems drop any alert smaller than a
minimum mapping unit, the smallest area they report: about 3 ha for
Brazil's DETER and 6.25 ha for PRODES. A cell here is about 0.8 ha near
the equator, so those units are roughly four and eight cells. The hope is
that speckle (random grainy noise in radar images) and one-off coherence
drops flag lone cells, while a clearing covers several. If so, the rule
removes false alarms the threshold cannot. This section keeps only the
two-signal watch's alerts that sit in a group of at least 2, 4, 8 or 16
touching cells (counting diagonals) and asks what that gains [REAL].

**Method.** First keep the threshold set for 1 % false alarms on stable
forest and drop the small groups. Then, for a fair comparison, lower the
threshold until the grouped map again flags 1 % of stable forest (or just
under: a grouped map cannot always hit the rate exactly), and count the
2020 clearings it finds. Grouping is worth having only if it
finds more at the same false-alarm rate.

![For each site, the change in 2020 clearings found at 1 % false alarms when alerts are kept only in groups of at least 4 or 8 touching cells](figures/real-patch-filter.svg)

| Minimum group, same false-alarm rate | Sites where it finds more | Sites where it finds fewer |
|---|---|---|
| 4 cells (about 3 ha) | Riau +11, Virginia +6, Oregon +5, Kalimantan +5, Georgia +4, Alberta +2, Pará +2 points | Congo basin −5, Mosquitia −2, Sweden −2, Petén −1; Chiquitania no change |
| 8 cells (about 6 ha) | Riau +14, Virginia +10, Oregon +7, Kalimantan +4, Georgia +4, Alberta +2, Pará +2 points | Congo basin −11, Mosquitia −5, Sweden −3, Petén −1, Chiquitania −1 |

- **Where it helps, it helps a lot.** At seven sites a minimum of 4–8
  cells finds 2–14 points more of the year's clearing at the same
  false-alarm rate. Riau goes from 43 % to 57 %, and with an 8-cell
  minimum Virginia gains 10 points and Oregon 7.
- **Where it hurts, the clearings are small or the false alarms come
  in groups.** In the Congo basin 87 % of the 2020 clearing cells sit in
  patches of 1–4 cells (section 4.20), so the rule throws away the
  clearings along with the speckle. In Sweden, Petén, Mosquitia and
  Chiquitania a 4-cell minimum removes only 8–22 % of the false alarms
  on stable forest at the plain threshold. So most of those false alarms
  sit in groups too, and the rule cannot tell them from clearings.
- **One number predicts which kind of site you have.** At the plain
  threshold, a 4-cell minimum removes 27–59 % of the stable-forest false
  alarms at every site where it later helps, and 8–22 % at every site
  where it does not, the Congo basin aside. That share needs only the
  stable-forest cells already used to set the threshold, so a user can
  check it before turning the rule on. With twelve sites, the cut-off is
  a pattern, not a fitted rule.
- **It does not fix the whole-site problem.** At the plain threshold a
  4-cell minimum keeps 86–98 % of all alerts at eleven sites, and the
  share of alerts on 2020 loss moves by about a point. Old clearings
  and farmland, which make up most alerts (section 4.22), come in large
  patches, so a size rule keeps them. A forest mask is still the fix
  for that.

**What it means.** A minimum mapping unit is a choice to make site by
site, not a default. Where clearings come in blocks and stable-forest
false alarms are scattered, it is the cheapest gain in this paper: no
extra data, and up to 14 points of recall. Where clearing is small-farm
work, a 6 ha minimum costs a fifth of what the watch finds in the Congo
basin. So an alert system that copies an optical product's 3–6 ha unit
onto C-band would lose those clearings without saying so. NISAR's finer
posting (smaller pixels) puts more cells in each clearing, which should
make the rule safer for small clearings [PREDICTION, untested].
The result is `results/public-coherence/patch-filter.json`, written by
`understory-patch-filter`.

### 4.25 Can the radar sort its own alerts?

Section 4.22 found that most of a whole site's alerts land on old
clearings and farmland. A forest mask fixes that but drops land cleared
again after resting, which in the Congo basin is most of the year's
flagged loss. A mask needs a past-loss map. The radar-only fix, dropping
cells already open in December–February, is a single rule. This section
asks whether the whole year's radar pattern sorts the alerts better:
among the cells the watch flags, can it tell cells with 2020 loss from
old clearings and land that was not forest in 2000 [REAL]?

**Method.** Each of twelve layers (coherence, VH and VV backscatter in
each season) is scored against the site's own stable forest, as its
distance from the stable-forest median in interquartile ranges (the
spread of the middle half of the values). A straight-line fit of "has
2020 loss" on the twelve scores is tested two ways. First, fit on the
western half of a tile's alerts and tested on the eastern half; this
needs a local loss map to train on. Second, fit on the other eleven sites
and tested on the whole of this one; this needs no loss map for the site
being watched. To compare it fairly with the winter rule, the fitted
score is cut where it keeps the same share of the alerts on 2020 loss as
the rule does. The two are then compared on what share of the alerts
they keep is 2020 loss.

| Fit on | AUC, 2020 loss vs old open land | Share of kept alerts on 2020 loss, against the winter rule at the same recall |
|---|---|---|
| The other eleven sites | 0.69–0.93 (Congo basin 0.56) | Within 4 points at ten sites; Alberta 15 % to 30 %, Georgia 28 % to 17 % |
| The other half of the same tile | 0.83–0.96 (Congo basin 0.64) | 5–32 points better at eight sites (Virginia 40 % to 71 %, Alberta 21 % to 47 %); no better at the other four |

- **Without a local loss map, the fit adds nothing reliable.** Trained
  on eleven other forests, the twelve-value fit sorts the alerts about
  as well as the one-line winter rule at ten sites, better in one and
  worse in one. Most of what one year of radar knows about whether a
  flagged cell is new is whether it was already open before the year
  began.
- **With a local loss map it does better, but then a mask is
  available.** Trained on half of the same tile, it raises the share of
  kept alerts on 2020 loss by 5–32 points at eight sites. A user with
  that map can also build the forest mask of section 4.22, which puts
  40–73 % of alerts on 2020 loss at eleven sites and keeps every 2020
  clearing.
- **The Congo basin cannot be sorted.** Land cleared again after resting
  in 2020 and resting fields cleared in earlier years look the same to a
  year of C-band data (AUC 0.56 across sites, 0.64 within the tile). The
  site where a past-loss mask does the most harm is the one where the
  radar cannot take its place.

**What it means.** Where no past-loss map exists, the winter rule is as
good as a model trained elsewhere and far simpler to explain. Where a map
exists, use the mask and say which (section 4.22). Telling new clearing
from old in rotating small-farm land needs either a smaller cell or a
longer record. NISAR's 12-day revisit gives dates within the year, which
may separate a field cleared this season from one cleared last year
[PREDICTION, untested]. The result is
`results/public-coherence/alert-sorting.json`, written by
`understory-alert-sorting`.

### 4.26 How much of the year's loss fills a ~90 m cell?

Every recall figure in this paper (the share of real clearings a method
finds) counts only map cells at least half cleared in 2020. Section 4.4
found that cells cleared less than that are mostly missed. So the cell
size sets a ceiling before any detector runs. This section measures that
ceiling using only the Hansen loss map (the University of Maryland's
yearly map of tree loss, used here as the answer key), with no radar. It
reads 2020 loss at the map's own ~30 m detail, groups those pixels into
square cells of about 56, 83, 111, 167 and 223 m (sizes at the equator),
and asks what share of the year's loss area lies in cells at least half
lost [REAL]. The radar coherence grid (coherence is how alike two radar
images of the same spot, taken days apart, are) has cells of about
93 m, between the 83 m and 111 m cells.

![For each site, the share of its 2020 loss area in cells at least half lost, for cells of about 56, 83 and 111 m](figures/real-cell-size.svg)

| Site | 56 m | 83 m | 111 m | 223 m |
|---|---|---|---|---|
| Alberta | 97 % | 90 % | 88 % | 76 % |
| Pará, Oregon, Chiquitania, Virginia, Riau | 92–95 % | 78–82 % | 74–80 % | 58–69 % |
| Georgia, Petén, Sweden | 92–93 % | 74–77 % | 70–73 % | 43–55 % |
| Kalimantan, Mosquitia | 88–89 % | 68–70 % | 62–64 % | 35–43 % |
| Congo basin | 76 % | 41 % | 31 % | 4 % |

- **At most sites a ~90 m cell sees three-quarters of the loss.** At
  nine sites, cells at least half lost hold 70–90 % of the year's loss
  area. In Kalimantan and Mosquitia they hold 62–70 %. The rest lies in
  cells that are still mostly forest.
- **In the Congo basin it sees a third.** Only 31–41 % of the 2020 loss
  lies in cells at least half lost at ~90 m. Every Congo basin recall
  figure in this paper is a share of that third. The other two-thirds
  are in small plots that fill less than half a cell.
- **Halving the cell nearly doubles that share there.** At 56 m the
  Congo basin's share rises to 76 %, and every other site's to 88–97 %.
  Smaller cells help most exactly where the watch (the method that checks
  every season and flags a cell if any season looks unusual) does worst.
- **The ceiling drops fast with bigger cells.** At 223 m, close to the
  250 m cells of MODIS-based alerts, the Congo basin's share is 4 % and
  Mosquitia's 35 %.

Cells are square in degrees of latitude and longitude, like the radar
grid. So at Alberta and Sweden they are about half as wide east to west
as the sizes given.

**What it means.** Part of what looked like a weak detector in
small-farm forest is really a coarse cell: at ~90 m, most of the Congo
basin's clearing never fills a cell. A recall on cleared cells should
always be read next to this share. NISAR (the new NASA and Indian radar
satellite) will make maps with 20 m cells, finer than the finest cell
this map allows. Such a product should put more of the loss in cells it
can score than the 56 m column shows [PREDICTION, untested]. NISAR data
can answer the open question: is the radar signal in a small, fully
cleared 20 m cell as clear as in a large clearing? The result is
`results/public-coherence/cell-size.json`, written by
`understory-cell-size`.

### 4.27 How much of the year's loss area does the watch flag?

Every recall in this paper is a share of cells at least half cleared in
2020, in closed forest. Alert products are judged another way: by the
share of the year's loss area their alerts cover, so a user can say "the
alerts covered X % of the clearing". This section scores the two-signal
watch that way [REAL]. The two-signal watch checks every season using
two radar measures, coherence and the VH drop (the fall in returned
radar signal when trees are removed), and flags a cell if any season
looks unusual. Its threshold (the cut-off score for flagging) stays the
same: it wrongly flags 1 % of stable forest, meaning forest the answer
key says was not cut. Each cell is weighted by the share of it that
Hansen marks as lost in 2020, so a cell a quarter cleared counts a
quarter. The loss is then split by how much of its cell was lost.

| Site | Cleared cells found | Loss area found | Loss area in cells less than half lost | Share of that area flagged |
|---|---|---|---|---|
| Pará | 92 % | 82 % | 20 % | 51–58 % |
| Chiquitania | 80 % | 72 % | 21 % | 32–49 % |
| Alberta | 75 % | 70 % | 12 % | 17–26 % |
| Virginia | 67 % | 56 % | 23 % | 17–31 % |
| Congo basin | 61 % | 47 % | 66 % | 22–46 % |
| Oregon | 62 % | 56 % | 20 % | 27–33 % |
| Kalimantan | 58 % | 47 % | 34 % | 20–30 % |
| Riau | 43 % | 46 % | 25 % | 25–33 % |
| Sweden | 42 % | 37 % | 29 % | 17–19 % |
| Mosquitia | 40 % | 31 % | 37 % | 10–16 % |
| Georgia | 39 % | 31 % | 27 % | 17–18 % |
| Petén | 20 % | 23 % | 26 % | 18–19 % |

The last column gives the range over three groups: cells a quarter to a
half lost, a tenth to a quarter lost, and under a tenth lost.

- **By area the watch finds 5–14 points less at ten sites.** The gap is
  largest in the Congo basin (61 % of cleared cells, 47 % of loss area),
  Kalimantan and Virginia, and smallest in Alberta and Sweden.
- **The missed area is mostly in partly cleared cells.** At eleven
  sites, 12–37 % of the loss lies in cells less than half lost, and at
  nine of them the watch flags 10–33 % of it. Pará (51–58 %) and
  Chiquitania (32–49 %) do better, most likely because their partly
  cleared cells sit at the edges of large pasture clearings. In the Congo
  basin two-thirds of the loss is in such cells, as section 4.26 found
  from the map alone.
- **Two sites score higher by area, for a simple reason.** At Riau and
  Petén the area figure also counts loss outside closed forest, which the
  cell figure leaves out. Within closed forest only, the area found is
  40 % at Riau and 21 % at Petén, close to the cell figures.
- **In closed forest the gap remains.** Counting only forest with at
  least 70 % tree cover in 2000, the area found is 2–14 points below the
  cell figure at eleven sites.

**What it means.** Anyone comparing this watch with an alert product
should compare loss area found, not cleared cells found. By area the
average over the twelve sites is 50 %; by cells it is 56 %. The two
numbers answer different questions. The cell figure says how good the
detector is where a cell can show the clearing. The area figure says how
much of the year's clearing a user would actually see, and it is the one
to compare with a product's own accuracy report. The difference between
them is the partly cleared cell, which is exactly what NISAR's finer
cells should help with [PREDICTION, untested]. The result is
`results/public-coherence/loss-area.json`, written by
`understory-loss-area`.

### 4.28 Does a looser threshold next to an alert find the edges?

Section 4.27 found that most of the loss area the watch misses lies in
cells less than half cleared. Such a cell usually sits at the edge of a
clearing whose middle the watch already flags. Image analysis has a
standard tool for edges, called hysteresis thresholding: a strict
threshold picks "seed" alerts, and a looser one grows them into
neighbouring cells. This section tries two versions on the two-signal
watch [REAL]:

- **Connected:** keep every cell above the loose threshold that links
  to a seed through a chain of other such cells. This is the textbook
  version.
- **Ring:** keep only cells above the loose threshold that directly
  touch a seed (any of its eight neighbours, corners included).

The loose threshold is the score that 90 %, 95 %, 97 % or 98 % of stable
forest falls below. For each, the seed threshold is raised until the
grown map again flags 1 % of stable forest. So every version is compared
with the plain watch at the same false-alarm rate (the share of stable
forest wrongly flagged).

| Site | Loss area found, plain | Ring, loose at 95 % | Partly cleared loss flagged, plain → ring |
|---|---|---|---|
| Virginia | 56 % | 66 % | 27 % → 40 % |
| Congo basin | 47 % | 55 % | 37 % → 45 % |
| Alberta | 70 % | 78 % | 23 % → 37 % |
| Kalimantan | 47 % | 55 % | 27 % → 35 % |
| Pará | 82 % | 88 % | 56 % → 67 % |
| Mosquitia | 31 % | 35 % | 14 % → 17 % |
| Georgia | 31 % | 34 % | 17 % → 23 % |
| Riau | 46 % | 49 % | 29 % → 37 % |
| Chiquitania | 72 % | 73 % | 45 % → 53 % |
| Petén | 23 % | 19 % | 19 % → 18 % |
| Oregon | 56 % | 49 % | 31 % → 32 % |
| Sweden | 37 % | 29 % | 18 % → 15 % |

- **One ring helps at nine sites.** With the same setting everywhere, it
  finds 1–10 more points of the loss area (mean 50 % to 52 %). It flags
  more of the partly cleared loss, which was its purpose. It also finds
  more fully cleared cells, by up to 10 points, because the ring reaches
  cleared cells next to a strong one that the plain threshold missed.
- **It helps where the patch filter hurts.** In the Congo basin and
  Mosquitia, requiring a minimum patch size lost clearings (section
  4.24); the ring gains 8 and 4 points of loss area there. The patch
  filter removes lone cells; the ring adds cells around strong ones. So
  small plots with a clear centre gain from the ring and lose from the
  filter.
- **It loses 4–9 points in Oregon, Sweden and Petén.** To pay for the
  extra cells, the seed threshold must rise. At these three sites, the
  cells it then drops held more loss than the ring added. Sweden and
  Petén are also the two sites where a 4-cell minimum removes the least
  of the false alarms (11 % and 8 %). So their false alarms come in
  groups, and a ring around them is costly. Oregon does not fit that
  pattern.
- **The textbook version is fragile.** With the loose threshold at 90 %
  or 95 %, loose cells join into one web across the forest, and no seed
  threshold brings the map back to 1 % false alarms, at ten and eight
  sites. At 98 % it holds the rate everywhere but costs Sweden 28 points.

**What it means.** A one-cell ring at a looser threshold is a cheap
step. At most sites it recovers part of the clearing edge the plain
watch misses, with no extra false alarms. Like the patch filter, it
should be checked for each region on a little labelled data (land where
the true answer is known), because at three sites it costs more than it
gains. The textbook connected version should not be used without that
check. With NISAR's 20 m cells, a clearing's edge falls in more, smaller
cells, so the ring's gain may grow [PREDICTION,
untested]. The result is `results/public-coherence/grow-alerts.json`,
written by `understory-grow-alerts`.

### 4.29 Can half a tile of labels choose the clean-up step?

Sections 4.24 and 4.28 found two clean-up steps that help at some sites
and hurt at others: requiring a patch of at least four touching cells
(the patch filter), and a one-cell ring of looser alerts. Both advise
checking on a little labelled data before using either. This section
tests that advice [REAL]. Each site's tile (the square of land, about
100 km across, where the site sits) is cut into a western and an eastern
half. On one half, using the Hansen labels, each choice (no step, the
patch filter, the ring) is scored by the share of 2020 loss area it flags
at 1 % false alarms on that half's stable forest. The best one is
picked. That choice is then scored on the other half, with the threshold
set on that half's own stable forest. Doing this in both directions gives
24 trials.

| Policy | Gain in loss area over no step, mean | Worst trial | Trials that lose more than half a point |
|---|---|---|---|
| Choose on the other half | 3.9 points | −1.0 | 4 of 24 |
| Always the patch filter | 2.6 points | −4.5 (Congo basin) | 5 of 24 |
| Always the ring | 2.4 points | −16.7 (Oregon) | 6 of 24 |
| Best step for that half, known in hindsight | 5.2 points | 0 | 0 of 24 |

- **Choosing on half a tile works.** On average it gains 3.9 points of
  loss area, three-quarters of what knowing the right step in hindsight
  would give. Its four losses are each a point or less (Chiquitania twice,
  Petén and Sweden once each).
- **It often picks the second-best step, and that costs little.** It
  picks the step that turns out best on the other half in 10 of 24
  trials. When it picks another, it costs 2.1 points on average against
  the best, and 6.5 at most (Kalimantan).
- **A fixed step is a gamble.** The ring alone gains as much on average
  but loses 17 points on one half of Oregon and 11 on one half of Sweden.
  The patch filter alone loses 4.5 points on one half of the Congo basin.
- **The answer can differ within one site.** On halves, the patch filter
  is the better step in Oregon and Riau, and the ring in the
  Congo basin, Alberta and Mosquitia, matching sections 4.24 and 4.28.
  At Pará, Virginia, Kalimantan, Chiquitania and Georgia the two halves
  disagree, and at Petén and Sweden no step at all is best on one half.

**What it means.** The advice in sections 4.24 and 4.28 holds up. A
labelled area about half the size of the watched one, from any loss map,
is enough to choose the clean-up step, and this is safer than any fixed
choice. Where no labels exist, using no step is the safe default; it
gives up about 4 points of loss area. Whether the same choice carries
over from Sentinel-1's short C-band radar waves to NISAR's longer L-band
waves is untested [PREDICTION, untested].
The result is `results/public-coherence/clean-up-choice.json`, written by
`understory-clean-up-choice`.

### 4.30 Can the clean-up step be chosen without labels?

Section 4.29 needs a loss map for part of the region. Many places that
most need monitoring have no recent one, so this section looks for a
rule that needs none [REAL]. The patch filter helps where false alarms
are lone cells and clearings are blocks. The ring helps where clearings
are small plots with a strong centre. One number that needs no labels
might tell these apart. Take the watch's top 1 % of scores over closed
forest (found from a tree-cover map, not a loss map). The number is the
share of those cells with no other top-1 % cell among their eight
neighbours. The rule uses the ring where that share is at least a
cut-off, and the patch filter elsewhere. For each site, the cut-off is
the one that gives the most loss area on the other eleven sites' half
tiles. It is then scored on this site's two halves, exactly as in
section 4.29.

| Policy | Gain in loss area over no step, mean | Worst half | Halves losing over half a point |
|---|---|---|---|
| Labels for the other half (section 4.29) | 3.9 points | −1.0 | 4 of 24 |
| Label-free rule, cut-off from other sites | 3.1 points | −10.9 (Sweden) | 5 of 24 |
| Always the patch filter | 2.6 points | −4.5 (Congo basin) | 5 of 24 |
| Always the ring | 2.4 points | −16.7 (Oregon) | 6 of 24 |
| Best step, known in hindsight | 5.2 points | 0 | 0 of 24 |

- **The number does pick out one kind of forest.** In the Congo basin,
  31–48 % of the top alerts are lone cells; on every other half it is
  3–20 %. There the ring is the right step and the patch filter loses
  clearings, and the rule gets it right.
- **Below that, it does not choose well.** Among the other halves the
  number is no guide. Sweden's halves (11 %) lose with the ring, while
  Kalimantan's western half (20 %) and Mosquitia's eastern half (18 %)
  gain with it. With Sweden left out, the other sites set the cut-off at
  10 %, so the rule uses the ring on both of Sweden's halves and loses 4
  and 10.9 points.
- **The gain over the simplest choice is small.** On average the rule
  adds half a point over always using the patch filter, and its worst
  half is more than twice as bad.

**What it means.** This rule cannot yet replace labels. With no loss
map, the patch filter is the safer default, except where a third or more
of the strongest alerts are lone cells, as in the Congo basin's
small-farm forest; there the ring is. A small labelled area is still the
most useful thing a regional user can bring (section 4.29). A better
label-free measure may exist; this one is the simplest that follows from
how the two steps work. The result is
`results/public-coherence/label-free-choice.json`, written by
`understory-label-free-choice`.

### 4.31 Is 12 days the right wait?

Every result so far uses 12-day coherence (two radar images 12 days
apart), because NISAR passes over the same spot every 12 days. The
Sentinel-1 data set (from a free European radar satellite) also gives
each season's coherence at 6, 18, 24, 36 and 48 days. It also gives τ
(tau), the decay time: how fast coherence fades as the gap between images
grows, found by fitting an exponential curve to those values. A missed
pass turns a 12-day pair into a 24-day one, and other satellites repeat
at other intervals. So it matters whether 12 days is a good wait or just
the one NISAR happens to have. We scored each interval as in section
4.8: September–November coherence, 2020 clearings against stable forest,
recall at 1 % false alarms [REAL]. 6- and 18-day values exist only where
Sentinel-1A and B both flew: at five sites, covering half the tile in
Chiquitania and Petén. So each 6-day figure is shown next to 12 days on
the same cells:

| Site | 6 days (12 days, same cells) | 12 days | 24 days | 48 days | Fitted τ |
|---|---|---|---|---|---|
| Pará, Brazil | 93 % (86 %) | 86 % | 63 % | 18 % | 90 % |
| Oregon Coast Range | — | 72 % | 59 % | 24 % | 71 % |
| Virginia | — | 66 % | 69 % | 43 % | 53 % |
| Riau, Sumatra | — | 30 % | 15 % | 2 % | 40 % |
| Central Kalimantan | — | 59 % | 53 % | 43 % | 58 % |
| Congo basin, DR Congo | — | 6 % | 2 % | 1 % | 5 % |
| Chiquitania, Bolivia | 54 % (68 %) | 27 % | 15 % | 5 % | 16 % |
| Alberta, boreal | 59 % (74 %) | 74 % | 38 % | 63 % | 53 % |
| Sweden, boreal | 52 % (53 %) | 53 % | 43 % | 23 % | 49 % |
| Georgia, pine | — | 39 % | 37 % | 28 % | 32 % |
| Mosquitia, Honduras | — | 11 % | 10 % | 10 % | 9 % |
| Petén, Guatemala | 3 % (3 %) | 5 % | 4 % | 2 % | 1 % |

What this shows:

- **12 days is the best single wait, or within 2 points of it, at ten of
  the twelve sites.** The exceptions are Pará, where 6 days finds 7
  points more, and Virginia, where 24 days finds 3 more. The 12-day
  figures match section 4.8.
- **A missed pass is costly.** A 24-day pair finds 4–36 points less at
  eight sites, most in Alberta (36), Pará (23), Riau (16) and Oregon (13).
  The clearing signal itself fades. In Pará the median coherence of 2020
  clearings is 0.19 at 6 days, 0.12 at 12, 0.07 at 24 and 0.05 at 48,
  while stable forest stays at 0.04 throughout. To C-band radar, cleared
  ground in a wet autumn does not stay still for long. Virginia is the
  exception because its stable forest fades faster than its clearings
  (0.10 to 0.06 from 12 to 24 days, against 0.26 to 0.18).
- **Shorter is not better.** Where 6-day values exist, 12 days finds more
  on the same cells in Chiquitania (14 points) and Alberta (15), and
  about the same in Sweden (1 point more). This is because forest also
  looks more alike over 6 days (Alberta's stable forest: 0.15 at 6 days,
  0.10 at 12).
- **The decay time helps in Riau.** τ finds 40 % of Riau's clearings
  against 30 % for 12 days, and 90 % against 86 % in Pará. It is within
  2 points in Oregon, Central Kalimantan and the Congo basin and loses
  2–21 points elsewhere. At sites without 6-day values, τ is fitted from
  12–48 days alone, so a 12-day mission could compute it from one season
  of its own pairs.
- **One oddity is unexplained.** Alberta's 24-day value (38 %) is below
  its 36- and 48-day values (59 % and 63 %). The data set does not say
  how many pairs went into each interval, which is the likeliest cause.

**What it means.** At C-band, NISAR's 12-day cycle is the right wait for
one pair. A skipped pass should be scored against its own 24-day
threshold and expected to find less: a quarter to a half less in Pará,
Riau, the Chiquitania and Alberta. Where fast regrowth hides clearings,
as in Riau, a fit of the season's decay is worth trying beside the single
pair. L-band loses coherence more slowly on both forest and cleared
ground, so a missed pass should cost NISAR less. Comparing 12- and 24-day
GUNW pairs over the same clearings with the script in section 8 would
measure it [PREDICTION, untested]. These are seasonal medians (middle
values), so the levels are optimistic, as in section 4.3. The result is
`results/public-coherence/repeat-interval.json`, written by
`understory-repeat-interval`.

### 4.32 How sure are these numbers?

Every recall in this paper is a share of thousands of cells, which makes
it look precise. It is less precise than it looks. Coherence is worked
out over windows of up to 7 × 7 cells, and clearings come in patches, so
neighbouring cells are not independent (section 7). We measured how much
this matters with a block bootstrap. Each tile is cut into square
blocks, and blocks are drawn at random 200 times (a block can be drawn
more than once). On each draw, the 1 % threshold is set on that draw's
stable forest and its clearings are scored. With blocks of one cell this
gives the naive range, which treats every cell as independent. With
larger blocks, cells that share a window or a clearing stay together.
The table gives 95 % ranges (the span covering 95 % of the draws) with
blocks of 100 cells, about 9 km, for September–November 12-day coherence
(section 4.8) and the two-signal watch (section 4.17). It also gives the
watch's gain, with both scored on the same draw [REAL]:

| Site | Coherence, Sep–Nov | Two-signal watch | Watch range if cells were independent | Watch minus coherence |
|---|---|---|---|---|
| Pará, Brazil | 86 % (80–89) | 92 % (88–94) | 91–92 | +4 to +8 |
| Oregon Coast Range | 72 % (67–76) | 62 % (55–66) | 60–63 | −14 to −7 |
| Virginia | 66 % (62–70) | 67 % (63–71) | 66–68 | −1 to +4 |
| Riau, Sumatra | 30 % (20–44) | 43 % (30–56) | 42–44 | +5 to +20 |
| Central Kalimantan | 59 % (33–74) | 58 % (36–72) | 57–59 | −5 to +5 |
| Congo basin, DR Congo | 6 % (4–8) | 61 % (58–65) | 59–63 | +52 to +59 |
| Chiquitania, Bolivia | 27 % (14–45) | 80 % (72–86) | 79–80 | +37 to +63 |
| Alberta, boreal | 74 % (68–80) | 75 % (71–80) | 74–76 | −5 to +9 |
| Sweden, boreal | 53 % (49–57) | 42 % (37–46) | 40–43 | −14 to −9 |
| Georgia, pine | 39 % (31–46) | 39 % (32–44) | 37–40 | −7 to +6 |
| Mosquitia, Honduras | 11 % (8–16) | 40 % (34–46) | 38–40 | +25 to +32 |
| Petén, Guatemala | 5 % (4–9) | 20 % (14–29) | 19–20 | +10 to +21 |

What this shows:

- **The naive ranges are 2–17 times too narrow.** For the watch, the
  range with 9 km blocks is 1.6 times the naive one in the Congo basin,
  where clearings are small and scattered, and 10–17 times in Pará, Riau,
  Central Kalimantan and Petén, where they come in large patches. The
  ranges still widen from 4 km to 9 km blocks at every site, so even
  these are lower bounds: the true ranges may be wider.
- **One tile says little in some forests.** Central Kalimantan's recall
  could be anywhere from about a third to three-quarters, and Riau's and
  Chiquitania's year-end coherence spans 24–31 points. A few large
  plantation or ranch clearings decide these numbers, so differences of
  ten points between such sites in sections 4.8 and 4.17 are not
  findings.
- **The second signal's big gains hold; its small ones do not.** The
  range of the watch's gain over year-end coherence lies above zero at
  six sites (Pará, Riau, the Congo basin, Chiquitania, Mosquitia and
  Petén) and below zero in Oregon and Sweden. At Virginia, Central
  Kalimantan, Alberta and Georgia the range includes zero. The naive
  ranges would have called Alberta's gain and Central Kalimantan's loss
  real.
- **AUC is steadier.** AUC is a 0-to-1 score of how well a method ranks
  clearings above stable forest. For the watch, the 9 km range is within
  about ±0.01 of the estimate at six sites; the widest are Central
  Kalimantan (0.86–0.94) and Petén (0.81–0.90).

**What it means.** A recall from one 1° tile should be reported with a
range from blocks several kilometres across, not from the cell count.
Two sites or two methods should be called different only where the
ranges, or the paired gain, show it. When NISAR results are checked
against known clearings, the unit of evidence is closer to the clearing
or the 9 km block than to the cell. So narrowing these ranges takes more
tiles, not more cells from the same tile. The result is
`results/public-coherence/block-bootstrap.json`, written by
`understory-block-bootstrap`, which also gives AUC ranges and 1, 10 and
40-cell blocks.

### 4.33 Does the fitted decay time help the watch?

Section 4.31 found one case where something other than 12-day coherence
did better: the decay time τ found 40 % of Riau's clearings in
September–November, against 30 %. A 12-day mission collects the pairs
needed to fit τ, since each season gives 12, 24, 36 and 48-day pairs. So
we added τ as a third signal to the two-signal watch of section 4.17.
Each growing season's τ is ranked against that season's stable forest,
as coherence and the VH drop are. The watch keeps each cell's highest
rank across seasons and signals, and the 1 % false-alarm threshold is
set on this combined score. Clearings score higher, since in
September–November cleared ground kept its coherence longer than forest
at eleven of twelve sites (section 4.31). The table gives recall at 1 %
false alarms, with the gain's 95 % range from the 9 km block bootstrap
of section 4.32, both watches scored on the same draw [REAL]:

| Site | Two-signal watch | τ alone | Watch with τ | Gain, 9 km range (points) |
|---|---|---|---|---|
| Pará, Brazil | 92 % | 90 % | 94 % | +2 to +5 |
| Oregon Coast Range | 60 % | 68 % | 65 % | +2 to +6 |
| Virginia | 67 % | 66 % | 72 % | +4 to +6 |
| Riau, Sumatra | 43 % | 72 % | 68 % | +17 to +31 |
| Central Kalimantan | 58 % | 56 % | 59 % | +0.3 to +2 |
| Congo basin, DR Congo | 61 % | 18 % | 60 % | −3 to +0.2 |
| Chiquitania, Bolivia | 80 % | 25 % | 78 % | −2 to −0.5 |
| Alberta, boreal | 75 % | 50 % | 74 % | −3 to −0.1 |
| Sweden, boreal | 42 % | 41 % | 43 % | −0.5 to +3 |
| Georgia, pine | 39 % | 37 % | 41 % | +1 to +5 |
| Mosquitia, Honduras | 40 % | 23 % | 39 % | −2 to −0.3 |
| Petén, Guatemala | 20 % | 6 % | 17 % | −5 to −1 |

What this shows:

- **τ is worth adding at half the sites.** The gain's range lies above
  zero at six sites: 1–5 points in Pará, Oregon, Virginia, Central
  Kalimantan and Georgia, and 25 points in Riau, where the watch's range
  moves from 30–56 % to 57–77 % with no overlap. Mean recall over the
  twelve sites rises from 56 % to 59 %.
- **Where τ carries nothing, it costs a little.** In the Congo basin,
  Chiquitania, Mosquitia and Petén, τ alone finds 6–25 % of clearings,
  and adding it spends part of the 1 % false-alarm budget on cells that
  are not clearings. Recall falls by 1–3 points there and in Alberta,
  where τ finds half the clearings but few that the other two signals
  miss. The range is below zero at all of these except the Congo basin.
  This is the same trade as the VV drop in section 4.17: a third signal
  only pays where it sees something the other two miss.
- **In Riau and Oregon, τ alone beats the combined watch.** Riau's τ
  watch finds 72 %, more than the three signals together, so there
  coherence and the VH drop add more false alarms than clearings. Section
  4.34 tests whether labels for half a tile can choose the signals for
  each region; they cannot.
- **Most of the gain does not need 6-day pairs.** The data set has
  6-day pairs only at Pará, Chiquitania, Alberta, Sweden and Petén
  (section 4.31). At Oregon, Virginia, Riau, Kalimantan and Georgia, τ
  can only have been fitted from 12–48-day pairs, which a mission that
  repeats every 12 days can compute itself.

**What it means.** A 12-day mission should keep its longer pairs, not
only the 12-day one. The way coherence fades through each season is a
signal of its own. In peat-swamp and plantation forest like Riau's, it
finds 25 points more of the clearing at the same false-alarm rate. Where
clearing is small-farm or burned forest, τ adds nothing and should be
left out. At L-band, forest loses coherence more slowly, so τ should be
easier to fit and may carry more [PREDICTION, untested]. The result is
`results/public-coherence/decay-signal.json`, written by
`understory-decay-signal`, which also gives each watch's AUC.

### 4.34 Can labels for half a tile choose the signals?

Section 4.33 left a question open. The decay time τ (how fast coherence
fades as the gap between images grows) helps in some forests and hurts
in others. In Riau and Oregon it beats all three signals on its own. So
should each region pick its own signals? Section 4.29 showed that labels
for half a tile can pick a clean-up step, so we ran the same test here.

We cut each tile into a western and an eastern half. The three signals
are 12-day coherence (how alike two radar images of the same spot,
taken 12 days apart, are), the VH drop (the fall in the VH part of the
radar signal that bounces back when trees are removed), and τ. Each was
ranked per growing season against that half's stable forest (forest the
answer key says was not cut). The three signals make seven possible
sets. On one half we scored every set by recall (the share of 2020
clearings it finds) at 1 % false alarms (the cut-off is set so 1 % of
stable forest gets flagged), and picked the best. We then scored that
choice on the other half, with the cut-off set on that half's own stable
forest. Beside it we scored the two-signal watch (which checks every
season using both coherence and the VH drop), all three signals, and the
set that would have been best on that half. Each site gives two trials,
one each way. Recall averaged over the two trials [REAL]:

| Site | Two-signal watch | All three | Chosen on the other half | Best possible | Sets chosen |
|---|---|---|---|---|---|
| Pará, Brazil | 90 % | 93 % | 93 % | 93 % | all three; VH drop + τ |
| Oregon Coast Range | 62 % | 67 % | 65 % | 69 % | coherence; VH drop + τ |
| Virginia | 70 % | 75 % | 75 % | 75 % | VH drop + τ, both |
| Riau, Sumatra | 48 % | 69 % | 69 % | 72 % | τ; VH drop + τ |
| Central Kalimantan | 53 % | 54 % | 48 % | 55 % | VH drop + τ; coherence |
| Congo basin, DR Congo | 62 % | 61 % | 60 % | 63 % | VH drop; two-signal |
| Chiquitania, Bolivia | 82 % | 80 % | 81 % | 84 % | VH drop; two-signal |
| Alberta, boreal | 78 % | 76 % | 78 % | 78 % | two-signal, both |
| Sweden, boreal | 41 % | 43 % | 41 % | 45 % | all three; coherence |
| Georgia, pine | 39 % | 43 % | 40 % | 44 % | all three; coherence + τ |
| Mosquitia, Honduras | 42 % | 41 % | 37 % | 43 % | VH drop; two-signal |
| Petén, Guatemala | 20 % | 17 % | 24 % | 24 % | VH drop, both |
| Mean of 24 trials | 57 % | 60 % | 59 % | 62 % | |

What this shows:

- **Half a tile cannot pick the signals.** The two halves agreed on a
  set at only three sites. On average the chosen set did no better than
  just using all three signals (59 % against 60 %). It beat all three in
  10 of 24 trials and lost in 7, and in the worst trials it cost
  9–13 points: in Central Kalimantan, where one half chose coherence alone,
  and in Mosquitia.
- **Using all three signals is the safer default.** Compared with the
  two-signal watch it gained in 12 trials, by up to 27 points, and lost
  in 8, by at most 5. On average it is 2 points short of the best
  possible set.
- **One exception holds up.** In Petén both halves chose the VH drop
  alone, and there it beats the other fixed choices by 4–7 points. The
  loss Petén misses is likely burned forest that is still standing
  (section 4.20). Burning changes backscatter (how much signal bounces
  back) more than it changes coherence.
- **Why a clean-up step could be chosen but the signals cannot.** The
  clean-up steps in section 4.29 differ by a few points, always in the
  same direction. The signal sets also differ by a few points, but the
  winner changes from half to half. Section 4.32 found wide ranges. With
  ranges that wide, half a tile holds too few separate clearings to rank
  seven close options.

**What it means.** For a C-band watch, and we expect for NISAR (the new
NASA and Indian radar satellite with longer L-band waves), use all three
signals unless a region has a known reason to differ, such as burned
forest, and test any per-region choice on much more labelled ground
than half a tile [PREDICTION, untested]. Section 4.33 suggested that
choosing signals per region would gain more than adding them all. At
this scale the data do not support that. The result is
`results/public-coherence/signal-choice.json`, written by
`understory-signal-choice`.

### 4.35 Fitting the decay model, and gate 4, on real data

The physics-normalized detector predicts how much coherence each pair of
images should have. It uses a decay time and a ceiling (the coherence at
a zero time gap) for each land-cover class. Until now those were
placeholder values with no source (section 7): 18 days and 0.72 for
forest. Before seeing any real data, the method also set a test, gate 4,
for whether an area can support a benchmark built on coherence dropping
at all. Gate 4 fails when half or more of the stable forest cannot be
told apart from ground with no coherence left ("fully decorrelated", or
"at the floor") on the shortest pairs. It passes when that share is a
quarter or less. We ran the project's own fit, unchanged, on the public
C-band coherence. Each season's median coherence at gaps of 6–48 days
forms a stack of pairs with known time gaps, the land-cover classes come
from WorldCover, and forest is limited to Hansen's stable forest [REAL].
Forest results for the whole year, and the seasons that pass or come
close:

| Site | Forest at the floor, shortest pair | Gate 4, year | Seasons that pass or are marginal | Decay time, those seasons (days) |
|---|---|---|---|---|
| Pará, Brazil | 100 % | Fail | none | — |
| Oregon Coast Range | 93 % | Fail | none | — |
| Virginia | 66 % | Fail | Dec–Feb pass, Sep–Nov marginal | 44; 14 |
| Riau, Sumatra | 99 % | Fail | none | — |
| Central Kalimantan | 98 % | Fail | none | — |
| Congo basin, DR Congo | 100 % | Fail | none | — |
| Chiquitania, Bolivia | 56 % | Fail | Jun–Nov marginal | 8–8.5 |
| Alberta, boreal | 17 % | Pass | Dec–May and Sep–Nov pass | 6–14 |
| Sweden, boreal | 31 % | Marginal | Jun–Nov marginal | 38–41 |
| Georgia, pine | 59 % | Fail | Dec–Feb and Sep–Nov marginal | 48; 14 |
| Mosquitia, Honduras | 90 % | Fail | none | — |
| Petén, Guatemala | 98 % | Fail | none | — |

What this shows:

- **The gate, written before the data, works, and in most forests it
  says no.** At ten of twelve sites, C-band coherence cannot support a
  benchmark built on a drop in coherence. On the shortest pair, 90–100 %
  of tropical moist forest, and most temperate forest in the growing
  season, already reads as having no coherence left. This is finding 1
  restated as the project's own pass/fail rule. It is why the watch
  looks for a rise in coherence instead.
- **Where forest decay can be measured, it is short or seasonal.** In
  Alberta and Chiquitania, forest loses its coherence with a time
  constant of 6–14 days. In Sweden's summer and autumn, and in
  Virginia's and Georgia's winter when the leaves are off, it is 38–48
  days. The placeholder's 18 days sits between these and matches
  neither.
- **A decay time fitted at the floor is noise, so the fit now rejects
  it.** When first run, the fit gave meaningless numbers where forest
  sits at the floor, such as 5,000 days in Mosquitia and 534 days for
  Virginia's whole year. Each came with a failed gate. So the fit now
  keeps the prior decay time for any class with half or more of its
  cells at the floor on the shortest pairs (the gate's own failure
  line), and says so in its record. This does not change the decay
  times above. A prior set's forest value should still be used only
  where its gate passes.
- **Other land covers fit cleanly.** Over the whole year, and outside
  the Congo basin (where they are rare), built-up land decays over
  66–346 days, bare ground over 18–62, and cropland and grassland over
  11–46, with ceilings at a zero time gap of 0.05–0.6, not the
  placeholders' 0.7–0.95. These are C-band numbers and short ones; at
  L-band they set a floor, not a value.

**What it means.** The decay model and its gate are ready for real
stacks. The first real run shows what NISAR's first stacks must settle:
whether L-band lifts tropical forest off the floor on 12-day pairs, as
the L-band prediction in section 6 expects, so that gate 4 passes where
C-band fails [PREDICTION, untested]. Until then, the C-band prior sets
(the typical values fitted for each kind of land, saved per site) are a reference for non-forest
classes and for boreal forest, not for the tropics. The prior sets are
in `priors/c-band-gssic-2020/`, one per site, and the summary is
`results/public-coherence/cband-priors.json`, written by
`understory-cband-priors`.

### 4.36 Which of the watch's design choices hold up?

Section 4.32 gave honest ranges for two headline recalls. The choices
that built the watch were each reported as a single number. We put the
same 9 km block-bootstrap ranges on the recall gain behind four of those
choices, at all twelve sites. (A block bootstrap re-runs the numbers
many times on random 9 km squares of the map; the range is the span
that covers 95 % of those re-runs.) The four choices are: watching every
season instead of only reading September–November (section 4.10),
backscatter instead of coherence (sections 4.5 and 4.17), and adding
each signal to the other (section 4.17). The scores are those of
section 4.17. Every threshold is reset to 1 % false alarms on each
draw's stable forest, and each gain is compared on the same 200 draws.
We call a choice held where its whole 95 % range is above zero, reversed
where it is below zero, and open where it spans zero. Recall at 1 %
false alarms, and the gain from adding coherence to a backscatter watch
with its range [REAL]:

| Site | Coherence watch | VH-drop watch | Both watch | Adding coherence to backscatter |
|---|---|---|---|---|
| Pará, Brazil | 83 % | 89 % | 92 % | +2 (+2 to +3) |
| Oregon Coast Range | 67 % | 34 % | 62 % | +28 (+23 to +31) |
| Virginia | 65 % | 57 % | 67 % | +10 (+8 to +13) |
| Riau, Sumatra | 57 % | 36 % | 43 % | +7 (+3 to +11) |
| Central Kalimantan | 59 % | 47 % | 58 % | +11 (+5 to +15) |
| Congo basin, DR Congo | 23 % | 59 % | 61 % | +3 (+0.5 to +4) |
| Chiquitania, Bolivia | 34 % | 81 % | 80 % | −1 (−4 to +2) |
| Alberta, boreal | 72 % | 48 % | 75 % | +28 (+21 to +37) |
| Sweden, boreal | 45 % | 30 % | 42 % | +12 (+9 to +14) |
| Georgia, pine | 39 % | 18 % | 39 % | +21 (+13 to +26) |
| Mosquitia, Honduras | 24 % | 39 % | 40 % | 0 (−3 to +4) |
| Petén, Guatemala | 11 % | 26 % | 20 % | −6 (−9 to −4) |

| Choice | Held | Open | Reversed |
|---|---|---|---|
| Add coherence to a backscatter watch | 9 | 2 (Chiquitania, Mosquitia) | 1 (Petén) |
| Add backscatter to a coherence watch | 5 | 5 | 2 (Oregon, Riau) |
| Backscatter instead of coherence | 5 | 0 | 7 |
| Watch every season, not only Sep–Nov | 4 (Riau, Congo basin, Mosquitia, Petén) | 5 | 3 (Pará, Oregon, Sweden) |

What this shows:

- **Coherence earns its place beside backscatter.** Most radar alert
  systems for forest disturbance read backscatter alone. Adding 12-day
  coherence to a VH-drop watch, at the same 1 % false alarms, gains
  2–28 points at nine sites, with every range clear of zero. Those nine
  are all the managed temperate and boreal forest, plus Pará, Riau,
  Central Kalimantan and the Congo basin. Where it adds nothing
  (Chiquitania, Mosquitia) the range includes zero. Only in Petén does
  it cost points, 4–9.
- **Neither signal is better everywhere, and the gap is never small.**
  At every site one signal beats the other with a range clear of zero:
  coherence at seven sites, backscatter at five (Pará and the four
  forests shaped by smallholders, fire and fallow land). On average each
  finds 47–48 %, the two together 56 %, and the better one, picked after
  the fact, 58 %. Using both gives up 2 points on average, and at most
  14 (Riau), in return for not needing to know which kind of forest you
  are in.
- **Watching every season helps in some places, not in general.** Its
  gain over September–November coherence holds at the four sites
  section 4.10 picked out, where loss is seasonal or small. It is
  reversed in Pará (−4 to −1), Oregon (−6 to −3) and Sweden (−12 to −7),
  and open at the other five. Section 4.10's cost of 0–8 points where
  whole areas are cleared at once is real at those three sites and
  within the ranges at the rest.

**What it means.** The two-signal watch is the right default for a
region nobody has scored, because the forest decides which single
signal is better and a wrong guess costs 6–46 points; NISAR's coherence
and backscatter together should be scored the same way, with these
ranges, before either is dropped [PREDICTION, untested]. For an alert
system that uses backscatter only, the measured case is direct: at nine
of twelve sites, coherence from the same satellite passes adds
clearings at no extra false alarms. The result is
`results/public-coherence/finding-ranges.json`, written by
`understory-finding-ranges`.

### 4.37 What the watch finds when false alarms must be rarer

Every recall so far is read at 1 % false alarms on stable forest. On a
1° tile (the 1° by 1° square of land where a site sits), that is
11–100 km² of standing forest flagged in a year. An alert that sends
someone to look, or a report that names a place, may not be able to
afford that. We read the two-signal watch (section 4.17) at 1 %, 0.3 %,
0.1 % and 0.03 % false alarms, with 9 km block-bootstrap ranges on
recall. We also counted the share of its alerts that fall on 2020
clearing. That share counts only stable forest and 2020 clearing, so it
is an upper bound on what a user sees; section 4.22 gives the share for
the whole tile at 1 % [REAL]:

| Site | Recall at 1 % | Recall at 0.1 % | Alerts on clearing, 1 % | Alerts on clearing, 0.1 % | Forest flagged at 1 % |
|---|---|---|---|---|---|
| Pará, Brazil | 92 % (88–94) | 80 % (73–85) | 74 % | 96 % | 64 km² |
| Chiquitania, Bolivia | 80 % (72–86) | 63 % (55–72) | 50 % | 89 % | 67 km² |
| Alberta, boreal | 75 % (70–80) | 53 % (45–61) | 68 % | 94 % | 22 km² |
| Congo basin, DR Congo | 61 % (58–65) | 46 % (42–48) | 11 % | 48 % | 100 km² |
| Central Kalimantan | 58 % (36–72) | 40 % (22–54) | 46 % | 86 % | 48 km² |
| Virginia | 67 % (63–71) | 44 % (40–48) | 55 % | 89 % | 30 km² |
| Riau, Sumatra | 43 % (30–56) | 25 % (18–35) | 81 % | 96 % | 12 km² |
| Georgia, pine | 39 % (31–44) | 15 % (12–18) | 62 % | 87 % | 11 km² |
| Oregon Coast Range | 62 % (55–66) | 15 % (11–21) | 53 % | 73 % | 31 km² |
| Mosquitia, Honduras | 40 % (34–46) | 12 % (10–17) | 49 % | 75 % | 37 km² |
| Sweden, boreal | 42 % (37–46) | 10 % (8–14) | 55 % | 75 % | 16 km² |
| Petén, Guatemala | 20 % (14–29) | 3 % (2–6) | 48 % | 61 % | 41 km² |

![For each site, the share of 2020 clearings the two-signal watch finds at 1 % and 0.1 % false alarms, ordered by how much of the recall survives](figures/real-operating-points.svg)

What this shows:

- **At 1 %, about half the alerts are false.** The share on 2020
  clearing is 46–81 % at every site except the Congo basin (median 54 %
  over all twelve), even with all other land left out. At 0.1 % the
  median rises to 86 % and mean recall falls from 56 % to 34 %; at
  0.03 %, they are 93 % and 24 %.
- **Forests split into those that hold up and those that drop
  sharply.** Seven sites keep 59–87 % of their 1 % recall at 0.1 %
  (Pará, Chiquitania, the Congo basin, Alberta, Central Kalimantan,
  Virginia and Riau). There, many clearings score far above any stable
  forest. Oregon, Sweden, Mosquitia and Petén keep 17–32 %, and Georgia
  40 %. There, most clearings score only just above the 1 % line, so the
  watch finds them at the edge of the stable forest's own spread of
  scores.
- **How much clearing there is decides what an alert is worth.** The
  Congo basin's recall is middling, but its alerts are the least
  reliable: 11 % fall on clearing at 1 %, because 2,342 cleared cells
  sit among 1.2 million cells of stable forest. In Riau, where clearing
  is a tenth of the forest, the same detector puts 81 % of its alerts on
  clearing. Only at 0.03 % do half or more of the Congo basin's alerts
  fall on clearing, and it still finds 41 % there.

**What it means.** A false-alarm rate is a decision about what each
alert costs. It should be chosen per region from this curve, not fixed
at 1 %. Where clearing is rare in a large forest, as in the Congo
basin, a strict rate keeps most of the recall and makes alerts worth
acting on. In managed conifer forest and Central American forest, a
strict rate leaves little, so those alerts are a list to check, not a
finding. NISAR's disturbance product will face the same trade-off, and
its accuracy should be reported at more than one rate [PREDICTION, untested].
The result is `results/public-coherence/operating-points.json`,
written by `understory-operating-points`, which also gives 0.3 % and
0.03 % and the area found.

### 4.38 Does a stricter rate fix the alerts without a forest mask?

Section 4.37 found that at 0.1 % false alarms, 86 % of the watch's
alerts fall on 2020 clearing, but it counted only stable forest and
2020 clearing. Section 4.22 counted every cell of a tile at 1 %. It
found that most alerts land on old clearings and farmland unless a
forest mask (a map that limits the watch to land that counts as forest)
removes them. So does a stricter rate do the mask's job? We set the
two-signal watch's threshold on stable forest at each rate of section
4.37, flagged every cell with data, and counted the share of alerts on
cells with any 2020 loss. We did this with no mask, and inside section
4.22's mask (forest in 2000 with at most a tenth lost since, dropping
cells already open in December–February) [REAL]:

| Site | Alerts on 2020 loss, no mask: 1 % → 0.1 % | With the mask: 1 % → 0.1 % | 2020 clearings found with the mask: 1 % → 0.1 % | Tile flagged, no mask, at 0.1 % |
|---|---|---|---|---|
| Pará, Brazil | 10 % → 10 % | 71 % → 96 % | 89 % → 78 % | 21 % |
| Chiquitania, Bolivia | 8 % → 11 % | 59 % → 91 % | 77 % → 62 % | 8 % |
| Virginia | 10 % → 41 % | 56 % → 91 % | 57 % → 40 % | 1 % |
| Alberta, boreal | 6 % → 9 % | 56 % → 91 % | 48 % → 36 % | 6 % |
| Riau, Sumatra | 14 % → 16 % | 79 % → 92 % | 38 % → 24 % | 5 % |
| Central Kalimantan | 10 % → 23 % | 53 % → 87 % | 53 % → 37 % | 2 % |
| Georgia, pine | 4 % → 5 % | 66 % → 90 % | 35 % → 14 % | 5 % |
| Sweden, boreal | 4 % → 3 % | 57 % → 85 % | 31 % → 8 % | 4 % |
| Mosquitia, Honduras | 8 % → 7 % | 51 % → 76 % | 39 % → 12 % | 2 % |
| Oregon Coast Range | 3 % → 2 % | 54 % → 75 % | 51 % → 12 % | 10 % |
| Petén, Guatemala | 5 % → 4 % | 56 % → 72 % | 19 % → 3 % | 4 % |
| Congo basin, DR Congo | 37 % → 54 % | 17 % → 55 % | 60 % → 44 % | 1 % |

What this shows:

- **A stricter rate does not do the mask's job.** With no mask, the
  share of alerts on 2020 loss at 0.1 % is 2–16 % at nine sites, about
  where it was at 1 %. In Pará it is 10 % at every rate, while the
  watch still flags a fifth of the tile. Pasture, fields and young
  plantations score as far above stable forest as a new clearing does.
  So a tighter threshold removes them no faster than it removes the
  clearings. Only Virginia (10 % to 41 %), Central Kalimantan (10 % to
  23 %) and the Congo basin (37 % to 54 %) improve much.
- **With the mask, a stricter rate does what section 4.37 promised.**
  The share of alerts on 2020 loss rises from 51–79 % at 1 % to
  72–96 % at 0.1 % at eleven sites, and in the Congo basin from 17 % to
  55 %. The cost in clearings found matches section 4.37: Pará,
  Chiquitania, Virginia, Alberta and Central Kalimantan keep 36–78 %,
  while Oregon, Sweden, Mosquitia and Petén fall to 3–12 %.
- **Section 4.37's shares are close to what a masked watch sees.**
  Inside the mask at 0.1 %, the share over the whole tile is within 4
  points of section 4.37's figure at nine sites. It is 10–11 points
  higher in Sweden and Petén, and 7 points higher in the Congo basin,
  because here an alert on partly cleared 2020 loss counts as an alert on
  loss.

**What it means.** Order matters. First decide what counts as forest,
with a mask; then choose a rate. A stricter rate on a watch with no mask
mostly flags the same pasture and farmland, with fewer clearings among
them. For NISAR, whose disturbance product will be judged across whole
regions, a false-alarm rate reported on stable forest says little about
the alerts a user receives unless the forest mask is reported with it
[PREDICTION, untested at L-band]. The result is
`results/public-coherence/tile-alert-rates.json`, written by
`understory-tile-alert-rates`, which also gives 0.3 % and 0.03 % and
the share of each tile flagged.

### 4.39 Can a watch with no labels run at stricter rates?

Section 4.37 found that a stricter false-alarm rate makes alerts worth
acting on, but its watch set each threshold on labelled stable forest.
Section 4.19's watch needs no labels. It has a yearly budget: the share
of the watched forest it may flag in a year. Each season it flags a
third of that budget, taking the forest's own highest two-signal scores
and skipping cells flagged earlier in the year. We ran that watch with
yearly budgets of 1 %, 0.3 %, 0.1 % and 0.03 %, and set its recall
beside the labelled watch of section 4.37 at the same setting [REAL]:

| Site | Forest cleared in 2020 | Recall at a 1 % budget (most possible) | False alarms on stable forest at 1 % | Labelled watch at 1 % | Recall at a 0.1 % budget | Labelled watch at 0.1 % | Budget to match the labelled watch at 1 % |
|---|---|---|---|---|---|---|---|
| Congo basin, DR Congo | 0.2 % | 57 % (100 %) | 0.85 % | 61 % | 28 % | 46 % | 1.1 % |
| Chiquitania, Bolivia | 1.0 % | 52 % (100 %) | 0.41 % | 80 % | 7 % | 63 % | 1.8 % |
| Central Kalimantan | 1.2 % | 48 % (84 %) | 0.24 % | 58 % | 5 % | 40 % | 1.7 % |
| Virginia | 1.5 % | 49 % (68 %) | 0.23 % | 67 % | 5 % | 44 % | 2.0 % |
| Oregon Coast Range | 1.6 % | 38 % (64 %) | 0.37 % | 62 % | 4 % | 15 % | 2.0 % |
| Mosquitia, Honduras | 1.8 % | 25 % (55 %) | 0.48 % | 40 % | 3 % | 12 % | 1.7 % |
| Sweden, boreal | 2.2 % | 20 % (46 %) | 0.52 % | 42 % | 2 % | 10 % | 1.9 % |
| Alberta, boreal | 2.2 % | 37 % (46 %) | 0.18 % | 75 % | 4 % | 53 % | 2.6 % |
| Pará, Brazil | 2.6 % | 28 % (39 %) | 0.24 % | 92 % | 3 % | 80 % | 3.3 % |
| Georgia, pine | 2.9 % | 22 % (35 %) | 0.40 % | 39 % | 3 % | 15 % | 2.1 % |
| Petén, Guatemala | 3.6 % | 9 % (28 %) | 0.53 % | 20 % | 1 % | 3 % | 1.7 % |
| Riau, Sumatra | 6.2 % | 12 % (16 %) | 0.16 % | 43 % | 1 % | 25 % | 3.7 % |

The most possible recall is the budget divided by the share of forest
cleared in 2020, reached only if every flag lands on a 2020 clearing. The last column is roughly the budget needed to flag as many
cells as the labelled watch at 1 %: the 1 % of stable forest plus the
labelled recall times the share cleared.

What this shows:

- **A self-set budget caps the number of alerts; it is not a
  false-alarm rate.** At a 1 % budget the watch's false alarms on stable
  forest are 0.16–0.85 %, below target at every site, because part of
  the budget is spent on the year's clearings. That is why section 4.19
  could promise to stay at or under 1 %.
- **A tighter budget throws away the clearings first.** At a 0.1 %
  budget the watch's mean recall is 6 % (1–7 % at eleven sites),
  against 34 % for the labelled watch at 0.1 %. At every site but the
  Congo basin, more than 0.1 % of the forest is cleared in a year, so a
  0.1 % budget cannot flag most of it even with no false alarms at all.
  The Congo basin keeps 28 %, because its clearing (0.2 %) is close to
  the budget.
- **Most flags already land on clearings.** Recall is a median 59 % of
  the most possible at 1 % and 65 % at 0.1 %. In Pará and Alberta it is
  71–89 % of the most possible at every budget. Sweden and Petén, where
  clearing scores close to stable forest (section 4.37), reach 20–46 %.
  Elsewhere the self-set watch ranks cells well; its budget is what
  holds it back.
- **To match the labelled watch at 1 %, the budget must also cover the
  clearing.** A budget of about 1.1 % in the Congo basin, 1.7–2.1 % at
  eight sites and 2.6–3.7 % in Alberta, Pará and Riau would flag as
  many cells as the labelled watch does.

**What it means.** A watch with no labels cannot be made stricter by
lowering its budget. Its budget should be the false-alarm target plus
the share of forest expected to be cleared. A recent loss map, a
previous year's alerts or a national rate could supply that share.
Section 4.40 tests this with last year's clearing: it brings the
clearing back, but false alarms then rise above the target. For NISAR,
a disturbance product that sets its cut-off from each scene's own
statistics will report fewer alerts than it should wherever disturbance
is common, and its stated false-alarm rate will overstate how many of
its alerts are false [PREDICTION, untested at L-band]. The result is
`results/public-coherence/self-set-rates.json`, written by
`understory-self-set-rates`, which also gives 0.3 % and 0.03 %.

### 4.40 Can last year's clearing set the budget of a watch with no labels?

Background. A "watch" checks each map cell (a square about 90 m
across) every season and flags it if any season looks unusual.
"Labels" are cells known to be stable forest: forest the answer key
(the University of Maryland's Hansen forest-loss map) says was not
cut. A labelled watch uses them to set its threshold (the cut-off score
for flagging) so only the target share of stable forest is flagged by
mistake, for example 1 % false alarms. A "self-set" watch has no
labels, so it flags a set share of all the forest it watches: its
budget. Recall is the share of real clearings flagged.

Section 4.39 suggested a budget equal to the false-alarm target plus the
share of forest expected to be cleared. The one forecast every user has
is last year's clearing. So we took from the Hansen map the share of
watchable forest at least half cleared in 2019, and ran section 4.19's
watch with three yearly budgets: the target alone; the target plus
2019's share; and the target plus 2020's own share, which nobody knows
in advance [REAL]:

| Site | Cleared in 2019 | Cleared in 2020 | Recall at 1 %: target alone → plus 2019's share | False alarms on stable forest, plus 2019's share | Labelled watch at 1 % | Recall at 0.1 % plus 2019's share | False alarms on stable forest | Labelled watch at 0.1 % |
|---|---|---|---|---|---|---|---|---|
| Pará, Brazil | 1.6 % | 2.6 % | 28 % → 66 % | 0.70 % | 92 % | 45 % | 0.42 % | 80 % |
| Oregon Coast Range | 1.7 % | 1.6 % | 38 % → 67 % | 1.59 % | 62 % | 55 % | 0.93 % | 15 % |
| Virginia | 1.7 % | 1.5 % | 49 % → 75 % | 1.45 % | 67 % | 66 % | 0.69 % | 44 % |
| Riau, Sumatra | 4.9 % | 6.2 % | 12 % → 53 % | 2.00 % | 43 % | 50 % | 1.39 % | 25 % |
| Central Kalimantan | 1.1 % | 1.2 % | 48 % → 60 % | 0.95 % | 58 % | 52 % | 0.33 % | 40 % |
| Congo basin, DR Congo | 0.2 % | 0.2 % | 57 % → 58 % | 1.06 % | 61 % | 45 % | 0.22 % | 46 % |
| Chiquitania, Bolivia | 1.2 % | 1.0 % | 52 % → 73 % | 1.27 % | 80 % | 59 % | 0.62 % | 63 % |
| Alberta, boreal | 1.6 % | 2.2 % | 37 % → 71 % | 0.89 % | 75 % | 55 % | 0.41 % | 53 % |
| Sweden, boreal | 2.2 % | 2.2 % | 20 % → 45 % | 2.05 % | 42 % | 37 % | 1.39 % | 10 % |
| Georgia, pine | 4.0 % | 2.9 % | 22 % → 54 % | 3.64 % | 39 % | 50 % | 2.85 % | 15 % |
| Mosquitia, Honduras | 1.8 % | 1.8 % | 25 % → 45 % | 1.77 % | 40 % | 38 % | 1.09 % | 12 % |
| Petén, Guatemala | 1.8 % | 3.6 % | 9 % → 20 % | 1.63 % | 20 % | 16 % | 1.07 % | 3 % |

What this shows:

- **Last year's clearing is a good forecast.** It is within half a point
  of 2020's share at seven sites. With 2019's share, the watch finds on
  average 57 % of 2020's clearings; with 2020's own share, 59 %. Riau,
  Alberta, Pará and Petén cleared more in 2020 than in 2019; Georgia
  cleared less.
- **At a 1 % target it finds as much as the labelled watch, but breaks
  its false-alarm promise.** Average recall rises from 33 % to 57 %, the
  labelled watch's figure. But false alarms on stable forest rise to
  1.06–1.77 % at six sites and 2.0–3.6 % in Riau, Sweden and Georgia.
  Only Pará, Central Kalimantan and Alberta stay under 1 %. The extra
  budget goes to clearings only if the watch can find them, so every
  clearing it misses becomes a false alarm instead. The worst overshoots
  are in Sweden, Mosquitia and Petén, where clearing scores close to
  stable forest, and in Georgia, where the forecast is too high.
- **At a 0.1 % target it is no longer a 0.1 % watch.** It finds on
  average 47 % of the clearings, more than the labelled watch's 34 %,
  but false alarms on stable forest are 0.22–2.85 %, 2–29 times the
  target. The budget is mostly the forecast, so the target hardly
  matters.

**What it means.** Without labels, a watch can keep its false-alarm
promise or find the year's clearing, but not both. A plain budget keeps
the promise and misses the clearing (section 4.39). A forecast budget
finds the clearing but lets false alarms reach 3.6 times a 1 % target.
A strict rate needs labelled stable forest; section 4.11 found that
about 1,000 cells spread across the watched area are enough to hold the
rate. For NISAR (a new NASA/ISRO radar satellite with longer L-band
waves), an alert for forest disturbance that sets its own threshold
from the radar scene should be reported as a budget, with the clearing
it expects stated beside it, not as a false-alarm rate [PREDICTION, untested at
L-band]. The result is `results/public-coherence/forecast-budget.json`,
written by `understory-forecast-budget`.

### 4.41 How much labelled forest does a stricter rate need?

Sections 4.39 and 4.40 found that a strict rate needs labelled stable
forest. Section 4.11 found that about 1,000 cells spread across a region
hold a 1 % rate for one coherence layer. (Coherence is how alike two
radar images of the same spot, taken days apart, are.) A rate ten times
stricter puts the threshold where only a tenth as many stable cells
score higher, so it should need about ten times as many cells. We tested
this on the two-signal watch, which watches both coherence and the VH
drop (the fall in one part of the radar signal when trees are removed).
It uses labels twice: each of its six season signals is ranked against
stable forest, and the threshold is set on stable forest's highest
ranks. At each site we drew 250 to 16,000 stable cells at random across
the tile (the square of land, about 100 km across, around the site),
100 times for each size. We used only those cells for both steps, and
measured the false-alarm rate that threshold gives over all the site's
stable forest. We also tried ranking on one half of the sample and
setting the threshold on the other half ("split") [REAL]:

| Target | Labelled cells | Draws within a factor of two of the target, same cells | Median false alarms, times the target, same cells | Draws within a factor of two, split | Median false alarms, times the target, split | Mean recall, same cells / split |
|---|---|---|---|---|---|---|
| 1 % | 250 | 52–68 % | 1.4–1.9 | 73–85 % | 1.0–1.1 | 59 % / 29 % |
| 1 % | 1,000 | 93–100 % | 1.1–1.3 | 90–96 % | 1.0–1.2 | 58 % / 51 % |
| 1 % | 4,000 | 100 % | 1.0–1.1 | 99–100 % | 1.0–1.1 | 57 % / 56 % |
| 0.1 % | 1,000 | 7–23 % | 3.6–4.6 | 74–84 % | 0.9–1.1 | 44 % / 11 % |
| 0.1 % | 4,000 | 67–79 % | 1.3–1.7 | 75–87 % | 1.0–1.2 | 36 % / 22 % |
| 0.1 % | 16,000 | 98–100 % | 1.1–1.2 | 96–99 % | 0.9–1.1 | 35 % / 32 % |
| 0.03 % | 4,000 | 9–25 % | 3.1–4.2 | 69–85 % | 1.0–1.2 | 31 % / 9 % |
| 0.03 % | 16,000 | 75–88 % | 1.3–1.5 | 79–91 % | 0.9–1.1 | 25 % / 17 % |

Ranges are across the twelve sites. With every stable cell labelled, the
watch's mean recall is 57 % at 1 %, 34 % at 0.1 % and 24 % at 0.03 %
(section 4.37).

What this shows:

- **The labels needed grow as the rate gets stricter.** About 1,000
  cells hold 1 %, 4,000 hold 0.3 % and 16,000 hold 0.1 %. Each keeps
  false alarms within a factor of two of the target in 93–100 % of draws
  at every site, with the recall of a fully labelled watch. That is about
  10–16 labelled cells above the threshold each time, so a rule of thumb
  is 15 divided by the rate. 16,000 cells are not enough for 0.03 %.
- **Too few labels overshoot, and more signals make it worse.** With
  1,000 cells at 0.1 %, the median false-alarm rate is 3.6–4.6 times the
  target. The reason: a labelled cell is ranked against a sample that
  includes itself, so it can never rank above every labelled cell. An
  unlabelled cell can, in any of the six signals. The watch keeps each
  cell's highest rank, so about one unlabelled cell in every few hundred
  scores above any threshold the sample can set.
- **Splitting the sample keeps the promise but not the recall.** Ranking
  on one half and setting the threshold on the other brings the median
  back to the target at every size and site. But with too few cells, the
  threshold sits at the top score and flags cells at random among those
  that reach it, so recall falls to 11 % at 0.1 % with 1,000 cells. A
  split only helps where more labels cannot be added.

**What it means.** A strict rate costs labelled forest, roughly 15 cells
divided by the rate: 1,000 cells at 1 %, but 16,000, about 130 km² of
90 m cells, at 0.1 %. The stable class of a forest-loss map can supply
that many cells, but the map's errors then go into the threshold. Our
labels are forest that Hansen records as standing through 2023, which a
user watching this year cannot know. For NISAR, a test of the
disturbance product at a strict rate should say how many stable-forest
samples set the threshold, and whether the same samples were used both
to rank and to set the threshold [PREDICTION, untested at L-band]. The
result is `results/public-coherence/label-budget.json`, written by
`understory-label-budget`, which also gives 0.3 % and the 90th
percentile of false alarms over the draws.

### 4.42 Do the labels a user really has hold a strict rate?

Section 4.41's labels were forest that Hansen records as standing
through 2023. Someone watching 2020 only has forest standing at the end
of 2019, and that still includes 2020's clearings. Clearings score far
above stable forest, so even a few in the sample land in the high end,
where a strict threshold is set. We drew 16,000 cells, 50 times, from
forest standing at the end of 2019 (the watched forest of section 4.19)
and set the two-signal watch's threshold on them, both at the target
rate and at the target plus 2019's clearing share (section 4.40)
[REAL]:

| Site | Labels cleared in 2020 | Recall at 1 %: clean labels → standing last year (false alarms) | Recall at 0.1 %: clean labels → standing last year (false alarms) | At 0.1 %, threshold raised by 2019's clearing (false alarms) |
|---|---|---|---|---|
| Congo basin, DR Congo | 0.2 % | 62 % → 59 % (0.91 %) | 47 % → 30 % (0.051 %) | 46 % (0.26 %) |
| Chiquitania, Bolivia | 1.0 % | 80 % → 45 % (0.48 %) | 64 % → 7 % (0.027 %) | 52 % (0.70 %) |
| Central Kalimantan | 1.2 % | 58 % → 41 % (0.34 %) | 42 % → 6 % (0.014 %) | 44 % (0.42 %) |
| Virginia | 1.5 % | 67 % → 45 % (0.29 %) | 44 % → 5 % (0.032 %) | 60 % (0.83 %) |
| Oregon Coast Range | 1.6 % | 62 % → 36 % (0.45 %) | 17 % → 4 % (0.040 %) | 52 % (1.08 %) |
| Mosquitia, Honduras | 1.8 % | 40 % → 24 % (0.51 %) | 13 % → 4 % (0.035 %) | 37 % (1.15 %) |
| Sweden, boreal | 2.2 % | 42 % → 20 % (0.58 %) | 10 % → 2 % (0.069 %) | 35 % (1.50 %) |
| Alberta, boreal | 2.2 % | 75 % → 35 % (0.25 %) | 53 % → 5 % (0.022 %) | 50 % (0.58 %) |
| Pará, Brazil | 2.6 % | 92 % → 26 % (0.33 %) | 79 % → 3 % (0.025 %) | 38 % (0.61 %) |
| Georgia, pine | 2.9 % | 39 % → 21 % (0.46 %) | 16 % → 3 % (0.023 %) | 48 % (3.04 %) |
| Petén, Guatemala | 3.6 % | 20 % → 10 % (0.54 %) | 4 % → 1 % (0.051 %) | 16 % (1.08 %) |
| Riau, Sumatra | 6.2 % | 43 % → 13 % (0.16 %) | 26 % → 1 % (0.033 %) | 51 % (1.49 %) |

False alarms are the median over the draws, on stable forest. With
clean labels (stable forest known after the fact) they are within a
fifth of the target at every site.

![For each site, the share of 2020 clearings found at a 0.1 % target with the threshold set on stable forest known after the fact, on forest standing last year, or on that forest with the rate raised by 2019's clearing](figures/real-label-timing.svg)

What this shows:

- **Labels from forest standing last year are little better than no
  labels.** At 1 %, mean recall falls from 57 % to 31 %, about the 33 %
  of the self-set watch in section 4.39, and false alarms fall to
  0.16–0.91 %. A sample of the watched forest is a small copy of it, so
  the threshold it sets is the self-set threshold.
- **At 0.1 % they find almost nothing.** Mean recall falls from 35 % to
  6 %, and to 1–7 % at every site except the Congo basin. Even there,
  where 0.16 % of the labels are the year's clearing, recall falls by a
  third: about 26 cleared cells among 16,000 outnumber the 16 that set a
  0.1 % threshold.
- **Raising the threshold's rate by last year's clearing repeats section
  4.40.** Recall comes back to a mean of 44 %, but false alarms are
  0.26–3.0 %, 3–30 times the target.

**What it means.** The recall that section 4.37 reports at strict rates,
and section 4.41's label counts, assume stable forest known to have
stood through the year being watched. A monitor can only have that after
the fact: when a later loss map comes out, or for cells someone has
checked on this year's cloud-free optical (camera) images. Until then, a
strict threshold set on last year's forest map gives the recall of a
watch with no labels. So a strict-rate alert needs labels checked for
the current year. And a test that sets its threshold on stable forest
known after the fact will report recall that a monitor cannot reach at
the time [PREDICTION, untested at L-band]. The result is
`results/public-coherence/standing-labels.json`, written by
`understory-standing-labels`, which also gives 4,000 labelled cells.

### 4.43 Can labels far from last year's clearing stand in for this year's?

Section 4.42 found that labels drawn from last year's forest map still
include this year's clearing. New clearing tends to sit next to old
clearing: at these sites 34–93 % of the 2020 clearing lies within two
cells (about 180 m) of loss recorded in 2001–2019. So a user could take
labels only from forest some distance from old clearing, which needs
nothing from the current year. Section 4.11 shows the catch: stable
forest next to old clearing scores higher than forest deep inside a
block. So labels taken far away are cleaner, but quieter, than the
forest the threshold is applied to. We drew 16,000 cells, 30 times, from
forest standing at the end of 2019 that was at least 3 cells (about
270 m) or at least 10 cells (about 900 m) from 2001–2019 loss, and set
the two-signal watch's threshold on them [REAL]:

| Site | 2020 clearing within 2 cells of old clearing | Labels cleared in 2020: all → 3+ → 10+ cells away | Recall at 0.1 %, clean labels | Standing last year | 3+ cells away (false alarms × target) | 10+ cells away (false alarms × target) |
|---|---|---|---|---|---|---|
| Congo basin, DR Congo | 93 % | 0.1 % → 0.0 % → 0.0 % | 46 % | 30 % | 46 % (1.3×) | 47 % (1.2×) |
| Chiquitania, Bolivia | 59 % | 1.0 % → 0.5 % → 0.1 % | 63 % | 8 % | 20 % (0.8×) | 69 % (9.5×) |
| Central Kalimantan | 55 % | 1.2 % → 1.2 % → 1.4 % | 41 % | 6 % | 12 % (0.5×) | 21 % (0.8×) |
| Virginia | 66 % | 1.5 % → 0.9 % → too few | 45 % | 5 % | 7 % (0.5×) | too few |
| Oregon Coast Range | 64 % | 1.6 % → 0.8 % → 0.1 % | 18 % | 5 % | 11 % (0.8×) | 27 % (1.4×) |
| Mosquitia, Honduras | 78 % | 1.8 % → 0.6 % → 0.0 % | 14 % | 4 % | 14 % (2.3×) | 55 % (55×) |
| Sweden, boreal | 65 % | 2.2 % → 1.8 % → too few | 12 % | 2 % | 3 % (0.8×) | too few |
| Alberta, boreal | 45 % | 2.2 % → 1.9 % → 0.6 % | 52 % | 5 % | 4 % (0.2×) | 14 % (0.3×) |
| Pará, Brazil | 34 % | 2.5 % → 2.1 % → 0.9 % | 79 % | 3 % | 5 % (0.3×) | 12 % (0.7×) |
| Georgia, pine | 86 % | 2.9 % → 1.1 % → too few | 16 % | 3 % | 10 % (1.5×) | too few |
| Petén, Guatemala | 65 % | 3.6 % → 1.6 % → 0.1 % | 4 % | 1 % | 7 % (5.5×) | 44 % (40×) |
| Riau, Sumatra | 50 % | 6.2 % → 7.0 % → too few | 25 % | 1 % | 4 % (0.9×) | too few |

"Too few" means the site has fewer than 16,000 such cells. False alarms
are the median over the draws, on stable forest, as a multiple of the
0.1 % target.

What this shows:

- **A short distance barely helps.** Labels 3 or more cells from old
  clearing raise mean recall at 0.1 % from 6 % to 12 %, against 35 %
  with clean labels. Only the Congo basin, whose labels held little
  clearing to start with, gets back to its clean-label recall with false
  alarms close to the target. In Riau and Central Kalimantan the share of
  labels cleared in 2020 does not fall at all: there, much of the year's
  clearing is in blocks away from old loss.
- **A long distance swaps one bias for another.** Only eight sites have
  16,000 cells 10 or more cells from old clearing. Those labels contain
  almost none of 2020's clearing, but they are quieter than the forest
  being watched, so false alarms are 0.3–55 times the target: 9.5 times
  in the Chiquitania, 40 in Petén and 55 in the Mosquitia. The extra
  false alarms fall near old clearing: in Petén, 12.5 % of stable forest
  within two cells of old clearing is flagged, against 4.0 % overall.
- **Where far labels keep false alarms near the target, they still lose
  half the recall.** At the five sites where false alarms stay within
  twice the target (the Congo basin, Central Kalimantan, Oregon, Alberta
  and Pará), mean recall is 24 %, against 47 % with clean labels there.

**What it means.** Last year's loss map cannot replace labels checked in
the year being watched. Near old clearing, the labels still contain the
year's clearing; far from it, they no longer look like the forest the
threshold is applied to. Labelling effort is better spent checking cells
spread across all of the watched forest, including near old clearing,
for the current year (section 4.42), than on moving the sample away from
edges [PREDICTION, untested at L-band]. The result is
`results/public-coherence/distant-labels.json`, written by
`understory-distant-labels`, which also gives 30 cells (about 2.7 km),
the 1 % rate and false alarms near old clearing at every site.

### 4.44 Is checking only the top of the labels enough?

Sections 4.42 and 4.43 leave one answer: check the labels for the year
being watched. Checking 16,000 cells on this year's optical images is
slow. But a strict threshold is set by the top of the sample (16
cells at 0.1 %), and this year's clearings score far above stable
forest. So we drew 16,000 cells, 30 times, from forest standing at the
end of 2019 (section 4.42), ranked them with the two-signal watch, and
checked only the top 4, 16 or 64 times the number of cells the threshold
sets aside: 64, 256 or 1,024 cells at 0.1 %, and 640, 2,560 or 10,240
at 1 %. A checked cell was dropped if Hansen records at least a quarter
of it as lost in 2020. This stands in for an analyst who sees the
clearing on that year's images. The threshold was then set on the
remaining cells. The radar and the loss map are real; the loss map plays
the analyst, so this is the best an analyst could do [REAL]:

| Site | Labels with visible 2020 clearing | Recall at 0.1 %, clean labels | Unchecked | Top 64 checked | Top 256 checked | Top 1,024 checked (false alarms × target) | Cells dropped of the 1,024 |
|---|---|---|---|---|---|---|---|
| Congo basin, DR Congo | 0.4 % | 47 % | 31 % | 46 % | 47 % | 47 % (1.0×) | 34 |
| Chiquitania, Bolivia | 1.5 % | 64 % | 8 % | 27 % | 55 % | 60 % (1.1×) | 185 |
| Central Kalimantan | 1.8 % | 42 % | 7 % | 21 % | 32 % | 32 % (0.7×) | 178 |
| Virginia | 1.9 % | 45 % | 5 % | 22 % | 41 % | 42 % (1.0×) | 221 |
| Oregon Coast Range | 2.1 % | 18 % | 4 % | 13 % | 16 % | 16 % (1.0×) | 235 |
| Alberta, boreal | 2.6 % | 53 % | 5 % | 20 % | 46 % | 50 % (1.1×) | 308 |
| Mosquitia, Honduras | 2.8 % | 14 % | 3 % | 10 % | 13 % | 13 % (1.0×) | 224 |
| Sweden, boreal | 3.1 % | 11 % | 2 % | 7 % | 11 % | 11 % (1.2×) | 236 |
| Pará, Brazil | 3.4 % | 80 % | 3 % | 12 % | 30 % | 65 % (0.7×) | 370 |
| Georgia, pine | 3.8 % | 15 % | 3 % | 10 % | 16 % | 16 % (1.2×) | 280 |
| Petén, Guatemala | 5.1 % | 4 % | 1 % | 3 % | 3 % | 3 % (0.9×) | 258 |
| Riau, Sumatra | 7.9 % | 25 % | 1 % | 4 % | 13 % | 21 % (0.7×) | 623 |

False alarms are the median over the draws, on stable forest, as a
multiple of the 0.1 % target.

![For each site, the share of 2020 clearings found at a 0.1 % target with last year's forest unchecked, with the top 1,024 labels checked, and with every label clean](figures/real-label-audit.svg)

What this shows:

- **At 1 %, checking 640 cells is enough.** That is 4 % of the sample.
  Mean recall comes back from 31 % to 54 %, against 56 % with clean
  labels, and false alarms are 0.6–1.1 times the target at every site.
  Checking more changes nothing.
- **At 0.1 %, checking 1,024 cells gets most of the way.** That is 6 %
  of the sample. Mean recall comes back from 6 % to 31 %, against 35 %
  with clean labels, with false alarms 0.7–1.2 times the target at every
  site. Checking only the 16 cells above the threshold gives 9 %: the
  clearings sit in a band of scores, not at one point, and each one
  dropped lets the next take its place.
- **Where it falls short, the labels probably hold clearing a checker
  would not see.** In Pará, Central Kalimantan and Riau, false alarms
  stay at 0.7 times the target and recall stays below the clean labels'
  (65 % against 80 % in Pará). The likely cause is cells less than a
  quarter cleared in 2020: they stay in the sample, can score high, and
  keep the threshold up. We have not tested this directly.

**What it means.** A monitor that wants a strict rate does not have to
check every labelled cell for the current year. It can rank its sample
with the score it is about to threshold, and check the top on the
year's optical images: about 64 times the number of cells the threshold
sets aside, or about 1,000 cells out of 16,000 for 0.1 %. Because
clearings in the sample are what the watch is looking for, this check
is also a first pass over the year's alerts. The loss-map checker here
sees every clearing of a quarter of a cell or more; a real checker
working through cloud will see fewer, so these recalls are an upper
limit [PREDICTION, untested at L-band and with real image checks]. The
result is `results/public-coherence/label-audit.json`, written by
`understory-label-audit`, which also gives the 1 % rate and the top 16
times the threshold's cells at both rates.

### 4.45 How good must the person checking the labels be?

Section 4.44's checker saw every cell at least a quarter lost in 2020. A
real checker sees less: partial clearings are hard to spot on 10 m
optical images. We repeated section 4.44's best check (the top 640
labels at 1 %, the top 1,024 at 0.1 %) with checkers who see only cells
at least half, or at least three-quarters, lost, using the loss
fractions Hansen really records. Thirty draws of 16,000 labels per site,
with the same caveat as section 4.44 [REAL]:

| Site | Recall at 0.1 %, clean labels | Unchecked | Checker sees a quarter cleared | Sees half | Sees three-quarters |
|---|---|---|---|---|---|
| Congo basin, DR Congo | 46 % | 29 % | 46 % | 44 % | 41 % |
| Chiquitania, Bolivia | 64 % | 8 % | 58 % | 56 % | 51 % |
| Central Kalimantan | 40 % | 7 % | 33 % | 30 % | 27 % |
| Virginia | 44 % | 5 % | 42 % | 37 % | 31 % |
| Oregon Coast Range | 19 % | 5 % | 17 % | 16 % | 16 % |
| Alberta, boreal | 52 % | 4 % | 51 % | 50 % | 45 % |
| Mosquitia, Honduras | 14 % | 3 % | 14 % | 13 % | 12 % |
| Sweden, boreal | 11 % | 2 % | 10 % | 9 % | 8 % |
| Pará, Brazil | 78 % | 3 % | 66 % | 61 % | 52 % |
| Georgia, pine | 15 % | 3 % | 16 % | 15 % | 14 % |
| Petén, Guatemala | 4 % | 1 % | 3 % | 3 % | 3 % |
| Riau, Sumatra | 25 % | 1 % | 21 % | 18 % | 13 % |

Sites are ordered by the share of the labels at least a quarter lost in
2020, from 0.4 % in the Congo basin to 7.9 % in Riau. False alarms are
0.2–1.3 times the target throughout.

What this shows:

- **A checker who misses small clearings loses little.** At 0.1 %, mean
  recall is 29 % for a checker who sees only cells at least half lost
  and 26 % for three-quarters, against 31 % for the quarter-checker,
  34 % with clean labels and 6 % with no check. At 1 % the three
  checkers give 54 %, 53 % and 52 %, against 56 % clean and 31 %
  unchecked.
- **The loss is largest where clearing is fast.** In Pará, Virginia and
  Riau the three-quarters checker loses 14, 10 and 8 points against the
  quarter-checker at 0.1 %; in Oregon, Petén, Georgia, Sweden and the
  Mosquitia, about 2 points or less.

**What it means.** How sharp the checker is matters little: an analyst
who marks only clearly cleared cells keeps most of the gain of the
check. An earlier version of this section hid labels under simulated
cloud; that part was taken out on December 16, 2026. Section 4.65
measures what real 2020 cloud costs the check: almost nothing. The
result is `results/public-coherence/audit-sensitivity.json`, written by
`understory-audit-sensitivity`, which also gives the 1 % rate and the
false alarms.

### 4.46 Can we correct the overshoot when cloud hides some labels?

Taken out on December 16, 2026. This section hid a random share of the
checked labels as if under cloud and tested a correction for it. The
radar and labels were real, but the cloud was simulated, so its numbers
did not measure any real forest. This paper now reports only real data.
Section 4.65 measures real 2020 cloud from Sentinel-2's scene
classification (Sentinel-2 is a free European camera satellite): at
most 0.5 % of the checked labels were hidden at any site, so there is
no overshoot to correct.

### 4.47 Does the correction hold when cloud comes in patches?

Taken out on December 16, 2026, for the same reason as section 4.46: the
cloud patches were simulated. Real cloud is in section 4.65.

### 4.48 Are the watch's false alarms early warnings?

The watch is our method: it checks each map cell every season and
flags it if any season looks unusual. Hansen is the University
of Maryland's yearly map of forest loss, used here as the answer key. A
false alarm is an alert on forest that Hansen says was still standing
at the end of 2020. Some of that forest was cut in 2021–2023. If the
radar already picked up something in 2020, such as the first cuts, a
road built ahead of clearing, or logging, then flagged forest should be
cut later more often than unflagged forest.

Forest near old clearing is also cut more often, whatever the radar
says. So we compare flagged and unflagged forest at the same distance
from loss recorded in 2001–2020 (within 2 cells, 3–10 cells, or
further). In each distance band, the unflagged rate predicts how much
later clearing the flagged cells should have. We give the ratio of what
actually happened to that prediction. Forest means cells with at least
70 % tree canopy in 2000 and under 5 % lost in 2001–2020. A cell counts
as cut later if at least half of it is lost in that period. The watch is
the one from section 4.17. Its cut-off is set so that 1 % (or 0.1 %) of
stable forest, forest the answer key says was not cut, gets flagged
[REAL]:

| Site | Cut in 2021, flagged / unflagged forest, at 1 % | Ratio matched on distance, 2021, at 1 % | The same at 0.1 % | Ratio matched on distance, 2022–2023, at 1 % | Share of 2021 clearing flagged in 2020, at 1 % |
|---|---|---|---|---|---|
| Pará, Brazil | 4.4 % / 2.4 % | 1.5× | 2.5× | 1.6× | 2.3 % |
| Oregon Coast Range | 2.0 % / 1.7 % | 1.1× | 1.3× | 0.4× | 1.1 % |
| Virginia | 1.3 % / 1.4 % | 1.0× | 3.7× | 0.5× | 0.9 % |
| Riau, Sumatra | 9.3 % / 4.4 % | 2.1× | 6.4× | 0.4× | 2.3 % |
| Central Kalimantan | 3.0 % / 0.7 % | 3.8× | 6.9× | 1.2× | 4.8 % |
| Congo basin, DR Congo | 0.3 % / 0.2 % | 1.7× | 2.2× | 1.0× | 1.9 % |
| Chiquitania, Bolivia | 2.5 % / 2.6 % | 0.8× | 1.4× | 1.1× | 1.0 % |
| Alberta, boreal | 8.3 % / 1.8 % | 4.7× | 9.8× | 1.5× | 5.2 % |
| Sweden, boreal | 5.7 % / 2.5 % | 2.3× | 1.1× | 0.4× | 2.3 % |
| Georgia, pine | 0.2 % / 3.3 % | 0.1× | 0.0× | 0.3× | 0.1 % |
| Mosquitia, Honduras | 0.4 % / 1.6 % | 0.2× | 0.2× | 0.4× | 0.2 % |
| Petén, Guatemala | 0.3 % / 0.8 % | 0.1× | 0.2× | 0.3× | 0.4 % |

Flagged forest is 1,786–12,066 cells per site at 1 % and 185–1,256 at
0.1 %.

What this shows:

- **At six sites a false alarm is a weak sign of clearing next year.**
  In Pará, Riau, Central Kalimantan, the Congo basin, Alberta and
  Sweden, flagged forest is cut in 2021 1.5–4.7 times as often as
  unflagged forest at the same distance from old clearing. At the
  stricter 0.1 % rate it is 2.2–9.8 times, except in Sweden. Matching on
  distance lowers the ratio by at most a fifth at these six sites, so
  the alerts are not just sitting at the edge of old clearing.
- **It is not an early-warning system.** The watch flags only 0.1–5.2 %
  of the forest cut in 2021. Of its 1 % false alarms, at most 22 %
  (Alberta) are cut by 2023, and 1–13 % elsewhere. Most false alarms
  stay false.
- **The sign fades within a year.** For clearing in 2022–2023 the
  matched ratio at 1 % is 0.3–1.6, and above 1.2 only in Pará and
  Alberta.
- **At three sites flagged forest is cut less often.** In Georgia, the
  Mosquitia and Petén, flagged forest is cut in 2021 at 0.1–0.2 times
  the rate of unflagged forest. Whatever causes those alerts is not
  forest about to be cut.

Two explanations fit the fast fade. One: clearing began late in 2020,
but Landsat (the camera satellite Hansen's map is built from) first saw
it in 2021, so Hansen dated it 2021. Two: work that comes before
clearing, such as roads and log landings, which could show at any time
of year. To tell them apart, we recorded the first season in which each
flagged cell passed the cut-off. We then compared the share first
flagged in September–November across four kinds of flagged cell, at
1 % (cell counts in brackets; – where fewer than 50) [REAL]:

| Site | 2020 clearings found | Forest cut in 2021 | Forest cut in 2022–2023 | Forest not cut by 2023 |
|---|---|---|---|---|
| Pará, Brazil | 45 % | 59 % (483) | 53 % (939) | 28 % |
| Oregon Coast Range | 31 % | 57 % (115) | 14 % (77) | 22 % |
| Virginia | 31 % | 73 % (62) | 48 % (64) | 23 % |
| Riau, Sumatra | 21 % | 78 % (187) | 25 % (81) | 22 % |
| Central Kalimantan | 22 % | 68 % (220) | 25 % (210) | 24 % |
| Congo basin, DR Congo | 2 % | – (38) | 25 % (61) | 26 % |
| Chiquitania, Bolivia | 38 % | 26 % (252) | 28 % (756) | 28 % |
| Alberta, boreal | 24 % | 74 % (502) | 23 % (830) | 25 % |
| Sweden, boreal | 35 % | 87 % (271) | 7 % (92) | 17 % |
| Georgia, pine | 50 % | – (3) | – (28) | 28 % |
| Mosquitia, Honduras | 13 % | – (21) | 66 % (80) | 27 % |
| Petén, Guatemala | 5 % | – (19) | 23 % (131) | 24 % |

Where flagged forest is cut more often in 2021 and there are enough
cells (Pará, Riau, Central Kalimantan, Alberta, Sweden, and Virginia and
Oregon at 0.1 %), 57–87 % of the flagged forest cut in 2021 was first
flagged in September–November. That compares with 17–28 % of the false
alarms that stay false and 21–45 % of the 2020 clearings found. Forest
cut in 2022–2023 at these sites shows no such excess, except in Pará
(53 %) and Virginia (48 %, from 64 cells). The Chiquitania, which has no
extra risk in 2021, shows none either (26 %).

**What it means.** Part of what section 4 counts as false alarms is
clearing caught a few months early. But it is only a small part, and
only at some sites. Because it comes from the last season of the year,
it points to clearing done in late 2020 and dated to 2021, when cloud,
low sun or snow kept Landsat from seeing it before the year ended,
rather than to work done long before clearing [inferred]. In Pará
the later excess may also include forest damage (degradation) or fire
that comes before clearing. For a user, a false alarm near the 1 % rate
is worth a second look the next year at the six sites above, and not
elsewhere. It is not a forecast. L-band radar (the longer waves of
NISAR, a new NASA and Indian radar satellite) sees through more of the
canopy to the ground, so work under the canopy may show earlier and
more strongly [PREDICTION, untested]. The result is
`results/public-coherence/later-clearing.json`, written by
`understory-later-clearing`, which also gives each distance band.

### 4.49 How much does the dating lag change a year's validation?

Section 4.48 suggests that some alerts called false are clearings done
late in 2020 that Hansen dates to 2021. The paper's own test never
counts those alerts against the watch, because the forest it treats as
"not cut" has no loss at all through 2023. A team checking a year of
NISAR alerts against that year's optical (camera-based) loss map has
no such choice. Its "not cut" forest is whatever still stands at the
end of the year, which includes next year's clearings. We score the
2020 watch that way, with the cut-off still set on stable forest at 1 %
and 0.1 %. We split its false alarms by what Hansen records on the cell
afterwards. Then we apply lesson 29's rule: an alert first raised in
September–November on forest Hansen dates to 2021 counts as a hit. We
report the false alarms that remain as a multiple of the target rate,
and the hits the rule adds for every 100 the strict score finds [REAL]:

<!-- dating-lag-table:start -->
| Site | False alarms at 1 %, year-end → with the rule | The same at 0.1 % | At 0.1 %: fall alerts on 2021 loss | Other later loss | No loss through 2023 | Hits added per 100, at 0.1 % |
|---|---|---|---|---|---|---|
| Pará, Brazil | 1.30× → 1.27× | 1.49× → 1.40× | 6 % | 19 % | 75 % | 0.4 |
| Oregon Coast Range | 1.00× → 0.99× | 1.01× → 0.99× | 2 % | 5 % | 94 % | 0.6 |
| Virginia | 0.98× → 0.97× | 1.04× → 0.99× | 5 % | 4 % | 91 % | 0.7 |
| Riau, Sumatra | 1.08× → 1.00× | 1.62× → 1.22× | 25 % | 19 % | 57 % | 2.2 |
| Central Kalimantan | 1.15× → 1.13× | 1.32× → 1.27× | 4 % | 15 % | 81 % | 1.1 |
| Congo basin, DR Congo | 1.01× → 1.01× | 1.02× → 1.02× | 0.3 % | 2 % | 97 % | 0.4 |
| Chiquitania, Bolivia | 1.08× → 1.07× | 1.13× → 1.11× | 2 % | 14 % | 84 % | 0.3 |
| Alberta, boreal | 1.16× → 1.08× | 1.20× → 0.99× | 17 % | 11 % | 72 % | 1.7 |
| Sweden, boreal | 1.01× → 0.96× | 0.96× → 0.95× | 2 % | 9 % | 89 % | 0.8 |
| Georgia, pine | 0.91× → 0.91× | 0.95× → 0.95× | 0 % | 3 % | 97 % | 0.0 |
| Mosquitia, Honduras | 1.06× → 1.05× | 1.06× → 1.05× | 0.5 % | 2 % | 98 % | 0.2 |
| Petén, Guatemala | 1.20× → 1.20× | 1.16× → 1.16× | 0.5 % | 4 % | 95 % | 0.4 |
<!-- dating-lag-table:end -->

"Other later loss" is forest cut in 2021 but first flagged in spring or
summer; cut in 2022–2023; cut only when 2021 and 2022–2023 are added
together (at most 1.7 % of a site's false alarms); or with over 5 % but
under half of the cell lost in 2021–2023. Alerts the rule counts as hits
also leave the year-end "not cut" forest. That forest also keeps cells
with up to 5 % lost before 2021, which the stable-forest test drops, so
a rate can sit a little under 1×. False alarms at 0.1 % are 185–1,256
cells per site.

![Year-end false alarms at 0.1 % for each site, split into fall alerts on 2021 loss, other later loss, and no loss through 2023](figures/real-dating-lag.svg)

What this shows:

- **Scoring against the year's own loss costs little.** Year-end false
  alarms are 0.9–1.3 times the target at 1 % and 0.9–1.6 times at
  0.1 %. So a team that scores this way overstates false alarms by at
  most about half, and at nine of twelve sites by a fifth or less.
- **The lag rule matters at a strict rate where clearing is fast.** At
  0.1 %, a quarter of Riau's year-end false alarms and nearly a fifth of
  Alberta's are fall alerts on 2021 loss. The rule takes Riau from 1.62
  to 1.22 times the target and Alberta from 1.20 to 0.99. At 1 % the
  same alerts are 6–7 % of the false alarms there, and elsewhere the
  rule moves a rate by 0.1 or less. The strongest alerts on standing
  forest are the most likely to be clearings dated late.
- **It adds few hits.** The rule adds at most about 5 hits for every
  100 the strict score finds (Sweden at 1 %; 2.2 at 0.1 % in Riau), so
  recall, the share of real clearings found, barely moves.
- **Most false alarms are false.** 57–98 % of year-end false alarms at
  0.1 % fall on forest with no loss through 2023, and 72–98 % at every
  site but Riau.

**What it means.** A check of NISAR alerts against a yearly optical
loss map should apply the lag rule and report how far it moves the
false-alarm rate, as lesson 29 says. In fast-changing plantation and
logging forest at a strict rate, it decides whether the rate looks
missed or met. It will not save a watch that misses its rate elsewhere:
the false alarms that remain are on forest no one cut. At L-band, if
late-year clearing shows more strongly through the canopy, the share of
fall alerts on next year's loss may grow [PREDICTION, untested]. The
result is `results/public-coherence/dating-lag.json`, written by
`understory-dating-lag`, which also gives the 1 % shares.

### 4.50 Do false alarms come in hotspots a field team could check once?

Section 4.49 found that most false alarms are on forest no one cut. What
that costs a user depends on where they fall. If they are scattered,
each needs its own visit or image check. If they crowd into a few
square kilometres, a team can check those places once, learn what
causes the alarms there, and then hide (mask) or explain the rest. We
cut each site into square blocks about 1 km and 5 km across, and keep
blocks that are at least a quarter stable forest. Starting with the
busiest blocks, we count how many blocks hold half of the watch's false
alarms. We compare that with the same count when the same number of
false alarms is placed at random on the same stable forest (20 draws).
The ratio is how many times fewer blocks a team needs than chance would
send it to [REAL]:

| Site | 1 km blocks holding half the false alarms, at 1 % | Times fewer than chance, 1 km | Times fewer than chance, 5 km | 1 km blocks holding half, at 0.1 % (times fewer than chance) |
|---|---|---|---|---|
| Pará, Brazil | 382 of 7,288 (5.2 %) | 3.2× | 2.4× | 50 (4.0×) |
| Oregon Coast Range | 272 of 6,213 (4.4 %) | 3.1× | 2.6× | 60 (2.6×) |
| Virginia | 274 of 5,920 (4.6 %) | 3.0× | 3.0× | 75 (2.1×) |
| Riau, Sumatra | 82 of 1,505 (5.5 %) | 2.4× | 2.2× | 8 (2.6×) |
| Central Kalimantan | 403 of 6,540 (6.2 %) | 2.3× | 1.9× | 23 (6.8×) |
| Congo basin, DR Congo | 1,682 of 10,216 (16.5 %) | 1.3× | 1.2× | 413 (1.2×) |
| Chiquitania, Bolivia | 194 of 8,388 (2.3 %) | 7.3× | 6.7× | 56 (5.0×) |
| Alberta, boreal | 142 of 5,761 (2.5 %) | 5.7× | 4.7× | 29 (5.4×) |
| Sweden, boreal | 112 of 5,444 (2.1 %) | 5.2× | 3.9× | 23 (3.5×) |
| Georgia, pine | 42 of 1,471 (2.9 %) | 4.8× | 2.4× | 14 (2.4×) |
| Mosquitia, Honduras | 103 of 4,915 (2.1 %) | 6.1× | 3.1× | 21 (3.2×) |
| Petén, Guatemala | 63 of 4,732 (1.3 %) | 8.7× | 4.1× | 13 (4.8×) |

False alarms are 730–11,489 cells per site at 1 % and 44–1,148 at 0.1 %,
counted inside the kept blocks.

What this shows:

- **At eleven sites false alarms crowd together.** At 1 %, half of them
  sit in 1.3–6.2 % of the 1 km forest blocks, 2.3–8.7 times fewer
  blocks than chance. At 0.1 %, half sit in 8–75 square kilometres per
  site, 2.1–6.8 times fewer than chance.
- **They crowd most in dry, boreal (far-northern) and Central American
  forest.** In the Chiquitania, Petén, the Mosquitia, Alberta and
  Sweden, half of the 1 % false alarms sit in 5–9 times fewer blocks
  than chance, against 2.3–3.2 times in Pará, Riau and Central
  Kalimantan. They also crowd at the 5 km scale (1.9–6.7 times), so the
  hotspots are patches of landscape, not single odd cells.
- **The Congo basin is the exception.** Its false alarms are spread
  almost as chance would spread them (1.2–1.3 times), across a sixth of
  its blocks. This fits farmland that rotates through resting (fallow)
  fields across the whole landscape (sections 4.13 and 4.22) [inferred].

**What it means.** At most sites a team checking the watch's false
alarms can start with the 8–75 square kilometres that hold half of them
at 0.1 %. What it learns there, whatever the cause turns out to be, can
become a mask or an explanation for the rest. We have not checked what
causes them. In the Congo basin there is no such shortcut. Whether the
same places cause false alarms every year, which would let a mask
learned this year work next year, needs a second year of data and is
untested [PREDICTION, untested]. The result is
`results/public-coherence/false-alarm-hotspots.json`, written by
`understory-false-alarm-hotspots`, which also gives the 5 km counts at
both rates.

### 4.51 What do the false alarms sit on?

Section 4.50 found that false alarms crowd. To see what lies under them,
we looked up every false alarm in ESA's WorldCover 2020 land-cover map.
Every cell scored is Hansen stable forest: at least 70 % canopy in 2000
and no loss through 2023. So where WorldCover shows grassland,
shrubland, cropland or bare ground, the two public maps disagree about
whether the cell is forest at all. We then set the cut-off again on
agreed stable forest, meaning cells both maps call forest, and give the
share of 2020 clearings found [REAL]:

| Site | Stable forest WorldCover calls open | False alarms it calls open, at 1 % | The same at 0.1 % | 2020 clearings found at 1 %, threshold on stable → agreed forest | The same at 0.1 % |
|---|---|---|---|---|---|
| Pará, Brazil | 0.1 % | 3 % | 16 % | 92 % → 92 % | 80 % → 81 % |
| Oregon Coast Range | 0.1 % | 3 % | 11 % | 62 % → 63 % | 15 % → 17 % |
| Virginia | 0.1 % | 1 % | 1 % | 67 % → 67 % | 44 % → 44 % |
| Riau, Sumatra | 0.1 % | 2 % | 12 % | 43 % → 44 % | 25 % → 26 % |
| Central Kalimantan | 0.4 % | 16 % | 38 % | 58 % → 59 % | 40 % → 46 % |
| Congo basin, DR Congo | 0.0 % | 0 % | 0 % | 61 % → 61 % | 46 % → 46 % |
| Chiquitania, Bolivia | 0.8 % | 36 % | 45 % | 80 % → 82 % | 63 % → 67 % |
| Alberta, boreal | 0.1 % | 1 % | 9 % | 75 % → 75 % | 53 % → 54 % |
| Sweden, boreal | 0.3 % | 5 % | 14 % | 42 % → 42 % | 10 % → 11 % |
| Georgia, pine | 0.1 % | 3 % | 7 % | 39 % → 39 % | 15 % → 16 % |
| Mosquitia, Honduras | 5.2 % | 52 % | 64 % | 40 % → 49 % | 12 % → 21 % |
| Petén, Guatemala | 2.7 % | 70 % | 87 % | 20 % → 33 % | 3 % → 11 % |

What this shows:

- **In four forests the false alarms are where the maps disagree.** In
  Petén, the Mosquitia, the Chiquitania and Central Kalimantan, 16–70 %
  of the 1 % false alarms and 38–87 % of the 0.1 % ones sit on cells
  WorldCover shows as open (mostly grassland in Petén and the
  Mosquitia, shrubland in the Chiquitania, shrubland and bare ground in
  Kalimantan). Only 0.4–5.2 % of the stable forest there is open on
  WorldCover.
- **Setting the cut-off on forest both maps agree on raises recall
  there.** Petén goes from 20 % to 33 % at 1 % and from 3 % to 11 % at
  0.1 %; the Mosquitia from 40 % to 49 % and 12 % to 21 %; Kalimantan
  from 40 % to 46 % at 0.1 %; the Chiquitania from 80 % to 82 % and 63 %
  to 67 %. At the other eight sites recall moves by 2 points or less.
- **It does not explain the hotspots.** False alarms inside the hotspot
  blocks of section 4.50 are on open WorldCover cells neither clearly
  more nor less often than the others (more in the Chiquitania, less in
  the Mosquitia). So whatever crowds them is not this disagreement.

**What it means.** Hansen's 2000 canopy map and its loss record call
these cells unbroken forest; a 2020 land-cover map calls them open.
Either Hansen missed loss there, such as fire, grazing or slow damage
(degradation), or WorldCover is wrong. The radar agrees with WorldCover
often enough that some of the "false" alarms are probably right
[inferred]. For a user the fix is cheap: set the cut-off only where both
maps agree on forest. That drops 0–5 % of the stable forest and changes
nothing where the maps agree. Using the same 2020 map to limit where the
watch looks is a different matter (section 4.52). For a NISAR check in
frontier areas with frequent fire or cattle ranching, a false alarm on
such a cell should be checked on images before it is counted. The
result is `results/public-coherence/hotspot-cover.json`, written by
`understory-hotspot-cover`, which also gives the WorldCover classes and
closeness to old loss for each group.

### 4.52 Does the agreed forest help a watch with no labels?

Section 4.51 set the cut-off on forest both maps agree on, which needs
loss labels (an answer key). Most NISAR users will run the watch of
section 4.19 instead: no labels, a yearly budget of 1 % (it flags a
fixed share of what it watches), and alerts only when both its
cleaned signals rise. We ran that watch twice, once on all forest
and once only on forest that WorldCover 2020 also maps as tree cover. We
scored both on every 2020 clearing in the full forest, so a clearing the
mask drops counts as missed [REAL]:

| Site | 2020 clearings outside agreed forest | 2020 clearings found, all → agreed forest | False alarms on stable forest, all → agreed |
|---|---|---|---|
| Pará, Brazil | 1 % | 28 % → 28 % | 0.24 % → 0.24 % |
| Oregon Coast Range | 3 % | 38 % → 38 % | 0.37 % → 0.38 % |
| Virginia | 14 % | 49 % → 43 % | 0.23 % → 0.31 % |
| Riau, Sumatra | 30 % | 12 % → 11 % | 0.16 % → 0.19 % |
| Central Kalimantan | 29 % | 48 % → 30 % | 0.24 % → 0.43 % |
| Congo basin, DR Congo | 1 % | 57 % → 56 % | 0.85 % → 0.85 % |
| Chiquitania, Bolivia | 61 % | 52 % → 17 % | 0.41 % → 0.67 % |
| Alberta, boreal | 46 % | 37 % → 25 % | 0.18 % → 0.40 % |
| Sweden, boreal | 0 % | 20 % → 21 % | 0.52 % → 0.51 % |
| Georgia, pine | 6 % | 22 % → 20 % | 0.40 % → 0.47 % |
| Mosquitia, Honduras | 13 % | 25 % → 25 % | 0.48 % → 0.39 % |
| Petén, Guatemala | 11 % | 9 % → 10 % | 0.53 % → 0.43 % |

What this shows:

- **A map made in the watched year removes that year's clearings.**
  WorldCover 2020 was built from 2020 images, so land cleared in 2020
  often already shows as open. Masking the watch with it drops 29–61 %
  of the 2020 clearings in Riau, Central Kalimantan, the Chiquitania
  and Alberta, and 6–14 % in Virginia, Georgia, Petén and the Mosquitia.
- **The lost clearings cost twice.** The watch flags a fixed share of
  what it watches, so the alerts that went to those clearings move to
  stable forest. In the Chiquitania recall falls from 52 % to 17 % and
  false alarms rise from 0.41 % to 0.67 %. Central Kalimantan and
  Alberta lose 12–18 points and about double their false alarms.
- **Where the maps disagree most, it helps a little.** In Petén and the
  Mosquitia false alarms on stable forest fall by about a fifth (0.53 %
  to 0.43 % and 0.48 % to 0.39 %), and recall stays the same, even
  though 11–13 % of the clearings are outside the mask.

**What it means.** Map agreement is safe for setting a cut-off, where
only stable forest is masked (section 4.51). It is not safe for choosing
what to watch, unless the map is older than the watched year. A
land-cover map describes the year its images came from. Using it to
mask that same year hides the very changes the watch is meant to catch.
For a NISAR watch the rule is simple: build the forest mask from maps
of earlier years, and report what share of the watched year's loss the
mask leaves out. We have not tested a pre-2020 land-cover map here, so
whether one keeps the Petén and Mosquitia gain without the losses
elsewhere is open [PREDICTION, untested: running the watch on 2021
loss with a WorldCover 2020 mask would test it]. The result
is `results/public-coherence/agreed-forest-watch.json`, written by
`understory-agreed-forest-watch`.

### 4.53 Can the radar make its own forest mask?

Section 4.52 found that a map made in the watched year hides that year's
clearings. A NISAR user has a mask source that is older than the watch:
the radar's own first season. We scored every forest cell by how open
it looked in the winter season (December 2019 to February 2020). The
score is the average of its ranks for low VH backscatter (little radar
signal bouncing back) and high 12-day coherence (two images 12 days
apart that look alike). Both are signs of open ground. We dropped the
most open-looking 1 %, 3 % or 5 % of the forest and ran the section
4.19 no-label watch on the rest. No labels are used. Recall is scored
on every 2020 clearing in the full forest, so dropped clearings count as
missed. At 3 % [REAL]:

| Site | 2020 clearings dropped | Dropped cells WorldCover calls open | 2020 clearings found, all → masked | False alarms on stable forest, all → masked |
|---|---|---|---|---|
| Pará, Brazil | 2.5 % | 3 % | 28 % → 29 % | 0.24 % → 0.19 % |
| Oregon Coast Range | 7.1 % | 2 % | 37 % → 37 % | 0.33 % → 0.31 % |
| Virginia | 13.3 % | 3 % | 49 % → 47 % | 0.23 % → 0.24 % |
| Riau, Sumatra | 34.0 % | 36 % | 12 % → 12 % | 0.16 % → 0.16 % |
| Central Kalimantan | 14.7 % | 13 % | 48 % → 48 % | 0.24 % → 0.22 % |
| Congo basin, DR Congo | 5.1 % | 0 % | 57 % → 53 % | 0.85 % → 0.82 % |
| Chiquitania, Bolivia | 5.9 % | 22 % | 52 % → 56 % | 0.41 % → 0.31 % |
| Alberta, boreal | 31.9 % | 15 % | 37 % → 31 % | 0.18 % → 0.28 % |
| Sweden, boreal | 16.3 % | 5 % | 20 % → 18 % | 0.52 % → 0.53 % |
| Georgia, pine | 6.1 % | 3 % | 22 % → 22 % | 0.40 % → 0.37 % |
| Mosquitia, Honduras | 1.2 % | 23 % | 25 % → 26 % | 0.48 % → 0.41 % |
| Petén, Guatemala | 0.7 % | 49 % | 9 % → 11 % | 0.53 % → 0.44 % |

Oregon's forest here is smaller than in section 4.52 because part of its
tile (the square of land the site sits in) has no winter radar, so its
all-forest row differs slightly.

What this shows:

- **In the dry-season frontiers it does what WorldCover did, without
  the cost.** In Petén, the Mosquitia, the Chiquitania and Pará, false
  alarms on stable forest fall by 15–24 % and recall rises by 1–4
  points. The mask drops 0.7–5.9 % of the 2020 clearings there, against
  11–61 % for WorldCover 2020 in section 4.52. In the Chiquitania, where
  WorldCover cut recall from 52 % to 17 %, the radar mask raises it to
  56 %.
- **The radar agrees with WorldCover on the disputed cells.** Of the
  most open-looking 1 % of Petén's forest, 85 % is open on WorldCover,
  against 2.7 % of its stable forest; the Mosquitia, the Chiquitania and
  Central Kalimantan show 28–42 %. Two independent sources, one camera
  and one radar, call these cells open. That makes it more likely that
  Hansen missed loss there than that WorldCover is wrong [inferred].
- **In the boreal forests and the Congo basin it costs.** Alberta loses
  6 points of recall and its false alarms rise from 0.18 % to 0.28 %,
  because 32 % of its 2020 clearings already look open in the winter
  radar. Sweden and the Congo basin lose about 3 points each. Boreal
  logging is often done in winter on frozen ground, so there the mask
  season is the cutting season [inferred]. Riau also drops 34 % of its
  clearings, but the watch missed those anyway, so its recall barely
  moves.

**What it means.** A mask is only safe if it is built from a season
before the clearing season. Where clearing follows the dry season, as in
Central America and the Bolivian lowlands, the radar's own
December-to-February data gives a mask that cuts false alarms by about
a fifth and loses almost no clearings, with no labels and no second
map. Where cutting happens in the season the mask is built from, as in
the boreal forests, the mask hides clearings and should not be used. A
user can tell which case applies from local knowledge of when cutting
happens, not from the data alone (section 4.54).
For NISAR, whose L-band sees through the canopy better than C-band
(the shorter waves used here), the same test
should be rerun with the season before each site's cutting season
[PREDICTION, untested: rerunning this section on NISAR data
would show whether L-band keeps the drop in false alarms]. The result is `results/public-coherence/radar-forest-mask.json`,
written by `understory-radar-forest-mask`, which also gives the 1 % and
5 % drops.

### 4.54 Can the radar data warn that the mask is hiding clearings?

The watch (section 4.19) checks the forest every
season and flags a cell (one square of the map) if any season looks
unusual. Section 4.53 added a mask: before the watch runs, it drops the
forest cells that already looked open in the first season (winter).
The mask helps in the dry-season frontiers (areas where forest is being
newly cleared) and hurts in the boreal (far-northern) forests. A user
with no labels (no known clearings to check against) needs to know
which case they are in.

One warning sign needs no labels. If the mask is
removing the places where cutting spreads that year, the cells it drops
should sit next to cells the unmasked watch flags later in the year
more often than the forest it keeps does. For the same 3 % mask, the
table gives the share of dropped and of kept forest within two cells
(about 80 m) of a flag, and their ratio. From the labels, it also gives
how many times more 2020 clearings the dropped cells hold than the
forest as a whole, and the change in recall (the share of real
clearings found) when the mask is used [REAL]:

| Site | Dropped cells near a flag | Kept forest near a flag | Warning ratio | Clearings in dropped cells, times the forest rate | Recall change with the mask, points |
|---|---|---|---|---|---|
| Pará, Brazil | 7 % | 4 % | 2.0 | 0.8 | +1 |
| Oregon Coast Range | 9 % | 4 % | 2.4 | 2.4 | 0 |
| Virginia | 9 % | 3 % | 3.1 | 4.4 | −3 |
| Riau, Sumatra | 5 % | 3 % | 1.9 | 11.3 | 0 |
| Central Kalimantan | 11 % | 3 % | 4.0 | 4.9 | −1 |
| Congo basin, DR Congo | 10 % | 10 % | 1.0 | 1.7 | −3 |
| Chiquitania, Bolivia | 23 % | 2 % | 10.8 | 2.0 | +4 |
| Alberta, boreal | 22 % | 2 % | 9.2 | 10.6 | −6 |
| Sweden, boreal | 13 % | 3 % | 4.3 | 5.4 | −2 |
| Georgia, pine | 5 % | 3 % | 1.6 | 2.0 | 0 |
| Mosquitia, Honduras | 16 % | 3 % | 5.3 | 0.4 | +2 |
| Petén, Guatemala | 19 % | 2 % | 8.0 | 0.2 | +1 |
What this shows:

- **The warning does not work.** It does not follow how many clearings
  the dropped cells hold: the rank correlation (whether the two rise
  and fall in the same order) is −0.06 over the twelve sites. The ratio
  is highest in the Chiquitania (10.8), where the mask helps most, and
  in Alberta (9.2), where it hurts most.
- **The same pattern has two causes.** In the frontiers, the watch's
  false alarms (stable forest flagged by mistake) bunch up next to land
  that looked open in winter, the disputed cells of section 4.51. That
  is why dropping those cells cuts false alarms. In the boreal, the
  watch's real alerts bunch up at cutting fronts that were already open
  in winter. Being close to the watch's flags cannot tell a false-alarm
  hotspot from a cutting front [inferred].

**What it means.** Whether a first-season mask is safe has to be
decided with information from outside the radar: the local cutting
calendar, or a few labelled clearings from the year being watched. Even
the labelled number in the fifth column does not separate the cases
well. The Congo basin loses 3 points at only 1.7 times the forest rate,
and Riau loses nothing at 11.3, because there the dropped clearings
were ones the watch missed anyway. So a label check should compare
recall with and without the mask, as section 4.29 did for the clean-up
step, rather than count clearings inside the mask. A user of NISAR (the
new NASA and Indian radar satellite) should not apply the mask based on
the radar alone. The result is `results/public-coherence/mask-warning.json`,
written by `understory-mask-warning`.

### 4.55 How few labelled clearings decide whether to mask?

Section 4.54 left the mask decision to the cutting calendar or a few
labels. To find how few are enough, we ran the section 4.19 watch with
and without the 3 % winter mask at each site. We then drew random sets
of 10 to 200 of the 2020 clearings, as if a user had checked that many
clearings on images, and chose the mask when it found more of them. A
tie means no mask. The right call is the one made with all the
clearings; a change of under half a point counts as either. The table
gives the share of 400 draws that made the right call [REAL]:

| Site | Recall change with the mask, points | Right call | 10 | 25 | 50 | 100 | 200 clearings |
|---|---|---|---|---|---|---|---|
| Pará, Brazil | +1.1 | mask | 18 % | 35 % | 51 % | 59 % | 77 % |
| Oregon Coast Range | 0.0 | either | 100 % | 100 % | 100 % | 100 % | 100 % |
| Virginia | −2.5 | no mask | 84 % | 75 % | 83 % | 87 % | 90 % |
| Riau, Sumatra | −0.4 | either | 100 % | 100 % | 100 % | 100 % | 100 % |
| Central Kalimantan | −0.7 | no mask | 80 % | 70 % | 67 % | 68 % | 68 % |
| Congo basin, DR Congo | −3.4 | no mask | 98 % | 98 % | 98 % | 99 % | 100 % |
| Chiquitania, Bolivia | +4.2 | mask | 41 % | 65 % | 86 % | 92 % | 100 % |
| Alberta, boreal | −5.8 | no mask | 82 % | 84 % | 88 % | 95 % | 98 % |
| Sweden, boreal | −2.4 | no mask | 87 % | 84 % | 82 % | 84 % | 90 % |
| Georgia, pine | −0.3 | either | 100 % | 100 % | 100 % | 100 % | 100 % |
| Mosquitia, Honduras | +1.5 | mask | 16 % | 36 % | 52 % | 80 % | 92 % |
| Petén, Guatemala | +1.4 | mask | 18 % | 33 % | 51 % | 70 % | 90 % |
What this shows:

- **About 200 clearings settle it where it matters.** With 200, the call
  is right in at least 90 % of draws at ten sites. Where the mask changes
  recall by more than 3 points (the Chiquitania, Alberta and the Congo
  basin), 100 are enough for 92–99 %.
- **Small samples default to no mask, and that costs little.** With 10
  or 25 clearings, most draws show no difference, so the tie rule leaves
  the mask off. Where the mask was right, that costs 1–4 points of
  recall; where it was wrong, it saves up to 6.
- **Close calls stay close.** In Pará and Central Kalimantan the mask
  changes recall by about a point, and even 200 clearings get it right
  only 68–77 % of the time. Getting those wrong costs about a point.

**What it means.** A user who can check about 200 clearings from the
watched year on optical (camera) images can decide on the mask from
recall alone. That misses half of what the mask does. In the frontiers,
its main gain is 15–24 % fewer false alarms (section 4.53), which
clearings cannot show. Checking the same number of the watch's flags on
forest that looks stable would measure that half; we did not simulate
it here. With no labels at all, leave the mask off: the worst case is
the 4 points the Chiquitania would have gained. The result is
`results/public-coherence/mask-label-check.json`, written by
`understory-mask-label-check`.

### 4.56 Does the watch work on open woodland?

Every watch so far runs on forest with at least 70 % canopy (tree-top
cover) in 2000. NISAR's requirement is wider: it must catch changes of
more than half the woody canopy cover, which takes in open woodland,
dry forest and savanna. We ran section 4.19's no-label watch three ways.
That watch uses two signals: coherence (how alike two radar images of
the same spot, taken days apart, are) and the VH drop (the fall in
returned radar signal when trees are removed). It is cleaned up and
checks every season, with a yearly false-alarm budget of 1 % (the
cut-off is set so 1 % of stable forest is flagged). The three ways: on
forest as before; on woodland with 30–70 % canopy in 2000 on its own;
and on the two pooled into one watch. Both groups are cells with at
most 5 % lost in 2001–2019. Stable cells had no loss through 2023, and
cleared cells lost at least half their area in 2020 and little in other
years. The forest watch matches section 4.19 exactly. Recall is given
only where a group has at least 50 cleared cells [REAL]:

| Site | Woodland share of watched cells | Woodland share of 2020 clearings | Forest recall, watched alone | Woodland recall, watched alone | Woodland false alarms, alone | Forest recall, pooled | Woodland false alarms, pooled |
|---|---|---|---|---|---|---|---|
| Georgia, pine | 33 % | 27 % | 22 % | 15 % | 0.8 % | 20 % | 1.1 % |
| Riau, Sumatra | 37 % | 15 % | 12 % | 18 % | 0.6 % | 8 % | 1.3 % |
| Virginia | 21 % | 14 % | 49 % | 33 % | 0.7 % | 46 % | 1.1 % |
| Sweden, boreal | 30 % | 12 % | 20 % | 4 % | 1.0 % | 11 % | 2.2 % |
| Chiquitania, Bolivia | 12 % | 11 % | 52 % | 32 % | 0.7 % | 41 % | 4.5 % |
| Alberta, boreal | 35 % | 9 % | 37 % | 22 % | 0.9 % | 31 % | 1.3 % |
| Central Kalimantan | 9 % | 6 % | 48 % | 17 % | 0.8 % | 42 % | 2.8 % |
| Mosquitia, Honduras | 18 % | 6 % | 25 % | 8 % | 1.0 % | 20 % | 2.7 % |
| Petén, Guatemala | 14 % | 6 % | 9 % | 2 % | 1.1 % | 3 % | 5.8 % |
| Oregon Coast Range | 11 % | 2 % | 38 % | 15 % | 0.9 % | 27 % | 3.7 % |
| Pará, Brazil | 1 % | 1 % | 28 % | 16 % | 0.8 % | 23 % | 18.0 % |
| Congo basin, DR Congo | 0 % | 0 % | 57 % | — (6 cells) | 0.7 % | 57 % | 12.2 % |
Sites are ordered by woodland's share of the 2020 clearings.

What this shows:

- **A forest-only watch never looks at a real share of the clearing.**
  At nine sites, 6–27 % of the 2020 clearings in either group are in
  woodland: Georgia 27 %, Riau 15 %, Virginia 14 %, Sweden 12 % and the
  Chiquitania 11 %. In Pará, Oregon and the Congo basin it is 2 % or
  less.
- **Watched on its own budget, woodland works at about half the
  recall.** Woodland false alarms stay at 0.6–1.1 %, against the 1 %
  budget. Mean recall over the eleven sites with enough woodland
  clearings is 16 %, against 31 % for forest at the same sites, and
  woodland is lower than forest at ten of them. Riau is the exception
  (18 % against 12 %). Sweden (4 %) and Petén (2 %) are close to chance.
- **Pooling the two groups is a mistake.** One watch over both spends
  the budget on woodland, because stable woodland looks more open than
  forest. Woodland false alarms rise to 1.1–18 % (Pará 18 %, the Congo
  basin 12 %, Petén 5.8 %), and forest recall falls at every site, by up
  to 11 points in Oregon and the Chiquitania.

**What it means.** A monitor held to NISAR's woody-canopy requirement
should watch woodland, and as its own class: its own threshold, its own
false-alarm budget, and results reported apart from closed forest. At
C-band (the short radar waves of the free European satellite
Sentinel-1 used here) that class is found about half as well. At ~90 m,
a cell with 30–70 % canopy is often a forest edge mixed with open land,
not an even woodland. Also, Hansen's 2000 canopy map (the University of
Maryland forest map used as the answer key) is twenty years old by
2020. So the woodland group is a map category, not measured woodland.
Whether L-band (NISAR's longer radar waves) closes the gap between the
two classes is untested here [PREDICTION, untested]. The result is
`results/public-coherence/woodland-watch.json`, written by
`understory-woodland-watch`.

### 4.57 Does terrain change what the watch finds?

A radar looks sideways, so it sees slopes unevenly. Ground tilted
toward the sensor meets the beam at a small local incidence angle (the
angle at which the beam hits the ground) and is squeezed into fewer
image cells. Ground tilted away has a large angle and sends back less
signal. NISAR looks to one side only, so a monitor of hilly forest needs
to know whether its alerts depend on which way the ground faces. The
coherence data set gives the local incidence angle of each Sentinel-1
pass (each path of the satellite over the site) on the coherence grid,
but not which pass each seasonal value came from. So we took each
cell's average over the passes that cover it and split the watched
forest into ground tilted toward the radar (under 30°), level ground
(30–45°) and ground tilted away (45° and over). Section 4.19's no-label
watch ran once over the whole forest, and again with its own threshold
and budget for each class that holds at least 2 % of the forest. False
alarms are given as a multiple of level ground's rate, only for classes
with at least 1 % of the forest. The figure with a threshold per class
is in brackets [REAL]:

| Site | Local incidence, 5th–95th percentile | Level ground's share of forest | Tilted toward the radar: share | False alarms vs level | Tilted away: share | False alarms vs level | Recall change with a threshold per class, points |
|---|---|---|---|---|---|---|---|
| Mosquitia, Honduras | 16–60° | 43 % | 26 % | 1.8× (0.9×) | 31 % | 0.1× (0.6×) | +0.5 |
| Oregon Coast Range | 18–61° | 47 % | 22 % | 0.9× (1.3×) | 31 % | 0.9× (1.0×) | +0.1 |
| Virginia | 30–50° | 82 % | 4 % | 4.0× (3.4×) | 14 % | 1.1× (2.6×) | −1.2 |
| Pará, Brazil | 28–47° | 82 % | 8 % | 2.7× (2.2×) | 10 % | 1.9× (1.5×) | +0.5 |
| Sweden, boreal | 31–46° | 89 % | 3 % | 0.7× (1.0×) | 8 % | 1.1× (1.0×) | 0.0 |
| Central Kalimantan | 34–46° | 92 % | under 1 % | — | 7 % | 1.1× (2.1×) | −0.8 |
| Alberta, boreal | 31–44° | 92 % | 3 % | 0.3× (1.4×) | 5 % | 2.8× (0.9×) | +0.2 |
| Congo basin, DR Congo | 33–45° | 93 % | under 1 % | — | 6 % | 1.3× (1.2×) | +0.2 |
| Chiquitania, Bolivia | 32–45° | 93 % | 1 % | 2.7× (1.9×) | 6 % | 1.2× (1.0×) | −0.1 |
| Petén, Guatemala | 32–43° | 96 % | 1 % | 5.8× (1.4×) | 2 % | 2.8× (1.2×) | +0.1 |
| Riau, Sumatra | 38–41° | 99 % | under 1 % | — | under 1 % | — | 0.0 |
| Georgia, pine | 34–42° | 99 % | under 1 % | — | under 1 % | — | +0.2 |
Sites are ordered by level ground's share. In Riau the two passes look
from opposite sides, so the average hides slope; the site is flat
(38–41°). Central Kalimantan and the Congo basin have one pass each.

What this shows:

- **Most of these forests look level to the radar.** Level ground holds
  82–99 % of the watched forest at ten sites. Only the Mosquitia and the
  Oregon Coast Range are hilly, with a quarter to a third of the forest
  on each kind of slope.
- **Tilted ground gets more of the false alarms.** With one threshold,
  forest on a slope class that holds at least 1 % of the site has
  1.8–5.8 times level ground's false-alarm rate at six sites: Petén 5.8
  times toward the radar and 2.8 away, Virginia 4.0, Pará 2.7 and 1.9,
  the Chiquitania 2.7, Alberta 2.8 away, and the Mosquitia 1.8 toward.
  Oregon and Sweden show no such pattern (0.7–1.1 times).
- **A threshold per class does not find more.** Total recall moves by
  −1.2 to +0.5 points. It evens out false alarms in Petén (5.8 to 1.4
  times), Alberta and the Mosquitia, but not in Virginia or Central
  Kalimantan, where ground tilted away goes from 1.1 to 2.6 and 2.1
  times.

**What it means.** At ~90 m, terrain does not limit how much a C-band
watch finds in these forests; it changes where its false alarms fall.
At half the sites, an alert on a slope, above all one tilted toward the
radar, is two to six times as likely to be false. A field team should
check those last or give them a second look. A threshold per slope
class is not worth the extra complexity as a rule. The local incidence
layers come with the coherence data and cost nothing to add to an
alert. How NISAR's one-sided L-band view and smaller cells change this
is untested here [PREDICTION, untested]. The result is
`results/public-coherence/terrain-watch.json`, written by
`understory-terrain-watch`.

### 4.58 Does asking a later season to confirm an alert weed out false alarms?

Alert services grade their alerts. A first sighting is low confidence;
it becomes high confidence when later images still show the change.
A clearing stays open for months; noise does not. We graded
section 4.19's no-label watch the same way. A spring or summer 2020
alert is confirmed when, in some later season of 2020, the cell still
ranks in the top 10 %, 5 % or 1 % of the watched forest on either
signal. Fall alerts have no later season in the data, so they stay
pending. The table gives the strictest level, top 1 %, and what happens
to the watch when it keeps only confirmed and pending alerts [REAL]:

| Site | Spring and summer alerts on 2020 clearing confirmed | Spring and summer false alarms confirmed | False alarms on stable forest: all alerts → confirmed and pending | 2020 clearings found: all → confirmed and pending |
|---|---|---|---|---|
| Pará, Brazil | 92 % | 24 % | 0.24 % → 0.06 % | 28 % → 27 % |
| Alberta, boreal | 95 % | 31 % | 0.18 % → 0.06 % | 37 % → 36 % |
| Congo basin, DR Congo | 65 % | 15 % | 0.85 % → 0.40 % | 57 % → 37 % |
| Georgia, pine | 84 % | 58 % | 0.40 % → 0.25 % | 22 % → 20 % |
| Central Kalimantan | 98 % | 60 % | 0.24 % → 0.16 % | 48 % → 48 % |
| Mosquitia, Honduras | 72 % | 53 % | 0.48 % → 0.34 % | 25 % → 19 % |
| Virginia | 97 % | 75 % | 0.23 % → 0.18 % | 49 % → 48 % |
| Sweden, boreal | 96 % | 82 % | 0.52 % → 0.44 % | 20 % → 20 % |
| Chiquitania, Bolivia | 95 % | 76 % | 0.41 % → 0.35 % | 52 % → 51 % |
| Oregon Coast Range | 97 % | 81 % | 0.37 % → 0.32 % | 38 % → 38 % |
| Petén, Guatemala | 72 % | 76 % | 0.53 % → 0.46 % | 9 % → 7 % |
| Riau, Sumatra | 58 % | 99 % | 0.16 % → 0.16 % | 12 % → 9 % |
Sites are ordered by how far confirmation cuts false alarms.

What this shows:

- **Most false alarms last as long as clearings.** At the looser top-5 %
  level, 88–100 % of spring and summer alerts on clearing are confirmed
  at eleven sites, and so are 73–100 % of false alarms. These are places
  that look open all year, as section 4.51 found, not noise. The Congo
  basin is the exception: 36 % of its false alarms are confirmed.
- **At the top-1 % level, confirming helps at a few sites.** False
  alarms fall by three-quarters in Pará, two-thirds in Alberta, and a
  third or more in Georgia and Central Kalimantan, for a loss of 2
  points of recall or less. Elsewhere they fall by 0–29 %.
- **Where clearings fade, confirming costs a lot.** The Congo basin's
  false alarms halve, but recall falls from 57 % to 37 %: small farm
  plots there stop looking open within months (section 4.21). Riau
  loses 3 points and no false alarms, because its false alarms last and
  its clearings do not.

**What it means.** Grading alerts by a later season is cheap and worth
doing where clearing leaves land open, as in pasture and plantation
frontiers. But it does not cure C-band false alarms. Most of them sit on
land that looks open all year, and the fix for those is a mask
(sections 4.51–4.53), not waiting. In small-farm areas, an unconfirmed
alert is still likely a real clearing. Fall alerts need the next year's
first season to be confirmed, and these data do not include it. The
result is `results/public-coherence/confirm-watch.json`, written by
`understory-confirm-watch`.

### 4.59 Can the data set's own decay fit grade the watch's alerts?

Section 4.58 found that most false alarms last all year, so a later
season cannot remove them. The coherence data set carries a second clue
at no cost. For every season it fits a decay model to its coherence
pairs, a curve of how coherence fades as the gap between images grows.
It publishes three layers: the decay time τ (how fast coherence fades),
the long-term coherence ρ and the fit error (section 4.33). Our question
was whether new clearing and land that is open all year lose coherence
in different ways. We read each layer, for the VV channel, in the
season when an alert of section 4.19's watch was first raised. Then we
asked how well it tells alerts on 2020 clearing apart from alerts on
stable forest [REAL].

We looked at all three layers before choosing one, so the choice is
not blind. τ was the only one that pointed the same way at most sites.
ρ and the fit error flip direction between forests (ρ scores 0.07 in
Riau and 0.73 in Alberta; the fit error 0.22 in Riau and 0.84 in
Pará). The grade is then simple and needs no labels: an alert is high
grade when its τ is at or above the median τ of that site's own
alerts. The table gives each site:

| Site | Chance a clearing alert has the longer decay time than a false alarm | Alerts on 2020 clearing: high grade / low grade | Found clearings in the high grade | False alarms in the high grade |
|---|---|---|---|---|
| Pará, Brazil | 0.93 | 98 % / 55 % | 67 % | 6 % |
| Oregon Coast Range | 0.85 | 88 % / 40 % | 70 % | 18 % |
| Georgia, pine | 0.84 | 89 % / 45 % | 68 % | 17 % |
| Riau, Sumatra | 0.83 | 97 % / 75 % | 62 % | 13 % |
| Central Kalimantan | 0.77 | 84 % / 61 % | 64 % | 35 % |
| Sweden, boreal | 0.76 | 71 % / 31 % | 71 % | 31 % |
| Alberta, boreal | 0.74 | 90 % / 79 % | 53 % | 32 % |
| Virginia | 0.70 | 89 % / 67 % | 58 % | 27 % |
| Petén, Guatemala | 0.55 | 48 % / 38 % | 57 % | 47 % |
| Congo basin, DR Congo | 0.51 | 10 % / 10 % | 49 % | 51 % |
| Mosquitia, Honduras | 0.48 | 49 % / 58 % | 48 % | 56 % |
| Chiquitania, Bolivia | 0.42 | 53 % / 66 % | 46 % | 59 % |
The second column is an area under the curve (AUC): 0.5 is a coin toss
and 1.0 a perfect split.

What this shows:

- **At eight sites the decay time grades alerts well.** The high grade
  is 71–98 % clearing, against 31–79 % for the low grade. It holds
  53–71 % of the clearings the watch found but only 6–35 % of its false
  alarms. In Pará 98 % of high-grade alerts are real.
- **At four sites it does nothing, or points the wrong way.** In the
  Congo basin, Petén, the Mosquitia and the Chiquitania, the two grades
  are within 13 points of each other, and in the Chiquitania and the
  Mosquitia the low grade is the cleaner one. These are the small-farm
  and fire frontiers, where a cleared plot is burned, planted or left to
  regrow within the season (sections 4.21 and 4.51).
- **The other two layers are not safe to use.** A layer that points one
  way in Alberta and the other way in Riau cannot be used without labels
  from each site.

**What it means.** A NISAR alert service can sort its alerts into two
piles using only the decay fit it would compute anyway. In pasture,
plantation, timber and boreal frontiers, the top pile is mostly real.
That lets an analyst with time for half the alerts check the right
half. The grade should not be used to throw alerts away, and not at all
in small-farm or fire-driven frontiers until labels there show it
works. τ was picked after looking at these twelve sites, so the fair
test is a new site; section 4.60 runs it. The result is
`results/public-coherence/decay-grade.json`, written by
`understory-decay-grade`.

### 4.60 Does the decay-time grade hold at sites it was not chosen on?

Section 4.59 picked τ after looking at its twelve sites, so it had not
been tested. We chose six one-degree tiles (squares of land) never used
in this work. Before reading any of them, we saved a prediction for
each to the repository (`decay_grade_new_sites.py`, commit 6124b92).
The rule from section 4.59 says the grade works where whole areas are
cleared at once and fails in small-farm land. A site counts as working
when τ's AUC is at least 0.70 and the high grade holds at least 15
points more clearing than the low grade. It counts as failing when the
AUC is below 0.60 [REAL]:

| Site | Predicted | AUC for τ | Alerts on 2020 clearing: high grade / low grade | Alerts on clearing, and false alarms | Outcome |
|---|---|---|---|---|---|
| Finland, boreal | works | 0.71 | 71 % / 46 % | 2,090 and 1,442 | works |
| Mississippi, pine | works | 0.73 | 83 % / 55 % | 2,108 and 949 | works |
| Liberia | fails | 0.48 | 92 % / 92 % | 2,320 and 201 | fails |
| Rondônia, Brazil | works | 0.69 | 76 % / 51 % | 2,895 and 1,616 | just short of the bar |
| Paraguayan Chaco | works | 0.86 | 7 % / 1 % | 12 and 274 | too few clearings to test |
| Côte d'Ivoire | fails | none | none | 0 and 7 | no forest left to watch |
What this shows:

- **Three predictions held and none was proven wrong.** The grade worked
  in the Finnish and Mississippi timber forests and failed in Liberia's
  small-farm land, as predicted. Rondônia's cattle frontier came within
  0.01 of the bar, with a 25-point gap between the grades; by the rule
  written down first, it does not count.
- **Two tiles could not test anything.** In the Chaco tile the watch
  raised only 12 alerts on 2020 clearing, against 274 false alarms. In
  the Côte d'Ivoire tile it raised 7 alerts in all, none on clearing:
  the tile holds almost no closed forest that was intact before 2020.
  We report both rather than swap them for tiles that would work.
- **The decay fit's other two layers stayed unreliable.** ρ scored
  0.27–0.56 at the four tiles that could be read, below a coin toss at
  two of them.

**What it means.** The decay-time grade carries over to new forests of
the kind it was predicted to work in, and fails where it was predicted
to fail. So it is fit to sort an analyst's alerts in timber, plantation,
boreal and probably pasture frontiers, leaving small-farm frontiers
unsorted. Six tiles is a small test, and two of them told us nothing.
The result is `results/public-coherence/decay-grade-new-sites.json`,
written by `understory-decay-grade-new-sites`.

### 4.61 Does the watch keep its promise at six more new sites?

The watch of section 4.19 was built and scored on the same twelve
tiles. We chose six more tiles, used nowhere else in this work, and
before reading any of them saved three predictions
(`watch_new_sites.py`, commit 3582cdb): the watch flags at most 1 % of
stable forest at every tile; its mean recall lands within 12 points of
the study sites' 33 %; and the decay-time grade of section 4.59 works in
the soy, timber, plantation and oil-palm tiles and fails in the two
small-farm tiles [REAL]:

| Site | Forest cleared in 2020 | False alarms | 2020 clearings found | Alerts on 2020 clearing | Decay grade: predicted → outcome (AUC) |
|---|---|---|---|---|---|
| Sabah, Malaysia | 0.40 % | 0.63 % | 72 % | 33 % | works → works (0.82) |
| Cameroon, east | 0.05 % | 0.94 % | 47 % | 3 % | fails → fails (0.27) |
| Chile, Biobío plantations | 2.62 % | 0.47 % | 23 % | 65 % | works → works (0.72) |
| Mato Grosso, Brazil | 2.05 % | 0.54 % | 20 % | 46 % | works → fails (0.57) |
| New Brunswick, Canada | 1.60 % | 0.78 % | 17 % | 29 % | works → works (0.83) |
| Madagascar, east | 0.31 % | 0.89 % | 7 % | 3 % | fails → fails (0.48) |
What this shows:

- **The false-alarm promise held at all six tiles.** False alarms were
  0.47–0.94 %, under the promised 1 %. But two tiles, Cameroon and
  Madagascar, came closer to the limit than any study site (0.85 % at
  most).
- **Recall carried over.** Mean recall was 31 %, against 33 % at the
  study sites, with the same wide spread between forests: 72 % in Sabah,
  7 % in eastern Madagascar.
- **Where clearing is rare, almost every alert is false.** In the
  Cameroon and Madagascar tiles, under a third of a percent of the
  forest was cleared in 2020. So even a 1 % false-alarm rate buries the
  real alerts: 3 % of alerts there are on clearing, against 29–65 % in
  the four busier tiles. A low false-alarm rate is not enough where
  little clearing happens.
- **The decay grade held in five of six tiles and failed in pasture.**
  It worked in all three timber and plantation tiles and in Sabah, and
  failed in both small-farm tiles, as predicted. It failed in Mato
  Grosso's soy and pasture frontier (AUC 0.57). With Rondônia falling
  short in section 4.60, two Brazilian ranching and soy tiles have now
  missed, so our rule was wrong about pasture; Pará's strong result in
  section 4.59 does not carry over.

**What it means.** Across twelve tiles chosen after the method was
fixed (sections 4.60 and 4.61), the decay-time grade worked at all four
timber, plantation and boreal tiles and in Sabah, failed at all three
small-farm tiles, and was unreliable in ranching and soy. The watch's
false-alarm promise and its typical recall both carried over to new
ground. What does not carry over is usefulness where clearing is rare.
There, an analyst needs either a much tighter budget or a reason to
look, such as a mapped road or concession, before trusting an alert.
The result is `results/public-coherence/watch-new-sites.json`, written
by `understory-watch-new-sites`.

### 4.62 Can last year's loss map say how many alerts will be real?

Section 4.61 found that even at a 1 % false-alarm rate (the cut-off is set so
1 % of stable forest gets flagged by mistake), 97 % of alerts can be false
where little forest is cut. The share of alerts that are real follows from
three numbers. The first is the watch's recall r: the share of real clearings
it flags. (The watch checks every season and flags a map cell, a square about
90 m across, if any season looks unusual.) The second is its false-alarm rate
f. The third is the share q of the forest cleared that year. The share of real
alerts is r q / (r q + f (1 − q)).

A user starting a watch knows none of these for the year ahead. But they can
take r and f from published tests and q from last year's loss map. We did
exactly that: r = 33 % and f = 0.38 %, the averages over the twelve study
sites, and q from Hansen's 2019 loss in closed forest standing at the start
of 2019. (Hansen is the University of Maryland's yearly map of tree loss, used
here as the answer key.) We then compared this forecast with the share of
real alerts the watch actually gave in 2020 at 23 tiles. A tile is one 1° by
1° square of land, about 100 km across. The Côte d'Ivoire tile raised too few
alerts to score [REAL]:

| Site | Closed forest cleared in 2019 | Forecast share of real alerts | Actual share of real alerts |
|---|---|---|---|
| Paraguayan Chaco* | 0.04 % | 3 % | 4 % |
| Cameroon, east* | 0.05 % | 4 % | 3 % |
| Congo basin, DR Congo | 0.22 % | 16 % | 10 % |
| Madagascar, east* | 0.46 % | 28 % | 3 % |
| Sabah, Malaysia* | 0.75 % | 39 % | 33 % |
| Central Kalimantan | 1.1 % | 50 % | 73 % |
| Chiquitania, Bolivia | 1.2 % | 52 % | 60 % |
| Alberta, boreal | 1.6 % | 59 % | 85 % |
| Pará, Brazil | 1.6 % | 59 % | 78 % |
| Liberia* | 1.7 % | 59 % | 92 % |
| Virginia | 1.8 % | 61 % | 78 % |
| Oregon Coast Range | 1.8 % | 61 % | 65 % |
| Petén, Guatemala | 1.9 % | 63 % | 43 % |
| New Brunswick, Canada* | 1.9 % | 63 % | 29 % |
| Mosquitia, Honduras | 2.0 % | 64 % | 53 % |
| Mato Grosso, Brazil* | 2.1 % | 65 % | 46 % |
| Sweden, boreal | 2.3 % | 67 % | 52 % |
| Mississippi, pine* | 2.3 % | 67 % | 69 % |
| Finland, boreal* | 2.5 % | 69 % | 59 % |
| Rondônia, Brazil* | 2.8 % | 71 % | 64 % |
| Chile, Biobío plantations* | 4.2 % | 79 % | 65 % |
| Georgia, pine | 4.3 % | 80 % | 68 % |
| Riau, Sumatra | 5.3 % | 83 % | 87 % |

Tiles marked * are the twelve new tiles of sections 4.60 and 4.61. They
played no part in setting r and f.

What this shows:

- **The forecast gets the key question right.** It says correctly whether
  most alerts will be real or most false at 19 of 23 tiles: 10 of the 12
  study tiles and 9 of the 11 new ones. Central Kalimantan's forecast fell
  just under half, so it counts as a miss.
- **It is right at the extremes.** At the four tiles where under half a
  percent of closed forest was cleared in 2019 (the Congo basin, the Chaco,
  Cameroon and Madagascar), it forecast 3–28 % real alerts, and the watch
  gave 3–10 %. Wherever a percent or more was cleared, it forecast 50–83 %
  and the watch gave 29–92 %.
- **In between, it misses by about 14 points.** The average miss is 14
  points using 2019 loss and 13 using the true 2020 loss. So the error comes
  from recall and false alarms differing between forests, not from clearing
  changing between years. New Brunswick (forecast 63 %, actual 29 %) and
  Liberia (59 %, actual 92 %) miss most.

**What it means.** Before turning on a watch over a new region, a user can
tell from last year's public loss map whether its alerts will be mostly
real. Where well under half a percent of the forest is cut each year, alerts
will be mostly false at a 1 % false-alarm rate, however good the radar.
There the watch needs a tighter budget (fewer alerts allowed), a smaller
area, or another reason to look before an alert is passed on. For NISAR (a
new NASA and Indian radar satellite), any stated false-alarm rate should come
with the share of alerts expected to be real in that region. This formula
gives a first estimate from data anyone can download. The result is
`results/public-coherence/precision-forecast.json`, written by
`understory-precision-forecast`.

### 4.63 Does watching only forest next to earlier clearing make alerts worth reading?

Lesson 37 says to tighten the budget or narrow the area where alerts will be
mostly false. Section 4.13 found where to narrow it: in smallholder
landscapes (many small farms), nearly all of a year's clearing lies within
two cells of earlier loss. We ran section 4.19's watch at all 24 tiles two
ways: on the whole forest, and on forest within 2 cells (about 180 m) or 5
cells of Hansen loss before 2020. Each run had its own 1 % budget, meaning
the cut-off was set so 1 % of the forest it watches gets flagged. A smaller
zone at 1 % sends fewer alerts. So after seeing the first results we added
two more runs: the whole forest with a budget cut to send as few alerts as
the zone, and the zone with a budget raised to send as many as the whole
forest [REAL]. The table gives, for each run, the share of all 2020 clearing
found and the share of alerts that are real, at the tiles where anything
changed:

| Site | Clearing inside the 2-cell zone, in this share of forest | All forest, 1 % | 2-cell zone, 1 % of it | All forest, as few alerts as the zone | 2-cell zone, as many alerts as all forest |
|---|---|---|---|---|---|
| Congo basin, DR Congo | 91 % in 10 % | 57 % / 10 % | 31 % / 70 % | 28 % / 53 % | 67 % / 16 % |
| Sabah, Malaysia* | 71 % in 34 % | 72 % / 33 % | 44 % / 63 % | 55 % / 76 % | 55 % / 28 % |
| Mato Grosso, Brazil* | 51 % in 37 % | 20 % / 46 % | 11 % / 68 % | 12 % / 71 % | 17 % / 44 % |
| Chiquitania, Bolivia | 57 % in 26 % | 52 % / 60 % | 17 % / 71 % | 19 % / 76 % | 39 % / 48 % |
| Oregon Coast Range | 62 % in 39 % | 38 % / 65 % | 18 % / 79 % | 17 % / 73 % | 36 % / 63 % |
| Central Kalimantan | 52 % in 51 % | 48 % / 73 % | 18 % / 62 % | 28 % / 83 % | 24 % / 43 % |
| Cameroon, east* | 83 % in 29 % | 47 % / 3 % | 37 % / 8 % | 36 % / 7 % | 52 % / 3 % |
| Madagascar, east* | 89 % in 45 % | 7 % / 3 % | 5 % / 5 % | 5 % / 4 % | 8 % / 3 % |
| Paraguayan Chaco* | 21 % in 18 % | 86 % / 4 % | 14 % / 4 % | 86 % / 22 % | 14 % / 1 % |

Tiles marked * are new tiles from sections 4.60 and 4.61. At the other
fourteen tiles with alerts, the zone and the tighter whole-forest budget are
within 9 points of each other on the real share. Côte d'Ivoire gave no
alerts in any run.

What this shows:

- **Narrowing helps by sending fewer alerts, not by where it looks.** Run on
  the zone at 1 %, the watch's real share rises from 10 % to 70 % in the
  Congo basin, from 33 % to 63 % in Sabah and from 46 % to 68 % in Mato
  Grosso, and recall falls by about half. Spending the whole-forest number
  of alerts inside the zone removes the gain: 16 %, 28 % and 44 % real.
  Sending that same small number of alerts over the whole forest gives
  53 %, 76 % and 71 % real. So in Sabah and Mato Grosso, sending fewer
  alerts gives the whole gain.
- **The zone clearly beats a tighter budget at one tile.** In the Congo
  basin, 91 % of the year's clearing sat inside a zone covering a tenth of
  the forest. There the zone gives 70 % real alerts against 53 % for the
  tighter budget, at the same recall. In Oregon it leads by 6 points (79 %
  against 73 %). In Sabah and Central Kalimantan a tighter budget over the
  whole forest is better on both counts (Sabah 55 % found and 76 % real,
  against 44 % and 63 %).
- **Neither saves the rarest clearing.** In eastern Cameroon and Madagascar
  at most 8 % of alerts are real in any run. In the Chaco the zone holds
  only a fifth of the clearing.

**What it means.** Where a region's alerts will be mostly false, the main
control is the budget: send fewer alerts, taking the highest-scoring ones,
and accept finding about half as much. A zone around old clearing is worth
it only in a patchwork of small farms where nearly all new clearing sits
next to old plots, as in the Congo basin. Where clearing is as rare as in
the Cameroon and Madagascar tiles, neither approach makes C-band alerts
(from the short-wave Sentinel-1 radar) worth sending on their own. The
result is `results/public-coherence/edge-watch.json`, written by
`understory-edge-watch`.

### 4.64 Does the decay grade add anything beyond sending fewer alerts?

Section 4.63 found that most of what narrowing the watch gains comes from
sending fewer alerts. The decay-time grade of sections 4.59–4.61 also halves
the alerts. (Decay time, τ, is how fast coherence fades as the gap between
images grows. Coherence is how alike two radar images of the same spot,
taken days apart, are.) So the same doubt applies: is the grade's top half
cleaner because it picks better alerts, or only because it is half?

We ran section 4.19's watch at all 24 tiles three ways:

- at its 1 % budget;
- keeping only the high grade: alerts whose τ is at or above the tile's
  median;
- with a yearly budget cut until it sends as many alerts as the high grade.
  This keeps the highest-scoring alerts by the watch's own ranking.

Before the run we wrote the prediction into the code. At tiles where the
grade worked (high grade at least 15 points more real than the low grade),
the high grade would beat the cut budget's real share by at least 5 points
at most of them. Where the grade did not work, it would not [REAL]. The two
runs send the same number of alerts, to within 1 %, at every tile but the
Paraguayan Chaco (151 against 157):

| Site | High grade minus low grade, real share (4.59–4.61) | High grade: found / real | Cut budget, as many alerts: found / real | Real share, grade minus cut |
|---|---|---|---|---|
| Oregon Coast Range | +48 | 27 % / 88 % | 22 % / 73 % | +15 |
| Georgia, pine | +45 | 15 % / 89 % | 12 % / 76 % | +13 |
| Pará, Brazil | +43 | 19 % / 98 % | 14 % / 79 % | +19 |
| Sweden, boreal | +40 | 14 % / 71 % | 11 % / 54 % | +17 |
| Sabah, Malaysia* | +38 | 57 % / 52 % | 63 % / 60 % | -8 |
| New Brunswick, Canada* | +34 | 14 % / 46 % | 10 % / 33 % | +12 |
| Chile, plantation* | +32 | 15 % / 80 % | 11 % / 63 % | +18 |
| Mississippi, pine* | +28 | 14 % / 83 % | 12 % / 69 % | +13 |
| Rondônia, Brazil* | +26 | 24 % / 76 % | 21 % / 66 % | +10 |
| Finland, boreal* | +24 | 16 % / 71 % | 15 % / 65 % | +6 |
| Central Kalimantan | +23 | 31 % / 84 % | 28 % / 83 % | 0 |
| Riau, Sumatra | +22 | 7 % / 97 % | 6 % / 84 % | +13 |
| Virginia | +21 | 29 % / 89 % | 27 % / 82 % | +6 |
| *Tiles where the grade did not work* | | | | |
| Alberta, boreal | +11 | 19 % / 90 % | 20 % / 90 % | 0 |
| Petén, Guatemala | +10 | 5 % / 48 % | 5 % / 45 % | +3 |
| Mato Grosso, Brazil* | +6 | 11 % / 49 % | 14 % / 66 % | -16 |
| Paraguayan Chaco* | +5 | 71 % / 7 % | 86 % / 8 % | -1 |
| Congo basin, DR Congo | -1 | 28 % / 10 % | 51 % / 19 % | -9 |
| Liberia* | -1 | 23 % / 92 % | 27 % / 94 % | -3 |
| Madagascar, east* | -1 | 3 % / 2 % | 5 % / 4 % | -1 |
| Cameroon, east* | -4 | 5 % / 1 % | 43 % / 5 % | -4 |
| Mosquitia, Honduras | -9 | 12 % / 49 % | 14 % / 59 % | -10 |
| Chiquitania, Bolivia | -13 | 24 % / 53 % | 31 % / 69 % | -15 |

Tiles marked * are new tiles from sections 4.60 and 4.61. Côte d'Ivoire sent
10 alerts at the full budget and 5 in each of the other two runs, and none
was on 2020 clearing.

What this shows:

- **The prediction held.** At 11 of the 13 tiles where the grade worked, its
  alerts are 6–19 points more real than a cut budget's (Pará 98 % against
  79 %, Chile 80 % against 63 %). At none of the 11 tiles where it did not
  work is it more than 3 points ahead.
- **Where it works, the grade also finds more.** At 12 of those 13 tiles the
  high grade finds more of the year's clearing than the cut budget does with
  the same number of alerts (Pará 19 % against 14 %, Oregon 27 % against
  22 %). So it is better on both counts, not a trade-off.
- **Where it fails, sending fewer alerts is the better cut.** In Mato Grosso
  the cut budget is 66 % real against 49 %, in the Chiquitania 69 % against
  53 % and in the Congo basin 19 % against 10 %. In eastern Cameroon the
  high grade finds only 5 % of the year's clearing, against 43 % for the cut
  budget: there the grade keeps the wrong half.
- **Two tiles break the pattern.** In Central Kalimantan the grade splits
  real from false by 23 points, but the watch's own ranking splits them just
  as well, so the two tie. In Sabah, where the grade split them by 38
  points, the cut budget is 8 points more real and finds more. There the
  watch's top alerts are already mostly clearing, which is why cutting the
  budget alone took Sabah from 33 % to 60 % real.

**What it means.** The decay grade is not just another way of sending fewer
alerts. In the timber, pine and boreal tiles, and in Pará, Rondônia and
Riau, it picks alerts the watch's own ranking would not. An analyst with
time for half the alerts should take the high-grade half there. In
smallholder and fire frontiers, and in Mato Grosso's soy and pasture, where
sections 4.59–4.61 found the grade fails, the same analyst should cut the
budget instead. In the two Borneo oil-palm tiles the grade adds nothing over
a cut budget, so the cut budget is the safer default there. Which one to use
follows the landscape split that sections 4.59–4.61 found, with Borneo as
the exception. The result is
`results/public-coherence/grade-vs-budget.json`, written by
`understory-grade-vs-budget`.

### 4.65 Does real cloud stop the person checking the labels?

In sections 4.44 and 4.45, the person checking the labels could see every
cell. A real checker working from optical (camera) images sees a cell only
when the sky over it was clear. An earlier version of sections 4.46 and 4.47
hid labels under simulated cloud and was removed. Here the cloud is real.
It comes from Sentinel-2 (a free European camera satellite that cannot see
through cloud): its Level-2A scene classification at 60 m, which labels each
pixel as cloud, water, vegetation and so on. We used Google Cloud's public
copy of the Sentinel-2 archive, all 6,108 products over the twelve sites in
2020 [REAL].

A cell counts as clear on a day when the classification calls it
vegetation, bare ground or water. Cloud, cloud shadow, cirrus, snow and
unclassified pixels hide it. A checker needs one look before a clearing and
one after to call it. So a label cell counts as visible when it had a clear
look in January to June and another in July to December. We reran section
4.45's quarter-checker twice under that cloud: once keeping the checked cells
it cannot see, once dropping them.

Before reading any cloud mask we wrote a prediction into the code:

- at least 9 sites would have 90 % or more of their label cells visible, and
  the rest would be among the cloudiest forests;
- keeping hidden cells would cost under 3 points of recall at 0.1 % false
  alarms at 10 or more sites;
- dropping them would raise false alarms where over a tenth of the checked
  cells were hidden.

We added the counts for every quarter and every month after seeing the
first sites:

| Site | Clear looks per label cell in 2020, median (of all looks) | Label cells with a clear look in every quarter | In every month | Recall at 0.1 %: cloud-free check / real cloud, hidden cells kept |
|---|---|---|---|---|
| Sweden, boreal | 40 (131) | 99 % | 2 % | 10 % / 10 % |
| Alberta, boreal | 25 (143) | 77 % | 5 % | 51 % / 50 % |
| Riau, Sumatra | 16 (70) | 97 % | 10 % | 21 % / 21 % |
| Central Kalimantan | 17 (71) | 97 % | 12 % | 33 % / 33 % |
| Pará, Brazil | 33 (72) | 98 % | 19 % | 66 % / 66 % |
| Congo basin, DR Congo | 19 (72) | 98 % | 23 % | 46 % / 46 % |
| Oregon Coast Range | 47 (143) | 99 % | 33 % | 17 % / 17 % |
| Mosquitia, Honduras | 28 (69) | 100 % | 41 % | 14 % / 14 % |
| Georgia, pine | 40 (73) | 100 % | 60 % | 16 % / 16 % |
| Petén, Guatemala | 36 (73) | 100 % | 73 % | 3 % / 3 % |
| Virginia | 31 (71) | 100 % | 85 % | 42 % / 42 % |
| Chiquitania, Bolivia | 35 (70) | 100 % | 90 % | 58 % / 58 % |

Sites run from the fewest label cells with a clear look every month to the
most.

What this shows:

- **Cloud does not stop a yearly check.** At every site at least 99.8 % of
  label cells had a clear look in each half of 2020. This holds even in
  Riau, Central Kalimantan and the Congo basin, where a cell was clear on a
  median 16–19 of about 70 images. At most 0.5 % of the checked cells were
  hidden at any site, and recall moved by at most half a point (Alberta).
  The first two parts of the prediction held at all twelve sites. The third
  could not be tested: no site came near a tenth of its checked cells
  hidden.
- **Cloud does stop a fast check.** A clear look in every month of 2020 came
  for only 10–23 % of label cells in Riau, Central Kalimantan, Pará and the
  Congo basin, and 2–5 % in Sweden and Alberta. Compare 60–90 % in Georgia,
  Petén, Virginia and the Chiquitania. In Alberta 23 % of the label cells
  went a whole quarter without a clear look, nearly always January to March,
  when the classification marks snow or cloud over almost half of the tile.
- **Missing images look like cloud.** A first run used the wrong
  latitude-band letter for two of the four 100 km tiles at Georgia and the
  Chiquitania, where a tile crosses a band edge. Their cells had no images
  at all, so the two sites seemed only 61 % and 79 % visible. Counting every
  look, not only clear ones, showed the gap. The reader now also tries the
  neighbouring band's name, and the table comes from the corrected run.

**What it means.** For the label check that sets a strict false-alarm rate,
cloud is not the limit. With both Sentinel-2 satellites flying in 2020,
nearly every forest cell at these sites, the wettest included, had a clear
look before and after mid-year. So there is no error from cloud-hidden
labels for sections 4.46 and 4.47 to correct. Cloud limits speed instead. A
check that needs an optical image within a month of an alert gets one at
only a tenth to a fifth of cells in the wet tropics. That is the gap a
12-day radar watch fills (radar sees through cloud). Two caveats. "Clear" is
the scene classification's word, and it misses some thin cloud and haze.
And a look in each half of the year does not promise a look after a
clearing made in December, though at every site 97 % or more of the tile
had a clear look in October to December. The result is
`results/public-coherence/cloud-audit.json`, written by
`understory-cloud-audit`. The monthly counts are saved per site under
`data/scratch/s2-cloud/`.

### 4.66 How long does an analyst wait for a clear image after an alert?

Section 4.65 found that a clear Sentinel-2 look every month is rare in the
wet tropics and the boreal (far-northern) forest. An analyst who confirms a
watch alert on an optical image cares about something narrower: how soon
after the alert the sky clears over that cell. Section 4.19's watch raises
an alert when a season's coherence is in, at the end of May, August or
November 2020. For every alert at the twelve sites, we checked whether the
same cell had a clear Sentinel-2 look in the calendar month after its
season, using section 4.65's monthly counts [REAL]. Before the run we wrote
down a prediction: at least a fifth of the alerts on 2020 clearing would
have no clear look in that month at the four wet-tropical sites (Riau,
Central Kalimantan, the Congo basin and Pará), and under a tenth at
Virginia, Georgia, Petén and the Chiquitania.

| Site | Alerts on 2020 clearing | Clear look in the month after the alert: spring alerts (June) | Summer alerts (September) | Fall alerts (December) | All alerts |
|---|---|---|---|---|---|
| Alberta, boreal | 4,343 | 48 % | 100 % | 10 % | 49 % |
| Sweden, boreal | 2,148 | 100 % | 100 % | 2 % | 61 % |
| Riau, Sumatra | 1,540 | 83 % | 85 % | 27 % | 67 % |
| Pará, Brazil | 6,291 | 100 % | 100 % | 53 % | 79 % |
| Central Kalimantan | 3,752 | 96 % | 97 % | 61 % | 84 % |
| Mosquitia, Honduras | 2,439 | 85 % | 99 % | 70 % | 89 % |
| Oregon Coast Range | 3,561 | 92 % | 100 % | 75 % | 89 % |
| Congo basin, DR Congo | 1,096 | 92 % | 95 % | 100 % | 93 % |
| Petén, Guatemala | 2,030 | 99 % | 97 % | 78 % | 95 % |
| Georgia, pine | 1,302 | 100 % | 99 % | 100 % | 100 % |
| Virginia | 3,664 | 100 % | 100 % | 100 % | 100 % |
| Chiquitania, Bolivia | 4,959 | 100 % | 100 % | 100 % | 100 % |

Sites run from the fewest alerts with a clear look in the month after to
the most. Only 26 of the Congo basin's alerts came in the fall.

What this shows:

- **The prediction held for the dry and temperate sites and half the wet
  ones.** Virginia, Georgia, Petén and the Chiquitania had a clear look for
  95–100 % of alerts. In Riau a third of alerts and in Pará a fifth had none
  in the month after, as predicted. But Central Kalimantan (16 %) and the
  Congo basin (7 %) did better than predicted.
- **The wait is a year-end problem, not a tropical one.** For spring and
  summer alerts the sky cleared in the next month over 83–100 % of alerts
  at every site but one. Fall alerts, raised at the end of November, wait on
  December: a clear look came for 2 % of them in Sweden, 10 % in Alberta,
  27 % in Riau and 53 % in Pará. The boreal sites, not the rainforests, wait
  longest overall: about half of Alberta's alerts and two-fifths of
  Sweden's had no clear look in the month after.
- **Alberta also waits in June.** Only 48 % of its spring alerts had a clear
  look in June, against 100 % after summer.
- **False alarms mostly wait as long.** At nine sites, the share of false
  alarms with a clear look in the month after was within 7 points of the
  share for real alerts. In Pará, Sweden and Alberta false alarms got a
  clear look sooner, by 21, 20 and 44 points.

**What it means.** An alert service that confirms alerts on optical images
should expect a backlog in the last weeks of the year, most of all in the
boreal north, not only in the rainforest. Those are the alerts where a
radar-only check, such as section 4.58's later season, matters most. Two
limits. Months are calendar months, so "the month after" means a clear look
within about 30 days of the season's end. And no 2021 cloud masks were
read, so a fall alert's only chance here is December. The result is
`results/public-coherence/optical-wait.json`, written by
`understory-optical-wait`.

### 4.67 Are alerts hidden by cloud worth checking another way?

The watch is this report's alert method: it checks each map cell (a
square about 90 m across) every season and flags it if its radar
coherence looks unusual. An alert counts as real if the
answer key (Hansen: the University of Maryland's yearly forest-loss map,
made from Landsat camera images) shows the cell cleared in 2020. If not,
it is a false alarm. Sentinel-2 is a free European camera satellite. It
cannot see through cloud.

Section 4.66 found that for some alerts, Sentinel-2 gets no clear look
at the cell before the year ends. Most of these are fall alerts in
boreal (far-northern) forest and the wet tropics. Its counts also hinted
that these hidden alerts are real more often than the rest. If so, an
analyst who waits for a clear image before acting would set aside the
watch's best alerts. We split every alert at the twelve sites into two
groups: hidden (no clear Sentinel-2 look at its cell in any month of
2020 after its season ended) and visible. We asked two questions [REAL].
First, is the difference only about the season, since hidden alerts are
mostly fall alerts? Comparing hidden and visible alerts among fall
alerts alone removes the season. Second, can section 4.59's decay-time
grade rank the hidden alerts? That grade needs no image: it scores an
alert by how fast its radar coherence fades as the gap between images
grows (the decay time, τ). Before the run we wrote down a prediction:
(a) among fall alerts, the shares of hidden and visible alerts on 2020
clearing would be within 10 points of each other at every site with at
least 30 of each; (b) on hidden alerts, the decay-time grade's area
under the curve would be within 0.1 of its value over all alerts at
every site with at least 30 hidden alerts of each kind (real and false).
The area under the curve (AUC) scores how well a grade ranks real
clearings above false alarms: a coin toss scores about half, a perfect
grade 1.

| Site | Hidden alerts (share of all alerts) | On 2020 clearing: hidden / visible alerts | Fall alerts only: hidden / visible | Decay-time grade, area under the curve: hidden / all alerts |
|---|---|---|---|---|
| Pará, Brazil | 1,355 (17 %) | 99 % / 73 % | 99 % / 100 % | too few false alarms / 0.93 |
| Alberta, boreal | 1,465 (29 %) | 100 % / 79 % | 100 % / 90 % | too few false alarms / 0.74 |
| Riau, Sumatra | 376 (21 %) | 92 % / 86 % | 92 % / 89 % | 0.91 / 0.83 |
| Central Kalimantan | 620 (12 %) | 85 % / 72 % | 85 % / 90 % | 0.88 / 0.77 |
| Oregon Coast Range | 433 (8 %) | 71 % / 64 % | 71 % / 70 % | 0.95 / 0.85 |
| Sweden, boreal | 1,238 (30 %) | 68 % / 45 % | 68 % / too few | 0.94 / 0.76 |
| Mosquitia, Honduras | 342 (7 %) | 46 % / 54 % | 46 % / 35 % | 0.48 / 0.48 |
| Petén, Guatemala | 226 (5 %) | 34 % / 44 % | 35 % / 20 % | 0.53 / 0.55 |
| Congo basin, DR Congo | 156 (1 %) | 0 % / 10 % | 0 % / 1 % | no clearings / 0.51 |

We left out Virginia (8 hidden alerts), the Chiquitania (5) and Georgia
(none). "Too few" means fewer than 30: Pará had 14 hidden false alarms,
Alberta 2, and Sweden 22 visible fall alerts.

What this shows:

- **Where cloud hides the most alerts, the hidden ones are the most
  often real.** At six of nine sites, hidden alerts were on 2020
  clearing more often than visible ones, by 6 to 26 points: Pará 99 %
  against 73 %, Alberta 100 % against 79 %, Sweden 68 % against 45 %.
  In Mosquitia, Petén and the Congo basin they were real less often.
- **Mostly the season, but not only.** Prediction (a) held at five of
  eight sites: among fall alerts, hidden and visible alerts were within
  5 points in Pará, Oregon, Riau, Central Kalimantan and the Congo
  basin. At many sites fall alerts are simply the watch's most
  reliable: in Pará 100 % of fall alerts were real against 46 % of
  spring ones, and fall was the best season at six of twelve sites. The
  prediction failed in Alberta (100 % against 90 %, just over 10
  points), Mosquitia (46 % against 35 %) and Petén (35 % against
  20 %). At all three, the hidden fall alerts were real more often.
  So in Central America, where fall alerts are weakest, the cloudy
  cells pick out the better ones.
- **The decay-time grade ranks hidden alerts at least as well as the
  rest.** Prediction (b) held at three of six sites (Riau, Mosquitia,
  Petén). At the other three it failed in the good direction: on
  hidden alerts the grade scored 0.95 in Oregon, 0.94 in Sweden and
  0.88 in Central Kalimantan, against 0.85, 0.76 and 0.77 over all
  alerts. Where the grade fails over all alerts (Mosquitia and Petén,
  near a coin toss), it fails on the hidden ones too.

**What it means.** An alert service that holds alerts until a clear
image confirms them would set aside its most reliable alerts in Pará,
Alberta, Riau and Central Kalimantan. These are the same places where
section 4.66 found the longest wait. A better rule: send hidden alerts
as radar-only alerts, labelled as such, and rank them by decay time
where section 4.59's grade works. In Pará and Alberta there is little to
rank, since 99–100 % of hidden alerts were real. In Mosquitia and Petén
neither an image nor the grade helps, and only a third to a half of
hidden alerts are real. Two limits. First, the answer key comes from
Landsat (Hansen et al.), which saw these clearings on some clear look,
before the alert or in 2021, so a hidden alert's label is not itself
hidden. Second, Sentinel-2 looks were counted only after the alert's
season and only up to 31 December 2020. The result is
`results/public-coherence/hidden-alerts.json`, written by
`understory-hidden-alerts`.

### 4.68 Can Sentinel-2's own land-cover label confirm an alert?

Sections 4.66 and 4.67 asked when an analyst gets a clear image after an
alert. But a clear image is not yet a verdict: someone has to look at
it. Every Sentinel-2 Level-2A product (a processed image file) comes
with a rough verdict for free: the scene classification (SCL), a label
for each pixel that the European Space Agency's Sen2Cor software writes
at 20 m. We read its 60 m copy. Class 5, "not vegetated", means bare
soil, rock or built ground. Class 4 means vegetation. If cleared forest
shows as class 5 in the clear looks after an alert, this label could
confirm alerts with no analyst. For every alert of section 4.19's watch
at the twelve sites, we counted the class 5 and class 4 looks in the
months of 2020 after the alert's season ended, using 6,108 Sentinel-2
products [REAL]. Before the run we wrote down a prediction: (a) at every
site, alerts on clearing would be classed not vegetated after the alert
more often than false alarms; (b) at the four wet-tropical sites, at
least a third of alerts on clearing would never be classed not
vegetated, since cleared ground there greens over fast or stays covered
by cut branches (slash); (c) under 5 % of stable forest cells (forest
the answer key says was not cut) with no alert would be classed not
vegetated in any clear look of 2020.

| Site | Stable forest with no alert ever classed not vegetated in 2020 | Not vegetated in at least half the looks after the alert: alerts on clearing / false alarms | Area under the curve, share of not-vegetated looks | Radar decay-time grade (section 4.59), for comparison |
|---|---|---|---|---|
| Chiquitania, Bolivia | 97 % | 87 % / 29 % | 0.92 | 0.42 |
| Pará, Brazil | 50 % | 72 % / 4 % | 0.90 | 0.93 |
| Central Kalimantan | 56 % | 90 % / 14 % | 0.89 | 0.77 |
| Oregon Coast Range | 67 % | 72 % / 9 % | 0.89 | 0.85 |
| Virginia | 96 % | 78 % / 14 % | 0.86 | 0.70 |
| Sweden, boreal | 94 % | 66 % / 5 % | 0.86 | 0.76 |
| Georgia, pine | 62 % | 66 % / 7 % | 0.86 | 0.84 |
| Alberta, boreal | 97 % | 72 % / 22 % | 0.82 | 0.74 |
| Riau, Sumatra | 48 % | 33 % / 4 % | 0.80 | 0.83 |
| Congo basin, DR Congo | 47 % | 1 % / 1 % | 0.66 | 0.51 |
| Mosquitia, Honduras | 57 % | 6 % / 3 % | 0.62 | 0.48 |
| Petén, Guatemala | 81 % | 6 % / 7 % | 0.62 | 0.55 |

Only alerts with at least one clear look after their season count. At
every site that was at least 193 alerts of each kind. Here the area
under the curve is the chance that an alert on clearing has a larger
share of not-vegetated looks than a false alarm.

What this shows:

- **One look means nothing.** Prediction (c) failed at all twelve
  sites: 47–97 % of stable forest cells with no alert were classed not
  vegetated at least once in 2020. Over a year of looks, cloud shadow,
  haze, melting snow and leafless seasons put a stray class 5 almost
  everywhere. Only 0.00–2.6 % of those cells were classed not vegetated
  in at least half their looks.
- **A majority of looks confirms well at nine sites.** Prediction (a)
  held at all twelve, but the useful rule is the stricter one: not
  vegetated in at least half the looks after the alert. In Pará,
  Kalimantan, Oregon, Virginia, Sweden and Georgia this rule was met by
  66–90 % of alerts on clearing and 4–14 % of false alarms, with an area
  under the curve of 0.86–0.90. In Riau the rule is strict but rarely
  met (33 % against 4 %). The Chiquitania and Alberta let through more
  false alarms (29 % and 22 %).
- **In the wet tropics cleared ground does not stay bare, but most of
  it does show bare.** Prediction (b) held only in the Congo basin,
  where 46 % of alerts on clearing were never classed not vegetated.
  In Pará, Riau and Kalimantan only 5–19 % never were.
- **It fails where the radar fails, with one exception.** The Congo
  basin, Mosquitia and Petén score 0.62–0.66, close to the radar
  grade's coin toss there. Small farm clearings that regrow fast read as
  vegetation at 60 m. The exception is the Chiquitania, where the radar
  grade fails (0.42) and the scene class scores 0.92. Dry forest cleared
  for pasture stays bare, so there the camera label is the better
  grader.

**What it means.** A monitor can confirm many visible alerts without an
analyst. The rule: mark an alert confirmed when Sentinel-2 classes its
cell not vegetated in at least half the clear looks since the alert, and
never on a single look. The radar's decay grade and the scene class
score about the same in most forests. So the scene class adds most
where the radar grade fails (the Chiquitania) and nothing where both
fail (the Congo basin, Mosquitia, Petén). It does not help the hidden
alerts of section 4.67, which still rely on the radar grade. Two limits.
First, the Hansen labels come from Landsat and also pick up loss of
green cover, so when they agree with a camera-based class, that is not
fully independent evidence. Second, the label is 60 m, resampled by
nearest neighbour (each cell takes the value of the closest pixel) to
cells of about 90 m. The result is
`results/public-coherence/scene-check.json`, written by
`understory-scene-check`; the monthly counts are cached per site under
`data/scratch/s2-scene/`.

### 4.69 Does the radar grade plus the scene class beat either alone?

We now have two ways to grade the watch's alerts without labels, both
measured at the same sites: the radar's decay time τ in the alert's
season (section 4.59), and the share of Sentinel-2's clear looks after
the alert that are classed not vegetated (section 4.68). They fail in
different places. We scored both, and a combined grade, on the same
alerts: those with a τ value and at least one clear look after their
season [REAL]. The combined grade works like this: within each site,
rank every alert from 0 to 1 on each grader, then average its two
ranks. It needs no labels and no fitted weights. Before the run we wrote
down a prediction: (a) at every site the combined grade would score no
more than 0.02 below the better single grader; (b) it would beat the
better single grader by at least 0.02 wherever both score 0.75 or more.

| Site | Radar decay time | Scene not-vegetated share | Combined | Combined minus the better one |
|---|---|---|---|---|
| Georgia, pine | 0.84 | 0.86 | 0.92 | +0.07 |
| Riau, Sumatra | 0.81 | 0.80 | 0.87 | +0.06 |
| Pará, Brazil | 0.91 | 0.90 | 0.95 | +0.03 |
| Oregon Coast Range | 0.84 | 0.89 | 0.92 | +0.03 |
| Sweden, boreal | 0.69 | 0.86 | 0.88 | +0.02 |
| Alberta, boreal | 0.66 | 0.82 | 0.83 | +0.01 |
| Central Kalimantan | 0.75 | 0.89 | 0.90 | +0.01 |
| Petén, Guatemala | 0.54 | 0.62 | 0.60 | −0.02 |
| Virginia | 0.70 | 0.86 | 0.83 | −0.02 |
| Congo basin, DR Congo | 0.51 | 0.66 | 0.63 | −0.03 |
| Mosquitia, Honduras | 0.48 | 0.62 | 0.58 | −0.05 |
| Chiquitania, Bolivia | 0.42 | 0.92 | 0.77 | −0.15 |

Each column is the area under the curve for telling alerts on 2020
clearing apart from false alarms. The radar column differs a little
from section 4.59's table because only alerts with a clear look after
their season count here.

What this shows:

- **Two good graders make a better one.** Prediction (b) held at all
  four sites where both score 0.75 or more: the combined grade gained
  0.03–0.07 in Pará, Oregon, Riau and Georgia, reaching 0.87–0.95.
  The two graders measure different things (how fast the radar images
  stop matching, and whether the ground looks bare), so their errors
  partly cancel.
- **A weak grader drags a strong one down.** Prediction (a) held at
  eight of twelve sites. It failed in Virginia (−0.023, just past the
  0.02 allowed), the Congo basin, Mosquitia and, worst of all, the
  Chiquitania, where averaging in a radar grade that points the wrong
  way cost 0.15. In Sweden, Alberta and Kalimantan, where the radar
  grade is middling (0.66–0.75), the combination still did no worse
  than the scene class.
- **The scene class is the safer single grader.** It scored at least
  as well as the radar grade at ten of twelve sites (not Pará and
  Riau, where the two are within 0.02).

**What it means.** For an alert with a clear look after it, grade by
the scene class, and add the radar grade where a few hand-checked
alerts show it working; section 4.70 finds that 25 to 100 checked
alerts are enough. For an alert with no clear look (section 4.67), the
radar grade is all there is. The result is
`results/public-coherence/combined-grade.json`, written by
`understory-combined-grade`.

### 4.70 How many hand-checked alerts does it take to decide whether to add the radar grade?

Section 4.69 left a monitor at a new site with a choice it cannot make
from the data alone: rank visible alerts by the scene class, or by the
average of the scene class and the radar grade. The wrong pick costs up
to 0.15 in area under the curve (the Chiquitania). The cheapest way to
choose is to check a handful of alerts by hand, on the images the
monitor already has, and keep the grade that sorts them better. We
tested this by resampling the real alerts [REAL]. At each site we drew
500 random sets of 25, 50, 100 or 200 labelled alerts from those
section 4.69 scored. For each set we kept the combined grade only if it
sorted that set better, then compared the pick with the grade that is
better over all the site's alerts. Only the choice of which alerts to
check is random; the alerts and their labels are real. Before the run
we wrote down a prediction: (a) with 100 checked alerts, the better
grade would be kept in at least 90 % of draws at every site where the
two grades differ by 0.03 or more; (b) with 100 checked alerts, the
mean loss would be under 0.01 at every site.

| Site | Better grade (gap) | Kept the better grade: 25 / 100 / 200 checked | Mean loss with 25 / 100 checked |
|---|---|---|---|
| Chiquitania, Bolivia | scene class (0.15) | 98 % / 100 % / 100 % | 0.003 / 0.000 |
| Riau, Sumatra | combined (0.08) | 80 % / 97 % / 99 % | 0.015 / 0.003 |
| Georgia, pine | combined (0.07) | 81 % / 98 % / 100 % | 0.013 / 0.002 |
| Mosquitia, Honduras | scene class (0.05) | 72 % / 88 % / 94 % | 0.013 / 0.006 |
| Pará, Brazil | combined (0.04) | 79 % / 97 % / 99 % | 0.009 / 0.001 |
| Oregon Coast Range | combined (0.03) | 66 % / 89 % / 96 % | 0.011 / 0.004 |
| Congo basin, DR Congo | scene class (0.03) | 62 % / 72 % / 75 % | 0.012 / 0.009 |
| Virginia | scene class (0.02) | 64 % / 74 % / 85 % | 0.008 / 0.006 |
| Petén, Guatemala | scene class (0.02) | 62 % / 69 % / 78 % | 0.007 / 0.006 |
| Sweden, boreal | combined (0.02) | 58 % / 68 % / 78 % | 0.007 / 0.005 |
| Alberta, boreal | combined (0.01) | 51 % / 55 % / 61 % | 0.004 / 0.004 |
| Central Kalimantan | combined (0.01) | 50 % / 57 % / 63 % | 0.003 / 0.003 |

The gap is the difference in area under the curve between the two
grades over all of a site's scored alerts. The mean loss is that gap
times the share of draws that kept the worse grade.

What this shows:

- **The costliest mistake is the easiest to avoid.** In the
  Chiquitania, where combining would cost 0.15, 25 checked alerts kept
  the scene class in 98 % of draws.
- **Twenty-five checks limit the damage.** With 25 checked alerts the
  mean loss was at most 0.015 at any site, against up to 0.15 for
  always combining and up to 0.08 (Riau) for never combining. With
  100 it was at most 0.009.
- **Hard choices are cheap ones.** In Alberta and Kalimantan the pick
  is close to a coin flip even with 200 checks, but the two grades
  differ by under 0.01 there, so it hardly matters.
- **The prediction held for the loss and partly for the pick.** Part
  (b) held at all twelve sites; the Congo basin's loss, 0.009, came
  closest to the line. Part (a) held at four of seven sites (the
  Chiquitania, Riau, Georgia and Pará). It failed in Oregon (89 %),
  Mosquitia (88 %) and the Congo basin (72 %). The Congo basin is the
  hard case: only 10 % of its alerts are on clearing, so 100 checked
  alerts hold about ten clearings.

**What it means.** Before trusting the combined grade at a new site,
check about 25 of its alerts on the clear images it already has, and
keep whichever grade sorts them better. Where clearing is rare, as in
the Congo basin, even 200 checks picked right only 75 % of the time,
but the mean loss there stayed under 0.01. The result is
`results/public-coherence/grade-choice.json`, written by
`understory-grade-choice`.

### 4.71 Do hidden alerts get a clear look the next spring, and does it confirm them?

Section 4.67 found that the alerts with no clear Sentinel-2 look before
the end of 2020 are often the likeliest clearings. Section 4.68 found
that an alert is well confirmed when most of its clear looks afterwards
are classed not vegetated (the majority rule). A hidden alert has no
such look in 2020 by definition, so it has to wait. We read the same
public archive for January to June 2021, 3,065 Sentinel-2 products at
the twelve sites [REAL]. We asked how soon each hidden alert's cell gets
a clear land look (class 4, vegetation, or 5, not vegetated; snow,
water, cloud and shadow do not count), and whether the majority rule
still works on those later looks. For comparison, we also judged the
alerts that did have a clear 2020 look on their 2021 looks. Before the
run we wrote down a prediction: (a) because of snow, Alberta and Sweden
would give fewer than half of the hidden alerts a land look in January
to March, and every other site with at least 30 hidden alerts would
give at least half; (b) on the hidden alerts' 2021 looks, the majority
rule would mark at least 20 points more alerts on clearing than false
alarms at every site with 30 of each; (c) for the visible alerts on
clearing, the majority share in early 2021 would be at least 10 points
below the 2020 share in Pará, Riau and Central Kalimantan, where cleared
ground greens over fast, and within 10 points of it elsewhere.

| Site | Hidden alerts | With a land look by end of March 2021 | Hidden alerts, not vegetated in at least half the 2021 looks: on clearing / false alarms | Area under the curve | Visible alerts on clearing, same rule: after the alert in 2020 → January to June 2021 | Visible false alarms, same rule |
|---|---|---|---|---|---|---|
| Oregon Coast Range | 509 | 96 % | 75 % / 0 % | 0.95 | 72 % → 77 % | 9 % → 4 % |
| Sweden, boreal | 1,593 | 76 % | 83 % / 14 % | 0.91 | 66 % → 82 % | 5 % → 18 % |
| Central Kalimantan | 893 | 92 % | 90 % / 48 % | 0.70 | 90 % → 74 % | 14 % → 10 % |
| Alberta, boreal | 1,576 | 20 % | 94 % / (2 alerts) | — | 72 % → 85 % | 22 % → 19 % |
| Pará, Brazil | 1,367 | 98 % | 0.07 % / (12 alerts) | — | 72 % → 2 % | 4 % → 0 % |
| Riau, Sumatra | 471 | 97 % | 3 % / (29 alerts) | — | 33 % → 7 % | 4 % → 1 % |
| Petén, Guatemala | 313 | 81 % | 42 % / 25 % | 0.59 | 6 % → 5 % | 7 % → 6 % |
| Mosquitia, Honduras | 456 | 99 % | 3 % / 8 % | 0.46 | 6 % → 0 % | 3 % → 2 % |
| Congo basin, DR Congo | 159 | 100 % | (no alerts on clearing) / 0 % | — | 1 % → 0 % | 1 % → 0 % |
| Virginia | 16 | 100 % | — | — | 78 % → 93 % | 14 % → 40 % |
| Chiquitania, Bolivia | 5 | 100 % | — | — | 87 % → 19 % | 29 % → 1 % |
| Georgia, pine | 0 | — | — | — | 66 % → 76 % | 7 % → 4 % |

Shares count only alerts with at least one land look in the window. An
area under the curve needs 30 alerts of each kind with one.

What this shows:

- **Hidden alerts do not stay hidden.** At seven of the nine sites with
  at least 30 hidden alerts, 81–100 % had a land look by the end of
  March 2021, and at all nine 97–100 % had one by the end of June.
  Alberta waits on snow (20 % by March), as predicted; Sweden does not
  (76 %). So prediction (a) held at eight of nine sites.
- **In the north the late look confirms them.** In Oregon, Sweden and
  Alberta, 75–94 % of hidden alerts on clearing were not vegetated in
  most of their 2021 looks, against 0–14 % of false alarms, with an
  area under the curve of 0.91–0.95. That is as good as or better than
  the 2020 check on visible alerts there. In Central Kalimantan the gap
  is smaller (90 % against 48 %). Prediction (b) held at three of the
  five sites with enough of each kind. It failed in Mosquitia and Petén,
  where the scene class does not work in 2020 either (section 4.68).
- **In tropics with a wet and a dry season, the wet season makes
  clearings look green.** In Pará, 1,341 hidden alerts on 2020 clearing
  had a land look in early 2021, and one of them was mostly classed not
  vegetated. The same rule that confirmed 72 % of Pará's visible
  clearings after the alert confirmed 2 % of them in January to June
  2021, and the Chiquitania fell from 87 % to 19 %. The month-by-month
  shares in the result file show why: on Pará's 2020 clearings, 51–79 %
  of land looks were not vegetated from August to November 2020, and
  1–20 % from January to June 2021. Cleared ground that has turned to
  pasture or regrowth most likely reads as vegetation once the rains
  come. Prediction (c) held in Pará, Riau and Kalimantan, as predicted,
  but missed the Chiquitania, which has the same dry season.
- **Winter makes untouched forest look bare.** Prediction (c) also
  failed the other way: in Virginia, Alberta, Sweden and Georgia, more
  visible clearings read not vegetated in early 2021 than in 2020, and
  in winter so did untouched forest. In January to March 2021, 71–78 %
  of land looks on Virginia's stable forest were classed not vegetated,
  48–81 % in Alberta and 95 % in Sweden's January. In May and June
  every site was at about 7 % or below. Virginia's false alarms rose
  from 14 % to 40 % under the rule applied to all January to June looks
  together. Prediction (c) held at seven of twelve sites.

**What it means.** An alert that cloud hid is not lost: in most forests
the next few months give it a clear look. Whether that look can confirm
it depends more on the season than on the alert. In temperate and
boreal forest, a look in late spring confirms hidden alerts about as
well as a look the same autumn. In tropics with a dry season, the
confirming look has to come from the next dry season; a wet-season look
will call nearly every clearing forest. The monthly shares suggest
reading only May and June in the north, where untouched forest stays at
about 7 % or below; we have not rerun the rule on those months alone [PREDICTION,
untested]. The same caution about Landsat-based labels as in section
4.68 applies. The result is `results/public-coherence/next-year-look.json`,
written by `understory-next-year-look`; the January to June 2021 counts
are cached per site under `data/scratch/s2-scene-2021/`.

### 4.72 Can a monitor pick which months to trust without labels, and how long does the check stay open?

Some background first. Sentinel-2 is a free European camera satellite; it
cannot see through cloud. For each clear image of a spot (a "look"), its
own processing gives the spot a scene class, such as vegetation or not
vegetated. Earlier sections used the scene class to confirm radar alerts:
a real clearing should read not vegetated. "The watch" is the radar method
that checks every season and flags a cell if any season looks unusual.
"Labels" means an answer key that says which cells were really cleared.

Section 4.71 showed that the scene class confirms alerts only in some
months. In northern winters, untouched forest reads bare. In the wet
season of the seasonal tropics (tropical places with a clear dry and wet
season), cleared ground reads green. A monitor needs to know which months
to trust at its own site, without labels. We tried the simplest rule we
could fix in advance. Using only 2020's looks and the watch's own alerts,
keep a calendar month when both of these hold, each based on at least 200
looks:

- at most 5 % of land looks on forest the watch never alerted on read not
  vegetated (``noise``), and
- the share on alerted cells is at least 20 points higher (``contrast``).

We then read all of 2021: the 3,065 products of section 4.71 and 3,065
more from July to December [REAL]. For every 2020 alert we applied the
majority rule of section 4.68 (confirm the alert if the cell reads not
vegetated in at least half its looks). We did this once on all of 2021's
looks and once on the kept months only, and scored both against the
labels. Before the run we wrote down a prediction, based on section 4.71's
monthly shares:

(a) In Pará and the Chiquitania, all kept months would fall in June to
November. The kept-month rule would confirm at least 30 points more
visible alerts on clearing than the all-month rule, with false alarms
within 5 points.
(b) In Virginia, Alberta and Sweden, no month from December to March would
be kept, and false alarms would fall.
(c) Wherever there were 30 alerts of each kind (on clearing and false
alarms), the AUC on kept months would be no more than 0.02 below the AUC
on all months. AUC (area under the curve) is a 0-to-1 score of how well a
method ranks real clearings above the rest; higher is better.

| Site | Months kept, picked from 2020 with no labels | Visible alerts that read not vegetated in at least half the 2021 looks, clearing / false alarms: all months → kept months | AUC: 2020 looks after the alert · all of 2021 · kept months of 2021 |
|---|---|---|---|
| Oregon Coast Range | April to September | 70 % / 4 % → 67 % / 4 % | 0.89 · 0.94 · 0.93 |
| Alberta, boreal | June to September | 66 % / 4 % → 50 % / 2 % | 0.82 · 0.94 · 0.89 |
| Sweden, boreal | March to September | 55 % / 2 % → 45 % / 1 % | 0.86 · 0.89 · 0.90 |
| Georgia, pine | March to November | 61 % / 3 % → 52 % / 3 % | 0.86 · 0.89 · 0.92 |
| Virginia | June, July, August, October | 49 % / 3 % → 17 % / 1 % | 0.86 · 0.88 · 0.75 |
| Central Kalimantan | March to May, December | 72 % / 12 % → 73 % / 11 % | 0.89 · 0.85 · 0.85 |
| Chiquitania, Bolivia | November, December | 49 % / 6 % → 59 % / 4 % | 0.92 · 0.73 · 0.82 |
| Pará, Brazil | August to October | 3 % / 1 % → 25 % / 6 % | 0.90 · 0.77 · 0.75 |
| Riau, Sumatra | April, May, August, October to December | 6 % / 2 % → 6 % / 2 % | 0.80 · 0.77 · 0.69 |
| Congo basin, DR Congo | none qualified, so all | 0 % / 0 % | 0.66 · 0.64 · 0.64 |
| Petén, Guatemala | June | 1 % / 1 % → 11 % / 10 % | 0.62 · 0.58 · 0.53 |
| Mosquitia, Honduras | April, June, July | 0.4 % / 3 % → 2 % / 7 % | 0.62 · 0.46 · 0.46 |

The first AUC is section 4.71's, from the 2020 looks after each visible
alert. On the hidden alerts (section 4.71), where there were 30 of each
kind, the kept months scored 0.96 against 0.96 in Oregon, 0.91 against
0.89 in Sweden, 0.71 against 0.66 in Central Kalimantan, 0.53 against
0.66 in Petén and 0.40 against 0.37 in Mosquitia.

What this shows:

- **In the north the check stays open for a year.** Using every clear
  look of 2021, the rule scored 0.88–0.94 in Oregon, Alberta, Sweden,
  Georgia and Virginia. That is as good as or better than the 2020 looks
  after the alert (0.82–0.89). A clearing there still reads bare a year
  later, and a full year of looks outvotes the winter ones.
- **In the seasonal tropics it closes within a year.** Pará fell from
  0.90 to 0.77 and the Chiquitania from 0.92 to 0.73. Even in the 2021
  dry season, only 25 % of Pará's visible 2020 clearings read bare in
  most looks, against 72 % in the 2020 looks after the alert. Of its
  1,341 hidden alerts on clearing, 4 % did.
- **Picking months without labels mostly trades one error for
  another.** The rule dropped the months it was meant to drop: winter in
  Virginia and Alberta, the wet season in Pará, and the Chiquitania's
  leaf-off August to October, when 19–79 % of the looks on forest the
  watch never alerted on read bare. False alarms fell in the north
  (Virginia 3.3 % to 0.8 %), but confirmed clearings fell faster (49 % to
  17 %). AUC dropped by more than 0.02 in Virginia (0.13), Riau (0.08),
  Alberta (0.05) and Petén (0.05). It rose in the Chiquitania (0.09),
  Georgia (0.04) and on Kalimantan's hidden alerts (0.06).
- **Prediction.** (a) failed at both sites: the Chiquitania kept
  December, and Pará gained 22 points, not 30, with false alarms up 5.3.
  (b) held in Virginia and Alberta and failed in Sweden, which kept
  March; false alarms fell at all three. (c) held in 12 of 17 cases
  (site and alert kind).

**What it means.** In temperate and boreal (cold northern) forest,
confirm an alert using every clear look of the next year, and do not
filter months; there is no hurry. In the seasonal tropics, confirm within
the same dry season as the clearing, because by the next dry season most
cleared ground reads green. An alert hidden through that dry season, as
most of Pará's hidden alerts were, can be checked only by the radar
(section 4.67). A month filter picked without labels helped most where
untouched forest itself goes bare in a dry season, as in the Chiquitania.
Elsewhere it gained at most 0.06 and lost up to 0.13. The result is
`results/public-coherence/season-window.json`, written by
`understory-season-window`; the July to December 2021 counts are cached
per site under `data/scratch/s2-scene-2021-late/`.

### 4.73 Can Sentinel-2's scene class replace a loss map when scoring the watch?

Every score in this paper uses Hansen's loss map (the University of
Maryland's yearly map of where trees were lost) as the answer key. That
map comes out once a year, months after the year ends. So a group
starting a watch in a new place, or wanting this year's score before the
next release, has only the free camera images. Sections 4.68–4.72 showed
that the scene class can confirm alerts. Here we asked whether it can
also be the answer key: does a watch scored only on Sentinel-2's scene
class get the same precision and recall it gets against Hansen?
Precision is the share of alerts that are real clearings. Recall is the
share of real clearings the watch flags.

We used only 2020's looks, in the months each site's rule from section
4.72 picked without labels. We called a forest cell an optical clearing
when most of its January to June looks read vegetation and at least half
of at least two July to December looks read not vegetated (section 4.68's
majority rule). We called it optically stable when most looks in both
halves read vegetation [REAL]. We then scored the 1 % watch of section
4.19 on these labels and, as everywhere else, on Hansen's. Before the run
we wrote down a prediction:

(a) Wherever at least 30 alerts carry an optical label of each kind, the
optical precision would be within 10 points of the Hansen precision.
(b) At the Congo basin, the Mosquitia and Petén, fewer than 30 alerts
would carry an optical clearing label.
(c) Wherever both could be computed, the optical recall would be above
the Hansen recall, because the clearings the scene class sees are the
plain ones.

| Site | Precision, scene labels / Hansen | Recall, scene labels / Hansen | Hansen 2020 clearing that the scene class reads as standing forest |
|---|---|---|---|
| Oregon Coast Range | 17 % / 65 % | 48 % / 38 % | 62 % |
| Alberta, boreal | 2 % / 85 % | 47 % / 37 % | 19 % |
| Sweden, boreal | 7 % / 52 % | 46 % / 20 % | 74 % |
| Georgia, pine | 33 % / 68 % | 32 % / 22 % | 59 % |
| Virginia | 19 % / 78 % | 80 % / 49 % | 54 % |
| Central Kalimantan | 25 % / 73 % | 8 % / 48 % | 30 % |
| Chiquitania, Bolivia | 45 % / 60 % | 48 % / 52 % | 32 % |
| Pará, Brazil | 51 % / 78 % | 37 % / 28 % | 49 % |
| Riau, Sumatra | 47 % / 87 % | 28 % / 12 % | 62 % |
| Congo basin, DR Congo | too few (9 alerts) / 10 % | 1 % / 57 % | 99.6 % |
| Petén, Guatemala | 3 % / 43 % | 11 % / 9 % | 97 % |
| Mosquitia, Honduras | 5 % / 53 % | 54 % / 25 % | 88 % |

What this shows:

- **When the scene class sees a clearing, it is nearly always one.** In
  Pará, Oregon, Virginia, Sweden and Georgia, 89–96 % of the cells it
  labels optical clearing are Hansen 2020 clearing, and 72–73 % in the
  Chiquitania and Alberta. A bare look in the second half of the year,
  after green looks in the first half, is a reliable sign.
- **When it sees no clearing, that does not prove the forest is
  standing.** Of Hansen's 2020 clearing, 19–74 % reads optically stable
  at the other nine sites, and 88–99.6 % in the Mosquitia, Petén and the
  Congo basin. Thinning, partial cuts, fires that leave green plants
  below, and regrowth within the year keep a cell green in most looks.
  So 9–55 % of the alerts that land on "optically stable" forest are
  Hansen clearing (Riau 55 %, Virginia 45 %, Pará 43 %, Alberta 41 %),
  and the scene labels count every one of them as a false alarm. That is
  why precision falls.
- **A clearing made before the first clear look gets no label at all.**
  In Alberta, the only month picked in the first half of the year is
  June. Only 79 cells carry an optical clearing label, against 11,766
  Hansen clearing cells, and 81 % of Hansen's clearing carries no optical
  label at all. A cell cleared before June already reads bare in its
  first look in the kept months, so it is never "green before". We did
  not check how much of the 81 % that explains.
- **In three wet tropical forests the scene labels disagree with Hansen
  both ways.** In Central Kalimantan, the Congo basin and Petén, 64–97 %
  of the optical clearing cells are forest Hansen calls stable. Section
  4.74 checks which map is wrong there.
- **Prediction.** (a) failed at every site where it could be tested:
  optical precision was 15–82 points below Hansen's. (b) held only in the
  Congo basin (9 alerts); the Mosquitia had 232 and Petén 144. (c) held
  at 9 of 12 sites and failed in Central Kalimantan, the Congo basin and
  the Chiquitania.

**What it means.** The scene class can confirm an alert, but it cannot
replace a loss map for scoring a watch. Scored on scene labels alone, a
watch's recall comes out about right or higher, because the clearings it
sees are the plain ones. But its precision comes out far too low,
because much real clearing looks like standing forest from above in most
looks. A precision measured this way is a lower bound (the true value is
at least this high), not an estimate. To score a new region before the
next loss map, check a sample of alerts by eye on this year's images
(sections 4.44 and 4.65) rather than trusting the scene class to say
which alerts were false. The result is
`results/public-coherence/optical-labels.json`, written by
`understory-optical-labels` from the 2020 scene cache under
`data/scratch/s2-scene/`.

### 4.74 When the scene class sees a clearing Hansen never records, which is right?

Section 4.73 found that in Central Kalimantan, the Congo basin and Petén,
most cells Sentinel-2's scene class labels as 2020 clearing are forest
where Hansen records no loss at all from 2001 to 2023. We asked two other
public sources which map to believe. At every site we split the forest
into three groups: cells both maps call cleared in 2020 ("agreed
clearing"), cells only the scene class calls cleared ("disputed"), and
cells both call standing ("agreed stable"). In each group we measured how
often the 1 % watch of section 4.19 alerts, what share of the group's
2021 land looks Sentinel-2 classes not vegetated, and what share ESA
WorldCover 2020 (a European land-cover map for 2020) maps as tree cover
[REAL]. If the radar alerts on disputed cells about as often as on agreed
clearing, and they still read bare a year later, the scene class saw real
change. If both look like standing forest, it did not. Before the run we
wrote down a prediction:

(a) At Central Kalimantan, the Congo basin and Petén, the watch would
alert on disputed cells at no more than twice its rate on agreed stable
forest.
(b) At those three sites, the disputed cells' 2021 not-vegetated share
would be nearer to agreed stable forest's than to agreed clearing's.
(c) At every other site with at least 30 disputed cells, the watch would
alert on them at more than five times its rate on agreed stable forest.

| Site | Disputed cells | Watch alert rate: agreed clearing / disputed / agreed stable | 2021 looks not vegetated: agreed clearing / disputed / agreed stable | Disputed cells WorldCover 2020 maps as tree cover |
|---|---|---|---|---|
| Central Kalimantan | 4,702 | 66 % / 0.36 % / 0.18 % | 82 % / 6 % / 5 % | 99 % |
| Congo basin, DR Congo | 990 | too few (3 cells) / 0.81 % / 0.85 % | too few / 2 % / 2 % | 100 % |
| Riau, Sumatra | 387 | 35 % / 0.52 % / 0.15 % | 12 % / 3 % / 3 % | 100 % |
| Petén, Guatemala | 854 | 33 % / 3.9 % / 0.47 % | 11 % / 5 % / 4 % | 91 % |
| Pará, Brazil | 191 | 38 % / 32 % / 0.23 % | 11 % / 31 % / 3 % | 58 % |
| Oregon Coast Range | 96 | 50 % / 41 % / 0.36 % | 82 % / 60 % / 5 % | 46 % |
| Chiquitania, Bolivia | 514 | 61 % / 24 % / 0.40 % | 52 % / 33 % / 17 % | 34 % |
| Mosquitia, Honduras | 83 | 57 % / 51 % / 0.43 % | 9 % / 33 % / 3 % | 29 % |
| Georgia, pine | 61 | 34 % / 8.2 % / 0.39 % | 67 % / 53 % / 4 % | 95 % |

Virginia, Alberta and Sweden have fewer than 30 disputed cells (17, 9 and
25) and are left out.

What this shows:

- **In Central Kalimantan, the Congo basin and Riau the scene class is
  wrong.** The radar alerts on its disputed clearings at 1 to 3.4 times
  its rate on standing forest. On clearings both maps agree on, the rate
  is 230–360 times in Central Kalimantan and Riau. Only 2–6 % of the
  disputed cells' 2021 looks read bare, as on standing forest, and
  WorldCover maps 99–100 % of them as tree cover. These are bare readings
  that do not last, on forest nothing else says changed. In Central
  Kalimantan they are 4,702 cells, eight times the 560 cells of agreed
  clearing. That is why section 4.73's scene labels did so badly there.
- **Elsewhere it mostly sees real change that Hansen does not count as
  loss.** In Pará, Oregon, the Chiquitania and the Mosquitia, the radar
  alerts on disputed cells at 24–51 %. That is close to its 38–61 % on
  agreed clearing and 61–138 times its rate on standing forest, and
  31–60 % of their 2021 looks read bare. But WorldCover maps only 29–58 %
  of them as tree cover in 2020. So many may be land that was already
  open, farmed or regrowing, rather than forest that was cut. These
  groups are small: 83 to 514 cells.
- **Petén sits in between.** The radar alerts on its disputed cells at
  eight times its standing-forest rate, but they read green a year later,
  as Petén's agreed clearing mostly does too (11 % bare). Section 4.20's
  fires are one possible cause; we have no fire map to check.
- **Prediction.** (a) held in Central Kalimantan (1.98 times) and the
  Congo basin (0.96 times) and failed in Petén (8.2 times). (b) held in
  Central Kalimantan and Petén; the Congo basin has only 3 cells of
  agreed clearing, so it could not be tested. (c) held at 5 of 6 sites
  (21–138 times) and failed in Riau (3.4 times).

**What it means.** A clearing seen only by the scene class is worth
counting only when a second source backs it: the radar alerts on the
cell, or a later clear look still reads bare. When neither does, treat it
as a false reading of the image, not a clearing Hansen missed. This
sharpens section 4.73's advice: the scene class can confirm alerts the
radar raised, but should not be used to find or score clearings the radar
does not see. The alert counts behind the small rates are small (2 to 125
alerts on disputed cells at the nine sites), so the ratios at Riau, the
Congo basin and Central Kalimantan are rough. The result is
`results/public-coherence/disputed-clearing.json`, written by
`understory-disputed-clearing`.

### 4.75 Does section 4.73's result depend on how the scene labels were made?

Two choices went into section 4.73's scene labels. One was which months
to read (those where at most 5 % of land looks on forest the watch never
alerted on read not vegetated). The other was how many bare looks make a
clearing (at least half of the second half's). Either could have made
the scene labels look worse than they are. We reran the scoring on the
same real data with the month threshold (cut-off) at 2 %, 5 % and 10 %,
and with every month kept. Each was run under the majority rule and under
a strict rule that needs every second-half look to read bare: eight
settings in all [REAL]. Before the run we wrote down a prediction: under
every setting, at every site where at least 30 alerts carry a scene label
of each kind, the scene-label precision would be more than 10 points
below the Hansen precision.

| Month threshold | Rule | Sites that can be scored | Gap between Hansen and scene-label precision, points: lowest · median · highest |
|---|---|---|---|
| 2 % | majority | 5 | 8.3 · 48.0 · 58.3 |
| 2 % | strict | 3 | 50.5 · 56.9 · 73.6 |
| 5 % (section 4.73) | majority | 11 | 14.9 · 44.7 · 82.3 |
| 5 % | strict | 7 | 46.8 · 55.6 · 74.0 |
| 10 % | majority | 11 | 14.9 · 37.9 · 82.3 |
| 10 % | strict | 9 | 35.4 · 50.6 · 77.7 |
| every month | majority | 11 | −14.7 · 35.5 · 76.5 |
| every month | strict | 9 | 35.4 · 50.4 · 77.7 |

What this shows:

- **The gap does not come from these choices.** In 64 of the 66 site and
  setting pairs that can be scored, scene-label precision is 14.9 to 82.3
  points below Hansen's. Under the majority rule, a looser month
  threshold narrows the median gap (from 48 points at 2 % to 36 with
  every month kept). The strict rule widens it, because it removes
  clearing labels and leaves the stable side as it was.
- **The two exceptions are not good news for the scene labels.** At the
  2 % threshold the Congo basin's gap is 8.3 points, but there the
  watch's Hansen precision is only 10 %. With every month kept, the
  Chiquitania's scene-label precision is 74 % against Hansen's 60 %,
  because the leaf-off months label more alerts as clearing (6,744
  against 4,058). Section 4.72 found that 19–79 % of the forest the watch
  never alerted on reads bare in those months, so those labels cannot be
  trusted.
- **A stricter threshold leaves most sites unscored.** At 2 %, seven of
  the twelve sites keep no usable month in one half of the year and get
  no labels at all.
- **Prediction.** Failed in 2 of 66 cases, the two above; it held in
  every case at the other ten sites.

**What it means.** Section 4.73's conclusion holds under every labelling
choice we tried: scene labels from one year's looks cannot measure a
watch's false alarms. The result is
`results/public-coherence/optical-label-sensitivity.json`, written by
`understory-optical-label-sensitivity`.

### 4.76 Do Sentinel-2 images explain the watch's false alarms?

Sections 4.50 and 4.51 found that the 1 % watch's false alarms crowd into
a few square kilometres, and often sit where ESA WorldCover 2020 (a
European land-cover map) maps something other than tree cover. Section 7
lists as a limit that we never looked at those cells in images. Here we
look, using the Sentinel-2 scene class already read for sections 4.66 to
4.75 [REAL]. A false alarm is an alert of section 4.19's watch on forest
where Hansen records no loss from 2001 to 2023. We say a cell reads open
in 2020 when it has at least two land looks in the site's quiet months
(the months of section 4.73 in which at most 5 % of the forest the watch
did not alert on reads not vegetated), and at least half of them read
not vegetated. We split each site's false alarms by whether WorldCover
maps them as tree cover. We compare them with the clearings the watch
found and with standing forest it did not alert on. Before the run we
wrote down a prediction:

(a) At 8 or more of the 12 sites, false alarms would read open in 2020 at
least three times as often as standing forest without an alert.
(b) At no more than 3 sites would more than half of the false alarms read
open.
(c) At every site with at least 30 false alarms in each WorldCover group,
those WorldCover does not map as tree cover would read open more often
than those it does.

| Site | False alarms | Read open in 2020: all false alarms | On WorldCover tree cover | False alarms off tree cover (share) | Of those, read open | Found clearings read open | Standing forest, no alert, read open | 2021 looks not vegetated: false alarms on tree cover / standing forest |
|---|---|---|---|---|---|---|---|---|
| Pará, Brazil | 1,808 | 1.6 % | 0.5 % | 87 (5 %) | 22 % | 13 % | 0.01 % | 4 % / 3 % |
| Oregon Coast Range | 1,942 | 2.6 % | 0.4 % | 113 (6 %) | 37 % | 46 % | 0.01 % | 9 % / 5 % |
| Virginia | 1,024 | 0.2 % | 0.1 % | 10 (1 %) | too few | 46 % | 0.02 % | 27 % / 24 % |
| Riau, Sumatra | 223 | 2.7 % | 1.4 % | 9 (4 %) | too few | 25 % | 0.02 % | 4 % / 3 % |
| Central Kalimantan | 1,354 | 6.0 % | 1.1 % | 377 (28 %) | 19 % | 41 % | 0.10 % | 9 % / 5 % |
| Congo basin, DR Congo | 9,865 | 0 % | 0 % | 1 (0 %) | too few | 0 % | 0 % | 2 % / 2 % |
| Chiquitania, Bolivia | 3,352 | 0.1 % | 0 % | 1,793 (53 %) | 0.2 % | 12 % | under 0.01 % | 21 % / 17 % |
| Alberta, boreal | 785 | 1.3 % | 0.3 % | 35 (4 %) | 23 % | 57 % | under 0.01 % | 25 % / 20 % |
| Sweden, boreal | 1,994 | 1.9 % | 0.2 % | 113 (6 %) | 29 % | 51 % | 0.02 % | 17 % / 7 % |
| Georgia, pine | 625 | 1.9 % | 1.0 % | 30 (5 %) | 20 % | 42 % | 0.07 % | 15 % / 4 % |
| Mosquitia, Honduras | 2,155 | 2.9 % | 0.3 % | 1,061 (49 %) | 5.7 % | 8 % | 0.02 % | 5 % / 3 % |
| Petén, Guatemala | 2,649 | 1.1 % | 0.1 % | 1,918 (72 %) | 1.4 % | 4 % | 0.01 % | 6 % / 4 % |

What this shows:

- **In the images, almost every false alarm is closed tree canopy.** At
  the eleven sites where anything reads open, 0.1–6 % of false alarms
  read open in 2020, and 0–1.4 % of those on WorldCover tree cover. Where
  the scene class sees clearings well (the watch's found clearings read
  open 25–57 % of the time in Oregon, Virginia, Riau, Central Kalimantan,
  Alberta, Sweden and Georgia), false alarms read open 0.2–6 % of the
  time. The false-alarm rates in this paper are not inflated by open land
  that Hansen's loss map misses.
- **False alarms off tree cover are the exception, and a small one at
  most sites.** At the six sites with at least 30 of them where found
  clearings read open at least 13 % of the time (Pará, Oregon, Central
  Kalimantan, Alberta, Sweden, Georgia), 19–37 % of them read open. That
  is close to the 13–57 % of real clearings. There the images agree with
  WorldCover: these cells were open land inside Hansen's forest. But they
  are only 4–28 % of those sites' false alarms.
- **Where most false alarms sit off tree cover, the images cannot
  settle it.** In the Chiquitania, the Mosquitia and Petén, 49–72 % of
  false alarms are on land WorldCover does not map as tree cover. But in
  quiet months even the watch's real clearings read open only 4–12 % of
  the time there, so a closed-looking false alarm says little. In the
  Congo basin no cell reads open at all, clearings included.
- **A year later the false alarms look a little less green than standing
  forest.** Their 2021 looks read not vegetated 1.0–3.7 times as often as
  standing forest's, most in Georgia (15 % against 4 %) and Sweden (17 %
  against 7 %). Hansen records no loss on these cells through 2023, so
  this is not later clearing. Thinning or damage too small for Hansen's
  map to count is one possible cause, which we have not checked.
- **Prediction.** (a) held at 11 of 12 sites; the Congo basin, where no
  cell reads open, failed. (b) held: no site comes near half; the most is
  6 %. (c) held at all 9 sites that have 30 false alarms in each group.

**What it means.** For most of the twelve forests, the watch's false
alarms really are false: Sentinel-2 sees standing canopy where the radar
alerted. That rules out one excuse, that the radar sees clearing the loss
map missed, and points the work back at the radar. Section 4.50's
hotspots and section 4.53's winter mask are where false alarms can be
cut. Only where WorldCover and Hansen disagree, and the scene class can
see clearing at all, do the images back the radar. The scene class reads
the top of the canopy at 60 m, so selective logging or damage below the
canopy would not show. The result is
`results/public-coherence/false-alarm-looks.json`, written by
`understory-false-alarm-looks`.

### 4.77 Putting it together: a recipe, and what each choice costs

Sections 4.1–4.76 each answered one question. Together they give a recipe
for watching closed forest with C-band radar coherence. Coherence is how
alike two radar images of the same spot are, taken days apart. The table
lists each choice, what it gains and what it costs, measured on the twelve
sites [REAL].

Terms used below. A cell is one map square, about 90 m across. Hansen is
the University of Maryland's yearly map of tree loss, used as the answer
key. Stable forest is forest the answer key says was not cut. Recall is
the share of real clearings found. A false alarm is stable forest that
gets flagged. The threshold is the cut-off score above which a cell is
flagged. Labels are cells already marked as cleared or as stable forest.
"Points" means percentage points. The VH drop is the fall in the radar
signal that bounces back (backscatter, VH part) when trees are removed.
The decay time τ is how fast coherence fades as the gap between images
grows. Sentinel-2 is a free camera satellite that cannot see through
cloud.

| Choice | What to do | What it gains | What it costs | Section |
|---|---|---|---|---|
| Which way to look | Clearing raises 12-day coherence at C-band | Finds clearings a loss-only score misses | Nothing measured | 4.1 |
| When to look | Compare each season with stable forest in that same season, and keep each cell's most unusual season | Finds twice as much where loss is seasonal or small (Mosquitia, Petén, Riau, the Congo basin) | 0–8 points where clearing is wholesale | 4.10 |
| Which forest to set the threshold on | About 1,000 stable cells scattered across the watched area, edges included | False alarms within a factor of two of the target in 96–100 % of draws | A block of intact forest gives 3–11 times the target | 4.11 |
| Where to set the threshold | Inside the area being watched | Keeps false alarms at the promised rate | A threshold set 50 km away gives 2.5–8 times the target at half the sites | 4.14 |
| With no labels for the watched area | Set each season's threshold on the watched forest itself, using both signals and leaving out cells already flagged | At or under 1 % false alarms at all twelve sites; 33 % mean recall, against 20 % for a plain self-set coherence watch | 57 % with labelled stable forest | 4.15, 4.16, 4.18, 4.19 |
| Which signal | Watch VV coherence and the VH backscatter drop together, every season | Mean recall 48 % to 57 %; the Congo basin 23 % to 61 %; held out, 52 % to 60 % borrowed and 28 % to 34 % self-set | 10–11 points in managed conifer; a borrowed threshold overshoots as before | 4.17, 4.18 |
| Edges of old clearing | Keep one threshold; do not make it stricter there | Keeps the clearings, a third to nine-tenths of which sit there | More false alarms there, by design | 4.12 |
| Where to look first | Next to old plots where farming rotates | 90 % of clearing in 12 % of the forest at the Congo basin site | No saving in managed forest | 4.13 |
| Before scoring | Count how much labelled loss already looks open in the baseline season | Separates detector misses from label timing: Riau's 43 % is about 61 % on loss that opened during the year | Nothing extra; uses the same winter data | 4.20 |
| What it will miss | Large losses that barely change the radar, likely standing burned forest | Converted land is found 69–99 % of the time at nine of ten sites | Petén's largest patches are found 10 % of the time; compare against a burned-area product there | 4.20 |
| How soon to look | Read each forest's clearings of past years in one season of data | Shows whether evidence lasts months (smallholder crops: Mosquitia, Congo basin) or decades (pasture: Pará, Chiquitania) | Nothing extra; uses the Hansen year of loss and the same winter data | 4.21 |
| Where to watch | Watch only inside a forest map (a mask), and say which map | 40–73 % of alerts fall on 2020 loss, against 3–14 % with no mask; no 2020 clearing lost | Drops forest cleared again from fallow: 84 % of the alerts on 2020 loss in the Congo basin, where a mask that keeps regrown fallow does better | 4.22 |
| Dating old cuts | Estimate the year of loss from one year of seasonal coherence and backscatter | In managed forest, half to two-thirds of cuts dated within 3 years (median error 2–3 years) | No better than a guess in tropical and frontier forest | 4.23 |
| Minimum patch size | Keep only alerts in groups of 4–8 touching cells, and lower the threshold to hold the false-alarm rate | 2–14 points more clearing found at seven sites, where a 4-cell minimum removes a quarter or more of stable-forest false alarms | 1–11 points fewer where clearings are smallholder plots or false alarms come in groups; no help with old clearings | 4.24 |
| Sorting alerts with no map | Drop cells already open in December–February | As good as a twelve-value model trained on eleven other forests at ten of twelve sites | Cannot sort the Congo basin's re-cleared fallow; a forest mask does better where a past-loss map exists | 4.22, 4.25 |
| What not to expect | Thin roads and partial loss at ~90 m | Nothing a smarter detector recovers | Needs finer cells, such as NISAR's 20 m posting | 4.4, 4.9 |
| How much of the loss is in reach | Measure the share of a region's loss that fills at least half a cell, from a loss map alone | 70–90 % at nine sites at ~90 m, 88–97 % at 56 m | The Congo basin: 31–41 % at ~90 m, so its recall covers a third of its loss | 4.26 |
| Comparing with alert products | Report the share of loss area flagged, weighting each cell by how much of it was lost | A number to set beside a product's accuracy report: 23–82 % across the sites, mean 50 % | 5–14 points below cell recall at ten sites; partly cleared cells are mostly missed | 4.27 |
| Clearing edges | Flag cells touching an alert at a looser threshold (95 % of stable forest), raising the strict one to hold 1 % false alarms | 1–10 more points of loss area at nine sites; helps the Congo basin, where the patch filter hurts | 4–9 points fewer in Oregon, Sweden and Petén; the connected textbook version cannot hold the rate at most sites | 4.28 |
| Which clean-up step | Choose among none, a 4-cell minimum and a one-cell ring on labelled ground about the size of the watched area | 3.9 points more loss area on average, never more than 1 point lost | Needs a loss map for part of the region; with none, use no step and give up about 4 points | 4.29 |
| Clean-up with no labels | Use the patch filter, unless a third or more of the top 1 % of alerts are lone cells; then use the ring | Avoids the patch filter's loss in Congo-like smallholder forest | A rule tuned on other forests gains half a point over the patch filter alone and can lose 11; labels do better | 4.30 |
| How long a pair | Use 12-day pairs; score a pair that spans a missed pass against a threshold set on pairs of the same length | 12 days is best or within 2 points at ten of twelve sites | A 24-day pair finds 4–36 points less at eight sites | 4.31 |
| Which signals, with longer pairs | Add the fitted decay time τ from each season's 12–48-day pairs as a third signal, everywhere unless the region has a known reason to differ, such as burned forest | 1–25 points more at six sites; Riau 43 % to 68 % | 1–3 points fewer at five sites where τ adds little (Congo basin, Chiquitania, Alberta, Mosquitia, Petén) | 4.33 |
| Choosing signals per region | Don't, on half a tile of labels; use all three | Avoids losses of 9–13 points when a half chooses badly | 2 points on average below the best set for each region; Petén does better with the VH drop alone | 4.34 |
| Before trusting the decay model | Run gate 4 on the stack and use a fitted forest prior only where it passes | The fit keeps the prior where a class is at the floor, so no 5,000-day forest decay | At C-band, ten of twelve sites fail; only Alberta passes for the whole year | 4.35 |
| Which signals to keep | Keep coherence beside backscatter, and both every season | Coherence adds 2–28 points to a VH-drop watch at nine sites, ranges clear of zero | 4–9 points in Petén; 2 points on average below the better signal chosen after the fact | 4.36 |
| Which false-alarm rate | Choose it per region from the recall curve, by what an alert costs to act on | At 0.1 %, 59–87 % of the 1 % recall kept at seven sites, and 86 % of alerts on clearing (median) | Oregon, Sweden, Mosquitia and Petén keep 17–32 %; at 1 % about half of alerts are false | 4.37 |
| Forest mask first, then false-alarm rate | Apply the forest mask first, then choose the false-alarm rate | Inside the mask, 72–96 % of alerts on 2020 loss at 0.1 % (Congo basin 55 %) | With no mask a stricter rate leaves 2–16 % of alerts on 2020 loss at nine sites | 4.38 |
| A stricter rate with no labels | Do not lower a self-set watch's budget to cut false alarms; it caps alerts | A 1 % budget already gives 0.16–0.85 % false alarms on stable forest | At a 0.1 % budget mean recall is 6 %, against 34 % with labels | 4.39 |
| A budget with no labels | Add last year's clearing share to the target, and report the result as a budget, not a false-alarm rate; label about 1,000 stable cells for a strict rate | At a 1 % target, mean recall 33 % to 57 %, the labelled watch's figure | False alarms on stable forest 1.06–3.6 % at nine sites; at a 0.1 % target, 2–29 times the target | 4.40 |
| How many labels | Label about 15 divided by the rate of stable cells, scattered across the region: 1,000 at 1 %, 16,000 at 0.1 %; rank and threshold on them | Within a factor of two of the target in 93–100 % of draws at every site, with fully labelled recall | 1,000 cells at 0.1 % give 3.6–4.6 times the target; ranking on one half and setting on the other holds the rate but finds 11 % | 4.41 |
| Which labels | Set a strict threshold on stable forest checked for the year being watched, from optical images or a later loss map | Keeps section 4.41's recall | Forest standing last year holds the year's clearing: mean recall 57 % to 31 % at 1 % and 35 % to 6 % at 0.1 % | 4.42 |
| Labels without this year's check | Do not move the labelled sample away from old clearing; check scattered cells for the current year | Avoids a threshold set on forest quieter than the forest watched | 3+ cells from old clearing: mean recall 12 % at 0.1 %; 10+ cells: false alarms up to 55 times the target | 4.43 |
| Checking labels | Rank the labelled sample with the watch and check the top 64 times the cells the threshold sets aside on this year's images | Mean recall at 0.1 % 31 % against 35 % with every label checked; about 1,000 of 16,000 cells checked | Partly cleared cells a checker misses keep the threshold up in Pará, Kalimantan and Riau | 4.44 |
| Checking a year's results | Score against forest standing at the year's end, counting fall alerts on next year's optical loss as hits, and report how far that moves the rate | Riau 1.6 to 1.2 and Alberta 1.2 to 1.0 times the target at 0.1 % | Nothing elsewhere; 57–98 % of false alarms are on forest with no loss through 2023 | 4.49 |
| Checking false alarms | Rank 1 km blocks by false alarms and check the busiest first | Half the false alarms in 1.3–6.2 % of blocks at 1 %, 8–75 km² at 0.1 %, at eleven sites | None in rotating smallholder farmland: the Congo basin's are spread as chance would spread them | 4.50 |
| Forest the maps disagree on | Set the threshold only where Hansen and WorldCover both map forest; mask the watch only with maps made before the watched year | Petén 20 % to 33 % and the Mosquitia 40 % to 49 % at 1 %; Kalimantan 40 % to 46 % at 0.1 % | A same-year map hides 29–61 % of the year's clearings at four sites and cuts the no-label watch's recall by up to 35 points | 4.51–4.52 |
| Masking the watch without labels | Drop the 3 % of forest that looked most open in the season before the clearing season, by winter VH and coherence | Petén, the Mosquitia, the Chiquitania and Pará: 15–24 % fewer false alarms and 1–4 points more recall | Alberta loses 6 points and Sweden and the Congo basin about 3 where the mask season is the cutting season, and the radar alone cannot say which case applies; about 200 labelled clearings can, and without labels keep it off | 4.53–4.55 |
| Open woodland | Watch 30–70 % canopy as its own class, with its own threshold and budget; never pool it with forest | Reaches the 6–27 % of clearing in woodland at nine sites, at 0.6–1.1 % false alarms | Half the forest recall (16 % against 31 %); pooled, woodland false alarms reach 18 % and forest recall falls up to 11 points | 4.56 |
| Hilly forest | Keep one threshold; tag each alert with its local incidence angle from the coherence data | Shows which alerts are likelier false: on slopes, 1.8–5.8 times level ground's rate at six sites | A threshold per slope class moves recall by −1.2 to +0.5 points and evens out false alarms only at some sites | 4.57 |
| Sorting alerts by confidence | Mark an alert confirmed when a later season still ranks it in the top 1 %, but keep the unconfirmed | False alarms down by a third to three-quarters in Pará, Alberta, Georgia and Kalimantan for 2 points of recall or less | Most false alarms persist, so 0–29 % fewer elsewhere; in the Congo basin dropping unconfirmed alerts costs 20 points | 4.58 |
| Ordering alerts for review | Rank each alert by the decay time τ fitted in the season it was raised; check the top half first | At eight sites the top half is 71–98 % clearing and holds 53–71 % of found clearings | Useless or reversed in smallholder and fire frontiers (seven tiles) and unreliable in ranching and soy (Mato Grosso, Rondônia); held at all five new timber, plantation, boreal and oil-palm tiles | 4.59–4.61 |
| Before starting a region | Forecast the share of real alerts as r q / (r q + f (1 − q)), with r and f from published tests and q from last year's loss map | Calls whether alerts will be mostly real at 19 of 23 tiles; right at all four tiles with under half a percent cut | Misses the share by 14 points on average, up to 34 in New Brunswick | 4.62 |
| Too many false alerts | Cut the yearly budget so fewer alerts go out; watch only forest within about 180 m of earlier loss only in a smallholder mosaic | Real share up from 10 % to 53–70 % in the Congo basin and from 33 % to 76 % in Sabah | Recall falls, often by half; neither helps where clearing is rare (Cameroon and Madagascar 8 % real at best) | 4.63 |
| Which half to check | In timber, pine and boreal tiles check the high decay-time grade; elsewhere cut the budget | High grade 6–19 points more real than a cut budget with as many alerts at 11 of 13 tiles where the grade works, and finds more at 12 | Worse where the grade fails (Mato Grosso 49 % real against 66 %, the Chiquitania 53 % against 69 %); in Sabah a cut budget is 8 points better | 4.64 |
| Checking labels under cloud | Check the year's labels on that year's Sentinel-2 images, with one clear look before mid-year and one after | At least 99.8 % of label cells visible at all twelve sites; recall at 0.1 % within half a point of a cloud-free check | A clear look every month only for 2–23 % of label cells in the wet tropics and boreal forest; snow hides Alberta's winter | 4.65 |
| Confirming alerts on optical images | Look for a clear Sentinel-2 image in the month after each alert | 83–100 % of spring and summer alerts have one at eleven of twelve sites | Fall alerts wait on December: 2 % have a clear look in Sweden, 10 % in Alberta, 27 % in Riau | 4.66 |
| Alerts with no clear image | Send them as radar-only alerts, ranked by decay time where that grade works | 92–100 % real in Pará, Alberta and Riau; the grade scores 0.88–0.95 on them in Oregon, Riau, Central Kalimantan and Sweden | In Mosquitia and Petén only a third to a half are real and the grade cannot rank them | 4.67 |
| Confirming visible alerts without an analyst | Confirm an alert when Sentinel-2 classes its cell not vegetated in at least half the clear looks after it, never on one look | 66–90 % of alerts on clearing confirmed against 4–14 % of false alarms at six sites; works in the Chiquitania where the radar grade fails | One not-vegetated look comes for half or more of untouched forest; useless in the Congo basin, Mosquitia and Petén | 4.68 |
| Confirming hidden alerts late | Check them on the next spring's Sentinel-2 looks with the same majority rule; in the seasonal tropics only the same dry season works | 97–100 % have a land look by the end of June; 75–94 % of those on clearing confirmed against 0–14 % of false alarms in Oregon, Sweden and Alberta | In Pará's wet season 1 of 1,341 hidden clearings read bare; winter looks read bare on up to 78–95 % of untouched forest in Virginia, Alberta and Sweden | 4.71 |
| How long to keep checking | In the north use every clear look of the following year, with no month filter; in the seasonal tropics confirm within the clearing's own dry season | 0.88–0.94 a year on in Oregon, Alberta, Sweden, Georgia and Virginia | Pará falls to 0.77 and the Chiquitania to 0.73; a label-free month filter costs up to 0.13 elsewhere | 4.72 |
| Scoring a region with no loss map yet | Score recall on Sentinel-2 scene labels if needed, but check a sample of alerts by eye for false alarms | Scene clearing labels are Hansen clearing 89–96 % of the time in Pará, Oregon, Virginia, Sweden and Georgia | Precision from scene labels is a lower bound: 15–82 points under Hansen's, because much clearing reads green |
| Trusting a scene-class clearing | Count it only where the radar also alerts or a later clear look still reads bare | Separates false bare readings (Central Kalimantan, Riau, the Congo basin: radar alert rate 1 to 3.4 times standing forest's) from real change (Pará, Oregon, the Chiquitania, the Mosquitia: 61–138 times) | Waits a year where the radar watch is not running |
| Ranking visible alerts | Rank by the mean of the radar decay-time rank and the scene not-vegetated rank where both work; otherwise by the scene class alone | 0.87–0.95 in Pará, Oregon, Riau and Georgia, 0.03–0.07 above either alone | Averaging in a weak radar grade costs up to 0.15 (the Chiquitania); check about 25 alerts by hand to choose, which keeps the mean loss under 0.02 | 4.69, 4.70 |
| Reporting a result | Give recall with a range from a block bootstrap with blocks of about 9 km, and compare methods by their paired gain | Separates real gains (six sites for the second signal) from noise (four sites) | Ranges 2–17 times wider than cell counts suggest; ten points between sites is often noise | 4.32 |

![For each site, false alarms and share of 2020 clearings found, with the threshold set 50 km away or on the watched forest itself](figures/real-threshold-choice.svg)

The figure shows the one choice the recipe cannot make for the user.
With no labelled forest in the watched area, there are two options. A
threshold borrowed from elsewhere finds more, but can give up to eight
times the false alarms with no warning. A threshold set on the watched
forest itself keeps its false-alarm promise, but finds less where forest
is being cut fast. The right one depends on what a false alarm costs the
person who acts on it: a field visit, a supply-chain query, or a report
that names a place. Every number in the table is a 2020 C-band seasonal
median. NISAR, the new NASA and Indian radar satellite, uses longer
L-band waves and passes every 12 days. That will change the levels, and
the script in section 8 is how to find out by how much [PREDICTION,
untested].

## 5. Code checks, not findings

The repository makes small made-up test scenes to check that the
detectors and the scoring code do what they claim. They test pair
geometry, rises in coherence, fitted priors, replaying an outside alert
product, and planted clearings. They run as automatic tests (CI) from
`make` targets and are described in `benchmarks/README.md`. They are not
results. They say nothing about any real forest, no number from them is
used anywhere in this paper, and the scoring code reports `SYNTHETIC`
instead of a pass or fail when it runs on them.

## 6. What NISAR teams can use this for

**A free C-band yardstick for NISAR's forest-change map.**
NISAR is a NASA and Indian (ISRO) radar satellite. Radar works through
cloud. NISAR uses long L-band waves, which reach further through leaves than the
short C-band waves of Sentinel-1, the free European radar satellite used
here. NISAR's minimum goal is to map, each year and at the scale of a
hectare, the area of forest disturbed or growing back, with 80 % accuracy
for changes of more than 50 % in woody canopy cover ([NASA, NISAR mission
requirements](https://science.nasa.gov/mission/nisar/mission-requirements)).
Section 4.3 uses almost the same scale (0.4–0.9 ha cells, a cell being one
square of the map) and the same 50 % cut-off, on free C-band data, with
code anyone can rerun. Section 4.4 shows how recall (the share of real
clearings found) falls for cells cleared by less than that. An L-band
product should do clearly better than this. If it does not at some site,
that is worth knowing early. The two are not the same test: our score
ranks cells, and NISAR's accuracy definition should be checked before
comparing one number with the other.

**Watching woodland, not just forest.** NISAR's goal is written for woody
canopy cover. Much of the clearing in dry forest, plantations and northern
(boreal) forest is in woodland with 30–70 % canopy (section 4.56): 6–27 %
of the 2020 clearing at nine of our twelve sites. At C-band, woodland
watched as its own class is found about half as well as closed forest,
and mixing it in with forest makes both worse. An L-band product's
accuracy report should give woodland its own line.

**Forest loss nobody reports: drug trafficking, storms and hidden roads.**
Published studies show why frequent, cloud-proof watching matters beyond
legal clearing. In Honduras, Guatemala and Nicaragua, cocaine trafficking
may account for 15–30 % of each year's national forest loss over the
decade before the study, and 30–60 % of that loss was inside protected
areas (Sesnie et al. 2017). A statistical comparison across 50 regions
within countries links trafficking measures to forest loss beyond what
the usual causes explain (Tellman et al. 2020). The studies describe how:
clearing for secret roads and landing strips, and turning drug money into
farmland and pasture to launder it (McSweeney et al. 2014; Tellman et al.
2020). Separately, volunteers tracing roads on images of Borneo, Sumatra
and New Guinea mapped 1.37 million km of roads, 3.0 to 6.6 times more
than the leading road data sets hold. They found that road building came
before or alongside most local forest loss (Engert et al. 2024).

Our real results speak to both, for whole areas rather than single places:

- The two Central American tiles (1° squares of land) include reserves
  where these studies find trafficking-linked loss. There, 2020 clearings
  show up in 12-day coherence mainly in June–August and fade by the end
  of the year (section 4.8) [REAL]. Coherence is how alike two radar
  images of the same spot, taken 12 days apart, are; moving leaves keep
  forest low, and still, bare ground scores higher. A year-end value
  undercounts these clearings. Ranking every season against its own
  stable (uncut) forest and taking each cell's most unusual season
  doubles recall there, from 11 % to 24 % in Mosquitia and 5 % to 11 % in
  Petén, at the same 1 % false-alarm rate (the share of stable forest
  wrongly flagged) (section 4.10) [REAL]. Also watching the drop in VH
  backscatter (one part of the radar signal that bounces back, which
  falls when trees go) raises it again, to 40 % in Mosquitia and 20 % in
  Petén, with false alarms still at 1 % (section 4.17) [REAL]. Watching
  every 12-day pass rather than every season is the NISAR version of the
  same idea [PREDICTION,
  untested]. This measures how fast the evidence fades, which applies to
  any quick switch to pasture, whoever does it. Section 4.21 measures it
  directly: Mosquitia land cleared in any year from 2001 to 2019 reads as
  open 3–7 % of the time in winter 2019–2020 [REAL]. It does not explain
  Petén. There, most of the 2020 loss that the watch (a check of every
  season that flags a cell if any season looks unusual) misses sits in
  large patches still mapped as forest. In that tile the national
  protected-areas agency recorded large fires that spring (section 4.20)
  [REAL]. Counting that loss as conversion would overstate
  clearing. A fire map, not a sharper clearing detector, is what tells
  the two apart. A patch-by-patch follow-up, `docs/CLEARING_PATCHES.md`,
  measures the same gap with the section 4.19 watch [REAL]. Patches of 20
  or more cleared cells (about 16 ha) hold 33–89 % of 2020 clearing at
  eleven tiles. The watch flags at least one cell in 75 % or more of them
  at nine tiles, but in only 49 % at Petén, against 94 % at Mosquitia. A
  cell in a large Petén patch is flagged 7.1 % of the time, slightly less
  than a lone cleared cell (9.3 %). Riau shows the same reversal.
  The free European camera satellite Sentinel-2 can date few of Petén's
  missed patches at all, because 93 % never stay bare. None of those it
  can date opened in January–February, so winter timing does not explain
  them. What sets Petén apart in the radar is how many of its large
  clearings change only partway: in every season and both signals, its
  large-patch cells rank below its lone cells (Riau 5 of 6
  season-and-signal pairs, other tiles 0–3). A year later, a median 99 %
  of the watched cells in Petén's missed large patches are mapped as tree
  cover in WorldCover 2021, against 58 % in found ones, though Hansen (the
  University of Maryland's yearly tree-loss map, used as the answer key)
  marks both about 90 % lost. At every tile with enough of both, missed
  patches are mapped as tree cover at least as often as found ones, so
  this separates finds from misses rather than singling out Petén. Trees
  growing back and standing burned or cut forest both fit, and the data
  cannot tell them apart. WorldCover's tree class starts at 10 % cover
  and is built partly from Sentinel-1 images, so it is not an independent
  check; a fire map is still the test. None of these patch measures says
  who cleared a place or why.
- A road 10–15 m wide covers roughly 11–16 % of a 93 m cell. Section 4.4
  measures recall for cells 5–15 % and 15–30 % cleared at 3–16 % at C-band
  [REAL]. So one coherence value per cell will miss most cells a new road
  crosses. Scoring along lines does not fix this: across twelve sites it
  finds cells on thin lines of loss 11 % of the time, against 9 % scored
  one at a time, no better than a plain average (section 4.9) [REAL].
  Smaller cells are what would help: at NISAR's 20 m wrapped posting a
  road would cover half or more of each cell it crosses [PREDICTION, untested].
  Whether L-band, which reaches deeper under a closing canopy, helps is
  the other open test [PREDICTION, untested].

**Small rotating plots that coherence misses.** At the Congo basin site,
farmers clear small plots in rotation, and nine-tenths of a year's
clearing lies next to earlier loss (section 4.13). There coherence finds
almost none of 2020's clearing. The VH drop finds 59 %, and watching both
finds 61 %, or 57 % with no labels at all (sections 4.17 and 4.19)
[REAL]. For teams watching forest where clearing is small and seasonal,
the cross-polarised channel (VH) is a must. NISAR carries one (HV) at
L-band over most land [PREDICTION, untested for
this use].

Radar shows where and when forest went, not who cleared it or why.
Understory reports statistics for whole areas, and its methods. Deciding
what caused a clearing is work for field research and accountable
institutions; the tool is not built to make that call.

**A testable L-band prediction [PREDICTION].** Suppose forest coherence
falls over time mainly because the parts of trees that bounce the radar
back move at random. Then coherence falls with the spread of that motion
measured in wavelengths (Zebker and Villasenor 1992). If, as we assume,
the spread grows steadily with time, the decay time τ (how fast coherence
fades as the gap between images grows) grows with the square of the
wavelength. Then τ at L-band (23.8 cm) would be about (23.8 / 5.55)² ≈ 18
times τ at C-band. The C-band medians in section 4.2 would become roughly
24–39 days in Pará and 50–100 days in Oregon and Virginia, and 12-day
L-band forest coherence would sit far above the lowest value the
measurement can report. A loss detector would then work again at L-band,
unlike at C-band. Wind-driven sway is not purely random motion, and
L-band bounces off different parts of the tree, so treat the factor of
18 as an upper limit to test. The first NISAR GUNW stacks (NISAR's
standard processed image pairs) over these same three tiles, put through
the same analysis, would confirm or reject it. Pairs from the Japanese L-band satellite
ALOS-2 could do it sooner.

**Look for change in both directions.** A coherence-change product that
looks only for loss will miss clearings wherever forest already sits at
that lowest value. At C-band that is most tropical and summer forest. A
detector should score both directions (coherence falling and rising) and
report which it saw. `v1-physics` 0.2.0 does this, and the gain
benchmark guards it in CI (automatic tests).

**Use coherence and backscatter together.** Section 4.5 shows that
neither signal is enough everywhere: backscatter carries the tropical
site, coherence carries the conifer site, and the two combined are never
more than half a point behind the better one there. Section 4.36 measures
it across twelve sites with honest ranges: adding 12-day coherence to a
VH-drop watch finds 2–28 points more at nine sites, and the forest decides
which single signal is better. NISAR delivers both from the same passes,
so a forest-change product that reads only backscatter misses clearing it
could have found. The L-band gain is the next thing to score
[PREDICTION, untested].

**Set the cut-off region by region.** Section 4.6 shows that one global
coherence threshold (the cut-off score above which a cell is flagged)
cannot hold a false-alarm rate across forest types, though the ranking of
cells does carry over. A practical recipe is to ship the model and set
its threshold in each region on that region's own stable forest, which
any forest mask (a map of where forest is) provides. Sections 4.39 and
4.40 show why that stable forest should be labelled, not assumed to be
the whole watched area. A threshold set on the scene itself caps the
number of alerts, not false alarms. So it either misses most of the
year's clearing or, with a forecast of that clearing added, overshoots
its rate at nine of twelve sites. A product calibrated on each scene's
own statistics should state its alerts as a budget beside the clearing it
expects [PREDICTION, untested for L-band]. Sections 4.41 and 4.42 say what
the labels must be: about 15 stable cells over the rate, scattered across
the region, and checked as standing in the year being watched, for
example on that year's cloud-free optical images. Last year's forest map
is not enough at a strict rate, because it still includes the year's
clearing, and keeping the labels away from old clearing does not fix it
(section 4.43). The check need not cover every label. Rank them with the
score that will be thresholded and check the top ones: about 64 times the
cells the threshold sets aside, which is about 1,000 cells for 0.1 %
(section 4.44). The same pass is a first look at the year's strongest
alerts. Real 2020 cloud does not get in the way: at every site at least
99.8 % of label cells had a clear Sentinel-2 look in each half of the
year (section 4.65).

**Seasonal baselines for deciduous forest.** Section 4.7 is a concrete
case for comparing a season with the same season. The `public_coherence`
module can make the same seasonal table for any 1° tile in the global
coherence data set in about 30 seconds, so a NISAR team can check a study
area before choosing what to compare against.

**Say which forest mask.** Section 4.22 shows that at eleven sites the
same detector puts four to seventeen times more of its alerts on the
year's loss inside a forest mask than over the whole tile. It also shows
that a mask built from past loss decides whether land cleared again after
lying fallow counts. A NISAR forest-change product, and any comparison
against one, should publish its mask with its alerts. Section 4.38 shows
the mask comes before the false-alarm rate: no threshold, however strict,
keeps pasture and farmland out of the alerts.

**Match how often you look to how the land is used.** Section 4.21
measures how long a clearing stays visible in each kind of forest. Where
farming rotates through small plots, the evidence fades within a year, so
NISAR's 12-day revisit is what makes those forests watchable at all.
Where clearing is for pasture, a yearly survey catches up [PREDICTION, untested at
L-band].

**Check harvest records with one year of data.** Section 4.23 dates
logging in managed forest to within about three years from one year of
C-band data. The same test on a year of NISAR data, where L-band sees more
of the young trunks, directly measures what the longer wave adds for
forestry [PREDICTION, untested].

**Report recall beside the share of loss within reach.** Section 4.26
shows that at ~90 m, the cells a detector is scored on hold 70–90 % of the
loss at most sites but only a third in the Congo basin. A recall without
that share overstates how much of a region's clearing a product sees. The
share needs only a loss map, so it can be published for any NISAR
product's cell size before the first comparison.

**Test the smallest mapped patch in each region.** Section 4.24 shows
that a 3–6 ha minimum patch size, standard for optical alerts, adds up to
14 points of recall in plantation and managed forest, while a 6 ha
minimum loses a fifth of what the watch finds in the Congo basin's
small-farm forest. A NISAR product with a fixed minimum should report the
check in that section for each region it covers.

**Report loss area found beside cell recall.** Section 4.27 shows that the
share of a year's loss area a detector flags is 5–14 points below its cell
recall at most sites, because partly cleared cells at the edges of
clearings are mostly missed. A NISAR product's validation should report
both, so users can compare it with optical alert products, which report
area.

**Choose clean-up steps on a labelled part of each region.** Section 4.29
shows that a loss map for about half of a watched area is enough to choose
between no clean-up, a minimum patch size and a ring of looser alerts.
Choosing this way gains about 4 points of loss area on average and never loses
more than 1, while any one fixed step can lose up to 17. A NISAR
processing chain should leave this choice open per region rather than fix
it for the whole world.

**Score a missed pass separately.** Section 4.31 shows that at C-band a
24-day pair finds 4–36 points fewer clearings than a 12-day pair at eight
of twelve sites. A NISAR alert chain should set a separate threshold for
pairs that span a skipped image and warn users of the lower recall,
rather than score them against the 12-day threshold. Whether L-band's
slower fading of coherence shrinks this cost is a direct test for the
first NISAR stacks [PREDICTION, untested].

**Keep the longer pairs and fit each season's decay.** Section 4.33 shows
that the decay time fitted to 12–48-day pairs, which a 12-day mission
collects every season, adds up to 25 points of recall at C-band. Section
4.34 shows it is safer to add it everywhere than to choose signals region
by region from a little labelled ground. A NISAR processing chain could
fit the decay from each season's stack of pairs and pass it to the
detector beside the 12-day coherence. Whether L-band's slower fading makes
the fit steadier is a test for the first NISAR stacks [PREDICTION, untested].

**Run gate 4 on the first NISAR stacks.** Section 4.35 shows that at
C-band, on the shortest pair, 90–100 % of tropical moist forest cannot be
told apart from ground whose coherence has fully faded. So a detector that
waits for coherence to drop cannot work there. `understory-priors fit` on a
NISAR GUNW stack gives the same verdict at L-band in one command, and the
C-band prior sets in `priors/c-band-gssic-2020/` are the comparison. If
L-band forest passes the gate where C-band fails, both a drop and a rise
become usable signals [PREDICTION, untested].

**Report accuracy at more than one false-alarm rate.** Section 4.37 shows
that at 1 % false alarms about half the watch's alerts fall outside
clearings, and that at 0.1 % some forests keep most of their recall while
others keep a fifth. A NISAR product's validation should report recall,
and the share of alerts that are real, at several rates for each biome
(broad forest type), so each user can choose a rate from what acting on
an alert costs them [PREDICTION, untested for L-band]. Section 4.38 adds
the order: report these inside the published forest mask, because without
one a stricter rate leaves the share of alerts on the year's loss about
where it was. Section 4.42 adds what the threshold may be set on. A
validation that sets it on stable forest known only after the fact
reports recall that a monitor running at the time cannot reach, so it
should use labels a monitor could have had. Section 4.48 adds the other
side. A late-year alert on forest that the optical map calls standing may
be clearing that the map dates to the next year. So a validation against
Hansen-style yearly loss should also count late-year alerts against the
next year's loss, and say how many of its false alarms that moves. Section
4.49 measures it: at 0.1 % the rule takes Riau from 1.6 to 1.2 times the
target and Alberta from 1.2 to 1.0, and moves the other ten sites by 0.1
or less, because most false alarms are on forest no one cut. Sections
4.50 and 4.51 add where to look. At eleven sites, half the false alarms
sit in a few dozen square kilometres. In Petén, the Mosquitia, the
Chiquitania and Central Kalimantan, most false alarms at strict rates are
on cells that WorldCover maps as open land and Hansen as forest. A
validation there should define stable forest as forest both maps agree
on, or check alarms on such cells against images before counting them,
and say which it did. It should not mask the watched area with a map from
the same year: section 4.52 shows that WorldCover 2020 hides up to 61 % of
the 2020 clearings it would be scored on. A forest mask built from earlier
years, reporting the share of the year's loss it leaves out, avoids that.
So does a mask from the radar's own season before the cutting season
(section 4.53). In Petén and the Mosquitia, that mask agrees with
WorldCover on the disputed cells and cuts false alarms by 15–20 %.

**Get ranges from map blocks, and validate on many tiles.** Section 4.32
shows that ranges built from single cells are 2–17 times too narrow.
Validation of a NISAR product should give block bootstrap ranges (the
numbers re-run many times on random squares of the map, to see how much
they could change by chance). It should also spread its reference sites
over many tiles, since more cells from the same tile add little certainty.

**A benchmark that is hard to fool.** Detectors plug into one interface
and are scored against versioned labels. Pass-or-fail rules are fixed in
advance, runs on made-up data cannot pass them, and each figure records
the hash (a fingerprint) of every report it reads. Adding a new detector
means filling in one `Detector` protocol and a benchmark config.

**Capacity planning.** `understory-perf` shows how many areas of interest
one computer can process inside a 12-day cycle at real NISAR data sizes,
and where it breaks, before anyone buys hardware.

## 7. Limits

- **No NISAR data yet.** Every real number is C-band. Section 8 explains
  why.
- **Twelve sites, one year.** These are hand-picked case studies, and
  coherence comes from a single year (Dec 2019–Nov 2020). Twelve 1° tiles
  are not a sample of the world's forests.
- **Loss without a cause.** Hansen records that tree cover went, not why.
  Fire, storms (Eta and Iota in Honduras, November 2020), clearing and
  plantation harvest are all mixed in the 2020 class. The explanations in
  sections 4.8 and 4.20 are likely, not measured. GLAD's map of forest
  loss due to fire (Tyukavina et al. 2022) would separate fire from
  clearing once it is updated past 2019, but its server could not be
  reached from here.
- **Labels known after the fact.** Most recalls in section 4 set the
  threshold on forest that Hansen records as standing through 2023, which
  a monitor watching 2020 could not know. Section 4.42 shows that with
  last year's forest map instead, average recall at 1 % falls from 57 % to
  31 %, about what the no-label watch of section 4.19 finds. The labelled
  figures are what a monitor reaches when stable forest is checked for
  the current year. Section 4.44 shows that checking the top 1,024 labels
  gets most of the way back. But there the loss map stands in for the
  person checking, and a person checking cloudy optical images will miss
  some clearings, so its recalls are an upper limit. Section 4.45 covers a
  checker who misses partly cleared cells. Section 4.65 covers real 2020
  cloud, as Sentinel-2's scene classification marks it; thin cloud and
  haze that the classification misses are not counted.
- **Two maps, coarse images.** Section 4.51 finds that many false alarms
  sit where Hansen and WorldCover disagree. Section 4.76 checks them in
  Sentinel-2's 60 m scene class. Where it can see clearing, those cells
  read open about as often as real clearings. But in the Chiquitania, the
  Mosquitia, Petén and the Congo basin the scene class rarely reads even
  real clearings as open, so it cannot say which map is right there, and
  nothing below the canopy shows at all. The winter radar of section 4.53
  agrees with WorldCover on many of them; that is a third opinion, not a
  check. The causes of the hotspots in section 4.50 are not measured, and
  whether the same places raise false alarms every year needs a second
  year of radar.
- **Seasonal medians.** Each value is a median over a season's pairs,
  which is smoother than one pair. Detection from single pairs will be
  noisier.
- **Year of loss, not date.** Hansen gives the year Landsat first saw a
  loss, so the 2020 class mixes cells cleared before, during and after any
  one season.
- **Cells are not independent.** Coherence was estimated with windows of
  up to 7 × 7 cells, and clearings come in patches, so the cell counts
  overstate the number of independent samples. Section 4.32 measures the
  effect for the headline recalls and section 4.36 for the watch's four
  main design choices. The other sections give estimates without ranges,
  and a difference of a few points between them should not be read as a
  finding.
- **Partial clearing is measured, selective logging is not.** Section 4.4
  groups cells by the share Hansen records as lost, but Hansen maps only
  loss that removes the whole stand of trees, at 30 m. Damage that leaves
  the canopy partly standing is not in the labels at all.
- **A simple model for combining signals, three sites.** Sections 4.5 and
  4.6 use one logistic regression (a simple statistical model) on six
  seasonal values. Whether it carries over to a new forest is tested
  between three forests only.
- **Placeholder settings.** The built-in per-class τ and coherence
  ceilings in `decorrelation.py` are placeholders with no source, and the
  critical baseline is a placeholder value. Section 4.35 fits C-band
  replacements from the public data, but they hold only where gate 4
  passes, which for forest is northern (boreal) forest and leaf-off
  seasons. L-band values need NISAR stacks.

## 8. What is blocked, and what would unblock it

The NISAR and OPERA products need a NASA Earthdata sign-in, and the
servers that host them (`cmr.earthdata.nasa.gov`, ASF,
`urs.earthdata.nasa.gov`) could not be reached from the computer that
produced this paper. Hugging Face, Zenodo, the GLAD/UMD data server and
Microsoft Planetary Computer could not be reached either. Nor could the
free L-band sources that could test the section 6 prediction sooner:
UAVSAR at JPL, ALOS-2 at JAXA, and the ORNL DAAC. None of these was
replaced with made-up data.

The first real L-band result needs only Earthdata login details and a
computer that can reach those servers. `scripts/nisar_first_look.sh <site>`
does the rest on that computer (README, "Run it on real NISAR data"). It
finds 12-day NISAR GUNW pairs over one of the tiles studied here, builds
the stack, labels every cell with the same classes, and writes, pair by
pair, the L-band coherence of each class beside the C-band value and the
upper limit from the section 6 prediction (`understory-lband check`).
That tests the prediction directly. Its result will be tagged [REAL] here
when it exists.

## 9. Reproduce

```bash
uv sync
make public-coherence   # every [REAL] number here, a few minutes, no sign-in
make geometry-bench gain-bench priors-bench reference-bench injection-bench   # code checks only
make paper              # figures and Croissant metadata from the reports
```

## References

- CONAP (2021). Monitoreo de incendios Reserva de Biosfera Maya,
  temporada 2020. Consejo Nacional de Áreas Protegidas, Guatemala.
  https://conap.gob.gt/wp-content/uploads/2021/09/12.-Monitoreo-de-incendios-Reserva-de-Biosfera-Maya-temporada-2020.pdf
- Engert, J. E., et al. (2024). Ghost roads and the destruction of
  Asia-Pacific tropical forests. *Nature* 629, 370–375.
- European Space Agency. Copernicus Sentinel-2 Level-2A data, 2020,
  scene classification by Sen2Cor; read from Google Cloud's public
  data set gcp-public-data-sentinel-2.
- Hansen, M. C. et al. High-resolution global maps of 21st-century forest
  cover change. *Science* 342, 850–853 (2013). Data v1.11.
- Kellndorfer, J., Cartus, O., Lavalle, M. et al. Global seasonal
  Sentinel-1 interferometric coherence and backscatter data set.
  *Scientific Data* 9, 73 (2022).
- McSweeney, K., et al. (2014). Drug policy as conservation policy:
  narco-deforestation. *Science* 343, 489–490.
- NASA. NISAR mission requirements.
  https://science.nasa.gov/mission/nisar/mission-requirements
- Ramsar Sites Information Service. Parque Nacional Laguna del Tigre,
  site 488. https://rsis.ramsar.org/ris/488
- Sesnie, S. E., et al. (2017). A spatio-temporal analysis of forest loss
  related to cocaine trafficking in Central America. *Environmental
  Research Letters* 12, 054015.
- Tellman, B., et al. (2020). Illicit drivers of land use change:
  narcotrafficking and forest loss in Central America. *Global
  Environmental Change*, 63, 102092.
- Tyukavina, A., et al. (2022). Global trends of forest loss due to fire
  from 2001 to 2019. *Frontiers in Remote Sensing* 3, 825190.
- Zanaga, D. et al. ESA WorldCover 10 m 2020 v100 (2021).
  doi:10.5281/zenodo.5571936.
- Zebker, H. A. and Villasenor, J. Decorrelation in interferometric radar
  echoes. *IEEE Transactions on Geoscience and Remote Sensing* 30, 950–959
  (1992).
