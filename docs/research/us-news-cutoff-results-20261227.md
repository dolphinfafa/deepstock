# Ordinary news before both clocks in the SEC sample

December 27, 2026 in China. **Only two of 200 events have an early
article tagged exclusively to the issuer's share classes containing
all three textual markers.** Those markers are the word consensus,
an EPS or earnings per share phrase and a dollar figure. Neither
event is among the 38 with a [possible joint interval](us-filing-day-results-20261227.md).
The words and figure might describe unrelated items. This test
does not establish the fiscal period, estimate, metric, actual
receipt or even that the text concerns only that issuer.

## What is available in the previous responses

The [offline plan](us-news-cutoff-plan-20261227.md) uses the existing
[ordinary news archive](us-source-pilot-20261225.md) on the server.
Recheck the 203 requests in the frozen windows for 200 development
events. The 2,222 event and article pairs represent 2,061 distinct
articles. Some cover several events. Do not count the same article
twice for different share classes at a single event. Preserve all 39
events without news and all ten without a
[verified public minute](us-release-window-results-20261227.md).

Require publication strictly before the earlier of SEC acceptance
and the start of the issuer or publisher minute. This is a necessary
test for a pre-release observation. Use the pre-existing literal
test for consensus in headlines and descriptions. Count the other
two markers in those fields separately. The table compares articles
and counts an event only once within each row. Rows can overlap.

| Evidence | All pairs | Events | Pairs mentioning consensus | Events mentioning consensus |
| --- | ---: | ---: | ---: | ---: |
| All news | 2,222 | 161 | 79 | 47 |
| No public minute | 165 | 9 | 13 | 7 |
| Public minute verified | 2,057 | 152 | 66 | 40 |
| Before both clocks | 1,287 | 142 | 25 | 16 |
| At least 30 minutes before both | 1,282 | 142 | 25 | 16 |
| Before the earlier New York date | 1,136 | 140 | 21 | 14 |
| Before both, EPS phrase and dollar figure | 20 | 17 | 11 | 10 |
| Before both, issuer-only tags | 267 | 100 | 7 | 4 |
| Also EPS phrase | 13 | 11 | 3 | 2 |
| Also dollar figure | 7 | 6 | 3 | 2 |

Of the 66 timed consensus pairs, 25 precede both clocks, none
falls in the release minute and 41 follow it. The 25 early pairs
represent 23 distinct articles. Of the 31 pairs preceding SEC
acceptance, one has an earlier or simultaneous public release
minute and five are missing that clock. An acceptance-only filter
cannot establish a pre-release record. All 15 direct releases
identified earlier fall in the public minute itself. None counts
as a prior expectation.

## Concentration and relevance

The 16 events with an earlier consensus mention split 10, four,
two and zero across the original four equal quarter samples. Only
three have a possible joint interval, one of which has a two-year
EPS check. Requiring only this issuer's tags leaves one of the
three and no two-year case. Adding the EPS and dollar tests leaves
two first-quarter events outside the possible set. Three articles
qualify. Two also precede the earlier New York calendar date.
Retain the [original guidance subset](us-source-pilot-20261225.md#consensus-and-call-materials).
The six early pairs across three of its events reproduce exactly.

This is a narrow check of literal wording, fields and time metadata.
A multi-issuer headline may contain a relevant estimate. A
single-issuer tag cannot assign it. Retain issuer releases and
SEC exhibits with their own times and use news as context only.
No basis here for a consensus feature or a new subscription.

## Reproduction

On the existing server under the deepstock Conda environment run
`python -B -m scripts.report_sec_news_cutoff`.
The [reader](../../scripts/report_sec_news_cutoff.py) verifies
receipt names, payloads, duplicate identities, original checks and
clock versions. The result hash is
`4b15330322e35c07eaebdc68fa4a0564b0f94400e0b3faa4a55fb2a0f225f222`.
No receipt text or article-level data is exported. No network
request, price, timing change, proposed signal, evaluation,
A4 change or holdout use.
