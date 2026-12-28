# Dated reconstructions for 272 indicator observations in the C1 development history

December 28, 2026 in China. The [planned
comparison](cn-monthly-indicator-reconstruction-plan-20261228.md)
finds a prior public document for **270 of 272 observations**
on their own dates. On the other two, the dated
disclosure first qualifies at a later cutoff. The
[private server copy](../../scripts/report_cn_monthly_indicator_reconstruction.py)
contains both versions and the precise sources. The active
reader and all vendor responses are unchanged.

| Evidence and proposed fields | Dates | Prior on day | Direct month-ends | Links in 250 sessions | Links in last 20 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [002563 registration](https://static.cninfo.com.cn/finalpage/2014-04-16/63850640.PDF#page=1), unrestricted count and capitalization | 219 | 218 | 11 | 2,691 | 216 |
| [002862 distribution](https://static.cninfo.com.cn/finalpage/2020-05-23/1207851921.PDF#page=2), both share counts | 34 | 34 | 1 | 158 | 31 |
| [002862 interim classification](https://static.cninfo.com.cn/finalpage/2020-08-19/1208196082.PDF#page=35), both share counts | 4 | 3 | 0 | 16 | 4 |
| [603882 exercise](https://static.cninfo.com.cn/finalpage/2020-09-17/1208449730.PDF#page=5), total count and total capitalization | 15 | 15 | 1 | 37 | 19 |
| Distinct observations | 272 | 270 | 13 | 2,902 | 270 |

The links touch 31 issuer-months. The 20-session links
are included in the 250-session totals. No additional
episode is inferred for an issuer with two categories.
The remaining 389 distinct day questions stay in the
[625-month register](cn-monthly-source-register-results-20261228.md).
Every one of the 13 immediate comparisons reproduces
its [prior input digest](cn-monthly-cutoff-classes-results-20261228.md).

## Timing and rounding

- The [separate reader](../../src/deepstock/research/portfolio/adapters/cn_disclosures.py)
  tests the original issue identity, code, date, printed
  units, two market products and turnover. It rejects an
  unverified amount, a future observation, an earlier clock
  applied to a later proposal and a second application.
  The first Senma receipt is dated April 16, 2014 and the
  later classification August 19, 2020. Keep both days
  unchanged. Their first reviewed monthly uses are April 30
  and August 31 respectively, with 12 and four links.
- A strict test placed 267 rates inside the four-decimal
  interval. April 24, December 10 and 29 of 2014 and
  January 14 and 19 of 2015 fall exactly on its lower
  midpoint. All five positive percentages round up.
  The second source gives the exact midpoint to six
  decimal places on each. None is a direct month-end.
  For the other issues the second display often pads
  a four-decimal number. Treat it only at supported
  precision. All 272 pass at four decimals, 220 also
  fit the six-decimal interval.
- Preserve the [70 million registered amount and the
  48,914,550 executive distinction](cn-turnover-notices-results-20261227.md).
  The 002862 proposal divides both printed counts by ten.
  It does not infer a release of executive holdings.
  The [exercise comparison](cn-share-exercise-20261226.md)
  uses the September 17 notice and September 22 trading
  date. The later quarterly is excluded from setting
  amounts. Preserve the separate 205,000 transfer condition.

The targeted intervals were selected after the discrepancies
were known. Their arithmetic cannot demonstrate [historical
delivery](cn-monthly-clock-results-20261228.md), actual
transfer rights, sample admission or a performance effect.
No real signal, position or sealed input was calculated.

In server Conda deepstock with the retained document readers,
run `python -B -m scripts.report_cn_monthly_indicator_reconstruction --save`.
The CLI only emits counts, guards and proof
`77332cef542b5a1769dcc29550a4e1840527d57faa1786cc0b5c9bcc8c12b073`.
[Full-session replay](cn-monthly-indicator-replay-results-20261228.md)
checks what the unchanged adapter would actually consume.
