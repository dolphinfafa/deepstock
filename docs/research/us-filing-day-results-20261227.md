# Filing-day limits on the 200 results events

December 27, 2026 in China. **Four joint intervals shorten. The two
central observations among 38 are now three hours each.** Two of the
four comparable two-year EPS readings are affected. These are maximum
intervals after applying the original allowance. There is no evidence
that the document or parsed fields reached the decision maker in time.
Use this comparison for after-hours interval lengths and retain the
[earlier calculation](us-cutoff-results-20261227.md) for reconciliation.

## Why the acceptance clock can overstate the interval

The [SEC guidance](https://www.sec.gov/submit-filings/filer-support-resources/how-do-i-guides/determine-status-my-filing)
distinguishes the start of transmission from official acceptance.
For most live submissions begun after 17:30 Eastern the filing date
corresponds to 06:00 on the next EDGAR business day, with dissemination
deferred. A submission begun before the deadline can be accepted
later. The [SEC data guide](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
also distinguishes dissemination from index processing.

Apply the [fixed review](us-filing-day-plan-20261227.md) to all
[200 matches](us-periodic-matches-20261225.csv). Of 132 quarterly
and 51 annual reports, 169 acceptances were by 17:30 and on the
filing date. Thirteen later acceptances have the following EDGAR
business date. One [CoStar 10-Q](https://www.sec.gov/Archives/edgar/data/1057352/000105735224000059/csgp-20240331.htm)
has a 17:30:26 acceptance and an April 24 filing date, the same day.
Its submission start is unknown. Preserve 17 unmatched cases.

The tighter periodic bound is the later of acceptance plus the
existing half hour and 06:00 Eastern on the printed filing date.
A document arriving at 09:00 fails. Preserve the original 8-K bound
and the full distribution minute, including the open lower endpoint
of the remaining-time interval. No extra half-hour penalty. This
check cannot establish a first fetch or a second of dissemination.

## Changes at the original decision

Seven of 40 possible periodic intervals contract. PepsiCo has no
verified release minute. The reported 8-K time already limits the
joint interval for Evergy and Southern. The other four changes follow.
Seconds are measured to the unchanged 09:00 Eastern decision.

| Periodic report | Original upper bound in seconds | Filing-day upper bound in seconds |
| --- | ---: | ---: |
| [Intel](https://www.sec.gov/Archives/edgar/data/50863/000005086324000076/intc-20240330.htm) | 50,957 | 10,800 |
| [Arista](https://www.sec.gov/Archives/edgar/data/1596532/000159653224000279/anet-20240630.htm) | 52,177 | 10,800 |
| [Axon](https://www.sec.gov/Archives/edgar/data/1069183/000106918324000061/axon-20240930.htm) | 42,268 | 10,800 |
| [CrowdStrike](https://www.sec.gov/Archives/edgar/data/1535527/000153552724000026/crwd-20241031.htm) | 39,904 | 10,800 |

The joint sample stays at 38. The shortest interval remains 893
seconds and two remain within 30 minutes. In 27 the periodic
bound is latest. Five are limited by the 8-K and five by the
distribution minute. One ordering remains unresolved. In the
[four EPS comparisons](us-publisher-times-20261227.md) Verisk
and Apple retain 4,249 and 8,904 seconds. All four still depend
on receipt of the periodic report on that same day.

## Offline verification

Under the deepstock Conda environment use
`python -B -m scripts.report_sec_filing_day`. On the quantitative
computer use `--archived --save` after the corresponding archived
cutoff check. Verify the existing receipt and all public inputs.
The proof is
`3b46f9ebd1ef5603fa51b0a214c6b8cd80f292552c46766dab4ef53ee592d4c0`.
This check leaves all original times, the production 8-K rules,
A4, the failed trials and the sealed archive unchanged.
