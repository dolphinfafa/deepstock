# Historical turnover observations needed on C1 month-ends

December 27, 2026. **Of 253,720 issuer-months old enough to have
a year of listing history, 1,543 lack a complete 250-session window.
827 of those look complete on the cutoff alone.** Another 252 have
a complete window containing only confirmed full halts. All their
recorded rates are zero. Dividing by a zero denominator is undefined.
No factor value, eligibility decision or return was calculated.

Run the [registered history check](cn-turnover-window-plan-20261227.md)
separately from the [six-date source comparison](cn-joint-coverage-results-20261227.md).
A quoted day with a delayed opening can have activity. A suspension of
listing or an unknown absence cannot supply an assumed zero. Retain
the [original admission failure](cn-monthly-coverage-20261225.md).

## Complete trailing windows

Each window ends at the original month-end and includes it. The 108
cutoffs run from December 30, 2011 through November 30, 2020. Use
exchange sessions and actual listing days. Keep days before listing
empty. Cross-check prefix counts against direct slices at each date.
The shorter window is always contained within the longer one.

| Development group | Observations | Missing both windows | Missing only 250 | All 250 zero | Only last 20 all zero | Both contain a positive observation |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All listed | 266,050 | 1,758 | 12,115 | 252 | 8,020 | 243,905 |
| At least 365 calendar days | 253,720 | 760 | 783 | 252 | 8,020 | 243,905 |
| Of those, quoted at cutoff | 239,754 | 43 | 743 | 0 | 0 | 238,968 |
| Of those, no quote at cutoff | 13,966 | 717 | 40 | 252 | 8,020 | 4,937 |

The last three columns require complete input windows. Taking the
shorter window on its own, 8,295 complete 20-day windows of
age-qualified observations are all zeros. This includes 23 with
an incomplete longer window. Every complete all-zero window
consists solely of confirmed halts. Neither two positive observations
nor a complete window proves that all other data are usable.

| Source of missing data at age 365 days or more | 20 | 250 | 20 if quoted on cutoff | 250 if quoted on cutoff |
| --- | ---: | ---: | ---: | ---: |
| Fewer than the required exchange sessions since listing | 0 | 299 | 0 | 288 |
| Suspension of listing | 758 | 1,241 | 41 | 495 |
| Invalid original indicators | 2 | 3 | 2 | 3 |
| Unique incomplete observations | 760 | 1,543 | 43 | 786 |
| Of these, visible at the cutoff alone | 716 | 716 | 1 | 1 |

In this sample the three categories do not overlap. The 299 short
histories have 241 to 249 exchange sessions each and lack 1,034
session slots in total. The listing suspensions account for 193,719
missing slots across overlapping 250-day windows. The
[15 inconsistent daily observations](cn-share-exercise-20261226.md)
account for 37. Count repeated uses separately from unique gaps.

## What is recorded daily

Use the original dated master and all 2,674 exchange dates including
the warm-up. Recheck the original adapter against each provider rate.
Of 306,632 originally confirmed suspension zeros, the
[second source](cn-status-results-20261227.md) also flags 306,631.
One is contradicted. Of 5,977,679 quotes, 5,977,652 have a positive
reported rate and corroborated trading status, nine print zero,
15 fail the original daily indicator check and three disagree
with the second status. All four status conflicts fall outside all
measured history windows. Keep the remaining 28,915 dates missing.

A separate check reopens the original [volume](https://tushare.pro/document/2?doc_id=27)
and [daily indicators](https://tushare.pro/document/2?doc_id=32).
Compare shares times 1,000,000 against the integer rate in
ten-thousandths of a percent times unrestricted shares. Compare
both market values, in yuan, against raw close in fen times the
respective share count. At a half-unit retain a tie. A discrepancy
must be strictly outside the rounding interval. No missing
measurements. No updated figures enter the historical panel.

- The rate cross-product is outside its interval on 284 dates and
  securities. Both market values are outside on the same 107
  observations, 49 also affected by the rate issue. The union is
  342. Among these, 219 are for 002563.SZ, 57 for 000901.SZ and
  38 for 002862.SZ. Twenty involve October 23, 2020.
- Twelve mature cutoffs have a rate discrepancy. One also has
  the two capitalization discrepancies. Among complete 250-day
  windows, 145 contain a rate issue, including 144 with a quoted
  cutoff. The corresponding 20-day count is 40. Keep this separate
  from unavailable data. Ties occur 5,711 times for turnover,
  172,890 for float value and 125,858 for total value.
- For November 14, 2013, the [continuous listing](cn-monthly-identity-20261224.md)
  under 000022.SZ has the bar only under its current master key.
  The indicator is available on its historical code. Preserve the
  distinction through the one short and twelve long windows that
  use that day. A public code change cannot bridge unrelated listings.

See the [other distributor's daily fields](cn-turnover-controls-results-20261227.md),
[registered share dates](cn-turnover-notices-results-20261227.md) and
[separate indicator close](cn-indicator-identity-results-20261227.md).

## Reproduction

On the development host under the deepstock Conda environment use
`python -B -m scripts.report_cn_turnover_windows --save`.
The [offline reader](../../scripts/report_cn_turnover_windows.py)
requires all the initial session hashes and secondary status
responses. The private record contains issue counts and keys, without
provider values, ranks, portfolios or strategy outputs.

- Source grid `5d7b5010e7fc040afdbe54db4e4dc42405ea87d0d87fd2c61c358783867d7a44`
- Window review `2dc724cf9737d48ebff1634642e7105fae953e0159c879f76dae0d64af133d9b`

The holdout remains locked. No change to input policy or scheduled work.
