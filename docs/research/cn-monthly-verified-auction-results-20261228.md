# Independent aggregation of the Shanghai closing auction observations

December 28, 2026 in China. The [comparison plan](cn-monthly-verified-auction-plan-20261228.md)
uses the [46 complete grids](cn-monthly-closing-minutes-results-20261228.md).
Every one of 2,208 five-minute quantities matches the
earlier BaoStock series. Each final 15:00 minute quantity
matches the separate Tushare closing call exactly.
Upstream independence is unknown. No field was replaced.

## The last few minutes

- A 09:30 label is needed to match the first 09:35
  cumulative block on the 33 dates with positive
  opening activity. No first block is explained by
  the 09:30 quantity alone. A full day agrees with
  all 46 BaoStock and 44 Tushare daily quantities.
  The two March 18 discrepancies persist.
- The final five-minute sum requires 14:56 in 44
  observations and equals 14:57 through 15:00 in
  the two with zero 14:56 volume. All final five-minute
  sums equal the 14:56 through 15:00 totals.
- The 15:00 minute is the only individual time among
  14:56 through 15:00 matching the auction on each of
  the 46 dates. Using every label strictly after 14:57
  works on 36 and including 14:57 works on only one.
  The ten exceptions to the strict test have positive
  activity stamped 14:58. The time of the underlying
  trade or its dissemination cannot be inferred.

## Arithmetic at exact observed totals

The table uses both published rates and the earlier
BaoStock daily evidence. The [prior checks](cn-turnover-intraday-results-20261227.md)
remain intact. Each comparison is eligible only if the
minute sum through that label equals the actual daily
amount or its exact remainder after removing the
reported auction. All untested cases are counted explicitly.

| Through | Case matches | Case mismatches | Cases untested | Peer matches | Peer mismatches | Peers untested |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 14:55 | 0 | 0 | 23 | 0 | 0 | 23 |
| 14:56 | 1 | 0 | 22 | 0 | 0 | 23 |
| 14:57 | 17 | 2 | 4 | 0 | 17 | 6 |
| 14:58 | 21 | 2 | 0 | 0 | 23 | 0 |
| 14:59 | 21 | 2 | 0 | 0 | 23 | 0 |
| 15:00 | 0 | 23 | 0 | 23 | 0 | 0 |

At 14:58 and 14:59 the cumulative quantities match the
daily remainder in all 46 cases. The same test on the
Tushare daily remainder identifies 19 compatible cases,
two incompatible cases and two additional ones without
an exact observed amount. Leave those two separate from
the earlier purely arithmetic 20 of 23 result. On
October 23, 601801.SH and 603813.SH are incompatible
with both rates jointly even with exact aggregate
quantities. Neither has a 14:58 positive label.

Of the [18 distinct closing questions](cn-monthly-single-observation-results-20261228.md)
covering 43 monthly uses, the 14:57 observed remainder
works on 12 dates (24 uses), fails on two (four uses)
and leaves four (15 uses) untested. At 14:58 and 14:59
the compatible count rises to 16 dates (39 uses). No
case fits at the observed close on the second daily
source. These facts cannot identify a vendor's historical
collection time or selection method. No admission, signal,
return or holdout access.

On the server under Conda deepstock after verification
transfer use `python -B -m scripts.report_cn_monthly_verified_auction --save`.
Proof `6179b573310a89eb2072b169e1ac599f538c57067860f65a2d6773b098e7e01d`.
