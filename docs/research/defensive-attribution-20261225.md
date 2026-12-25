# Defensive ETF loss attribution, December 25, 2026

Keep observation only. The [fixed controls](../../.agent/workflows/defensive-etf-observation.md)
remain unchanged. The three losing test windows were already negative
before modeled trading costs. The first two lost most on gold. In the
third, equities and the short Treasury allocation lost together.
The latest trailing Sharpe of 0.4353 remains below 0.50. Three negative
windows exceed the limit of one. Risk review remains outstanding.

## Reconciliation

The quantitative node preserved eight report and price files as a separate
immutable research copy through December 24. The [offline auditor](../../scripts/report_defensive_attribution.py)
requires all eight SHA-256 pins, the frozen configuration, consistent data
versions and matching dates. The original policy and source version were
`404e1d3791e2bebfdd79a4f6a815c1b7991783d5b49de89988c0cd818d48143a`
and `06c59ad7b54dd241b9f4220be495a17d5ea3b5e4476a4f51a6568b468a949b98` respectively.
Reproduce on that host in the deepstock Conda environment.

```sh
conda run -n deepstock python -m scripts.report_defensive_attribution
```

For all 20 existing windows, replay the prior target's executed weights
against the same adjusted prices. Check both sides of turnover, costs,
gross and net returns, portfolio and benchmark wealth, dates and window
metrics against the original artifacts. Each window comprises 252 sessions
after its original 504-session history. Its ID is zero-based. The trailing
252 sessions are a separate overlapping diagnostic. No new weights, market
queries, orders or changes to the observation process were made.

| Window | First date | Last date | Gross | Net | SPY | Drawdown | Sharpe |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 5 | 2011-11-18 | 2012-11-20 | -0.6734% | -0.8325% | 16.4288% | -4.3333% | -0.1816 |
| 9 | 2015-11-23 | 2016-11-21 | -2.0305% | -2.2332% | 7.4431% | -3.3974% | -0.4808 |
| 15 | 2021-11-24 | 2022-11-23 | -9.7026% | -9.8110% | -12.7464% | -10.5213% | -2.0194 |
| Last 252 | 2025-12-24 | 2026-12-24 | 3.4492% | 3.3599% | 8.7916% | -5.7942% | 0.4353 |

## Net return contributions in percentage points

| Window | SPY, QQQ, IWM | TLT, IEF | GLD | SHY | Trading costs |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5 | -0.7896 | 2.5497 | -2.6189 | 0.1847 | -0.1584 |
| 9 | -1.7447 | 2.2735 | -3.0924 | 0.5345 | -0.2040 |
| 15 | -5.5381 | 0.0000 | -0.7037 | -3.4555 | -0.1137 |
| Last 252 | 1.3983 | 0.0000 | 0.9634 | 1.0872 | -0.0890 |

Multiply each day's return contribution by prior net wealth, starting the
window at one, then sum by group. The five columns reproduce the compound
net return before rounding. Gross performance compounds the separate
daily gross path. Its difference from net can differ from the linked fee
column. SHY is an interest-rate exposure with a variable price.

- In window 5, intermediate and long Treasury exposure almost offset
  the gold drag. Equity exposure and trading costs added to the loss.
- Window 9 repeated the gold loss and had a larger equity drag.
- Window 15 had zero linked contribution from IEF and TLT. Equities
  and SHY together contributed -8.9936 points. The portfolio lost
  about 2.94 points less than SPY while still experiencing a large loss.

Of 18 windows with positive SPY returns the strategy finished ahead in
two and lost money in two. Of two windows with negative SPY returns it
finished ahead in both and lost money in one. There were no flat windows.
These are descriptive counts from the same saved history. Two falling
windows cannot support a general downside-protection claim. Continue
monitoring the unchanged allocations and execution evidence. Any rule
change would need its own study and the existing review process.

## Daily records and monthly targets

**The observation counter does not measure replication of the monthly
backtest.** Check the original plans separately. All 48 recorded targets
can be reproduced from a prefix of the same December 24 export. On 21
dates the saved target differs from the target for that day in the
full monthly report. Each difference moves 20 percentage points of
capital, measured as half the sum of absolute weight differences.
This is a target comparison. It estimates neither fills nor lost returns.

The [backtest](../../src/deepstock/strategies/us/backtest.py) selects
the last date present in each calendar month. The [plan generator](../../src/deepstock/paper_plan.py)
uses the final target. A truncated input therefore treats its final date
as a rebalance date even when the exchange has another session in that
month. Adding later rows can change the reported target for that same
date. A one-session shift of execution does not address this difference.

| Recorded sessions by XNYS calendar | Same target | Different target |
| --- | ---: | ---: |
| Actual month-end | 3 | 0 |
| Other trading day | 24 | 21 |

The December 24 row was itself the last row of the audit export, so
agreement there cannot test a later extension. All 21 differences occur
within the clock window below. 19 also have a direct historical version
link. The prefix and full-report comparison holds the input version
fixed. This isolates the endpoint effect without attributing differences
to vendor corrections. The 20 historical windows are still internally
consistent with their own saved report.

### Calendar and extension check

Four actual XNYS month-ends fall inside the observation interval. Use
the calendar's next scheduled session to test a month boundary even when
the price file stops today. This comparison reads no future price.

| Month-end | Plan recorded in the clock window | Linked original export |
| --- | --- | --- |
| August 31 | Yes | No |
| September 30 | Yes | No |
| October 30 | Yes | Yes |
| November 30 | Missing | Missing |

Only October 30 has both the on-time observation and its original file
at a scheduled monthly decision. Across all dates, nine on-time,
version-linked plans agree with the monthly report. One of the nine is
the December 24 endpoint, leaving eight matches where a later row was
available. Neither count replaces the existing governance total.

The [synthetic checks](../../tests/test_defensive_observations.py) compare
all 252 daily prefixes of the 2024 schedule with the month boundaries on
the full calendar. Use [the existing boundary rule](../../src/deepstock/research/portfolio/book.py)
with one additional scheduled date and no price for that date. A separate
fixture uses constant artificial prices with three single-day changes.
For all 42 prefixes from October 31 through December 31, the targets
calculated only on scheduled month-ends and carried between them stay
unchanged when more rows are appended. November 29 is an early close
and a month-end. December 24 is an early close inside a month. A spike on
November 27 or December 24 affects the truncated endpoint calculation
but leaves the calendar-based monthly target unchanged.

These examples isolate a timing difference under a fixed calendar. They
do not simulate a schedule revision after an unexpected exchange closure.
A later calendar change would require a new dated record. The calendar
check is confined to the offline audit and its synthetic tests. The
current generator, observation history and policy remain unchanged.

### Recording and versions

From the effective August 31 policy through December 24 the XNYS calendar
has 82 sessions. The unmodified governance snapshot counts 48 distinct
plans over 117 calendar days through its December 25 Shanghai decision.
There are 34 dates without a record in six intervals. September 8,
September 15-17, September 24, October 13-20, November 11 to December 3
and December 14-22 contribute 1, 3, 1, 6, 16 and 7 sessions respectively.
Do not count a repeated attempt, backfill a missing record or infer that
an absent plan would have carried the same target.

- Every plan ID, recorded allocation, strategy, configuration and status
  matched a unique scheduler generation before its observation. All 48
  sum to one and meet the 20% individual risk-asset cap.
- Under the current clock, 46 were generated and recorded strictly
  after the close and before the next open. The September 22 and 23
  plans were generated and recorded **after the following open**.
  Retain them as historical records. This check applies the current
  test retrospectively and does not rewrite the original count.
- 28 plans link directly to an immutable local export, all inside the
  clock window. Each raw and cleaned checksum, common-inception exclusion,
  import clock, final data day and resulting target matched. The 20 older
  plans lack a version link. A later reconstruction can verify mechanics
  but cannot establish which input was present originally.

The [offline check](../../scripts/report_defensive_observations.py)
reads the frozen comparison files, historical observation ledger and
scheduler outputs on the quantitative host. It accepts later log entries
without treating duplicate attempts as original plans. It also verifies
the referenced local data exports. Run in the deepstock conda environment
with `python -B -m scripts.report_defensive_observations`.

| Normalized record set | SHA-256 |
| --- | --- |
| Effective observations | `814d4d19c60866c1578804e0c00685d038c5f90cbe3c904d3f2173d3f7cd91d6` |
| Matched generated plans | `b10a8d6bca5c61a95dbd71da5f8c577d1ca7a48fefe5c11c2729cda32d38172c` |

For the next review, distinguish an informational daily target from a
monthly rebalance. A monthly implementation would need the actual last
exchange session established in advance and an unchanged target between
such dates. Test that extending a historical input preserves earlier
monthly targets before considering a change. Preserve all historical
records, the frozen configuration and the current observation clock.
Any changed implementation requires separate review and prospective
evidence. No order path or observation schedule was changed.
