# A separate price check on the twelve C1 inconsistencies

December 28, 2026 in China. On all 12 inconsistent issuer
dates the two unadjusted daily closes agree. With unchanged
adjustment factors, all 12 following daily previous-close
fields agree with those daily prices. All 12 following
upper and lower bands fit an ordinary symmetric schedule
on those prices. **None** fits the conflicting indicator
price. This is retrospective corroboration of the daily
price within this selection. It cannot certify an earlier
delivery time or prove the production cause.

## Findings

The [predefined comparison](cn-paired-share-prices-plan-20261228.md)
uses all 367 case and 367 peer dates. Preserve [both rate
checks](cn-turnover-controls-results-20261227.md) and the
[neighboring session results](cn-turnover-alignment-results-20261227.md).
The price questions use a different subset from the 28
turnover differences. They are not additive.

| Row group | Rows | Stable next reference | Exact daily agreement | Exact indicator agreement | Both bands on daily | Both bands on indicator |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Conflicting price | 12 | 12 | 12 | 0 | 12 | 0 |
| Paired control | 12 | 12 | 12 | 12 | 12 | 12 |
| Other case | 355 | 351 | 351 | 296 | 351 | 343 |
| Other peer | 355 | 347 | 347 | 347 | 347 | 347 |

- On July 15, 2013 the 002357 indicator differs by 18
  fen and equals that day's previous-close field exactly.
  July 16's prior close and the 10 percent limits agree
  with July 15's daily bar. This is consistent with a
  stale price. It does not identify when it was produced.
  The [independent share check](cn-paired-share-calendar-results-20261228.md)
  explains why the rate and the price need separate review.
- The other 11 conflicts are 603005 on March 18, 2020
  and ten on October 23, 2020. All 12 indicator prices
  are in the corresponding daily range. Three equal the
  day's previous close and one equals the open. None
  equals that day's high or low. On 601126 the two prices
  agree, including the October 26 previous close and
  limits. That does not resolve its rate discrepancy.
- Of the other 710 records, eight lack a following daily
  comparison and four have a factor change. For the 698
  with unchanged factors and references, both daily prices
  match every next reference and every indicator matches
  to within half a fen. Keep exact and rounded comparisons
  separate. The 57 sub-fen indicators in the 355 other
  cases account for the exact price differences in that
  group. Two are just outside the published daily range.

The [verifier](../../scripts/report_cn_paired_next_reference.py)
checks date, historical symbol, original quantity and
source, then the immediately following exchange session.
Use the unrounded indicator and half-up rounding of both
band endpoints on symmetric 5 and 10 percent schedules
only. No status or execution classification follows.
Multiple same-vendor fields can share the same upstream
record.

Run `python -B -m scripts.report_cn_paired_next_reference --save`
in Conda deepstock on the server, SHA-256
`1635a77d708a7235c0be1dccc95779b8030238337d92970878834a4359c84ae8`.
No later price enters an earlier signal. No repair,
subscription, return, order or sealed evaluation.
