# Third-display agreement changes with the timing of the reference

December 28, 2026 in China. Among the [357 original
differences](cn-monthly-document-dates-results-20261228.md),
a two-place presentation can distinguish the two providers
on 242 days. In the [fixed comparison](cn-monthly-third-series-plan-20261228.md)
241 of these have an unadjusted close and nearest half-up
lot count consistent with the originals. The third rate
matches only Tushare on 90, only BaoStock on 133 and neither
on 18. A later revision or a common upstream source can
create these patterns. No general choice of provider follows.

## All dates and gaps

The quantitative node verified three further [public history
headings](https://q.stock.sohu.com/cn/002357/lshq.shtml) and
eleven additional half-years, retaining the original
[002564 first half](cn-monthly-third-feed-results-20261228.md).
Fixed a local aggregation over day keys after the first
response and replayed the saved bytes without re-requesting.
An observation goes under both if its printed percentage
intersects both original rounding intervals. Distinguish
this from both sources producing an identical rate. The
first four numeric columns below use every public rate.

| Issuer | Both | Tushare only | BaoStock only | Neither | Public absent on a positive day | Other days |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 002357 | 179 | 2 | 52 | 3 | 2 | 0 |
| 002358 | 220 | 0 | 0 | 2 | 2 | 14 |
| 002563 | 428 | 2 | 38 | 19 | 0 | 2 |
| 002564 | 263 | 87 | 43 | 9 | 0 | 87 |
| Total | 1,090 | 91 | 133 | 33 | 4 | 103 |

Of 1,351 positive sessions in 1,454 dates, 1,347 have
a public record. No extra observations or reported zero
rates. Both 2013 codes lack May 27 and 28. All available
closes agree. The remaining 103 calendar dates also lack
public records. Among the 994 original agreements, 977
public percentages are compatible with both, 15 with
neither and two are absent. A disagreement with both can
occur even on a date where both providers agree.

## Separate known clocks

| Earliest basis for BaoStock | Dates | Public | Distinguishable | Confirmed quantity and price | Tushare only | BaoStock only | Neither |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Published before the trading date | 124 | 122 | 86 | 86 | 2 | 72 | 12 |
| Later publication only | 189 | 189 | 112 | 111 | 88 | 18 | 5 |
| No verified match | 44 | 44 | 44 | 44 | 0 | 43 | 1 |
| Total | 357 | 355 | 242 | 241 | 90 | 133 | 18 |

The last three columns require distinguishable possible
displays plus original close and half-up quantity. The
first two groups arise from different periods and issuers.
The 44 unresolved dates belong to one issuer. The 12
neither results in the first row all belong to 002563 in
2014. Do not infer provider reliability from a pooled rate.

## Whole-lot tie inspection

In all 1,347 there are 18 exact counts at whole-lot
precision. Half-up fits 1,334. Every one of the 13 misses
is exactly a half-lot with a displayed lower integer.
After observing this, checked all 24 half-lots. The
published count goes down on 13 and up on 11, always
to the even integer. Across all dates, truncation fits
673, ceiling 692, nearest with ties down 1,336 and ties
to even 1,347. This is a display diagnostic. Preserve the
original share counts and half-up control. The additional
distinguishable observation is January 8, 2015 on 002564.
The price and even quantity agree there, with a rate
compatible only with Tushare.

There are 18 percentage ties at original precision. Moving
from half-up to interval intersection changes eight labels.
Five move from BaoStock to both and three from neither to
Tushare. Never treat a possible tie as an exact rate.

## Previously disputed uses

| Window | Months | Uses | Both | Tushare only | BaoStock only | Neither | Missing |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All 250 | 85 | 4,396 | 1,402 | 1,113 | 1,632 | 223 | 26 |
| Ordinary quoted 250 | 79 | 4,046 | 1,322 | 1,027 | 1,460 | 211 | 26 |
| Ordinary quoted 20 | 23 | 352 | 115 | 92 | 125 | 18 | 2 |
| Direct cutoff | 19 | 19 | 7 | 6 | 5 | 1 | 0 |
| Single disputed day | 12 | 12 | 5 | 7 | 0 | 0 | 0 |

Preserve each use at its own clock. The 26 absent long
uses span 13 months. These counts include half-lot ties
and no reliability filter. The original 625 questions,
all admissions and sealed restrictions remain unchanged.

## Recheck under Conda deepstock

On Windows use `python -B -m scripts.cn_monthly_third_series --stage N --save`
for N of 1, 2 and 3. On the server after the original
controls and verification markers use
`python -B -m scripts.report_cn_monthly_third_series --save`.

| Check | SHA-256 |
| --- | --- |
| 002357 first six months | `82c9c0d61cb0810c9f48a744e0a92a89b60528649fdb70cbc8e9dd4a0a1b1ac0` |
| 2013 both series | `a85aef72f1d809df2a3f5e74f915c1421ac90babb566211214dbdf97eb28180c` |
| All additional histories | `6a68dea5e8f83ebe9f5427d0d5a5fa35ea3b597adbbfb3f17c105690bfbcc67d` |
| All observations and windows | `b3cf0b84e644ed36cf8c3c08090abd02b794cdf506100f5ed5fe817679fcee3c` |
