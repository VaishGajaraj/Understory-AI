# Governance and use rules

**Version 0.1.0.** Rules get version numbers, like the method, because unwritten rules slip.

## What this project is for

Understory looks for **physical changes to the ground and plants**, such as logging roads, mining pits and clearings. It helps protect forests: charities and indigenous groups watching their land, law enforcement, checks on carbon credits, and evidence for laws such as the EU Deforestation Regulation (EUDR), which bans selling goods grown on cleared forest land. It does not, on its own, meet any legal requirement. It is a civilian project. Military uses are out of scope for this repository, its partners and its public messages. A separate planning note exists only at [docs/WORKING_DEFENSE.md](WORKING_DEFENSE.md); see also [docs/WORKING_OPEN.md](WORKING_OPEN.md) §10.

## Rules, in force from the first release

1. **Ground, not people.** The method detects changes to the ground surface. The project does not build, accept or tune features for finding or tracking people. The satellite returns only every 12 days, so physics already limits it to infrastructure and patterns. Policy keeps it that way.
2. **Careful by default.** The alert feeds we release use a high threshold (the cut-off score above which a spot is flagged). A short list a partner can act on beats a complete map that wastes their field trips. A false alarm costs someone a boat trip.
3. **Always honest about uncertainty.** Every detection has a confidence score. Every benchmark (standard test) reports calibration error (how far scores are from how often the method is right) next to precision (the share of flags that are real). Calibration has not been measured on real data yet, so no score is a true probability until it has. Overconfidence is a bug as serious as a missed detection.
4. **Sensitive locations.** If an exact location could endanger field checkers, reveal community patrol routes, or warn people under active enforcement, it is blurred or held back, as agreed with the partner (`location_precision: coarsened` in the label schema). Partners decide; the project leans toward caution.
5. **Consent for case studies.** No partner's checking work, land or operating details are published without their clear consent.
6. **Negative results get published.** If the benchmark fails its kill criteria (pass/fail tests set in advance), the analysis of why still gets published. The project's credibility is its honesty, not its numbers.

## Label library governance

The label library (forest-change events that people have checked and labelled) is the project's most important asset. It has its own review standard: see [packages/understory-labels/CONTRIBUTING.md](../packages/understory-labels/CONTRIBUTING.md). Choices about what counts as confirmed, and what evidence is enough, go in public issues, even while there is only one maintainer.

## Decision-making

One maintainer. Decisions are made in public GitHub issues. This document changes by pull request, with the reasoning in the pull request description, and the version number goes up.
