# Four complete control series expose additional turnover differences

December 28, 2026 in China. Over **1,351 same-day
comparisons**, all closes and trading quantities agree.
Tushare and BaoStock disagree on turnover by more than
half a unit of primary display precision on **357 dates**.
These are development observations in a small selected
sample. They cannot establish a general provider error rate.

## Frozen scope

The [first inventory](cn-control-history-results-20261228.md)
contributed 354 comparisons. Subtracting them and the
103 nonpositive days from 1,454 exchange dates left
[997 new observations](cn-control-daily-requests-20261228.md).
The first four requests covered 382, the next 24 covered
615. None were repeated, missing, zero or blank. Each
uses a stored original trading flag and both unadjusted
prices and volumes. Keep nonpositive days separate.

| Code | Positive | Prior | Different | Prior differences | Same-day circulating balance fits first rate | Same-day balance fits second at six places |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 002357 | 238 | 1 | 152 | 1 | 238 | 86 |
| 002358 | 224 | 1 | 0 | 0 | 224 | 224 |
| 002563 | 487 | 219 | 52 | 0 | 268 | 216 |
| 002564 | 402 | 133 | 153 | 53 | 402 | 249 |
| Total | 1,351 | 354 | 357 | 54 | 1,132 | 775 |

Use exact integer ratios. Divide daily shares by the
candidate class and express the result as a percentage.
Retain tests within a half increment of 0.0001 percentage
points around the primary observation. For BaoStock keep
the 0.000001 and the wider 0.0001 tests distinct.
All 357 different dates pass the primary current-balance
test and fail the corresponding secondary test at both
widths. Another 219 dates agree across vendors while
both fail the contemporaneous circulating-balance check.
In those 219, both fit the previous class. The five
boundary hits in this run concern comparisons on 002563,
outside the 357. Do not equate cross-source agreement
with a verified historical series.

## Intervals

Only positive dates count. The first and last days here
are the date bounds of the relevant observations.

| Code | Positive date range | Days | Second rate vs. recorded balances |
| --- | --- | ---: | --- |
| 002357 | Jan 4 to Jun 28, 2013 | 113 | Different, no local class fit |
| 002357 | Jul 1 to Aug 21, 2013 | 38 | Different, fits Aug 22 balance |
| 002357 | Aug 22 to Dec 30, 2013 | 86 | Agrees on current class |
| 002357 | Dec 31, 2013 | 1 | Different, no local class fit |
| 002358 | All positive days of 2013 | 224 | Agrees on current class |
| 002563 | Jan 2 to Mar 11, 2014 | 44 | Agrees on current class |
| 002563 | Mar 12 to Apr 15, 2014 | 24 | Different, fits prior balance |
| 002563 | Apr 16, 2014 to Mar 11, 2015 | 219 | Agrees with first, both fit prior class |
| 002563 | Mar 12 to Apr 22, 2015 | 28 | Different, no local class fit |
| 002563 | Apr 23 to Dec 31, 2015 | 172 | Agrees on current class |
| 002564 | Jan 2 to May 14, 2014 | 87 | Different, no local class fit |
| 002564 | May 15 to Dec 30, 2014 | 88 | Agrees on current class |
| 002564 | Dec 31, 2014 to Apr 15, 2015 | 65 | Different, fits Apr 23 balance |
| 002564 | Apr 23 to Dec 30, 2015 | 161 | Agrees on current class |
| 002564 | Dec 31, 2015 | 1 | Different, no local class fit |

Local tests
use the current circulating and issued amounts and the
nearest earlier and later distinct circulating amounts
within the fixed years. The 38 and 65 later agreements
are **103** in all. Keep them as timing questions.
No future balance enters a prior observation.

## Reproduction

Run only on the original server in Conda deepstock.
The CLI repeats local verification. It never starts
new requests. The [monthly check](cn-control-window-results-20261228.md)
separates the 303 new disagreements from earlier flags.

```bash
python -B -m scripts.cn_control_daily_inventory --save
python -B -m scripts.capture_cn_control_daily --first --save
python -B -m scripts.capture_cn_control_daily --save
python -B -m scripts.report_cn_control_daily --save
```

- [Complete checks](../../scripts/report_cn_control_daily.py) SHA-256
  `589aa31e2d05adc7533972469db8efc88b2632d2eac6907e4198670da35cc61a`.
- [Supplement receipts](../../scripts/capture_cn_control_daily.py) SHA-256
  `f7e953ded6a879744a3bc1769b72cc4dea3b4a92769a52771f1e29e904fb52b2`.

Keep the [accounting evidence](cn-control-disclosures-results-20261228.md)
separate. No admission, trade, strategy score, holdout or paid service.
