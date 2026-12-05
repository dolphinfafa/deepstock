# Independent Granville Stock Portfolio

October13 source follow-up adds Windows-local diagnose_granville_sources:
re-read pinned full inventory/effective membership, probe every member quote
gap with raw/TOTALRETURN NONE and Major Exchange Listed ALLMARKETDAYS, retain
WBA capital-event evidence. Dates, bars and event details stay Windows; only
counts/classification/hash summary leaves. Recovered quotes require a separate
new inventory. Provider-confirmed no eligible trades are not executable quotes
or suspension proof. All18fixed windows retain original gates and status.
Norgate Platinum already covers2005 history; no purchase is authorized/needed
for these calls. Historical sectors and terminal accounting remain separate.

New manifests can explicitly pin terminal-events.json and all source hashes.
US analytical units convert through the last verified adjusted/raw ratio.
Cash entitlement is receivable until verified payment; rights require a
verified value on every outstanding session and payment evidence. Unknown
WBA CVR value/date blocks, never cash at theUSD3cap or an invented zero.
Distributions use a separate terminal event ledger, never fake market SELL
fills. Old manifests/ledgers stay identical. This remains analytical units,
not broker-share replication. Existing BUY/SELL ledger audit intentionally
does not certify new terminal-event ledgers. No orders or promotion.

User approved separate US/A-share individual-stock portfolio tests on October 6.
`granville_stock_portfolio` is a new Both research candidate, not an ARC route
and not a rewrite of `granville_ma_swing` ETF evidence.

Before performance, `config/granville_portfolio_v1.json` fixes all rules. Reuse
the ETF v1 three entry families (20/60/200 MA and ATR14), unchanged confirmation,
trend, stop and cooldown rules. Compare `time_7` (original close-day seven
time exit) and `trend_only` (no fixed time exit, same risk/signal exits). Ordinary
signal exits still need three held sessions. Primary display is fixed to
trend_pullback/time_7. All six pairs and base/10bp-slip stress remain reported.

Maximum five positions; each new position targets 16% of opening account NAV,
entry gross ceiling 80% and entry single-name ceiling 20%. These are entry caps,
not daily forced rebalancing; price drift is separately reported. No leverage,
shorts, daily ranking replacement or pyramiding. Sell intents execute first at
a later legal open; only actually freed slots/cash are then available to ranked
prior-close candidates. A blocked sell cannot finance another purchase. No
same-symbol same-open exit/reentry; three-session per-symbol cooldown.

Select by previous close's 126-session relative total-return strength against
the local ETF; deterministic ticker tie-break, no outcome/winner selection.
Prior 20-session average turnover >= USD10m / CNY100m; prior-session volume
participation <=1%. US S&P500 historical eligibility; CN latest completed
monthly CSI300 snapshot, never a future month or today's survivor list. The
monthly snapshot is a lagged historical proxy, not proof of exact daily index
membership or first-seen publication time. All historical constituents in the
requested sample are included. Stocks with inadequate history simply cannot
signal; missing executable quotes are not fabricated.

Common evaluation 2025-01-02–2026-09-29, source warm-up from 2024-01-02. Data
coverage determines per-market exchange sessions, not cherry-picked start/end.
2026-01-02 split is retrospective diagnostic only. Fixed 504/252/252 rolling
ledger slices are reported if long enough; do not invent windows for this short
sample. No claimed long-history robustness or genuinely unseen prospective OOS.

## Data, accounting and limitations

Norgate runs only on the quantitative computer's dedicated Deepstock Python.
Raw NONE and TOTALRETURN OHLC plus historical membership are retained/registered;
licensed bars never uploaded. Tushare daily/factors/actual limit prices,
suspension declarations and stock dividends are captured on the server,
without minute endpoints or changing auction quotas/schedules.

This stage tests **analytical economic total-return units**, not a historical
broker-share/cash-dividend payment/reinvestment reconstruction. Raw OHLC gives
entry-lot reference (US 1 share, CN 100 shares), volume capacity and CN actual
limit-open checks. After provider adjustments, economic units must not be
mislabelled broker-executable shares. Do not add explicit dividend cash again
to adjusted prices. CN deducts a fixed conservative 20% of held cash dividends
on ex-date, not actual holding-period-dependent deferred tax settlement; US
investor-specific withholding/capital-gain taxes are not modeled. Cash yield 0.
No raw-share, cash-settlement, opening-auction or real-account replay claim.

US: 2.5bp commission, minimum USD1, 2.5bp slip. CN: 3bp commission, minimum
CNY5, 5bp slip, 0.1bp transfer both sides, 5bp stamp duty on stock sales
(post-2023 rule, not the ETF exemption). Both retain 10bp-slip stress.
CN T+1 excludes same-day exits. Suspensions/limit opens delay fills; prior
volume caps allow partial exits and preserve intent. Missing internal prices
need explicit suspension evidence; stale marks are flagged, never executable.
US sparse quotes strictly before both first historical index eligibility and
evaluation are retained as audited NaN warm-up, not filled or discarded. Rolling
readiness cannot resume until a full continuous history exists. Evaluation or
already-eligible unexplained gaps still block; no security is removed.
Stock action entrance logs factor quantization and checks the supplied ex-date
reference. A single nominal entitlement with a small diluted-reference residual
(at most 0.5% of preceding raw close) is retained with an explicit audit warning,
not replaced by an inferred amount. This is a diagnostic allowance, not proof
of real-share execution accounting. Multiple/aggregate disclosures still need
one uniquely corroborated total; equal implementation revisions within the
same fiscal period collapse, not separate periods. Incomplete or non-unique
nominal payouts remain explicit unknowns and block any case held through the
event, not unrelated/unheld portfolios (including the all-cash warm-up).
Unspecified stock-only cash
remains null and blocks any case genuinely held through its ex-date; no fake
zero cash/tax is created. Norgate None terminal dates mean still-listed names.
Small source factor revisions confined to the all-cash warm-up, with unchanged
raw ex-reference, absolute step <=0.001 and relative step <=0.1%, remain in the
unchanged prices and are explicitly audited. Unexplained evaluation-period
steps still block. This does not manufacture an action or repair a price.
If a held security ends and verified terminal proceeds are unavailable, block
the result rather than sell at a fictional last/zero price or omit the stock.

Historical sector classifications are not available: no sector cap is claimed,
and this remains a research/paper blocker. Future execution work also needs
raw-share corporate actions, taxes, settlements and verified terminal handling.
All freezes and order permissions elsewhere remain unchanged.

CLI: `python -m scripts.run_granville_portfolio --market US|CN --data-dir ...`.
Supply `--benchmark` with the existing US SPY file / CN ETF source directory.
To combine summaries only, use `--us-summary ... --cn-summary ...`; registered
licensed rows never leave Windows. Case failures never change the principal.
Dataset collection: `python scripts/prepare_granville_stock_data.py --market ...`.
Server edit/test → GitHub → clean quantitative-computer pull is mandatory.

## October 6 results and remaining gates

Immutable publication: `artifacts/research/granville-stocks/20261006-fixed-v1/`.
US ran on the quantitative computer, CN on the server; both started from clean
`375c4d3` with source snapshots and runtime versions. The Windows runtime is
3.12.14 versus server 3.12.13, explicitly retained. Raw config byte hashes differ
under Windows CRLF; full parsed contracts must match and both raw hashes plus a
semantic configuration hash are retained. This is not permission to change rules.

535 US historical members / 338 CN monthly historical members; evaluation has
436 / 423 respective sessions. All 24 fixed cases retained: 22 completed and
2 blocked. US trend_pullback/trend_only, both cost cases, held WBA-202508 into
August 28, 2025; verified full terminal proceeds are missing. No fictional sale,
stock removal or substitute principal. The time_7 principal completes.

| Base cost | US cumulative / CAGR / MDD | CN cumulative / CAGR / MDD |
| --- | --- | --- |
| ma_cross / time_7 | -9.99% / -5.90% / -17.21% | +11.07% / +6.45% / -13.93% |
| ma_cross / trend_only | -4.36% / -2.54% / -18.58% | +9.40% / +5.50% / -17.80% |
| trend_pullback / time_7 (principal) | +22.26% / +12.32% / -17.89% | -10.48% / -6.38% / -28.36% |
| trend_pullback / trend_only | blocked — WBA proceeds | +13.02% / +7.56% / -26.41% |
| deviation_reversal / time_7 | -7.66% / -4.50% / -25.70% | +0.37% / +0.22% / -19.76% |
| deviation_reversal / trend_only | -8.04% / -4.73% / -28.73% | +4.84% / +2.86% / -20.29% |
| local ETF 100% buy/hold | +32.14% / +17.48% / -18.75% | +14.97% / +8.67% / -12.71% |

Principal average exposure 75.24% US / 69.81% CN; annualized round-trip turnover
31.74 / 30.00. US 10bp-slip stress cuts principal cumulative return from 22.26%
to 4.66%, not an isolated brokerage-fee deduction: costs can change lot/cash
paths under the same rules. No high-return alternative is promoted. Even the
80%-initial SPY benchmark returns 25.71% with -15.12% MDD, stronger than the
principal. CN shows no gain from promoting this stock-rotation principal.

Data audit retains SW's 82 sparse pre-index warm-up dates as NaN; evaluated US
sessions are complete. CN retains 103 small unchanged-reference factor moves
confined to inactive warm-up; no adjusted price is repaired. Implementation PDF
1220848913 independently verifies 601898's 2024-08-20 total cash dividend 0.555
(annual 0.442 + special 0.113), which Tushare listed incompletely. Public PDF,
registered source/derived evidence and hashes remain local ignored artifacts.
300803 cash for two reported stock-only events remains unspecified; none of the
completed cases was held through those dates. A genuinely held case must block.

There are zero full 504+252 rolling windows: sample is too short. No forward OOS,
historical sector cap or real-share settlement claim. Next: verified WBA cash/
contingent-right/settlement evidence; longer point-in-time OHLCV; action, industry,
tax/settlement accounting; new predeclared cost/holding diagnostics rather than
selecting a winner from these results. No Paper, Live or new observer schedule.

## Fixed next experiment: entry episodes v2

User removed the independent ETF MA-swing strategy and approved portfolio
optimization. ETF registrations/pages are retired, not shared helpers or past
data; v1 `parent_strategy` is immutable historical lineage, not a live dependency.

Before new performance, `config/granville_portfolio_episodes_v2.json` registers
one change only for trend_pullback/time_7: compare `signal_level` versus
`once_per_episode`, both original costs. A continuous true run of the unchanged
close signal is an episode. A false close re-arms the next true run; at most
one successful buy per stock per episode. Warm-up episodes are counted, and
unfilled/capacity/slot-blocked opportunities do not consume eligibility. This
proxy is not proof of a distinct new physical pullback. Original cooldown,
limits, stops, next-open fills, rankings, sizes and 7-day exits are unchanged.

Each market retains four cases (eight total); all original 24 cases/blocks are
also retained. Before comparing the new rule, independently replay base/stress
baseline and compare every original daily field and trade against SHA-verified
immutable ledgers. Do not promote a winner. All history was already seen;
this is neither forward OOS nor new full walk-forward evidence.

CLI: `python -m scripts.run_granville_optimization --market US|CN --data-dir ...
--baseline-dir ... --output-dir ...`. It reuses all registered input versions,
never downloads or rewrites dataset manifests. Two summaries can be published
with `--us-summary ... --cn-summary ...` into a fresh ignored directory under
`artifacts/research/granville-stock-optimizations/`; licensed US bars stay local.
Cross-node contracts compare complete parsed baseline and experiment configs.

Diagnostics: completed-position exit reasons/holding and realized PnL (includes
fill slippage/charges, does not allocate dividend tax); repeated successful
entries in the same episode; cash costs separately by fees/slip/dividend tax;
stress-minus-base net change = changed-path marked gross PnL minus extra direct
cost. Direct cash costs divided by initial capital are not compounded return
drag, and this identity is not a tradable zero-cost/reinvestment counterfactual.
Final open holdings and partial/deferred fills remain, never fake liquidation.

Later experiments (not stacked in v2): risk-normalized sizing, verified
historical sector/correlation constraints, low-frequency market filtering, and
longer point-in-time history/verified terminal accounting. Preserve US/CN
separation, freezes, observation writers and all order gates.

### v2 result — retain the negative finding

Run code `8ba2b27`, clean on both nodes; Python3.12.13 server / 3.12.14 Windows.
All eight new cases completed. Baseline daily and trade fields independently
match their original SHA-verified base/stress ledgers. Original24 cases and
the two WBA trend-only blocks remain, not reclassified as successful.
Publication: `artifacts/research/granville-stock-optimizations/20261006-entry-episodes-v2/`.

There were zero repeated successful same-episode buys in both markets/costs.
US suppresses one otherwise unused candidate-session; CN suppresses none.
Consequently all return, turnover, exposure and fill results are unchanged:
US base CAGR12.32%, MDD-17.89%, annual turnover31.74; CN base CAGR-6.38%,
MDD-28.36%, turnover30.00. Stress cumulative remains US4.66%, CN-12.48%.
The proposed episode restriction is redundant on this seen sample, not an
improvement and not proof that every broader form of rapid reentry is harmless.

Completed-position diagnostics, fees/slippage included and dividend tax not
allocated: CN time-exit222 positions net realized +CNY119,597, stop56 -83,379,
signal80 -45,412. US time223 +USD142,439, stop34 -61,590, signal92 -58,585.
This conditional grouping is NOT a counterfactual for holding those winners
longer or disabling stops. It motivates studying failed entries and risk
concentration as well as exits, not automatically extending all holds.

US stress-minus-base cumulative -17.6023pp cash-identity decomposes to extra
direct cost7.7868pp and changed-path marked gross PnL-9.8155pp. CN -2.0043pp
decomposes to extra direct cost4.9393pp and changed-path gross PnL+2.9350pp.
These are initial-capital cash ratios at actual fills, not gross strategy CAGR
or evidence that a zero-fee strategy could realize the added-back costs.

Both nodes passed244 tests and frontend production build passed. No winner
promotion, new observer task, Paper or live permission. Future one-dimension
experiments need their own fixed spec; do not silently tune v2 after this null
result. Remaining terminal/history/industry/settlement gates are unchanged.

## October 7 fixed US-only sizing v3

config/granville_us_sizing_v3.json preregisters only risk shrink: target16% ×
min(1, point-in-time eligible pool median20-session adjusted-return volatility /
stock volatility), ddof0, immediately preceding close. Median uses historical
membership, ready indicators, original liquidity gate and finite positive vol;
not only entry signals or chosen names. Invalid/zero volatility blocks and is
logged. Low-volatility names never exceed16%; residual stays zero-yield cash.
No daily rebalancing/adds; original5 slots/80% entry cap/ranks/signals/time_7/
stops/cooldown/costs unchanged. Same535 pool/registered versions/warm-up/evaluation.

Four US cases: fixed16% / shrink × base / stress. Both baseline ledger hashes
and every old daily/trade field must reproduce before comparisons. Licensed bars
and full ledgers stay Windows. Original24/v2 cases remain. CN historical evidence
is preserved under Both and explicitly not rerun. API extends
market_results.US.sizing_experiment; original headline never promoted by result.
No migration, genuinely unseen OOS, complete504+252 window or Paper/Live claim.

CLI: python -m scripts.run_granville_us_sizing --data-dir ... --baseline-dir ...
--output-dir ...; server publication uses --us-summary and --history-publication.
Run from clean committed source, pin source/config/input fingerprints before and
after. Separate easy-tdx CN audit is not a data source for this experiment.

October7 implementation/verification is ready but real US v3 results are pending:
the quantitative computer's20008 relay listener was absent and three SSH checks
returned connection refused. No Windows pull/test or licensed-data experiment
occurred, no alternative-node/synthetic substitution, no new outcome published.
Restore the quantitative computer/FRPC, then clean pull, local tests, four-case
runner and summary-only publication. Keep old US/CN/v2 evidence visible.
Catalog as_of remains October6 (latest completed evidence), while October7
planning appears in progress; a newer empty plan must not displace real metrics.

### v3 result after quantitative-node recovery

The20008 tunnel recovered. DESKTOP-ORNLESD/admin had a clean worktree; ff-only
pull reached fa1f84c and dedicated Python3.12.14 passed265 tests (75.77s).
Four real US cases completed from clean fa1f84c, unchanged535-name inputs and
436 evaluation sessions. Both base/stress baseline daily and trade fields match
their original SHA-verified ledgers. No invalid-volatility candidate was admitted;
maximum entry target remains16%. No CN rerun or result-based parameter change.

| US sizing / cost | Cumulative | CAGR | MDD | Sharpe | Annual turnover | Mean exposure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| fixed16% / base | 22.26% | 12.32% | -17.89% | 0.58 | 31.74 | 75.24% |
| fixed16% / stress | 4.66% | 2.67% | -18.40% | 0.23 | 31.83 | 75.25% |
| shrink only / base | 6.77% | 3.86% | -13.56% | 0.33 | 22.67 | 53.58% |
| shrink only / stress | -3.06% | -1.78% | -14.17% | -0.05 | 22.76 | 53.69% |

Mean cash rises from24.76% to46.42% in base; direct cost/initial capital falls
from5.65% to3.95%, but this is an amount ratio, not compounded return drag.
Buy fills remain349 base /350 stress under both sizing policies. Lower exposure
and turnover do not imply fewer entry/exit events. The smaller drawdown comes
with substantially less return and lower Sharpe: this seen-sample diagnostic
does not establish a better strategy. Neither case beats SPY's17.48% CAGR;
the80%-initial SPY comparison is not dynamically risk/cash matched.

Windows-only ledger comparison also matches date/symbol/action/reason sequences
between sizing policies at each cost. Base shrinks250 of349 buys; stress251
of350. Base mean target11.39%, median11.92%, minimum2.44%. This sizes the same
observed trade events differently; it does not improve entry or exit timing.

Pre-split2025 base returns are -3.88% fixed / -3.41% shrink; retrospective2026
slice +27.21% / +10.54%. Both slices were already seen, and the latter has only
186 sessions; reference annualization is not genuinely unseen OOS evidence.
Shrink stress-minus-base cumulative -9.8319pp decomposes into additional direct
cost5.6277pp and changed-path gross PnL-4.2042pp using the actual cash identity,
not a tradable zero-cost counterfactual or identical stress/base fills.

Windows full ledgers/source snapshots remain under
artifacts/research/granville-stock-nodes/US-20261007-sizing-v3-restored/.
Only market_summary.json (479298 bytes, SHA256
ef778421041838c2ee55ec51b832583cdb97fdb89759b6209441ff9350a97d91) was copied.
Server immutable publication/report:
artifacts/research/granville-stock-sizing/20261007-risk-shrink-v3-restored/.
Baseline headlines, original24 cases/two WBA blocks, v2 and Both/CN history
remain. The real October7 publication becomes latest; the catalog's historical
October6 placeholder does not create a competing empty October7 run.

Keep research-only. Next requirements remain longer point-in-time history,
verified terminal proceeds, industry and real-share/tax/settlement accounting.
Any new entry/holding/filter change requires a separate fixed experiment, not
post-hoc selection from these four results. No new observer, Paper or Live orders.

Release verification after publication: server266 tests(84.27s), Windows266
tests at f1cf499(49.78s), frontend typecheck/build passed. Latest-display tests
now use isolated SQLite instead of local real artifacts, and cover both planned
versus completed and newly completed versus older evidence. Authenticated
production detail/report match publication; dataset provenance links the new
run, both licensed previews are empty; AHL/tail gates and livefalse/killtrue
remain. Repeat ingestion creates zero additional sizing runs. Results/workflows
were pushed to GitHub and ff-only synchronized; no expensive engine rerun.

## Subsequent October7 correction — US membership coverage invalidates comparison

The preceding v1/v2/v3 outputs and interpretations are historical records, not
current validation conclusions. Readiness inspection found US membership ends
2026-08-21 despite OHLC/calendar ending2026-09-29. Registered input
84993cbfd27161f8e2f498a19fb9a4aa6edb66c4ac81376ac4808fae419de4db,
sourceSHA1c5751bc61af6a200a81339cdbabbc7025c107748948159ed5b5344ba7a9ccce,
contains503 active symbol intervalsAugust21 but0 August24/September29.
Twenty-six evaluation sessions follow its cutoff. Original baseline has20
zero-position sessions startingSeptember1. Unknown future membership was
mistaken for known ineligibility; trade replay verification did not detect it.
US annualized12.32%/3.86% and other original/v2/v3 outputs therefore remain
auditable impaired diagnostics, NOT valid full-period performance or evidence
that sizing improved/failed. CN evidence is independent and unchanged.

Added collection/engine coverage entrance blocks a missing-index tail/internal
date, including the first evaluation open's prior close. Never extend cached
members, use current survivors, fill missing status0 or trim evaluation to hide
this. The necessary positive-presence check does not certify full universe
coverage. Old dataset/manifests/results remain byte-identical. Version-matched
quality notices appear on homepage/detail and a separate correction report;
no new empty ResearchRun displaces the old records. A corrected input needs a
new identity and a new fixed rerun, all original24/v2/v3 retained with warnings.

Long-history inventory: liquidity cache requests2005 onward, declares1301
codes,1040 retained mapping codes,261 no-price failures; all14 mapping chunks
endAugust21. These failures require first/last-quote and overlap verification,
not automatic exclusion or an unsupported claim that they predate the sample.
Cache has adjusted close/volume/turnover, not NONE/TOTALRETURN OHLC. Current
Norgate watchlist count1305 is another reason to refresh complete historical
membership rather than reuse the short-window535 pool over decades. SPY OHLC
exists1993-01-29—2026-09-29,8474 rows, but does not fix constituent inputs.

Official completion source:
https://www.sycamorepartners.com/news-article/sycamore-partners-completes-acquisition-of-walgreens-boots-alliance
confirms August28,2025 closing,11.45USD cash per raw share plus one
non-transferable contingent right capped at3USD from future VillageMD monetization.
The cap is not paid cash or known fair value. Actual cash settlement/right
valuation/payment dates remain unknown; WBA's two historical blocks remain.
Retained raw HTML11816 bytes/SHA
1e448a2af5236fc611f26c1796451492da8af10010b27583f4d3aaf936316e70,
registered public evidence version
b600198f52caba1124edd95d16833f7e9b7812199be3ade750fb6ffe70779ff5.
No terminal sale or cash amount is added to strategy ledgers.

Offline Windows audit CLI: python -m scripts.audit_granville_data_readiness
--data-dir ... --history-dir ... --sizing-dir ... --output <new-summary.json>.
It reads registered data, verifies original daily hashes and publishes only
counts/versions/impacts, no licensed prices or full ledgers. Before long-history
performance, refresh raw daily member coverage and complete historical symbol
list, classify legitimate IPO/terminal boundaries, obtain both OHLC adjustments,
then resolve held terminal cash/rights/settlement. No post-hoc rule changes or
new performance run is authorized by readiness collection itself.

Subsequent native metadata verification classifies all261 no-price failures as
terminal before2005-01-01, latest last quote2004-12-03; unresolved overlaps0.
They are legitimate out-of-range for the2005 onward cache, not evidence of261
missing in-sample prices. Current1305 versus old1301 watchlist contains8 new
codes/4 absent codes (including terminal aliases), not automatically4 new
constituents. Native AAPL membership sample has28 observationsAugust20—
September29; WBA sample in that post-removal range is empty. A sample availability
probe does not certify a complete universe. Formal CLI
--verify-provider-metadata captures raw local security/watchlist metadata with
restricted version/hash and returns aggregate classification only; no bars.

Formal Windows audit at clean0b6e8bb confirms allfour sizing cases have26 tail
sessions,20 zero-position days startingSeptember1, and1 tail buy fill (from the
last known prior close). Audit statusblocked is the expected data conclusion,
not a failed CLI.17 input references, source fingerprint retained; native
security metadata version
ac644a1ba22e7feef206cbe30bdfa6a5f09b312fe311077976f288a69fdda037,
rawSHA25ee524f3fcc32150b9b14fc5e63f19e11b37ef12d003404f05932df29a32e39.
Only13122-byte summary copied to server
artifacts/research/granville-stock-nodes/US-20261007-readiness-v1.json,
SHA2c67433d32d2da603e3d19153c4846dff323b6a6b18f620d396e048f056c2ca5,
both nodes verified. No price downloads or performance reruns occurred.

Both nodes passed276 tests (server83.55s, Windows50.69s), frontend build and
authenticated production warning/report smoke passed. Repeat notice ingestion0;
no new research run displaces performance history. Original v1/v2/v3 hashes
unchanged. Livefalse/killtrue remain. Completion of this audit/gate work does
NOT mean corrected membership/OHLC or full WBA proceeds were obtained. Next:
new immutable complete daily-member/universe capture, then required raw/adjusted
OHLC and a separately identified fixed data-correction rerun. Do not reuse
v3's535-name count as a proof of complete refreshed historical membership.

## Fresh native capture and fixed-period data correction

Continuation first acquires new evidence, not another signal/filter experiment.
`python -m scripts.download_norgate_membership --output-dir <new-folder>` pins
2005-01-01—2026-09-29 and required closes from2024-12-31. It captures the entire
current-and-past watchlist before/after, quote-life/asset metadata and every
in-range code's native unpadded daily0/1 response. All codes, including legitimate
pre2005 terminals, remain in the manifest. Missing dates stay unknown; positive
intervals split at gaps. Required-scope gaps block, while older gaps are reported
without claiming complete long-history membership. Native responses/clean daily
views and the manifest are registered/hash-verified; no licensed rows leave
Windows. AAPL/WBA/SW probes confirmed the native series follows quote dates;
SW's sparse early history means non-observation cannot be guessed as0.

`prepare_granville_stock_data --market US --us-membership-dir <new-capture>
--reuse-us-price-dir <old-export> --output-dir <empty-new-export>` consumes only
the declared capture. It selects all actual signal-close/evaluation members,
never forces535. Existing same-date registered NONE/TOTALRETURN prices can be
reused with their original versions; only newly required codes need bars. Old
membership is never reused or rewritten. This corrects the fixed2025-01-02—
2026-09-29 data scope, not a long-horizon performance study. New data still must
pass stock/terminal entrances. All fixed twelve original US cases remain;
new valid output, if obtained, is separately identified and CN remains historical.
Do not use old v3's535-name/ledger-equivalence requirement against corrected
data; preserve that old experiment unchanged. No altered rules, OOS selection,
Paper/Live orders or scheduler changes. Actual acquisition results are recorded
below only after native execution.

Native capture at clean3686f42 completed all1305 codes, verified261 pre2005
terminals, and returned503 members atSeptember29. No aggregate empty tail
remains, but the stronger all-code gate is still blocked: BIGGQ/SBNY/
YELLQ-202607 have required native dates missing; VYLR lacks verified first/last
quote boundaries. Missing historical observations total12695. All original
responses/daily views remain on Windows under
artifacts/research/norgate/membership-native-20261007-v2/; do not relabel this
as complete PIT evidence. No correction performance has run.

`download_norgate_stock_ohlc_inventory` can explicitly load blocked membership
**for evidence acquisition only**, using its entire frozen list, retaining all
codes and querying NONE/TOTALRETURN with no padding. It does not mark any
strategy input ready or weaken the normal load_capture gate. This permits
parallel completion of price evidence while membership/terminal unknowns
remain. Full licensed rows stay local; only hashes/counts/status leave Windows.

Full OHLC inventory completed at clean9413bfc: all1305 frozen codes processed,
1043 in-range securities/4133033 clean rows,262 provider-verified quote lives
outside the request (261 old terminals + VYLR future IPO),zero acquisition/row
cleaning failures. Historical observed-span missing price sessions12693 remain
unfilled; this is not complete-history certification. Native required coverage
still blocks3 codes/168 security-dates, and WBA full proceeds still unknown.
No portfolio engine or corrected-return publication ran.

Inventory manifest34b0e6f4a55dfb8eded0dffd3bcf3784b67066a35f0a1c4a9981e3d70d719f5f,
SHA8333f1e571a4238eea8f646a1b1fe1cc978512f71ab874c6a0b13d8ad6f7c1dc,
Windowsartifacts/research/norgate/stock-ohlc-native-20261008-v1/.
Only3678 aggregate bytes copied to server
artifacts/research/granville-data-readiness/20261008-native-capture-v1/;
membership summarySHA294bc7a7e477e20e44bb2af063d032b3373ae220946266dba8d05d3d64e65fb9,
OHLC summarySHA6ac6fc73c8c84748b621b61d3314e20472adb37d05e3e18f9e768fbb94312a8d,
both nodes verified. New standalone data-readiness report links only new manifest
versions and cannot displace the latest performance run. Catalog progress
distinguishes inventory completion from blocked strategy admission. Metadata
publication allows bounded no-padding/index/unknown policies, never raw payloads;
`publish_data_catalog --since <aware-ISO-UTC>` limits transfer to recent versions.
Before fixed-rule correction: resolve non-quote-day member semantics/independent
index-event evidence; do not loosen gates merely to produce returns. If external
support coordination or an imputation-policy change is necessary, obtain user
direction first. Complete data collection alone grants no trading permission.

Release40caaf5: server/Windows290 tests passed (86.63s/122.30s),6527 recent
price-free version manifests published. Authenticated production report/progress
smokepassed; new report is standalone,26 original research runs/latest sizing
evidence and original market_results remain unchanged. AHL/tail and livefalse/
killtrue gates remain. No engine rerun, valid new metrics, observer or orders.

## Non-quote-day evidence diagnosis

`python -m scripts.audit_norgate_membership_gaps --capture-dir <native-capture>
--output-dir <new-directory> [--probe-provider]` is evidence acquisition only.
It verifies the retained full capture, rechecks its failed records using the
current lifetime validator, and keeps all original manifest/errors unchanged.
Restricted exact missing-date records stay on Windows; summary counts/hashes
may leave that node. The optional probe requests only canonical S&P500 member
indicators with NONE/ALLMARKETDAYS, retaining both responses and comparing them
to existing observations. No OHLC, index assumption, imputation or backtest runs.
Even identical observed-date values and complete padded gap responses never
prove that a missing day's state is an independent historical observation.
The diagnostic always has backtest_admitted=false and cannot be a new usable
membership capture. Current public package documentation describes repetition
of previous closes for price padding, not a sufficient missing-member guarantee.
Resolve that semantic question with documented provider evidence before changing
an admission policy; sending support requests requires user direction.

Native diagnostic completed at clean c8eb883, package1.0.77. Canonical NONE
responses match retained required-period observations; ALLMARKETDAYS returns
all168 missing security-dates as0, with no overlapping-value differences.
Six raw responses and exact gap lists stay local. No missing-day truth is
certified and neither old nor new diagnostic manifests admit a strategy input.
Price-free summary8470 bytes copied toserver, SHA
15d95da8d718fc16c492398810157cdff7624d9e0bed157f3a94af5989f1129b,
bothnodesverified. Support draft: docs/research/norgate-membership-semantics-request.md,
not sent. WBA closing8-K locator0001193125-25-190603/d87240d8k.htm is confirmed
by SEC submissions metadata, but archive403 prevents content verification;
it is not evidence of full paid proceeds or contingent-right valuation.
New standalone semantics report never replaces impaired performance evidence.

Final verification: server299 tests88.40s and quantitative-node299 tests121.92s
passed,49 dependency warnings each.7 recent price-free versions published;
authenticated detail/report/data metadata and empty restricted previews passed.
Original v1/v2/v3 publication SHAs and all prior financial evidence compared to
backup remain unchanged. GitHub's transient push500 recovered;4d2ff3b was
successfully pushed and clean ff-only pulled. Subsequent documentation-only
sync does not repeat the native diagnostic or claim new valid performance.
Await user direction before contacting support; research/order gates remain.

### Authorized support inquiry (October8)

The user explicitly approved one reviewed inquiry to Norgate. Its official
contact page was retained and parsed without executing downloadedJavaScript;
recipient support@norgatedata.com was verified. One server-side SSL SMTP email
was accepted2026-10-07T17:28:11.161823+00:00 (October8 01:28:11China), clean
3951e95. Acceptance is not delivery/answer confirmation. The exact approved
external body, code and summary were sent without attachments, licensed daily
records, private credentials, internal paths or ownerCC. Local .eml/receipt
remain ignored and never imported to a previewable data catalog.

`scripts.send_norgate_membership_inquiry` defaults topreview; --send is manual
only, requires encrypted SMTP and a new exclusive attempt folder, and never
retries ambiguous SMTP outcomes. This one user approval is not authority for
scheduled sends, extra disclosures, retries or changes to scientific rules.
No IMAP integration is configured; ask the user to share relevant reply text.
Preserve provider responses as immutable evidence before evaluating an explicit
non-quote membership guarantee. A mere support acknowledgement is insufficient.
Membership/WBA gates and no-order/freeze/schedule limits remain unchanged.
Standalone support-status report adds no ResearchRun or performance output.

Server306 regression tests passed86.66s; authenticated production support
report/progress/contact metadata checks passed and restricted previews stayed
empty. Earlier financial reports, performance identity and notices are
unchanged. Synchronize this verified status through GitHub and a clean
quantitative-node ff-only pull, without repeating the real send.

Release65f6abe pushed and clean ff-only pulled on the quantitative node;
14 targeted sender/alert/notice tests passed1.92s and the worktree stayedclean.
No real email was sent from Windows. Documentation-only final sync does not
re-run acquisition, monitoring, backtests or order submission.

## October8 user-forwarded provider reply and effective membership v1

The user supplied Richard Dale's support reply datedOctober8 10:00GMT+11
(October7 23:00UTC / October8 07:00China). It explicitly states that
ALLMARKETDAYS evaluates historical constituent status even without trading,
and provides effective dates, not announcement dates. Canonical reply text is
saved in docs/research/norgate-membership-provider-reply-20261008.txt with
LF-text SHA a25ba40513d74d5877f28e3ba3ad258d7048cbf12eedfd316c34405f8cbb0926.
This is user-forwarded text, not recovered/authenticated MIME or email headers.

config/norgate_effective_membership_v1.json pins this provider guarantee,
canonical indexS&P500, ALLMARKETDAYS and package1.0.77. The collector's explicit
--effective-membership option binds registered reply evidence to new daily
views and a separate manifest; default NONE and all earlier captures/notices
remain unchanged. Every code from the full current-and-past watchlist stays
included with verified quote-life boundaries; returned0/1 values are not
client-imputed. Missing responses still fail the required coverage gate.
Synthetic tests include a non-trading effective removal (1→0), remaining API
gaps, altered reply/contract, CRLF checkout and an unreviewed package revision.

The guarantee does not permit missing executable OHLC to be padded, does not
prove first-seen/publication time, and does not provide acquired Major Exchange
Listing/OTC filters or complete WBA proceeds. Old impaired US returns are not
restored merely by this reply. Fresh licensed-node capture and validation are
the next evidence step, not a portfolio run, order or new observer task.

Real effective capture completed on clean13d1316: all1305 codes,262 verified
outside quote lifetimes,0 failures/history member gaps,503 positive members at
September29. Manifest version9dfdbc3bab952ac8e8f50b620528e6ee9870efc8d0a7f165d60bf21c5e281da8,
SHA65068d488181592b1208c123c556471a534022fe1f27ca38ba0f9bcdc740a095.
Native/effective comparison initially refused an alias mismatch: generic
inventory had re-registered identical membership-native.json bytes with other
metadata. Native source and retained raw/clean hashes were unchanged. Fix
reads by explicitly pinned manifest versions, not latest path aliases; changed
source/snapshots still reject. Never edit aliases, waive gates or repeat native
acquisition to repair this reader. Final reconciliation/publication follows.

Reconciliation on clean9629299 completed: full1305-code universe/asset IDs
match, all old observed dates remain with0 value differences, and the original
10/30/128 required gaps all have provider-returned0 (168 supplied,0 remaining).
Member-only required scope is now usable under the new contract; no source or
alias was rewritten. Comparison summarySHA
94eda84bb8c266ce7c238fcbf3b093d0d26d4d4f1d24b60035e4d70656675531;
effective summarySHA17c41e0499e8f6e08455f74ae809d918723c2a8c16b3a8b7e236399c20509893.
Both nodes match; only those two price-free summaries were copied toserver.
3396 recent restricted version manifests published with no row previews.
Full strategy admission remainsfalse, missing prices/WBA accounting unchanged;
the next step is fixed-period combined-input validation, not OOS selection,
automatic performance restoration or trading. Standalone reply/readiness
notice preserves earlier four notices and all impaired historical outputs.

Final publication b4ffc63 pushed and clean ff-only pulledWindows; server329
tests88.86s and Windows329 tests191.60s passed (111 dependency warnings each).
Authenticated production report/progress and effective/reply metadata passed,
restricted previews empty;17 prior non-catalog runs and21 non-spec reports
unchanged versus backup. New report is standalone, no new performance run.
Documentation-only closure does not repeat collection/comparison or send orders.

## Offline combined-input correction (October8)

`python -m scripts.prepare_granville_us_inventory --membership-dir <effective>
--inventory-dir <native-OHLC> --inventory-version <pinned-manifest-version>
--output-dir <new-directory>` reuses retained full-list native NONE/TOTALRETURN
prices without importing Norgate or requesting new data. It verifies frozen
inventory bytes, the entire native/effective list and asset/quote-life identity,
each price contract/response lineage and pinned raw/clean snapshots. It slices
only outside the original v1 source dates; no gaps, survivor substitution or
fallback downloads. Required securities with errors remain in the manifest.
The derived manifest pins every calendar/member/price input, retains original
versions and declares backtest_admitted=false pending the separate panel and
held-terminal-proceeds gates. Old captures/aliases/results stay unchanged.

The fixed runner honors dataset input pins (missing/invalid pin must reject),
supports an explicit US --benchmark-version, and records inventory/member/code
provenance. Do not change fixed v1 parameters, select from OOS, extend windows,
rerun CN or promote old v2/v3 results. A new US correction is separate evidence,
not a retroactive replacement of any earlier report. All12 candidates and real
blocks must be reported. License-limited prices and full ledgers stay Windows.

`scripts.export_granville_portfolio_summary` replaces root/case per-entry
sizing_audit rows with aggregate counts/statuses and content hashes, binding
the original immutable result SHA and exporter provenance. Export on Windows
before transfer; full entry audits and daily/trade CSVs remain on that node.
`run_granville_portfolio --corrected-us-summary <aggregate-export>` publishes
an explicit US_effective_membership_correction_v1 with exactly12 original v1
cases, exact effective contract/config and unchanged principal. The ingester
rejects unmarked single-market inputs, stale CN merges, altered parameters,
omitted candidates or detailed sizing rows. New US research is independent;
CN and impaired prior v1/v2/v3 remain historical, not revalidated. The dashboard
labels US-only correction and links historical reports instead of copying CN.

Real input preparation and fixed run used clean eac144d.538 required members,
365088 sliced rows,688 source sessions,0 preparation failures; input manifest
SHAd7b4ce580a309b66c5e5869fdde28a35e933c407a89b951477dd7bce46f1d681.
Panel passed with SW82 pre-eligibility warmup NaN sessions, no fill or waiver.
12 terminal securities remain subject to held-proceeds guards. The original
12-case US run produced10 completed and2 WBA-blocked cases;8 completed cases
are negative. Fixed principal trend_pullback/time_7/base:29.21% cumulative,
15.96% annualized,-17.89% drawdown,Sharpe0.70,33.40 annualized turnover,
79.19% average exposure. Stress annualized5.63%.100%SPY17.48%/-18.76%,
80%initial-SPY14.14%/-15.12%; no convincing cost/risk-adjusted advantage.
436 evaluation sessions,0 complete504+252 windows; retrospective holdout is
not OOS. Do not promote, optimize from these outcomes, or rerun CN/v2/v3.

Publication releasefb9d79e pushed/clean ff-only pulledWindows. Aggregate export
821753bytes,SHAa5514b1744353840adff7af99db1cec1cdc823cc2322da72287e6826c5e4e381
matches bothnodes; original full summary9d6ee637... remainsWindows. Temporary
server detailed-summary copy removed after source/export hash verification;
no licensed prices or daily/trade CSVs transferred.540 restricted price-free
versions published. Independent run/report:
granville-stocks-us-effective-20261008-v1-correction;
publicationSHA2cd2e4a2d91baff746e7338cb3f30a0167b47457de3e3dd9e2109f85c17a68d5,
reportSHAe276218f606546fc72bf5e2cc95ec0e6f87430914229c1d107e07d9c872e2a04.
Repeat ingestion0;2123 linked input versions. Production HTTPS auth401,
fixed principal/all cases,report exactness,US-only labels,6 restricted empty
raw/clean previews and served frontend asset bytes passed. All18 pre-existing
non-catalog runs and23 non-specification reports match the backup;29 total
runs,34 reports,30780 versions. AHLfrozen,tailpaused,livefalse/killtrue remain.
Final347 tests passed server102.77s/Windows203.67s (159 dependency warnings).
Documentation-only closing sync does not rerun data, strategy or orders.

## Existing-ledger cost/exit audit and long-history plan (October9)

New offline entry point `python -m scripts.audit_granville_us_research` takes
`--ledger-dir`, `--data-dir`, `--membership-dir`, `--inventory-dir`,
`--inventory-version` and a new `--output-dir`. It reads only pinned retained
inputs; it does not call the strategy engine, Norgate, downloads or brokers.
The original corrected US market-summary hash is fixed, the original v1
configuration and XNYS calendar are checked, and each case's daily/trade hashes,
summary metrics, cash, fees, units, holding sessions and marked NAV reconcile.
Money tolerance is USD0.01 absolute, never relative. Failure removes diagnostic
statistics for that case, not the original case/status. Source WBA blocks stay.

Buy commissions/slippage are allocated to actual sold units. Completed cycles
are counted once at their final sale date/reason, including all partial sales;
open cycles retain remaining units/costs and separate realized/unrealized PnL.
Full/2025/2026-through-September29 account summaries retain continuous NAV.
Cash-date period fees and final-exit cycle fees have distinct labels. The
existing ledger/cost-path helpers supply the actual-fill cash identity; stress
has its own real fills, position paths and terminal marks. No zero-cost CAGR
or new exit-rule selection is produced.

The same command checks all1305 native/effective historical identities,
quote-life metadata, unpadded NONE/TOTALRETURN response dates and raw/clean
snapshots at their original pinned versions. Missing member/quote dates remain
missing. Within quote life, quote gaps are partitioned into effective-member,
252-session pre-membership warmup and other dates; outside-life boundaries are
separate evidence, never executable fills. The initial252 XNYS days are fixed
warmup, then504 history/252 test/252 step windows are listed with coverage only;
short final tests are tails. No returns or strategy holdings are computed.
Member quote/identity failures block research input; listing/sector/terminal
settlement evidence remains an independent execution limitation. No window is
claimed to have held terminal names or passed execution validation.

Only `publication.json` aggregate counts/security metadata/versions/hashes may
move to the server under `artifacts/research/granville-us-audits/<id>/`.
`position_cycles-restricted.json` and all existing prices/daily/trade ledgers
remain on the quantitative computer. The importer creates one immutable
ResearchReport linked to the original correction run, no ResearchRun/Metric,
checks original source identity/status/metrics/hashes, and is idempotent.
Strategy detail links this separate report with “Diagnostic only. No new backtest.”. Database
backup precedes import. Server tests/build → GitHub → clean quant ff-only pull
is required. No CN rerun, parameter/order/email/schedule or live-gate changes.

### October9 implementation verified; native runtime blocks research execution

Implementation b3532ab was pushed and clean ff-only pulled by the quantitative
node. Server final regression369 tests110.65s/159 warnings and frontend build
3.30s passed. Report import also appends one idempotent diagnostic progress
entry, preserving the original performance run/metrics. Production HTTPS auth,
12 original cases/2 blocks, old correction report hash and6 empty licensed raw/
clean previews passed. Livefalse/killtrue/Research-only remain.

PowerShell preflight on Windows independently verified all28 CSV artifact
hashes in the original corrected market summary (20 case ledgers plus8
benchmark artifacts), as well as summary9d6ee637..., combined inputd7b4ce58...
and native price inventory8333f1e.... No price or ledger rows were transferred.
The new Python audit has NOT run: both direct dedicated Python and Conda launch
return -1058471934 (0xC0E90002) before any Python code executes. Windows Code
Integrity events3033/3077 explicitly report Smart App Control blocking the
unsigned deepstock/python312.dll. python.exe and DLL are NotSigned; the signed
base Anaconda interpreter starts, but is a different version/environment and
has not been used to run research or tests. The native checkout remains clean.

A read-only search for a signed same-version official runtime returned
CondaToSNonInteractiveError for the defaults channels. No channel terms were
accepted, no runtime/package was replaced, and no Windows security policy was
changed. The user has been asked to restore an approved dedicated environment
or confirm the official-channel terms before preparing a safe repair. There
is no approval response yet. Native focused/full regression, actual ledger/
history diagnosis, aggregate transfer, pre-publication database backup/import
and new-report production validation remain pending. Do not publish invented
results or label the original current12 statuses as new audit outcomes.

After the dedicated runtime is approved and available, clean-pull the latest
commit and run its tests. Then run the offline audit with ledger/data folders
`artifacts/research/granville-stocks/run-us-effective-20261008-v1` and
`artifacts/research/granville-stocks/inputs-us-effective-20261008-v1`, member
folder `artifacts/research/norgate/membership-effective-20261008-v1`, inventory
folder `artifacts/research/norgate/stock-ohlc-native-20261008-v1`, inventory pin
`34b0e6f4a55dfb8eded0dffd3bcf3784b67066a35f0a1c4a9981e3d70d719f5f` and a
new `artifacts/research/granville-us-audits/<id>` output folder. Transfer only
its aggregate publication after hash checks; preserve all cycles/prices/
ledgers locally. Back up before report import and verify unchanged old
performance, idempotence/auth/empty restricted previews. Native research,
backtests, downloads, notifications, orders and schedules have not been run.

### October12 runtime recovery and diagnostic resumption

User reports Smart App Control turned off locally. The initial20008 connection
was absent; the later retry reached clean quantitative checkouta434f67 and
Python3.12.14 launched successfully (exit0). No runtime/Conda channel changes
or terms acceptance performed. Native dependency/regression checks precede the
retained-input audit. Audit report ID/as-of now reflects actual generation UTC
date, while all scientific input/evaluation dates and the fixed principal stay.
October9 failure records remain immutable historical facts; no October9 audit
completion is claimed. Continue aggregate-only report publication and original
WBA/long-history evidence gates after actual data reconciliation.

### October12 actual audit and aggregate publication completed

Native pip check passed; full regression369 tests327.52s/159 warnings passed
on a434f67. Date-metadata change3383b33 passed focused34 tests server7.05s /
quant12.81s, then clean ff-only pulled before actual execution. Prior full
server369-test/frontend build validation remains applicable; no UI change in
this recovery. Dedicated Python3.12.14 is restored without environment,
channel, terms or security-policy changes by the agent.

Retained-input audit completed from clean3383b33 in
`artifacts/research/granville-us-audits/20261012-v1/` on the quantitative node.
All10 completed original ledgers reconcile withinUSD0.01,0 diagnostic failures;
the2 originalWBA blocked cases remain source_blocked. Principal base has365
closed cycles,5 unclosed positions; time/signal/stop exits231/98/36. Its
commission/slippage areUSD3001.12/3001.11. Time exits account forUSD3811.00
of closed-cycle fees; signal exitsUSD1546.18, stopsUSD595.81; unclosed entry
feesUSD49.24 remain separate.3 gross-positive time-exit cycles become
nonpositive after fees. These are realized-cycle attributions, not a new
exit-rule test or a replacement for account return.

Principal actual stress-minus-base cumulative net return is-19.2686 percentage
points: extra direct costs8.1910pp plus path gross-PnL decline11.0776pp.
Actual paths differ (365/366 closed cycles); no zero-cost CAGR is inferred.
2025 base account return-3.8841%;2026 throughSeptember29+34.4313%; full
+29.2099% remains the original result, not newly generated performance.

All1305 historical securities checked over5469 XNYS sessions;262 quote
lifetimes wholly outside scope. Identity/snapshot verification failures0 and
unknown membership dates0, but14 effective-member quote gaps remain across
BIIB4,FRCB2,REGN1,SBNY2,SIVBQ-2024113,SOV-2009011,VRTX1. Pre-member warmup
gaps156 and other within-life quote gaps12525 remain unchanged. Research
input statusblocked; no interpolation, lifetime extension or security removal.
Plan has18 full504/252/252 windows plus177-session tail, after initial252
warmup.10 full windows have member quote gaps; other windows are coverage
checked with execution evidence pending, never validated strategy windows.
330 historical effective-member terminal securities lack separate full
proceeds evidence; actual holdings were not evaluated. Historical listing,
sector, actual shares/action/tax/settlement and announcement-time evidence
remain independent limitations; current2WBA blocks are unchanged.

Only aggregatepublication.json (1785420bytes,
SHA3234b05f39f742f1d4ac00445253a1722678df7b0ca8f2afff9ffc0e045aa69f)
transferred and matched both nodes. Prices, daily/trade ledgers and restricted
cycles remain Windows. Backup
`artifacts/app/backups/granville-us-ledger-history-20261012-v1/deepstock-20261012-135725.sqlite3`
passed integrity check before report import. Immutable report
`granville-us-ledger-history-20261012-v1` links the original US correction;
contentSHAc4926193e58f5ddeb65cd175b4b96c75046dd229cfb2736079497cd62a6be829.
First import1 report/1 diagnostic progress; repeat0. No new performance run or
metric. All33 old runs,230 metric values (historical rows also byte-for-byte),
38 old reports,8503 input relations and32168 existing data versions preserved.
Existing5-minute catalog ingestion refreshes catalog row IDs/timestamps; content
and values compared separately, schedules unchanged. A concurrent auction
capture adds an unrelated data version; no audit market data was transferred.
Production HTTPS report/strategy links, exact old reportSHA, login/logout401,
6 empty restricted raw/clean previews and served frontend bytes passed.
Research-only,livefalse/killtrue remain. No backtest, download, CN work,
parameter, broker, order, email or schedule change was performed.

## October13 research pause after short-period diagnosis

Latest user direction: advance beyond long-history validation or pause. The
selected action is to pause new Granville research, rather than repeatedly
query the same missing quote/terminal evidence. Registry and catalog persist
`paused_research_review`; execution remains `research_only_no_orders`.
This supersedes previous next-step instructions while paused, for both markets.

The existing corrected US publication SHA
`2cd2e4a2d91baff746e7338cb3f30a0167b47457de3e3dd9e2109f85c17a68d5`
and reconciled audit SHA
`3234b05f39f742f1d4ac00445253a1722678df7b0ca8f2afff9ffc0e045aa69f`
were checked locally. All10 completed cases retain valid short-period ledgers,
the2 WBA source blocks remain. No new backtest or new performance was generated.
Principal CAGR15.96% falls to5.63% at stress costs; turnover33.40 and Sharpe0.70
do not establish robust superiority. The19.2686pp stress-minus-base cumulative
return loss includes8.1910pp extra direct cost and11.0776pp actual position-path
gross-PnL decline. It is not a19.27pp annualized loss or a pure fee deduction.

Principal repeated same-signal successful entries are0 in both cost cases;
repeating entry-episode optimization lacks a new premise. Base time exits231
have positive realized net PnLUSD155946.12; signal exits98/stop exits36 have
negative realized PnLUSD63258.37/USD64961.59. These outcome groups cannot prove
that disabling exits or changing the7-day rule improves performance. Open
positions, continuous NAV and all cases remain separate/preserved. The2025
loss and2026 gain do not constitute independent out-of-sample evidence.

No new parameter search, Granville-specific collection/preparation, long-history
gap checking or WBA source re-query while paused. Main portfolio, preparation,
readiness/source/ledger audit entrances now check the existing research pause
before input reads, provider imports or output creation; v2/v3 already respect
it. Shared Norgate/market collectors, ADX, auction and mail are not paused.
Historical publication/re-ingestion/viewing remains available; no evidence is
deleted or rewritten. No Paper/Live promotion.

Resume only on explicit user direction, with new verifiable research grounds
and a separately fixed single-change hypothesis/input/case set/stop criterion.
Long history need not be the next research target, but incomplete windows cannot
be presented as validated performance. New data alone does not clear the pause.

## October13 explicit US prospective resumption

Owner then asks whether Granville can enter Paper and says continue. Resume
only `us_prospective_shadow_v1`, with fixed original trend_pullback/time_7 and
separate base/stress/SPY100/SPY80 analytical accounts. The historical default
pause above still applies to long-history validation, WBA re-queries,
optimization, and new CN work. No retrospective fills or new historical
performance result. Prior record/configuration remains immutable.

First stage is Windows daily08:10China shadow observation. Decisions must be
saved before the next XNYS open; missed plans retain marked holdings without
invented trades.60 effective settlements permit manual process/cost review.
Second-stage IBKR Paper needs real-share/cash/dividend/action/tax accounting,
account isolation, execution reconciliation and separately reviewed risk/order
authority. This implementation does not enable broker orders. See
granville-prospective.md for acquisition, recovery and deployment evidence.

## December 5 London Mac research handoff

The owner authorized a review of optimization directions using existing
Granville Multi-Stock Portfolio evidence. A checksum-verified snapshot is
available on London Mac at
`artifacts/london-mac-handoff/granville-20261205-v1/`. It includes the
corrected US aggregate baseline, ledger/history audit, original US/CN
case metrics, v2/v3 aggregate evidence, coverage metadata, and the
prospective report and task-status histories. The owner sends the English
prompt in `CLAUDE_RESEARCH_PROMPT.md` to Claude. The study should rank
controlled hypotheses and identify feasible validation designs, using the
corrected US baseline and independent CN evidence.

The Windows retained research directories were verified present. Licensed
prices, detailed ledgers and native strategy state stay on Windows. New
research code and pinned experiment plans can be reviewed through Git;
Codex coordinates authorized Windows execution and returns permitted
aggregate evidence. The existing historical execution pause remains in
effect while this research-direction review is conducted.

## December 5 owner-authorized US falsification research

After reviewing the London Mac recommendation, the owner authorized the
three proposed experiments as a bounded US-only research sequence. Norgate
connectivity was independently verified at 22:09 Beijing time, with a
December 4 SPY daily bar matching the latest completed XNYS session.

Begin with the fixed Granville signal and the corrected short-history
baseline, comparing the original momentum ranking against 300 seeded
random ranking runs. Specify the primary cost-adjusted statistic, exact
randomization and top-5-percent rejection gate before any new result.
Honor the proposed stopping rule. The next experiment, if warranted,
evaluates 2009-2014, 2018 and 2019 using independently verified historical
membership, prices and terminal accounting. The final experiment is a
controlled substitution of a plain trend filter for the Granville trigger,
conditional on the preceding evidence gate. Missing inputs or invalid
coverage stay explicit; no retrospective order or fabricated settlement.

London Mac develops on a separate branch from the latest main. Register
only the reviewed, narrowly scoped falsification research authorization
in the implementation; the default historical pause, prospective account,
CN work and execution authorization remain independent. Codex reviews
and coordinates native research runs with licensed inputs on Windows and
returns permitted aggregate results. Report all cases, costs, evidence
versions and stopping decisions. If the experiments fail their gates,
recommend retirement rather than indefinite parameter search.

### Registered falsification v1 (London Mac branch, before any result)

`config/granville_falsification_v1.json` (experiment
`granville-us-falsification-v1-20261205`, scope `us_falsification_v1`) locks
every statistic, seed, window, offset and gate before any run;
`granville_falsification.validate_config` rejects any drift. The registry
authorizes only this scope; the default pause, prospective account, CN and
execution gates are unchanged. Primary statistic: full-period annualized net
NAV return per cost case; excess = that minus buy_hold_80 on identical sessions.

H1: same corrected 2025-2026 inputs/rules/costs; only the ranking key becomes
PCG64 `SeedSequence([20261205, seed, panel session index])` uniforms, ticker
tie-break, seeds 0-299. Both baselines must first reproduce the immutable
ledgers. p = (1 + null >= principal)/(N + 1); a blocked seed counts against
the principal (pessimistic bound). Pass: base p <= 0.05, stress p <= 0.10,
blocked <= 10% (else inconclusive). Fail ends ranking/selection research.

H2: all 18 audit windows are listed; only the eight
`coverage_checked_execution_evidence_pending` windows run (test years 2009-2014,
2018, 2019), each a flat USD100000 account with the audit history as warm-up.
The pinned audit publication attests coverage before the earlier first signal
close is accepted. Unheld gaps on non-eligible sessions stay NaN and are listed
(`outside_eligibility_unheld_nan`); eligible-session gaps, held gaps and held
terminals without verified proceeds still block. Offsets 0/5/10/15/20 are
reported; offset 0 decides. Pass needs at least 6 completed windows (else
inconclusive), mean base excess > 3pp, mean stress excess > 0, at least five
positive base windows and no window above 50% of summed positive excess.

H3 runs only if H1 or H2 passed: entry `ready & trend_environment` replaces
`trend_pullback`; everything else unchanged. 20 paired start offsets on
2025-2026 (plus offset 0 on completed H2 windows). Pass: base mean paired
difference > 0 with at least 15/20 positive, stress mean > 0, and positive
window means when present. A winning ablation is a different strategy, never
a promotion. Overall: H2 pass continues research only; H2 fail retires; H2
inconclusive retires unless H1 passed (then hold paused).

Windows commands (clean checkout of the reviewed branch; outputs under a new
`artifacts/research/granville-falsification/<id>/`):
`python -m scripts.run_granville_falsification h1 --data-dir
artifacts/research/granville-stocks/inputs-us-effective-20261008-v1
--baseline-dir artifacts/research/granville-stocks/run-us-effective-20261008-v1
--output-dir <h1> --workers <n>`; `... h2 --audit-publication
artifacts/research/granville-us-audits/20261012-v1/publication.json
--membership-dir artifacts/research/norgate/membership-effective-20261008-v1
--inventory-dir artifacts/research/norgate/stock-ohlc-native-20261008-v1
--benchmark <SPY file pinned e6ac9d40...> --output-dir <h2>`; `... h3 --h1-result
<h1>/result.json --h2-result <h2>/result.json --h2-output <h2> --data-dir <as h1>
--benchmark <SPY> --output-dir <h3>`; `... decide --h1-result ... --h2-result ...
[--h3-result ...] --output-dir <decision>`. Only each `result.json`,
`decision.json` and `report.md` may leave Windows; prepared inputs and ledgers
stay. Preflight: the pinned SPY version must cover 2007-01-04 to 2020-01-08,
otherwise H2 windows report input_blocked rather than results.

## December 5 registered falsification decision and US retirement

The checksum-verified Windows run used reviewed commit `1c98451`, with the
Mac registration from `f7d2b38` unchanged. Both corrected original ledgers
replicated before H1. The pinned SPY input covers 1993-01-29 to 2026-09-29 and
all 3,276 required sessions in 2007-2020. The original dataset, baseline
summary and coverage audit matched their preregistered hashes.

H1 executed all 600 seed/cost paths. Each cost completed 186 of 300 seeds;
114 per cost (38%) lacked verified held terminal proceeds. The pessimistic
Monte Carlo p-values were 0.441860 base and 0.504983 stress, with optimistic
bounds 0.063123 and 0.126246. The registered 10% blocked-path cap therefore
gives inconclusive. Even the optimistic bounds exceed the preregistered
0.05 and 0.10 limits.

H2 prepared all eight specified historical windows with no constituent-file
preparation failures. The annualized excess versus same-cost 80% SPY at
primary offset zero was:

| Window | Base excess | Stress excess | Outcome |
| --- | ---: | ---: | --- |
| 2009 | -9.09 pp | -13.47 pp | Completed |
| 2010 | — | — | Held PTV terminal proceeds unavailable |
| 2011 | -23.78 pp | -27.31 pp | Completed |
| 2012 | -3.69 pp | -8.90 pp | Completed |
| 2013 | -10.05 pp | -15.21 pp | Completed |
| 2014 | +4.99 pp | -0.17 pp | Completed |
| 2018 | — | — | Held ANDV terminal proceeds unavailable |
| 2019 | — | — | Held TSS terminal proceeds unavailable |

Five of eight completed rather than the required six, so H2 is
inconclusive under the frozen gate. The descriptive mean among completed
windows is -8.32 pp base and -13.01 pp stress, with one positive base window
and no positive stress windows. All 80 offset/cost paths are recorded
(50 complete, 30 blocked). H3 is `not_run_gate_closed` because neither
preceding gate passed. The frozen joint decision is `retire`, independently
recalculated from the returned result files. This is a research admission
decision under the specified incomplete evidence, not a claim that the
three blocked windows had negative returns.

Retire the US Granville research line, including its prospective
observation task. Remove both temporary US research authorizations from
the registry and catalogue while retaining historical reports, shadow
state and the default CN research pause. The shared observation installer
excludes the retired task from default recovery and refuses an explicit
Granville installation while its scope is paused. No further research,
data repair specific to Granville, paper/live execution or account reset.

Aggregate results are archived on the server under
`artifacts/research/granville-falsification/20261205-reviewed-f7d2b38/` and
on London Mac under
`artifacts/london-mac-handoff/granville-falsification-20261205-results/`.
All five files were transferred and checksum-verified; native licensed
inputs and per-trade ledgers remain Windows-local. Decision SHA-256:
`485e725afdf523eb73a4aba8cc967f255649bd1dc5a2baea35baf6dee88f47e0`.
