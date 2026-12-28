# A positive daily residual on every incomplete Shanghai record

December 28, 2026 in China. On **61 of 61** dates the
observed minute sum is below even the lower share bound
from the public display. All 55 controls lie inside the
interval. A missing positive contribution could explain
the direction. Its time, number of trades and price remain
unknown. Keep the 61 days disputed.

## Check against the daily references

Both existing daily quantities agree on all 116 dates.
Every nearest-lot reading matches the [public display](cn-monthly-gap-reference-results-20261228.md),
with no ties. The [planned test](cn-monthly-gap-comparison-plan-20261228.md)
therefore uses the whole-lot center plus or minus 49 shares.
Daily feeds may share upstream inputs. This test makes no
claim of independent exchange confirmation.

| Subset | Days | Below interval | Over largest observed minute | Over 1% | Over 5% | Over 10% | Over 25% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Incomplete | 61 | 61 | 6 | 50 | 11 | 8 | 1 |
| Ordinary controls | 55 | 0 | 0 | 0 | 0 | 0 | 0 |
| March | 3 | 3 | 0 | 3 | 0 | 0 | 0 |
| August | 58 | 58 | 6 | 47 | 11 | 8 | 1 |
| First following session | 8 | 8 | 3 | 8 | 6 | 5 | 1 |
| Ordinary quoted issuer-month | 9 | 9 | 0 | 9 | 1 | 0 | 0 |
| Recorded 09:30 to 10:30 | 46 | 46 | 4 | 37 | 9 | 6 | 0 |

Rows overlap. All definite and possible threshold counts
coincide. No observation exceeds 50%. Of 55 controls, 53
also match at native precision and two have small complete
differences. Of nine questions in ordinary quoted months,
eight have controls, six exact and two different. All nine
questions are three to five sessions after the cutoff.

The first observed positive minute is 10:32 on 59 dates
missing 10:31 and 10:33 on two missing 10:32. Fifteen
lack a recorded interval. The six lower bounds above the
largest remaining minute belong to 600234, 600385 and
600656 on August 1 and 600203, 600359 and 600455 on
August 2, 2012. Only 600385 exceeds a quarter of the day.
The [August 1 compilation](https://finance.sina.cn/sa/2012-08-01/detail-ikftpnnx7749413.d.html)
and [600656 notices](https://q.stock.sohu.com/cn/600656/bw_31.shtml)
can corroborate an interruption. Neither verifies a missing
trade. Compare turnover from the retained files next.

## Replay

Use [the offline check](../../scripts/report_cn_monthly_gap_comparison.py)
in Conda deepstock on the server with the pinned Windows
proof. No prices, fabricated bars or admission changes.

```bash
python -B -m scripts.report_cn_monthly_gap_comparison --save
```

SHA-256 `1b3befdd0ac4fc5a8f8d7a5af75e4d9cad57dfd8c9694feae13041ac18a9dd39`.
