# US SEC Event History Study (`us_sec_event_history_v1`)

## Current SEC handoff

December 28, 2026 in China. Jay closed 8-K and filing-language research.
Collection remains active. H7 alone continued for the authorized
[count screen](../../docs/research/c1-h7-results-20261228.md). Its
845-event estimate is conditional on filtering of blank swap flags.
The [January 1 review](../../milestone/2027-01-01.md) records the separate
issuer concentration failure. Keep this cycle closed before returns.
On January 1 Jay deferred the CEO discussion. No event count, price
study or replacement idea was started in the shortened round.
Keep the seven-member Holm family and leave
untested hypotheses at p=1. No policy hash for earlier work changed.
The four-evaluation checkpoint remains incomplete.

### Earlier review

The [issuer comparison](../../docs/research/us-periodic-issuer-comparisons-results-20261228.md)
has 62 jointly covered issuers. Only two occur at both
frequencies. The [19 amendment checks](../../docs/research/us-periodic-amendment-scope-results-20261228.md)
identify six explicit MD&A revisions at two companies,
all later. Preserve the 2024 roster, source times and
unchanged originals. The [next clock check](../../docs/research/us-periodic-report-clocks-plan-20261228.md)
was proposed and is now closed. No pass, trial, holdout or trading action.

## Status

- Policy: `config/us_sec_event_history_v1.json` (market `US`). Research
  evidence only: no signals, plans, paper or live orders.
  `paper_authorized=false`, `live_authorized=false`.
- Plan: `docs/research/us-sec-event-research-plan-20261208.md`, approved by
  the owner on 2026-12-08 with the decisions below.
- Relation to the live pilot: the history study reuses the pilot's frozen v1
  horizon, benchmark, costs, development/holdout split, event set, session
  rules and taxonomy. It never writes to the pilot database. The pilot's rule
  "historical replay must use retained point-in-time captures" still governs
  the pilot; this separate policy id carries the archive rule.
- Registry/catalog: not registered. Registration waits for the first
  published results, as for the pilot.

## Public-source feasibility, December 25

Read the [existing account checks](../../docs/research/massive-access-20261225.md)
and the [development-only linkage study](../../docs/research/us-source-pilot-20261225.md).
The SEC primary, exhibits and acceptance remain separate from issuer
publication and the first local observation. Preserve all versions.
A story mentioning a ticker, a current consensus figure and a call
scheduled for a particular time cannot establish historical delivery.
The 200-event sample and focused 37-clock and 32-guidance subsets
inspect inputs only. There is no new trading trial, source cutover,
subscription, recurring collection or change to the original holdout.
The [periodic filing check](../../docs/research/us-periodic-coverage-20261225.md)
links exact issuer and fiscal period to 183 reports in the same 200
events. At most 40 meet the original time screen. Preserve acceptance,
filing date and receipt separately. Never backfill the period from a
later annual report or a current company facts response.

The [departure context review](../../docs/research/us-departure-context-20261225.md)
checks all 1,280 retained H2 sections under the amended denominator.
Negation and conditional language can trigger the original rule. Do not
infer false positives from the counts, relabel cases, alter the event
set or repeat the evaluation. Keep all individual records on Windows.

## Periodic originals and roles, December 26

The [text review](../../docs/research/us-text-evidence-20261226.md)
links 181 year-over-year development pairs to 364 retained SEC
originals on the quantitative node. Keep the two unpaired current
reports. Issuer, form, reporting date, acceptance, filing date and
observed delivery are separate fields. Preserve the original 40
possible 8-K timing matches. The [navigation check](../../docs/research/us-periodic-navigation-20261226.md)
corroborates both long sections in both years on 23 pairs. Eight
of those are in the original 40. An internal link is a second
structural check on the same document. Its absence, or a skipped
item, is inconclusive. Never select a portfolio from this subset.
The [disputed offset review](../../docs/research/us-section-review-20261226.md)
located numbered standalone headings for all 26 disputed ends and
repeated captions for both disputed starts. Keep all 21 affected
pairs separate from confirmed link matches.
The [joint timing check](../../docs/research/us-information-timing-20261226.md)
retains 47 distinct public release checks. The three possible earlier
releases all have periodic filings beyond the original decision date.
Keep independent first-observation clocks on every new source.

Run the following offline readers in the quantitative host's
deepstock Conda environment. Keep receipts in the separate periodic
archive. The first module is offline by default. A fresh structural
read checks the normalized text and saves the position map used by
the navigation reader.

```bash
python -B -m scripts.capture_sec_periodic_pairs
python -B -m scripts.report_sec_periodic_sections --save-index
python -B -m scripts.report_sec_navigation --save-index
python -B -m scripts.report_sec_disputed_sections --save
python -B -m scripts.report_sec_information_timing
python -B -m scripts.report_sec_role_links
```

Of 1,280 retained Item 5.02 sections, 85 have a direct syntactic link
between a CEO or CFO role and departure wording. A direct role match
can still describe a hypothetical circumstance. No individual event,
name or text leaves the archive host. Preserve the original H2 result
and the requirement for independent label review. No comparison is
a new historical strategy trial.

The [live discovery and header check](../../docs/research/us-live-receipts-20261226.md)
verified 3,155 retained receipts, including 39 headers marked unparsed
during collection. Rechecking the 14 complete sessions leaves the
A4 allowance at 30 minutes. Two in-scope filings first arrived after
the public-time decision deadline. Keep receipt and filing times
independent. The read-only `scripts.report_sec_pilot_delivery` compares
the two fixed windows. It must not write the live or historical stores
or supply an assumed delivery delay to a different source.

## Results-item evidence, December 27

The [periodic EPS comparison](../../docs/research/us-native-eps-20261227.md)
found seven different prior terms in 174 comparable triples.
The [attachment reading](../../docs/research/us-exhibit-eps-20261227.md)
and [two-year comparison](../../docs/research/us-exhibit-history-20261227.md)
show that 37 events have two corroborated years in a single exhibit.
Thirty-three have a periodic report too late for the original decision.
Do not substitute the later filing for the earlier exhibit. Keep
the 200-event scope, document exclusions and separate receipt times.

The [index recovery bound](../../docs/research/us-index-recovery-20261227.md)
counts each accession once, including Item 2.02 under another priority.
Of 157 in the regular sample, 57 could not reach the observed decision
via the first daily index alone. The pilot measures header receipt.
It cannot date the first successful retrieval of an exhibit. Preserve
the index for reconciliation, feed, allowance and original calendar.
Run the following offline on Windows under the deepstock Conda
environment after the original receipts have been verified.

```bash
python -B -m scripts.report_sec_periodic_eps --save
python -B -m scripts.report_sec_eps_comparisons
python -B -m scripts.report_sec_exhibit_eps --save
python -B -m scripts.report_sec_exhibit_pairs --save
python -B -m scripts.report_sec_exhibit_history --save
python -B -m scripts.report_sec_index_recovery
```

### Public distribution and filing dates

The [issuer and wire comparison](../../docs/research/us-publisher-times-20261227.md)
corroborates all 140 reported cells on 35 of the 37 two-year matches.
Preserve the [additional exhibits](../../docs/research/us-other-exhibits-20261227.md),
[linked annual reports](../../docs/research/us-linked-annual-results-20261227.md)
and [changed prior amounts](../../docs/research/us-revision-release-results-20261227.md)
as comparisons with their own dates. Keep the historical document,
distribution, acceptance, filing date and actual receipt separate.

Use the [200-event time register](../../docs/research/us-release-window-results-20261227.md)
with the [accepted-time intervals](../../docs/research/us-cutoff-results-20261227.md)
and the [filing-day restriction](../../docs/research/us-filing-day-results-20261227.md).
The latter shortens four joint intervals. None establishes successful
delivery. Do not change the original production allowance or event dates.
For an offline replay on Windows after the earlier checks use

```bash
python -B -m scripts.report_sec_publisher_times --save
python -B -m scripts.report_sec_other_exhibits --save
python -B -m scripts.report_sec_annual_links --save
python -B -m scripts.capture_sec_annual_links
python -B -m scripts.report_sec_annual_terms --save
python -B -m scripts.report_sec_release_revisions --save
python -B -m scripts.report_sec_release_window --save
python -B -m scripts.report_sec_cutoff_margins --archived --save
python -B -m scripts.report_sec_filing_day --archived --save
```

### Archived news and actual observation

The [news comparison](../../docs/research/us-news-cutoff-results-20261227.md)
uses both acceptance and the original distribution minute. None
of the 38 joint cases has an earlier issuer-only article with
all three textual markers. Keep literal mentions separate from
actual estimates. The [receipt comparison](../../docs/research/us-observed-clocks-results-20261227.md)
reopens 827 documents on the quantitative computer and 203 queries
on the server. All are retrospective. Keep the timing allowance,
original trials, pilot scope and holdout unchanged.

Run `python -B -m scripts.report_sec_news_cutoff` and
`python -B -m scripts.report_sec_observed_clocks news` on the
development server. Run
`python -B -m scripts.report_sec_observed_clocks sec`
on Windows after the filing and original exhibit checks. Use the
deepstock Conda environment and local archives. No external call.

### Original exhibits and results headings

Use the [standalone attachment check](../../docs/research/us-exhibit-only-results-20261227.md)
before [primary identity and timing](../../docs/research/us-primary-issuer-results-20261227.md).
The attachment readings give 44 two-year EPS cases. In ten of 200
primary documents the registrants differ despite common context
identifiers. Two of these ten are in the 44. Of 37 signed and
confirmed cases, 35 have a matching timed distribution, with only
four possible current periodic filings. These are retrospective
controls. No later filing can screen an earlier case.

Separately replay the [14-session results check](../../docs/research/us-results-delivery-results-20261227.md).
The 152 live results headers include eight that precede the
archive decision. The shortest remaining interval at 09:00 is
114.085 seconds. The sample measures neither full document delivery
nor completed processing. Keep original rules and clocks fixed.
Use Windows, the deepstock Conda environment and retained originals.

```bash
python -B -m scripts.report_sec_exhibit_only --save
python -B -m scripts.report_sec_exhibit_alignment --save
python -B -m scripts.report_sec_primary_issuers --save
python -B -m scripts.report_sec_primary_issuers --recover-size --save
python -B -m scripts.report_sec_primary_windows --save
python -B -m scripts.report_sec_results_delivery
```

### Earlier EPS evidence without a current periodic filing

The [earlier-only check](../../docs/research/us-prior-only-results-20261227.md)
identifies all 37 comparable events independently of the current
10-Q or 10-K. The same 35 have timed distribution evidence. Keep
year-ago corroboration separate from current EPS accuracy and
both separate from actual delivery. Keep all 200 events in the
denominator. The [repeated-location check](../../docs/research/us-repeated-exhibits-results-20261227.md)
supports one further event only under the alternate diagnostic.
It stays outside the original 37. Reopen the pinned local files
on the quantitative host in the deepstock Conda environment.

```bash
python -B -m scripts.report_sec_repeated_exhibits --save
python -B -m scripts.report_sec_repeat_check --save
python -B -m scripts.report_sec_prior_metadata --save
python -B -m scripts.report_sec_prior_readings --save
python -B -m scripts.report_sec_prior_control --save
```

The [timing replay](../../docs/research/us-exhibit-timing-results-20261227.md)
starts from bytes already on disk. The [attachment review](../../docs/research/us-attachment-checks-results-20261227.md)
checks 200 events and 263 exhibits. An independent empty-cell
diagnostic supported 13 extra durations. Keep index 28's four
differences, incomplete earlier originals and the original 37
matches separate. The 56 events with paired attachment cells
include cases without a confirmed earlier statement. These counts
do not measure operational delivery. On Windows, in Conda deepstock,
replay the archived results without repeating the timing study.

```bash
python -B -m scripts.report_sec_exhibit_timing --replay 437e69c22fe3a2185964ba372a4293750087eda2f06ca18d651bf954561fe7f1
python -B -m scripts.report_sec_attachment_losses
python -B -m scripts.report_sec_attachment_spacing
python -B -m scripts.report_sec_spacing_earlier
python -B -m scripts.report_sec_spacing_alignment
```

The [dated discrepancy review](../../docs/research/us-spacing-exceptions-results-20261227.md)
reconciles four EPS differences at index 28. At index 92 the
earlier 10-Q differs from the event. The July 2023 supplement
already documented both adjustments. Keep the separate 11-file
archive on Windows and do not fetch it again. Replay offline
under Conda deepstock. No change to the original selection or
clock evidence.

```bash
python -B -m scripts.report_sec_spacing_revision
python -B -m scripts.capture_sec_spacing_supplement
python -B -m scripts.report_sec_spacing_versions
python -B -m scripts.capture_sec_intervening
python -B -m scripts.capture_sec_intervening_exhibits
python -B -m scripts.report_sec_intervening_revision
```

The [SEC amendment calendar](../../docs/research/us-amendment-calendar-results-20261227.md)
keeps 183 current and 181 prior originals intact. Review all 200
events against the calendar and the three retained Item 4.02
primary receipts. Of eight leads across seven events, one later
notice overlaps the earlier 37, none the four timing overlaps.
Keep the 17 current blanks explicit and never use an annual filing
as a quarterly original. Replay on Windows in deepstock Conda.

```bash
python -B -m scripts.report_sec_amendment_calendar
python -B -m scripts.report_sec_nonreliance_context
```

The [separate 17 gaps](../../docs/research/us-missing-dates-results-20261227.md)
include four quarter ends with explicit primary dates. Three
10-Qs missed the cutoff and one was absent at the archive edge.
Keep the initial 17 gaps unchanged. The [notice check](../../docs/research/us-notice-calendar-results-20261227.md)
requires the original raw submission receipts. Do not infer the
absence of other forms from the filtered calendar. Four of ten
notices match a sample period, none among the 37 earlier checks.
Use these offline modules on the quantitative computer in order.
A fresh copy of the confirmed calendar requires `--save` on each
preceding step. No original receipt is replaced.

```bash
python -B -m scripts.report_sec_missing_dates
python -B -m scripts.report_sec_missing_matches
python -B -m scripts.report_sec_notice_calendar
```

The [independent markup review](../../docs/research/us-markup-rejections-results-20261227.md)
retained the 19 rejected durations. Nine quarterly or annual
displays at six events passed the limited layout test. Five
events passed both earlier-only and subsequent accounting checks.
Three have a second timed distribution page with both signed
years. The two candidate current periodic clocks belong to the
same issuer. Neither notice established the minute of its
linked table. No additional three-source observation. Keep
the existing 37, 35 and four distinct. An amended earlier
filing remains a veto at 55. The four offline checks follow in
order on the quantitative computer under deepstock Conda.

```bash
python -B -m scripts.report_sec_rejected_markup --save
python -B -m scripts.report_sec_markup_earlier --save
python -B -m scripts.report_sec_markup_alignment --save
python -B -m scripts.report_sec_markup_publication --save
```

The [single-role check](../../docs/research/us-incomplete-cells-results-20261227.md)
retains all 19 incomplete durations. The three supplementary
pairs have 18 matching numbers and their own timed distribution
pages. Two pass both accounting layers. The missing common table
at 149 remains a veto. No timely periodic input was added.
Run the following offline readers in order on the quantitative
computer in the deepstock environment.

```bash
python -B -m scripts.report_sec_incomplete_exhibits --save
python -B -m scripts.report_sec_incomplete_earlier --save
python -B -m scripts.report_sec_incomplete_alignment --save
python -B -m scripts.report_sec_incomplete_publication --save
```

A [separate common-stock check](../../docs/research/us-assuming-dilution-results-20261227.md)
requires exact positions, a single blank heading corner, both
quarterly roles and the full six-month controls. The 2023 earlier
register precedes the 2024 read. The later filing was accepted
2,330 seconds after the decision. Preserve the original veto and
timing results. Use the same offline archive and environment.

```bash
python -B -m scripts.report_sec_assuming_earlier --save
python -B -m scripts.report_sec_assuming_pair --save
```

### Reconcile the 200 current filing clocks

The [spacing pages](../../docs/research/us-spacing-publication-results-20261227.md)
add Intel while preserving the split signs on IFF. The
[repeated tables](../../docs/research/us-repeat-publication-results-20261227.md)
yield a single additional Jacobs case under a separate control.
The issuer PDF resolving the printed IFF losses has no release
minute. Never borrow a clock. The [event register](../../docs/research/us-joint-gaps-results-20261227.md)
keeps 17 unmapped and 143 late observations separate from the
40 possible periodic filings. Of those 40, 38 have a distribution
minute, four pass the original accounting and time controls,
one additional spacing case passes and one further case relies
on the repeated-table diagnostic. Across the 200 filings the
37 original and 16 supplementary accounting passes are disjoint.
Preserve arrival uncertainty, platform gaps, both trial failures,
A4 and the locked holdout. Offline in Conda deepstock on the
quantitative host, after the other original and supplementary
source registers, run these in order.

```bash
python -B -m scripts.report_sec_spacing_publication --save
python -B -m scripts.report_sec_repeat_publication --save
python -B -m scripts.report_sec_joint_gaps --save
```

### Timely periods and independent printed releases

The [timely statement study](../../docs/research/us-timely-results-20261227.md)
checks the 16 remaining duration failures in the original set
of 40. Seven physically legible comparisons give two additional
retrospective intersections. Keep Allegion (95) and CBRE (121)
distinct from the initial four, Intel and Jacobs. Source minute
and processing bounds cannot verify first arrival. Retain the
14-week exception, separate sign and heading issues, incomplete
publication and the earlier EPS correction. No new trial or
release of the holdout. Replay offline in order using the
quantitative computer's deepstock Conda environment.

```bash
python -B -m scripts.report_sec_timely_labels --save
python -B -m scripts.report_sec_timely_layouts --save
python -B -m scripts.report_sec_timely_earlier --save
python -B -m scripts.report_sec_timely_alignment --save
python -B -m scripts.report_sec_timely_publication --save
python -B -m scripts.report_sec_timely_exceptions --save
```

### Complete denominator and the ordinary news cross-check

The [timing reconciliation](../../docs/research/us-timely-reconciliation-results-20261227.md)
starts with all 200 events on the quantitative computer. Preserve
the disjoint 37, nine, five, two and three accounting decisions,
the 50 timed signed publications and the seven possible overlaps.
Keep Jacobs separate. The 32 local source readings for these
eight events were all late. Seven of the eight depend most on
the current periodic filing. Keep actual receipt evidence
separate from the published minute and SEC acceptance.

Run `python -B -m scripts.report_sec_timely_reconciliation --save`
there and `python -B -m scripts.report_sec_timely_news` on the
development server using each host's deepstock Conda environment.
The second uses only the 203 earlier Massive responses and
verifies the original release boundaries. Ninety-nine of 128
news articles were earlier than both publication clocks. Only
nine of these tag the issuer alone. None of the nine offers
both an EPS expression and a dollar figure. No estimate or
trade signal can be inferred. No free trial, paid feed, AI
call, credential change, event return or holdout access.

### Prior company guidance and quarterly accounting basis

The [previous earnings releases](../../docs/research/us-prior-outlook-results-20261227.md)
contain three quarter-specific revenue ranges and only one
explicit quarterly GAAP diluted EPS forecast. Keep the midpoint
condition, four annual-only cases, non-GAAP columns, separate
Jacobs classification and Apple absence. All eight retained
observations were after the 2024 decisions. These are first-party
forecasts under this definition. They do not establish consensus.
Do not apply the checks to the 32 earlier guidance labels.

Offline on the quantitative host with Conda deepstock, use
the four modules in this order. Preserve the current report,
its release, the prior forecast and actual receipt separately.

```bash
python -B -m scripts.report_sec_prior_outlook_calendar --save
python -B -m scripts.capture_sec_prior_outlook --save
python -B -m scripts.capture_sec_prior_releases --save
python -B -m scripts.report_sec_prior_outlook --save
```

### December 27 intervening company statements

The [interior window checks](../../docs/research/us-outlook-notices-results-20261227.md)
preserved all 29 notices. Eight stay outside the earlier
interval. Verify 17 current reports, five associated exhibits
and four earlier periodic filings on the quantitative computer.
Use the offline commands in the report, without `--fetch`.
The text includes Intel's historical reference, CBRE's 2027
run rate, CrowdStrike customer risks and Apple's tax charge.
No matching quarterly guide revision in the reviewed text.
Nor is current validity established. Keep the repeat separate
and every historical delivery unresolved. No replacement of
targets, scoring, current periodic data or market reaction.

### Issuer meetings and Nasdaq coverage

The [supplementary investor review](../../docs/research/us-investor-communications-results-20261227.md)
used nine issuer pages plus 35 Intel and 89 CrowdStrike slides.
On the quantitative machine use the two pinned readers and
`scripts.report_sec_investor_communications` with the existing
private root. Preserve the distinct date and horizon checks.
Neither deck supplies a new matching quarterly target. The
CrowdStrike revision refers to August 28. Event notices cannot
verify spoken commentary and no receipt proves timely delivery.
No new forecast, score or economic comparison.

[Operational gap G10](../../docs/research/us-halt-coverage-plan-20261227.md)
uses the existing 14 closed pilot sessions and public exchange
references only. Preserve source identifiers and resumption
versions. No new collector, feed polling, signal, exposure
or historical event is implied.

### G10 operational halt comparison

The [14-session pilot](../../docs/research/us-halt-comparison-results-20261227.md)
verified 13,154 retained receipts. The three market comparisons
have 94 strict keys out of 138 historical NYSE keys at displayed
second precision. Another 30 are diagnostics under alternative
symbol conventions. Among the 89 strict explicit resumption
times, the warning arrived inside the interval 88 times, while
all 89 matching trade schedules arrived after that stated time.
Full feed polling cannot prove complete warning coverage or
timely resumption. Use the [state check](../../docs/research/us-halt-warning-plan-20261227.md)
only on operational logs. Reproduce offline on the quantitative
computer in Conda deepstock with these modules.

```bash
python -B -m scripts.report_us_halt_replay --save
python -B -m scripts.report_us_halt_coverage --save
python -B -m scripts.report_us_halt_timing --save
```

### Halt versions at the pilot clocks

Reproduce [warning states](../../docs/research/us-halt-warning-results-20261227.md)
after the frozen replay and comparison above. Use the quantitative
computer and Conda deepstock. The first command reads all retained
responses without relying on subsequent changes in the live
database. The second verifies each latest strictly earlier
version and its presence in the preceding good poll. Do not
backfill a reason, extend a missing end or infer resumption from
disappearance. Limit the [receipt comparison](../../docs/research/us-feed-clocks-plan-20261227.md)
to these operational dates.

```bash
python -B -m scripts.report_us_halt_presence --save
python -B -m scripts.report_us_halt_warning --save
```

### Earlier SEC feed and Nasdaq receipts

Read [the closed pilot](../../docs/research/us-feed-clocks-results-20261227.md).
Distinguish a stale earlier receipt from an either-side
coverage measurement. Keep the December 24 EDGAR holiday and
stock exchange early close. Never use a missing finish time
to infer a currently running task. Preserve the original
A4 result, the two failed evaluations and the historical seal.
The [separate missed observations](../../docs/research/us-feed-redundancy-plan-20261227.md)
are for reliability diagnostics only.

On the quantitative computer under Conda deepstock, use the
retained read-only stores and checked capture versions.

```bash
python -B -m scripts.report_us_feed_polls --save --progress
python -B -m scripts.report_us_feed_clocks --save --progress
```

### Earlier broadcasts and multiple registrants

Read [the two loss scenarios](../../docs/research/us-feed-redundancy-results-20261228.md)
without inferring live item parsing or future service levels.
Compare accession and CIK counts in the
[separate header check](../../docs/research/us-feed-issuers-plan-20261228.md).
Use the quantitative computer in Conda deepstock.

```bash
python -B -m scripts.report_us_feed_registrants --save --progress
python -B -m scripts.report_us_feed_redundancy --save --progress
```

### Original index and CIK membership

Verify the [original feed and issuer rows](../../docs/research/us-feed-issuers-results-20261228.md)
in the closed pilot. Use the retained header and event parties,
without changing the historical security map or mapping a shared
accession to one stock. Keep event grouping separate.

```bash
python -B -m scripts.report_us_feed_issuers --save --progress
```

### SEC amendment links and first-event groups

Use [the original decisions](../../docs/research/us-live-groups-results-20261228.md)
with the archived header bytes in the closed pilot. Recheck first
events and parent links offline on the quantitative computer.

```bash
python -B -m scripts.report_us_live_groups --save --progress
```

Keep the [boundary checks](../../docs/research/us-live-amendments-plan-20261228.md)
separate. Never promote a partial or replayed original to a
previously observed header.

### SEC original citations

Use [the closed amendment check](../../docs/research/us-live-amendments-results-20261228.md)
offline in Conda deepstock on the quantitative computer.

```bash
python -B -m scripts.report_us_live_amendments --save
python -B -m scripts.capture_us_live_amendments --save
python -B -m scripts.report_us_amendment_references --save
```

The 45 primary responses are present. Keep their real receipt
times and prior header decisions. The [original filing plan](../../docs/research/us-live-filing-checks-plan-20261228.md)
fixes eleven operating candidates. Do not open the historical sample.

### SEC parent document checks and H2 source review

Replay the [operating pair checks](../../docs/research/us-live-filing-checks-results-20261228.md)
offline on the quantitative computer in Conda deepstock.

```bash
python -B -m scripts.report_us_pilot_originals --save
python -B -m scripts.report_us_pilot_pairs --save
```

Preserve the one exclusion. Do not open a matching historical
file or assign a single parent to a multiple reference. Follow
the separate [H2 source plan](../../docs/research/us-departure-source-plan-20261228.md)
on development records only. No new performance trial.

### 2024 H2 source comparison

Reproduce the [fixed sample](../../docs/research/us-departure-source-scope-20261228.md)
on the quantitative computer and the [offline inventory](../../docs/research/us-departure-source-preflight-20261228.md)
on the existing licensed server in Conda deepstock.

```bash
python -B -m scripts.report_us_departure_sample --save
python -B -m scripts.capture_us_departure_sources --inventory
```

Keep the 117 local SEC observations separate from provider
labels. Preserve the 348 earlier responses and the request
boundaries. No reclassification or historical performance test.

### H2 passage verification

Use the [source comparison](../../docs/research/us-departure-source-results-20261228.md)
and [whole-passage protocol](../../docs/research/us-departure-passage-plan-20261228.md).
Use Conda deepstock. Run the first two commands on the licensed
server and the last command on the original quantitative host.
Offline only. Keep all previous receipts and local classifications.

```bash
python -B -m scripts.capture_us_departure_sources --save
python -B -m scripts.report_us_departure_extracts --save
python -B -m scripts.report_us_departure_passages --save
```

Do not equate a located passage with a role-specific departure.
Follow the [heading check](../../docs/research/us-departure-coverage-plan-20261228.md)
without changing extraction or any decisions.

### Heading sensitivity and citation limits

The [heading diagnostic](../../docs/research/us-departure-coverage-results-20261228.md)
uses the existing licensed host for the first command and the
quantitative host for the second. Use Conda deepstock. Keep the
same archived replies, bound comparison keys and original text.

```bash
python -B -m scripts.report_us_departure_headings --save
python -B -m scripts.report_us_departure_alignment --save
```

The filing pilot remains a separate observed-time exercise.
No revision to H2 or the historical text rules.

### Explicit omissions in 2024 supporting texts

Keep the 91 unmatched complete passages and the 125 original
section matches. Use the [omissions plan](../../docs/research/us-departure-omissions-plan-20261228.md)
only on the existing 117 filings. Keep all tags and original
reviews local. Retain the M3 decisions and the sealed sample.

### Whole citations and literal interruptions

Use the [original 228 complete citations](../../docs/research/us-departure-omissions-results-20261228.md).
Of 26 with internal markers, six have short pieces. Of the
remaining 20, 16 have uniquely located pieces in order within
the SEC section and one only in the body. Leave 91 complete
passages unmatched. No changed event, pilot or holdout.

### Earlier operating citations

Use the [frozen citation dates](../../docs/research/us-live-lookback-plan-20261228.md)
to test possible index coverage before startup. Count multiple
parents explicitly and keep closed dates unresolved. No lookup
outside the operating archive or backdated linkage.

### Operating lookback and independent attachments

The [operating lookback](../../docs/research/us-live-lookback-results-20261228.md)
places 32 of the 36 remaining forms within 207 prior index
dates at startup. Three lack an explicit date and one has
a closed date. Verify every candidate before any link decision.
The [2024 exhibit inventory](../../docs/research/us-departure-exhibits-plan-20261228.md)
is a separate source examination. Keep H2 and H3 closed.

### Possible public attachments and historical symbols

The [original primary inventory](../../docs/research/us-departure-exhibits-results-20261228.md)
finds labelled attachments on 64 of 117 retained H2 filings.
Keep 108 with ticker evidence and the nine missing cases.
Perform the [two archive preflight checks](../../docs/research/us-departure-channel-scope-20261228.md)
before any new request. Use the canonical archive digest for
the operating lookback. Neither decision changes the pilot.

### Original Exhibit 99 evidence

[Sixty-seven original attachments](../../docs/research/us-departure-exhibit-receipts-20261228.md)
cover 64 of the 117 retained observations. Reuse the one
matching prior outlook exhibit. Keep SEC acceptance and
retrieval clocks separate from the publisher and receipt
times in [ordinary news](../../docs/research/us-departure-news-windows-20261228.md).
Preserve the 53 filings without labelled links and all
nine without a usable symbol. No event or return inference.

### What a second SEC document corroborates

[The original grammar](../../docs/research/us-departure-issuer-language-results-20261228.md)
links a direct exit to the same office on five filings in
both the original Item 5.02 and an Exhibit 99. One pair
includes the same literal full name and office. Two of
the five have planning terms in the exhibit. Retain all
117 filings and the original 2024 failure. Keep publisher
times, acceptance and later collection times separate.

### The reach of ordinary news

The original [news inventory](../../docs/research/us-departure-news-results-20261228.md)
has 537 filing and article pairs across 82 of 117 original
records. Of these 82, 75 have an earlier timestamp. Only
three have a role and a departure in the same description.
Keep the 35 missing filings. Compare [whole fields](../../docs/research/us-departure-news-reuse-plan-20261228.md)
by accession and retain both direct grammar and source limits.

### Check whether an earlier title adds a distinct source

The [full-field check](../../docs/research/us-departure-news-reuse-results-20261228.md)
verified 1,007 distinct whole-field questions with five
exact wire titles in corresponding exhibits. No primary
or description match. None of the three topic descriptions
with both terms is on a filing with direct grammar in
the primary or exhibits. Check the underlying literal
contexts before drawing any conclusion. No change in H2.

### Original departure language and earlier descriptions

On the quantitative computer use the [literal source check](../../docs/research/us-departure-literal-results-20261228.md)
and verify its compact receipt for the server. Run the join
there. Both commands are offline in Conda deepstock.

```bash
python -B -m scripts.us_h2_literal_context --save
python -B -m scripts.report_us_h2_literal_news --save
```

Only 25 of 117 sections contain both an office and an exit
within a line-sensitive span. Joining lines gives 29. Do
not use either as a replacement rule. Follow the [disclosure
review](../../docs/research/us-departure-disclosure-role-plan-20261228.md)
with the same public and licensed records. Keep all missing
sources and individual categories local.

### Original disclosure support

Verify the original public location receipt on the
quantitative computer and use the [local classification join](../../docs/research/us-departure-disclosure-role-results-20261228.md)
on the licensed server in Conda deepstock.

```bash
python -B -m scripts.report_us_h2_disclosure_roles --save
```

Keep all 230 row uses and 228 distinct same-filing
questions. Apply the [original position protocol](../../docs/research/us-departure-quote-positions-plan-20261228.md)
before interpreting punctuation. Never use taxonomy as
the original event, an outcome or trading authority.

### Compare original quote boundaries

On the quantitative computer verify the [original positions](../../docs/research/us-departure-quote-positions-results-20261228.md)
with `python -B -m scripts.us_h2_quote_positions --save`.
Recheck only the ordered evidence on the server with
`python -B -m scripts.report_us_h2_quote_positions --save`.
Use Conda deepstock. Keep all 91 missing matches, 12
other-body matches, native punctuation and duplicate uses.
Apply the [attached-name controls](../../docs/research/us-departure-quote-names-plan-20261228.md)
locally without resolving identities or evaluating returns.

### Within-quote name evidence

Use the [original role comparison](../../docs/research/us-departure-quote-names-results-20261228.md)
in Conda deepstock on the quantitative computer and
development server respectively. Retain the approved
data boundaries and original dates.

```bash
python -B -m scripts.us_h2_quote_grammar --save
python -B -m scripts.report_us_h2_quote_grammar --save
```

Only the [employer wording review](../../docs/research/us-departure-quote-owner-plan-20261228.md)
follows from this measurement. Keep all 117 records
and H2's prior finding.

### Employers and effective phrases

Reopen the [original quote readings](../../docs/research/us-departure-quote-owner-results-20261228.md)
on the quantitative computer and server respectively
in the deepstock Conda environment.

```bash
python -B -m scripts.us_h2_quote_owner --save
python -B -m scripts.report_us_h2_quote_owner --save
```

Preserve attached and surrounding references separately.
Use the [date review](../../docs/research/us-departure-expression-date-plan-20261228.md)
without changing original H2 records, rule, dates or trials.

### Explicit dates and contingent succession

The [date audit](../../docs/research/us-departure-expression-date-results-20261228.md)
keeps two explicit future dates, one fiscal reference,
one time bound and two earlier mentions in the seven
direct uses. Count an exhibit in the same filing as
same-source support only. In Conda deepstock run
`python -B -m scripts.us_h2_expression_dates --save`
on the quantitative computer. Verify the compact packet
on the server using
`python -B -m scripts.report_us_h2_expression_dates --save`.
Keep report, filing and event dates distinct. Preserve
the original classifications and two incomplete evaluations.

### Subsequent original evidence

The [90-day review](../../docs/research/us-departure-later-evidence-results-20261228.md)
reopens all 69 distinct later Item 5.02 originals
inside the development cutoff. Link by CIK and date
for evidence only. Count 72 uses for 51 origins.
Both direct dates fall outside their observed periods.
Role matches and appointments do not confirm an exit.
Keep same-day items and amendments apart and retain
all existing labels, cutoffs and eligibility decisions.

### Seven development amendment primaries

Read the [reference comparison](../../docs/research/us-departure-references-results-20261228.md).
Keep 70 distinct original documents, seven amendments
on six origins and all 117 original windows. All seven
cover forms are 8-K/A but only two amendment flags are
true. One same-day candidate has a competing original.
Preserve each link with its own source key, including
two for one origin. None touches the seven direct CFO
uses. Keep the two attached dates censored and leave
the 2025 and 2026 holdout closed.

### Competing development reports

Use the [all-original review](../../docs/research/us-amendment-candidates-results-20261228.md).
Count earlier acceptances across every original 8-K before
restricting to Item 5.02. Keep the exploratory grammar,
the narrow check, the different earlier report and the
unconfirmed link distinct. No reclassification or new test.

### Retained primary sections

The [paired text review](../../docs/research/us-amendment-primary-pairs-results-20261228.md)
keeps the original and alternative on the same date path.
Repeated passages are longer on the initial association while
the explicit date identifies a different earlier primary.
Neither pattern certifies an executive exit or event date.

### H6 fiscal periods in the retained originals

The [fiscal comparison](../../docs/research/us-periodic-fiscal-results-20261228.md)
verifies all 364 original forms and the preceding section
index. Of 181 pairs 180 have a one-year increment and the
same designation. The [one conflict](../../docs/research/us-periodic-fiscal-check-results-20261228.md)
appears in the hidden year on the 2023 side. Do not replace
a fact or infer the period solely from a calendar year.
Use Windows and Conda deepstock after both original indexes.

```bash
python -B -m scripts.report_sec_periodic_fiscal --save
python -B -m scripts.report_sec_periodic_fiscal_check --save
```

### H6 annual references in quarterly risk sections

Of 263 original quarters, 122 [literal annual references](../../docs/research/us-periodic-risk-references-results-20261228.md)
identify 106 distinct earlier annual reports. Only five
of them are within the 364 originals. Keep the 20 absent
boundaries, separate filing and receipt clocks and avoid
assuming an unchanged statement incorporates the full risk
discussion. After the fiscal and navigation checks run
`python -B -m scripts.report_sec_periodic_risk_references --save`
under Conda deepstock on Windows. This command is offline.

### Earlier annual originals for the H6 references

The [annual inventory](../../docs/research/us-periodic-risk-annuals-results-20261228.md)
retains 101 new SEC originals plus the five already present.
Eight of the 106 have multiple registrants. The 56 two-sided
comparisons use the original quarterly citation rules.
Use only the local receipts after the citation register.
Under Conda deepstock on Windows run
`python -B -m scripts.capture_sec_periodic_risk_annuals --stage N --save`
for N equal to 1, 2 and 3. Keep observation times separate
from the historical filing timestamps.

### H6 annual risk excerpts and earlier fiscal periods

The [same-document navigation review](../../docs/research/us-periodic-annual-risk-text-results-20261228.md)
finds 103 long annual risk sections and 71 with corroborated
boundaries. The 56 two-sided quarterly references leave
20 pairs with single issuers, aligned labels and checked
navigation in all four forms. A [separate fiscal review](../../docs/research/us-periodic-annual-label-check-results-20261228.md)
traces five inconsistent quarterly links to three earlier
annual reports. Leave them as filed. Under Conda deepstock
on Windows after the annual inventory use these offline checks.

```bash
python -B -m scripts.report_sec_periodic_annual_risk_text --save
python -B -m scripts.report_sec_periodic_annual_label_check --save
```

### Original H6 annual landing points

The [native heading review](../../docs/research/us-periodic-annual-navigation-results-20261228.md)
reopens all 106 cited annuals. The 32 unconfirmed but
bounded cases have printed headings at both ends. Retain
three disputed Item 1B endings, three unbounded originals
and all earlier fiscal conflicts. No event promotion.
Offline on Windows in Conda deepstock run
`python -B -m scripts.report_sec_periodic_annual_navigation --save`.

### H6 repeated native Item 1A headings

The [three original filings](../../docs/research/us-periodic-annual-repeats-results-20261228.md)
have seven explicit continued headings in ADM and
thirteen following contents markers in each HIG annual.
Preserve every fragment and keep the exclusions.
Run `python -B -m scripts.report_sec_periodic_annual_repeats --save`
offline under Conda deepstock on Windows.

### H6 explicit page transitions

The [page declarations](../../docs/research/us-periodic-annual-pages-results-20261228.md)
separate 31 of 33 adjacent repeated headings. Both
other pairs are on one page with zero intervening
words. Do not extract a terminal fragment as a complete
section. On the quantitative computer under Conda deepstock
run `python -B -m scripts.report_sec_periodic_annual_pages --save`.

### H6 annual references and the earlier results clock

The [cross-check](../../docs/research/us-periodic-joint-clocks-results-20261228.md)
retains all 200 events. Of 56 with both annual references,
ten can meet the earlier periodic timing bound. Four of
20 with combined documentary support are among them,
including one single-display H4 overlap. All three
earlier public candidates have later filing days.
Keep the filing event and any 8-K use separate.
Windows in Conda deepstock, offline only
`python -B -m scripts.report_sec_periodic_joint_clocks --save`.

### Public release and periodic timing across all 200 events

The [complete release time comparison](../../docs/research/us-periodic-public-bounds-results-20261228.md)
has 190 published minutes and 178 with current periodic
acceptance. All 20 combined cases have a public minute.
Three of four with possible timing are limited by the
periodic filing, one by overlapping clocks. Four earlier
public sessions in the full set include one with no
mapped period. Windows, Conda deepstock, offline
`python -B -m scripts.report_sec_periodic_public_bounds --save`.

### One coincident release minute

The [original forms and publication minute](../../docs/research/us-periodic-coincident-minute-results-20261228.md)
support five possible positions of the release around
the two SEC acceptances including equality. Keep the
strictly later local observations and original dates.
Offline, Windows Conda deepstock,
`python -B -m scripts.report_sec_periodic_coincident_minute --save`.
The 8-K decision is a cross-source diagnostic. H6 has
its own registered monthly horizon.

### Monthly bounds on the H6 source sample

Use the [frozen 2024 month-end calendar](../../docs/research/us-periodic-monthly-calendar-results-20261228.md)
separately from the earlier 8-K clock. The 132 of
181 pairs include 13 multi-registrant pairs and one
fiscal conflict. Of 20 combined cases, 16 meet the
monthly bound. None has on-time local receipts.
The initiating sample is selected from results events.
In Windows Conda deepstock replay offline with
`python -B -m scripts.report_sec_periodic_monthly_calendar --save`.

### Primary H6 passages at the monthly cutoff

The [original text replay](../../docs/research/us-periodic-monthly-evidence-results-20261228.md)
rechecked all 364 filings. The 118 same-month matches
have 49 linked MD&A, 26 linked risk and 19 with both.
Sixteen of 19 are annual pairs. Separate direct wording
from annual references. No receipts qualified at the time.
In Windows Conda deepstock on the original input use
`python -B -m scripts.report_sec_periodic_monthly_evidence --rebuild --save`.
Measure the selection effect of starting with results
8-K events before extending any interpretation.

### 2024 issuer-level submission inventory

Of 687 original reports in the [metadata review](../../docs/research/us-periodic-issuer-inventory-results-20261228.md)
683 have one earlier candidate. The 502 additional
metadata pairs remain separate. Check all prior
receipt collections for reuse before any further
requests. Preserve the 174-issuer selection and
the original results-month comparison. Offline in
Windows Conda deepstock replay
`python -B -m scripts.report_sec_periodic_issuer_inventory --save`.

### Exact receipt reuse before expanding H6

In Windows Conda deepstock replay the
[ten-store inventory](../../docs/research/us-periodic-receipt-inventory-results-20261228.md)
using `python -B -m scripts.report_sec_periodic_receipt_inventory --save`.
All 461 local originals passed. The 38 additional
complete comparisons include 37 annuals. A further
21 lack one file each. Review fiscal identity before
considering additional acquisitions in the pre-existing
collection window. Do not infer timely delivery from the
newer archive. Keep the historical inventory fixed.

### Section coverage of the additional original pairs

In Windows Conda deepstock replay [the additional
comparisons](../../docs/research/us-periodic-reused-pairs-results-20261228.md)
with `python -B -m scripts.report_sec_periodic_reused_pairs --save`.
Separate annual and quarterly evidence. The 21 held
single sides are sole-registrant originals with common
facts. Check duplicates and collector state before
accessing any missing file. Keep two fiscal conflicts.

### First 21 missing counterpart originals

Replay the [three retained stages](../../docs/research/us-periodic-one-sided-results-20261228.md)
in Windows Conda deepstock using
`python -B -m scripts.capture_sec_periodic_one_sided --stage 3 --save`
or the earlier prefixes with 1 or 2. Each CLI is offline.
All 21 have common fiscal facts and one registrant on
both sides. Eight have both linked sections, all annual.
Leave this queue closed. Verify the two earlier annual
year conflicts before considering another collection.

### Hidden fiscal years on additional 10-K pairs

Run [the original-year check](../../docs/research/us-periodic-annual-conflicts-results-20261228.md)
offline using Windows Conda deepstock with
`python -B -m scripts.report_sec_periodic_annual_conflicts --save`.
LH has a two-year jump and WTW has a zero step. All four
covers and annual issuer contexts agree with calendar
year-end. Preserve both observations and all original
year labels. Keep the Monolithic Power exception separate.

### Periodic filings outside linked issuers

Replay the [historical identity check](../../docs/research/us-periodic-other-issuers-results-20261228.md)
on Windows in Conda deepstock using
`python -B -m scripts.report_sec_periodic_other_issuers --save`.
The 61 missing unique comparisons exclude the expired
Pioneer mapping. Preserve other excluded classes and
the 372 missing unique pairs at linked issuers.

### Complete pairs on the 17 other issuers

For the [61 new comparisons](../../docs/research/us-periodic-other-originals-results-20261228.md)
use Windows Conda deepstock. Replay offline with
`python -B -m scripts.capture_sec_periodic_other_issuers --stage 4 --save`.
The 2, 4 and 64 original prefixes use stages 1, 2 and 3.
Do not request any original again. Retain separate fiscal,
sole-registrant and section counts.

### SEC DEI 2021 and quarterly risk sections

Use [the additional issuer comparison](../../docs/research/us-periodic-other-coverage-results-20261228.md)
on Windows in Conda deepstock with
`python -B -m scripts.report_sec_periodic_other_coverage --save`.
The June 2023 EA tag remains disputed. The December 2022
tag resolves on an older namespace. The standard replay
continues to reproduce its original coverage. Preserve
all quarterly headings and individual navigation results.

### Quarterly return links

Use [the local heading comparison](../../docs/research/us-periodic-quarterly-boundaries-results-20261228.md)
only after verifying the additional primary and fiscal
records. In Windows Conda deepstock run
`python -B -m scripts.report_sec_periodic_quarterly_boundaries --save`.
Retain both navigation readings. Leave the fiscal
exception, multi-registrant filings and unverified captions
separate from a single-document heading gain.

### Quarterly paired comparisons

The [matched quarterly report](../../docs/research/us-periodic-quarterly-pairs-results-20261228.md)
compares old and revised risk links with identical
timing, fiscal and identity checks. Use Windows Conda
deepstock with `python -B -m scripts.report_sec_periodic_quarterly_pairs --save`.
Separate the 11 amendments from all original versions.
Only three issuers provide any of the four joint pairs.

### Additional original reports of the represented issuers

Reconcile the [441 remaining records](../../docs/research/us-periodic-linked-coverage-results-20261228.md)
on Windows in Conda deepstock with
`python -B -m scripts.report_sec_periodic_linked_coverage --save`.
The 372 selected pairs exclude repeats of an existing
primary and are clustered in 152 issuers. Preserve
all 69 exclusions. Do not infer independence or text
availability from distinct URLs.

### Original filings of the 152 represented issuers

Verify the [complete primary receipts](../../docs/research/us-periodic-linked-originals-results-20261228.md)
on Windows in Conda deepstock with
`python -B -m scripts.capture_sec_periodic_linked_originals --stage 5 --save`.
The entry point is offline. The serial capture has
finished, including a verified pause at 703 documents
for the first Nasdaq scheduler check. Never reconstruct
the 372 pairs from file order or text availability.

### Original pair review for represented issuers

Use [the offline pair check](../../docs/research/us-periodic-linked-pairs-results-20261228.md)
on Windows under Conda deepstock with
`python -B -m scripts.report_sec_periodic_linked_pairs --save`.
A moved destination without an ending stays unbounded.
Compare the 323 quarterly pairs to the full 514-row
inventory before describing coverage. Retain all
amendment references and all fiscal conflicts.

### Combined 2024 quarterly inventory

Use [the quarterly reconciliation](../../docs/research/us-periodic-complete-quarters-results-20261228.md)
on the quantitative host with Conda deepstock using
`python -B -m scripts.report_sec_periodic_complete_quarters --save`.
Reproduce 502 pairs in 168 issuers, including the one
multi-class case from an earlier comparison. Keep
all three missing partners and nine absent pairs.
Count earlier amendments before interpreting coverage.
Do not transfer quarterly assumptions to annuals.

### Annual comparisons in the original 2024 roster

In Conda deepstock on Windows run
`python -B -m scripts.report_sec_periodic_complete_years --save`.
The [full annual comparison](../../docs/research/us-periodic-complete-years-results-20261228.md)
checks 343 originals, including a single unmatched year.
Do not use the quarterly correction on annuals. Two earlier
amendments have distinct receipt keys. Check their scope
before interpreting a comparison.

### Count SEC issuer overlap once

Use [the annual and quarterly comparison](../../docs/research/us-periodic-issuer-comparisons-results-20261228.md)
for the original 174-issuer cohort. The former annual and
quarterly totals overlap at two companies when both long
passages are required. All seven earlier amendments need
their original acceptance clocks. In Conda deepstock on
Windows run the offline verification
`python -B -m scripts.report_sec_periodic_issuer_comparisons --save`.

## Owner decisions (2026-12-08)

1. Use the historical SEC EDGAR archive with a conservative publication delay
   and strict point-in-time controls.
2. Limit the initial study to historical S&P 500 constituents.
3. Initial AI analysis budget: USD 100.
4. Use the free Kenneth French factors and the Loughran-McDonald dictionary.
5. Prioritise filings published after the AI model's training cutoff for
   independent validation; anonymisation cannot fully remove leakage.
6. Week 6 and week 11 stopping rules unchanged.

Still open: whether deployability is judged on long-only/avoid versions
(proposed), the target metric, and the capital used for capacity checks.

## Preregistration

The hypotheses H1-H7, variant budgets (at most 4 each), Stage 1 and holdout
pass rules, multiple-testing control (Holm across the primary family at 0.05
with t >= 3; Benjamini-Hochberg q = 0.10 for secondary and AI variants;
deflated Sharpe from the ledger trial count), nulls, costs and stop rules are
frozen in the policy file. The commit that adds this document and the policy
is the preregistration: no event return was computed before it.
Policy file SHA-256 at preregistration (commit `8388880`):
`79d4210b2bdead8df836dbd0df00dfe288af23960c324c5490c1426d628fb457`.

Amendment A0 (2026-12-08, owner review of `8388880`, before any data was
downloaded or any return computed): adds data-completeness, live-lag,
crosswalk, SEC fair-access, calendar-time book and one-shot ledger rules.
Hypotheses, the USD 100 AI budget and the week 6 and week 11 stop rules are
unchanged. Policy file SHA-256 after A0:
`ff933886d3606454c32e914ac73bb1cb4276dc2e35e0bb81c9cc08fbd8f623f2`.
Amendment A1 (2026-12-09, before any historical event, filing text or return
was computed): adds the `m3` section that pins the week-6 kill-test
definitions: per-hypothesis selection on trigger items (a multi-item filing
can count for several hypotheses, one event per symbol and decision
session), the H2 rule baseline (`sec_events/rules.py`), the H3 EAR window and
embargoed expanding decile breakpoints, the documents stage, a 5% calendar
book slot, the short-side cost hurdle, and Holm over the full H1-H7 family
with untested members at p = 1. After the owner review of `0b9d3c6` (still
before any data) A1 also confines every real and placebo trade, and H3's
reaction window, to the development window (prices are cut at 2024-12-31),
and limits the H2 rule to the Item 5.02 section, reporting an absent or
unparseable section as missing evidence. Hypotheses, variant budgets, the USD 100 AI
budget and the week 6 and week 11 stop rules are unchanged. Policy file
SHA-256 after A1:
`892c8a8db9a4dc9cfd688293bf5d5831375bffba8b025dbfaaf40f90f3c2c106`.
Amendment A4 (recorded 2026-12-12 as a proposal, before any historical event
file, filing-text analysis or return) is in
`config/us_sec_event_lag_calibration_a4.json`. It restricts the live-lag
calibration sample to filings accepted at or after the first successful live
feed poll, adds the replayed header lag, takes discovery from
`first_observation`, and stops `events` when the calibrated lag exceeds 120
minutes. The policy hash is unchanged; the A4 file hash is written into the
events audit and every M3 ledger row's `data_versions`.

### A4 approval procedure

1. **Proposal commit.** Adds the A4 config alone, with
   `status: proposed_pending_owner_approval`, `owner_approval: null` and
   `wording_sha256` (SHA-256 of the wording entries joined by `\n`).
2. **Implementation commit(s).** Add the A4 code (`sec_events/replay.py` and
   the related changes). They must not touch the A4 config. A pending
   proposal is never edited: a wording or evidence change means a new
   proposal file and a new review, not an edit.
3. **Owner approval.** The owner approves the exact wording in writing,
   citing `wording_sha256`. Codex verifies the written instruction and
   makes one approval-only commit that changes
   `status` to `approved_by_owner` and sets `owner_approval` to
   `{"date": "<ISO date>", "approved_by": "owner", "reference": "<where the
   written approval is>"}`, and nothing else.
4. **Enforcement.** `build_sec_event_history events` refuses unless, in full
   (non-shallow) Git history up to HEAD:
   - exactly two commits touch the A4 config: the proposal, which added it
     alone, and the approval, which is the latest, has one parent and changes
     only that file;
   - the approval's parent config equals the proposal config, and the
     approved config differs from the proposal only in `status` and
     `owner_approval` (same field set);
   - `wording_sha256` matches the wording recomputed at both the proposal and
     the approval;
   - the implementation was added after the proposal and is in the
     approval's parent, and the proposal is an ancestor of the approval;
   - `approved_by` is `owner`, with a reference and an ISO date on or after
     `recorded`; the working-tree file is tracked and equals HEAD.
5. **Then** run `replay` and `events` on the run day, and M3 only after the
   events audit shows the approved A4, a false stop flag and the replay
   summary.
6. **Node independence.** The A4 checks give the same result on every node
   without `PYTHONUTF8` or `core.autocrlf` settings
   (`src/deepstock/research/provenance.py`). Git output is read as bytes and
   decoded as strict UTF-8, never with the locale default (GBK on Windows).
   The A4 config is parsed and hashed from the committed Git blob; the
   working tree must equal it up to CRLF. `run_sec_event_study` hashes the
   policy and the A4 file over LF-normalised bytes, so `policy_sha256` and
   `lag_amendment_a4` equal the server values on a CRLF checkout.
   `.gitattributes` pins `config/*.json` to LF. A3 ticker records written on
   a CRLF checkout before the pin stay valid: the check accepts the LF or the
   CRLF hash of the same committed text, and new records use the LF hash.

Any change needs a written amendment before the affected data are seen and a
new ledger amendment id; editing v1 in place is not allowed.

## Research kit (`src/deepstock/research/`)

| Module | Purpose |
| --- | --- |
| `eventstudy.py` | Open(t)-to-close(t+hold-1) TR returns, shrunk 60-session beta ending t-1, v1 cost tiers (base about 20 bp, stress about 45 bp, large gap 50 bp entry), short borrow, explicit statuses (`unpriceable_entry`, `beta_insufficient`, `horizon_incomplete`, `no_price_history`), delisting truncation with adverse 30% terminal stress |
| `stats.py` | Cluster-robust means (by decision session), OLS with Newey-West or clustered errors, Holm, Benjamini-Hochberg, deflated Sharpe, minimum detectable effect, fold sign share, top-1% trim test |
| `nulls.py` | Pseudo-event dates (±250 sessions, ±10-session guard around same-family events) and size-matched random firms |
| `calendar_time.py` | Equal-weight calendar-time portfolios of open positions and factor alpha |
| `gates.py` | Stage 1 criteria, Holm family gate, one-shot holdout gate |
| `ledger.py` | Append-only hash-chained trial ledger with per-hypothesis variant budgets |
| `pit.py` | Leakage guards: availability before cutoff, outcome prices not before entry, PIT membership |
| `factors.py` | Kenneth French daily factor parser (decimals) |
| `lexicon.py` | Loughran-McDonald categories as of the event year, tone |

Validation (`tests/test_research_kit.py`): recovery of an injected 0.5%
effect on about 2,000 synthetic events, false-positive rate near 5%, Holm/BH
reference values, ledger tamper and budget refusal, leakage guards failing on
a deliberately leaked fixture. Reproducing the recorded Granville null p and
SPY mean-reversion result needs the Windows ledgers and is a separate check.

## Historical data build (Windows)

All stages use the gated `SecClient` at 2 requests/second with the existing
SEC contact; responses are captured before parsing. Output root
`artifacts/research/us_sec_event_history/` (ignored by Git).

```text
D:\workspace\conda-envs\deepstock\python.exe -m scripts.export_norgate_security_master --membership-capture <S&P 500 effective capture> --output artifacts\research\us_sec_event_history\security-master.csv
D:\workspace\conda-envs\deepstock\python.exe -m scripts.build_sec_event_history index --start 2014-01-02 --end 2026-12-07
D:\workspace\conda-envs\deepstock\python.exe -m scripts.build_sec_event_history crosswalk --security-master artifacts\research\us_sec_event_history\security-master.csv --membership-capture <capture>
D:\workspace\conda-envs\deepstock\python.exe -m scripts.build_sec_event_history submissions
D:\workspace\conda-envs\deepstock\python.exe -m scripts.build_sec_event_history crosswalk --security-master ... --membership-capture <capture>
D:\workspace\conda-envs\deepstock\python.exe -m scripts.build_sec_event_history calibrate
D:\workspace\conda-envs\deepstock\python.exe -m scripts.build_sec_event_history check-live --live-root artifacts\us_sec_events
D:\workspace\conda-envs\deepstock\python.exe -m scripts.build_sec_event_history documents
D:\workspace\conda-envs\deepstock\python.exe -m scripts.download_norgate_stock_ohlc_inventory --membership-dir <capture> --output-dir artifacts\research\us_sec_event_history\stock-inventory-20261207
D:\workspace\conda-envs\deepstock\python.exe -m scripts.export_norgate_benchmarks --start 2013-01-02 --end 2026-12-07 --output-dir artifacts\research\us_sec_event_history\benchmarks-20261207
D:\workspace\conda-envs\deepstock\python.exe -m scripts.build_sec_event_history replay --live-root artifacts\us_sec_events
D:\workspace\conda-envs\deepstock\python.exe -m scripts.build_sec_event_history events --live-root artifacts\us_sec_events --membership-capture <capture> --replay-record <record printed by replay> --replay-sha256 <sha256 printed by replay>
D:\workspace\conda-envs\deepstock\python.exe -m scripts.fetch_french_factors
```

`documents` fetches the primary document of each original 8-K with Item
4.02, 5.02 or 2.06 accepted from 2014-10-01 (about 2 hours at 2 requests per
second for the S&P 500 set), stores the text as filed, and is resumable; H2
is not run while its manifest is incomplete. Recheck at least ten complete
live sessions on the run day. Read both existing pilot databases in SQLite
read-only mode. Index only a process-private snapshot for A4 calibration.
The December 24 preflight counted 13 complete sessions through December 23.
Preflight output cannot replace the same-commit replay and its receipt.

### December 24 power decision

Apply [the pre-return classification](../../docs/research/sec-power-decision-20261224.md)
before evaluating outcomes. H1 and H5 are descriptive only. H2 and H3 require
adequate final counts on the locked development window. A partial run cannot
issue a formal week-6 decision. No holdout or expanded universe is authorized.

The [verified development run](../../docs/research/sec-m3-development-20261224.md)
at `b93b656` recorded two Stage 1 rows. Both H2 and H3 failed their
individual checks. The formal four-evaluation review remains incomplete.
Preserve both trials and the original report. Do not rerun, tune, invert
directions or open the holdout. The H3 source key includes the historical
label `upper_bound`. Its 20% estimate cannot cap selections against
expanding, embargoed historical deciles.

The [calendar review](../../docs/research/sec-edgar-calendar-20261225.md)
found two development timestamps that differ under the documented EDGAR
closures. Neither filing appears in the selected H2 or H3 files. One H2
control window has different eligible dates. Keep the original run and
its timing caveat together. The read-only `scripts.audit_sec_event_calendar`
checks identifiers and dates against the pinned files without any draws.

## M3 week-6 kill tests (Windows)

```text
D:\workspace\conda-envs\deepstock\python.exe -m scripts.run_sec_event_study --events artifacts\research\us_sec_event_history\events-lag<N>.csv.gz --prices artifacts\research\us_sec_event_history\stock-inventory-20261207 --benchmarks artifacts\research\us_sec_event_history\benchmarks-20261207 --factors artifacts\research\factors\french-20261208T150701Z\factors_daily.csv
```

The runner admits the stock inventory under this study's registered rules.
It requires the frozen `captured_inventory_not_backtest_input` status, the
`required_scope_observed` membership status, zero inventory failures, every
ready price file, and the same membership capture version and source range as
the gated events audit. The generic `backtest_admitted=false` summary flag is
retained as evidence and does not override this study-specific admission.

Each hypothesis report includes the share of priced events whose holding
period was truncated by a terminal event. It reports the last-close stress
result and the adverse terminal-haircut stress result at the same cost tier.
The registered 2% threshold is strict: a share above 2% sets `report_both`.
The terminal report is stored in the evaluation, trial-ledger result and
Markdown report. This implements the existing plan rule and does not change
the policy hash, hypotheses, costs, horizon or gates.

`scripts/run_sec_event_study.py` with `sec_events/study.py` evaluates the
primary variant `v1_horizon` of H1 (Item 4.02, short), H2 (Item 5.02 abrupt
CEO/CFO departure per the rule baseline, short), H3 (Item 2.02 EAR top/bottom
decile, entry two sessions after the decision session) and H5 (Item 2.06,
short) on development-window events only; any later row aborts the run. Each
evaluation applies the Stage 1 criteria with 1,000 pseudo-event draws and the
calendar-time book's six-factor alpha (French Mkt-RF, SMB, HML, RMW, CMA,
MOM), appends one `stage1` row to the trial ledger (policy hash, input
hashes, clean code commit; uncommitted code is refused), and writes
`report.json`, `report.md` and per-event CSVs under
`artifacts/research/us_sec_event_history/m3-<UTC stamp>/`. A repeat run under
the same policy hash needs `--rerun-reason`, which is recorded. The week-6
decision applies Holm across H1-H7 (untested members count as p = 1); it is
written only when all four hypotheses have a complete Stage 1 evaluation
(exit 5 otherwise). Expect 2 to 3 hours, mostly the H3 pseudo-event null.

Rules enforced by the code (exit codes: 0 done, 2 SEC gate closed, 3 stopped
by SEC fair access, 4 refused or incomplete):

- Every stage writes a manifest with `complete` and `incomplete_reasons`;
  later stages refuse incomplete inputs. `index` is complete only when every
  EDGAR business day in the range has an ok index with no unparsed lines.
  Select the form or company index actually listed by the official SEC
  quarterly directory, including older `.idx.gz` files. Missing files or HTTP 404 are accepted only on a
  listed federal closure. `submissions` is
  complete only when every candidate CIK and every extra page was fetched and
  each page's filing count equals its declared `filingCount`. Reruns fetch
  only what is missing.
- `calibrate` uses the fixed 500-filing sample from the policy (fixed seed).
  It is accepted only when all 500 headers were fetched and exactly one
  acceptance encoding and every item list match; verified pairs are kept so
  a stopped run resumes.
- `crosswalk`: SEC's current tickers are used only for Norgate symbols that
  are still quoted and CIKs still filing, so a reused ticker cannot attach a
  delisted company to today's issuer. Delisted symbols need dated name
  evidence (daily-index names or dated SEC former names) overlapping their
  quote life. Each mapping has a validity window (CIK filing span inside the
  quote life); CIKs that follow each other get split windows; overlapping
  candidates stay ambiguous; `no_filing_in_window` and
  `cik_outlives_symbol` put a row in `review`. Complete only after the
  submissions pass and with at least 98% of S&P 500 member-sessions mapped
  through the membership capture's end. The registered effective S&P 500
  membership capture must have required coverage starting no later than the
  first development session (2015-01-02). Refresh the older 2024-required
  capture before building the historical dataset.
- `check-live` compares every live pilot 8-K of a fetched CIK, accepted
  before that CIK's archive fetch, for equal items and acceptance time.
- `events` requires all of the above plus a live lag calibrated on at least
  10 sessions that the pilot report marks complete. `--lag-minutes` may only
  raise the calibrated lag. Sessions outside the membership capture's range
  are excluded as `membership_unknown` until a fresh capture exists. PIT
  guards run before the file is written.
- Unparsed live headers stay unchanged in the pilot database (A4). On the run
  day, `replay` opens the live database read-only and replays every unparsed
  filing exactly once from its single retained header capture with the
  released parser. It writes `live-header-replay-<stamp>.json` (code commit,
  ordered accession set and hash, capture version and raw SHA-256 per
  accession) and a separate `.sha256` receipt; it refuses dirty code or a
  filing with more than one header capture, and an empty record is valid.
  `events` requires `--replay-record` and `--replay-sha256`. It verifies the
  hash and receipt, the same code commit, exact coverage of the current
  unparsed set, one capture per accession, every capture hash in the data
  store and the replayed parse. The `.sha256` receipt is required; the record
  structure and counters, every entry field, and each capture's provider
  (SEC), endpoint (`filing-index-headers`), HTTP 200 status and exact header
  URL for a filer CIK of the filing are checked. It also requires the A4 file
  to be tracked, unmodified, in the running commit, approved by the owner and
  with an unchanged wording hash. The calibrated lag is the higher of
  the stored and stored-plus-replay lags (floor 30 minutes); filings accepted
  before the first ok feed poll are listed and excluded; filings whose item
  descriptions remain blank stay excluded. Above 120 minutes `events` stops
  (exit 4) for the owner's written decision. `--lag-minutes` may only raise
  the calibrated value. The audit records `lag_amendment_id`,
  `lag_amendment_sha256`, `lag_amendment_commit`, the replay record summary
  and the full calibration record; `run_sec_event_study` refuses events
  without the A4 id and hash, amendment commit, owner approval, an A4
  calibrated live lag with a false stop flag and a lag not below it, and the
  replay summary (file, record hash, accession-set hash, code commit, count).
  It adds `lag_amendment_a4` and `replay_record` to `data_versions`.
- SEC fair access (`fair_access.py`): 2 requests/second; HTTP 403 stops the
  stage and pauses all history requests for 15 minutes; 429/503 retry after
  60/120/240/480 s, then pause 10 minutes and stop; other 5xx fail that
  item after the same retries.

Native release `eeaef3b` passed 110 focused tests. Use the verified Windows
membership capture at `artifacts/research/us_sec_event_history/membership-effective-20261208-v1`
(2014-01-02 through 2026-12-07, 1,307 symbols, zero missing sessions) and
its exported `security-master.csv`. The approved French factors were pinned
under `artifacts/research/factors/french-20261208T150701Z` and currently end
2026-09-30. The older membership capture is superseded for this study.
The December 7 live daily form index returned XML AccessDenied because it
was absent from the official directory. The published company index had
4,166 parseable rows; overlap against the December 4 form index matched
all 3,637 filing identities. The index reader now selects an existing
official file before requesting it. The ten-complete-session lag gate
remains enforced.

Archive amendment A2 is recorded in
`config/us_sec_event_archive_gap_recovery_v1.json`. The seven registered
federal closures require a confirmed absence in the daily listing or a 404.
The index stage checks every regular federal workday even when the live
calendar excludes a special closure. An additional live closure cannot
waive the registered archive evidence rule.
For the ten registered missing dates, validate a listed SEC `master.zip`
and select rows with the exact filing date. Keep the daily absence, official
quarter listing, archive capture and recovery-config digest in the index
records. These records support issuer discovery and mapping only. The
existing submissions, header-calibration and live lag requirements continue
to determine historical event timing. Any unresolved date blocks admission.

Crosswalk amendment A3 is recorded in
`config/us_sec_event_crosswalk_amendment_a3.json` (identity mapping only; no
prices, returns or outcomes were examined). At c97799c coverage was 94.02%
against the 98% threshold. A3 adds: the `tickers` stage, which captures SEC's
bulk current ticker file so a still-listed issuer whose SEC conformed name
differs from the Norgate name becomes a candidate (ticker admission rules are
unchanged); a `name_loose` fallback key used only when the exact name has no
dated candidate (word order, possessive apostrophes, dotted initials, share
words, fixed abbreviations); dated delisting records (Forms 25-NSE, 25, 15)
within 45 days of a delisted symbol's last quote, which break a tie between
overlapping candidates and replace `cik_outlives_symbol`; and, for a
still-listed symbol with an active filer, a last window that runs to the
quote life's end. Each crosswalk run also writes `crosswalk-gaps.csv` (the
200 largest unmapped gaps with the nearest SEC names) and
`crosswalk-a3-review.csv` (every `name_loose` or `delisting` mapping) for
review. Back up the old crosswalk and report before running `tickers`,
`crosswalk`, `submissions --refresh-delisting`, then `crosswalk` again.
A preliminary report is incomplete until the current candidate CIKs all
have refreshed submissions and the A3 ticker capture is verified.
Remaining gaps close only through reviewed overrides. Each override row must pass the
archive checks (indexed CIK with a filing in its window, window inside the
quote life, a reason, no overlap) or it stays in `review`. A foreign private
issuer files 6-K and 20-F, which the index excludes; its override may instead
be verified by a filing in the window from its SEC submissions using the
forms explicitly listed in that override
(`identity_filings`, refetched for override CIKs by `submissions
--refresh-delisting`). Such filings verify identity only and never enter the
event set.

Calendar-time evidence uses `calendar_time.simulate_book`: a cash-funded book
starting at 1.0 with cash earning the French RF, a fixed slot per position
(skipped when cash is short, never levered), entry at the official open and
exit at the official close of the exit session (last traded close for
delisted names), tier entry/exit costs, short borrow, a 30% adverse terminal
haircut under stress, and cash days kept in the return series.

The trial ledger enforces the one-shot holdout: one `freeze` row (variant
and policy SHA-256) ends development for a hypothesis; exactly one `holdout`
row with the same variant and hash may follow; afterwards only
`post_cutoff` rows are accepted.

Run the history download outside the live SEC window where possible; the
2 requests/second pacer plus the pilot's 5 stays under SEC's 10/second limit
in any case.

## AI evaluation

Budget USD 100, stop at the cap. Pinned model id, temperature 0, JSON schema,
immutable outputs keyed by prompt hash and logged in the trial ledger.
Primary independent validation uses filings accepted after the pinned
model's published training cutoff; blinded development folds are secondary.
Leakage probes (re-identification, outcome recall) run before any return test.

## Milestones and gates

M0 preregistration and inventory, M1 research kit, M2 PIT dataset, M3 8-K
kill tests (week 6 gate), M4 AI extraction, M5 earnings/text hypotheses
(week 11 gate), M6 policy freeze and one-shot holdout, M7 shadow v2 design
only if a signal survives. Details and acceptance criteria are in the plan.
