# Sudan aid ledger

One reconciled table of US foreign-aid awards for Sudan, FY2015 to FY2026, built from
the three public places the US government reports them. The same award is written
differently in each, and none of them shares a key with the others, so the work is
matching records that have no common id and saying, in dollars, how much of each
source the other two confirm.

This is version 0: the pipeline runs end to end and is tested on synthetic sample
files. It has not yet been run on the real data (see "What is left").

## The sources

| Source | What it is | Grain | Years | How it is fetched |
|---|---|---|---|---|
| USAspending.gov | Prime awards from FPDS (contracts) and FABS (grants, cooperative agreements) | One row per transaction, summed to one record per award | FY2008 to now | Bulk download API, filtered to USAID and State, place of performance Sudan |
| ForeignAssistance.gov | The State/USAID foreign-aid dataset | Obligations and disbursements per activity per fiscal year, summed to one record per activity and partner | Stops after FY2024 | Complete dataset CSV; the live site first, then the community mirror |
| IATI | USAID's activity file for Sudan on the IATI Registry | One record per activity | Varies | Registry package `usaid-sd` |

All three are US government work and in the public domain. Each fetch records the
source URL and licence note in `data/raw/fetch_log.csv`, and every raw file is hashed
into `data/raw/MANIFEST.csv` with its size and UTC capture time, so anyone can check
the ledger was rebuilt from exactly the same bytes (`aid-ledger verify`).

## Running it

Python 3.11 or newer. Standard library only, nothing to install.

```bash
cd aid-ledger
python -m pip install -e .          # optional; gives the `aid-ledger` command
aid-ledger fetch                    # or: PYTHONPATH=src python -m aid_ledger fetch
aid-ledger all                      # build, profile, match, ledger
aid-ledger sample                   # 200 pairs to hand-label
aid-ledger evaluate                 # precision and recall from the labels
```

`fetch` downloads into `data/raw/<source>/`. If an endpoint has moved or a network
blocks it, download the file by hand into the same folder and run `aid-ledger
manifest`; every later step reads whatever is in `data/raw/`. Files can be CSV, zip
of CSVs, or (IATI) XML. `data/` is git-ignored: the raw files are large, and the
manifest is what gets published.

Tests: `uv run --extra dev pytest` (or `PYTHONPATH=src pytest`) from `aid-ledger/`.

## Outputs (in `data/derived/`)

- `records.csv`: every source loaded into one schema, one row per award per source.
- `profile.md`: per source, records, dollars, fiscal years, partners, redacted share,
  and the shapes of the award numbers. Read this first on new data.
- `pairs.csv`: every candidate pair the matcher scored, with its comparison levels,
  match probability and band.
- `ledger.csv`: one row per award after linking, with each source's obligated and
  disbursed dollars side by side and whether the sources agree.
- `partners.csv`: one row per canonical partner, its dollars in each source and the
  raw name variants seen.
- `reconciliation.md`: the dollar shares described under "The number".

### `records.csv` schema

| Column | Meaning |
|---|---|
| `source` | `usaspending`, `fagov` or `iati` |
| `record_id` | Unique within the source: award unique key, activity id plus partner, or IATI identifier |
| `award_id_raw` | The award number as the source writes it |
| `award_key` | The award number normalised for comparison (uppercase, no punctuation, IATI `US-GOV-1-` prefix removed); empty when there is no usable number |
| `alt_keys` | Other normalised ids for the same award (parent award, URI), `|`-separated |
| `agency` | Awarding or managing agency |
| `partner_raw` | Implementing partner as written; empty when redacted |
| `partner` | Canonical partner name after normalisation and the alias table |
| `partner_uei` | Unique Entity ID where the source has one (USAspending) |
| `redacted` | The government withheld the partner |
| `title` | Award or activity description |
| `start`, `end` | Period of performance, ISO dates |
| `fy_first`, `fy_last` | First and last fiscal year with money on the record |
| `obligated`, `disbursed` | Current US dollars. USAspending has obligations only |
| `n_transactions` | Source rows summed into the record |
| `raw_file` | Which raw file it came from |

## Matching

The matcher is Fellegi-Sunter record linkage, the standard method for linking
records with no shared key.

1. **Blocking.** Only plausible pairs are compared: records that share an award key
   or its first six characters, or whose partner names share their first two
   significant words (or the same UEI) with fiscal years within one year of each other.
2. **Comparison.** Each pair is compared on four things, each landing on a level:
   award id (exact, close, none), partner (same, similar, different), obligated
   amount (within 10%, within 50%, far, missing) and dates (start within 90 days,
   overlapping years, apart). "Close" ids are one character apart or one contains the
   other, which catches a task order that embeds its parent award.
3. **Scoring.** Each level has m, the chance of seeing it if the pair is the same
   award, and u, the chance if it is not. The pair's weight is the sum of log2(m/u);
   with the prior this gives a match probability.
4. **Bands.** Probability at least 0.90 is accepted, 0.50 to 0.90 goes to review,
   below 0.50 is rejected. Accepted pairs are linked one-to-one per pair of sources,
   best first; pairs with exactly the same award number may link many-to-one, since
   one award can be reported as several activities.
5. **Ledger.** Linked records are joined across all three sources into one ledger
   row per award.

Every threshold and every m and u lives in `config/sudan.toml`, not in code. The
starting values are informed guesses; the hand labels are how they get re-estimated.
Partner aliases (UNICEF, WFP, IOM and so on) are in `config/partner_aliases.csv`.

## The number

Two numbers, both written up with the data:

1. **Matcher precision and recall** on 200 hand-labelled pairs. `aid-ledger sample`
   draws them stratified by band (35% accept, 40% review, 25% reject) so the
   uncertain middle is well covered, and records each pair's sampling weight.
   `aid-ledger evaluate` weights the labels back, so the estimates describe all
   candidate pairs, not just the sample. Label each row `match`, `no` or `unsure`.
2. **Share of Sudan obligation dollars that reconcile:** for each source, the share
   of its obligated dollars on awards found in another source whose amounts agree
   within 10%. It is reported for all years and for the common window that every
   source covers, so a FY2026 USAspending award is not counted as missing from
   ForeignAssistance.gov, which stops at FY2024.

Recall is measured among pairs that blocking proposed. A true match that blocking
never proposed (different partner spelling, no shared id) is invisible to it; the
"only here" dollars in `reconciliation.md` are where to look for those.

## Rules

These come from the project plan and hold for every change:

- Organisations only. No individual people, no staff names, no beneficiary data.
- Rows the government redacted for security stay redacted. The loaders blank the
  partner name, UEI and anything derived from it, and redacted records are never
  matched, because a match would reveal the withheld name through another source.
  Never publish names of local sub-partners in Sudan that are not already in a US
  government source.
- A mismatch means the records disagree, never that money was misused. The
  reconciliation report says so at the top.
- Every raw file is hashed with its capture time and source URL, and each dataset's
  licence is recorded.

## Assumptions not yet checked on real files

The sandbox this was built in could not reach the data sites, so these come from the
sources' documentation and need a look on the first real run:

- The USAspending bulk download request shape (agency names, the place of
  performance filter) and the column names in its CSVs. The loader stops with a clear
  error listing the columns it saw if the layout is different.
- The ForeignAssistance.gov column names (`Activity Project Number`, `Current Dollar
  Amount`, `Transaction Type Name`) and that `Activity Project Number` carries the
  award number for most USAID rows.
- That USAID's IATI identifiers end in the award number, and that the Sudan file is
  registry package `usaid-sd`.
- Which strings each source uses for a redacted partner (`names.REDACTED_MARKERS`).

## What is left

- Pull the real data, check the manifest, and read `profile.md` for surprises.
- Fix whatever the real column names and id formats turn out to be.
- Hand-label the 200 pairs and re-estimate m and u from them.
- An LLM adjudicator for the review band, then the chart and the write-up.
