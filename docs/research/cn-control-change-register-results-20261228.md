# A constant denominator is possible but not uniquely identified

December 28, 2026 in China. Under the
[fixed nine-period test](cn-control-change-register-plan-20261228.md)
the 44 BaoStock readings on 002564 from March 11 through
May 14, 2014 are jointly consistent with more than one
constant whole-share amount. The same statement holds
separately for the Tushare readings. None of the published
[Sina class tests](cn-control-secondary-ledger-results-20261228.md)
matches the second series in this interval.

## Limits of the second public lead

A [visible stock structure preview](https://basic.10jqka.com.cn/002564/equity.html)
shows seven changes from December 2013 through December 2014.
The quantitative host's only normal public request returned
HTTP 403. No retry or alternate access. No original response
body is held. Keep the refusal receipt separate from the earlier
preview. The preview is a lead only. Its displayed unit gives a
sensitivity of half a million shares on either side. No precision
beyond the display was used or inferred from an underlying file.

Among the seven ranges only the March 11 preview interval
overlaps the common second-series possibilities in the 44-day
period. None overlaps the first-series possibilities there.
This is weak evidence, insufficient for recovery of an amount
or its original publication time. A current preview cannot
substitute for an archived original.

## Calendar controls

| Interval begins | Positive | Other | Compatible preview dates for the second rate |
| --- | ---: | ---: | --- |
| 2014-01-01 | 41 | 0 | 2013-12-31 |
| 2014-03-07 | 2 | 0 | 2013-12-31 |
| 2014-03-11 | 44 | 0 | 2014-03-11 |
| 2014-05-15 | 6 | 0 | 2014-05-15 |
| 2014-05-23 | 9 | 69 | 2014-05-23 and 2014-06-30 |
| 2014-09-12 | 73 | 0 | 2014-09-12 |
| 2014-12-31 | 65 | 8 | 2014-12-31 |
| 2015-04-23 | 161 | 10 | 2014-12-31 |
| 2015-12-31 | 1 | 0 | None |

Each test intersects the exact integer inequalities under its
own rate precision. Within each fixed block both sets of rates
pass separately. None of the second-series intersections is
unique. Strict and inclusive boundaries give identical flags.
No raw result from that intersection is printed, exported or
applied to any field. Retain the [director tests](cn-control-director-limit-results-20261228.md)
and all original admission limits separately.

## Offline checks

Run the first module on the quantitative computer and the
second on the server, using Conda deepstock and `--save`.

- `scripts.cn_control_change_register`
  `e4f9896f0410deb78077339684e4f6c3a2a5ce63354e24306caf06d430a4d276`
- `scripts.report_cn_control_common_shares`
  `6bf2b5af61d260b9ec8cee83d4e0a91b1566a0b46f00b8ce2562f44f54457d86`
