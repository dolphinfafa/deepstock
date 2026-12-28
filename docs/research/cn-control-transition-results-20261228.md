# Original turnover checks now cover both previously unmatched primary intervals

December 28, 2026 in China. The [registered comparison](cn-control-transition-plan-20261228.md)
reopens the original four control series. It adds the
[002357 interim balance](cn-control-early-borders-results-20261228.md)
and [later 002563 disclosures](cn-control-final-period-results-20261228.md).
It leaves both original C1 admissions failed.

## What changed

| Code | Positive days | Different rates | Tushare rate fits its daily float | Fits any tested primary denominator | BaoStock rate fits any tested denominator | Other calendar dates |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 002357 | 238 | 152 | 238 | 238 | 238 | 0 |
| 002358 | 224 | 0 | 224 | 224 | 224 | 14 |
| 002563 | 487 | 52 | 268 | 487 | 487 | 2 |
| 002564 | 402 | 153 | 402 | 402 | 358 | 87 |
| Total | 1,351 | 357 | 1,132 | 1,351 | 1,307 | 103 |

The primary adds 23 and 65 days. The second adds the same
65 days on 002563. The 23 earlier primary observations matched
the interim open class exactly. On the second series the
first 26 days before the February 18 listing already fitted
a later annual statement. Keep all prior matches including
ties. Five new primary comparisons hit a rounding boundary.
The 219 positive days from April 16, 2014 to March 11, 2015
on 002563 agree across rates but disagree with that day's
recorded float. These form a separate question.

The [old chronology](cn-control-release-bases-results-20261228.md)
of the 357 differences remains unchanged. Of the second-feed
observations, 213 have later-only evidence among the tested
sources, 100 have earlier evidence, and 44 have no match
from March 11 through May 14, 2014 on 002564. A fit can use
an alternative balance, a conditionally constructed class or
a disclosure published later. Never treat the union as a
point-in-time source. No C1 rank, return or input was produced.

## The two changes on 002563

| Public ID | Announcement | Page | Date represented | Reading |
| --- | --- | ---: | --- | --- |
| 1201518146 | 2015-08-29 | 29 | 2015-06-30 | Interim close agrees with prior April distribution |
| 1201604070 | 2015-09-17 | 2 | 2015-09-25 | Registration September 24, each share class doubles on listing |
| 1201710121 | 2015-10-21 | 5 | 2015-10-26 | Award July 29, restricted issue increases total only through locked class |
| 1202089161 | 2016-03-29 | 48 | 2015-12-31 | Annual close matches post-issue balances |

Two readers agreed on 24 of 28 full table rows. The independent
checks of cell values and class totals passed. The blank
unrestricted change is preserved with matching endpoints.
All five cross-table links agree in all three classes.
The three September 26 documents 1201639521, 1201639525 and
1201639526 concern restricted awards. Two mention September 24
and none mentions September 25 in the tested date format.

Both original daily quantities, issued and circulating,
match the post-distribution amounts for 16 positive dates
and the post-issue amounts for the last 49. Unrestricted
shares alone do not distinguish these two regimes. Both
rates fit across all 65 dates. Keep the separate announcement,
registration, award, listing and report dates.

## Offline receipts

Use Conda deepstock and `--save`. Run the first module on
the quantitative host and the second on the server.

- `scripts.cn_control_final_balances`
  `52b3a4c73447a9e62a5b1e20b88be5bae80cff6fe14cee6b812cf2914e19ec93`
- `scripts.report_cn_control_transitions`
  `7bb8d21dc295932726ff02840471a6bd9f56552a7967298d2016af5407d86e31`
