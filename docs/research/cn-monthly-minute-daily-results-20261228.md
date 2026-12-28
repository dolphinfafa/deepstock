# Independent daily share checks on the original 576 issuer-days

December 28, 2026 in China. The [daily evidence plan](cn-monthly-minute-daily-plan-20261228.md)
covers all 307 original monthly questions and 269 paired
ordinary observations. The second daily distributor agrees
with the original share count on 575. None of the failed
minute checks gain an exact total from the second feed.

## Source coverage

- Verified 734 earlier daily observations and 997 separate
  supplemental observations. None coincided with these 576
  symbol-date keys. All original flags showed active daily
  trading, with 382 special-treatment and 194 other labels.
- The server read only unadjusted volume and status keys
  through the existing pinned BaoStock SDK. The 305 requests
  covered 38 single days, 265 pairs and two four-day spans,
  strictly consecutive on the registered trading calendar.
  A four-observation Shanghai and Shenzhen pilot preceded
  the rest. All records are positive and preserve both
  prior status flags. The requests did not read prices.
- Daily agreement cannot confirm exact execution times.
  Both vendors may use related underlying information.
  There was no purchase or new account.

| Group | Sessions | Daily agreement | Complete minute agreement | Full grid difference | Partial | No file |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Monthly | 307 | 306 | 213 | 32 | 61 | 1 |
| Month end and first session | 66 | 66 | 51 | 6 | 8 | 1 |
| Ordinary | 269 | 269 | 256 | 12 | 0 | 1 |
| Ordinary for those first two slots | 59 | 59 | 56 | 2 | 0 | 1 |

The sole daily divergence is 000751.SZ on August 6, 2014,
in sessions two to five. The first minute sum agrees with
neither daily quantity. Leave the three quantities separate.
The two daily series agree on all 61 partial grids, 31 of
the 32 other monthly differences, the missing January 2012
security and the twelve ordinary differences. Neither date
coverage nor equality admits a historical price.

In Conda deepstock on the server, replay offline in order.

```bash
python -B -m scripts.cn_monthly_minute_daily --first --save
python -B -m scripts.cn_monthly_minute_daily --save
```

- Plan `f6b0ff5d11b11e374fbeff3fd4e7955487b470204159da74a6188fe6fa194bde`
- Pilot `bef7994860ba912e2d12cd6664613ddc02ce06b286f85a5c5e07f39ce58fe378`
- All `c95b26ac5b09ccbc4cb32517da00ce14303bb858754e2f3faaf5f100b3558ce7`
