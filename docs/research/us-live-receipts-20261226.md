# What the SEC collector had received at 09:00

December 26, 2026. The [fixed operational check](us-live-receipt-plan-20261226.md)
reproduces the approved 30-minute allowance for both the first 13 and
the first 14 complete pilot sessions. This is evidence for the SEC
discovery and header workflow alone. It does not measure delivery of
full filings, exhibits, publisher feeds, periodic reports, consensus,
call transcripts or prices.

## Which observations were verified

Using the quantitative host's retained [pilot archive](../../.agent/workflows/us-sec-event-shadow.md),
verify the December 7-24 complete XNYS sessions, including the
[December 24 EDGAR closure](sec-edgar-calendar-20261225.md). The
discovery inputs include the December 4 index from the preceding filing day. Thus
14 index receipts can coexist with 13 required EDGAR days in the
window. Preserve the earlier 13-session history run as recorded.

- 3,155 distinct filings have one retained header each. There were
  3,040 form 8-K, 108 form 8-K/A, four form 8-K12B and three form
  8-K12B/A. The seven related forms matter to observation coverage.
  None created a stored event in this period.
- 1,690 feed responses establish 3,051 first feed observations.
  Fourteen daily index files establish 3,155 first index observations.
  Verify the accession and form in each response, including both
  channels when present. Sorting first by UTC timestamp and then
  channel gives 2,951 feed and 204 daily index discoveries.
- Reparse all 3,155 original header receipts, checking the source
  contract, URL, bytes and time. All 3,116 originally complete headers
  agree on form, acceptance and observation. Among 39 originally
  unparsed, 37 parse completely now. Two remain unparsed. A successful
  replay cannot change what the collector parsed on the original day.
- The 1,427 immutable event rows represent 1,410 accessions because
  one filing can have several registrants. Each original decision
  day, channel, timing and availability timestamp matched a separate
  derivation. No event rows were added or changed.

## Reproducing A4 without issuing any new historical events

Apply the [approved lag rules](../../config/us_sec_event_lag_calibration_a4.json)
to unique accessions. Delay in minutes is the later of discovery and
header receipt minus acceptance. Compare the original and independent
calculations, including the prescribed linear p99 and ceiling, then the
30-minute minimum. The stop above 120 minutes was false in both checks.

| Complete sessions | Stored sample | Stored p99 | Added replays | Combined p99 | Maximum in minutes | Policy lag |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 13 through December 23 | 1,169 | 3.109 | 14 | 3.022 | 12.543 | 30 |
| 14 through December 24 | 1,260 | 3.164 | 14 | 3.078 | 12.543 | 30 |

Of 1,410 distinct stored events, 68 were outside the regular
dissemination rule and 82 had been accepted before the first
successful live poll. Among the successful replays, 18 satisfy
the event condition and four of those are start-up backfill. All
1,274 retained observations in the expanded comparison were first
seen on the feed. There are no negative lags or observations above
the floor in that sample. It cannot characterize a future index-only
recovery or a service outage.

## Decision time differs from publication time

The 1,260 original in-sample observations include 1,225 form 8-K and
35 amendments. The median lag to discovery was 55.84 seconds. The median
additional lag to the captured header was 0.46 seconds. The combined
lag had median 0.945 minutes and 95th percentile 1.694 minutes. Those
component medians do not have to sum to the total median.

- Compared with a decision based solely on publication, two filings
  were first seen after the applicable deadline. Both missed at the
  discovery step. Neither missed solely due to header processing.
- Compared with the 30-minute archive rule, the stored header clock
  allowed an earlier decision session on 64 original 8-Ks. The other
  1,196 had the same session. None fell later than the archive rule in
  this sample. All 14 retained replays had matching sessions. The strict
  comparison excludes a receipt at exactly 09:00 Eastern.
- This check measures the time when fields were available. It gives
  no indication of the value of an earlier decision. Keep the original
  delay, amendment restrictions, calendar and failed development results.
  In particular, [other disclosure clocks](us-information-timing-20261226.md)
  cannot inherit the observed header delay.

## Offline reproduction

On the quantitative host run
`conda run -n deepstock python -B -m scripts.report_sec_pilot_delivery`.
Use the existing live stores in read-only mode. The temporary index is
in memory. The fixed evidence set excludes subsequent collections.
The [reader](../../scripts/report_sec_pilot_delivery.py) verifies discovery
and header receipts on every run. The output contains aggregate counts
and hashes. It neither changes the A4 approval or lag record nor creates
a new replay record, event study or evaluation.

| Evidence | SHA-256 |
| --- | --- |
| Calendar and collection report | `ea14aab49f6fe9c331ce75bf6978853f026d047072a5a6bef14c69b4ba3d1151` |
| Discovery files | `014cf85e2db578e6314730f5ba9f8b0ff9220e7d45d1c6644b32156fd885f667` |
| Header checks | `1be817aca1c0ca3ab2ef8a140f15b77d3dc2ce980f920813ba9e06574bef3a36` |
| Timing cases | `0b97cb1163437b0cbf340f8225804286216170148bdbe150b720940ffe16e15c` |
