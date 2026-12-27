# Dated titles behind every C1 fiscal advance

December 27, 2026. All 2,487 current report uses now have a
same-day full-report title. Across **all terms**, 1,394 months
have just one exact, unmarked title per component. Another 1,042
encounter report versions or special labels, 14 have a date gap
and 37 lack a timely prior annual. These are title checks only.
The [age analysis](cn-advanced-age-results-20261227.md) shows why
checking only missing values would be insufficient.

## Complete bounded source review

Apply the [fixed scope](cn-advanced-periods-plan-20261227.md)
to the 504 issuers, 1,000 dated current records and 2,069 dated
component identities. The original receipts confirm 486 unique
organizations. The archived name history identifies all remaining
18 issuers on actual disclosure dates. Nineteen public pages
confirm those names and codes, including a 37-entry search requiring
two pages. The combined lookup has 504 distinct organizations.

Within 633 disjoint issuer intervals there are 248,425 company
calendar days. Reuse 200 earlier windows with 257 verified pages
and 1,259 relevant entries. The 418 uncovered ranges for 383
issuers cover 195,069 of these days. Their 423 new pages bring
the inventory to 5,706 entries. Verify all response counts,
identities, dates, repeated paths and page digests. A complete
search in the four categories does not establish that an issuer
or the public archive has classified every document correctly.

## Outcomes at the historical cutoff

| History | Single unmarked dates | Versions or labels | Other dates | Missing annual | All |
| --- | ---: | ---: | ---: | ---: | ---: |
| Older period also complete | 1,174 | 912 | 13 | 0 | 2,099 |
| Added period complete | 220 | 130 | 1 | 0 | 351 |
| New gap | 0 | 0 | 0 | 37 | 37 |
| Total | 1,394 | 1,042 | 14 | 37 | 2,487 |

For 1,636 current uses only one unmarked full report appears.
The archive marks the exact copy cancelled on 786 uses. Another
19 have multiple copies that day, 40 have a later visible copy,
and six have an earlier-version qualifier. Present-day title
warnings cannot establish when a cancellation was visible.
Equal-cutoff documents are excluded for 33 current uses and four
annual uses. These overlap the classifications above.

The [initial pass](cn-advanced-supplement-plan-20261227.md) had
16 months with other dates. The exceptional title review checks
four literal file, code and title combinations. It adds the
[601208 third quarter](https://static.cninfo.com.cn/finalpage/2020-10-28/1208626100.PDF)
for two months, the [600354 duplicate label](https://static.cninfo.com.cn/finalpage/2020-11-13/1208736043.PDF)
and the [600721 revision](https://static.cninfo.com.cn/finalpage/2020-06-16/1207927085.PDF).
The October 28 revised half-year file for 601208 remains outside
its last relevant cutoff of September 30. Both the initial and
revised inventories have their own hashes.

Seven issuer dates account for the remaining eight unmatched
components. Six additional issuer days plus one existing search
yielded 93 announcements. Keep notices, offering materials and
a later comparative separate. Thirteen additional documents sit
outside the 2,207 visible full reports in the
[frozen public inventory](cn-advanced-documents-plan-20261227.md).
Multiple versions, the 149 comparative warnings and all 37 gaps
remain. No provider value was overwritten.

## Reproduction

On the server, after the original registers, use the deepstock
Conda environment. The [issuer reader](../../scripts/cn_advanced_directory.py)
and [cutoff check](../../scripts/report_cn_advanced_periods.py)
are offline in these commands.

```sh
python -B -m scripts.report_cn_advanced_periods --save
python -B -m scripts.capture_cn_advanced_documents server
python -B -m scripts.report_cn_advanced_age
```

- Initial calendar `15fa589f14496058ad48479720fbe56a22c006e78059d9514bc015e367fef161`
- Dated evidence `31eba68d73c43fd5ac96f2e90ad98e770e009003f504b6d51169a25bdc704862`
- Document descriptions `90e632e1fef1787fd8b257aa1c04fcf1127a91e2dfefb066380e9e9dd1f6fe42`

The quantitative computer uses `previous` and `additional` for
the two local inventories. Use the original host for document
verification. No new acquisition is needed to reproduce the
calendar. No score, sealed data, execution or change to admissions.
