# How much coverage the SEC daily index can recover by the cutoff

December 27, 2026 in China. Keep the current filing feed and use
the daily indexes for reconciliation. In the 14-session pilot, even
**instantaneous processing at index receipt would have delayed 57 of
157 results-item 8-Ks** relative to the actual header decisions.
Against the archive's 30-minute rule the count is 49. These are
bounds under the observed polling and recovery schedule. They are
not estimates of an exchange's or publisher's transmission latency.

## Compare the two actual discovery receipts

The [plan](us-index-recovery-plan-20261227.md) keeps the exact
[original receipt sample](us-live-receipts-20261226.md). The two
channels were checked against stored response bodies, timestamps,
accessions and forms. All 3,155 pilot filings had a daily index
receipt. Every one of the 1,260 regular, originally parsed events
here also had a first feed receipt. For each accession, use the
later of its public time and its index receipt. Assume zero time
to read the entire filing. Compare the first XNYS morning with
an instant strictly before 09:00 Eastern to the stored session
and separately to the archive rule.

| Index timing relative to actual header session | Same | One later | Two later | Total |
| --- | ---: | ---: | ---: | ---: |
| Original event sample | 914 | 323 | 23 | 1,260 |
| Item 2.02 present | 100 | 56 | 1 | 157 |
| Other items | 814 | 267 | 22 | 1,103 |
| Separate successful replays | 9 | 4 | 1 | 14 |

The 346 later cases affect 13 actual decision dates. The 57 with
results items affect 11. Relative to the 30-minute policy instead,
971 would be on the same session, 273 one later and 16 two later.
The respective counts for Item 2.02 are 108, 48 and one.
Replays cannot change the original event set.

## What the first batch explains

The [documented December 7 index gap](../../milestone/2026-12-08.md#sec-daily-index-access-diagnosis)
accounts for all two-session lags against the live session.
The original company index for December 7 reached the collector
at 03:18:11 Eastern on December 9. The 85 included filings in that
batch all had an earlier live session, 23 by two sessions. Five
carried Item 2.02, one of them two sessions earlier. The December 4
index contributes no filings in this timing sample.

The other 12 receipt batches, on the following trading mornings
around 05:25 to 05:30 Eastern, still have 261 later decisions out
of 1,175, including 52 out of 152 results items. Against the policy
these counts are 204 and 44. This partition explains the observed
difference and retains the entire fixed sample in the primary check.
The index file type and dates are confounded. No conclusion on
relative file quality follows from the lag.

## What can be ready by 09:00

Of 157 results items, all were original 8-Ks. A header can carry
several items. Seven had several triggers, five were assigned to
officer or director changes, and 152 to results under the existing
priority. Checking only the assigned event type would miss five
filings. Item 9.01 occurred on 153. That item does not identify a
particular results document. Two other original results entries had
deferred dissemination, two were startup backfill and one was a
successful replay in the regular timing comparison.

| Seconds from actual readiness to 09:00 on the assigned date | Minimum | First percentile | Fifth percentile | Median |
| --- | ---: | ---: | ---: | ---: |
| All, live date | 54.71 | 567.85 | 1,735.94 | 60,051.35 |
| Results item, live date | 114.08 | 182.17 | 1,951.98 | 59,330.93 |
| Results item, archive date | 2,036.04 | 2,849.75 | 4,001.41 | 59,752.27 |

An earlier header date than the policy date occurred for eight of
the 157. The other 149 matched. The large median includes overnight
and non-trading hours. The minimum is observed time left for a
hypothetical next step. It cannot certify attachment delivery.
Keep actual response times for the index, primary filing and
[results exhibit](us-exhibit-history-20261227.md) separate. The
historical session rule, collection settings and two failed Stage 1
results remain unchanged.

## Reproduction

Run `conda run -n deepstock python -B -m scripts.report_sec_index_recovery`
on the quantitative node. The same 14 completed sessions, 1,690
feed responses, 14 daily indexes, 3,155 headers and timing digest
are required. The repeated comparison has SHA-256
`b59bb2446e8da8bcbac6c1334adfc5ea12b3a456db507bea50e006fba2aa7ff9`.
This is an operational audit only. There were no new data requests,
calendar adjustments, live writes, outcomes, trials or sealed studies.
