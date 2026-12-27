# An additional C1 discrepancy in a selected comparison stock

December 28, 2026 in China. **All 53 control differences
come from 002564.SZ.** They affect 19 additional months
in the original normally classified quoted group. The
registered input audit stays unchanged. Keeping these
external discrepancies on a separate list increases the
number of months requiring a source review in that group
from **581 to 600 of 231,696**. This is a lower bound on
observed questions within this review. It is not a count
of proven errors or rejected investments.

## Why it was missing

The original [selection](cn-turnover-controls-results-20261227.md)
took the next available security on the same exchange
and day with no local daily issue. The [expanded comparison](cn-monthly-control-dates-plan-20261228.md)
rechecks all 367. On all of them the daily price and
volume agree across sources. The indicator price matches.
Both primary rates, both recorded market values and
both recalculations at the indicator close pass.

Only 314 controls reproduce the other distributor's rate
at four-place tolerance. All 53 misses have a rate
difference outside the original tolerance. They concern
one of the four comparisons for 002563.SZ, the stock
with [earlier restriction evidence](cn-turnover-notices-results-20261227.md).
002564 provided 133 paired days, 002565 provided 72,
002566 five, and 002567 nine.

| Observed 002564 dates only | Paired records | Differences |
| --- | ---: | ---: |
| 2014-04-16 through 2014-05-14 | 18 | 18 |
| 2014-05-15 through 2014-12-30 | 80 | 0 |
| 2014-12-31 through 2015-03-11 | 35 | 35 |

The endpoints bound the actual comparison days. They
do not assert uninterrupted trading. In particular, the
matched series alone cannot describe the full summer.
No share change is inferred here. Neither provider has
been chosen as the true observation.

## Window counts

Use the [original 253,720 observations](cn-monthly-field-uses-results-20261228.md)
on 108 cutoffs. Trace each day by the dated issuer code
with ages zero through 249 for long activity, zero through
19 for short and zero for a same-day occurrence. Count
each issuer and cutoff once. Separate day-to-window uses.

| Subset | Long windows | Short windows | At cutoff | Uses in long | Uses in short | Prior overlapping question |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 23 | 6 | 4 | 653 | 57 | 0 |
| Quoted | 19 | 5 | 4 | 581 | 49 | 0 |
| Normal and quoted | 19 | 5 | 4 | 581 | 49 | 0 |

- The 23 cutoffs run from April 2014 to February 2016.
  May through August 2014 have no quote at cutoff.
  All 23 have a positive long history on the
  earlier-than-cutoff suspension clock. None overlaps a
  prior issue under any of the three activity clocks.
  The four exact cutoff occurrences are April 30 and
  December 31, 2014, and January 30 and February 27, 2015.
- In the normal quoted group the [original 153 market
  questions](cn-monthly-field-uses-results-20261228.md)
  and 19 additional months give 172 under this broader
  review. Keep 383 structural timing or listing cases and
  45 separate fiscal calculations. The 581 day-to-window
  links in this table happen to equal the earlier
  issuer-month count. Their units and membership differ.
- Follow the [dated source plan](cn-control-history-plan-20261228.md)
  for the 53 days and their surrounding history. Additional
  differences may exist outside this selected comparison.
  No retrieval or coding pattern proves general coverage.

## Reproduction

In the archive server's deepstock Conda environment run
[the dated comparison](../../scripts/report_cn_monthly_control_dates.py)
as `python -B -m scripts.report_cn_monthly_control_dates --save`.
All earlier evidence, originally disputed rows and both
admission failures remain intact. No performance work,
new purchase, individual investment or sealed observation.

- Evidence SHA-256 `973469835f70f8bd301720c5b89b6fa6c5f537cd10388b0f89e4adbf02208fd4`.
