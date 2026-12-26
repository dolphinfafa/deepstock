# When the existing SEC sources could first inform a decision

December 26, 2026. The [fixed checks](us-information-timing-plan-20261226.md)
support separate clocks for the original results release, the 8-K,
the periodic report and the call. The 200 frozen 2024 events include
183 matched periodic originals, 181 same-issuer, same-form pairs, two
without a prior pair and 17 without a current match.

## How late a periodic report can be

Require the session to be on or after the filing date. Acceptance plus
30 minutes must fall strictly before 09:00 New York on an XNYS session.
For each matched filing check both this condition against the original
session and the earliest session satisfying the same two inequalities.
A previous eligible session invalidates the calculation. The filing date
alone supplies no time of day. The counts give necessary bounds with
**no proof of historical receipt**.

| Form | By original session | One later | Two to five later | Six to twenty later | Over twenty later | Matched |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10-K | 8 | 8 | 5 | 25 | 5 | 51 |
| 10-Q | 32 | 50 | 27 | 23 | 0 | 132 |
| Both forms | 40 | 58 | 32 | 48 | 5 | 183 |

Even the earliest bound puts 143 matches beyond the original session.
Of the 40 at most possible, 14 also have both long fields in both
years, and eight have [corroborating issuer links](us-periodic-navigation-20261226.md)
and a single registrant. The [28 offset disputes](us-section-review-20261226.md)
did not change those counts.

## Independent clocks

The [targeted 37 issuer and publisher checks](us-issuer-clocks-20261225.csv)
and [15 matched releases](us-news-releases-20261225.csv) overlap on five
events. Match index and accession. Require overlapping time evidence,
acceptance and original session to agree. The 47 distinct cases have
42 possibly unchanged sessions, three potentially earlier sessions and
two without a usable clock. The remaining 153 events have no such
individual review here. Avoid extrapolation from these targeted cases.

| Fixed cohort | Events | Current report | Paired | Both fields long | Both fields corroborated | Current by original cutoff at most | Corroborated by original cutoff at most |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Development sample | 200 | 183 | 181 | 52 | 23 | 40 | 8 |
| Distinct clock checks | 47 | 43 | 42 | 14 | 5 | 4 | 0 |
| Guidance readings | 32 | 30 | 29 | 9 | 2 | 4 | 0 |
| Potentially earlier releases | 3 | 3 | 3 | 0 | 0 | 0 | 0 |

The [three possible earlier releases](us-source-pilot-20261225.md#independent-public-clock-check)
each have a 10-Q. Even against the original session, one is two to
five sessions later and two are six to twenty later. A public wire cannot
move the information from those later filings to the release time.

Only the [32 targeted call cases](us-call-materials-20261225.csv) have
a call review. Ten have question evidence. The scheduled start or end
when supplied rules out five at the original time. Four survive this
necessary test at the separate public-release bound. For just two cases,
both the periodic report and questions are possible by the original
clock. The same two survive the public-release timing test. Neither has
both long fields corroborated at that cutoff. This does not measure
transcript access or information quality.

## Consequence

Keep each document as a separate version, with independent publication,
acceptance, filing and first-observation fields. Evaluate future source
delivery against contemporaneous receipts before combining materials.
Maintain the original event set and failed evaluations. No substitutions
or delayed trading trials were made.

Run `python -B -m scripts.report_sec_information_timing` in the quantitative
node's deepstock Conda environment after the retained offline section
and navigation checks. The aggregate review requires the private event
and source digest
`d241e9e5c651bff97bcefc137df24561b762d61b474131cecc53aff2139e77c0`.
No raw text, issuers, releases or new historical archive were exported.
