# Exact issuer days that lacked the earlier full report

December 27, 2026. The [all-category plan](cn-preceding-unmatched-plan-20261227.md)
found **one revised Q1 filing** missing from the periodic categories.
It affects six references. Keep the original dates, the negative
results and the revision warning. No monetary field or strategy input
was supplied by this directory test.

## Which issuer dates

The [earlier evidence](cn-preceding-comparison-plan-20261227.md)
has 129 references without an exact periodic date. A past report
appears on 81 of them and there is no report visible for 48. The
corresponding roles are seven current, 28 annual and 94 earlier
interim. They cover 119 issuer-months, including 22 already missing
an arithmetic component. That leaves 97 otherwise complete months.
All 32 distinct comparison terms have separate issuer dates across
29 issuers. The 14 dates with no same-day periodic entry account
for 60 references.

## What changed with a broader directory

Across 25 retained directories, four of the 32 issuer days
were already available under the same unfiltered request. They
use five pages, three dates in the later-period notice archive
and one in the earlier document archive. The older format records
the digest of the compressed response only. Its own reader verifies
the request, organization, compressed file, dates, page order and
record count. A first attempt to use the newer raw-byte check
on that receipt stopped. Reuse all verified pages on resume.
The 28 additional issuer days use 30 pages. The full 35-page
inventory has 503 distinct dated entries. None of the 32 days
is empty across all categories.

The original 38 same-day entries agree exactly on issuer,
organization, path, title, time and size. Keep all 17 summaries
or short forms, 16 records for other years and five for other
fiscal periods out of the full-report evidence.

| First matching label | Entries | Issuer dates | References to those dates |
| --- | ---: | ---: | ---: |
| Existing periodic entry | 38 | 18 | 69 |
| Additional matching full title, revised | 1 | 1 | 6 |
| Offering or listing notice | 15 | 8 | 33 |
| Correction or adjustment language | 46 | 18 | 72 |
| Other statement or audit language | 47 | 16 | 48 |
| Other titles | 356 | 28 | 114 |

Only the entry column is additive. A date may contain several
kinds of disclosures. Title language alone cannot attribute a
correction to a particular fiscal period, entity or line.
The [600870 first-quarter revision](https://static.cninfo.com.cn/finalpage/2017-08-30/1203896353.PDF)
has a publication date of August 30, 2017. It is outside the
earlier fixed full-report set. No new report or other attachment
was requested for this step.

## Reproduction

On the development archive in Conda deepstock, run
`python -B -m scripts.report_cn_preceding_alternatives --save`
and `python -B -m scripts.report_cn_preceding_dates --save`.
Both commands default to offline verification. The
[periodic](../../scripts/report_cn_preceding_alternatives.py)
and [all-category](../../scripts/report_cn_preceding_dates.py)
checks reproduce `8a38adeff803c50d9ff71fa4cb157c7f021beca8c675a86afe2b7babee5ac4be`
and `df7ea32004aa4ade831d1ec514f60ec6abeacba15ecf42b3f9acbe52e3ae83fb`.
