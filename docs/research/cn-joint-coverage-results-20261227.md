# C1 overlap across the 108 development month-ends

December 27, 2026 in China. **Only one of eight mature month-end
treatment gaps overlaps the 240 incomplete or absent calculations.**
The exception is 600090.SH on June 30, 2020. All five quoted
treatment gaps already have complete arithmetic. Across 2,961
candidate earnings repairs with [support for all three terms](cn-contemporary-identity-results-20261227.md),
29 encounter a separate data issue at the cutoff or during the
following five sessions. The 18,925 differences with later
comparatives are outside the 3,694 possible additions.

Retain the failed data admission. These are overlapping evidence
counts. They cannot determine how many names the strategy could
trade, what prices were available, or any investment result.

## What counts as an issue

The [join plan](cn-joint-coverage-plan-20261227.md) covers all
266,050 listed issuer-months and separately all 253,720 at least
365 days after listing. The independent calendar and the SQL
filing timeline matched the latter keys exactly. Keep stable
listing identities. The frozen month-end date determines age in
all six columns. Nothing on a future date is used for a cutoff.

For this diagnostic count any missing quote retrospectively
matched to suspension of listing, dispute over an untimed or
ambiguous halt, quote outside the recorded price band, unknown
risk status or inconsistent basic record. A confirmed halt or a
known opening delay alone is outside this definition. The explicit
opening delay still withholds an open. Delisting between a cutoff
and a later date has its own count. No exclusions, fill simulation,
ranking or selection occur.

| Source issue | Cutoff | One or more of the next five sessions |
| --- | ---: | ---: |
| Missing quote, matched suspension of listing | 715 | 720 |
| Untimed or ambiguous halt with a quote | 31 | 245 |
| Outside band | 3 | 6 |
| Unknown treatment | 8 | 12 |
| Basic record inconsistent | 1 | 1 |
| Unique issuer-months under the definition | 757 | 973 |
| Confirmed halt, separate control | 13,251 | 15,805 |
| Known opening delay, separate control | 22 | 67 |
| Delisted by one of the later dates | 0 | 8 |

Within a column, an issuer can appear in several rows. A total of
720 issuer-months occur in both periods, 37 only at the cutoff,
253 only on later dates. Their union is 1,010. Each of the 108
cutoffs and 108 later windows has at least one issue. The full-day
absence evidence explains the majority retrospectively. It
cannot verify the information available on the historical date.

## Financial overlap by source

| Financial observation | Issuer-months | Cutoff only | Both | Later only | Neither |
| --- | ---: | ---: | ---: | ---: | ---: |
| No visible report or incomplete arithmetic | 240 | 1 | 28 | 1 | 210 |
| Document repair candidates | 3,694 | 2 | 41 | 7 | 3,644 |
| Different or ambiguous later comparison | 19,068 | 0 | 75 | 10 | 18,983 |

The three groups here are disjoint under the fixed rules. They
cover different issues. A comparative can be a legitimate subsequent
restatement. Retain the actual release dates and values. Of 143
ambiguous comparatives none had a calendar exception in either
period. All 85 with an overlap were among the 18,925 numerically
different cases. Of 71 without a dated report, 24 have an overlap.
Six of 169 missing-term observations also have an overlap. Preserve
the [earlier calculations](cn-vintage-results-20261226.md), including
the 37 newly missing under a more recent fiscal period.

| Within the potential additions | Months | Cutoff only | Both | Later only | Neither |
| --- | ---: | ---: | ---: | ---: | ---: |
| Strong columns or previous register | 2,727 | 1 | 16 | 5 | 2,705 |
| Requires a second named page | 234 | 1 | 5 | 1 | 227 |
| Separate annual cell confirmation | 54 | 0 | 6 | 1 | 47 |
| Other field or identity problem | 357 | 0 | 13 | 0 | 344 |
| Release conditions failed | 322 | 0 | 1 | 0 | 321 |

The first two rows are the 2,961 primary matches. The 29 overlaps
are 23 at the cutoff plus 27 in later sessions, with 21 in both.
All 2,727 stronger matches occur across the full 108 cutoffs.
No later event can disqualify or validate a report at the earlier
time. The last column cannot establish that all necessary inputs
are otherwise available or valid.

## Why opening counts differ across reports

These counts retain one observation per date and issuer, even
when an earlier date in the same window already had an issue.
The subsequent totals above count a repeated issue once per
issuer-month. Compare the [original all-age windows](cn-monthly-coverage-20261225.md#trading-calendar-checks)
and [independent activity coverage](cn-status-results-20261227.md#intraday-evidence-stops-at-the-source-boundary).

| Offset from cutoff | Disputed halt | Known opening delay | Outside band | Band also withheld | Unknown treatment |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 31 | 22 | 3 | 2 | 8 |
| 1 | 31 | 11 | 0 | 0 | 2 |
| 2 | 109 | 12 | 3 | 3 | 3 |
| 3 | 51 | 14 | 1 | 1 | 1 |
| 4 | 38 | 17 | 2 | 2 | 4 |
| 5 | 28 | 13 | 0 | 0 | 2 |

There were 307 all-age disputed dates across all six slots, 288
after the calendar age restriction. The 257 later disputed dates
represent 245 distinct issuer-months. All six later outside-band
observations in the restricted sample were already withheld.
The 312 distinct later withheld openings at the issuer-month level
include 67 with known delays. The sole basic-record issue at the
cutoff in this sample is 603882.SH, which also appears on each of
the five later dates. The [exercise dates](cn-share-exercise-20261226.md)
and [risk history](cn-risk-cache-results-20261227.md) give separate
diagnostics.

## Reproduction

On the archive host run
`conda run -n deepstock python -B -m scripts.report_cn_monthly_overlap --save`.
This replays the original income and comparison history, quotation
status, bands, age and disclosure controls. It requires the retained
identity packet. The private register keeps positive and negative
exceptions including controls and all possible additions, in 39,003
rows. It contains no score, fill, return or signal. SHA-256 is
`3062b0887f8b8878e7919a319e84a792c755f416a69c765e9fd41d1c36ba7952`.
The sealed years remain untouched.
