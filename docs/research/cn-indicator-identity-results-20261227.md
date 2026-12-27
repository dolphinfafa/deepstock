# What the daily indicator table actually used

December 27, 2026. **A separate close reproduces 69 of 107 pairs
of market values.** In 57 the difference is within rounding to the
nearest fen. Twelve involve genuinely different published closes.
In the remaining 38, three share columns are all consistent with
the same tenfold unit error. No single price precision or share
definition explains the whole set.

## Matched observations

Use the [same 734 observations](cn-turnover-controls-results-20261227.md).
Under the [fixed check](cn-indicator-identity-plan-20261227.md)
the [existing endpoint](https://tushare.pro/document/2?doc_id=32)
returned all selected rows in 144 disjoint requests. All previous
codes, dates, rates, share counts and market values matched the
first archive exactly. The close, free shares and free-share
turnover are available in every row. Preserve all measurements
as exact decimals and perform the products in integer units.
The table counts observations with both market values inside
their respective half-yuan intervals. Both rate tests use the
original daily share volume and separate denominators. Never
treat free shares and unrestricted shares as interchangeable.

| Group | Rows | Same close | Daily price fits values | Own price fits values | Unrestricted rate fits | Free rate fits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Controls | 367 | 367 | 367 | 367 | 367 | 367 |
| All cases | 367 | 298 | 260 | 329 | 83 | 303 |
| 000901.SZ | 57 | 0 | 0 | 57 | 57 | 57 |
| 002563.SZ | 219 | 219 | 219 | 219 | 0 | 219 |
| 002862.SZ | 38 | 38 | 0 | 0 | 0 | 0 |
| October 23, 2020 cluster | 20 | 10 | 10 | 20 | 0 | 0 |
| Other arithmetic discrepancies | 8 | 6 | 6 | 8 | 1 | 2 |
| Original invalid, zero and master-only cases | 25 | 25 | 25 | 25 | 25 | 25 |

The last row tests internal products only. For example, a market
value can be computed from a share count which itself exceeds the
total issued. That does not repair a failed admission.

## Dated evidence

- All 57 early 000901.SZ indicator closes round to the daily
  value and none lies exactly halfway. For 002357.SZ on July 15,
  2013 and 603005.SH on March 18, 2020 the closes differ by 18
  and six fen respectively. The other ten differences outside
  rounding all occur on October 23, 2020. Both distributors'
  daily closes match each other at all 12. This evidence cannot
  establish which observation was first available or authoritative.
- On 002563.SZ the free-share field equals the
  [registered unrestricted count](cn-turnover-notices-results-20261227.md)
  on 127 of the 219 observations. Its corresponding rate matches
  the unrestricted rate on those 127. On the other 92 the free
  share count even exceeds the registered unrestricted count.
  The primary free-share product balances in both groups.
- A post-comparison diagnostic for 002862.SZ checks a common
  factor of ten by integer multiplication, without rounding a
  new series. All 38 dates pass both market-value identities
  and both turnover identities in this test. Counts for the
  two unrestricted categories retain distinct publication dates.
  The factor cannot decide which classification applies.
- The two rate checks both fail on 64 cases, including all
  38 above, the 20 October observations and six others.
  The 367 controls pass both checks although the share
  denominators coincide on only 58 of them.

## Reach into the original history windows

Match each of the 284 rate discrepancies to the
[original exceptions](cn-turnover-window-results-20261227.md)
by permanent identity and inclusive exchange sessions. Count
each mature issuer-month once within each horizon. Dates within
one window may repeat the same issue. No window in the resulting
set spans two different rows in this table. All 185 windows have
complete observations. Availability alone does not verify them.

| Origin of rate discrepancy | Daily | 20 sessions | 250 sessions |
| --- | ---: | ---: | ---: |
| 002563.SZ | 219 | 12 | 23 |
| 002862.SZ | 38 | 2 | 5 |
| October 23, 2020 | 20 | 20 | 40 |
| Other | 7 | 6 | 77 |
| Total | 284 | 40 | 145 |

Only 12 cases are visible directly at month-end. All 12 prices
match and 11 observations pass the separate free-share test.
An analysis of month-end observations alone misses much of the
source problem. No window is removed or reweighted here.

## Reproduction

On the server under deepstock, run the
[indicator capture verifier](../../scripts/capture_cn_indicator_controls.py)
with no arguments, then
`python -B -m scripts.report_cn_indicator_controls --save`.
The [second check](../../scripts/report_cn_indicator_controls.py)
reads the original daily tables and pinned window register.
The source proof is
`ba59c7f24c4f4c5cec76dc1b163e00846091b7a48e8f50beb8efa2e66cf66cd4`.
The diagnostic proof is
`ac8953b4ff9e342d962ae1ea10e40c5a1fabe921a8080292e5ab8f24ff96d62f`.
No admission, sealed data, score, portfolio or outcome calculation.
