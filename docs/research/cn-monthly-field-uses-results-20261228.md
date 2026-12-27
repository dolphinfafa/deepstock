# Which dated C1 source fields still matter

December 28, 2026 in China. **383 of the 581** earlier
questions in the normal quoted sample are structural under
the registered window and publication rules. **45** have a
separate fiscal calculation. **153** have disputed market
fields. Rechecking capitalization only where it enters
the current calculation leaves all 153 under review. An
additional distributor disagrees on turnover in the 12
cases where an earlier capitalization discrepancy appeared
to be the only problem. The original observations and failed
[admissions](cn-monthly-coverage-20261225.md) are unchanged.

## Reconcile the same monthly population

The [source use plan](cn-monthly-field-uses-plan-20261228.md)
covers every one of the 253,720 mature observations and 108
month-ends. Verify the 367 original pairs, both activity
widths, the original disclosure clocks, recorded security
codes and all 185 previous rate histories. Preserve the
three suspension assumptions. The counts for each clock
also include incomplete earnings, incomplete activity,
all-zero long histories and activity questions on complete
histories, each issuer-month once.

| Suspension evidence used in the diagnostic | All | Originally normal with a quote |
| --- | ---: | ---: |
| Original | 2,172 | 918 |
| Earlier than each day | 1,369 | 583 |
| Earlier than the monthly cutoff | 1,323 | 581 |

The last scenario permits a notice earlier than month-end
to explain an earlier absence for that month only. A later
notice cannot qualify at an earlier cutoff. The 581 come
from 231,696 observations in this slice. They exclude other
issues, including [historical delivery](cn-monthly-clock-results-20261228.md),
filing changes, later comparisons, ST flags and execution.
Their complement does not measure eligibility.

| Disjoint reasons among the 581 | Issuer-months |
| --- | ---: |
| Listing history shorter than 250 exchange sessions | 288 |
| Annual dated on cutoff | 13 |
| Annual dated later | 82 |
| Separate earlier fiscal arithmetic without the earlier cautions | 31 |
| Separate fiscal arithmetic with cautions | 14 |
| Activity or input discrepancy below | 153 |

First exchange sessions reproduce 997 missing slots across
the 288. Neither repeated downloads nor an earlier price
series can provide trading observations before listing.
Across the full calendar, all 299 short windows lack 1,034
slots. Keep the [97 documentary calculations](cn-documentary-cutoffs-results-20261227.md)
with 287 roles, 45 calculations and 133 roles in the normal
quoted group. All 240 provider gaps and all 140 within that
group remain. No [subsequent income evidence](cn-primary-excerpts-results-20261228.md)
enters the historical inputs.

## Trace the 153 to individual dates

This table counts a different issuer and date as one
observation. The two widths overlap. A cutoff occurrence
is included in both columns. The last column counts every
use of a daily source in a 250-session window.

| Dated source question | Issuer-days | Monthly uses, 250 | Monthly uses, 20 | At cutoff | Day to window links, 250 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rates disagree between distributors | 23 | 104 | 22 | 0 | 104 |
| Master code on the original bar only | 1 | 12 | 1 | 0 | 12 |
| 002563.SZ restriction | 219 | 23 | 12 | 11 | 2,691 |
| Nonzero volume and a displayed zero | 9 | 6 | 5 | 2 | 11 |
| 002862.SZ share scales | 38 | 5 | 2 | 1 | 174 |
| 603882.SH inconsistent share counts | 15 | 3 | 2 | 1 | 37 |
| Total | 305 | 153 | 44 | 15 | 3,029 |

- In 104 there is one disputed day per affected issuer-month.
  These cover 49 month-ends. No such day equals the cutoff.
  The [second daily source](cn-turnover-controls-results-20261227.md)
  agrees within four-decimal rate precision with its own
  volume and the first source's unrestricted shares on 21 of
  the 23 days, accounting for 90 of the 104. Keep one volume
  difference. For 002357.SZ on July 15, 2013 and 601126.SH
  on October 23, 2020 it fails even that test, covering
  another 12 and two months, respectively. Keep the other
  five disputed issuer-days outside the normal quoted group
  in all source checks.
- The 42 with a capitalization product issue in the long
  window include only one at the cutoff. Of 41 with a
  historical discrepancy, 29 also have a local rate product
  failure and the remaining 12 are the 002357 dates above.
  The [second-source conflict](cn-turnover-earlier-results-20261227.md)
  still applies. A repeated past market amount is not used
  as the current capitalization.
- The [dated disclosures](cn-turnover-notices-results-20261227.md)
  separately support a rate denominator on 002563 and a
  tenfold count discrepancy on 002862. On the former 11
  current capitalization uses conflict with the restricted
  amount even though the stored price times the stored
  shares balances. In 16 windows one disclosure was on the
  very date of a disputed rate and preceded the cutoff.
  The daily and cutoff clocks remain distinct.
- At the [exercise](cn-share-exercise-20261226.md) both
  distributors agree on all 15 rates. Only September 30
  uses a disputed total capitalization at the cutoff.
  All three windows still contain an invalid record.
  For 000022.SZ keep the [historical key](cn-monthly-identity-20261224.md).
  Of the nine quoted zeros, six are zero in both sources and
  three are small positive rates in the second one. Never
  switch those days to a suspension or assume no trading.

## Offline verification

Use Conda deepstock on the archive server. The
[monthly reader](../../scripts/report_cn_monthly_field_uses.py)
checks the original field products, versioned dates,
two issuer codes, exact filing clocks and 3,054 long uses
across the full calendar. The single-key command emits dates,
source warnings and code identity. It omits values, outcomes,
retrospective classifications and any assignment of eligibility.

```bash
python -B -m scripts.report_cn_monthly_field_uses --save
python -B -m scripts.report_cn_monthly_field_uses --symbol 000022.SZ --cutoff 20131129
```

Register SHA-256
`69c1a4fc25c4e12f53637bb4ab76ba1952cc9b8c435119d232f72ec770cba260`.
The [backup endpoint check](cn-monthly-clock-results-20261228.md)
established no new observations. No field substitution,
sealed use, ranking, orders, or performance computation.
