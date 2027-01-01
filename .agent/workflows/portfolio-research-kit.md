# Monthly portfolio research kit (`deepstock.research.portfolio`)

## Status

- Phase 1 (core plus synthetic validation) was approved by the owner on 2026-12-14 and built on branch `research/portfolio-kit-p1` from `9c38d47`. Codex reviewed and integrated it on December 24, including synthetic corrections to as-of timing, fills, immutability and evidence. Server and Windows verification passed. Each study needs its own data admission.
- The kit is for research only. It has no operational plans, orders or broker access.
- **No real-market study may run** until the framework has passed review and a Phase 2 (CN) or Phase 3 (US) panel has passed its data admission report (owner instruction, 2026-12-14).
- Design: `/mnt/project-files/review/deepstock-plan-and-portfolio-framework-20261214.md` section 3, which is also in the Mac `handoff/` folder.

## US sector ETF development decision

The owner asked to complete the cycle and record issues for discussion.
The [protocol](../../docs/research/us-sector-protocol-20261228.md) at
`dbb7b84` preceded [admission](../../docs/research/us-sector-admission-20261228.md)
at `6fc9b15`. Only that US ETF panel and the explicit cash path qualified.
The [sole development trial](../../docs/research/us-sector-results-20261228.md)
at `7c41b4c` failed. Keep the strategy out of operational registration.
Never replace the sealed period, rerun the evaluated version, or infer
admission for US stocks or other studies. The generic simulator retains
its existing total-return convention.

On Windows, run `python -B -m scripts.run_us_sector_study` without
`--run` to check the ledger. Run `python -B -m scripts.verify_us_sector_study`
to audit the saved fills, balances and statistics. Preserve the private
`artifacts/research/us-sector-v1` directory including its trial marker
and the existing distribution and benchmark inputs.

### Historical US sector ETF input review

December 28, 2026. The [input audit](../../docs/research/us-sector-inputs-20261228.md)
uses pinned local archives, 2014 warm-up and 2015-2024 development.
Run `python -B -m scripts.report_sector_etf_inputs` on the quantitative
computer in Conda deepstock. No real-market strategy or US panel is
admitted. The synthetic entitlement reference is separate from execution.
Do not credit cash alongside automatic total-return reinvestment.

## Current C1 handoff

January 1, 2027. The [one preselection amendment](../../docs/research/c1-h7-amendment-20261228.md)
authorized blinded development target counts. The [results](../../docs/research/c1-h7-results-20261228.md)
fail both limits with the earlier register. The [conditional cost check](../../docs/research/c1-decision-20270101.md)
assumed 194 exceptions resolved. A fell from 268 to 96 displaced names
over 108 months and E from 60 to 19. Both passed all 256 seeded paths.
The original-document audit is incomplete. Wait for the owner to decide
whether to spend up to two additional working days including the audit.
The [workload estimate](../../docs/research/c1-workload-counts-20270101.json)
uses a provisional E sample only. Draw the actual audit on the final
post-repair book. No new study, data admission or trading permission.

To reproduce the aggregate checks on the development archive host only,
use Conda deepstock and run `python -B -m scripts.report_c1_cost_check`
then `python -B -m scripts.report_c1_workload` from the repository root.
Compare with the [published counts](../../docs/research/c1-cost-counts-20270101.json)
and workload estimate. Keep the issuer-level records on that host.
Keep the original registration and synthetic compatibility checks unchanged.
For the new synthetic mechanics use `python -B -m scripts.validate_c1_amendment`
in Conda deepstock. Keep the commission marked unconfirmed. Neither real returns nor a holdout run are authorized.

### Earlier review

[1,331 of 1,434 documents](../../docs/research/cn-monthly-printed-names-results-20261228.md)
pass the bounded reading checks. Review the 103 others separately.
The [Shanghai diagnostic](../../docs/research/cn-monthly-shanghai-code-results-20261228.md)
preserves the market key. Do not retry the refused
[warning roster](../../docs/research/cn-monthly-warning-roster-results-20261228.md)
or backup fields. See [the handoff](../../milestone/2026-12-28.md#current-handoff).
Both input gates remain closed. No further archive work this cycle.

## December 25 evidence readers

The [statement and correction study](../../docs/research/cn-statement-evidence-20261225.md)
rebuilds development gaps, verifies first and additional versions, and
checks selected original, adjustment and revised columns. A second
[layout review](../../docs/research/cn-statement-evidence-20261225.md#additional-arithmetic-and-date-checks)
brings the combined total to 44 reviewed keys. All matching correction
dates were on or after the relevant month-end for all 439 affected
issuer-months. Keep both time series distinct. The
[available component review](../../docs/research/cn-available-evidence-20261225.md)
has 283 issuer-months with differences in selected prior components
even when the archive reports complete earnings. Preserve the dates
of each version. The check cannot certify any complete month.
The
[status and halt study](../../docs/research/cn-status-evidence-20261225.md)
matches historical codes, public notices and independently dated intervals.
The first retrospective calendar missed all 67 disputed dates on 21
listings that ended by the cutoff. A second source locates a same-day
entry for each, with limited precision. A further 47 dates complete
the check of all unmatched month-ends and sessions one through five.
The two sets of 67 dates overlap by 20. Of the 67 missing near monthly
decisions, 31 specify only a duration and two only a resumption time
in the issuer notice. Keep the initial misses.
The [full issuer and memo review](../../docs/research/cn-halt-results-20261226.md)
matches 381 first-hour statements, including 42 that lack a verified
calendar interval. The three previously unmatched memo cases have
separate issuer or press evidence. Keep the conflicting original records.
Keep each publication, effective date and observed time separate. These
evidence types are diagnostic. They supply no replacement income, status,
share count, tradable open, fee evidence or panel admission. Reproduce
with the offline readers on the existing archive host. Keep price and
issuer data, calendars and retained PDFs on that host.

## Modules

| Module | Purpose |
| --- | --- |
| `panel.py` | Immutable dates x symbols matrices (raw open/close, adjustment factor, share volume, traded value, optional limit/ST flags and float cap), per-symbol list/delist dates and board. `.npz` plus a JSON manifest with the SHA-256; loading refuses a changed file. No forward fill of prices. |
| `asof.py` | `AsOf(panel, t)`: a signal may read rows up to its signal session only. Reading later rows raises `LeakageError`. `Fundamentals.as_of(field, cutoff)` returns the latest period announced strictly before the cutoff. A row with no announcement time is refused, never inferred from the report date. |
| `universe.py` | Ordered filters with per-step exclusion counts: present (has a close, not delisted), listed days, not ST, boards excluded, price floor, ADV floor, size percentile (relative to the names still in), lot affordability. |
| `construct.py` | Deterministic top-N ranking (ties by symbol), hold buffer (`exit_rank`), equal weights with an optional cap. A short book holds cash. Long-only only. |
| `costs.py` | `CNCost` (commission rate and minimum, dated stamp duty and transfer fee, slippage tiers) and `USCost` (IBKR Pro Fixed by default: USD 0.005/share, USD 1 minimum, 1% cap, SEC fee and FINRA TAF on sells). `lot_shares` handles whole-lot sizing. |
| `execution.py` | Daily cash-account simulator, detailed below. |
| `book.py` | Month-end rebalance rows and the signal, universe and selection loop. Every rebalance's eligible mask is kept for benchmarks and nulls. |
| `evaluate.py` | Equal-weight eligible-universe benchmark; annualised return, risk, drawdown; excess with Newey-West t; beta and alpha; yearly excess and positive-year share; turnover; cost drag by type; `stage1_gate` for a preregistered gate dict. |
| `nulls.py` | Diagnostic fast path for fully available execution windows and a separate exact constrained null using the same simulator, rebalance dates, eligibility, size, buffer, fees and fill restrictions. |
| `synthetic.py` | Generator with a known premium, a past-price-only signal, and a zero-cost model. For validation only. |

### Execution simulator (`execution.py`)

- **Timing.** A book decided at the close of signal session `t` is sized with `close[t]` and NAV at that close, then traded at the open of `t+1`. Sells run before buys.
- **Lots and cash.** Buys are whole lots, constrained by cash including costs.
- **Blocked fills.** An order is blocked if there is no open, the open is at the limit (up for buys, down for sells), the shares were bought that day (T+1), or it exceeds capacity (1% of prior-session share volume). A blocked order is retried at later opens for up to `max_retry_sessions`, then dropped. Every block is logged.
- **Corporate actions.** These apply through the adjustment-factor ratio, so cash dividends are reinvested as fractional shares. Value suspended holdings from their last adjusted close in current share units. Do not mark a split twice. Preserve fractional residuals until full liquidation. Dividend tax is not modelled in Phase 1.
- **Delisting.** A delisted holding closes at its last valid close, less `terminal_haircut` (0 base, 0.3 stress).

## A-share cost and universe assumptions

- **Commission is PROVISIONAL.** It is 0.025% with a CNY 5 minimum per order, the common retail terms. The owner will confirm the real rate and minimum. Both are `CNCost` parameters and are listed in `CNCost.provisional`. Any study report must print the values used.
- **Stamp duty (seller unless stated):**

  | From | Rate | Charged on |
  | --- | --- | --- |
  | 2005-01-24 | 0.1% | both sides |
  | 2007-05-30 | 0.3% | both sides |
  | 2008-04-24 | 0.1% | both sides |
  | 2008-09-19 | 0.1% | sell only |
  | 2023-08-28 | 0.05% | sell only |

  Earlier dates raise an error.
- **Transfer fee:** 0.002% of value on both sides from 2015-08-01, and 0.001% from 2022-04-29. Before 2015-08-01, Shanghai charged CNY 0.6 per 1,000 shares (minimum CNY 1) and Shenzhen charged nothing.
- **Slippage:** 10 bp a side base, 20 bp stress.
- **Boards (owner, 2026-12-14).** The account has no ChiNext permission, and STAR and BSE need CNY 500k in assets. `universe.boards_excluded()` therefore drops ChiNext (300/301/302.SZ), STAR (688/689.SH) and BSE (.BJ). `cn_board` classifies codes.
- **Capital and lots.** Capital is CNY 200,000 and long-only. Lots are 100 shares, and the owner's lot rule is that one lot costs at most 25% of the target position (`universe.lot_affordable`). The random null applies the same rule, so a low-price tilt can't pass as a factor effect.

## Phase 1 validation (`tests/test_portfolio_kit.py`, synthetic only)

1. **Injected premium.** Across 20 seeds with a known premium (gamma 0.03), the standardised error of the measured excess has mean |z| < 0.5 and SD in (0.5, 1.5). With no premium and a past-price signal, 600 simulations reject at 3.5-7.5% (nominal 5%).
2. **Point-in-time.** Future rows, leaky signals and same-time announcements are refused. Rows without an announcement time are refused. Restated older periods don't override a newer period.
3. **Costs and execution.** Covers the minimum commission, the stamp-duty switches in 2008 and 2023, the pre-2015 Shanghai transfer fee, US minimum and cap, lot rounding, a limit-up buy retried the next session, an unfillable order dropped after its retries, a delisting haircut, and a cash account that never goes negative.
4. **Null invariance.** With the lot rule, random portfolios hold only affordable names, their mean price matches the eligible universe within 10%, and it is below half the unconstrained mean. A real premium ranks at or above the 95th null percentile, and the null median is near zero.

Also tested: the fast path tracks the exact simulator (log total return within 0.02 over 3 years); panel round-trip and hash refusal; panel validation; board rules; universe reports; buffer behaviour.

## December 24 CN inputs and admission

Read the [C1 registration](../../docs/research/cn-monthly-c1-preregistration-20261224.md)
before working with the monthly archive. The recorded commission remains
provisional. The eligible benchmark rebalances at the next open and holds
units until the following execution. The prior book earns the overnight
move. Failed entries leave cash, locked sales retain exposure and a sale
can fund other purchases only after it fills. The fast control path refuses
missing execution prices. The C1 decision uses the full cash-account simulator
in every null draw and requires a strict win over the linear 95th percentile.
Run `conda run -n deepstock python -m scripts.validate_cn_monthly_controls`
for the synthetic validation with 108 decision dates and 1,000 seeded draws.
No trial or decision is published. The fixture uses generic weekdays.

The Tushare credential remains on the development server. Use its dedicated
`deepstock` Conda environment and a clean revision. Keep private evidence in
`artifacts/research/cn-monthly-inputs-v1`. Requests are rate-limited and
resumable. Status, version IDs and checksums are recorded independently of
ordinary dashboard datasets. An offline replay never downloads inputs.

```bash
conda run -n deepstock python -m scripts.capture_cn_panel_inputs --stage anchors
conda run -n deepstock python -m scripts.capture_cn_panel_inputs --stage anchors --offline
conda run -n deepstock python -m scripts.report_cn_panel_admission --mode anchors
```

The full capture uses stages `issuers` and `sessions` sequentially.
The audit supports the corresponding modes and `complete`. Default scope
`development` includes warm-up from 2010. The separate `sealed` scope
allows coverage verification only, with no return calculations. Audit exit 5
means a coverage report was written with blockers. Missing manifests,
hash mismatches and failed provider contracts stop processing. A zero exit
still requires review of the full evidence and the frozen policy. No capture
or audit can grant strategy admission or open the holdout.

Both windows completed collection on December 25 China time at capture
revision `ac4f307`. The [joint coverage review](../../docs/research/cn-monthly-coverage-20261225.md)
identifies nine development and six sealed blockers by category. The
30,412 distinct versions share only master files and name histories.
Use aggregate integrity checks only in the sealed window. Preserve the
historical version sets, failed reports and absence of a C1 trial.

Issuer audits classify every unknown treatment day and reconcile the
counts to the blocking total. For development only, report announcement
coverage at the 108 month-ends before January 2012 through December 2020.
Separate listing-day unknowns and issues after a year of listing. A profit
conflict affects a trailing value only while an unresolved component is
needed. A later dated correction is visible on the next day. Never resolve
a conflict from the latest-extract flag. The aggregate month-end breakdown
does not change the all-input gate. Sealed evidence has no decision dates,
rankings or returns.

For income, `income_rows_received` includes every returned row. The
`income_rows` count excludes histories rejected as a whole. Separate the
rows in those histories from the specific invalid records. Account for
every listed issuer-month, including invalid histories, in development.
The nominal announcement date is diagnostic only. A later actual
publication within development can explain a missing annual component
without changing the earlier available history. Never use a publication
outside that window to explain these development counts.

The [listing suspension cross-check](../../docs/research/cn-anchor-suspensions-20261224.md)
is retrospective and development-only. Keep the manual disclosure table out
of all panel inputs and preserve the original admission report. A separate
status investigation uses the [supervised QMT diagnostic](qmt-vip-data-evaluation.md).
When a daily quote conflicts with an untimed suspension, keep the original
bar and refuse a 09:30 fill. A known partial halt covering that time also
withholds the executable open. An ambiguous interval blocks admission.
Keep the close and turnover if independently available. No diagnostic
may recategorize these observations using a later announcement.

The [development input review](../../docs/research/cn-monthly-input-review-20261224.md)
records actual and nominal filing dates separately, reconciles issuer-month
counts and documents why a proposed name change cannot prove treatment.
Distinguish active trading, a suspension of trading and a suspension of
listing. Keep any historical explanations outside the input archive.

The [complete development checks](../../docs/research/cn-monthly-coverage-20261225.md)
replay the pinned development archive. Run `scripts.report_cn_listing_gaps`
to compare every date with the two listing tables and
`scripts.report_cn_opening_checks` to count problems at month-end and on
the next five sessions. Both are offline Python modules in the same Conda
environment. The checks are restricted to development. The 74 intervals
explain 28,915 missing quotes retrospectively. The 58 opening notices for
existing listings cannot remove audit failures, set intraday trading
permissions or establish point-in-time completeness.

Use `scripts.report_cn_filing_checks` for the [former-listing and income review](../../docs/research/cn-filing-review-20261225.md).
Its two later-code lookups are limited to checking dated public filings.
Keep them out of the continuous code-change table and every panel join.
Do not splice prices across a delisting or backdate a restatement to
fill a gap in the earnings history.

## December 26 development evidence

Keep the prior failed reports. The server's supplementary folders are
siblings of the immutable monthly archive. Use a clean checkout and its
deepstock Conda environment. Keep the original cutoff and filing policy
unchanged. The [two historical readers](../../docs/research/cn-vintage-results-20261226.md)
agree on 253,480 calculations with available components before
document checks. Of 169 missing terms, 143 relate to unavailable annuals.
The other 26 need a separate evidence chain. The 71 earlier listings'
observations remain outside continuous-code treatment. Type 4
comparisons never date an earlier value. Never fill an amount solely
because the provider reports a pre-adjustment type.

Follow the [reading rules](../../docs/research/cn-component-reading-plan-20261226.md)
for 4,546 calculations. Check each version and all three terms.
The [share exercise](../../docs/research/cn-share-exercise-20261226.md)
explains the 15 indicator conflicts using distinct dates for notice,
registration, trading and provider refresh. Retain all original inputs.

The [status archive](../../docs/research/cn-status-source-plan-20261226.md)
and [volume-only check](../../docs/research/cn-intraday-activity-plan-20261226.md)
share a single BaoStock connection lock. No simultaneous access.
Preserve a closed connection as an incomplete call. Reconnect only after
a verified transport loss. Do not bypass a provider refusal. Daily flags
and five-minute activity cannot establish an executable 09:30 price.
Run issuer notice and memo readers offline against the development
receipts. Raw evidence stays private. No adjudication or strategy
admission follows from a classification.

## December 27 development verification

The [daily comparison](../../docs/research/cn-status-results-20261227.md)
covers 6,313,226 development issuer-days. It agrees with all known risk
flags. Keep the 1,496 original unknowns. The
[printed names](../../docs/research/cn-name-window-results-20261227.md)
and [retained Windows cache](../../docs/research/cn-risk-cache-results-20261227.md)
give no missing announcement times. Run the cache comparison offline
without a native login. The [issue and listing checks](../../docs/research/cn-issue-results-20261227.md)
separate ordinary offerings and special cases. None authorizes
replacing an opening constraint or date.

Follow the [component evidence](../../docs/research/cn-component-results-20261227.md),
[interim column comparison](../../docs/research/cn-interim-geometry-results-20261227.md)
and [earlier company links](../../docs/research/cn-contemporary-identity-results-20261227.md)
in order. From the original 3,694 proposed repairs, 2,961 have
two common pages for each term and support for identity by the
release. Earlier summaries support identification only. A separate
annual reading increases the count to 3,015. Do not add these
counts. The [monthly overlap](../../docs/research/cn-joint-coverage-results-20261227.md)
matches the exact release timeline to the 108 cutoff dates.
Use `scripts.report_cn_monthly_overlap` with the retained evidence
on Linux. Keep these data outside the strategy, mask and trial ledger.

### Follow-up on the original development data

Use the [5,281 earlier-period comparisons](../../docs/research/cn-prior-sources-20261227.md)
as a separate population from the potential additions. The
[interim statements](../../docs/research/cn-prior-documents-results-20261227.md),
[annual subtotals](../../docs/research/cn-prior-annual-results-20261227.md),
[dated corrections](../../docs/research/cn-prior-residuals-results-20261227.md),
[income balances](../../docs/research/cn-prior-balances-results-20261227.md)
and [minority allocations](../../docs/research/cn-prior-minority-results-20261227.md)
show why a balancing total and an update flag cannot choose a version.
Preserve signed original terms and the calendar date of each change.
Use the [additional native readers](../../docs/research/cn-component-native-results-20261227.md)
and [earlier report check](../../docs/research/cn-residual-terms-results-20261227.md)
for independent evidence. Keep manual cases distinct.

Reconcile [listing suspensions](../../docs/research/cn-listing-dates-results-20261227.md)
and [warning dates](../../docs/research/cn-risk-publication-results-20261227.md)
separately. A complete archive may still fail a prior-publication
check. The [price band review](../../docs/research/cn-band-paired-results-20261227.md),
[reference check](../../docs/research/cn-band-denominators-20261227.md)
and [gross cash records](../../docs/research/cn-band-dividends-20261227.md)
leave all disputed prices withheld. Read the instructions for each
host before rerunning a receipt verifier. Keep the reader modules
isolated under deepstock. Do not repeat provider acquisition.

Verify [20 and 250 sessions](../../docs/research/cn-turnover-window-results-20261227.md)
including the cutoff. Count missing history and complete zero denominators
separately. The [paired daily check](../../docs/research/cn-turnover-controls-results-20261227.md)
pins the sample for the [disclosures](../../docs/research/cn-turnover-notices-results-20261227.md)
and [field definitions](../../docs/research/cn-indicator-identity-results-20261227.md).
Use the server's original daily and indicator receipts, along with the
separate activity history. The default capture commands work offline.
Keep the provider fields, raw units, publication dates, eligibility
and decision rules unchanged.

### Dated evidence on the server

Use the [dated register](../../docs/research/cn-dated-repairs-results-20261227.md)
to trace an exception from a single cutoff to public pages. The
stream preserves actual publication dates, missing terms, 19,068
comparative warnings and all 108 cutoffs. Its 8,411 exceptional
months have 3,058 documentary sums including the weaker cases.
Use an original or contemporaneous symbol and an eight-digit cutoff.
The [independent negative control](../../docs/research/cn-terminal-control-results-20261227.md)
finds 5,736 differences and 414 opposite signs under deliberate
look-ahead. Keep those fields outside all economic histories.
In the server's deepstock Conda environment use

```bash
python -B -m scripts.report_cn_release_stream --save
python -B -m scripts.report_cn_dated_repairs --save
python -B -m scripts.report_cn_dated_repairs --symbol 000022.SZ --cutoff 20180531
python -B -m scripts.report_cn_terminal_control
```

### Dated fiscal advances

Review the [release sequence](../../docs/research/cn-advanced-periods-results-20261227.md)
and the [two-sided date check](../../docs/research/cn-advanced-age-results-20261227.md).
The 357 opposite signs come from changing fiscal periods. They overlap
the terminal control and cannot be added to those 414 cases. Never
assign an earlier date to a later column. Preserve the 37 missing
annuals and 351 new availabilities.

Use the [original full reports](../../docs/research/cn-advanced-columns-results-20261227.md),
[separate corrections and IPO evidence](../../docs/research/cn-advanced-notices-results-20261227.md)
and [strict issuer rules](../../docs/research/cn-advanced-identity-results-20261227.md).
The [corrected reading](../../docs/research/cn-advanced-layout-results-20261227.md)
supports 1,080 clear new-side issuer months including 127 opposite
and 179 newly computable cases. Of the clear records 445 have
multiple pages on each role. Reproduce the archived reading with
`--first-pass`. Use the default for the correction to a mixed
sentence. Keep all 23 quarterly discrepancies. These records supply
no old-side certification or investment result.

Reopen the pinned readings before using these offline commands in
the server's deepstock Conda environment. See the corresponding
reports for host-specific layout, scan and receipt checks. Keep the
quantitative computer's raw documents and reader caches there.

```bash
python -B -m scripts.report_cn_advanced_periods --save
python -B -m scripts.report_cn_advanced_age --save
python -B -m scripts.report_cn_advanced_evidence --save
python -B -m scripts.report_cn_advanced_context --save
python -B -m scripts.cn_advanced_identity --save
python -B -m scripts.report_cn_advanced_names --save
python -B -m scripts.report_cn_advanced_links --save
python -B -m scripts.report_cn_advanced_physical --save
python -B -m scripts.report_cn_advanced_physical --symbol 000070.SZ --cutoff 20200430
```

### Both fiscal periods and other input flags

The [earlier physical review](../../docs/research/cn-preceding-comparison-results-20261227.md)
covers both periods on the same 2,487 observations. Keep the
1,080 clear later histories fixed. The 760 clear on both dates
include 115 opposite signs. Of the 760, 616 reuse an original.
Dates missing from the [same-day inventory](../../docs/research/cn-preceding-unmatched-results-20261227.md)
remain open. Never treat two passages as independent issuers.

Use [monthly exceptions](../../docs/research/cn-monthly-exceptions-results-20261227.md)
on the development server. A clear pair does not change the
original admission. Keep the [turnover alignment](../../docs/research/cn-turnover-alignment-results-20261227.md)
and [comparative control](../../docs/research/cn-comparative-replay-results-20261227.md)
separate. The 504 potential sign reversals here answer a different
question from the change of fiscal period or terminal history.
Never substitute comparative values. The
[other-period directory](../../docs/research/cn-comparative-directory-plan-20261227.md)
retains both historical codes and any incomplete page sequences.

After verifying the original PDF registers and both host manifests,
run offline in the server's deepstock Conda environment. Use the
following-session option for a separate check after the cutoff.
Neither the option nor the default is a trading screen.

```bash
python -B -m scripts.report_cn_preceding_comparison --symbol 001896.SZ --cutoff 20180531
python -B -m scripts.cn_monthly_exception_sources --save
python -B -m scripts.report_cn_comparative_replay --save
python -B -m scripts.cn_monthly_exceptions --symbol 600090.SH --cutoff 20200630 --following
```

### Missing earnings and comparative originals

The [240-case chronology](../../docs/research/cn-missing-chronology-results-20261227.md)
identifies 97 documentary calculations, 17 with continuing
warnings. Four used an earlier comparative subsequently supported
by the 2010 original. The other 143 months remain unavailable.
Inspect one development case on Linux with the deepstock Conda
environment, leaving subsequent dates out of the default view.

```bash
python -B -m scripts.report_cn_missing_chronology --symbol 601268.SH --cutoff 20111230
python -B -m scripts.report_cn_missing_chronology --symbol 603085.SH --cutoff 20200430 --following
```

The [other interim comparison](../../docs/research/cn-comparative-documents-plan-20261227.md)
covers 4,831 pairs and 17,432 issuer-months. Reuse the 524 server
and 583 quant originals. Keep the two larger documents separate
from the quantitative host's 11,032 regular files. A single
collection stream owns these additions. Check the existing receipt
and refusal state before any resume. The locally verified
601313/601360 transition applies only to the disclosure directory.

The [comparative directory review](../../docs/research/cn-comparative-supplement-results-20261227.md)
keeps 402 issuer-months with a missing period or inexact date.
Four title candidates are conditional. Do not merge them into
the originals. Require the existing quantitative collection to
finish and check the separate register before reading those
files. Keep the image-only and rounded amounts distinct from
an exact consolidated statement. Retain malformed PDF warnings
even when the escaped text was recovered.

The [position controls](../../docs/research/cn-comparative-positions-results-20261227.md)
cover the first 1,109 originals. They verify 839 of 845 shared
income statement positions. Five have unresolved scope or row
placement and one needs a four-column check. Preserve the
[two issuer checks](../../docs/research/cn-comparative-grid-results-20261227.md).
A later annual amount cannot validate an earlier comparative
by itself. Verify every registered receipt, read the PDFs only
on their original host and retain both original and stricter
results. Use the pinned versions under deepstock Conda.

```bash
python -B -m scripts.report_cn_comparative_grid
python -B -m scripts.report_cn_comparative_bridge
python -B -m scripts.report_cn_comparative_positions "$collection" --reading "$reading" --cache "$text_cache" --folder "$position_cache"
```

Run the first on Linux, the second on the quantitative computer
and the third separately with each original collection key. Keep
the [all-category review](../../docs/research/cn-comparative-unfiltered-plan-20261227.md)
outside the primary directory. Only one public request stream
may run at a time.

The server replays the [three completed collections](../../docs/research/cn-comparative-held-fields-20261227.md)
with `python -B -m scripts.cn_comparative_fields`. It cannot
supply a completed 17,432-month result. Verify all 44 bounded
segments on the quantitative computer after the complete original
replay with `python -B -m scripts.report_cn_comparative_segments --folder "$folder" --archive "$reading"`.
Check the proof against the ordered hashes retained on the MacBook.
Keep [repeated annual amounts](../../docs/research/cn-comparative-repetition-plan-20261227.md)
and same-day and later versions separate from earlier evidence.

The [three-position review](../../docs/research/cn-comparative-wrapped-results-20261227.md)
identified the missing currency context on page four of the
2013 third-quarter report for 600381. Keep the diagnostic out
of the main register. The [earlier identity review](../../docs/research/cn-comparative-retained-identity-results-20261227.md)
verified 40 earlier name links on the initial collections.
Only 11 signed pairs remain if every chosen cover is required
to be present. Neither result changes the original 476.

The [September grid check](../../docs/research/cn-comparative-september-controls-20261227.md)
is independent of the first registration. The design set yielded
104 direct candidates. The earlier files had 24 matching controls
and three additional direct readings. Reopen the complete set with
`scripts.report_cn_september_attribution` on its original host.
Use the same native cache and source proof and pass the parent
directory of `scope-pages` as `--folder`. Keep all detached signs,
split values and missing positions in the totals. No retroactive
use of comparative columns.

The [nine-report review](../../docs/research/cn-september-exceptions-results-20261227.md)
separates a signed revision, a duplicated pre-adjustment amount
and a shareholder definition. Use the existing deepstock Python
on the quantitative host to rerun `scripts.report_cn_september_exceptions`
with the original cache and folder. The 2015 Q1 residual remains
unexplained. Preserve all previous exclusions.

The [additional controls](../../docs/research/cn-comparative-additional-controls-plan-20261227.md)
do not replace the original fields or each other. Freeze the four
supplemental receipts before any reading. After the offline extraction
use `scripts.report_cn_title_positions` with `--receipts`, `--reading`,
`--cache`, `--folder` and `--save`. On the server freeze each source
group using `scripts.report_cn_supplement_sources`. For the four
titles use the archive, receipt, preceding main receipt, position
and supplemental September proofs. The other group needs the
full fields and the additional September proof. After the primary
comparison use the original dated and joined register hashes for
`scripts.report_cn_supplement_join` with either `--title` or
`--september`. Report their effects separately.

After the complete replay, verify the ordered segment digests
against the full reading on the quantitative host and compare
with the independently retained boundaries on the MacBook.
Transfer compact evidence only. Rebuild all segment digests
on the server before registering both the signed fields and
[secondary controls](../../docs/research/cn-comparative-join-controls-20261227.md).
The complete issuer review must use the new field digest. Keep
the earlier bridge and later revisions at their own dates.
Use these offline server modules in the deepstock environment.

```bash
python -B -m scripts.report_cn_retained_identity
python -B -m scripts.report_cn_comparative_register --reading "$reading" --ledger "$ledger" --positions "$positions" --segments "$segments" --boundaries "$boundaries" --save
python -B -m scripts.report_cn_retained_identity --fields "$fields" --save
python -B -m scripts.report_cn_comparative_join --fields "$fields" --adjustments "$adjustments" --repetition "$repetition" --register "$register" --save
```

### Unrestricted directory and dated lead receipts

The [121-day study](../../docs/research/cn-comparative-unfiltered-results-20261227.md)
reproduces 967 entries. A newly identified quarter is a revised
version. The 228 dated paths are a supplementary classification
of 360 uses. None can substitute for the 12,141 original reports.
All four irregular titles have direct identities and three clear
the additional signed controls. Only the separate conditional
comparison may use them. Preserve the separate 000767 disagreement.
Keep all amendments, unconfirmed periods and pre-listing cases.
Use the [dated reading plan](../../docs/research/cn-comparative-leads-controls-20261227.md).
Run the server command on the server only. The private path
lists remain hash-checked even when copied to another host.
Use the existing Conda environment. These checks are offline.

```bash
python -B -m scripts.report_cn_comparative_unfiltered --save
python -B -m scripts.capture_cn_comparative_leads server --prepare
```

On the quantitative computer read the earlier dates before
opening the separate fresh receipts.

```bash
python -B -m scripts.capture_cn_comparative_leads previous
python -B -m scripts.capture_cn_comparative_leads additional
```

### Full C1 reading, dated notices and missing columns

The [12,141 original reports](../../docs/research/cn-comparative-fields-results-20261227.md)
include all 44 fixed segments and three incomplete readings. In
17,432 issuer-months, 7,334 clear the four signed positions and
144 of 309 opposite-sign comparisons do so. Neither the separate
September nor the title check increases the latter 144. Preserve
all vetoes. The [attachment review](../../docs/research/cn-comparative-leads-results-20261227.md)
checked all 22,611 native pages, every shared empty layer with
local OCR, and the exact releases for 13 monthly histories.
The 402 months with at least one missing date remain open.

Keep two independent follow-ups. The [issuer plan](../../docs/research/cn-comparative-issuer-plan-20261227.md)
freezes the expanded selection of 2,100 preceding report covers.
The [layout plan](../../docs/research/cn-comparative-unshared-plan-20261227.md)
covers 2,061 reports. The two original readers agree on candidate
intervals in 1,566. Preserve all 3,289 physical pages including
one empty page. No admission changes. Only verify offline after
the original host has run its capture. Never infer an amount
from a missing field, a summary cover or a date match.

Use Conda deepstock on the host holding each original. Use the
pinned reader path. ROOT is the private PDF reader folder and
CACHE is the corresponding local native text cache. Do not
transfer originals or text. The first report below handles the
five additional long filings on the collection computer. The
other per-group checks run on server, previous and additional.
Use the separate additional root where required.

```bash
python -B -m scripts.report_cn_lead_long --root "$ROOT"
python -B -m scripts.report_cn_lead_locations "$group" --cache "$CACHE" --save
python -B -m scripts.report_cn_lead_images "$group" --root "$ROOT" --save
```

For all four statement scopes including large, retain the first
step's proof as the selection for the second. Partial geometry
runs cannot emit a full proof.

```bash
python -B -m scripts.report_cn_unshared_pages "$scope" --cache "$CACHE" --save
python -B -m scripts.report_cn_unshared_geometry "$scope" --selection "$selection" --folder "$ROOT/scope-pages" --save
```

On the collection computer use the original statement controls
first. On the server combine the three groups' compact readings
from the [attachment register](../../docs/research/cn-comparative-leads-results-20261227.md#reproduction)
using `--server`, `--previous` and `--additional` with their
corresponding native or image proof. Use the original dated
positions for the version review.

```bash
python -B -m scripts.report_cn_lead_statements --root "$ROOT" --save
python -B -m scripts.report_cn_lead_context --root "$ROOT" --save
```

```bash
python -B -m scripts.report_cn_lead_inventory --server "$ns" --previous "$np" --additional "$na" --save
python -B -m scripts.report_cn_lead_image_inventory --server "$is" --previous "$ip" --additional "$ia" --save
python -B -m scripts.report_cn_lead_history --dated "$dated" --save
python -B -m scripts.report_cn_annual_notices --cache "$ROOT" --save
python -B -m scripts.report_cn_annual_notice_dates --save
python -B -m scripts.cn_comparative_issuer --save
python -B -m scripts.prepare_cn_issuer_covers server
```

Use `prepare_cn_issuer_covers quantitative` on the collection
computer. For each separate registered group run
`capture_cn_issuer_covers "$group" --read --save` on its
original host using the same Python module invocation.

### Independent issuer and signed income checks

Use each private scope's frozen geometry and reader path on
its original machine. Keep rejected path 1202650497 outside
the additional cover ledger. The previous 1,374 and remaining
354 were both verified. Replay the additional scope with
`python -B -m scripts.capture_cn_issuer_remainder --read --save`
on the quantitative computer. Do not refetch it. The server
uses only the [compact identity evidence](../../docs/research/cn-comparative-issuer-results-20261227.md),
including the original warnings.

```bash
python -B -m scripts.report_cn_issuer_sources --reading "$reading" --receipt "$receipt" --save
python -B -m scripts.report_cn_issuer_months --source "$names" --save
python -B -m scripts.report_cn_issuer_months --source "$names" --paired --save
```

The independent [statement supplement](../../docs/research/cn-comparative-unshared-results-20261227.md)
has 325 common signed tables, 291 clear positions and 21
overlaps with the earlier September study. Each host uses
`python -B -m scripts.report_cn_unshared_income "$scope" --folder "$ROOT/scope-pages" --save`.
Verify all four receipts on the server using the same deepstock
Conda environment.

```bash
python -B -m scripts.report_cn_income_controls --server "$s" --previous "$p" --large "$l" --additional "$a" --save
python -B -m scripts.report_cn_income_months --save
```

This change alone supports 8,206 of 17,432 months and 163
of 309 sign reversals. None of the additional 19 opposite
signs has an explicit before amount. Preserve every veto
on date, earlier version and statement scope. Never add
independently obtained gains or backfill a comparison.

### Reported unit and precision checks

Use [both unit registers](../../docs/research/cn-comparative-units-results-20261227.md)
to replay the 610 original duration, scale and currency
objections. Preserve the 93 coarser observations. The 574
component matches to a printed amount do not certify the lost
digits. Seven separate precise positions support 18 additional
issuer-months, with no new opposite signs. Both annual
objections stand. The [evidence index](../../docs/research/cn-comparative-index-plan-20261227.md)
keeps every alternate replay distinct.

Use the quantitative scope on the collection computer, server
on the development server. The second command is quantitative
only. Run the last two on the development server after checking
the saved receipts. Keep all original pages on their own hosts.

```bash
python -B -m scripts.report_cn_statement_units "$host" --folder "$ROOT/scope-pages" --save
python -B -m scripts.report_cn_unit_annuals --folder "$ROOT/scope-pages" --cache "$ROOT/comparative" --save
python -B -m scripts.report_cn_unit_controls --save
python -B -m scripts.report_cn_unit_months --save
```

### Evidence by company and month

Use [the private index](../../docs/research/cn-comparative-index-results-20261227.md)
on the server. Rebuild with `scripts.report_cn_comparative_index --save`
or supply the exact registered `--index`, `--symbol` and `--cutoff`
without saving. One date has one entry. Every demonstration must
explain all four roles independently. The 7,334 original and
1,790 other individually demonstrated months include 144 and
30 opposite signs. Never sum six separate gains or splice
positions. The 8,308 unverified months include 135 opposite
ones. Of the latter 67 fail on a single original and 32 on
just identity or column positions. Use the
[fixed next checks](../../docs/research/cn-comparative-captions-plan-20261227.md)
across source populations. Preserve 402 original date gaps,
including three conditional demonstrations, all 72 different
days and 11 transitions. No production admission follows.

### Caption and printed-name controls

Use the [extended index](../../docs/research/cn-comparative-captions-results-20261227.md)
with `scripts.report_cn_additional_index` and an exact
`--symbol` and `--cutoff` on the server. Leave out both keys
and pass `--save` only for the full private register. The
previous six readings still give 9,124 cases. Two further
restrictions independently add 182 distinct months and an
additional 121 require earlier-name assumptions. The 9,427
total includes 182 opposite signs but only 23 explicit
before values among the latter. Keep those 121 conditional,
the 8,005 open and the additional 240 missing earnings
calculations separate. Earlier quarterly objections still
apply. Keep all dated originals and failed admissions.

### Listing and closing-volume evidence

Recompute the [issuer-day checks](../../docs/research/cn-listing-press-results-20261227.md)
and [rolling histories](../../docs/research/cn-turnover-suspensions-results-20261227.md)
on the server. The 28,903 strict dates do not change.
The first comparison requires knowledge before each trading
day. The second permits earlier issuer reports at the later
monthly cutoff. Under the latter, 880 of 1,241 affected long
histories include positive activity, 361 have none and 302
other histories remain incomplete. Among quoted month-ends,
493 of 495 affected long histories pass the daily comparison.
Both comparisons retain the independent historical halt flags
and the distinction from actual contemporaneous delivery.

The [last five minutes](../../docs/research/cn-turnover-intraday-results-20261227.md)
have 46 complete grids. In 21 of 23 exceptions and zero
peers the two rate intervals contain the BaoStock volume less
Tushare auction volume. Only 16 of these matches are unique
among same-venue observations on that date. Six other amount
differences are within half a yuan and one within five yuan.
Use the private receipts and offline modes. Do not spend the
reserved minute quota, rewrite rates or equate a missing
quote to an executable open. Continue with the
[remaining windows](../../docs/research/cn-turnover-remaining-plan-20261227.md).

### History length and conflicting daily observations

The [full reconciliation](../../docs/research/cn-activity-history-results-20261227.md)
checks both lengths, actual listed sessions and previous
receipts. All 1,034 short slots precede listing. The
exercise contributes 37 uses in three longer histories.
The cutoff issuer comparison leaves 302 incomplete long
histories, 613 with no positive denominator and 252,805
with some positive activity. The last group includes 163
with rate, symbol or quoted zero objections. Preserve
all three clocks. A later session cannot substitute for
an earlier cutoff.

Use the private server in the deepstock Conda environment.
The [earlier pairs](../../docs/research/cn-turnover-earlier-results-20261227.md)
include one explicit zero volume and zero amount and two
pre-mechanism dates. Keep notices at their printed dates.
Preserve the separate 2020 collection scope. Continue with
the [joint input check](../../docs/research/cn-activity-components-plan-20261227.md).

```bash
python -B -m scripts.report_cn_activity_history --save
python -B -m scripts.report_cn_activity_review --save
python -B -m scripts.capture_cn_turnover_earlier --first
python -B -m scripts.capture_cn_turnover_earlier
python -B -m scripts.report_cn_turnover_earlier --save
```

### C1 combined input comparison

Use the [joint denominator](../../docs/research/cn-activity-components-results-20261227.md)
on the original development evidence server, Conda deepstock and
the existing private PDF readers. The grid's optional `--rebuild`
rechecks both calendar axes and the original 39,003 issue rows.
Keep subsequent session tags separate. The [dated witnesses](../../docs/research/cn-documentary-cutoffs-results-20261227.md)
can also be queried with `--symbol` and `--cutoff` together.
They never change the 240 gaps. The IPO review uses three pinned
issuer documents and 24 retained OCR receipts. Preserve the
[open comparisons](../../docs/research/cn-open-signs-plan-20261227.md)
and all prior timing and publication cautions.

```bash
python -B -m scripts.report_cn_turnover_earlier --save --refresh
python -B -m scripts.report_cn_component_grid
python -B -m scripts.report_cn_component_terms --save
python -B -m scripts.report_cn_component_profiles --save
python -B -m scripts.report_cn_ipo_coverage --refresh --save
python -B -m scripts.report_cn_documentary_dates --save
```

### Original statements for 224 open sign comparisons

Use [the dated table results](../../docs/research/cn-open-signs-results-20261227.md).
Keep both tests, four roles and linked reports, independent.
Require original release days and signed ownership columns.
Require two native readers. Record the scan and the explicitly
adjusted summaries separately. A matching name, a later
restatement and an arithmetically correct sign are insufficient
for approval. Preserve the 12 GiB floor and the locked archive.

Use Conda deepstock with the pinned PDF readers. On the server
run the first two commands and then the server reading. On the
quantitative host use its own public request packet and the
next two commands. Return only the derived evidence for the
last step on the server. The remaining [same-period additions](../../docs/research/cn-other-additions-plan-20261227.md)
have their own check.

```bash
python -B -m scripts.report_cn_sign_files --save --rebuild
python -B -m scripts.report_cn_sign_readings dispatch --save
python -B -m scripts.report_cn_sign_readings server --save
python -B -m scripts.report_cn_sign_readings quantitative --save
python -B -m scripts.report_cn_sign_restatements --save
python -B -m scripts.report_cn_sign_controls --save
```

### Same-period additions outside the initial review

Use [the remaining 2,027 months](../../docs/research/cn-other-additions-results-20261228.md).
Preserve the 253,720 original observations, type 1 stamps and all
prior outputs. Check both copies and every existing position before
considering an amount. Keep cancellations and incomplete directory
coverage separate. No source or admission change.

Run the server steps in Conda deepstock. Transfer only the public
manifest and the returned SHA-256 receipts for the middle stage.

```bash
python -B -m scripts.report_cn_other_additions --rebuild --save --progress
python -B -m scripts.report_cn_other_sources request --save
python -B -m scripts.report_cn_other_sources server --save
# Quantitative host only
python -B -m scripts.report_cn_other_sources quantitative --save
# Server after returning the digest packet
python -B -m scripts.report_cn_other_sources reconcile --save
```

Use [the missing directory plan](../../docs/research/cn-other-directory-plan-20261228.md)
for any remaining public metadata. Preserve both failed admissions.

### Complete periodic directories and local report inventory

The [completed index](../../docs/research/cn-other-directory-results-20261228.md)
retains the 1,532 regular reports and 13 separate leads. Preserve
all unresolved positions. Never sort a same-day pair by document
number. Existing receipts support offline checks under Conda
deepstock. Keep all original documents on the capture hosts.

```bash
# Server
python -B -m scripts.cn_other_directory request --save
python -B -m scripts.cn_other_directory server --save
# Quantitative
python -B -m scripts.cn_other_directory quantitative --save
# Server with returned evidence
python -B -m scripts.cn_other_directory reconcile --save
python -B -m scripts.capture_cn_other_documents request --save
# Quantitative with the public manifest
python -B -m scripts.capture_cn_other_documents collect --save
```

Use the [dated reading controls](../../docs/research/cn-other-readings-plan-20261228.md)
before interpreting any monetary agreement.

### C1 dates, versions and current financial amounts

The [comparison across all three roles](../../docs/research/cn-other-readings-results-20261228.md)
keeps monetary agreement separate from identity, chronology, title
and statement concerns. Check the 37 months with an earlier match
and a different published revision, and 15 more with a pending last
reading. Preserve the 240 independent gaps.

```bash
# Server
python -B -m scripts.report_cn_other_readings dispatch --save
python -B -m scripts.report_cn_other_readings server --save
python -B -m scripts.report_cn_other_leads server --save
# Quantitative computer with its public assignment
python -B -m scripts.report_cn_other_readings quantitative --save
python -B -m scripts.report_cn_other_leads quantitative --save
# Server with returned evidence digests
python -B -m scripts.report_cn_other_controls --save
```

Use only Conda deepstock on each original host with the pinned
PDF readers. [Reconcile earlier evidence](../../docs/research/cn-original-witnesses-plan-20261228.md)
before any corrected-input proposal.

### C1 original witnesses and dated changes

Use [the corroboration results](../../docs/research/cn-original-witnesses-results-20261228.md).
Run the first and final commands on the development server.
Recheck the supplement on both original hosts in Conda deepstock
with the pinned PDF readers. Return only quantitative receipts,
hashes and status for the final comparison.

```bash
python -B -m scripts.report_cn_later_releases --save
python -B -m scripts.report_cn_original_supplement server --save
python -B -m scripts.report_cn_original_supplement quantitative --save
python -B -m scripts.report_cn_original_witnesses --save
```

Among 1,897 complete same-date matches, 38 face different later
amounts. Do the [signed calculation check](../../docs/research/cn-revised-amounts-plan-20261228.md)
and the [precision review](../../docs/research/cn-final-displays-plan-20261228.md)
separately. Do not change an input, admission or cutoff.

### C1 signed changes and evidence limits

The [signed review](../../docs/research/cn-revised-amounts-results-20261228.md)
found 38 changed totals and zero sign switches, including
seven switches in an underlying annual amount. Keep every
original date, the separate 39 weaker witnesses and the 240
missing calculations. Complete the [excerpt check](../../docs/research/cn-dated-excerpts-plan-20261228.md)
and the [development reconciliation](../../docs/research/cn-development-evidence-plan-20261228.md).
Run the following offline in Conda deepstock. Use the server for
the signed, scan and final scripts. Use each named original host
for statements and covers. Retain the saved OCR profiles.

```bash
python -B -m scripts.report_cn_corrected_signs --save
python -B -m scripts.report_cn_display_statements server --save
python -B -m scripts.report_cn_display_statements quantitative --save
python -B -m scripts.report_cn_original_scans --save
python -B -m scripts.report_cn_previous_covers server --save
python -B -m scripts.report_cn_previous_covers quantitative --save
python -B -m scripts.report_cn_unresolved_evidence --save
```

### C1 development evidence and publication dates

Keep [provider availability](../../docs/research/cn-development-evidence-results-20261228.md)
separate from earlier public arithmetic, later corrections and
execution data. Check the 679 primary evidence cases under the
[original issue protocol](../../docs/research/cn-original-issues-plan-20261228.md).
Neither admission passed. Reproduce offline in Conda deepstock.
Run check, witnesses, server dates, income and evidence on the
server. Use the quantitative computer for collect, fields and
quantitative dates. Preserve the [fixed excerpts](../../docs/research/cn-dated-excerpts-results-20261228.md).

```bash
python -B -m scripts.capture_cn_dated_excerpts check
python -B -m scripts.capture_cn_dated_excerpts collect --save
python -B -m scripts.report_cn_excerpt_fields --save
python -B -m scripts.report_cn_excerpt_witnesses --save
python -B -m scripts.report_cn_excerpt_dates quantitative --save
python -B -m scripts.report_cn_excerpt_dates server --save
python -B -m scripts.report_cn_development_income --save
python -B -m scripts.report_cn_development_evidence --save --rebuild
```

### Dated C1 primary documents

Use the [original readings and version history](../../docs/research/cn-original-issues-results-20261228.md)
for the 679 primary months. Preserve all historical warnings.
Use the server in Conda deepstock with the original libraries.

```bash
python -B -m scripts.report_cn_issue_readings --save
python -B -m scripts.report_cn_issue_versions --save
```

Check [66 further readings](../../docs/research/cn-primary-pages-plan-20261228.md)
and the [advanced additions](../../docs/research/cn-advanced-remainder-plan-20261228.md)
separately. The [002181 check](../../docs/research/cn-002181-versions-plan-20261228.md)
must keep both releases on the same public date.

### C1 additional pages and advances

Repeat the [primary pages](../../docs/research/cn-primary-pages-results-20261228.md)
and [advanced term checks](../../docs/research/cn-advanced-remainder-results-20261228.md)
in Conda deepstock on the original hosts. Keep the signed amounts
on their respective hosts. Use only the offline commands below.

```bash
# Server
python -B -m scripts.report_cn_primary_pages --save
python -B -m scripts.capture_cn_tied_quarter server
python -B -m scripts.report_cn_advance_remainder server --save
# Quantitative computer
python -B -m scripts.capture_cn_tied_quarter quantitative --save
python -B -m scripts.report_cn_tied_correction --save
python -B -m scripts.report_cn_advance_remainder quantitative --save
# Server
python -B -m scripts.report_cn_advance_positions --save
```

The [remaining physical positions](../../docs/research/cn-primary-physical-plan-20261228.md)
and [identity cautions](../../docs/research/cn-primary-identity-plan-20261228.md)
require separate checks. Never discard a version on the basis
of its numerical agreement.

### C1 remaining primary evidence

Keep [the 810 additions](../../docs/research/cn-primary-evidence-results-20261228.md)
separate from the original broad count. Preserve the [physical
columns](../../docs/research/cn-primary-physical-results-20261228.md),
[identity results](../../docs/research/cn-primary-identity-results-20261228.md)
and all adverse version evidence. Reproduce offline in Conda
deepstock on the server with the original libraries.

```bash
python -B -m scripts.report_cn_advance_positions --save
python -B -m scripts.report_cn_primary_positions --save
python -B -m scripts.report_cn_primary_links --save
python -B -m scripts.report_cn_primary_evidence --save
```

Use [local row labels](../../docs/research/cn-primary-row-plan-20261228.md)
to investigate the [five scan and encoding questions](../../docs/research/cn-primary-scan-plan-20261228.md).
Keep the [002132 comparison](../../docs/research/cn-002132-versions-plan-20261228.md)
separate. Neither admission changed.

### Printed C1 versions and scanned rows

- For [002132](../../docs/research/cn-002132-versions-results-20261228.md)
  retain the first five uses of October 2014 and seven uses
  of the March 2015 revision. Keep the issuer notice on the
  collection host and both full reports on the original server.
- [Five scanned reports](../../docs/research/cn-scan-headings-results-20261228.md)
  support 15 paired uses under an expected-digit search.
  None is in the originally normal quoted group. Keep all
  27 separate. Both admissions remain blocked.
- Check the [remaining earlier identities](../../docs/research/cn-primary-anchor-inventory-plan-20261228.md)
  from the fixed source archives. No scoring or holdout review.

### Primary issuer evidence across both archives

The [additional cover checks](../../docs/research/cn-primary-anchor-results-20261228.md)
resolve 28 further historical identities in the original
numerical matches, including 27 normally quoted months. Among
679 original cases the nested counts are 641 amounts, 354
identities, 241 field checks and 106 sole unmarked. Keep both
admissions blocked. Check [missing names](../../docs/research/cn-primary-introductions-plan-20261228.md)
from the retained original pages only.

### Retained issuer introductions

The [two-host comparison](../../docs/research/cn-primary-introductions-results-20261228.md)
adds 70 confirmed issuer-months and 33 with both clean fields
and sole unmarked versions. Among 641 primary amount matches,
424 have issuer evidence for all roles. Keep all other warnings.
Inspect [earlier report periods](../../docs/research/cn-primary-intervals-plan-20261228.md)
from the retained directories. Both admissions stay blocked.

### Other prior periods and issuer notices

The [earlier report review](../../docs/research/cn-primary-intervals-results-20261228.md)
found one more direct issuer supported by two prior periods.
Six dates still have an independent code question. Four new
reports have different names. Preserve all 217 unresolved
observations. Check [prior legal names](../../docs/research/cn-issuer-disclosures-plan-20261228.md)
separately for 74 dates without another objection.

### Dated notice inventory

[Thirty-eight public announcements](../../docs/research/cn-issuer-disclosures-inventory-20261228.md)
cover name changes and recent statements on the prior
15-document scope. Check actual heading, declared code,
completed registration and date corrections separately.
Do not promote a name based on a directory search.

### Earlier evidence for corporate names

[Public announcement checks](../../docs/research/cn-issuer-disclosures-evidence-20261228.md)
add 73 issuer links, including 60 normal quoted. Only 38
also meet the field and unique-version checks. Preserve all
amounts and the 240 provider gaps. Of 641 matched primary
cases 497 now have additional identity support, 312 also
clear the tested fields, 177 also have a single version.
Check [competing codes and captions](../../docs/research/cn-issuer-printed-fields-plan-20261228.md)
on the retained originals.

### Printed codes, cited reports and original credit

[Physical rows and earlier publications](../../docs/research/cn-issuer-printed-fields-results-20261228.md)
support 42 additional issuer-months. Of 641 primary amounts,
539 have issuer evidence, 350 also clear the field checks and
203 also have a sole version. Among the 515 normal quoted
observations these numbers are 426, 257 and 154. Keep 102
open identities and the original 73 unresolved amounts
separate. Verify [exact-day excerpts](../../docs/research/cn-primary-excerpt-scope-20261228.md).

### Companion reports and distinct units of coverage

The [five companion filings](../../docs/research/cn-primary-excerpts-results-20261228.md)
give 20 additional current-period amount matches with five in
the normal quoted group. Of 810 earlier unresolved additions,
757 now have numerical support. Retain the six comparison-only
cases among the 53 outstanding. Separate these from the 240
missing fiscal calculations. Keep the original clocks and
review the difference between unavailable history and damaged
input as of each of the 108 cutoffs.

### Dated fields and delivery clocks

The 581 [field questions](../../docs/research/cn-monthly-field-uses-results-20261228.md)
include 383 publication or listing limits, 45 documentary
alternatives and 153 market questions. Check [the original
share evidence](../../docs/research/cn-paired-share-scope-20261228.md).
The [540 archive receipts](../../docs/research/cn-monthly-clock-results-20261228.md)
establish later collection dates only. Keep historical
delivery unknown and the pre-registered cutoff intact.
The backup endpoint returned a permission denial. Do not
repeat it. All check commands are offline.

### Dated share disclosures for daily turnover conflicts

The fixed [28 cases and 28 peers](../../docs/research/cn-paired-share-inventory-20261228.md)
reconcile to 56 organizations, 97 complete pages and 449
targeted documents. Preserve the one later public release
that preceded the stored revision in the 600593 peer.
Replay all receipt checks offline in Conda deepstock.
Use the [native page plan](../../docs/research/cn-paired-share-readings-plan-20261228.md)
before any share comparison. No published date makes an
earlier closing count valid at a later cutoff by itself.
Keep the original clocks, all gaps and the blocked decisions.

### Native share references and distribution checks

Reproduce the [page coverage](../../docs/research/cn-paired-share-readings-results-20261228.md)
and [coordinate checks](../../docs/research/cn-paired-share-pages-results-20261228.md)
on the original archive hosts in Conda deepstock. Use the
[allocation comparison](../../docs/research/cn-paired-distribution-results-20261228.md)
on 002357, 601126 and their paired controls. The lower
dividend base on 601126 cannot explain either rate. The
interim buyback balance repeats the earlier exclusion.
Keep both C1 admissions blocked. Follow the [column protocol](../../docs/research/cn-paired-share-columns-plan-20261228.md)
without selecting quantities by market data.

### Earlier share columns

Use the [seven periodic readings](../../docs/research/cn-paired-share-columns-results-20261228.md)
and [seven event notices](../../docs/research/cn-paired-share-action-results-20261228.md)
only as printed hypotheses. Keep all 45 movement candidates.
[Four after columns](../../docs/research/cn-paired-share-endpoints-results-20261228.md)
agree with both daily quantities, one case and three
controls. Preserve the one earlier 600109 observation.
Review [earlier windows](../../docs/research/cn-paired-share-earlier-plan-20261228.md)
and [effective dates](../../docs/research/cn-paired-share-intervening-plan-20261228.md).
The original failures and both sealed boundaries stand.

### November 2020 and earlier C1 source review

The [earlier public selection](../../docs/research/cn-paired-share-earlier-results-20261228.md)
produced three nominal listing dates across the four issuers.
[Daily quantities](../../docs/research/cn-paired-share-calendar-results-20261228.md)
support the February 18, 2013 release on 002357. Only the
primary rate fits its after amount. The [next reference](../../docs/research/cn-paired-share-prices-results-20261228.md)
supports the daily price at all 12 observed conflicts.
Keep both admissions blocked. Use the [original balance review](../../docs/research/cn-paired-share-reported-plan-20261228.md)
for the two remaining class histories.

### Fiscal classes, quantities and control dates

Read [the reported balances](../../docs/research/cn-paired-share-reported-results-20261228.md)
and [repurchase evidence](../../docs/research/cn-paired-treasury-timing-results-20261228.md).
The Tushare rates on 601126 agree on the fiscal basis
after subtracting the auction. Retain the second
distributor's different full-day match on the June
basis. Recheck the [printed precision](../../docs/research/cn-paired-rate-scale-results-20261228.md).
The [53 peer differences](../../docs/research/cn-monthly-control-dates-results-20261228.md)
add 19 separate source questions. Retain all original
counts, 581 prior and 600 with the additional evidence.
Follow the [control history](../../docs/research/cn-control-history-plan-20261228.md)
before making any claim about the disputed dates.
Keep both failed admissions and acquisition limits.

### Original four-issuer turnover histories

Use the [first paired dates](../../docs/research/cn-control-history-results-20261228.md),
[997 additional comparisons](../../docs/research/cn-control-secondary-results-20261228.md)
and [monthly overlaps](../../docs/research/cn-control-window-results-20261228.md).
All 1,351 price and volume pairs agree. The 357 rate
differences add 25 further normal quoted issuer-months,
moving the expanded source review from 600 to 625. Keep
the original 581. Reproduce the CLI checks offline with
Conda deepstock on the original hosts. Keep the
[101 issuer publications](../../docs/research/cn-control-disclosures-results-20261228.md)
on the quantitative computer and test printed amounts
before assigning any interpretation. No substitution
of an adjacent or subsequent class. Both admissions remain blocked.

### Printed share classes and effective dates

Preserve [the 14 endpoints](../../docs/research/cn-control-issuer-balances-results-20261228.md),
[fixed integer comparisons](../../docs/research/cn-control-fixed-balances-results-20261228.md)
and [two separate releases](../../docs/research/cn-control-availability-results-20261228.md).
For 002564, 108 of the 153 BaoStock differences match
later printed balances. In another 44 days the Tushare
circulating amount fits a nominal release that exceeds
the actual one. Keep the notice date, listing, distribution,
vendor transition and current knowledge distinct.
All 402 Tushare rates fit at least one tested amount.
This does not verify which one was available then.

### Full control chronology

Check the [six adjacent periods](../../docs/research/cn-control-next-periods-results-20261228.md)
and [nine adjacent tables](../../docs/research/cn-control-next-balances-results-20261228.md)
before the [release chronology](../../docs/research/cn-control-release-bases-results-20261228.md).
The second series has 100 disputed rates matching earlier
documents, 213 matching only later sources within the
comparison and 44 without a fit. The groups overlap at
the issuer-month level. Preserve 67 normal quoted long
windows with later-only uses, 17 short and 12 at cutoff.
An earlier disclosure outside this search can change
a chronology label. It cannot change the original rates.

### Control changes and exact comparisons

Read the [interim repair](../../docs/research/cn-control-early-borders-results-20261228.md)
and [2015 publication interval](../../docs/research/cn-control-final-period-results-20261228.md)
before the [combined checks](../../docs/research/cn-control-transition-results-20261228.md).
All 1,351 primary observations now have at least one
arithmetic explanation in the tested set. Keep the 219
daily float differences, 357 original disputes and 44
remaining secondary questions. Retain the original
announcement clocks, 103 other dates and admission failures.

### Director, pledge and secondary register

The [Sina review](../../docs/research/cn-control-secondary-ledger-results-20261228.md)
compares class definitions on 402 days. Keep all 87 other
observations. The [common interval](../../docs/research/cn-control-change-register-results-20261228.md)
is possible but nonunique. Preserve the sole HTTP 403
and use no further requests there. The [18 fixed release cases](../../docs/research/cn-control-director-limit-results-20261228.md)
retain all 44 secondary questions. A transfer ceiling is
not an available share count. Require a new independent
document before revisiting these calculations.

### Review register and direct month-end share classes

The [625 questions](../../docs/research/cn-monthly-source-register-results-20261228.md)
cover 383 listing or reporting constraints, 45 fiscal
comparisons and 197 market questions. Use the separate
retrospective trace to check a historical key. The
[earlier March notices](../../docs/research/cn-control-pre-release-results-20261228.md)
date 24 amounts earlier, although all 24 applications were
after the announced listing. The [34 direct questions](../../docs/research/cn-monthly-cutoff-classes-results-20261228.md)
include 19 rate disagreements, two displayed zeros and 13
class or scale issues. Never import the later evidence into
an earlier decision. Retain both admissions as blocked.

### Repeated historical turnover questions

The [119 single-day windows](../../docs/research/cn-monthly-single-observation-results-20261228.md)
come from 27 dates by issuer. Keep the historical code, both
quantities and the printed zeros. [Whole lots](../../docs/research/cn-monthly-volume-unit-results-20261228.md)
break 488 agreements for two gains. The [two publication clocks](../../docs/research/cn-monthly-document-dates-results-20261228.md)
leave at least one missing earlier comparison in 21 of 79
normal quoted windows. Never move later evidence into an
earlier input. After the monthly register and March revision,
replay on the server under Conda deepstock.

```bash
python -B -m scripts.report_cn_monthly_volume_unit --save
python -B -m scripts.report_cn_monthly_document_dates --save
python -B -m scripts.report_cn_monthly_single_observation --save
```

### Third turnover display at the issue dates

The [whole-lot check](../../docs/research/cn-monthly-third-feed-results-20261228.md)
cannot distinguish the rates on the four earlier dates. On
002564 all 44 unresolved dates are distinguishable. The
[notice comparison](../../docs/research/cn-monthly-third-timing-results-20261228.md)
fits a single earlier BaoStock range on 51 of 52 public
readings from March 7 to May 22, with March 17 still open.
Preserve all 44 in the original audit. Use Conda deepstock
on Windows for each of stages 1 through 3 with
`python -B -m scripts.cn_monthly_third_feed --stage N --save`.
After the initial pairing and monthly register on the server
run both offline reports.

```bash
python -B -m scripts.report_cn_monthly_third_feed --save
python -B -m scripts.report_cn_monthly_third_timing --save
```

### Public presentation across four fixed daily series

The [full third-source comparison](../../docs/research/cn-monthly-third-series-results-20261228.md)
keeps 1,454 sessions including 103 with no positive quote.
All 1,347 available records agree at the close and at
nearest lots with ties to even. Four positive days lack
a public row. The turnover agreement changes with the
clock and issuer. Keep both series and the 357 original
flags. On Windows after the earlier public history run
`python -B -m scripts.cn_monthly_third_series --stage N --save`
for N equal to 1, 2 and 3. On the server after verification
run `python -B -m scripts.report_cn_monthly_third_series --save`.
Both commands use Conda deepstock and no online requests.

### Retrospective minute quantities at monthly boundaries

The [new source](../../docs/research/cn-monthly-minute-source-results-20261228.md)
reopens 203 public historical symbols privately on Windows
under the isolated Arrow reader. Follow that page to replay
stages one through four offline. The [comparison](../../docs/research/cn-monthly-minute-volume-results-20261228.md)
uses times, counts and checksums on the server. In Conda
deepstock run `python -B -m scripts.report_cn_monthly_minute_volume --save`.
There are 213 complete exact dates among 307, including
51 of 66 priority dates. Preserve 61 incomplete dates,
32 full-grid differences, one missing identifier and eleven
interval contradictions. Keep all withheld openings.

### What remains after the monthly minute checks

The [missing labels](../../docs/research/cn-monthly-minute-gaps-results-20261228.md)
are all immediately before the first positive volume.
[Daily quantities](../../docs/research/cn-monthly-minute-daily-results-20261228.md)
agree on 575 of the 576 primary and ordinary dates. Keep
000751.SZ on August 6, 2014 separate. The [clock analysis](../../docs/research/cn-monthly-minute-boundaries-results-20261228.md)
finds only 600455.SH on July 3, 2012 has positive labels
well inside an interruption under both minute conventions.
Preserve every original contradiction. In Conda deepstock
with the isolated Windows reader replay
`python -B -m scripts.cn_monthly_minute_gaps --save`.
After the verification transfer, replay on the server.

```bash
python -B -m scripts.report_cn_monthly_minute_gaps --save
python -B -m scripts.report_cn_monthly_minute_boundaries --save
python -B -m scripts.cn_monthly_minute_daily --first --save
python -B -m scripts.cn_monthly_minute_daily --save
```

### Retain both minute sources and the disputed start

All 307 monthly observations now have some activity
evidence. The [missing code](../../docs/research/cn-monthly-minute-alternate-results-20261228.md)
uses the original 000043.SZ. Both minute files agree
on the side of 10:30 for [all 221 overlapping dates](../../docs/research/cn-monthly-minute-paired-results-20261228.md),
but only 56 agree on all common labels. The [600455.SH
time review](../../docs/research/cn-monthly-minute-clocks-results-20261228.md)
keeps both published starts. An alternative 09:46
leaves no full minute under both conventions.
No change to earlier trading masks or admission.

Under Conda deepstock, first on Windows run
`python -B -m scripts.cn_monthly_minute_alternate --stage N --save`
for N equal to one, two and three, then
`python -B -m scripts.cn_monthly_minute_clocks --page --save`.
On the server after the original comparison transfer
replay both commands offline.

```bash
python -B -m scripts.cn_monthly_minute_clocks --save
python -B -m scripts.report_cn_monthly_minute_paired --save
```

### What the closing minutes verify

The [Shanghai minute checks](../../docs/research/cn-monthly-closing-minutes-results-20261228.md)
have 46 complete grids, including ten with activity
marked 14:58. The [aggregate verification](../../docs/research/cn-monthly-verified-auction-results-20261228.md)
matches all 2,208 earlier BaoStock bars and 46 Tushare
15:00 quantities. The two remaining joint rate differences
are October 23, 2020 on 601801.SH and 603813.SH.
In a [separate Shenzhen session](../../docs/research/cn-monthly-volume-exception-results-20261228.md)
on August 6, 2014, nearest whole lots cannot distinguish
the original eight-share difference. Leave original
amounts and dates intact.

In Windows Conda deepstock with the isolated reader replay
`python -B -m scripts.cn_monthly_closing_minutes --stage N --save`
for N equal to one then two and
`python -B -m scripts.cn_monthly_volume_exception --local --save`.
After the comparison transfer on the server replay
`python -B -m scripts.report_cn_monthly_verified_auction --save`
and `python -B -m scripts.cn_monthly_volume_exception --save`.

### Actual minute prefixes and dated halt precision

On the [six closing labels](../../docs/research/cn-monthly-closing-intervals-results-20261228.md)
both residual ranges are skipped between 14:56 and 14:57.
Do not interpolate. The [signed reproductions](../../docs/research/cn-monthly-minute-notices-results-20261228.md)
have 39 distinct new intervals. Including the earlier
600455.SH comparison, the [24 dates](../../docs/research/cn-monthly-minute-seconds-results-20261228.md)
have 23 positive labels compatible with explicit second
bounds on an end label, 13 with minute-only starts, one
uncertain adjacent resumption and a date-only case.
No changes to the original 48 interior labels.

In Conda deepstock on the server replay
`python -B -m scripts.report_cn_monthly_closing_intervals --bounds --save`.
On Windows after bounds verification with the isolated
reader use `python -B -m scripts.cn_monthly_closing_intervals --save`
and `python -B -m scripts.cn_monthly_minute_notices --save`.
On the server after verification transfer replay
`python -B -m scripts.report_cn_monthly_closing_intervals --save`
and `python -B -m scripts.report_cn_monthly_minute_seconds --save`.

### Common register for the 307 historical questions

The [original 307](../../docs/research/cn-monthly-halt-register-results-20261228.md)
fall in 288 issuer-months. The [intersections](../../docs/research/cn-monthly-source-intersections-results-20261228.md)
put 80 dates in 77 mature and normal quoted combinations.
Only one shares an issuer and month with the 625. No
disputed date coincides with a date in the 197 market
reviews. Retain both registers. Two offline readers on
the server under Conda deepstock provide a complete replay
and optional single observation lookups without --save.

```bash
python -B -m scripts.report_cn_monthly_halt_register --save
python -B -m scripts.report_cn_monthly_source_intersections --save
python -B -m scripts.report_cn_monthly_halt_register --symbol 000043.SZ --day 20120131
python -B -m scripts.report_cn_monthly_source_intersections --symbol 002578.SZ --cutoff 20120427
```

Both views are retrospective. Never put a later flag
in a cutoff feature or infer execution from time coverage.

### C1 early interruption evidence

[Whole-lot observations](../../docs/research/cn-monthly-priority-lots-results-20261228.md)
cannot distinguish the [five complete discrepancies](../../docs/research/cn-monthly-priority-checks-results-20261228.md).
All five are within 98 shares. The sixth primary symbol
remains absent. [Opening evidence](../../docs/research/cn-monthly-priority-clocks-results-20261228.md)
includes four of 11 first sessions by 09:31. Preserve
the incompatible 002260 descriptions and the isolated
002089 15:00. No withheld open is changed. In Conda
deepstock on Windows with the existing private reader
replay `python -B -m scripts.cn_monthly_priority_lots --save`.
Use the resulting proof on the server.

```bash
python -B -m scripts.report_cn_monthly_priority_checks --save
python -B -m scripts.report_cn_monthly_priority_clocks --save
```

### All 576 dates at their recorded precision

All 32 complete disputed differences share a nearest
lot. All 61 incomplete sums still differ to whole
lots. The [primary comparison](../../docs/research/cn-monthly-quantity-precision-results-20261228.md)
keeps every discrepancy. The [two isolated closes](../../docs/research/cn-monthly-isolated-close-results-20261228.md)
have conflicting afternoon labels even with an exact
daily total. In Windows Conda deepstock with the
[previous isolated reader](../../docs/research/cn-monthly-volume-resolution-results-20261228.md)
replay both additions.

```bash
python -B -m scripts.cn_monthly_volume_resolution --save
python -B -m scripts.cn_monthly_isolated_close --save
```

On the server use both proofs under Conda deepstock
with `python -B -m scripts.report_cn_monthly_quantity_precision --save`.
Never use the 10,000-share boundary as a correction.

### Conditional residuals for the partial days

All 61 [incomplete Shanghai days](../../docs/research/cn-monthly-gap-comparison-results-20261228.md)
fall below their daily bounds. All 55 prior controls lie
within the bounds. Keep all six cases above the largest
observed minute and preserve the missing clocks. No
imputation or implied admission. On Windows in Conda
deepstock with the earlier isolated reader replay the
[stored public files](../../docs/research/cn-monthly-gap-reference-results-20261228.md)
with `python -B -m scripts.cn_monthly_gap_reference --save`.
On the server with that private proof in Conda deepstock
use `python -B -m scripts.report_cn_monthly_gap_comparison --save`.

### Monetary evidence on the incomplete Shanghai records

[The turnover review](../../docs/research/cn-monthly-gap-turnover-results-20261228.md)
records four additional afternoon contradictions. Six
cases exceed the largest observed minute in quantity and
[amount](../../docs/research/cn-monthly-gap-amounts-results-20261228.md).
Keep 600617 separate at a daily rounding boundary. With
the isolated reader in Windows Conda deepstock replay
`python -B -m scripts.cn_monthly_gap_turnover --save`.
With that proof in the server Conda deepstock environment
use `python -B -m scripts.report_cn_monthly_gap_amounts --save`.
No minute is restored.

### Exact calendar dates and notice clocks

The [dated review](../../docs/research/cn-monthly-dated-flags-results-20261228.md)
separates the cutoff table from subsequent sessions.
Use server Conda deepstock for both commands.

```bash
python -B -m scripts.report_cn_monthly_dated_flags --save
python -B -m scripts.report_cn_monthly_dated_flags --symbol 000688.SZ --cutoff 20130426
```

A null lookup cannot approve any input. Keep unknown
status and all withheld openings. Windows verified
[all nine band notices](../../docs/research/cn-monthly-resumption-rules-results-20261228.md).
With the previous isolated PDF readers in Conda
deepstock on Windows replay offline with
`python -B -m scripts.report_cn_monthly_resumption_rules --cache artifacts/takeover-20261224/filing-readers30/listing --save`.

### Original dates, separate opening constraints

Replay both [daily band boundaries](../../docs/research/cn-monthly-rule-boundaries-results-20261228.md)
and [subsequent press references](../../docs/research/cn-monthly-status-press-results-20261228.md)
offline in server Conda deepstock with the retained PDF
readers. Keep minutes and seconds distinct.

```bash
python -B -m scripts.report_cn_monthly_rule_boundaries --save
python -B -m scripts.report_cn_monthly_status_press --cache artifacts/takeover-20261224/filing-readers30/names --save
```

Do not infer opening feasibility from a daily exemption.
Do not move any press observation to the earlier cutoff.

### Multiple suspension periods

Replay [the strict clock parser](../../docs/research/cn-monthly-multiple-halts-results-20261228.md)
and [the external comparisons](../../docs/research/cn-monthly-halt-validation-results-20261228.md)
in server Conda deepstock. Both commands are offline.

```bash
python -B -m scripts.report_cn_monthly_multiple_halts --save
python -B -m scripts.report_cn_monthly_halt_validation --save
```

Keep 002703's third start at its original stored value
and retain the dated 13:13:42 alternative separately.
Keep all first and subsequent interruptions, including
touching endpoints and the two open ends. No release.

### Candidate times are retrospective evidence

The [retained notice review](../../docs/research/cn-monthly-halt-corroboration-results-20261228.md)
and [diagnostic lookup](../../docs/research/cn-monthly-halt-candidates-results-20261228.md)
are offline in server Conda deepstock. Use the historical
symbol. All returned openings are withheld.

```bash
python -B -m scripts.report_cn_monthly_halt_corroboration --save
python -B -m scripts.report_cn_monthly_halt_candidates --save
python -B -m scripts.report_cn_monthly_halt_candidates --symbol 002703.SZ --day 20121102
```

Do not send any retrospective record to a cutoff reader.
Preserve both time conflicts and both ambiguous memo dates.

### Monthly exceptions with full public notice text

In server Conda deepstock use the archived readers to
check [the earlier notice bodies](../../docs/research/cn-monthly-halt-edge-notices-results-20261228.md)
and [minute activity](../../docs/research/cn-monthly-halt-edge-times-results-20261228.md).

```bash
python -B -m scripts.report_cn_monthly_halt_edge_notices --cache artifacts/takeover-20261224/filing-readers30/names --save
python -B -m scripts.report_cn_monthly_halt_edge_times --save
```

The additional 37 dates include two manually checked
references. Do not treat the first positive minute as
evidence for an unstated interruption endpoint.

### Consolidated development interruption review

Use [the retrospective table](../../docs/research/cn-monthly-halt-overlay-results-20261228.md)
on the server in Conda deepstock. Preserve second-level
clocks, both conflicting cases and all 2,112 original flags.

```bash
python -B -m scripts.report_cn_monthly_halt_overlay --save
python -B -m scripts.report_cn_monthly_halt_overlay --symbol 600455.SH --day 20120703
```

Never load it as a signal or executable open.

### Dated multi-session interruptions

The [unfiltered issuer inventory](../../docs/research/cn-monthly-halt-continuations-results-20261228.md)
and [four daily sequences](../../docs/research/cn-monthly-halt-returns-results-20261228.md)
retain 27 intermediate suspensions. The 15:00 quantity
on 002089 remains necessary for the daily sum despite the
announced 13:00 start. Keep its opening withheld.

Run the first two commands on the quantitative computer
in Conda deepstock. After the checked metadata transfer,
run the third in server Conda deepstock.

```bash
python -B -m scripts.cn_monthly_halt_continuations --save
python -B -m scripts.report_cn_monthly_halt_returns --host quantitative --cache artifacts/takeover-20261224/filing-readers30/names --save
python -B -m scripts.report_cn_monthly_halt_returns --host server --cache artifacts/takeover-20261224/filing-readers30/names --save
```

### Separate development indicator copies

Keep the [272 original indicators](../../docs/research/cn-monthly-indicator-reconstruction-results-20261228.md)
and the proposed rows in the private server archive.
The [285-session replay](../../docs/research/cn-monthly-indicator-replay-results-20261228.md)
has zero invalid indicators in the copy and the same
118 withheld opens. Never substitute the copy in a
portfolio. In server Conda deepstock run these commands in order.

```bash
python -B -m scripts.report_cn_monthly_indicator_reconstruction --save
python -B -m scripts.report_cn_monthly_indicator_replay --save
```

### Development history of indicator copies

[2,674 development dates](../../docs/research/cn-monthly-indicator-development-results-20261228.md)
reproduce the 285-session evidence. Keep 2,990 withheld
opens and all other unresolved fields. The [calendar
comparison](../../docs/research/cn-monthly-indicator-use-results-20261228.md)
has 14 affected issuer-months. Use the earlier private
indicator and session copies in server Conda deepstock.

```bash
python -B -m scripts.report_cn_monthly_indicator_development --save
python -B -m scripts.report_cn_monthly_indicator_use --save
```

### Earlier listing notices and strict session replay

Use [four earlier issuer notices](../../docs/research/cn-monthly-warmup-issuers-results-20261228.md)
from the Windows cache and only the verified metadata
on the server. The [listing event replay](../../docs/research/cn-monthly-listing-events-results-20261228.md)
requires earlier publication for every start and exit.
Keep all five same-day gaps open. No new quote, open
or zero turnover is implied. In Conda deepstock run
the first command on Windows and the second on Linux.

```bash
python -B -m scripts.report_cn_monthly_warmup_issuers --cache artifacts/takeover-20261224/filing-readers30/names --save
python -B -m scripts.report_cn_monthly_listing_events --save
```

### Boundary sessions and issuer pricing roles

Check the [74 transitions](../../docs/research/cn-monthly-listing-edges-results-20261228.md)
and the [price-band groups](../../docs/research/cn-monthly-opening-classes-results-20261228.md)
on the server in Conda deepstock. Treat the 81-session
gap for 000520 separately. Preserve the 95 timing
overlaps, earlier and same-day papers, cancelled
notices and non-IPO transactions.

```bash
python -B -m scripts.report_cn_monthly_listing_edges --save
python -B -m scripts.report_cn_monthly_opening_classes --save
```

### C1 price references and prior cutoffs

Run [the transaction review](../../docs/research/cn-monthly-special-prices-results-20261228.md)
and [the opening calendar](../../docs/research/cn-monthly-opening-eligibility-results-20261228.md)
in Conda deepstock on the server. Preserve the two
amounts without an explicit opening role and all
3,290 sessions with a timing or price issue. A halted
issuer at the preceding cutoff can still be a holding.

```bash
python -B -m scripts.report_cn_monthly_special_prices --save
python -B -m scripts.report_cn_monthly_opening_eligibility --save
```

### First-session restrictions and the one-hour notices

Use the [2012 notice comparison](../../docs/research/cn-monthly-notice-timing-results-20261228.md)
before replaying the [first sessions](../../docs/research/cn-monthly-first-opening-results-20261228.md).
Keep all 28 original questions, including 22 consistent
with the historical hour. Preserve the ordinary flag at
the prior cutoff independently of subsequent observations.
On the server with Conda deepstock run

```bash
python -B -m scripts.report_cn_monthly_notice_timing --save
python -B -m scripts.report_cn_monthly_first_opening --save
```

### First-day names and missing public search windows

Use [the first-day reader](../../docs/research/cn-monthly-listing-names-results-20261228.md)
in Conda deepstock on the server using
`python -B -m scripts.report_cn_monthly_listing_names --save`.
Keep both earlier warnings and all 1,424 same-day names.
On Windows verify [the 271 additional pages](../../docs/research/cn-monthly-listing-directory-results-20261228.md)
with `python -B -m scripts.report_cn_monthly_listing_directory --save`.
This command is offline. Use original exchange codes
and validate public attachments separately.

### Prior listing paper reconciliation

Check the [two directories](../../docs/research/cn-monthly-listing-title-coverage-results-20261228.md)
on both hosts with `python -B -m scripts.report_cn_monthly_listing_title_coverage --host server --save`
or `--host quantitative`. Keep all 13 cases without a prior
noncancelled title, the two earlier warnings, related supplements,
and differing versions. Reuse 391 distinct earlier files before
[the additional receipts](../../docs/research/cn-monthly-listing-files-results-20261228.md).
In Windows Conda deepstock run the offline check
`python -B -m scripts.capture_cn_monthly_listing_files --save`.
The 656th attempt was interrupted before HTTP headers.
Keep both attempt records. No risk flag changes.

## Next phases

The fixed synthetic capacity check is
`conda run -n deepstock python scripts/benchmark_monthly_kit.py`. Run in a
fresh process. It builds 5,500 names over 16 artificial weekday years,
an integer-lot simulation with the provisional commission and dated fees,
an eligible benchmark and 1,000 fast diagnostic controls. Include panel
creation in the 600-second limit and use a 4,000,000,000-byte peak resident
limit. The small `--smoke` mode checks plumbing only. Neither mode uses
actual market data. Keep the C1 decision tied to the exact simulator.

At `937ba1e` the fresh Windows process completed the full synthetic
benchmark in 67.351 seconds. Peak resident memory was 2,639,532,032 bytes.
It used 4,174 weekdays, 191 monthly decisions, 5,119 simulated fills and
1,000 fast controls. This meets both capacity targets for this test.
The separate full-size C1 synthetic check at `404afe1` used
`scripts.validate_cn_monthly_controls.fixture(size=5500, seed=20261224)`
and `validate_controls` on the isolated server. A single process used
2,870 artificial weekdays, 108 monthly decisions and 1,000 complete
cash simulations in 419.858 seconds with peak RSS of 3,339,685,888
bytes. This includes fixture construction. It exercises all nine checks
without measuring any actual market performance.

- **P2 (CN)** needs independent historical status and publication evidence before a fresh input review. No issuer exclusions based on current security status.
- **P3 (US):** a Norgate adapter, the integration test against a recorded Defensive ETF result, and a performance test.
- **Long-short and borrow costs:** P3, only for US studies.
