# Two different causes to investigate in the 576-day comparison

December 28, 2026 in China. The [registered unit checks](cn-monthly-quantity-precision-plan-20261228.md)
compare the [same native minute observations](cn-monthly-volume-resolution-results-20261228.md)
against both original daily distributors. The complete
differences and the incomplete grids have sharply
different behavior. Do not combine them as rounding
errors. A nearest-lot match cannot prove such a cause.

| Primary group | Seen | Native equal | Same nearest lot | Same floor lot | Same 10,000-share bucket | Ties in either |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Complete disputed, native equal | 213 | 213 | 213 | 213 | 213 | 0 |
| Complete disputed, different | 32 | 0 | 32 | 21 | 32 | 2 |
| Incomplete disputed | 61 | 0 | 0 | 0 | 2 | 0 |
| Ordinary | 268 | 256 | 268 | 267 | 268 | 4 |
| All observed | 574 | 469 | 513 | 501 | 515 | 6 |

- The two absent primary observations are both on
  000043.SZ. Retain the earlier alternative grid.
  The 213 complete matches include the [two sole 15:00 labels](cn-monthly-isolated-close-results-20261228.md).
- Among 32 full discrepancies, 30 have [untied bounds](cn-monthly-priority-checks-results-20261228.md).
  The absolute difference is 1 to 48 for 13, 1 to 49
  for seven. For ten, the minute sum exceeds daily
  by 1 to 98. The other two (600793.SH on August 2 and
  600862.SH on May 3, 2012) have a half-lot tie in at
  least one source. The 12 ordinary differences have
  six, five and one untied case in these three groups.
- Of the 61 [single missing labels](cn-monthly-minute-gaps-results-20261228.md)
  on 60 names, 59 cross a 10,000-share boundary.
  Only 600365.SH and 600681.SH on August 2, 2012
  stay in the same bucket. All eight incomplete early
  slots cross a boundary. Neither location nor a
  coarser bucket supplies the missing volume or time.
- The boundary follows from the [registered](../../config/cn_monthly_c1_v1.json)
  100-share lot and 1 percent convention. This is a
  test of two integer quotients, independent of prices,
  account size, holdings, odd-lot exits or any order.
  Equal buckets do not admit either record.
- The primary results hold against both daily sources.
  Of 110 earlier alternate sums, 11 agree exactly with
  the first daily source and ten with the second. The
  one change is the [eight-share daily conflict](cn-monthly-volume-exception-results-20261228.md).
  Fourteen agree to nearest lots and 18 with floored
  lots against the first source. No scaling is applied.

## Additional public inventories

The [other repository](https://huggingface.co/datasets/jobs-git/StockChina-Minute/tree/ba9bd002290c7e3b1f7d8fcc3d7045286d28b2be)
lists 1,450 Shenzhen CSV files and no Shanghai files,
despite the broader description. Windows retained the
public metadata only, SHA-256
`c97b8463972c3b49b0e2fd356177c2531bfdf7acb1c7f9f89f413bed0f35cd07`.
The [separate monthly archive](https://insogao.github.io/a-stock-quark/datasets/stock-1m.html)
lists three parts each under stock/1m/2012 for March
and August. The public browser view of the shared
directory required login to download the manifest.
No login, cloud copy, installation or subscription.
No coverage or source independence claimed.

After the two Windows checks replay in server Conda
deepstock using `python -B -m scripts.report_cn_monthly_quantity_precision --save`.
Digest `2dad0db9a34e790008c1f4ab42f7b56e769ff0b379f4edaf78b2cc9b8fad577c`.
Every blocked observation remains unchanged.
