# SEC development power classification, December 24, 2026

**Correction after verification, 15:34 UTC.** The original H3 label
"upper bound" overstated what a pre-price count can establish. Twenty
percent is a planning estimate. Earlier observations set the breakpoints
for each new event, with no fixed quota. See the [independent count
check](sec-m3-development-20261224.md). The original counts, decisions,
evidence keys, hashes and minimum sample size below remain as registered.
The original text is available in Git at `bf50b74`.

This decision precedes the historical event file, return evaluation and
trial ledger. It implements section 5.4 of the approved December 8 plan.
The Windows counts-only run used commit `9c38d47`, the registered effective
membership capture and the original filings. It read no prices or live
databases. The development window is 2015-01-01 through 2024-12-31.

| Family | 30 min count | 120 min count | MDE at 30 min, bp | Disposition |
| --- | ---: | ---: | ---: | --- |
| H1, Item 4.02 | 20 | 20 | 301.87 | Descriptive only, also below 30 |
| H2, abrupt departure rule | 1,283 | 1,283 | 37.69 | Eligible subject to final checks |
| H3, EAR tails | about 4,229 | about 4,227 | 20.76 at the assumed count | Check actual selected count before evaluation |
| H5, Item 2.06 | 167 | 167 | 104.47 | Descriptive only |

Both lag settings yield 40,519 mapped development events. The counts cover
the family before price, holding-window and eligibility attrition. The H2
rule selected 1,283 of 12,773 Item 5.02 filings at 30 minutes, with no missing
documents and 101 missing sections. H3 counts use 20% of Item 2.02 filings
as a planning assumption. Final power checks use the actual counts.

The predeclared five-day standard deviation is 4.5% and the t hurdle is 3.
The minimum detectable effect is 0.135 divided by the square root of the
event count. A value *above* twice the 45 bp stress round trip is descriptive
only. Thus 225 observations are needed. The 40 bp double-base threshold is
informational. No universe expansion, new variant, holdout inspection or
relaxation of the four-complete-evaluations week-6 requirement is allowed.
Use the frozen H2 and H3 primary variants and the full seven-member family
for any multiple-testing calculation. Treat untested members as p = 1.

## Evidence on the quantitative computer

- `artifacts/research/us_sec_event_history/power-20261224/power-counts.json`
  SHA-256 `a0f52d7ed757f168bee0e4ee2037b1e78e5c974413550f718331adc53ef27f6e`.
- `handoff/sec_event_power_counts_v2.py`
  SHA-256 `1a20a221887d39a48a1c5dcedd85c39e561f0407cc0283bd16323f065d6ed410`.
- Of 353,391 filing records, 22,267 filed after development and 133,442
  public before the calendar floor were excluded, leaving 197,682 records.
- Raw captures, identifiers and per-event observations remain local.
