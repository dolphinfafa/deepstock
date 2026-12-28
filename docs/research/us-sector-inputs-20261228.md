# US sector ETF input review | December 28, 2026

**Keep the US performance gate closed.** The initial nine-fund list is
documented and the price and distribution files reconcile. The existing
simulator can spend distributions too early and sell fractional parent
units. The separate accounting reference resolves timing in isolation.
It is not connected to execution. This is an input review of the
[earlier proposal](research-options-20261228.md), with no ranks, strategy
returns, holdout evaluation, trial registration or orders.

## What the universe means

The [Trust's 2013 annual report](https://www.sec.gov/Archives/edgar/data/1064641/000095012313010200/b30273a1nvcsr.htm)
lists exactly XLY, XLP, XLE, XLF, XLV, XLI, XLB, XLK and XLU as tradable.
This supports a fixed cohort of funds known at inception of the study.
It does not establish constant industry exposures or comprehensive
coverage of later S&P 500 sectors. Keep the original instruments, never
backfill XLC or XLRE as choices, and disclose the missing later sectors.
An XLRE entitlement is an asset even when it cannot be selected.

| Effective change | Implication |
| --- | --- |
| After September 16, 2016 | Real estate other than mortgage REITs left Financials. [The distribution ratio](https://www.sec.gov/Archives/edgar/data/1419828/000156459021021224/gs-424b2.htm) was 0.139146 XLRE per XLF. [State Street's filing](https://www.ssga.com/library-content/products/fund-docs/etfs/us/tax-documents/US-Form-8937-XLF-Signed-New.pdf) confirms September 19 ex and September 22 payable. Do not read the workbook amount as USD or credit the tax value again. |
| After September 21, 2018 | The [Trust supplement](https://www.sec.gov/Archives/edgar/data/1064641/000119312518196887/d578872d497.htm) documents transfers from Technology and Consumer Discretionary to Communication Services. A fixed cohort loses those exposures. |
| After March 17, 2023 | [Financials mandate update](https://www.sec.gov/Archives/edgar/data/1064641/000119312523073685/d440793d497.htm) under the revised GICS structure. Preserve actual fund history. |
| September 23, 2024 open | [S&P DJI changed quarterly weight caps](https://www.spglobal.com/spdji/en/documents/indexnews/announcements/20240903-1474128/1474128_sp-select-sector-indices-results-20240903.pdf). Concentration rules vary through time. |

These are documented breaks, not a daily reconstruction of constituents.
Compare any future proposal with the same nine equally weighted and
with SPY separately. The two benchmarks answer different questions.

## Input checks

On the quantitative computer run the [offline reader](../../scripts/report_sector_etf_inputs.py)
in Conda deepstock and compare with [the aggregate receipt](us-sector-inputs-20261228.json).

```sh
conda run -n deepstock python -B -m scripts.report_sector_etf_inputs
```

Use the pinned Norgate benchmark archive and the [issuer distribution history](https://www.ssga.com/us/en/individual/resources/documents/etf-dividend-distributions)
preserved at `artifacts/research/us_sector_inputs/20261228/distributions.xlsx`
with its retrieval sidecar. The [live download](https://www.ssga.com/library-content/products/fund-data/etfs/us/spdr-etf-historical-distributions.xlsx)
can change. A changed hash requires a separate review. Treat this as
retrospective evidence, never a contemporaneous prediction source.
Keep raw inputs on the quantitative computer.

- All 27,680 fund-sessions have positive raw and adjusted opens and closes,
  volume and turnover. In-memory Panel validation and all 119 partial-month
  calendar extensions pass. The 2014 warm-up precedes 120 month-end
  snapshots in 2015-2024. Only 119 have a next open within development,
  yielding at most 118 complete open-to-open periods. No future prices
  enter the audit. No executable panel is saved.
- Infer distribution value per share as prior raw close times
  `1 - prior adjustment factor / current adjustment factor`. Each factor
  is adjusted close divided by raw close. For the special distribution
  use the prior XLRE close times the share ratio, following the
  [provider methodology](https://norgatedata.com/data-package-faq.php).
  All 398 sector and 44 SPY cash events plus one in-kind event reconcile
  within USD 0.001 per prior share. No other changes or inconsistent
  opening scales above this tolerance. This cannot rule out a common
  source error or prove actual broker settlement.
- At the monthly opens, 2 sector distributions and 39 SPY distributions
  were ex but unpaid. None was due on an execution date. These are
  archive events irrespective of any future holdings. One SPY claim
  remains payable beyond the cutoff. Do not import the later payment
  as available cash.

## Accounting decision

The [shared engine](../../src/deepstock/research/portfolio/execution.py)
scales shares and pending orders by the total-return factor. A synthetic
two-for-one split before an exit works. A USD 1 distribution on ten
shares sold at USD 99 generates USD 1,000 in immediately available cash
under that convention. The cash ledger should show USD 990 plus USD 10
receivable before costs. A matching total value can conceal excess buying power.

The [isolated reference](../../src/deepstock/research/portfolio/etf_entitlements.py)
uses prior-close whole units, recognizes rights before ex-date trading
and releases them at the first open strictly after the payable date.
This is a conservative modeling assumption. A constant synthetic 100
units per fund validates all 2,768 session clocks without selecting a
portfolio. For 100 XLF the reference releases 13 XLRE units and keeps
0.9146 as an unresolved claim. It assigns no invented cash-in-lieu price.
The [synthetic checks](../../tests/test_sector_etf_inputs.py) test both
the existing convention and the separate reference.

**Next engineering step.** Add a separately enabled raw-share execution
path with explicit claims, NAV and cash checks, including orders crossing
an ex-date. Never apply both reinvestment and explicit payments.
Document a defensible sale rule for received XLRE and verify or bound
fractional settlement and trading fees. Apply identical conventions to
both controls. Keep the unresolved claim visible until disposition.
Require review before registering a test. No permission to reopen
prior strategies or to use the sealed period follows from these checks.
