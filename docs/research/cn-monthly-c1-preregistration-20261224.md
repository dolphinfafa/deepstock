# C1 monthly value and abnormal turnover

The [registration](../../config/cn_monthly_c1_v1.json) precedes panel
admission and any C1 return calculation. Its LF-normalized SHA-256 is
`d8a742a4d235eeada40a65a46e6b3e070242f241958f1d16e19b9a6ef452b81f`.
Four development dates, input availability, field names and the original
London Mac proposal were inspected before registration. No portfolio was
constructed. The study is independent of existing strategies and trading.

## Inputs and timing

Use the common SSE and SZSE session calendar. Start coverage in January
2010, including inactive and delisted securities. Preserve the separate
January 2021 to November 2026 archive for a single sealed holdout. The only
permitted work on that archive during admission is checking input integrity
and coverage. No cross-window return, factor scores, book or performance
output is allowed. Development remains January 2012 to December 2020.

- [Daily bars](https://tushare.pro/document/2?doc_id=27) are unadjusted.
  Convert lots to shares and thousands of yuan to yuan. Keep absent
  prices absent. Match [daily indicators](https://tushare.pro/document/2?doc_id=32)
  by date and permanent security identity. Convert capitalization to yuan
  using 10,000 and percentage turnover to a fraction using 0.01.
- Verify [price limits](https://tushare.pro/document/2?doc_id=183)
  and [suspensions](https://tushare.pro/document/2?doc_id=214) explicitly.
  A missing limit row does not establish an unlimited open. A missing quote
  does not establish a suspension. No shortcut from price bands to ST.
- [Name changes](https://tushare.pro/document/2?doc_id=100) give evidence
  for dated ST flags. Unknown start, undated or contradictory changes,
  intervals without coverage or unavailable historical identities remain
  unresolved. Current status cannot classify the historical universe.
- Use the actual publication date of [consolidated income](https://tushare.pro/document/2?doc_id=33)
  for each distinct vintage. Date-only publications become visible after
  the end of that date. Missing actual dates never inherit report dates.
  Conflicting values at an indistinguishable timestamp fail admission.
  The latest visible fiscal period wins. For a non-annual period, combine
  visible current YTD, previous annual and previous-year same-quarter YTD.
  A revision changes the series only on its own later publication. A missing
  component leaves TTM unavailable, without falling back to a stale period.

## Frozen decision

At the close of each prior month, apply exchange, listing, trading, age,
ST, float-size and lot filters in order. Rank only names with both inputs.
Use that same population for every comparison. One lot may cost up to
CNY 2,500 at the signal close. A strategy signal never sees the next open.
Use a 5% target per slot, including a buffer through rank 40. Value the
last session of 2020 without a fill, valuation or signal from 2021.

The combined score is the sole decision. EP and low abnormal turnover
alone are diagnostics. The fourth slot stays unused without a PIT sector
source. The gross eligible-universe comparison starts at the same next
open and follows a monthly buy-and-hold path. Retain cash on failed
entries and mark held suspensions only from verified prior closes.
Use no simplified random-return path for this decision. For each of
1,000 seeded portfolios, use identical filters, dates, buffer, constraints,
costs and full fills. Ties at the 95th percentile fail.

Use 252 times mean daily net excess and a Newey-West t-statistic with
the research kit's deterministic lag rule. Gross excess adds back the
annualized realized trading costs divided by average NAV. Require all nine
years with at least seven positive calendar-year compounded differences.
Apply every preregistered gate to the primary. One failed test retires
the study without tuning. Incomplete evidence blocks a decision. Record
one ledger row per evaluated variant with code, inputs and policy hashes.
Freeze and review before a single holdout, even after development passes.

Commission is an unconfirmed modeling assumption of 0.025% with a CNY 5
minimum. Stamp and transfer costs follow the dated kit schedule, with an
approximate pre-August 2015 Shanghai transfer fee. Fractional dividend
reinvestment omits dividend tax. These limitations preclude a claim about
actual realized costs. No brokerage interaction is part of this work.
