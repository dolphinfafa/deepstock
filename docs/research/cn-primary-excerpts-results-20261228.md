# Same-day companion filings for missing C1 amount readings

December 28, 2026 in China. **20 more issuer-months** have
the correct signed amount in a current-period companion
file. Of the [810 additions outside the earlier broad count](cn-development-evidence-results-20261228.md),
737 already had separate numerical support. This brings the
total with numerical support to **757**. Within the 634
originally normal quoted observations the count rises from
589 to **594**. Each increment is a use of a document, with
five uses in the normal quoted group. All 810 had provider
arithmetic beforehand. Neither of the two original
[admission decisions](cn-monthly-coverage-20261225.md) changes.

## What was printed

The [frozen scope](cn-primary-excerpt-scope-20261228.md) retains
the 73 without numerical agreement. The 27 unread uses and
12 with no full report on the stamped date give 10 unique
questions by issuer, period and publication. Verify 17 unique
pages of earlier directory evidence in 15 intervals. Reuse
one held document, then verify the [four missing documents](cn-primary-excerpts-four-20261228.md)
on the quantitative computer, 1,317,149 bytes in all. Both
readers extract the signed series separately on the original
host without the matching supplier field. Require agreement on
the complete revenue and ownership rows, sign, all columns,
caption, code, legal issuer, duration and unit. Use the exact
currency columns only. Column numbers below include percentages.

| Issuer | Report | Page and column | Period read | Uses | Normal quoted | Supported as current |
| --- | --- | --- | --- | ---: | ---: | ---: |
| 002506 | [63013633](https://static.cninfo.com.cn/finalpage/2013-08-29/63013633.PDF) | 1, 1 | H1 2013 | 3 | 0 | 3 |
| 002506 | [63200110](https://static.cninfo.com.cn/finalpage/2013-10-28/63200110.PDF#page=3) | 3, 3 | First nine months of 2013 | 12 | 0 | 12 |
| 002228 | [1205545624](https://static.cninfo.com.cn/finalpage/2018-10-29/1205545624.PDF#page=3) | 3, 3 | First nine months of 2018 | 5 | 5 | 5 |
| 000066 | [60133778](https://static.cninfo.com.cn/finalpage/2011-10-29/60133778.PDF) | 1, 7 | First nine months of 2010, adjusted | 4 | 4 | 0 |
| 603863 | [1207671443](https://static.cninfo.com.cn/finalpage/2020-04-29/1207671443.PDF#page=2) | 2, 2 | Q1 2019 comparison | 2 | 2 | 0 |

For 000066, the 2011 report includes the previous year both
before and after adjustment. The two amounts differ. All six
monetary cells agree with [the full filing](https://static.cninfo.com.cn/finalpage/2011-10-29/60133792.PDF)
on page 1. The adjusted amount also agrees with its consolidated
comparison on page 11. The match is to the adjusted column.
The 603863 source is from 2020. Neither comparison establishes
an original disclosure at an earlier date.

## Remaining amount questions

| Cause | Issuer-months | Normal quoted |
| --- | ---: | ---: |
| [Rounded statements and listing documents](cn-revised-amounts-results-20261228.md) | 22 | 21 |
| Competing versions on the stated date | 6 | 6 |
| Directory one day earlier | 3 | 2 |
| Amount matching only a later release | 3 | 0 |
| Comparison only, above | 6 | 6 |
| No same-day companion in these directories | 13 | 5 |
| Total | 53 | 40 |

The 53 span 14 issuers and 34 cutoffs. The last 13 include
seven uses of the [two remaining scans](cn-scan-headings-results-20261228.md)
on 600242 and 600490. Six others concern 002450, 600734 and
603227. Keep each publication date. These results do not
amend the [641 primary matches or issuer checks](cn-issuer-printed-fields-results-20261228.md),
the 240 missing fiscal calculations, original releases,
suspension classifications or prices.

## Offline replay

Run in Conda deepstock. On the server verify the [inventory](../../scripts/cn_primary_excerpt_audit.py).
On the quantitative computer verify [four receipts](../../scripts/cn_primary_excerpt_files.py).
Use [column reads](../../scripts/cn_primary_excerpt_rows.py) on
the appropriate hosts. After copying only public receipts
and blinded readings to the server, run the [comparison](../../scripts/report_cn_primary_excerpts.py).
No download, account operation, original input write,
holdout observation, ranking, return or trial is needed.

```bash
python -B -m scripts.cn_primary_excerpt_audit --save
python -B -m scripts.cn_primary_excerpt_files --save
python -B -m scripts.cn_primary_excerpt_rows quantitative --save
python -B -m scripts.cn_primary_excerpt_rows server --save
python -B -m scripts.report_cn_primary_excerpts --save
```

| Register | SHA-256 |
| --- | --- |
| Directory | `5e9f51165bcd046e56e0ef44d0fa8bf286ba64f7dcd89a222386f2e565990e69` |
| Quantitative files | `26dfa019cfcb0d2462139c1899b14cc1f7bbdb4a1d7350493897f09186d16b26` |
| Quantitative fields | `1775d8e7d2d324f088952ad01c2ef97d13d2617e669949cee64f1d6dc0f620b9` |
| Server fields | `b6927ed285f561688a5a6285b3d9e7224faf580075519826192399e406657e8b` |
| Combined check | `847de825806dfcf88db5b6e20e62eca0116b668a38d1a3ac26cca9900dc37432` |
