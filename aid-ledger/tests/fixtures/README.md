# Synthetic test fixtures

Everything in `raw/` is invented for the tests. The award numbers, amounts and dates
are not real and must not be read as data about Sudan. Column names follow each
source's published layout so the loaders are exercised as they will be on real files.

Organisations only. The two redacted rows stand for awards the government withheld;
the tests check that they are never matched to anything.

What each award is meant to test:

| Award | USAspending | FA.gov | IATI | Tests |
|---|---|---|---|---|
| 72099919IO00001 | 2 transactions + 1 duplicate row | yes | yes, US-GOV-1- prefix, "UNICEF" | three-way match by id and alias |
| 72099920C00002 | contract | yes, hyphenated id, $3M vs $5M | no | id match with a dollar disagreement |
| 72099921CA00003 | grant to Sahel Water Partners | no id, same partner and dates | no | match on partner, amount and dates |
| 72099917IO00009 | no | UNICEF, FY2017 | no | decoy: same partner, must not match 00001 |
| 72099926IO00005 | WFP, FY2026 only | no | no | outside FA.gov's years, single source |
| redacted | one row | one row, same amount | no | never matched |
| other country | Ethiopia row | Ethiopia row | no | filtered out |
