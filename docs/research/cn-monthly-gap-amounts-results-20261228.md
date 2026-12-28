# Daily monetary test on the 61 incomplete Shanghai dates

December 28, 2026 in China. The same **six** cases that
exceed the largest observed minute in [quantity](cn-monthly-gap-comparison-results-20261228.md)
also do so in amount. All six are outside the ordinary
quoted month-end group. Negative evidence against a
complete file does not locate a single omitted trade.

## Amount display and exactness

The [daily check](cn-monthly-gap-amounts-plan-20261228.md)
reopened all 116 daily archive records and compared
both previous share series against lot quantities.
All 55 controls and 60 incomplete dates match both
half-up and half-even rounding to hundreds of yuan.
The exception is 600617.SH on August 2, 2012. The
daily reading is exactly halfway between display values.
The public value is the lower, odd hundred. It matches
truncation alone among the tested conventions. The
minute sum is below that range too. Preserve the case
separately and do not impose a tie rule retrospectively.

| Group | Cases | Exact minute sum equals daily amount | Nearest display confirmed | Below nearest interval | Above largest minute | Over 1% | Over 5% | Over 10% | Over 25% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All gaps | 61 | 0 | 60 | 60 | 6 | 49 | 10 | 8 | 1 |
| Controls | 55 | 50 | 55 | 0 | 0 | 0 | 0 | 0 | 0 |
| Ordinary quoted | 9 | 0 | 9 | 9 | 0 | 9 | 0 | 0 | 0 |
| First following session | 8 | 0 | 8 | 8 | 3 | 8 | 6 | 5 | 1 |
| Missing 10:31 | 59 | 0 | 59 | 59 | 6 | 48 | 10 | 8 | 1 |
| Missing 10:32 | 2 | 0 | 1 | 1 | 0 | 1 | 0 | 0 | 0 |
| Positive amount with zero shares | 4 | 0 | 4 | 4 | 0 | 3 | 0 | 0 | 0 |
| Remaining gaps | 57 | 0 | 56 | 56 | 6 | 46 | 10 | 8 | 1 |

The last six rows overlap the first. Relative counts and
largest-minute checks use confirmed nearest displays only.
No interval straddles a threshold, and none crosses 50%.
The 26 gaps matching truncation fall below their respective
bounds. All 31 controls matching truncation lie inside.
Each supported comparison agrees in direction with the
quantity evidence. Five control totals still differ at
native precision. The [four afternoon contradictions](cn-monthly-gap-turnover-results-20261228.md)
also remain unresolved. These data cannot restore morning
ticks, individual prices or an original reception time.

## Replay

In server Conda deepstock, use the [reader](../../scripts/report_cn_monthly_gap_amounts.py)
with the existing private archive and Windows proof.

```bash
python -B -m scripts.report_cn_monthly_gap_amounts --save
```

SHA-256 `6c93b7a5bbf266d926880dc529aae5934b1772cda913b25096fdd872add5f9d4`.
