# Validation log

This file records each pass that checked the repo's claims against their
sources: what was rerun, what was checked, and what was changed. A claim
that fails a check is corrected or taken out, and the change is listed
here.

## December 27, 2026, the clearing forecast's yardstick

Scope: a code review of the 12 study modules with the fewest unit tests
(listed in the pull request). Eleven held up; every number checked against its
result file matched. One had a real fault.

- **Section 4.40 measured 2020's clearing with a stricter rule than 2019's.**
  The forecast (2019) counted every forest cell at least half cleared that
  year. The yardstick it was compared with (2020) also left out any cell
  that lost more than a sliver in a later year, 2021-2023 included, because
  it reused the recall labels. Nobody forecasting in 2020 can know later
  loss, and the watch spends its budget on those cells too. Now both years
  use the 2019 rule. The recall labels are unchanged.
- **What moved:** the "Cleared in 2020" column rises 0.1-0.6 points at 11 of
  12 sites (Congo basin stays 0.2 %), and the best-case watch that knows 2020's
  own share finds 61 % of clearings on average at 1 %, not 59 %. Every
  number for the forecast itself (2019's share, recall and false alarms with
  it) is the same, because that rule did not change.
- **No conclusion changes.** Last year's share is still within half a point
  of 2020's at seven sites; Riau, Alberta, Pará and Petén still cleared more
  in 2020 and Georgia less.
- Not checked: two points the reviewer raised that need more data to settle.
  Section 4.57's slope classes start at 30° and 45°, close to the edges of
  Sentinel-1's normal viewing angles (about 29-46°), so at the one-pass
  sites (Central Kalimantan, Congo basin) some "tilted" cells may be flat
  forest at the edge of the picture. Section 4.62's "2020 loss" check uses a
  slightly looser forest rule than the share it is scored on. Neither was
  rerun.

## December 24, 2026, every study rerun

Scope: every step of `make public-coherence` (78 commands), which rewrites all
90 result files from the public data. The second review on December 23 reran
29 of them; this pass reran the rest as well and compared each file with the
saved copy, byte for byte.

- **88 of 90 files came out the same, byte for byte.**
- **Two did not, and both had missed the December 19 rerun that counts cells
  sitting exactly at the cut-off** (they were last rebuilt before that change):
  - `precision-forecast.json` (section 4.62): at 15 of 24 sites a count of
    alerts or false alarms moves by 1 or 2, and at two more only a forecast
    moves, by 0.01 of a percentage point. The largest change in a share is
    Georgia's real alerts, 67.50 % to 67.57 %. Every number the write-up prints
    from this file stays the same at the precision it prints.
  - `self-set-rates.json`: one cell, Alberta's labelled-watch catch rate at the
    0.1 % budget, moves from 53.12 % to 53.08 %. Section 4.39 prints it as 53 %, which
    stays right.
- **No sentence, table or conclusion changes.** Both files are rebuilt.
- One download from the loss-map server broke partway; that study was run
  again and finished normally.

## December 23, 2026, second full review

Scope: the whole repo, read again from scratch: open pull requests, core code,
studies, write-up, map pages. 29 studies were rerun from the public files, and
the headline numbers for all twelve sites (cells counted, how well coherence
separates clearing from forest, and the share of clearing found at 1 % false
alarms) were worked out again in new code that shares nothing with this repo.

- **The new code gave the same headline numbers** at all twelve sites, to four
  decimals.
- **26 of the 29 reruns gave the same file, byte for byte.** Three did not:
  `decay-signal`, `signal-choice` and `operating-points` had missed a rerun when
  the cut-off rule changed on December 19. They are now rerun. Most numbers move by
  under a point; the largest is 3.75. In section 4.34 the two halves now agree at
  four sites, not three, and the chosen set finds 60 %, not 59 %. No conclusion
  changes.
- **Gate 4 (section 4.35) changed.** It used too few radar samples ("looks"), 324
  instead of about 550, which put the lowest measurable coherence too high.
  Published: C-band forest fails at 10 of 12 sites. Corrected: it fails at 7 of
  12. Virginia, the Chiquitania and Georgia become marginal, and Sweden passes.
  Every wet tropical site still fails.
- **The EUDR pilot table and the plot screener changed.** They used a check made
  for a year with no loss map yet, which may flag only 1 % of all forest and so
  runs out of flags where more was cleared. They now set the cut-off on forest known
  to have stood. Clearing found goes from 28 % to 92 % in Pará, 12 % to 43 % in
  Riau, 48 % to 59 % in Central Kalimantan, 57 % to 60 % in the Congo basin, 52 % to
  79 % in the Chiquitania, 25 % to 40 % in the Mosquitia and 9 % to 19 % in Petén.
  Standing forest flagged goes from 0.2–0.9 % to 1 %. New result file:
  `plot-watch.json`.
- **The plot screener could not see loss after 2023.** It read the 2023 release of
  the loss map. It now reads the 2025 release.
- **Sentences that did not match their own tables were fixed:**
  - Section 4.27: partly cleared cells hold 28–51 % of the missed area at eleven
    sites, not "most" of it.
  - Section 4.17: the two-signal watch costs most in Riau (57 % to 43 %), not only
    in managed conifer.
  - Section 4.58: unconfirmed alerts are "still likely real" only in Riau, Petén
    and the Mosquitia. In the Congo basin 7 % are.
  - Section 4.57: it is standing forest on slopes that is flagged by mistake two to
    six times as often, which is not the same as an alert being that much more
    likely to be false.
  - Section 4.65: a clear image in every month for 10–23 % of cells does not mean
    that a month's wait finds an image only that often.
  - Section 4.62: the forecast is right at 19 of 23 tiles, and always guessing
    "mostly real" is right at 15.
  - Section 4.8: the Congo basin's fully cleared cells are found 25–27 % of the
    time from March to August, not 8 % in every season.
  - Section 4.3: subtracting each cell's winter value helps at none of the three
    sites, not "only in Pará" (AUC 0.94 against 0.97 without it).
  - Section 4.15: one of the three fixes does use known stable forest.
  - Finding 52: 38–87 % of strict false alarms, not always "most".
- **Sources that had moved on:** the fire-loss map now runs to 2025, so the Petén
  question in section 4.20 can be tested; the coherence windows are at most 7 × 7
  pixels of 40 m, about 3 × 3 of our cells; small timber firms follow the EUDR from
  30 December 2026; the EUDR is about forest turned into farmland, and its forest
  starts at 10 % canopy.
- **Only read, not rerun:** the other studies, and anything that needs NASA
  sign-in.

## December 19, 2026, alert maps

Scope: the twelve studies that draw alert maps. A map has to say yes or no
for each cell. These maps flagged only cells strictly above the cut-off
score, so cells exactly at the cut-off were never flagged, and the maps
flagged a little less forest than the stated rate (as low as 0.85 of it,
in the Congo basin at 0.3 %). Now a fixed random share of the tied cells
is flagged, so each map flags the stated share of stable forest, give or
take a few cells
(`thresholds.flag`; the draw is seeded, so a map is the same every run).
The five studies that set the cut-off with a different formula now use
the shared one. In the patch-size study the no-filter baseline now uses
the same rule; grouped maps still search for a cut-off at or just under
the rate. Rerun from the public sources: alert anatomy, miss anatomy,
patch filter, alert sorting, loss area, alert growing, clean-up choice,
label-free choice, tile alert rates, later clearing, dating lag,
false-alarm hotspots and hotspot cover, then the EUDR pilot report.

- **Most changes are a point or less** (for example, Oregon's share of
  2020 clearing found in section 4.27, 60 % → 62 %; Riau's share found
  where the land was not already open, 60 % → 61 %).
- **Patch size (section 4.24).** Oregon's gain from a 4-cell minimum,
  +7 → +5 points, and from an 8-cell minimum, +9 → +7; Riau's 4-cell gain
  +12 → +11. The conclusions hold.
- **Clean-up choice (sections 4.29, 4.30).** Choosing the step on the
  other half gains 3.9 points on average (was 4.1) and loses in 4 of 24
  trials (was 3), each by a point or less. Sweden's east half now does
  best with no step. The label-free rule gains 3.1 (was 3.2) and loses up
  to 10.9 points in Sweden (was 9.5). One sentence was wrong before this
  rerun: the 1.2-point average cost was over all 24 trials, not over the
  trials where the choice differs; it now reads 2.1 points over the 14
  trials where it differs.
- **Forest mask (section 4.38).** In the Congo basin the share of alerts
  on 2020 loss inside the mask at 0.1 % is 55 % (was 58 %), so it is now
  7 points above section 4.37's figure, not 10.
- **Dating lag (section 4.49).** The Congo basin's false alarms at 0.1 %,
  0.89× → 1.02× the target: the old map under-flagged there. Riau 1.61 →
  1.62 and 1.21 → 1.22.
- **False-alarm hotspots (section 4.50).** At 0.1 %, the Congo basin's
  false alarms fill more blocks (367 → 413 blocks hold half of them) and
  the highest false-alarm count rises 999 → 1,148, because the old map
  under-flagged there; Georgia 15 blocks at 2.1× → 14 at 2.4×; Petén 12 at
  5.0× → 13 at 4.8×; the range of blocks, 8–74 → 8–75. Other cells move by
  one block or 0.1×, some back to the values the previous entry moved.
- **Found before this rerun and fixed.** Section 4.22's row for forest in
  2000 with winter-open cells dropped said 7–40 % (Congo basin 96 %);
  the data say 6–40 % (95 %).
- **Wording fixed (section 4.51 and abstract finding 52).** The 4.51
  bullet now names the Chiquitania (80 % → 82 % and 63 % → 67 %), which
  "the other eight sites" left out; the abstract now says "the other ten
  sites", which is the count its 2.5-point limit covers.
- **EUDR pilot report.** Its table was regenerated: Oregon 55 % → 57 % and
  Alberta 75 % → 74 % in the last column.

## December 19, 2026, tied thresholds

Scope: the studies that set their 1 % threshold outside the shared
helpers. The base coherence study (sections 4.3–4.8), the backscatter
fusion and transfer studies, and the block bootstrap flagged only cells
strictly above the threshold. Coherence is stored in 0.01 steps, so many
stable-forest cells tie at the threshold, and those cells were never
flagged: the base study ran at as little as a sixth of its stated rate
against stable forest (0.17 times in the Congo basin at 0.1 %; Pará,
September–November at 1 %: 0.39 %), which understated coherence's recall
and overstated what the watches gain over it. Every threshold set at a rate
is now set by one module, `understory_core.thresholds`: the
threshold is the inverted-CDF quantile of the stable-forest sample, and
cells tied at it are counted in the share that makes the rate exactly
the target. A test checks that quantised scores run at the stated rate.
Rerun from the public sources (GSSIC coherence and backscatter, Hansen
loss year): the twelve per-site files, the cross-site summary, both
transfer studies, the repeat-interval study, the block bootstrap and the
finding ranges.

- **Detection (section 4.3).** Recall at 1 %: Pará 81 % → 86 %, Oregon
  69 % → 72 %, Virginia 62 % → 66 %; at 0.1 %: 62 %, 23 % → 26 %,
  21 % → 23 %. June–August recall, 39–51 % → 45–54 %. The column
  headers read "1 %" rather than "≤ 1 %", and the note that achieved
  rates sat under the target is replaced by the tie rule.
- **Partial clearing (section 4.4).** Every cell moves up 0–10 points
  (5–15 % cleared in Pará, 12 % → 19 %); a cell under half cleared is
  found 3 to 29 times more often than a stable-forest cell is flagged
  (was 4 to 50, measured against the lower rates actually run).
- **Fusion and transfer (sections 4.5, 4.6).** Pará's held-out coherence
  recall, east half, 77 % → 79 %; the threshold carried from Pará flags
  24 % of Oregon's stable forest (was 22 %). Other cells unchanged.
- **Twelve forests (section 4.8, abstract findings 3 and 4, results README).** Year-end
  recall moves up 0–5 points (Pará 81 % → 86 %, Alberta 70 % → 74 %,
  Congo basin 5 % → 6 %, Sweden unchanged at 53 %). Finding 3 reads
  66–86 % (was 62–81 %), and "half to four-fifths" where clearing is
  wholesale is now 53–86 %.
- **Repeat interval (section 4.31, finding 32, summary item 17).** The
  12-day column moves with section 4.8, so 6 days beats it by 7 points in
  Pará (was 10) and 24 days by 3 in Virginia (was 5); a 24-day pair finds 4–36 points
  less at eight sites (was 4–35 at nine), and τ's gain in Riau is 40 %
  against 30 % (was 28 %, also in section 4.33).
- **Block bootstrap (section 4.32, finding 33, summary item 18, the
  design rules and section 6).** Coherence columns move with section
  4.8; the watch's paired gain narrows in Pará (+4 to +13 → +4 to +8)
  and Chiquitania (+41 to +65 → +37 to +63). The same six gains and two
  losses exclude zero. Ranges from 9 km blocks are 2–17 times the naive
  ones (was 2–16), and the naive ranges would have called Alberta's gain
  and Central Kalimantan's loss real (was Virginia, Kalimantan and
  Alberta).
- **Finding ranges (section 4.36, findings 22 and 37, the design rules
  and section 6).** This study scores with the bootstrap helper and was
  missed by the previous entry's rerun; it now runs on the tie rule.
  Watch recalls move by up to 2 points (Mosquitia's coherence watch
  22 % → 24 %, Oregon's two-signal watch 60 % → 62 %). Two verdicts
  change. Adding coherence to a backscatter watch now holds at nine
  sites, not eight: the Congo basin's range is +0.5 to +4 (was 0 to +4).
  Watching every season is now a clear loss in Pará (−4 to −1) and
  Oregon (−6 to −3) as well as Sweden, and open at five sites, not
  seven, because year-end coherence, the baseline it is compared with,
  gained more from the tie rule than the watch did. A wrong single
  signal costs 6–46 points (was 7–47).
- **Still on a strict threshold.** Five map-making studies compare a
  near-continuous watch score with a linear quantile (alert sorting,
  loss area, clean-up choice's ring, alert growing, the patch filter),
  and seven take the shared threshold but draw their alert maps with a
  strict `>` (alert anatomy, dating lag, later clearing, false-alarm
  hotspots, hotspot cover, tile alert rates, miss anatomy), so their
  maps and false-alarm counts drop the tied share that their recall
  includes. Measured on these watch scores the rate falls short by at
  most 4 % of the target and recall by at most 0.04 points; they move
  onto the shared rule in the next pass (done: see "alert maps" above). The previous entry's list of
  eight is otherwise done.

## December 19, 2026, threshold review

Scope: how the studies set a threshold from a sample of stable forest.
The 1 % threshold was a linearly interpolated quantile, which on a small
sample sits between two values and flags more than the target (25 cells
at 1 %: 4 % flagged). It is now the inverted-CDF quantile, a value of the
sample, with ties at it counted in the share that gives the target
exactly. Every study that sets its threshold through `calibrate` or
`recall_at_rate` was rerun from the public sources (GSSIC coherence and
backscatter, Hansen loss year). Eight older modules still take a linear
quantile directly (the base coherence summary, alert sorting, loss area,
clean-up choice's ring, alert growing, the patch filter and fusion); they
move onto the shared rule, and are rerun, in the next pass.

- **Local calibration (section 4.11).** Patches spread over the tile may
  no longer overlap, so no cell counts twice, and a design that fits
  fewer than 20 of its 200 draws is left out rather than summarised.
  Georgia's 64-block design fit once and is out (eleven sites remain).
  Table cells that move: 60–100 scattered cells, 42–65 % → 41–65 % of
  draws within tolerance and a median of 0.7–1.3 % (was "about 1 %");
  230–400 cells, 76–90 % → 71–90 %; 64 small blocks, 3–100 % → 2–100 %
  and 1.0–3.5 % → 0.95–3.4 %, with 4,100–6,200 cells (was "about
  6,000"). The sentence on 64 blocks now states its measure: the median
  is above twice the target at five of the eleven sites.
- **Labelling budget (section 4.41).** Split-sample rows move: 250 cells
  at 1 %, 62–79 % → 73–85 % within a factor of two, recall 32 % → 29 %;
  1,000 cells at 0.1 %, 71–81 % → 74–84 %, recall 13 % → 11 % (also in
  the text and the design-rules table); 4,000 cells at 0.03 %, recall 10 % → 9 %; 16,000 cells at
  0.03 %, same cells 70–82 % → 75–88 % and 1.4–1.7 → 1.3–1.5 times the
  target, split 77–88 % → 79–91 %, recall 26 % / 18 % → 25 % / 17 %.
  The conclusions are unchanged.
- **Edge threshold.** The by-distance false-alarm rate is measured; it
  equals the target when every distance band has enough stable forest
  for its own threshold, as at all twelve sites. A site with no 2020
  clearing would report both recalls as null, and every band now carries
  `band_recall` (null when it has no clearing or no threshold of its own).
- **Tile alert rates (section 4.38).** Oregon's masked share at 0.1 %,
  75 % → 76 %; Alberta's clearings found with the mask at 0.1 %, 37 % →
  36 % (and "37–78 %" → "36–78 %" in the text).
- **False-alarm hotspots (section 4.50).** 1 km blocks holding half the
  1 % false alarms: Central Kalimantan 403 → 402, Congo basin 1,682 →
  1,683; Sweden's crowding 5.2× → 5.1×; the false-alarm range 730–11,489
  → 730–11,487.
- **Hotspot cover (section 4.51).** Pará's 0.1 % false alarms on cells
  WorldCover calls open, 16 % → 15 %.
- **Checker quality (section 4.45).** Seven sites move by a point in the
  half or three-quarters columns; mean recall at 0.1 % for the quarter
  and half checkers, 32 % → 31 % and 30 % → 29 %. The sentence on where
  the checker loses most was already off before the rerun (it gave Pará
  15 points, said 14 in the data, missed Virginia's 10 and put the Congo
  basin's 5 points at 2 or less); it now reads Pará, Virginia and Riau
  14, 10 and 8 points, and Oregon, Petén, Georgia, Sweden and the
  Mosquitia about 2 or less.
- **Cloud audit (section 4.65).** The quarter-checker's recall at 0.1 %
  with and without real cloud: Pará 67 % → 66 %, Central Kalimantan 34 %
  → 33 % (both columns). Alberta's cloud cost is now 0.47 points, still
  "at most half a point".
- **Label audit (section 4.44, findings 45 and 46).** Eight sites move
  by a point; mean recall at 0.1 % with the top 1,024 checked, 32 % →
  31 %, false alarms 0.7–1.3 → 0.7–1.2 times the target, and checking
  only the 16 cells above the threshold, 10 % → 9 %. Separately, the
  text gave clean-label recall at 1 % as 57 %; the file says 56 % before
  and after the rerun, as section 4.45 does, and it now reads 56 %.
- **EU pilot report.** Regenerated from the results: Riau's found
  clearing with no clear image by 31 December, 23 % → 22 % (also in the
  report's text).
- **Figures.** Six embedded figures move by under a pixel and are
  redrawn from the results (`real-alert-share`, `real-operating-points`,
  `real-label-timing`, `real-dating-lag`, `real-label-audit`,
  `real-two-signal`).
- **Studies that reach the helpers through the season watch.** A call
  trace found 30 more studies that use the shared threshold helpers,
  most through section 4.19's no-label watch; all were rerun. Cells that
  move: forecast budget (section 4.40), Sweden 46 % → 45 %; woodland
  watch (section 4.56), the Mosquitia's woodland recall 9 % → 8 %, the
  Congo basin's woodland false alarms 1.1 % → 0.7 % (1,003 woodland
  cells), and mean woodland recall 17 % → 16 % (also in the design-rules
  table); optical wait (section 4.66), alert counts in Riau, Central
  Kalimantan and Petén each one lower; false-alarm looks (section 4.76),
  six false-alarm counts one or two lower and Central Kalimantan's tree-
  cover share reading open 1.2 % → 1.1 %; next-year look, Riau's hidden
  alerts 472 → 471 (section 4.71); mask label check (section 4.55), Virginia with 50
  clearings 82 % → 83 %; terrain watch (section 4.57), Riau's recall
  change −0.1 → 0.0 points and the Congo basin's per-class ratio away
  from the radar 1.1× → 1.2×; decay grade at new sites (section 4.60), Mississippi's
  alerts on clearing 2,109 → 2,108, the Chaco's false alarms 275 → 274
  and Côte d'Ivoire's alerts 8 → 7 (also in the text).
  New-sites watch (section 4.61) and edge watch (section 4.63): eastern
  Madagascar's recall 8 % → 7 % (7.5 % → 7.45 %), also in the text; the
  Congo basin's recall with as few alerts as the zone, 29 % → 28 %.
  Later clearing (section 4.48), from the first rerun above but caught
  only in the second pass over the text: Alberta's distance-matched ratio
  at 0.1 %, 9.9× → 9.8× (and in the text), flagged-forest ranges
  1,786–12,066 → 1,785–12,064 and 177–1,256 → 177–1,253 (also in section
  4.49's text). Hidden alerts (section 4.67): Riau's hidden alerts 377 →
  376. Grade versus budget (section 4.64): Georgia's cut-budget recall
  12.52 % → 12.5 %, which prints as 12 %, not 13 %; Côte d'Ivoire's
  alerts 12, 6 and 5 → 10, 5 and 5, so its two matched runs now send the
  same number and it leaves the list of tiles where they differ. The checked-alerts study (section 4.70)
  resamples the alerts, so one alert more or fewer redraws its samples:
  Oregon, Central Kalimantan, the Congo basin, Georgia, the Mosquitia and
  Petén move by up to 5 points, the largest loss with 100 checks is
  0.009 (was 0.010), and prediction (b) now holds at all twelve sites
  (the Congo basin was 0.0103, now 0.009). Prediction (a) still holds at
  four of seven sites.
- **Unchanged or below the published precision.** Two-signal watch (8
  values at the 4th decimal), line reading (1), sequential calibration,
  held-out, two-signal held-out, standing labels, distant labels,
  self-set rates, season watch, signal choice, operating points, alert
  anatomy, miss anatomy, clean-up choice, dating lag's generated table
  (section 4.49, still in sync), matched calibration, two-signal
  sequential, confirm watch, agreed-forest watch, radar forest mask, mask
  warning, scene check, combined grade, optical labels, disputed clearing,
  optical-label sensitivity, season window, clearing patches, clearing
  timing, radar contrast and patch cover.
- **Older cells corrected on the way.** Two cells were off before the
  rerun and are fixed: Riau's alert rate on agreed clearing in section
  4.74, 36 % → 35 % (the file gave 35.5 % before and 35.4 % now), and the
  bound in section 4.63's note, "within 8 points" → "within 9 points"
  (Finland's gap is 8.2), along with the earlier 57 % → 56 % in section
  4.44 and the woodland mean in finding 57.
- **Flag maps and ties.** Studies that map flags use `score > threshold`,
  which leaves out cells tied at the threshold, while recall counts a
  share of them. Measured on the real scores, the gap is at most 4 % of
  the target rate (Petén at 0.1 %) and 0.04 points of recall; a shared
  tie rule is the next change.

## December 19, 2026, code review of the study modules

Scope: the code behind the clearing-patch, later-clearing and dating-lag
studies, and the inputs every study reads. Each study whose method
changed was rerun from the public sources (GSSIC coherence, Hansen loss
year), and its results file and write-up were brought in line.

- **Clearing patches.** A patch's distance to earlier loss now ignores
  that patch's own cells, which can carry up to 10 % loss from other
  years; loss under a neighbouring patch still counts. Large patches
  within 2 cells of earlier loss: 1,104 → 1,097 of 1,141; more than 2 and
  up to 10 cells: 37 → 44; over 10 cells: still none. Prediction (b)
  stays untestable at Petén and Mosquitia; (a) and (c) are unchanged.
  `docs/CLEARING_PATCHES.md` is corrected.
- **Later clearing.** Distance bands are renamed to say what they hold
  ("up to 2 cells", "over 2 to 10 cells"); cells with missing prior-loss
  values now count as lost for distance, as in the forest mask. Every
  value in `later-clearing.json` is unchanged.
- **Dating lag.** Under the lag rule, the alerts it counts as hits now
  leave the negatives as well; a new class holds cells cut only when 2021
  and 2022-2023 are added together (at most 1.7 % of false alarms, inside
  "other later loss"). Section 4.49's table is now written from
  `dating-lag.json` by `understory-dating-lag` and checked by a test, not
  kept by hand. Two cells move: Pará at 1 % with the rule, 1.26× → 1.27×
  (the rerun), and Mosquitia's fall share at 0.1 %, "1 %" → "0.5 %" (the
  hand-kept cell had rounded 0.55 % up, unlike its neighbours). The
  figure is unchanged.
- **Inputs.** All 14 coherence layers the repeat-interval study reports
  missing answer 404 on the archive, and every local Sentinel-2 cloud and
  scene cache holds every product the archive lists for its site, year
  and months, so no study lost data to a network failure. Three NaN
  values in `edge-threshold.json` and `local-calibration.json` (bands
  with no cells) are now null.

## December 17, 2026, second pass

Scope: the whitepaper (`docs/WHITEPAPER.md`), the root `README.md`, and
the descriptions of pull requests 119, 120 and 121.

### Reruns from the public sources

The three newest studies were rerun from scratch on real data: GSSIC
Sentinel-1 coherence and ESA WorldCover 2020 read fresh from their public
buckets, Hansen GFC v1.11 read fresh from Google Cloud Storage, and the
Sentinel-2 L2A scene classes from the cache built from Google's public
archive in the first pass. Each wrote a results file byte for byte
identical to the committed one.

| Study | Command | Result |
|---|---|---|
| Optical labels (section 4.73) | `understory-optical-labels` | identical |
| Disputed clearing (section 4.74) | `understory-disputed-clearing` | identical |
| Label sensitivity (section 4.75) | `understory-optical-label-sensitivity` | identical |

### Numbers checked against their results files

- **Sections 4.73–4.75:** every number in the three tables and their
  bullet points was recomputed from `optical-labels.json`,
  `disputed-clearing.json` and `optical-label-sensitivity.json`. Two were
  wrong and one sentence was unclear:
  - 4.73 called the nine sites other than the Mosquitia, Petén and the
    Congo basin "outside the wet tropics", but Pará, Riau and Central
    Kalimantan are among them. Now "the other nine sites".
  - 4.73 said 15–55 % of alerts on optically stable forest are Hansen
    clearing. The Congo basin's share is 9 %, so the range is now 9–55 %.
  - 4.75's narrowing median gap (48 to 36 points) holds for the majority
    rule only, and now says so.
- **Abstract, findings, lessons, sections 6 and 7:** about 135 numbers
  were traced to their results files and recomputed. About 122 matched.
  These were corrected:
  - The two-signal watch's mean recall at 1 % false alarms is 56.5 %
    (`two-signal-watch.json`, `operating-points.json`), not 57 %. It was
    rounded up in six places; it now reads 56 % everywhere, as finding 34
    already did.
  - The borrowed-threshold coherence watch's mean recall is 51.5 %
    (`two-signal-held-out.json`), not 52 %, in finding 18 and section
    4.18.
  - Finding 34: adding the decay time costs 1–3 points at five sites
    (the Congo basin, the Chiquitania, Alberta, the Mosquitia and Petén),
    not four (`decay-signal.json`).
  - Finding 11 and section 4.11: a 200 km² calibration block gives three
    or more times the target at only three of the nine sites large
    enough to test it. Both now give the measured range: 1.8 to 11 times
    at seven of nine (`local-calibration.json`).
  - Finding 38: the 86 % share of alerts on clearing at 0.1 % is the
    median over all twelve sites, not over the seven that hold their
    recall, and the managed conifer and Central American sites keep
    17–40 % of their recall, not 17–32 % (Georgia keeps 40 %,
    `operating-points.json`).
  - Finding 71 and section 4.70: Riau's mean loss with 25 checked alerts
    is 0.0154, so 0.015, not 0.016 (`grade-choice.json`, a value left
    stale by the first pass's rebuild).
  - Finding 26: the area under the curve range now names the Congo basin
    (0.56), and "keeps no larger a share" became "keeps within 4 points",
    because the fitted score keeps up to 4 points more in Pará
    (`alert-sorting.json`).
  - Finding 12: the edge threshold changes recall by up to 1.3 points at
    the other five sites, so "no more" became "under 1.5 points"
    (`edge-threshold.json`).
  - Abstract finding 5 and section 6: "a model using both is never worse"
    overstated section 4.5, which says the combined model is highest or
    within half a point. Both now say that.
  - Finding 52: the agreed-forest threshold moves the other eight sites by
    up to 2.5 points (the Chiquitania), not 2 (`hotspot-cover.json`).
  - Finding 55: the −0.06 rank correlation is against how rich the
    dropped cells are in 2020 clearings, and now says so
    (`mask-warning.json`).
  - Finding 41: the no-label watch's 57 % now sits beside the labelled
    watch's 56 %, not "as with labels".
- **Not traced to a results file:** the 1.1–3.7 % matching budget in
  finding 40 appears only in section 4.39's table; lesson 21's
  "5,000-day" decay times describe an earlier, since-fixed fit and are
  history, not a current result; lesson 29's "up to a tenth" was not
  reconciled. None is used by a later result.

### Citations

All 14 references exist and their details match the publisher, journal
or data-set pages. Five sentences said more than their source, and were
corrected:

- Engert et al. 2024 (two places): 92 % of mapped loss came after or
  alongside nearby road building, so "almost always came before" became
  "came before or alongside most".
- Tyukavina et al. 2022 (two places): the fire-loss map covers
  2001–2019, so both sentences now say it needs an update to test 2020.
- ESA Sen2Cor: the scene classification is written at 20 m; we read its
  60 m copy.
- McSweeney et al. 2014: the sources we could read say farmland or
  pasture, not cattle pasture; the sentence now also cites Tellman et al.
  2020.
- Tellman et al. 2020: added the missing volume number, 63.

### Synthetic data

Every results file under `results/public-coherence/` names its public
sources, and none uses synthetic or simulated data. The two sections that
once rested on simulated cloud (4.46 and 4.47) stay marked as taken out.
Synthetic scenes remain only in the code's own tests and toy benchmark,
which report `SYNTHETIC` and cannot pass a kill criterion. The README's
summary of what is measured, which still described a single real result,
now says the whitepaper holds 73 real-data studies.

### Pull request descriptions

The descriptions of pull requests 119, 120 and 121 were checked against
the same results files. Their numbers match.

## December 17, 2026, first pass

Recorded in `CHANGELOG.md` under "Validation pass" (pull request 118):
five studies and two core sites rerun with identical results, a
Sentinel-2 merge-order bug fixed, and four citation sentences corrected.
