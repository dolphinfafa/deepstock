# The monthly use of C1 opening exceptions

December 28, 2026 in China. Across the [registered
monthly calendar](cn-monthly-c1-preregistration-20261224.md)
none of the **20 price exceptions** in the first five
sessions had both the required age and a quoted security
at the preceding month-end. Fourteen had yet to list,
five were suspended from listing and one was in a full
trading halt. This finding narrows the question for a
new purchase. It does not remove an exit, a benchmark
problem or a data admission requirement.

The [comparison](cn-monthly-opening-eligibility-plan-20261228.md)
uses all 3,290 distinct records after 95 overlaps. A
separate replay of 1,485 security-days on 375 dates
matches original quote, volume, opening, limit and
halt status. All 307 observations on the [monthly
timing register](cn-monthly-halt-overlay-results-20261228.md)
have the same original issuer, day, slot, age, listing
state and price exception. A timing block can also
be a known delayed open.

| Calendar role | Timing | Price | Both | Distinct |
| --- | ---: | ---: | ---: | ---: |
| Month-end | 88 | 5 | 4 | 89 |
| First next session | 65 | 0 | 0 | 65 |
| Next four | 395 | 20 | 16 | 399 |
| Other | 2,442 | 370 | 75 | 2,737 |
| Total | 2,990 | 395 | 95 | 3,290 |

## Conditions at the prior cutoff

| Observation | Listing in future | Under 365 days | Mature, full trading halt | Mature, suspended listing | Mature, quoted | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| At cutoff | 0 | 35 | 0 | 0 | 54 | 89 |
| First next session | 23 | 0 | 3 | 0 | 39 | 65 |
| Next four | 113 | 4 | 21 | 6 | 255 | 399 |
| Total | 136 | 39 | 24 | 6 | 348 | 553 |

Of the 464 distinct next-five-session exceptions, 294
have both a quoted prior cutoff and a listing at least
365 days old. All 294 concern opening time. Of 235
disputed clocks, 214 have retrospective candidates.
The previous session lacks positive volume for one
halt conflict and ten unknown timings. Of the
294, 279 also have positive volume immediately before
the affected session. These 279 include 224 disputes
and 55 known delays. Among the 224, 203 have candidate
times and 132 of those also have an exact daily and
minute volume comparison. No data were substituted.

In particular, **39 of the 65 first-session timing
blocks** survive this narrow check. They include ten
known delays and 29 conflicting halts with quotes. Of
the latter, 26 have a proposed interval and 17 of those
also have exact volume agreement. All 39 have original
prior volume, a quoted close and no opening or band
issue on the previous cutoff. Further status, risk,
fundamental and liquidity checks are outside this
comparison. No security has been selected.

## What remains blocked

A suspension at the prior cutoff cannot rule out an
existing position. All six mature price discrepancies
in the later four sessions follow missing quotations
or trading halts. Their original opening observations
remain blocked for execution. A month-end opening
issue is also not a missing closing quote. Keep those
89 reference sessions separate.

The original five [same-day listing starts](cn-monthly-listing-edges-results-20261228.md)
include 000545.SZ on May 7, 2012 and 000760.SZ on July
6, 2020 in the fourth session. Both had a trading halt
at the earlier cutoff and on the immediately preceding
session. Neither date has an inserted price, volume
or turnover.

Run [the offline diagnostic](../../scripts/report_cn_monthly_opening_eligibility.py)
on the server in Conda deepstock using
`python -B -m scripts.report_cn_monthly_opening_eligibility --save`.
SHA-256 `ff4809544eecdd920f0e77c2e2319cc7d2c6c2d16bab76154d1b21b66c03713d`.
No positions, return tests, strategy state or sealed
observations are used.
