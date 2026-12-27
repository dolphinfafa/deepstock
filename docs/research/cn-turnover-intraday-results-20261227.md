# What the last five minutes explain in C1 turnover

December 27, 2026. **In 21 of 23 cases, daily volume from
BaoStock less the Tushare closing auction quantity fits both
reported turnover rates.** On Tushare daily volume the count is
20. None of the 23 peers fits this subtraction. Under either
daily source all peers fit without it. This is evidence about
which numbers can coexist. A shared source and different timestamps
are possible. No evidence identifies the vendor's production method.

The comparison is restricted to already known failures of daily
arithmetic. It cannot establish the frequency of an error, the
correct rate, or the quality of the rest of the archive. The
[existing admission](cn-monthly-coverage-20261225.md) remains
blocked. No series was rebuilt or approved.

## Selection and observations

The [first plan](cn-turnover-intraday-plan-20261227.md) took all
23 cases in 2020 among the [28 outside the recurring share
discrepancies](cn-turnover-controls-results-20261227.md).
It kept the same 23 controls on identical venues and dates.
The five earlier cases stay outside the available intraday period.
The existing server used one serial
[BaoStock](https://www.baostock.com/mainContent?file=stockKData.md)
session at a time. Six probe requests and 40 subsequent requests
returned 2,208 five-minute intervals, with no missing volume or
price. The comparison used only the close and volume in each bar.

The last price agreed with both unadjusted daily prices in all 46.
The sum of intervals agreed with all 46 BaoStock daily quantities
and 44 Tushare daily quantities. The two previously reported
March 18 differences remain, 20 shares on 600301.SH and 34 shares
on 603005.SH. All 46 intervals ending at 15:00 had positive volume.

## Five-minute boundaries

For a printed rate in ten-thousandths of a percentage point R and
a denominator D in shares, require the cumulative number of shares
to be inside the inclusive integer interval with lower bound
`ceil(D * (2R - 1) / 2000000)` and upper bound
`floor(D * (2R + 1) / 2000000)`. Clip the lower bound at zero.
Compute and intersect the two intervals separately, retaining the
unrestricted and free [share bases](https://tushare.pro/document/2?doc_id=32).
The joint endpoint test also requires the indicator close and
both market values to match at their original precision.

| Group | Rows | Indicator price seen before 15:00 | Only once before 15:00 | Price at 14:55 | Price at 15:00 | All fields at 15:00 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cases | 23 | 19 | 2 | 10 | 12 | 0 |
| Peers | 23 | 19 | 6 | 8 | 23 | 23 |
| October, different indicator price | 10 | 8 | 0 | 5 | 0 | 0 |
| October, same indicator price | 10 | 9 | 2 | 4 | 10 | 0 |

Neither rate matches on any of the 47 earlier endpoints for any
case or control. For every case, the entire joint interval is
strictly between the 14:55 and 15:00 cumulative counts. All peers
match at 15:00 only. Even restricting to the 21 cases with matching
daily volumes leaves all of them strictly inside the last bar.

## Reported closing auction

The [second plan](cn-turnover-auction-plan-20261227.md) followed this
observation. The [Shanghai exchange](https://www.sse.com.cn/aboutus/mediacenter/hotandd/c/c_20180806_4607055.shtml)
places its closing auction at 14:57 to 15:00. A 14:55 to 15:00
bar includes a continuous trading period. Use the separate
[Tushare 15:00 response](https://tushare.pro/document/2?doc_id=354)
in shares and yuan. Existing access worked for this endpoint on
the 46 selected keys. No account change, new access, purchase or
request against the reserved stock minute allocation.

One original request, five more probe requests and the remaining
40 all returned one row each under the historical code. All reported
closing prices match the two daily prices. Every auction quantity
is positive and smaller than the volume of its last bar. For all
cases the full daily quantity is above both rate bounds. All
peer quantities after subtraction are below both.

| Group | Rows | Full daily, both rates | Tushare less auction, unrestricted | Tushare less auction, free | Tushare less auction, both | BaoStock less auction, both |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All cases | 23 | 0 | 20 | 22 | 20 | 21 |
| Feb 21 | 1 | 0 | 1 | 1 | 1 | 1 |
| Mar 18 | 2 | 0 | 1 | 2 | 1 | 2 |
| Oct 23 | 20 | 0 | 18 | 19 | 18 | 18 |
| Oct 23, different price | 10 | 0 | 9 | 10 | 9 | 9 |
| Oct 23, same price | 10 | 0 | 9 | 9 | 9 | 9 |
| Cases with matching daily volume | 21 | 0 | 19 | 20 | 19 | 19 |
| Also exact amount | 18 | 0 | 16 | 17 | 16 | 16 |
| All peers | 23 | 23 | 0 | 0 | 0 | 0 |
| Peers with exact amount | 20 | 20 | 0 | 0 | 0 | 0 |

## Precision, alternative matches and open issues

The [third plan](cn-turnover-precision-plan-20261227.md) checks
the arithmetic without any new vendor inputs. Across both rates,
both daily sources and both volume conventions, there are no
ties at four decimals. Half-up, half-even and the original inclusive
interval agree throughout.

- The two residual October cases are both above the upper joint
  bound by more than 100 shares. One has a different indicator
  close and agrees on the free-share rate alone. The other has
  the same price and agrees on neither rate. Both have exact
  auction amounts. Neither matches any other selected auction
  quantity on that day. The additional March discrepancy using
  Tushare daily volume is within half a lot and resolves numerically
  on the second volume. Neither source is overwritten.
- Reported auction amount equals close times shares to a fen for
  19 cases and 20 controls. Six differences are at most half a yuan
  and one is above half and within five yuan. Of the seven, two fit
  nearest whole yuan, one fits whole-yuan truncation, and none fits
  an isolated conversion of the exact product in yuan to binary32
  followed by rounding to fen. Four are above the product. All
  seven reproduce the reported shares when amount divided by price
  is rounded to the nearest share. Keep all seven amount differences.
- The exact peer's quantity never matches the implied omission on
  either side. Among 787 wrong-issuer pairings tested per side on
  the same date and venue, seven give a match for cases and five
  for controls. On BaoStock totals, 16 cases fit only their own
  auction quantity within this set, five also fit another quantity
  and two do not fit. Tushare totals give 15 unique matches. The
  wrong-issuer checks reuse names and dates. They are not independent
  observations and do not identify an intended correction.

No substitution follows. In particular, reconciling a turnover
field does not explain the 11 different indicator prices in the
23 cases. No claim about a 14:57 snapshot or the timing of actual
data availability is supported.

## Offline replay on the development server

Run as modules under the deepstock Conda environment. Both
capture modules default to local verification. Keep the raw
material in the private evidence areas.

| Module and options | Evidence SHA-256 |
| --- | --- |
| [capture_cn_turnover_intraday](../../scripts/capture_cn_turnover_intraday.py) --probe | `0eca4fa8f43fec753b31f97e04dfc936d8b508ece605530edbd2a98e9c13173b` |
| capture_cn_turnover_intraday | `8212b94c9f52f47539c93d4a0a7a2e5bdc0857d59bb7104f3aa0a663f1c6554b` |
| [report_cn_turnover_intraday](../../scripts/report_cn_turnover_intraday.py) --save | `25019f00e2ed6c845100e75b49c243b57843fb89ea5d8e5234f08b0119e7b15f` |
| [capture_cn_turnover_auction](../../scripts/capture_cn_turnover_auction.py) --stage first | `d471bae195e5bc6c36e02fcb16ec8d7f92625debbf264680501e48e09806f8c3` |
| capture_cn_turnover_auction --stage probe | `ab03f56690dff052f51cdf0cc63331d1fedcff31d43919cf6f47b2f72e419cd0` |
| capture_cn_turnover_auction | `c3d35bb2dd6c97cf748094b4349449dce1f3e4e2d90c45247105cae68d8346ef` |
| [report_cn_turnover_auction](../../scripts/report_cn_turnover_auction.py) --save | `8a8ef21cbe8d3c069e529bf594e7ec6656b0e7cd184e7d387a8a0d8334a2a238` |
| [report_cn_turnover_precision](../../scripts/report_cn_turnover_precision.py) --save | `759913164b4fc8e9db6b2b09953f73fb66fc623e8dfb03ea26e792045bd27b0c` |
