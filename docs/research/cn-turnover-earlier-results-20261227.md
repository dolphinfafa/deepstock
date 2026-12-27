# What the five earlier C1 controls establish

December 27, 2026. The [fixed comparison](cn-turnover-earlier-plan-20261227.md)
uses all five older single dates and their original same-day
controls. Both daily distributors agree on closing price and
shares traded for all ten observations. In each of the four rate
cases the other distributor's percentage agrees with the original
unrestricted shares and the traded quantity to **six decimal places**.
The four earlier original percentages remain inconsistent. Different
distributors can share upstream data. Their comparison does not
establish an authoritative replacement or timely historical receipt.

## Public share tables

Four original documents from the [public disclosure archive](https://www.cninfo.com.cn/)
span 270 pages. The two original date windows yielded 38 entries.
Both text readers agreed on the issuer, share tables and conversion
dates used below. A table describes its printed reference date.
An earlier announcement of a future conversion period can exclude
that conversion as the source of an earlier share change. It cannot
exclude every intervening corporate action.

| Issuer and date under review | Share table date | Unrestricted | Total | First conversion | Denominator implied by the original rate |
| --- | --- | ---: | ---: | --- | --- |
| 600109.SH on May 29, 2014 | 2013-12-31 | 1,294,071,702 | 1,294,071,702 | 2014-11-21 | Above the printed count |
| 600023.SH on October 27, 2014 | 2014-06-30 | 790,630,120 | 11,837,062,387 | 2015-04-13 | Below the printed count |

- The [May 12 summary](https://static.cninfo.com.cn/finalpage/2014-05-12/64011637.PDF#page=25)
  reports the share table, with the conversion terms on
  [page 12](https://static.cninfo.com.cn/finalpage/2014-05-12/64011637.PDF#page=12). The
  [May 29 listing notice](https://static.cninfo.com.cn/finalpage/2014-05-29/64078974.PDF#page=19)
  repeats the amounts and gives the same terms on page 25.
  The latter is a same-day control only.
- The [October 9 summary](https://static.cninfo.com.cn/finalpage/2014-10-09/1200283253.PDF#page=28)
  gives the earlier share table and specifies the conversion
  period on [page 13](https://static.cninfo.com.cn/finalpage/2014-10-09/1200283253.PDF#page=13).
  The [October 24 listing notice](https://static.cninfo.com.cn/finalpage/2014-10-24/1200325461.PDF#page=14)
  repeats the amounts across pages 14 and 15 and the terms on
  page 23. Both predate October 27.

Both printed share counts match the corresponding original daily
counts for both issuers. At the daily quantity the unrestricted
share count compatible with the reported rate falls entirely on
one side of that table. Neither rate agrees with the table under
the original half-unit tolerance. On both dates even the separate
free-share percentage fails its own independent arithmetic.

## Closing mechanisms

The [Shenzhen trading rules](https://www.szse.cn/disclosure/notice/general/t20060515_499577.html)
already included a closing call in 2006. The [Shanghai change](https://www.sse.com.cn/aboutus/mediacenter/hotandd/c/c_20180806_4607055.shtml)
came into effect in August 2018. Do not apply that mechanism to
Shanghai in 2014. No auction request was made for the two 2014
Shanghai observations or either of their controls.

For the other three dates, six [daily auction](https://tushare.pro/document/2?doc_id=354)
requests under the existing permission returned six rows and
no nulls. Half a unit in the fourth decimal of the reported
percentage is the inclusive tolerance. Intersect the integer
quantities permitted separately by both original rates and their
printed denominators. Use the same test for controls.

| Original date | Issue | Daily quantity vs common interval | Closing evidence |
| --- | --- | --- | --- |
| 2013-07-15 | 002357.SZ, market amounts | Inside | Zero quantity and amount explicitly printed |
| 2014-05-29 | 600109.SH, rate | Above | Mechanism absent |
| 2014-10-27 | 600023.SH, rate | Below | Mechanism absent |
| 2014-12-25 | 002241.SZ, rate | Above | Subtraction falls below |
| 2019-05-20 | 601828.SH, rate | Above | Subtraction falls below |

The 2013 daily rate is compatible with both printed denominators
under their respective rates. Its separate indicator price differs
from both daily closes by [18 fen](cn-indicator-identity-results-20261227.md).
The other distributor's printed rate fails even the four-decimal
check for this case. The explicitly reported zero pair was separated
during verification after the initial positive-print check stopped.
The close field agrees with both daily closes. Leave it out of
positive auction arithmetic. There is no evidence here to infer
that the exchange recorded no execution.

All five positive auction prints have matching daily closes. Two
reported amounts match exactly and three are within half a yuan.
The positive closing quantities and daily totals after subtraction
each fall below the common intervals for both rate exceptions and
all three controls. The two daily volumes always give identical
comparisons. In 2014 the Shenzhen free-share rate passes even
though the unrestricted rate fails. All five controls pass both
original rates. This does not extend the [2020 observation](cn-turnover-intraday-results-20261227.md)
to these earlier prints. No original value, class or date changed.

## Verification

On the development server use the `deepstock` Conda environment.
Reopen both stages of [the existing local archive](../../scripts/capture_cn_turnover_earlier.py)
without network flags, first with `--first` and then with no options.
Use [the report](../../scripts/report_cn_turnover_earlier.py) with
`--save`. The dated documents and two-reader caches are local.
A fresh reader check uses the existing additional modules directory
`artifacts/takeover-20261224/filing-readers30/modules` and
`--refresh`. The earlier 2020 receipts keep their own scope.

| Evidence | SHA-256 |
| --- | --- |
| Initial pair | `ce3cf88edd8b0291d2d1267bc6bb2da62840539d8cf49fdcf134c637783eeb28` |
| Three pairs | `e0fa094186135a632febd200c97215bb70cdbd376eb692b3fa3f902f8ad31933` |
| Four original document receipts | `b14d1a05dfe682f259b8e71285d533c47429270490f0d4e58d3263c6e2c4c0a9` |
| Four text versions | `67f6470f041e5bf8ffb7f9e957185ebe3ca802dd2ec0a4414d52526c606d0b74` |
| Activity and document checks | `1ee22f10dadef654d9840de3e0644c89ee60b6672cc0ed9076b23b84670add12` |
