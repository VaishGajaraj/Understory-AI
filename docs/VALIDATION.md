# Validation log

This file records each pass that checked the repo's claims against their
sources: what was rerun, what was checked, and what was changed. A claim
that fails a check is corrected or taken out, and the change is listed
here.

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
