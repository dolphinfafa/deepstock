# Project Index

> Mandatory: read this document before performing any task in Deepstock.

## 0. Identity

- **Role**: Chief engineer and senior data scientist.
- **Voice**: Professional, concise, and result-oriented.
- **Authority**: The user is the chief architect. Execute requested decisions
  directly within the project scope.

## Current research handoff

January 1, 2027 in China. Start with the [C1 decision](../../docs/research/c1-decision-20270101.md),
[methods review](../../milestone/2027-01-01.md) and [current limits](../../todo.md).
The [December count cycle](../../docs/research/c1-h7-results-20261228.md)
ended before returns. The owner directs the project.
Codex handles research and development on the Mac. The server
runs the development archive jobs and dashboard. The quantitative
computer collects the authorized public data and retains licensed
inputs locally. Use Conda deepstock on each host.
C1 remains the only candidate for discussion. Both portfolios met the
conditional cost limits after assuming all 194 direct exceptions cleared.
The original inputs still fail. No repair or audit was completed. Await
Jay's decision on document work, capped at two days including the audit.
Keep the CEO discussion deferred and all paused work inactive.
H7 stays closed. Its reported 845-event estimate is conditional.
Keep observation and collection active. The [C1 workflow](portfolio-research-kit.md#current-c1-handoff)
and [SEC workflow](us-sec-event-history.md#current-sec-handoff)
point to the latest reproducible evidence. Preserve the other
strategies' observation schedules. No purchases or new services.
The [sector ETF development result](../../docs/research/us-sector-results-20261228.md)
is final for this version. One restricted panel passed review. The
top-three rule failed the comparison and is shelved. No parameter
search or holdout. See the [discussion brief](../../docs/research/us-sector-review-20261228.md).
The [December 29 observations](../../milestone/2026-12-29.md#new-observations-after-the-holiday)
advanced to the December 28 US close. Both metadata publishers completed
during overlapping runs. Neither strategy is ready for promotion.
The [scheduled SEC index](../../milestone/2026-12-29.md#december-28-us-collection)
matched all 187 distinct filings to earlier feed sightings. Preserve
the two failed polls and all prior research stops.

## 1. Operating Rules

### Strategy Independence

December 14, 2026 supersedes earlier directions. Standalone Stock Turtle and CSI 300 Opening Auction (including state strength and E1) are retired. Keep historical evidence, settlement and shared ARC/ADX routes.

Deepstock is a multi-strategy research library, not an ARC-centered project.
ARC is one peer strategy. New papers, factors and strategy notes default to
independent candidates with their own data, configuration, evidence and gates.
Do not propose or implement ARC routing by default. Combining strategies needs
an explicit user decision and separate portfolio evidence. Respect explicit
research freezes, including AHL.

### Market Organisation

Every strategy declares `US`, `CN`, or `Both` consistently in the catalog and
registry. Implementations live in `src/deepstock/strategies/{us,cn,both}/`;
shared governance, data and execution remain outside these market packages.
Do not mark a strategy `Both` merely because its indicators are portable.
See `strategy-structure.md` before adding or reorganising a strategy. ETF
afternoon momentum is A-share-only under the current user decision.
The independent Granville stock portfolio is Both, with at most five stocks per
market and free-slot replacement; see `granville-stock-portfolio.md`. The user
removed the separate ETF MA-swing strategy on October 6; keep its immutable
historical evidence and shared helpers, not its registration or page. Never
pool USD/CNY returns. Entry-episode v2 is a single-change diagnostic, not winner
promotion or authority for orders.
US risk-shrink v3 changes sizing only, keeps Both/CN historical evidence and
fixed original headlines; see granville-stock-portfolio.md. easy-tdx is an
independent CN data-source audit, not a strategy input; read
easy-tdx-data-audit.md for its pinned SDK/build/request/license boundaries.
October7 follow-up invalidates full-period US Granville performance conclusions:
member intervals stopAugust21 while prices continueSeptember29. Preserve old
ledgers with version-matched quality notices, not as valid comparison evidence.
New collection/entrances reject missing membership coverage; never extend old
intervals or relabel unknown eligibility as false. See the portfolio workflow.
Fresh native acquisition covers the1305-code current/past list but individual
required-date gaps still block, even when aggregate positive coverage passes.
Full OHLC inventory is evidence acquisition, never a workaround to strategy
input gates. Quote-life boundaries require source metadata, not guessed zeros.
October8 user-forwarded Norgate reply confirms non-trading-date effective
membership semantics. A separate versioned ALLMARKETDAYS member-only capture
passed coverage and native-overlap reconciliation for all1305 codes and the168
required-date gaps; native/old diagnostic versions remain immutable and blocked.
This does not permit price padding, infer announcement dates or resolve
WBA, sector, broker-share/settlement or strategy-level execution gates.
October13 later user instruction says to advance beyond long-history validation
or pause. After reviewing the reconciled short-period diagnostics, Granville
new research is paused_research_review in registry/catalog: no new backtests,
optimization, Granville-specific collection/preparation or repeated history/
WBA diagnosis. Existing reports stay readable. Data arrival cannot auto-resume;
require new verifiable research grounds and explicit user resumption. ADX,
auction and shared data services remain independent and active. See the latest
section of granville-stock-portfolio.md; older next-step notes are historical.
Later October13 owner asks to enter Paper and says continue: explicitly resume
only `us_prospective_shadow_v1`. Keep the default historical/new-parameter/CN
research pause. Daily08:10China fixed trend_pullback/time_7 plans and next-open
analytical fills run on the quantitative node; no IBKR orders.60 effective
planned-and-settled sessions allow manual process/cost review only. Real-share,
cash-dividend/action/tax and broker reconciliation remain Paper prerequisites.
Read granville-prospective.md; do not backdate the first decision or reopen
long-history/WBA queries merely to start this empty forward account.
December5 owner authorizes the London Mac US Granville falsification
research sequence (300 random ranking controls, specified untested years,
conditional plain trend filter comparison). See the latest
granville-stock-portfolio.md section for the bounded scope and stopping
rules. The completed December5 tests produced the frozen retire decision.
US Granville research and prospective observation are retired, both scoped
authorizations are removed, and CN research remains paused. Existing
reports and native ledgers remain available. See the latest portfolio
workflow section.
Registered criteria: config/granville_falsification_v1.json (scope
us_falsification_v1); runner scripts.run_granville_falsification h1|h2|h3|decide.
December4 owner instruction starts the independent US SEC 8-K event shadow
pilot `us_sec_event_shadow_v1`. Milestone1 logs SEC 8-K events and Nasdaq
Trader halts and resumptions for10 consecutive complete sessions. December5
owner authorized merging the reviewed London Mac branch to `main`, placing
the SEC contact in the Windows-local `.env`, and offline release verification.
After offline and live-source smoke verification, the owner authorized the
three scheduled collectors and persistent live gates on the quantitative
computer. Read us-sec-event-shadow.md.
December8 owner approves the separate historical study
`us_sec_event_history_v1` (EDGAR archive with conservative lag, PIT S&P500,
AI budget USD100, French factors and Loughran-McDonald allowed). Evidence only;
the pilot and its replay rule are unchanged. Read us-sec-event-history.md.
December14 owner approves Phase 1 of the shared monthly portfolio kit
(`deepstock.research.portfolio`, synthetic validation only; A-share long-only,
ChiNext/STAR/BSE excluded; real-market studies wait for review and data
admission). Read portfolio-research-kit.md.
December24 integration adds the C1 registration and an isolated CN input
archive. The authenticated System page distinguishes observed task completion,
data dates and research admission. Review `portfolio-research-kit.md` and
`project-overview.md` before changing those contracts. No real C1 returns
or holdout evaluation are authorized by successful capture alone.

December 25 adds offline evidence only. Follow the
[mainland input workflow](portfolio-research-kit.md),
[US public-source comparison](us-sec-event-history.md),
[defensive loss attribution](defensive-etf-observation.md) and
[ADX continuity checks](adx-prospective.md). Do not promote a snapshot,
an issuer publication date or a historical news timestamp to verified
arrival. Maintain the existing source, strategy and account boundaries.

December 26 adds the [development earnings replay](../../docs/research/cn-vintage-results-20261226.md)
and [SEC information timing](../../docs/research/us-information-timing-20261226.md).
Keep CN statement versions, names, intraday evidence and corporate
actions separate from production inputs. Use one BaoStock connection.
The Windows periodic archive is outside the dashboard data catalog.
Only aggregate source diagnostics leave that computer.

December 27 adds a [joint C1 data review](../../docs/research/cn-joint-coverage-results-20261227.md)
on 253,720 development issuer-months and a [SEC delivery audit](../../docs/research/us-index-recovery-20261227.md)
on the closed operational sample. Read the
[component checks](../../docs/research/cn-contemporary-identity-results-20261227.md)
before interpreting the 2,961 supported candidates. The original
blocked admission and failed studies remain. Use the deepstock Conda
environment on each host and preserve its separate data archive.

For the December 27 continuation read the
[dated listing evidence](../../docs/research/cn-listing-dates-results-20261227.md),
[prior periods](../../docs/research/cn-prior-balances-results-20261227.md)
and [trailing history check](../../docs/research/cn-turnover-window-results-20261227.md).
The [indicator review](../../docs/research/cn-indicator-identity-results-20261227.md)
separates data availability from arithmetic consistency. The
[SEC release comparison](../../docs/research/us-release-window-results-20261227.md)
and [filing-day limits](../../docs/research/us-filing-day-results-20261227.md)
do not document receipt at the decision. Use the
[portfolio](portfolio-research-kit.md#follow-up-on-the-original-development-data)
and [event](us-sec-event-history.md#public-distribution-and-filing-dates)
procedures on the hosts with the original evidence.

The [dated C1 register](../../docs/research/cn-dated-repairs-results-20261227.md)
lets a reviewer check one exceptional issuer-month by either valid
identifier. Keep the [terminal control](../../docs/research/cn-terminal-control-results-20261227.md)
outside all monthly records. The [SEC receipt audit](../../docs/research/us-observed-clocks-results-20261227.md)
compares the actual acquisition times on both original hosts. No
2024 development event has timely evidence in these receipts.

For changes of fiscal period use the [dated C1 workflow](portfolio-research-kit.md#dated-fiscal-advances)
and the [physical document review](../../docs/research/cn-advanced-layout-results-20261227.md).
Keep 1,080 clear new-side cases separate from earlier-period evidence.
For US filings use [primary issuer and attachment checks](us-sec-event-history.md#original-exhibits-and-results-headings)
and the [live results subgroup](../../docs/research/us-results-delivery-results-20261227.md).
A live 8-K header does not prove attachment arrival.

For the development archive use the [monthly exception register](../../docs/research/cn-monthly-exceptions-results-20261227.md)
to inspect separate cutoff and subsequent observations. The [two-sided
check](../../docs/research/cn-preceding-comparison-results-20261227.md)
retains 760 clear observations under both fiscal histories. Keep
[comparative sensitivity](../../docs/research/cn-comparative-replay-results-20261227.md)
out of all historical inputs. On Windows the [earlier SEC check](../../docs/research/us-prior-only-results-20261227.md)
does not require a current periodic filing. The 37 accounting
matches do not establish historical delivery.

The [240 missing C1 calculations](../../docs/research/cn-missing-chronology-results-20261227.md)
include 97 with documentary support and 143 with a late intervening
annual. The [other interim comparison](../../docs/research/cn-comparative-documents-plan-20261227.md)
uses 12,141 originals. Keep the earlier and later views separate.
See the [SEC exhibit diagnostics](../../docs/research/us-attachment-checks-results-20261227.md)
for independently checked EPS locations. Only a retrospective check
can use the subsequent periodic filing.

The [C1 directory follow-up](../../docs/research/cn-comparative-supplement-results-20261227.md)
separates four candidate titles, 66 periods before listing and
59 periods with no exact day. The [US dated exceptions](../../docs/research/us-spacing-exceptions-results-20261227.md)
preserve the earlier release and later revision as separate
versions. Neither changes the research admission results.

The [initial C1 positions](../../docs/research/cn-comparative-positions-results-20261227.md)
support 839 of 845 shared statement rows. Preserve the
[company-only and quarterly exceptions](../../docs/research/cn-comparative-grid-results-20261227.md).
These counts apply only to the first 1,109 reports. The
[SEC amendment calendar](../../docs/research/us-amendment-calendar-results-20261227.md)
checks eight leads including three retained non-reliance notices.
Keep filing dates, issue scope and delivery evidence separate.

The [C1 signed register](../../docs/research/cn-comparative-held-fields-20261227.md)
retains 476 paired positions across the three complete collections.
Verify each bounded segment against a full independent read before
matching the dated amounts. The [four additional SEC dates](../../docs/research/us-missing-dates-results-20261227.md)
add no timely periodic reports. The [raw notice check](../../docs/research/us-notice-calendar-results-20261227.md)
finds four exact periods and preserves all original trial decisions.

The separate [C1 issuer check](../../docs/research/cn-comparative-retained-identity-results-20261227.md)
supports 40 additional names and 37 signed pairs on the initial
collection. Keep the 11 with complete earlier document coverage
distinct. Do not change the original register. Recheck the
complete set under the [signed component controls](../../docs/research/cn-comparative-join-controls-20261227.md).
The [SEC table review](../../docs/research/us-markup-rejections-results-20261227.md)
adds five separate accounting checks. No additional event has
both a timely current form and a timed page with both years.

The [September table experiment](../../docs/research/cn-comparative-september-controls-20261227.md)
preserves the initial readings and three new direct fields on the
control collections. [Three partial SEC exhibits](../../docs/research/us-incomplete-cells-results-20261227.md)
have full printed roles under the supplementary rules. Two pass
the accounting checks. There is no new timely periodic input.

The [September exceptions](../../docs/research/cn-september-exceptions-results-20261227.md)
include a later correction of CNY 95,300 and a distinct instrument
allocation. The [additional checks](../../docs/research/cn-comparative-additional-controls-plan-20261227.md)
preserve every original decision. The [Honeywell statements](../../docs/research/us-assuming-dilution-results-20261227.md)
confirm both concepts in a separate review. The later report missed
the cutoff even before processing.

The [unrestricted directory](../../docs/research/cn-comparative-unfiltered-results-20261227.md)
replays all 121 issuer-days and all 427 uses. Keep the 228
[related attachments](../../docs/research/cn-comparative-leads-controls-20261227.md)
and four conditional paths outside the original 12,141 filings.
The [SEC event register](../../docs/research/us-joint-gaps-results-20261227.md)
gives four original clock intersections, one spacing case and
one separate repeat case. Historical delivery is unverified.

The [full physical controls](../../docs/research/cn-comparative-fields-results-20261227.md)
support 7,334 of 17,432 issuer-months, with 144 of 309
opposite-sign cases supported. The [separate public notices](../../docs/research/cn-comparative-leads-results-20261227.md)
explain 13 monthly histories. No full reports or dates may be
substituted. Keep the extended identity and missing-column
checks separate. Additional [SEC statement and time checks](../../docs/research/us-timely-results-20261227.md)
identify Allegion and CBRE as two other possible intersections.
No historical receipt was verified. Keep both research gates.

The [issuer check](../../docs/research/cn-comparative-issuer-results-20261227.md)
identifies 362 earlier links and 298 with paired covers.
Applied alone these give 8,055 and 7,973 dated histories.
The [income statement check](../../docs/research/cn-comparative-unshared-results-20261227.md)
gives 8,206 and supports 163 of the 309 opposite signs.
Preserve all [quarter objections](../../docs/research/cn-comparative-objections-results-20261227.md)
and separate alternative readings. The [SEC clock reconciliation](../../docs/research/us-timely-reconciliation-results-20261227.md)
has seven possible overlaps plus Jacobs separately. No
timely local receipt or independent consensus is established.

The [unit review](../../docs/research/cn-comparative-units-results-20261227.md)
finds 18 further dated demonstrations under a separate exact
statement check. Do not add cross-study counts or use coarse
positions as exact amounts. The [prior SEC outlooks](../../docs/research/us-prior-outlook-results-20261227.md)
supply three revenue ranges and one conditional GAAP diluted
EPS point for the next quarter. All were retrieved later.

### December 27 exception index and intermediate SEC notices

The C1 [dated evidence catalogue](../../docs/research/cn-comparative-index-results-20261227.md)
keeps separate replays and finds 8,308 months without a
complete demonstration. Keep the 135 open opposite cases and
the 240 missing earnings calculations separate. The [SEC
review](../../docs/research/us-outlook-notices-results-20261227.md)
checked all 17 intervening current filings and nine other
documents. No target-quarter numeric replacement identified.
Keep issuer statements separate from consensus and receipts
separate from historical availability. All formal blocks stand.

### December 27 historical statement receipts

The [C1 source comparison](../../docs/research/cn-comparative-captions-results-20261227.md)
reproduced all 1,566 prior intervals and all 327 uncertain
name decisions. Preserve the 8,005 open uses and 127 sign
exceptions. The [supplementary clock review](../../docs/research/cn-listing-press-plan-20261227.md)
must retain the earlier 28,903 of 28,915. Do not promote
article dates to initial exchange release times.

### December 27 evidence boundaries

See the [C1 window denominators](../../docs/research/cn-turnover-suspensions-results-20261227.md)
and the [auction comparison](../../docs/research/cn-turnover-intraday-results-20261227.md)
for evidence in the original offline sessions. Existing access
to the Tushare closing auction was verified on 46 development
keys. It is a separate endpoint from the reserved stock minutes.
Both C1 admissions remain blocked. The
[public issuer briefing review](../../docs/research/us-investor-communications-results-20261227.md)
used two retained PDFs on the quantitative computer. No new US
trial, timing calibration or early delivery claim follows.

### Calendar and alert timing checks, December 27

Read the [C1 activity reconstruction](../../docs/research/cn-activity-history-results-20261227.md)
and [six earlier closing receipts](../../docs/research/cn-turnover-earlier-results-20261227.md)
for coverage on the archive server. Retain all 299 insufficient
listings and three contradictory long histories in the later
issuer comparison. There is no change in original admission.
The quantitative computer's [halt review](../../docs/research/us-halt-comparison-results-20261227.md)
verifies the retained Nasdaq and public NYSE dates. Warnings
and later resumption updates have different clocks. Preserve all
unpaired keys and the original operational limitations.

The [C1 joint check](../../docs/research/cn-activity-components-results-20261227.md)
retains the complete 253,720-observation population, individual
cutoffs and all three activity clocks. The [documentary subset](../../docs/research/cn-documentary-cutoffs-results-20261227.md)
has 31 of 45 non-warning witnesses in the originally normal group
with quotes. All 240 fiscal gaps remain separate evidence.
Read the [SEC operational replay](../../docs/research/us-halt-warning-results-20261227.md)
for earlier versus subsequent warnings. Preserve late and missing
polls even on days passing a provisional coverage threshold.

For the [open C1 signs](../../docs/research/cn-open-signs-results-20261227.md),
the two explicitly printed adjustments have opposite column
orders. Read every field on its own date. Neither creates an
approved trailing calculation. For the [SEC poll comparison](../../docs/research/us-feed-clocks-results-20261227.md),
preserve both unequal discovery clocks, the interrupted runs
and the two late discoveries. No public request or schedule
change is needed to replay either register.

### December 28 initial reconciliation

- [C1 same-period evidence](../../docs/research/cn-other-additions-results-20261228.md)
  checks 1,326 terms across 2,027 additional calculations. Complete
  the 64 issuer spans before selecting new public files.
- [SEC filing delivery](../../docs/research/us-feed-redundancy-results-20261228.md)
  shows four earlier assignments depend on the first two broadcasts.
  Preserve the historical rule and check registrant identity.
- Keep the December 28 normal collector and portfolio observations
  separate from both closed-window reviews. Use Conda deepstock.

### December 28 retained filing evidence

- [C1 directory completion](../../docs/research/cn-other-directory-results-20261228.md)
  resolved 167 of 183 previously unmatched dated titles. Keep
  16 without a match and 11 ties. Both input admissions remain blocked.
- [SEC registrants](../../docs/research/us-feed-issuers-results-20261228.md)
  match every original index and header. All 23 changes in the
  response set are consistent with rows leaving the 100-row feed.
  Keep joint filings separate from security attribution.

### December 28 C1 amounts and SEC first events

- [Original dated readings](../../docs/research/cn-other-readings-results-20261228.md)
  show 1,570 complete same-day amount matches. In 37 of these
  a later report already available by the cutoff differs. Retain
  both archives, all warnings and the original publication clock.
- [Operating SEC links](../../docs/research/us-live-groups-results-20261228.md)
  include 1,208 first links and 35 unlinked amendments. Preserve
  184 first observations close to the start of the window as
  potentially sensitive to earlier history. No original relabeling.

### December 28 original witnesses

- [C1](../../docs/research/cn-original-witnesses-results-20261228.md)
  has 1,897 unique three-report matches and 38 later changes
  including 600844. Keep 39 months outside even the broader
  monetary comparison. A rounded amount never confirms cents.
- [SEC](../../docs/research/us-live-amendments-results-20261228.md)
  has date or accession support on seven links and two
  unresolved amendments with three in-window original dates.
  The original 1,208 first classifications include 184 sensitive
  to the pre-window anchor.

### Correction and filing checks, December 28

- [Signed C1 terms](../../docs/research/cn-revised-amounts-results-20261228.md)
  reconcile for all 2,027 cases. Keep printed precision, native
  amounts, OCR hints and the two disclosure clocks distinct.
- [SEC operating forms](../../docs/research/us-live-filing-checks-results-20261228.md)
  support three candidate originals across two unlinked amendments.
  One additional competitor concerns debt. Preserve original links.

### C1 calendar and 8-K source sample, December 28

- The [calendar](../../docs/research/cn-development-evidence-results-20261228.md)
  covers 108 cutoffs. Use the historical lookup for dated facts
  and retain all 8,411 retrospective exceptions separately.
- The [SEC source sample](../../docs/research/us-departure-source-scope-20261228.md)
  includes 117 filings in 2024 with two CIK-days already covered.
  Do not repeat requests on replay. No new trial or subscription.

### Original primary readings and filing source checks

- The [679 C1 months](../../docs/research/cn-original-issues-results-20261228.md)
  retain all earlier evidence. Keep 518 numerical agreements
  separate from the 28 cases passing all listed sole-title checks.
- The [SEC comparison](../../docs/research/us-departure-source-results-20261228.md)
  retains 117 filings. Preserve the original failed H2 decision
  and do not repeat any provider requests.

### C1 publication conflicts and 5.02 headings

- Keep the [606 complete numerical comparisons](../../docs/research/cn-primary-pages-results-20261228.md)
  separate from the [96 later-period agreements](../../docs/research/cn-advanced-remainder-results-20261228.md).
  Neither justifies a change in admission.
- Treat the [nine extra normalized matches](../../docs/research/us-departure-coverage-results-20261228.md)
  as evidence about formatting on the existing 2024 sample.

### Primary C1 fields and issuer identity

- [All remaining 810 additions](../../docs/research/cn-primary-evidence-results-20261228.md)
  have been reconciled. Numerical alignment on 737 includes
  weaker observations and a primary source dispute. Keep the
  73 residuals, 240 original provider gaps and execution cautions
  distinct. The 100 primary cases passing the listed sole-title
  checks do not alter either admission decision.

### Dated C1 corrections and physical rows

- The [002132 notice](../../docs/research/cn-002132-versions-results-20261228.md)
  independently reconciles 12 monthly uses. Keep the earlier
  amount until after March 23, 2015.
- The [paired scan checks](../../docs/research/cn-scan-headings-results-20261228.md)
  identify three non-target rows and corroborate 15 uses
  outside the originally normal quoted slice. Retain every
  original restriction. Next check [identity anchors](../../docs/research/cn-primary-anchor-inventory-plan-20261228.md)
  and [quoted omissions](../../docs/research/us-departure-omissions-plan-20261228.md)
  in the separate SEC source sample.

### Earlier issuer forms and literal omitted text

- [C1](../../docs/research/cn-primary-anchor-results-20261228.md)
  adds 28 earlier identity confirmations, 17 with field
  support and six with sole unmarked versions. Preserve the
  original numerical coverage. Check [33 name cases](../../docs/research/cn-primary-introductions-plan-20261228.md).
- [SEC citation parts](../../docs/research/us-departure-omissions-results-20261228.md)
  locate 16 complete sequences in the original item and one
  elsewhere only. Retain the 91 incomplete whole passages.

### Printed names and Defensive schedules

- [C1](../../docs/research/cn-primary-introductions-results-20261228.md)
  confirms 70 additional historical identities, 56 in the
  originally normal quoted group. Check the retained older
  periods and quarterly documents for the remaining 217.
- [Defensive ETF](../../docs/research/defensive-calendar-vintages-results-20261228.md)
  has stable scheduled decisions under 82 extensions and
  28 original export comparisons. Preserve the daily records.
- [Operating amendment dates](../../docs/research/us-live-lookback-plan-20261228.md)
  are the next independent SEC clock check. No change to
  the working collector or historical study.

### Earlier names and SEC filing dates

- [C1 earlier periods](../../docs/research/cn-primary-intervals-results-20261228.md)
  leave 424 issuer matches within 641 primary amount matches.
  Check [earlier legal-name disclosures](../../docs/research/cn-issuer-disclosures-plan-20261228.md).
- [Operating SEC](../../docs/research/us-live-lookback-results-20261228.md)
  finds 32 of 36 remaining forms cite only earlier open dates.
  No linkage or scheduling change. Review [original exhibits](../../docs/research/us-departure-exhibits-plan-20261228.md)
  in the separate closed 2024 development set.

### Earlier notices and SEC attachment inventory

- [C1](../../docs/research/cn-issuer-disclosures-inventory-20261228.md)
  received 38 public notices from the 32 earlier windows.
  Keep amendments and effective dates separate.
- [SEC](../../docs/research/us-departure-exhibits-results-20261228.md)
  has 67 distinct same-accession documents labelled Exhibit 99,
  and 108 historical filings with cover symbols. Review
  [supplementary sources](../../docs/research/us-departure-channel-scope-20261228.md).
  Use the archive serializer for SEC lookback verification.

### Earlier identity links and SEC clocks

- [Public notices](../../docs/research/cn-issuer-disclosures-evidence-20261228.md)
  corroborate 73 additional C1 issuer-months. Keep the
  same-day old heading and name change for 002765 unresolved.
- [SEC exhibit receipts](../../docs/research/us-departure-exhibit-receipts-20261228.md)
  verify 66 new documents and one earlier copy. Join public
  acceptance times only to the fixed symbol intervals on
  the licensed host. No cross-host raw data movement.

### Historical issuer fields and executive disclosures

- The [C1 printed field review](../../docs/research/cn-issuer-printed-fields-results-20261228.md)
  preserves the original conflicts while adding 22 direct
  and 20 earlier issuer-month matches. Neither provider
  coverage nor admission has changed.
- The [SEC comparison](../../docs/research/us-departure-issuer-language-results-20261228.md)
  found five filings with direct exit wording for the same
  office in the primary and a related exhibit. No change
  to event labels or history.

### Companion disclosures and ordinary news

- [Five companion documents](../../docs/research/cn-primary-excerpts-results-20261228.md)
  cover 20 more C1 months. Six comparisons remain outside
  the count. No provider inputs or admission flags changed.
- [Ordinary news](../../docs/research/us-departure-news-results-20261228.md)
  contains earlier ticker tags for 75 filings but the direct
  departure grammar matches no complete field. Preserve the
  original failure, labels and costs.

### Field dates and press releases

- Of the [581 C1 questions](../../docs/research/cn-monthly-field-uses-results-20261228.md),
  104 concern 23 dated observations with different reported
  turnover. Keep [delivery](../../docs/research/cn-monthly-clock-results-20261228.md)
  separate. The current backup permission failed once.
- [Five earlier wire titles](../../docs/research/us-departure-news-reuse-results-20261228.md)
  occur in related exhibits. Keep the 117 observations and
  the original H2 decision. No news-only evidence of a
  direct phrase.

### Dated C1 publications and SEC context

- [56 public histories](../../docs/research/cn-paired-share-inventory-20261228.md)
  are verified on both hosts. Reuse the 19 existing PDFs
  and 430 new quantitative receipts. Verify the stock class,
  date and all intervening changes before drawing conclusions.
- [SEC literal comparisons](../../docs/research/us-departure-literal-results-20261228.md)
  find no office and departure family within corresponding
  spans among three earlier descriptions. Keep the original
  filing as the reference and H2 closed. No new services.

### Checking historical reference dates

- All 449 paired C1 PDFs have [two page indices](../../docs/research/cn-paired-share-readings-results-20261228.md).
  [Seven share references](../../docs/research/cn-paired-distribution-results-20261228.md)
  leave two original rate questions open. Keep the 384
  blank pages separate from text evidence.
- Of 33 office-specific SEC [disclosure classifications](../../docs/research/us-departure-disclosure-role-results-20261228.md),
  seven have both a located passage and the direct grammar
  in the provider citation. All seven concern the CFO.
  Keep the filing dates and H2 decision unchanged.

### Matching original wording and quantities

- [C1 endpoints](../../docs/research/cn-paired-share-endpoints-results-20261228.md)
  preserve 56 issuers including 49 without a qualifying
  comparison. Read [OCR observations](../../docs/research/cn-paired-share-scans-results-20261228.md)
  as leads only. Preserve the timing and turnover caveats.
- [SEC quotation positions](../../docs/research/us-departure-quote-positions-results-20261228.md)
  locate all 137 earlier complete matches uniquely in their
  original search domains. The seven direct officer links
  remain, with one fewer same-span CEO classification.
  No status change for H2 or prospective observation.

### Preceding issuer and role evidence

- The [three release dates](../../docs/research/cn-paired-share-releases-results-20261228.md)
  match changes in development. The 601126 holder list
  cannot quantify a release. Preserve all 12 conflicting
  [indicator prices](../../docs/research/cn-paired-share-prices-results-20261228.md).
- The [SEC grammar review](../../docs/research/us-departure-quote-names-results-20261228.md)
  locates attached names within four of seven direct
  quotes. Keep the one exhibit agreement separate from
  a verified event, selection or signal.

### C1 peer dates and H2 wording

- The [cross-source comparison](../../docs/research/cn-monthly-control-dates-results-20261228.md)
  has another 19 months on 002564.SZ. The 601126
  [quantity evidence](../../docs/research/cn-paired-share-quantity-results-20261228.md)
  distinguishes two reported share bases. No alteration
  to licensed data, C1 eligibility, or coverage decisions.
- [Direct CFO wording](../../docs/research/us-departure-quote-owner-results-20261228.md)
  uses future tense in five of seven verified classifications.
  No automatic employer, person or event-date inference.

### Four C1 histories and date wording

- [Full selected control years](../../docs/research/cn-control-secondary-results-20261228.md)
  have 357 rate differences among 1,351 matched days.
  The [625 normal quoted review months](../../docs/research/cn-control-window-results-20261228.md)
  retain the original 581 and include 44 separate additions.
  Review the dated public statements and effective releases.
- [SEC quote dates](../../docs/research/us-departure-expression-date-results-20261228.md)
  include two direct future dates. Only one is repeated
  with the same office in an exhibit. Both are evidence of
  wording only. Preserve the locked periods and failed gates.

### Fixed share comparisons and subsequent 8-K evidence

- For 002564 the [two releases](../../docs/research/cn-control-availability-results-20261228.md)
  help separate nominal shares from actual availability.
  Keep 45 BaoStock rates without a tested match.
- The [later development filings](../../docs/research/us-departure-later-evidence-results-20261228.md)
  have 69 distinct original sections and 29 censored
  origin windows. Preserve the 2024 cutoff. Neither
  dated CFO expression can establish completion.

### Four-issuer chronology and SEC amendments

- [The C1 release chronology](../../docs/research/cn-control-release-bases-results-20261228.md)
  retains 44 disputed dates without a second match
  and all 625 expanded review months. Resolve earlier
  sources independently of the rate match.
- [Seven SEC amendment primaries](../../docs/research/us-departure-references-results-20261228.md)
  cover six distinct origins. Keep form type, amendment
  flag, referenced event and H2 assignment separate.

### Control amounts and competing SEC filings

- [The last two control changes](../../docs/research/cn-control-transition-results-20261228.md)
  explain 88 more primary days and 65 secondary days.
  No comparison qualifies a replacement or a panel.
- [Competing original reports](../../docs/research/us-amendment-candidates-results-20261228.md)
  link five later amendments by two dates. The same-day
  amendment names an earlier report by date. Preserve the
  unconfirmed later link and all earlier assignments.

### Published classes and alternative SEC primaries

- Compare [secondary register amounts](../../docs/research/cn-control-secondary-ledger-results-20261228.md)
  and [the director limits](../../docs/research/cn-control-director-limit-results-20261228.md).
  Keep the rejected request separate from rounded public
  evidence and retain full precision on both daily rates.
- [Paired SEC primaries](../../docs/research/us-amendment-primary-pairs-results-20261228.md)
  show why similar text does not resolve the same-day case.
  Retain all original questions and dates.

### Dated input audit and fiscal declarations

- See the [C1 review register](../../docs/research/cn-monthly-source-register-results-20261228.md)
  and [34 direct observations](../../docs/research/cn-monthly-cutoff-classes-results-20261228.md).
  Keep all 625 issuer-month questions and the calendar checks
  on the other 231,071 ordinary quoted keys.
- The [SEC fiscal labels](../../docs/research/us-periodic-fiscal-results-20261228.md)
  have one two-year increment across 181 pairs. Retain the
  conflict and all original coverage and decision dates.

### Monthly and quarterly source comparisons

- Recheck the [27 distinct C1 observations](../../docs/research/cn-monthly-single-observation-results-20261228.md)
  before counting 119 single-date windows. Retain both
  original admission decisions and the dated sources.
- [Annual references in H6](../../docs/research/us-periodic-risk-references-results-20261228.md)
  identify two earlier originals in 56 quarterly pairs.
  One has both annuals in the initial set. Preserve all
  131 quarterly comparisons including missing spans.

### Public rate presentation and annual source inventory

- The [third display](../../docs/research/cn-monthly-third-feed-results-20261228.md)
  supports different sources over different dates. The
  earlier [March 17 exception](../../docs/research/cn-monthly-third-timing-results-20261228.md)
  affects eight normal quoted windows. No share updates.
- [All 106 referenced annuals](../../docs/research/us-periodic-risk-annuals-results-20261228.md)
  are retained. Keep 56 two-sided and ten one-sided
  quarterly citations separate. No text substitution.

### Original display and annual boundaries

- The [four C1 control histories](../../docs/research/cn-monthly-third-series-results-20261228.md)
  include 242 distinguishable public percentages. Their
  agreements vary by issuer and publication timing.
- The [H6 annual sections](../../docs/research/us-periodic-annual-risk-text-results-20261228.md)
  have 20 comparisons with corroborated annual and
  quarterly boundaries under all identity and date checks.
  Keep the [three December year issues](../../docs/research/us-periodic-annual-label-check-results-20261228.md)
  separate from 52- and 53-week calendars.

### Monthly development minute evidence

- [Public files and exact day projection](../../docs/research/cn-monthly-minute-source-results-20261228.md)
  cover 306 of the 307 dates missing usable five-minute
  evidence. The [calendar check](../../docs/research/cn-monthly-minute-volume-results-20261228.md)
  finds 145 of 210 one-hour dates meet both tests. Each
  starts at or after 10:30. All 256 exact ordinary controls
  begin earlier. Keep source uncertainty and masks.

### Minute labels, quantities and original annual headings

- [Missing labels](../../docs/research/cn-monthly-minute-gaps-results-20261228.md)
  precede first activity on every partial monthly date.
  Check [second daily volumes](../../docs/research/cn-monthly-minute-daily-results-20261228.md)
  and [clock conventions](../../docs/research/cn-monthly-minute-boundaries-results-20261228.md)
  separately. The two outstanding single-date conflicts
  involve different securities.
- [Original annual headings](../../docs/research/us-periodic-annual-navigation-results-20261228.md)
  support 32 further bounded filings without changing
  the 71 confirmed navigation checks.

### Historical clocks on separate sources

- [The original 000043.SZ file](../../docs/research/cn-monthly-minute-alternate-results-20261228.md)
  supplies six otherwise absent dates. Preserve the
  [221 overlapping checks](../../docs/research/cn-monthly-minute-paired-results-20261228.md)
  and the [two published starts](../../docs/research/cn-monthly-minute-clocks-results-20261228.md)
  on 600455.SH separately from approved inputs.
- The [three unbounded SEC reports](../../docs/research/us-periodic-annual-repeats-results-20261228.md)
  have 36 Item 1A headings. Do not use just the final
  fragment. The diagnostic does not join text.

### Closing minutes and repeated page evidence

- [Forty-six Shanghai sessions](../../docs/research/cn-monthly-closing-minutes-results-20261228.md)
  have exact [closing auction matches](../../docs/research/cn-monthly-verified-auction-results-20261228.md).
  Keep the ten 14:58 stamps, two March differences and
  two residual October arithmetic conflicts separate.
  [The Shenzhen whole-lot comparison](../../docs/research/cn-monthly-volume-exception-results-20261228.md)
  preserves the primary eight-share discrepancy.
- The [three annual page counts](../../docs/research/us-periodic-annual-pages-results-20261228.md)
  use original break declarations. They corroborate
  repeated headers, with no change to annual status.

### Minute-level comparisons and quarterly timing

- [Two turnover ranges](../../docs/research/cn-monthly-closing-intervals-results-20261228.md)
  are skipped between consecutive observations. The
  [dated notices](../../docs/research/cn-monthly-minute-notices-results-20261228.md)
  clarify boundary labels on [both month-edge cases](../../docs/research/cn-monthly-minute-seconds-results-20261228.md).
  Preserve the daily and original calendar differences.
- In the [periodic evidence](../../docs/research/us-periodic-joint-clocks-results-20261228.md)
  four combined cases meet the earlier decision time
  bound and none has proven historical delivery.

### C1 common calendar and public periodic clocks

- [The 307 dates](../../docs/research/cn-monthly-halt-register-results-20261228.md)
  and [625 separate questions](../../docs/research/cn-monthly-source-intersections-results-20261228.md)
  share one issuer-month. Use the offline day and month
  lookups in the research kit. Both remain diagnostic.
- Of [178 events with both source times](../../docs/research/us-periodic-public-bounds-results-20261228.md),
  one falls within the same minute. No ordering within
  that minute is established.

### Early C1 dates and the coincident SEC minute

- [The six exceptions](../../docs/research/cn-monthly-priority-checks-results-20261228.md)
  retain five differences under a lot and one missing
  symbol. The [80 clock comparisons](../../docs/research/cn-monthly-priority-clocks-results-20261228.md)
  preserve both providers and all conflicts.
- [Garmin](../../docs/research/us-periodic-coincident-minute-results-20261228.md)
  has two acceptances separated by 18 seconds. Keep
  the minute interval for the release.

### Unshared Shanghai gaps and H6 calendar

- [All 61 incomplete sums](../../docs/research/cn-monthly-quantity-precision-results-20261228.md)
  differ to nearest lots. Both [isolated 15:00 cases](../../docs/research/cn-monthly-isolated-close-results-20261228.md)
  have only morning volume on the alternate source.
- [The 2024 monthly calendar](../../docs/research/us-periodic-monthly-calendar-results-20261228.md)
  puts 132 of 181 periodic bounds before the relevant
  month-end 09:00 cutoff. Retain the 40 earlier 8-K
  possibilities as a separate question.

### Shanghai missing minutes and H6 monthly text

- [Conditional bounds](../../docs/research/cn-monthly-gap-comparison-results-20261228.md)
  are positive on 61 dates. None of the 55 earlier
  controls lies outside. Check turnover independently.
- [Monthly text evidence](../../docs/research/us-periodic-monthly-evidence-results-20261228.md)
  covers 19 pairs with both linked sections within the
  118 same-month sole-registrant fiscal matches.

### Shanghai turnover and the periodic filing inventory

- [Four afternoon contradictions](../../docs/research/cn-monthly-gap-turnover-results-20261228.md)
  are separate from the incomplete morning clocks. The
  [daily test](../../docs/research/cn-monthly-gap-amounts-results-20261228.md)
  shows six large money and quantity differences.
- [687 original reports](../../docs/research/us-periodic-issuer-inventory-results-20261228.md)
  occur at the 174 issuers. There are 502 additional
  metadata pairs outside the original event linkage.

### Historical calendar and receipt reuse

- [The exact flags](../../docs/research/cn-monthly-dated-flags-results-20261228.md)
  retain 19 ordinary quoted issues at cutoff, 72 in
  the next five sessions. [The nine band notices](../../docs/research/cn-monthly-resumption-rules-results-20261228.md)
  cannot resolve seven disputed openings or one recorded
  delay. Keep the clocks separate.
- [461 periodic originals](../../docs/research/us-periodic-receipt-inventory-results-20261228.md)
  include 97 reusable documents beyond the original
  364. Keep their issuer selection explicit.

### Suspension precision and issuer evidence

- [Four exact interruption starts](../../docs/research/cn-monthly-rule-boundaries-results-20261228.md)
  include two seconds-level starts in the opening minute.
  [Ten subsequent status records](../../docs/research/cn-monthly-status-press-results-20261228.md)
  have four public references before the affected opening.
  None establishes publication before the earlier cutoff.
- [The additional 38 SEC pairs](../../docs/research/us-periodic-reused-pairs-results-20261228.md)
  include 33 sole-registrant fiscal matches. Fourteen have
  both linked sections on both sides. All are annual.

### Multi-period clock comparisons and completed pairs

- The [parser for 47 multiple records](../../docs/research/cn-monthly-multiple-halts-results-20261228.md)
  reproduces all 878 control delays. [One third start](../../docs/research/cn-monthly-halt-validation-results-20261228.md)
  differs by 29 printed minutes. The 20 control differences
  cover identical trading minutes.
- [21 new originals](../../docs/research/us-periodic-one-sided-results-20261228.md)
  complete 21 comparisons. Keep the sample selection and
  the missing quarterly section evidence visible.

### Dated interruption evidence and periodic years

- [All six calendar omissions](../../docs/research/cn-monthly-halt-corroboration-results-20261228.md)
  have matching reproduced times, including one without
  an exchange sign-off. The [timing table](../../docs/research/cn-monthly-halt-candidates-results-20261228.md)
  preserves 1,772 candidates and 340 unresolved dates.
- [Two disputed annual pairs](../../docs/research/us-periodic-annual-conflicts-results-20261228.md)
  show three hidden 2021 values on later visible years.
  Keep the earlier failed year comparisons.

### Unresolved boundary dates and member history

- The [full memo readings](../../docs/research/cn-monthly-halt-edge-notices-results-20261228.md)
  and [supplementary clocks](../../docs/research/cn-monthly-halt-edge-times-results-20261228.md)
  support 37 additional C1 timings and retain 28 cases.
- The [174-issuer check](../../docs/research/us-periodic-other-issuers-results-20261228.md)
  finds 62 of 63 unique member matches for the 17 other
  issuers. One comparison is already present.

### Monthly clock coverage and new original pairs

- The [historical lookup](../../docs/research/cn-monthly-halt-overlay-results-20261228.md)
  retains all 2,112 disputed dates. Of 279 monthly times,
  187 have a complete matching primary grid.
- The [additional 122 originals](../../docs/research/us-periodic-other-originals-results-20261228.md)
  cover 17 previously unlinked issuers. Preserve the
  two EA fiscal exceptions and co-registrants.

### Cross-session interruptions and older DEI

- The [25 new directory pages](../../docs/research/cn-monthly-halt-continuations-results-20261228.md)
  support [42 document checks](../../docs/research/cn-monthly-halt-returns-results-20261228.md).
  Distinguish 002260's estimates from the announced return.
- [One of 604 SEC receipts](../../docs/research/us-periodic-other-coverage-results-20261228.md)
  changes under explicit 2021 DEI support. Preserve the
  separate hidden year conflict on Electronic Arts.

### Detached C1 fields and SEC navigation

- [Four source windows](../../docs/research/cn-monthly-indicator-reconstruction-results-20261228.md)
  cover 272 days. The [offline replay](../../docs/research/cn-monthly-indicator-replay-results-20261228.md)
  changes only three normalized fields. Retain all
  original gate decisions.
- [SEC quarterly checks](../../docs/research/us-periodic-quarterly-boundaries-results-20261228.md)
  confirm 20 of 21 additional long passages and preserve
  all previous confirmations. Page-only links stay unresolved.

### Full indicator comparison and quarterly pairs

- [Development session replay](../../docs/research/cn-monthly-indicator-development-results-20261228.md)
  reconciles every original day's indicator, missing
  observation and opening block. The [108 windows](../../docs/research/cn-monthly-indicator-use-results-20261228.md)
  match all 2,902 links. No approval.
- [Paired SEC quarterlies](../../docs/research/us-periodic-quarterly-pairs-results-20261228.md)
  have 18 confirmed long risk pairs. Four also meet
  the MD&A comparison. Preserve the earlier sample.

### Historical listing status and additional SEC filings

- [Seven warm-up observations](../../docs/research/cn-monthly-warmup-issuers-results-20261228.md)
  have earlier issuer evidence. The [separate listing
  view](../../docs/research/cn-monthly-listing-events-results-20261228.md)
  covers 28,910 of 28,915 missing quotes. Keep pending
  same-day starts and all existing price and timing blocks.
- [Additional periodic pairs](../../docs/research/us-periodic-linked-coverage-results-20261228.md)
  freeze 744 distinct originals for 152 represented
  issuers. No order or return data used.

### Verified quote transitions and 744 SEC reports

- [Listing transitions](../../docs/research/cn-monthly-listing-edges-results-20261228.md)
  include 46 quotes on 47 restoration dates. All
  [395 price exceptions](../../docs/research/cn-monthly-opening-classes-results-20261228.md)
  are identified without changing any limit or fill.
- [All 744 originals](../../docs/research/us-periodic-linked-originals-results-20261228.md)
  passed the full Windows offline recheck. Treat forms,
  revisions, repeated issuers and earlier pairs separately.

### First-session opening problems and SEC reporting periods

- The [six special prices](../../docs/research/cn-monthly-special-prices-results-20261228.md)
  include four explicit references. [All 65 first-session issues](../../docs/research/cn-monthly-opening-eligibility-results-20261228.md)
  concern timing. Keep first and later sessions separate.
- [New SEC comparisons](../../docs/research/us-periodic-linked-pairs-results-20261228.md)
  leave only nine joint quarterly observations and ten
  annual ones within this additional group. No change
  to existing research status.

### Time questions and quarterly coverage

- [One-hour evidence](../../docs/research/cn-monthly-notice-timing-results-20261228.md)
  is conditional. In the [first-session check](../../docs/research/cn-monthly-first-opening-results-20261228.md)
  18 withheld observations follow ordinary mature
  quoted cutoffs. Keep all 65 opening masks.
- [All 514 quarterly reports](../../docs/research/us-periodic-complete-quarters-results-20261228.md)
  reconcile. Only six issuers supply 13 jointly
  covered quarterly comparisons. No trial or signal.

### Listing titles and annual reporting pairs

- [First-session names](../../docs/research/cn-monthly-listing-names-results-20261228.md)
  and [151 additional intervals](../../docs/research/cn-monthly-listing-directory-results-20261228.md)
  reconcile on the fixed dates. No original risk flag changed.
- [171 annual pairs](../../docs/research/us-periodic-complete-years-results-20261228.md)
  include 58 joint readings. Keep the two earlier amendments
  and seven later amendments distinct.

### Think Before Act

November5 owner-authorized QMT VIP evaluation verifies token login,300-stock
minute acquisition (298valid09:31bars), historical tick and VIPopenVol on the
quantitative node. SDK remains isolated and credentials/market rows stay local.
Minute boundary differences and native SDK shutdown/exit failure prevent a
production cutover; no source/schedule/strategy changes follow from this probe.
Read qmt-vip-data-evaluation.md before further QMT work. The separate Tushare
historical filter now compares exact Shanghai timestamps after normalizing
both naive and offset-aware responses. See csi300-opening-auction.md.
The owner's subsequent continuation authorizes the independent read-only
adapter and lifecycle/boundary verification. A Job-contained supervised worker
retains immutable native evidence and registers private, explicitly non-admitted
QMT minutes. Manual capture/audit CLIs do not alter schedules or source routing;
native shutdown remains unavailable. Read the evaluation's latest additions.
Actual native stop, deadline and parent-death cleanup now pass. Expanded28-stock
right-closed flow diagnostics agree within1bp, but OHLC equivalence and multi-day
stability remain unverified. Whole-capture16-row quarantine stays; the explicit
session-bound09:31view retains unchanged validation and a separate version.
The saved-capture target view is verified298/300without changing raw bytes or
old blocked evidence. Real afternoon restart receives fresh three-stock updates;
next-day auction/first-minute arrival, OHLC equivalence and3–5day stability are
still pending. Use manual diagnostic CLIs, not a claimed production cutover.

Read `data-layers.md` before download/cleaner/loader work. Raw evidence is
immutable; cleaning owns normalisation/audit and research entrances validate
registered versions. Never invent unknown executable prices/activity or
silently drop missing sessions. New research results pin all input versions.
CSI300 collection/backtesting now belongs to Deepstock, not Darwen.
October20 announcement collection uses CNINFO plus both official exchanges,
with full pagination/evidence, persistent cross-source identities and original
first-observed timestamps. Tushare announcement/calendar probes succeeded;
network failures are not permission denials. Explicit permission denial disables
only that endpoint persistently, never every Tushare interface. See
csi300-opening-auction.md for source selection, pending identities and recovery.
October21 reliability keeps those gates and schedules: bounded marked task
summaries eliminate large-report/lock-skip false blocks, official PDF redirects
and persistent limited retries recover SSE identities, and durable minute-date
rotation prevents starvation without consuming extra quota. See the auction
and scheduled-task-mail workflows for the result/recovery contracts.
October25 approved notebook research adds `auction_state_strength_v1`: fixed
daily-state × auction-gap/volume interactions, three matched comparison arms,
isolated forward diagnostics and shared original task inputs. Read
auction-state-strength.md. Missing quotes are not zero returns, replay is
development-only, and60 common completed dates allow manual review. First
replay shows no improvement; frozen rules and other strategies stay unchanged.

Before changing a file, state a three-point plan in the working update.

### Verification First

Do not report work as complete until an appropriate verification command or
test has passed.

### Paper Execution Pilot

October26 owner requests the custom unattended IBKR route with a USD200/70:30
pilot. Current implementation covers an isolated paper plumbing test only;
do not describe it as the requested live investment. Read ibkr-paper-pilot.md.
The fixed one-shot worker requires localhost7497, one pinned DU account,
fresh real-time quotes, a local paper-only enable flag, durable intent and
broker/position reconciliation. It cannot cancel or submit live orders.
The general clients retain ibapi9.81; only this process may load the checksum-
pinned official1051.1 SDK/protobuf5.29.5 from ignored artifacts. Never replace
the main environment, delete its journal, change live gates or reset strategy
authorization to bypass a pilot failure.
Native1051.1/protocol226 still rejects fractional previews and a tiny actual
paper probe with10243; whole-share submission/cancellation passed. This is not
proof of missing permissions. The USD200 split has not filled; enablement stays
false and no overnight order task is installed pending broker support or an
explicitly different integer-share paper example. See the pilot native record.

### Session Contact

October12 user authorized persistent Deepstock session contact: after30
minutes without a reply to the latest completed session message, send one
email to the owner address configured locally, with From display name
`deepstock`. A Codex reply cancels the pending reminder. Matching email replies
return to the original session. Read `session-mail-contact.md` for the running
bridge and its strict shared-mailbox boundaries. This authorization persists
across turns; it is limited to this contact rule and does not permit browsing
other agents' messages or sending unrelated mail. Do not install a second
timer, resend a claimed reminder or duplicate the bridge's mailbox polling.
Verified October13 owner email adds immediate email delivery of completed
email-origin tasks; Codex-origin unanswered messages keep the30-minute rule.
The subsequent October13 incremental-discovery plan authorizes read-only
headers in every selectable shared-mailbox folder, including spam/deleted mail.
Use per-folder UIDVALIDITY/UID cursors and local classification; fetch bodies
only for confirmed, unprocessed owner replies linked to our stored outbound
IDs/verified chains. Unknown parents, subject-only matches and cross-session
conflicts remain pending. Other agents' bodies never enter this flow. Receiving
continues while Codex is offline, and archived/deleted sessions stay suspended.
This supersedes the former narrow server-side search-only restriction.
The later October13 owner instruction additionally permits adding only Seen
to confirmed Deepstock replies after actual tool execution/result or assistant
reply, never on scan/download/queue/turn start. Persist processing evidence and
flag retries; revalidate UID identity; respect later manual unread. Other
agents' flags remain untouched. See session-mail-contact.md.
The second verified October13 reply adds separate scheduled-task result
emails. The November4 owner decision supersedes per-run notifications: use
`digest` scope for09:50/20:00Asia/Shanghai summaries, with failures/blocks
included and no extra exception emails. Read `scheduled-task-mail.md` for
arrival-based batching, durable claim/ambiguity and reply routing. Legacy
`results`/`all` modes remain available; task times/parameters/quotas stay fixed.
Only aggregate receipts
cross nodes. December5 owner also requests a fresh Norgate connectivity
and quote-date check at each new morning/evening digest; the existing bridge
uses a bounded read-only Windows probe. See scheduled-task-mail.md. The provider missed real reply headers and tagged subject searches;
local UID scanning now replaces that discovery mechanism. Preserve the two previously
adopted replies' deduplication records. Live new-turn validation must use a new
actual reply, never replay an already handled task.

### Error Handling

When a command fails, inspect its error output, identify the cause, then apply
a targeted correction. Do not blindly retry or bypass failures.

## 2. Engineering Principles

- Reuse proven, existing solutions when they fit the requirement.
- Prefer clear, direct code over premature abstractions.
- Use the smallest change that satisfies the requested behavior.
- Before a change, assess downstream effects; run regression checks for any
  affected behavior.

## 3. Python Environment

| Configuration | Value |
| --- | --- |
| Environment tool | Conda |
| Environment name | `deepstock` |
| Python version | `3.12.13` |

Run all Python commands in this environment:

```bash
conda run -n deepstock python ...
```

Confirm the interpreter before Python-related work.

## 4. Technology Stack

The application stack below was approved for the unified research and execution
control plane. New major infrastructure still requires user confirmation.

| Category | Technology | Version | Notes |
| --- | --- | --- | --- |
| Language | Python | 3.12.13 | Locked |
| Broker API | `ibapi` | 9.81.1.post1 | Approved for read-only IBKR connectivity checks |
| Research | `numpy`, `pandas` | See `pyproject.toml` | Approved for deterministic backtesting |
| Research data | Massive REST API | Existing credential on the server | Adjusted ETF history and [offline access review](../../docs/research/massive-access-20261225.md) |
| Research data | Norgate Data Platinum | Windows data node | Licensed long-history US equity/ETF research |
| API framework | FastAPI | 0.142+ | Authenticated research and execution control plane |
| Database | SQLite | 3 | Business state, metrics, reports, audit, and execution control |
| ORM/migrations | SQLAlchemy / Alembic | 2.1+ / 1.20+ | Schema changes only through migrations |
| Frontend | Vue 3 / TypeScript / Vite | 3.5+ / 5.9+ / 7.3+ | Base path `/deepstock/` |
| Visualization | ECharts | 6+ | Strategy metric profiles |
| Deployment | Uvicorn + user systemd + NGINX | - | Binds only to `127.0.0.1:15001` |
| Testing | pytest / Vue typecheck | 8+ | Backend, governance, agent, and frontend gates |

## 5. Encoding and Privacy

- Use UTF-8 for all files; add an encoding declaration where the language
  requires one.
- Put credentials, account identifiers, and tokens only in the local `.env`.
- Never commit `.env`; use `.env.example` to document variable names.
- Keep API responses and web pages explicitly UTF-8 when those interfaces are
  introduced.

## 6. Documentation Duties

- Maintain this index whenever environment details, dependencies, or important
  conventions change.
- Maintain `project-overview.md` with architecture, data flow, API contracts,
  data storage, deployment, and key decisions as they are defined.
- Add a dated work record to `milestone/` each day meaningful work occurs.

## 7. Project Configuration

### Operating roles

- Under the [December 28 handoff](../../milestone/2026-12-28.md#owner-direction-and-london-mac),
  the owner directly sets project priorities and decides whether to
  continue or retire research. The owner retains decisions on risk,
  amendments and trading.
- Codex on the owner's MacBook Pro handles development, research design,
  independent strategy evaluation, review and release under that direction.
- The development server runs jobs, isolated verification, the application
  database and the authenticated dashboard. Keep its local notebooks intact.
- The Windows quantitative computer collects data. Run native SDK checks,
  licensed studies and existing prospective observations where authorized.
  Keep raw files local and share approved metadata and aggregate evidence.
- London Mac advises the owner on complex questions and independent reviews
  when asked. The handoff itself assigns no research or implementation.
  The former study computer is outside the active topology.

### London Mac

The owner calls the machine reached through FRPS port 20009 **London Mac**.
The login user is `jay`. The original SSH hostname was `Mac` and the December 3
check reported `Jays-Mac-mini.local`. The owner keeps projects in
`/Users/jay/workspace`. From this server, use the existing local identity for
both the jump and destination:

```bash
ssh -o BatchMode=yes -o ConnectTimeout=8 -o IdentitiesOnly=yes \
  -o 'ProxyCommand=ssh -o BatchMode=yes -o ConnectTimeout=8 -o IdentitiesOnly=yes -i /home/zheyang/.ssh/lq_1101 -W %h:%p root@frps.yios.cn' \
  -p 20009 -i /home/zheyang/.ssh/lq_1101 jay@127.0.0.1 'hostname && whoami'
```

Apple Command Line Tools and Git were verified in the SSH session. The owner
can open Claude locally. The December 3 SSH check still returned
`Not logged in` for a noninteractive Claude prompt. Verify that context before
assigning development work. All Codex–Claude communication is in English.
Codex owns the repository translation and does not delegate it to Claude.

When consulting London Mac, use Git for specific reviewed changes and share
only permitted summaries and evidence references. No review task is implied
by a successful connection.

### Windows Node Synchronization

`DESKTOP-ORNLESD` (the quantitative computer) is the active Norgate, TWS,
scheduled-observation, deployment, and verification node. Its project checkout
is `D:\\workspace\\deepstock`, and its dedicated Python environment is
`D:\\workspace\\conda-envs\\deepstock`. It is not an editing workspace. Never
modify its checked-out project files directly.

The October13 user correction establishes the SSH route from `xnous-dev-01`:
FRPC connects to `frps.yios.cn:443` and registers remote port20008. Use the
FRPS SSH jump host so the target loopback address is reached from FRPS:

```bash
ssh -o BatchMode=yes -o ConnectTimeout=8 -o IdentitiesOnly=yes \
  -o 'ProxyCommand=ssh -o BatchMode=yes -o ConnectTimeout=8 -o IdentitiesOnly=yes -i /home/zheyang/.ssh/lq_1101 -W %h:%p root@frps.yios.cn' \
  -p 20008 -i /home/zheyang/.ssh/lq_1101 admin@127.0.0.1 'hostname'
```

Both jump-host root and Windows admin logins were verified with the existing
local `/home/zheyang/.ssh/lq_1101` private key on October13. ProxyCommand above
explicitly supplies it for each connection, without changing SSH config. If
using `-J root@frps.yios.cn` instead, configure that host's IdentityFile in
local SSH config or load it in ssh-agent: the target `-i` option alone does not
configure the jump host's identity. Keep private keys local. A failure at
`root@frps.yios.cn` is a jump-host
authentication failure; it does not test the Windows admin account or prove
FRPC offline. Direct loopback on xnous-dev-01 and the unverified dashboard
hostname are not established FRP endpoints.

`DESKTOP-S31222F` (the study computer) is retired from scheduled Deepstock and
US-market work. Its Deepstock tasks are disabled; its FRP startup task remains
enabled for administration and historical-data recovery.
Use this sequence for every project change:

1. Work on a MacBook development branch and verify the exact revision in an
   isolated server checkout. Review any London Mac changes before integration.
2. Commit and push the verified change to GitHub.
3. On the quantitative computer, confirm a clean worktree and fast-forward it by
   pulling the pushed commit.
4. Run the required local validation there without modifying tracked project
   files.

Machine-local secrets and runtime state, such as the untracked `.env`, TWS
settings, and licensed data artifacts, remain local to the quantitative
computer and are not copied into Git. Licensed artifacts may be copied directly
between authorized Windows nodes over SSH, with file counts, byte counts, and
SHA-256 hashes verified after transfer.

### Directory Structure

```text
.agent/workflows/  Persistent agent instructions and project documentation
milestone/         Daily work records
.env               Local secrets; ignored by Git
.env.example       Safe environment-variable template
```

### Environment Variables

| Variable | Purpose | Example |
| --- | --- | --- |
| `IBKR_MODE` | Execution mode | `paper` |
| `IBKR_HOST` | Local TWS/IB Gateway host | `127.0.0.1` |
| `IBKR_PORT` | Configured API socket port | Set only after verifying the app setting |
| `IBKR_CLIENT_ID` | API client identifier | Unique local integer |
| `IBKR_READ_ONLY` | Blocks order submission | `true` |
| `IBKR_ACCOUNT` | Locally selected TWS account | Kept only in `.env` |
| `IBKR_EXPECTED_ACCOUNT_HASH` | Pins the allowed account | SHA-256 hash only |
| `MASSIVE_API_KEY` | Massive research-data credential | Kept only in `.env` |
| `DEEPSTOCK_DATABASE_URL` | Application database | `sqlite:///artifacts/app/deepstock.sqlite3` |
| `DEEPSTOCK_NODE_TOKEN` | Windows execution-node authentication | Random local secret |
| `DEEPSTOCK_LIVE_TRADING_ENABLED` | Initial live gate | `false` |
| `DEEPSTOCK_GLOBAL_KILL_SWITCH` | Initial global kill switch | `true` |
| `DEEPSTOCK_SMTP_HOST` / `DEEPSTOCK_SMTP_PORT` | SMTP server for severe alerts | Host plus provider port |
| `DEEPSTOCK_SMTP_USERNAME` / `DEEPSTOCK_SMTP_PASSWORD` | SMTP authentication | Kept only in `.env` |
| `DEEPSTOCK_SMTP_FROM` | Alert sender address | Provider-approved sender |
| `DEEPSTOCK_SMTP_SECURITY` | SMTP transport security | `starttls`, `ssl`, or `plain` |
| `DEEPSTOCK_ALERT_EMAIL_TO` | Alert recipients | Comma-separated addresses in `.env` |
| `DEEPSTOCK_IMAP_HOST` / `DEEPSTOCK_IMAP_PORT` / `DEEPSTOCK_IMAP_SECURITY` | Mailbox transport for session replies | SSL on993; see `session-mail-contact.md` |
| `DEEPSTOCK_IMAP_USERNAME` / `DEEPSTOCK_IMAP_PASSWORD` | Optional distinct receiving credentials | Falls back to SMTP credentials when absent |
| `DEEPSTOCK_SESSION_EMAIL_ENABLED` / `DEEPSTOCK_SESSION_EMAIL_TO` | Explicitly authorized30-minute session reminders | Disabled by default; recipient kept in local `.env` |
| `DEEPSTOCK_CODEX_SOCKET` | Owner-only local Codex control socket | Absolute Unix socket path; no public listener |
| `DEEPSTOCK_SEC_USER_AGENT` | Declared SEC User-Agent contact for EDGAR requests | Owner-supplied; kept in local `.env` |
| `DEEPSTOCK_SEC_LIVE_ENABLED` / `DEEPSTOCK_NASDAQ_HALTS_LIVE_ENABLED` | Live gates for the US event collectors | `false` until approved |

After changing mail configuration, validate the encrypted SMTP/IMAP paths and
reload the long-running dashboard process to read the new `.env`. Mail tests
require explicit user instructions to send; see `mail-connectivity.md` for
the historical connectivity check and `session-mail-contact.md` for the
subsequently authorized recurring rule and current mailbox restrictions.

### Common Commands

```bash
# Confirm the required Python runtime
conda run -n deepstock python --version

# Run the read-only IBKR connectivity probe
conda run -n deepstock \
  python scripts/ibkr_read_only_check.py --json

# Install project and approved development dependencies
conda run -n deepstock python -m pip install -e '.[dev]'

# Initialize/migrate the app database and import current research state
conda run -n deepstock python scripts/init_deepstock_app.py

# Build the Vue application
cd frontend && npm install && npm run build

# Run the fail-closed Windows execution node once (local TWS host only)
conda run -n deepstock python scripts/ibkr_execution_agent.py --once

# Run research tests
conda run -n deepstock python -m pytest

# Download adjusted ETF daily bars using the local Massive key
conda run -n deepstock python scripts/download_massive_adjusted_prices.py \
  --from 2010-01-01 --to 2026-08-19

# Windows Norgate node only: export defensive ETF total-return prices
conda run -n deepstock python scripts/download_norgate_defensive_etfs.py

# Restore the single-writer auction schedule with quota-limited backfill
conda run -n deepstock python -m scripts.install_csi300_research_cron --dry-run

# Windows: reconcile existing defensive evidence without restarting observation
conda run -n deepstock python scripts/reconcile_defensive_observation.py
conda run -n deepstock python scripts/publish_defensive_observation.py
```

October22 quantitative observation recovery uses the shared passwordless S4U
installer only after a real temporary-context SDK/files/network probe passes.
Preserve the three existing actions and07:30/07:45/08:10China times. Probe
failure leaves existing tasks unchanged; do not store passwords or switch user.
Defensive local observation/governance precedes independent metadata/report
uploads. Oversized upstream lists publish a count/SHA-256 projection, retaining
immutable full native manifests; durable acknowledgements retry metadata only.
See defensive-etf-observation.md and data-layers.md for the recovery contracts.

LaterOctober22 owner retry found the Windows desktop user/NDU running; actual
S4U identity/files/Norgate/network checks passed and all three original observer
tasks migrated to S4U. Access is verified against the already running desktop
updater; headless NDU startup, logout/reboot survival and next daily triggers
are not established. Keep this dependency distinct from SSH connectivity.
