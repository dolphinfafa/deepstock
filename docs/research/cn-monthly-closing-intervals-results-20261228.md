# Cumulative turnover checks at each of the last six Shanghai labels

December 28, 2026 in China. **Neither residual fits both
rates at any of the six whole-minute totals.** The change
from below to above the joint range occurs between 14:56
and 14:57 for both. The [registered comparison](cn-monthly-closing-intervals-plan-20261228.md)
uses the [46 verified grids](cn-monthly-verified-auction-results-20261228.md)
and the original two integer share intervals. Neither
price nor estimated intra-minute volume enters the test.

| Cumulative through | Cases out of 23 | Peers out of 23 | Single dates out of 18 | Uses out of 43 |
| --- | ---: | ---: | ---: | ---: |
| 14:55 | 0 | 0 | 0 | 0 |
| 14:56 | 1 | 0 | 0 | 0 |
| 14:57 | 17 | 0 | 12 | 24 |
| 14:58 | 21 | 0 | 16 | 39 |
| 14:59 | 21 | 0 | 16 | 39 |
| 15:00 | 0 | 23 | 0 | 0 |

These counts check the full two-rate condition directly
even when a total is neither the daily quantity nor the
daily quantity less the closing call. Among the 21 matches
one first fits at 14:56, 16 at 14:57 and four at 14:58.
All persist through 14:59. All four requiring 14:58 and
six ordinary peers have a positive label at that minute.
The two March 18 records where the two daily sources
differ first fit at 14:56 and 14:58, respectively. The
raw discrepancy remains.

## October 23, 2020

- On 600079.SH the cumulative volume at 14:57 fits
  ordinary turnover but is below the free-float interval.
  Both intervals include the 14:58 total.
- On 601801.SH the level is below both through 14:56.
  At 14:57 it already exceeds the ordinary interval but
  fits the free-float interval, as it does through 14:59.
- On 603813.SH the cumulative total crosses both ranges
  in the same minute. At 14:57 it exceeds both.
  Each of the two residuals has two monthly uses.

A skipped range does not imply an executable quantity inside
the minute. The equality of endpoint amounts does not identify
the historical recording convention. Do not interpolate
a trade, adjust the inputs or use an earlier observation
as the close. No outcome analysis or holdout access.

## Offline replay

Conda deepstock on both hosts. Transfer only the registered
date keys and bounds to Windows, then only signs and evidence
digests back. The source data stay with each owner.

1. Server `python -B -m scripts.report_cn_monthly_closing_intervals --bounds --save`
   gives `64b1f371f755ea1ca8b77c5aa7a689c222067c84d15b5f31141ac944aedef038`.
2. Windows with the original isolated Arrow reader
   `python -B -m scripts.cn_monthly_closing_intervals --save`
   gives `321d365a1de654033db025fa37d1b16d4b969d6c29ab463b1bfc956885788eb6`.
3. Server `python -B -m scripts.report_cn_monthly_closing_intervals --save`
   gives `abf6428a0529a91a690bd177922cf87b8e877c6782c481bcdad4a3eabe81a7cc`.
