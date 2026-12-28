# US sector rotation | Development protocol, December 28, 2026

This records the research choices for finishing the [proposed cycle](research-options-20261228.md).
The [input review](us-sector-inputs-20261228.md) already examined coverage,
calendar, issuer events and the synthetic settlement clock. No portfolio
selection or return has been inspected for this idea. The theme overlaps
earlier momentum work. Treat this as one exploratory development test.
The owner requested completion of the cycle and a record of problems.
The thresholds and assumptions below are research decisions by Codex,
not owner-confirmed account terms. No production registration, broker,
orders, holdout, retuning, second variant or purchase.

## Fixed question

Does owning the strongest three of the **original nine tradable funds**,
equally weighted, improve net results over monthly equal weights in all
nine? Strength may persist if leadership diffuses slowly. It may reverse,
or costs and concentration may consume any benefit. Industry definitions
change, so this is a historical fund test. The cohort excludes later
sector launches. Also report SPY separately. Use the [machine-readable
policy](../../config/us_sector_rotation_v1.json) and a single ledger row.

## Admission before ranking

- Reproduce the prior checks, issuer hash, raw and adjusted open scale,
  XNYS coverage and corporate actions within USD 0.001 per share.
  Register restricted development extracts locally. Check every source
  and round-trip the panel. No substitution of a newer export.
- Exercise the frozen Defensive calculation on its own archived Massive
  data as an isolated compatibility check. Require total return within
  0.5 percentage points under that legacy convention. Its dates and
  outputs are never supplied to sector research. Run a synthetic scale
  check with 5,500 columns, about 16 years and 1,000 fast nulls on the
  quantitative computer. Require under 600 seconds and 4 GB.
- Check the whole-share execution path using synthetic controls, including
  prior-day ownership, ex-date trades, split treatment, cash limits, costs,
  next opens, terminal liquidation, late payments and in-kind settlement.
  Verify the control clocks and the independent cash ledger. Reject
  unresolved price gaps, unsupported actions, missing or excessive
  capacity, unexpected child distributions during ownership and unmatched
  factor dates. Review the admission report before computing scores.

## One experiment

Use the January 2014 warm-up, with January 2015 through October 2024
signal months inclusive. Select the top three by the ratio of the adjusted
close one month back to the close twelve months back. Use the exchange's
final session in both offset months, ticker order for ties, no hold
buffer. Rebalance all three books to equal target weights within the
selected set. No leverage, hedge, rate on cash or tax assumption beyond
gross distributions before investor taxes.

Size whole units using prior-close NAV and raw close with a 30 bp sizing
reserve. Fill at next raw open, sales first and alphabetical buys up to
cash. Expire unfilled buy remainders, record all shortfalls. Refuse
orders above 1% of prior volume, borrowing or failed sales. Use USCost
with 10 bp and 25 bp one-way slippage and modeled fees for every book.
Sold proceeds are reusable after the modeled fill. This is an opening
price simulation, not a guarantee of auction sequencing or settlement.

Recognize dividends on prior-close shares before ex-date fills. Keep
receivables marked in NAV but unspendable through payment day. No
reinvestment factor changes share counts. Sell received whole XLRE units
at the first subsequent session's open after payment. Retain the
fraction in the audit and conservatively write it down at release. In a
separate upper sensitivity credit USD 100 per fractional unit, verified
above observed highs in the event window. In a second sensitivity delay
the whole-unit sale to the fifth opening after payment at stress costs.
Do not claim a known broker settlement or vary either treatment after
results. Test all three books identically.

Use 119 opens, February 2, 2015 through December 2, 2024. The last is
a forced liquidation. Use pre-trade opening wealth at intermediate
boundaries, initial cash and final post-sale NAV. Each of 118 monthly
periods bears its opening costs and the last also bears liquidation.
Stop at that final open. Compare close-marked drawdowns including
initial and final wealth. Track trading cost, two-sided notional,
one-way annual turnover and residual cash. Annualize growth using
12 / 118. Calendar folds group by interval entry year including partial
first and last years.

## Decision fixed before any data admission

Require all of the following to justify further **discussion only**.

- Positive annualized growth advantage over both controls at base and
  stress and in both settlement sensitivities.
- Mean monthly base excess over the nine with Bartlett HAC t at least
  2 (four lags). Report arithmetic annualization and approximate 95%
  interval. At least six of ten entry-year compounded comparisons win.
- Beat the linear 95th percentile of 1,000 seeded base-cost randomized
  books on annualized mean excess over nine. Draw three uniformly at
  inception. Each month retain exactly the observed number of overlapping
  names uniformly and fill from the prior complement without replacement.
  This conditions on turnover counts only. Each draw uses the same
  account and ledger mechanics. Report the finite-sample right tail.
- Base peak-to-trough loss cannot exceed SPY's by over five percentage
  points.

Diagnostics cannot rescue failure. Compare all 84 equal-weight fixed
triples with monthly rebalancing. Report daily six-factor alpha on
aligned close-to-close observations excluding the final open-only sale,
and a single-study deflated Sharpe diagnostic. Neither corrects the full
research history. The short sample, overlapping lookbacks, development
reuse and fee uncertainty limit inference. No access to 2025-2026 sector
or SEC holdout data, even after a favorable result.
