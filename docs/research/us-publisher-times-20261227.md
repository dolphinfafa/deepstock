# Public release times and two years of signed EPS

December 27, 2026 in China. **A second public distribution path
was available to review for 36 of 37 events at minute resolution.**
The [37-source register](us-publisher-times-20261227.csv) identifies
35 pages with the two total GAAP concepts and two dates in one
release. All 140 public cells agree with the original SEC exhibit.
They corroborate distribution of the same issuer announcement.
Historical collection latency remains unknown.

The [predefined scope](us-publisher-times-plan-20261227.md) retains
the [two-year evidence](us-exhibit-history-20261227.md). Recheck
the 39 originals and keep the 37 previously qualifying cases from
33 issuers. The 15 already reviewed retain their original clocks.
The new 22 include 21 with a minute, 20 with four signed cells
and the four possibly timely periodic reports. The other 163
events in the 200-event pilot are outside this selected review.
Across the initial 47 and this addition, 69 distinct events have
had a public clock review. Some of these 69 lack usable times.

| Evidence | Annual | Quarter | Total |
| --- | ---: | ---: | ---: |
| Both dated EPS pairs in the SEC evidence | 12 | 25 | 37 |
| Public time available | 12 | 24 | 36 |
| Both signed GAAP concepts for both dates in the announcement | 12 | 23 | 35 |
| Public and original bounds give the same session | 12 | 22 | 34 |
| Public time permits an earlier session | 0 | 2 | 2 |
| Unknown session | 0 | 1 | 1 |

## The four possibly timely reports

New York local time, 2024. Compare the entire displayed minute
to acceptance. Calculate a session for both ends after 30 minutes,
excluding the next minute itself. Preserve the strict 09:00 bound,
exchange holidays and the original 8-K dissemination rule. A common
session does not imply simultaneous publication or equal delivery.

| Index and announcement | Public minute | 8-K accepted | Session | Current basic / diluted | Prior basic / diluted |
| --- | --- | --- | --- | --- | --- |
| [120 Verisk](https://www.globenewswire.com/news-release/2024/07/31/2921755/0/en/Verisk-Reports-Second-Quarter-2024-Financial-Results.html) | Jul 31 07:15 | 07:16:43 | Jul 31 | 2.16 / 2.15 | 1.36 / 1.35 |
| [129 Arista](https://www.nasdaq.com/press-release/arista-networks-inc-reports-second-quarter-2024-financial-results-2024-07-30) | Jul 30 16:05 | 16:08:49 | Jul 31 | 2.12 / 2.08 | 1.59 / 1.55 |
| [186 CrowdStrike](https://www.nasdaq.com/press-release/crowdstrike-reports-third-quarter-fiscal-year-2025-financial-results-2024-11-26) | Nov 26 16:05 | 16:07:01 | Nov 27 | -0.07 / -0.07 | 0.11 / 0.11 |
| [188 Apple](https://www.nasdaq.com/press-release/apple-reports-fourth-quarter-results-2024-10-31) | Oct 31 16:30 | 16:30:25 | Nov 1 | 6.11 / 6.08 | 6.16 / 6.13 |

The first three releases precede SEC acceptance. Within the Apple
minute the order is indeterminate. Apple amounts are full fiscal
years. Verisk's 2023 total differs from continuing operations alone.
CrowdStrike printed a loss in parentheses. The 33 other current
periodic reports still arrive after the original session even at the
earliest allowed bound.

## Publication differs from acceptance

- Seventeen pages come from an original wire and 19 carry a named
  wire on a distributor. Preserve the source URL and time zone.
  Three Business Wire copies (57, 103, 109) print a redundant PM
  after a 24-hour time. The [WM distribution](https://markets.chroniclejournal.com/observerreporter/article/bizwire-2024-7-24-wm-announces-second-quarter-2024-earnings)
  and [issuer release](https://investors.wm.com/news-releases/news-release-details/wm-announces-second-quarter-2024-earnings) agree on the date and
  the four cells. Only the former displays a minute. For 101 the
  same historic article was readable with its English query string.
- In 29 cases the entire minute precedes acceptance. In four (33,
  47, 56, 188) it contains acceptance. [Danaher](https://www.prnewswire.com/news-releases/danaher-reports-fourth-quarter-and-full-year-2023-results-302047285.html),
  [Hormel](https://www.prnewswire.com/news-releases/hormel-foods-reports-third-quarter-fiscal-2024-results-302237403.html) and [Copart](https://www.nasdaq.com/press-release/copart-reports-fourth-quarter-fiscal-2024-financial-results-2024-09-04) have a later
  displayed minute. The first two cross a date boundary. None changes
  the session. Keep the two earlier-session cases [Lowe's](https://www.prnewswire.com/news-releases/lowes-reports-second-quarter-2024-sales-and-earnings-results-302225774.html)
  and [Pool](https://www.globenewswire.com/news-release/2024/07/25/2918698/10055/en/Pool-Corporation-Reports-Second-Quarter-Results.html) separate. Neither was newly discovered.
- [Goldman Sachs](https://www.goldmansachs.com/pressroom/press-releases/2024/2024-04-15-q1-results) has an April 15 date and a
  scheduled call. Neither supplies a release time. The separately
  linked [results PDF](https://www.goldmansachs.com/pressroom/press-releases/current/pdfs/2024-q1-results.pdf)
  shows basic 11.67 and diluted 11.58 for March 2024 and 8.87 and
  8.79 for March 2023. The December 2023 column is between them.
  Keep this separate file outside the 35 announced tables.
- [3M](https://www.prnewswire.com/news-releases/3m-delivers-strong-second-quarter-results-company-updates-full-year-2024-earnings-guidance-302207264.html) announces continuing-operations EPS. Its
  [quarterly page](https://investors.3m.com/financials/quarterly-earnings)
  lists a separate supplement. The document host returned HTTP 403
  on direct verification. Stop that request path. The [issuer-hosted SEC exhibit](https://investors.3m.com/financials/sec-filings/content/0000066740-24-000077/q22024-8kerexx991.htm)
  shows total basic and diluted EPS of 2.07 versus -12.35. This copy
  has the same SEC origin. The press release time does not apply
  to a separate file.

## Offline verification

On the quantitative computer in the deepstock Conda environment run
`python -B -m scripts.report_sec_publisher_times --save`. It binds
the manually reviewed public register to the same accession, issuer,
duration and statement positions, replays the original SEC receipts
and checks the 15 prior times. It does not re-fetch public pages.
Public text, prices and outcomes are outside the saved report.

- Review file with normalized line endings, SHA-256
  `213d7deeee1222af4dea70cd968f5c364d0ca37e1d9d34caf9f72f14532f3004`.
- Reproduced receipt and timing evidence, SHA-256
  `f45376c0a0324c7de4bb1099e477f663e8db7099b0ab404613b049c74cd8598a`.

Keep publisher time, SEC dissemination and collector receipt separate.
No new subscription, model input, reassignment, trial, return check,
holdout access or trade occurred.
