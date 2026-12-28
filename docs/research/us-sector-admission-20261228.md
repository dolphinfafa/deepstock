# US ETF development admission | December 28, 2026

**Pass for one development comparison under the [recorded protocol](us-sector-protocol-20261228.md).**
The historical [first review](us-sector-inputs-20261228.md) remains
blocked for the reinvestment simulator. Only the new explicit cash path
and the [pinned development receipt](us-sector-admission-20261228.json)
qualify. No eligibility for stock studies, strategy deployment or sealed
dates. Codex reviewed the evidence before computing real market scores.

## Review record

- Policy commit `dbb7b84` preceded data admission. The [platform checks](us-sector-platform-20261228.json)
  reproduced the previously evaluated Defensive calculation on its own
  Massive archive. It has adjusted closes only. For that compatibility
  test alone we reconstructed prior-close execution, constant daily
  weights and the original target-change cost convention. The cumulative
  difference was below 0.000001 percentage points over 1,254 sessions.
  There is no estimate of actual opening fills from this comparison.
- Windows synthetic test with 4,032 rows, 5,500 symbols, 185 decisions
  and 1,000 fast controls took 263.688 seconds and 2,552,807,424 bytes
  of peak working set. This test measures scale. Sector controls must
  still use the whole-share simulator.
- Revision `50a6b5c` passed the 56 focused tests on the Mac, isolated
  development server and quantitative computer. The [cash simulator](../../src/deepstock/research/portfolio/etf_execution.py)
  releases actual entitlements after payment. Hand checks cover prior
  ownership, staggered payments, zero versus high modeled cash in lieu,
  two settlement lags, costs and split-adjusted pending units.
- The Windows capture and offline replay produced identical aggregate
  receipts. The registered restricted slice contains 27,680 observations
  for the primary assets plus ten XLRE sessions solely for distribution
  handling. The 443 action keys, units and dates survived cleaning.
  No input exclusions. All prior-volume checks passed at USD 10,000.
  Realized simulated orders remain subject to their individual caps.
- The panel was saved, reopened and checked for exact matrix equality.
  The 119 opening dates run from February 2, 2015 through December 2,
  2024. All 2,475 close-to-close factor rows align. The final liquidation
  is an open only, with no closing price or terminal distribution needed.
- No overlapping XLRE distribution occurred in the child window.
  Observed child highs there were below the USD 100 sensitivity price.
  The actual broker cash in lieu and fees remain unknown. The two
  fractional settlement cases are explicit scenarios, not statements
  about a broker. Stress the child sale delay independently. Reject
  unliquidated units or unresolved claims.

Run `conda run -n deepstock python -B -m scripts.prepare_us_sector_panel`
on the licensed node to verify. The original `--create` registered the
extract once and saved the checks without computing returns. Preserve
the private source files, derived panel, admission receipt and their
versions on that computer.
