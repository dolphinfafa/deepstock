# 2026-12-14 Portfolio research kit Phase 1

## Intent

Build the shared monthly portfolio backtesting framework's Phase 1, as approved by the owner on 2026-12-14. Use synthetic data only. Real-market studies stay blocked until review and data admission.

## Changes

- New package `src/deepstock/research/portfolio/`: panel, asof, universe, construct, costs, execution, book, evaluate, nulls, synthetic.
- New tests `tests/test_portfolio_kit.py` (19 tests).
- New workflow doc `.agent/workflows/portfolio-research-kit.md`.
- Owner decisions encoded:
  - the A-share commission is configurable, with provisional 0.025% and a CNY 5 minimum;
  - ChiNext, STAR and BSE are excluded;
  - capital is CNY 200,000 long-only, with the 25% lot rule.
- No existing module, policy, schedule, SEC pilot file or data was changed.

## Verification

- Claude ran the tests in a cloud container (Python 3.13, numpy 2.5, pandas 2.3): `tests/test_portfolio_kit.py` 19 passed in about 15 s. Existing research-kit and SEC suites were unaffected.
- Not yet run in the deepstock environments on the server, Windows or Mac. That is Codex's review step.

## Open risks

- Dividend tax and odd-lot dividend handling are not modelled. Dividends are reinvested as fractional shares.
- The pre-2015 Shanghai transfer fee is a per-share approximation.
- The US SEC fee and FINRA TAF use current rates for all dates.
- The benchmark is the daily-rebalanced equal-weight eligible universe, close to close, while the book enters at the next open. The timing difference is about one overnight per month and is documented, not corrected.
- The fast path ignores intra-period weight drift and partial fills. It is used only for the null distribution, and it is checked against the exact simulator on synthetic data.
