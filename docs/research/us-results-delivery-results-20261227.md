# Actual live receipt time for results headings

December 27, 2026. **All 152 original results headers were available
before their first eligible 09:00 Eastern decision.** The shortest
remaining interval was 114.085 seconds. Eight would first qualify
on a later session under the existing archive rule. The approved
30-minute allowance remains unchanged. A header does not establish
whether the original release, attachment, price or surprise was
available, parsed or matched to the right issuer.

## What counted

Follow the [fixed comparison](us-results-delivery-plan-20261227.md).
Reproduce the [two calibration windows](us-live-receipts-20261226.md)
and the original priority for every stored issuer link using the
independently re-parsed header. The 14 complete sessions include
1,260 distinct retained accessions and 1,276 links. Count an
accession only once. All first discoveries used the feed.

| First-priority event | Live accessions | Earlier than archive | Later than public decision |
| --- | ---: | ---: | ---: |
| Officer or director | 653 | 29 | 1 |
| Material agreement | 447 | 27 | 1 |
| Results | 152 | 8 | 0 |
| Material impairment | 6 | 0 | 0 |
| Non-reliance | 2 | 0 | 0 |
| All | 1,260 | 64 | 2 |

The last column uses the first decision after public availability,
before any discovery delay. Both missed it at discovery. Neither
involved a 2.02 heading. No header in the retained sample was later
than the archive rule.

Of 157 live mentions of 2.02, five went to the officer or director
category. The 152 remaining were original 8-Ks, with 155 issuer
links and 148 headings for 9.01. An additional original results
header could only be classified on replay. Keep it separate from
the 152. Two results accessions in the startup backfill and two
with deferred dissemination are outside the timing sample.

## Where the time went

Every complete session had at least one result. Counts in calendar
order were 1, 18, 22, 23, 14, 5, 13, 11, 11, 12, 8, 5, 3 and 6.
The maximum is 23 of 152. On the morning of the decision there
were 52 receipts across 11 sessions. Another 89 arrived a calendar
day earlier and eleven arrived three days earlier.

| Seconds from | Median | p95 | Maximum |
| --- | ---: | ---: | ---: |
| Acceptance to discovery | 56.832 | 91.258 | 115.593 |
| Discovery to header | 0.426 | 2.015 | 670.418 |
| Acceptance to both | 57.672 | 93.651 | 717.588 |

The longest total delay belongs to the December 9 decision. The
feed took 47.170 seconds and the later header another 670.418
seconds. The remaining decision interval exceeded 16 hours. These
timestamps do not explain the intervening delay. The maximum
morning delay was 104.723 seconds.

| Time remaining at public decision | At publication | After discovery and header |
| --- | ---: | ---: |
| Missed or at cutoff | 0 | 0 |
| Through 1 minute | 0 | 0 |
| Over 1 through 5 minutes | 3 | 3 |
| Over 5 through 15 minutes | 2 | 2 |
| Over 15 through 30 minutes | 3 | 3 |
| Over 30 minutes | 144 | 144 |

No header time was exactly on one of those boundaries. The eight
short intervals are all morning observations. No processing delay
was assumed. This small sample cannot establish the reliability
of an event strategy or timing in an outage. Keep the original
[historical evidence](us-observed-clocks-results-20261227.md),
failed trials and sealed sample unchanged.

Run `python -B -m scripts.report_sec_results_delivery` in the
quantitative computer's deepstock Conda environment. The evidence
digest is `8bb28db30728197782524d8f4ee936849097da59a7a5288104732caaeb448d4f`.
The script operates offline in memory and prints aggregates only.
