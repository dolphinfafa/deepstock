# Does moving the quoted date reconcile the turnover inputs?

December 27, 2026. For **zero of 284** unrestricted rate
discrepancies does another daily volume within two exchange
sessions satisfy even that one rate. A misplaced daily bar within
the tested five-session interval does not explain the exceptions.
The original observations and both dated indicator definitions
remain unchanged.

## Same issuer and sessions

The [plan](cn-turnover-alignment-plan-20261227.md) takes the original
[367 case and 367 peer rows](cn-indicator-identity-results-20261227.md).
For each row keep the original denominators, both rates, indicator
price and market amounts. Move the unadjusted close and volume
together by zero, one or two exchange sessions in either direction.
Require the same historical symbol in its listing life, an available
quote and the fixed original decimal tolerances. Future observations
serve only to diagnose date offsets.

All 734 reported dates have their original bars. Of 2,936 possible
neighbor slots, 55 lack an eligible quote, affecting 44 rows. For
four days in November 2013 the files have two labels for the same
security. Check the mapping between 000022.SZ and 001872.SZ and
require exact equality of volume and close on November 12, 13, 15
and 18. No other alias duplication is accepted.

| Rows | Number | Same-day complete | Complete at another offset | Missing slots |
| --- | ---: | ---: | ---: | ---: |
| Original rate differences | 284 | 0 | 0 | 4 |
| Remaining cases | 83 | 25 | 0 | 15 |
| Peers | 367 | 367 | 0 | 36 |

A complete match requires the reported price within half a fen,
both rate products at their printed precision and both market
values at the same offset. Among the 284 discrepancies, the
free-share rate alone matches on 220 stated days. The price
alone matches 273 stated days, with 12 ties across days and
three further matches on a different date only. For the 367
peers there are 25 price ties. Among the 83 other cases,
five match both turnover products on more than one day.
Matching one field can therefore suggest an incorrect date.

Retain the separate same-day factor-of-ten diagnostic on all
38 dates for 002862.SZ. The other discrepancies comprise 219
dates for 002563.SZ, 20 on October 23, 2020 and seven others.
No date or share unit is inferred from these tests.

## How long an observation remains in the window

Each disputed day enters at its own close. Its final inclusion
has age 19 or 249, counting from zero. Keep the first excluded
exchange session when it exists in development. The 284 issues
span 261 dates and 29 permanent identities.

| Metric | 20 sessions | 250 sessions |
| --- | ---: | ---: |
| Distinct affected issuer-months | 40 | 145 |
| Affected issuers | 28 | 29 |
| Distinct disputed issuer-days represented | 270 | 284 |
| Day to window links, including repeated use | 277 | 2,982 |
| Windows with multiple disputed days | 14 | 28 |
| Most disputed days in one window | 20 | 219 |
| Links on first included close | 12 | 12 |
| Links on last included close | 12 | 11 |
| Issuer-days with expiry beyond development | 0 | 61 |

The 185 windows cover 145 distinct issuer-months. Every affected shorter
history has an affected longer one. All 185 windows have observations.
The eight months overlapping the [dated fiscal cases](cn-advanced-layout-results-20261227.md)
and the 8,411-row [repair review](cn-dated-repairs-results-20261227.md)
are the same eight longer windows. All eight have matching signs
between fiscal periods and clear new-side component records. No
claim of verified turnover follows from accounting evidence. The
61 unknown expiry dates remain censored at the development boundary.

## Reproduction

Run `conda run -n deepstock python -B -m scripts.report_cn_turnover_alignment --save`
offline on the archive host. The [calendar control](../../scripts/report_cn_turnover_alignment.py)
rechecks the earlier paired source and window registers. The new
private record is `e07d4b1d5f14831775a0723025b18d789b030648630e70009cc66125fa9212f4`.
No score, admission, portfolio, fill, return or sealed review.
