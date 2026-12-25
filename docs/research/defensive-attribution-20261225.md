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
