# US sector rotation | Development decision, December 28, 2026

**Shelve the original nine-fund, top-three rule.** It grew more slowly than
both controls under every registered settlement and cost case. It had
a smaller drawdown, the only passing check out of twelve. Stop at the
development result. Keep 2025-2026 sealed. No parameter search, shadow
allocation, paper order or live launch follows.

[Protocol](us-sector-protocol-20261228.md) · [Admission](us-sector-admission-20261228.md) ·
[Aggregate trial record](us-sector-results-20261228.json) ·
[Open issues for discussion](us-sector-review-20261228.md)

## What the same USD 10,000 bought in the simulation

At each month-end, rank the original nine US sector ETFs by the ratio
of adjusted closes one and twelve months earlier. Buy the top three at
equal target weights. Compare with monthly equal targets in all nine and
a monthly SPY target. Use raw next-session opens, whole shares, prior-close
sizing, uninvested cash, modeled fees and 10 bp slippage per side. Include
first purchase and final liquidation. Dividends are gross of investor taxes.

| Base case | Final USD | Annualized growth | Maximum drawdown | Annual one-way turnover | Costs USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rotation | 27,858.08 | 10.98% | -29.88% | 263.34% | 1,130.49 |
| Nine equal | 29,443.84 | 11.61% | -35.93% | 27.17% | 512.35 |
| SPY | 34,929.97 | 13.56% | -33.34% | 13.03% | 60.03 |

The account paths cover 118 complete monthly intervals from February 2,
2015 to the December 2, 2024 liquidation open. Annualized growth uses
the wealth ratio raised to 12/118. Drawdown uses daily closing wealth
plus initial and final wealth. SPY is an implementable comparator with
12 modeled fills and two cash-limited buy shortfalls in the base case.
The sector books had no such shortfalls. No account went negative.

The rotation account ended USD 1,585.76 behind the nine and USD 7,071.89
behind SPY. Despite fewer fills than the nine (354 vs 564), rotation
traded USD 794,046 in two-sided notional versus USD 89,117. The modeled
slippage difference was USD 704.93. Total direct charges were USD 618.14
higher. This is an accounting comparison of the observed paths. Changing
costs can change affordable units and subsequent returns, so subtracting
the fees does not identify a cost-free strategy.

## Was there evidence of an edge?

| Registered check | Observation | Decision |
| --- | --- | --- |
| Mean monthly excess over nine, HAC t at least 2 | -0.37, four lags | Fail |
| Positive compounded excess in at least six entry years | 2 of 10 | Fail |
| Strictly above the matched 95th percentile | Beat 408 of 1,000 | Fail |
| Drawdown within five percentage points of SPY or better | 3.45 points shallower | Pass |
| Higher annualized growth in each comparison | 0 of 8 | Fail |

Annualized arithmetic mean excess over the nine was **-0.66 percentage
points**, with an approximate 95% HAC interval of **-4.15 to +2.84
points**. This differs from the compounded growth gap of -0.63 points.
The interval includes zero. The study failed to demonstrate an advantage.
It cannot establish that the effect is always negative.

Only the 2020 and 2022 entry-year groups won, by 7.38 and 13.52 points.
The weakest group was 2016 at -8.55 points. The first and last groups
contain 11 periods each. Years refer to entry opens, so the groups are
not calendar-year fund returns. The randomized controls retained exactly
the same number of names at each change. Their 95th percentile was
+2.64 annualized points over the nine. The empirical upper-tail p was
0.592. Rotation beat only 32 of 84 fixed equal-weight triples under the
same comparison.

The daily six-factor regression estimated annualized alpha of -1.89%
(t = -0.96) over 2,475 aligned dates. The first date starts with cash
and the final open-only sale is outside this diagnostic. The one-trial
deflated Sharpe probability of 0.385 describes this registered comparison
only. It cannot correct for earlier momentum research or reused history.

## Cost and distribution sensitivity

| Annualized growth | Rotation | Nine equal | SPY |
| --- | ---: | ---: | ---: |
| Base | 10.98% | 11.61% | 13.56% |
| Stress, 25 bp per side | 10.07% | 11.54% | 13.55% |
| High fractional value at base cost | 10.98% | 11.72% | 13.56% |
| Delayed child sale at stress cost | 10.07% | 11.54% | 13.55% |

The high case credits USD 100 times the fractional quantity, versus zero
in the base case. The delayed case sells delivered whole units on the
fifth subsequent open. The two stress rows differ below the displayed
precision. No claim is made about an actual account's payment or taxes.

## Verification

Code `7c41b4c` wrote exactly one stage-one row on the quantitative
computer with no holdout. The independent reader checked the ranks,
12 account paths, 29,724 daily balances including endpoints, opening
wealth, unit counts, cash, receivables, costs and the HAC and percentile
calculations. The reader checks the distribution of stored scores. It
does not simulate a second trial. All prices and per-asset evidence
stay on the licensed host. In Conda deepstock, verify without `--run`.

```sh
conda run -n deepstock python -B -m scripts.run_us_sector_study
conda run -n deepstock python -B -m scripts.verify_us_sector_study
```
