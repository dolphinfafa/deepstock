# What the existing archives can support

December 28, 2026, China time. **Recommendation for discussion only.**
Consider one independent US sector ETF rotation study before underwriting
an individual-stock panel. The ETF inputs have fewer unresolved gaps and
allow a simple equal-weight control. The history is short. This audit says
nothing about profitability. No study, admission, or order is authorized.

## Evidence behind the choice

| Direction | Evidence | Decision for now |
| --- | --- | --- |
| US sector ETFs | All nine sector funds observed on the first warm-up date and SPY have complete daily fields through 2024. Requiring all eleven reduces 120 potential month-ends to 67 with a 253-session history. | Discuss the fixed nine first. Verify the historical fund list and mandate changes before relying on it. |
| US individual stocks | Continuous fields for 99.40% of member-months. In 82 cases a next-session open exists but the next month-end close is absent. | Defer. Reconcile exits, actions and proceeds before any panel admission. Track B remains parked. |
| New A-share stock rules | Removing earnings would avoid one problem. In the [C1 sensitivity check](c1-h7-results-20261228.md), market and status changes alone displaced 3 concentrated slots. That count is specific to C1. | A separate hypothesis would require its own dated eligibility, halt, limit and exit checks. Do not infer admission or reopen C1. |
| SEC filings and new sources | [H7](c1-h7-results-20261228.md) had an upper envelope of 845 versus 900 required. [Massive probes](massive-access-20261225.md) did not demonstrate long historical consensus or a complete daily replacement. | Keep collection. No new event family, filing-text study, subscription or retry. |

Preserve [Defensive ETF](defensive-calendar-vintages-results-20261228.md)
and [ADX](adx-continuity-20261225.md) observations and their review gates.
The sector proposal would stay fully in equity sectors apart from rounding
cash. Defensive rotates across asset classes and can reduce equity exposure.
Both use relative strength, so any later evidence must disclose this overlap.

## Inventory audit

Run on the quantitative computer in Conda deepstock from the repository root.

```sh
conda run -n deepstock python -B -m scripts.report_us_inventory_fields
```

Compare with [aggregate output](us-inventory-fields-20261228.json).
The [reader](../../scripts/report_us_inventory_fields.py) pins the effective
membership capture, unpadded stock inventory and benchmark manifest.
It verifies registered stock files and individual ETF digests locally.
2014 provides warm-up. Only the 120 XNYS month-ends in 2015-2024 enter
the counts. No use of 2025 onward for field tests, no portfolio construction
and no realized returns. The dates overlap previous development research.

**Stocks.** Effective month-end membership gives 708 distinct securities,
501-506 per month. Membership is known by effective date, with no inferred
announcement time. History can precede index entry. Count each name once
per month and require positive finite observations without filling gaps.

| Month-end fields | Member-months |
| --- | ---: |
| Members / present raw close | 60,503 / 60,503 |
| Consecutive adjusted closes for 63 / 126 / 253 sessions | 60,426 / 60,330 / 60,141 |
| Volume for all last 20 sessions | 60,492 |
| Raw close, 253 adjusted closes and 20 volumes together | 60,141 |
| Of those, raw close above USD 100 / 500 / 1,000 | 25,032 / 1,870 / 592 |

Joint coverage never fell below 494 names or 98.01% in any month.
Leave December 2024 unpaired. Of 59,641 prior joint observations, 14
across ten months lack the next open, including 13 missing every open
through the following month-end. Separately, 95 lack the following
month-end close, including 82 with a next-session open. These counts
overlap. They describe the entire input universe, not hypothetical trades.
Never drop a name based on a future gap or infer a delisting or zero recovery.

**ETFs.** Require positive raw open, raw close, adjusted close and volume.
The nine sector files with a valid row on January 2, 2014 cover all 2,768
XNYS sessions through December 2024. SPY covers the same dates. None of
the 1,080 sector month-end raw closes exceed USD 500. Including the two
later series leaves 1,645 common sessions. The archive was assembled
later for benchmarking, so completeness cannot prove the list was
exhaustive in 2014. Old and new sector definitions may also differ.
Daily open presence alone proves neither fill quality nor executable size.

**Cost scale.** Under the repository's [USCost model](../../src/deepstock/research/portfolio/costs.py),
buying then selling at an unchanged synthetic USD 50 per share costs the
following in basis points of order value, including both sides and slippage.
The model approximates regulatory fees and is not a verified account quote.

| Value per order | Shares | Base | Stress |
| --- | ---: | ---: | ---: |
| USD 100 | 2 | 220.31 | 250.31 |
| USD 500 | 10 | 60.31 | 90.31 |
| USD 1,000 | 20 | 40.31 | 70.31 |

These are individual round trips, not annual costs. A broad statistical
portfolio and a small whole-share implementation answer different questions.

## Smallest proposed experiment, subject to owner review

1. Check dated evidence for the initial nine and their mandate changes.
   Require a reviewed US panel with corporate actions, raw opens,
   dividends, split handling and month-end calendar tests under the
   [portfolio rules](../../.agent/workflows/portfolio-research-kit.md).
   Stop if membership, valuation or exit treatment cannot be defended.
2. Freeze one question before computing returns. Does holding the three
   strongest of the nine, equally weighted, improve net performance over
   equal weights in all nine? At month-end t use the ratio of adjusted
   closes P(t-1) / P(t-12), with offsets in calendar months and the
   final exchange session of each month. Break ties alphabetically. Use the same next
   trading open, whole shares, cash and costs for both portfolios.
   Compare with SPY separately to expose the opportunity cost.
3. Register a single primary comparison, cost stress, turnover, drawdown,
   uncertainty and stop criteria. Count only fully realized periods
   within development. Do not treat 120 snapshots as independent trials.
   No lookback search, leverage, timing overlay or substitute funds.
   Leave sealed dates closed. Any independent confirmation needs its
   own approved sample or forward observation.

The next decision is whether to invest in the first evidence check.
No trading account, new service or change to the existing collectors is needed.
