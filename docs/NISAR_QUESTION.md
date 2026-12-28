# The narrowed question: does NISAR see tropical clearing that Sentinel-1 misses?

Written Dec 28, 2026. Every number below comes from a public source named beside it or from a result file in this repository.

## Why the question changed

Understory started as "use radar coherence to catch forest clearing". Coherence measures how alike two radar images of the same spot are. Standing forest changes between passes, so its coherence is low; bare ground stays similar, so a fresh clearing often shows a rise.

In September 2026 a European Commission team (JRC) published that method for Sentinel-1, the European C-band radar ([Ceccherini et al., *Remote Sensing* 18(19):3338](https://doi.org/10.3390/rs18193338)). They ran it over all of Estonia, 2017 to 2023, checked it against airborne lidar and 1,184 checked sample plots, and found:

- About 77 to 78 % of what it flagged was real clearing.
- It found about 41 % of real clearing.
- They call it "not suitable as a standalone national tree cover loss map", only a "conservative alert layer".

Understory's own C-band studies agree. So "C-band coherence works" is no longer new, and it is weak. What the paper did not test: the tropics, and L-band. NISAR is a NASA and Indian radar launched in 2025 that uses L-band, a wavelength about four times longer than Sentinel-1's. Longer waves pass deeper into the canopy and change less from week to week. Nobody has published whether that rescues coherence over tropical forest.

So Understory narrows to one question: **over tropical forest, does NISAR L-band coherence catch clearing that C-band misses, and does it beat NASA's own planned method, which uses radar brightness instead?**

## Step 1: the goal

- **The goal beyond the goal.** A result that other people can rerun and check, published as a preprint and sent to a journal, that the NISAR community can use. It also builds a public record of real Earth-observation work.
- **The real constraint.** Time, not ideas. Understory is a side project. NASA's Earthdata archive is blocked from where I work, so any NISAR run needs your login on your machine. And the paper above means a C-band result can't carry the project anymore.
- **Is this the best route?** Yes, with one change. Redoing the C-band study would repeat published work. Building only a coherence detector for NISAR would leave the obvious question unanswered: does it beat brightness? So the plan compares the two head to head.

## Step 2: the four questions

1. **What would a top researcher in this field do that you are not asking for?** Decide the comparison before looking at the answer: coherence against NASA's brightness method, same places, same dates, same answer key. Use an answer key built from a random sample of checked plots rather than another satellite map. Report error bars. And measure the instrument's own noise before blaming the forest.
2. **What raw material would they start from?** The NISAR files themselves: GUNW (coherence between two passes) and GCOV (brightness) granules for the same tracks. NASA's catalog listed 140 GUNW files from Oct 28, 2025 and 163,672 provisional GCOV files when I checked. For C-band, the GSSIC global coherence tiles (Kellndorfer et al. 2022, [Sci Data 9:73](https://doi.org/10.1038/s41597-022-01189-6)), which this repo already reads. **What you still need to give:** one run of `scripts/nisar_first_look.sh` with your Earthdata login.
3. **What methods and tools?**
   - The math of zero coherence: with L looks, pure noise still reads above zero, with a median of √(1 − 2^(−1/(L−1))).
   - NASA's brightness change test, from the NISAR science team's open [NISAR_Disturbance](https://github.com/NISAR-Science-Algorithms/NISAR_Disturbance) code (its two-date demo notebook): compare HV brightness from two GCOV dates, flag 20 m pixels whose change index falls below −0.3, then call a one-hectare cell disturbed when at least 5 of its 25 pixels are flagged. ASF's [NISAR Cookbook](https://github.com/ASFOpenSARlab/NISAR_Cookbook) shows how to open the files.
   - Area estimates from a random sample of checked plots (Olofsson et al. 2014, *Remote Sensing of Environment* 148:42–57).
   - **Borrowed from radio astronomy:** before reading a faint source, point the telescope at blank sky to measure the receiver's noise. Here the blank sky is open water, which a radar always sees as fully changed. That is the study below.
4. **What, other than us, would show the result is right?** Brazil's official clearing maps (PRODES and DETER, from INPE) for the Pará site; a second person checking a random sample of plots on optical images; peer review; and the validation ladder used by the international satellite agencies (CEOS Land Product Validation, where Stage 1 means checked at fewer than 30 sites and Stage 2 means more than 30 sites spread across the world and peer reviewed).

## Step 3: the rewritten prompt

> Over tropical forest, measure whether NISAR L-band coherence catches 2026 clearings that Sentinel-1 C-band coherence misses, and whether it beats NASA's HV brightness method (its open NISAR_Disturbance code) on the same places and dates. Before reading any forest signal, measure each instrument's noise floor over open water. Use only public data. Score both methods against one answer key, a random sample of plots checked on optical images, plus Brazil's PRODES/DETER maps for Pará. Report found share, false-alarm share and error bars per site. Say which sites fall below the noise floor. Aim for CEOS Stage 1. Name what is unknown instead of guessing.

## Step 4, part one: how much of C-band's weak showing is the instrument?

Tool: `understory-coherence-floor` (`packages/understory-core/src/understory_core/coherence_floor.py`). Result: `results/public-coherence/coherence-floor.json`. Data: GSSIC 12-day coherence for Dec 2019 to Nov 2020, and the Hansen Global Forest Change v1.11 water mask and loss years.

**The floor.** Open water decorrelates completely between passes, so what the radar reads there is the instrument's floor. Only 4 of the 12 sites hold enough open water inside their box (Oregon, Alberta, Sweden, Honduras); winter ice was dropped. Pooled over 753,292 water cells in 14 site-seasons:

- Median 0.031, 95th percentile 0.051.
- That median implies about 530 to 710 looks, inside the 324 to 1,764 that the GSSIC paper gives. The paper also reports water at about 0.03. So the floor is what the estimator should give for pure noise.

**Forest against the floor.** Share of stable forest no higher than the floor (spring to fall, 2020), and share of 2020 clearings that never rose above it in any of those three seasons:

| Site | Forest at the floor | Clearings never above it |
|---|---|---|
| Amazon, Pará | 84–94 % | 4.2 % |
| Sumatra, Riau | 88–90 % | 7.0 % |
| Central Kalimantan | 69–73 % | 3.7 % |
| Congo Basin | 86–91 % | 26.5 % |
| Guatemala, Petén | 80–92 % | 26.3 % |
| Honduras, Moskitia | 56–60 % | 4.5 % |
| Bolivia, Chiquitania | 19–61 % | 0.2 % |
| Oregon Coast Range | 39–55 % | 0.3 % |
| Eastern woodland (US) | 8–65 % | 0.05 % |
| Georgia pine | 8–40 % | 0.3 % |
| Alberta boreal | 3–27 % | 0 % |
| Sweden boreal | 2–11 % | 0 % |

**What it means.** The floor is low, about 0.03, because GSSIC averages hundreds of samples. So the instrument is not what hides tropical clearing. The tropical forest itself reads as pure noise after 12 days at C-band: 70 to 94 % of it sits at the floor. Most clearings still rise above that, so C-band can see them, but only against a forest with no signal left. In the Congo and Petén, a quarter of 2020 clearings never rose above the floor at all. This is a physics limit of C-band over tropical forest, not a measurement limit. It is the gap L-band might close, and it is why the NISAR comparison is worth running.

## What is not known

- No tropical site had enough open water in its box, so the tropical floor is assumed equal to the floor measured elsewhere. GSSIC's averaging window adapts from place to place, so the number of looks over Amazon forest may differ from that over Swedish lakes.
- Hansen labels mark the year of loss, not the month, so some "2020 clearings" were cut after the radar dates they are compared with.
- Nothing here measures NISAR. The L-band result waits on the run with your login.
- NASA's GUNW archive is still thin (140 files when checked), so early runs may cover only some sites.

## Next steps

1. Run `scripts/nisar_first_look.sh` with your Earthdata login on the Pará site (the GUNW coherence stack and the C-band comparison already exist in `lband_check.py`).
2. Add NASA's HV brightness baseline beside it (the −0.3 change index and the 5-of-25 rule above), using the GCOV reader in `l2_products.py`.
3. Draw a random sample of plots in Pará, check them on optical images, and add PRODES/DETER as a second answer key.
4. Score both methods with error bars, then widen to the other tropical sites as the archive fills.
