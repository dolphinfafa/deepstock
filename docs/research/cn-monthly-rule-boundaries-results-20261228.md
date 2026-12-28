# How far the nine issuer notices resolve C1 openings

December 28, 2026 in China. The [nine dated exemptions](cn-monthly-resumption-rules-results-20261228.md)
explain why an ordinary daily band does not apply. **Eight**
also have an unresolved or delayed opening in the existing
calendar. Retain all nine existing treatments.

## Dates and clock precision

The [comparison](cn-monthly-rule-boundaries-plan-20261228.md)
reopened the same suspension records and both calendar
phases. All nine first publications precede the affected
session. Seven precede the month-end cutoff, one falls
on that date and one follows it. Of three amendments,
one precedes the affected session and two carry its date.
Keep the different subsequent limit on 000672 and the
temporary halt change on 600385. Do not move an amendment
to the first announcement date.

| Original opening treatment | Dates | Remaining evidence |
| --- | ---: | --- |
| Conflict with a quote | 3 | A suspension has no printed interval |
| Unknown timing | 4 | Multiple intervals in one string |
| Delayed opening | 1 | Retain the delay |
| No separate timing flag | 1 | No new execution inference |

Of the seven disputed dates, five have an exact match in
the existing intraday quantity check and two differ.
Neither result proves the second of the first interruption.

On April 26, 2013, the [000672 report](https://www.cs.com.cn/ssgs/gsxw/201304/t20130426_3964863.html)
gives 09:33:23. The [000688 record](https://q.stock.sohu.com/cn/000688/bw_16.shtml)
gives 09:30:02 and the [000820 record](https://q.stock.sohu.com/cn/000820/bw_17.shtml)
gives 09:30:03 and 11:18:10. All four start minutes
agree with the daily archive, with the exact times two
to 23 seconds later. Both 09:30 starts illustrate the
risk of interpreting minute precision as an exact block
from 09:30:00. No archived tick or fill was verified.

## Replay

Use [the offline reconciliation](../../scripts/report_cn_monthly_rule_boundaries.py)
in server Conda deepstock with the checksum-pinned
notice evidence and the retained development data.

```bash
python -B -m scripts.report_cn_monthly_rule_boundaries --save
```

SHA-256 `fcae606905e1842d872013e6c05b80c3c7e7d0306562444ff2542e190f9864b2`.
