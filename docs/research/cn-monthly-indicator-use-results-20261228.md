# Which C1 monthly inputs differ after the detached indicator checks

December 28, 2026 in China. **14 of the 31 issuer-months**
with a dated discrepancy use at least one differing
input. The other 17 either use unchanged amounts or
only refer to a differing capitalization on an earlier
date. No statement about actual selection follows.

The [independent calendar](cn-monthly-indicator-use-plan-20261228.md)
reproduces all 2,902 links from the 108 prior month-ends
to the 272 affected observations, with no omissions or
additions. A link is one issuer, one original day and
one cutoff. The 270 shorter links are included in the
longer set. No window average, factor or signal is
calculated.

| Issuer | Months represented | 250-session links | 20-session links | Observations directly at cutoff | Months with a relevant change |
| --- | ---: | ---: | ---: | ---: | ---: |
| 002563.SZ | 23 | 2,691 | 216 | 11 | 11 |
| 002862.SZ | 5 | 174 | 35 | 1 | 0 |
| 603882.SH | 3 | 37 | 19 | 1 | 3 |
| Total | 31 | 2,902 | 270 | 13 | 14 |

## Two clocks on the same evidence

For Senma the [registration](cn-turnover-notices-results-20261227.md)
changes the proposed float capitalization on 11 actual
cutoffs. Neither turnover series changes. Applying the
April 16, 2014 evidence only at the 12 later cutoffs
changes the float amount of the earlier date. None uses
that day's capitalization as the current value.

For 002862 the share units differ but both amounts and the
turnover percentage are unchanged. The four later uses of
August 19, 2020 likewise add no normalized input. Do not
reinterpret executive restrictions from this calculation.

For 603882 the [exercise](cn-share-exercise-20261226.md)
removes the indicator inconsistency. The adapter can
then retain the original turnover rate on 15 dates.
The September 30, 2020 window includes seven restored
entries in each width and the current float and total
capitalizations. October 30 includes 15 and 12 restored
entries respectively. November 30 includes 15 and zero.
Keep the transfer condition on 205,000 shares separate.

The [implementation](../../scripts/report_cn_monthly_indicator_use.py)
requires prior publication, exact original row, new value
and expected calendar link on every use. The original
daily view and later-only comparison leave all required
input differences identical. Retain the other 389 distinct
questions, the full [source register](cn-monthly-source-register-results-20261228.md)
and [historical receipt uncertainty](cn-monthly-clock-results-20261228.md).
No changes to original data, eligibility or study status.

On the server in Conda deepstock use
`python -B -m scripts.report_cn_monthly_indicator_use --save`
after [session replay](cn-monthly-indicator-replay-results-20261228.md).
The private calendar report has SHA-256
`248cfa96c30590584fa3e813cdb4ed815e8ff2883e5763ef8f260401a812187b`.
