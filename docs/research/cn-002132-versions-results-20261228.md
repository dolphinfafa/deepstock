# Effective date of the 002132 third-quarter revision

December 28, 2026 in China. Of the 108 cutoffs checked for
002132.SZ, **12 use September 2014 earnings**. The original five
dates still use the original signed amount. The later seven use
the update. No use anticipates the update in this series.
The conclusion is specific to one issuer and period. No C1
evidence grade, input or decision was changed.

## Establish the correction independently

The retained [original full report](https://static.cninfo.com.cn/finalpage/2014-10-28/1200342143.PDF)
has its summary on page 3 and consolidated year-to-date profit
statement on pages 17-18. The [updated report](https://static.cninfo.com.cn/finalpage/2015-03-23/1200730166.PDF)
has the same summary page, with its statement on pages 17-19.
The earlier directory contains 18 periodic entries with four
for Q3 2014 including the two shorter versions. It now labels
the initial version cancelled. Retain that label separately
from the information available in 2014.

Following the [dated plan](cn-002132-versions-plan-20261228.md)
and [bounded notice check](cn-002132-notice-plan-20261228.md),
the collection computer retained one free issuer directory
page with 16 entries and one [issuer correction notice](https://static.cninfo.com.cn/finalpage/2015-03-23/1200730163.PDF)
of 500,189 bytes. The two existing March listings agree across
both directories. The October entries show midnight. All three
relevant March records share March 23, with a one-second span.
Use the public day only. Neither the second nor the results of
the current download can establish first market receipt.

Pages 1, 10 and 11 of the notice confirm both publication
dates. The issuer attributes the change to accounting error
corrections for 2012 and 2013. Compare its summaries on pages
1 and 2 and the corresponding consolidated year-to-date tables
on pages 6 and 9. Two readers on each host reproduce the signed
amounts to the fen. Both the single quarter and year-to-date
amounts changed. The cumulative amount increased without
changing sign. The comparative cumulative amount stayed the
same. The two shorter versions were unnecessary.

## The 12 uses

| Cutoffs inclusive | Count | Fiscal role | Version published |
| --- | ---: | --- | --- |
| October 31, 2014 through February 27, 2015 | 5 | Current | October 28, 2014 |
| March 31, 2015 | 1 | Current | March 23, 2015 |
| October 30, 2015 through March 31, 2016 | 6 | Previous-year comparable | March 23, 2015 |

A publication on the cutoff itself cannot be used that day.
Synthetic cases cover that boundary, attaching the revised
amount to the earlier date, reversed order and duplicate terms.
The notice does not cure any [other release conflict](cn-primary-evidence-results-20261228.md).

## Offline reproduction

Run the [originals and windows check](../../scripts/report_cn_002132_windows.py)
in Conda deepstock. Run the quantitative command on the
collection computer and the server command at the native
development archive. Only the hashed notice receipt is shared.
Keep original amounts, documents and reader output in place.

```bash
python -B -m scripts.report_cn_002132_windows quantitative --save
python -B -m scripts.report_cn_002132_windows server --save
```

| Receipt | SHA-256 |
| --- | --- |
| Notice | `2694ef47da76c1d4836b5bdb4c7bc6914d7a7365e99d507364e0a8ff639cb023` |
| Dates | `22e2c088128cf4436a1486785f3210e470b11f664d6f7549d150c48080f24d0f` |
