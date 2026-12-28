# A third daily display distinguishes 43 of the 44 unexplained readings

December 28, 2026 in China. The [public history plan](cn-monthly-third-feed-plan-20261228.md)
compares two-place percentages to each original rate at
its reported precision. Both distributors could share
an upstream calculation with the public display. Treat this
as evidence about dates and units only. No basis change.

## Whole lots do not explain the four earlier cases

The [four earlier dates](cn-monthly-volume-unit-results-20261228.md)
and their four same-day controls all agree with the public
close and nearest whole-lot quantity. None has an exact
whole-lot count. In all eight the two rates are compatible
with the same public two-place display. This check cannot
select a source for the four disagreements. The [public
table for 600023](https://q.stock.sohu.com/cn/600023/lshq.shtml)
labels trades in lots and the turnover rate separately.

## The 002564 series changes over time

The [historical page](https://q.stock.sohu.com/cn/002564/lshq.shtml)
and the bounded January through June 2014 response provide
94 positive records on 119 exchange days. All positive
records agree with the close and nearest whole-lot volume.
One is an exact whole lot, one is a half-lot. All 25
remaining calendar sessions have no public row. There is
no printed zero. Never count absence as zero.

| Period | Quoted | Both rates | Tushare only | BaoStock only | Neither |
| --- | ---: | ---: | ---: | ---: | ---: |
| Jan 2 through Mar 6 | 41 | 20 | 21 | 0 | 0 |
| Mar 7 and Mar 10 | 2 | 0 | 0 | 0 | 2 |
| Mar 11 through May 14 | 44 | 0 | 0 | 43 | 1 |
| May 15 through May 22 | 6 | 0 | 0 | 0 | 6 |
| May 23 | 1 | 1 | 0 | 0 | 0 |
| Total | 94 | 21 | 21 | 43 | 9 |

All 44 of the [unresolved dates](cn-control-change-register-results-20261228.md)
have disjoint possible displays. The exception is March 17.
There are also 23 disjoint comparisons in the first 43
quoted sessions. The first two rate series agree in the
last seven. Allowing both endpoints of the finer and public
rounding intervals gives the same observed match labels as
nearest with ties up. The two halfway Tushare readings in
the 44 are retained. Inspect the [notice chronology](cn-monthly-third-timing-results-20261228.md)
before attributing the switches to effective dates.

## Offline verification

All raw responses remain on the quantitative host. The server
uses only verification markers. Under Conda deepstock run
`python -B -m scripts.cn_monthly_third_feed --stage N --save`
on Windows for each completed stage, then
`python -B -m scripts.report_cn_monthly_third_feed --save`
on the server after the earlier pairing and publication checks.

| Check | SHA-256 |
| --- | --- |
| First two histories | `03b2b5d84f2ab9ba269a426871f06260d1d9268e60a02d8271c2f864ea2f6e59` |
| Eight histories | `5430a9acd86c61626aec76f153166e7ef2120a57609ccaad69a08a0dea699559` |
| Plus 002564 | `0750efcf825cb41a07e44450f2e27400dbd8da2f7d86c3355fbf955e28a2398b` |
| Daily comparisons | `7b5d3e4ce7ee6c3b19a08ece1f6922675e32a818807c1c6f330c2cddbf016221` |
