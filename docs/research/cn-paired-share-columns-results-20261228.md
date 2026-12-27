# Reading both sides of a public share table

December 28, 2026 in China. Of 20 periodic reports with a
share movement candidate, **15** have readable original
rows in both positional readers. **Nine** have balanced
opening and closing blocks with no contradictory recognized
ratios or subtotals. **Seven** also have the required
printed issuer, period, share unit and ordinary publication
status. These are dated public observations only.

## What qualifies

Follow the [column scope](cn-paired-share-columns-plan-20261228.md).
Forty-eight documents with movement or beginning and
ending balance leads account for 94 pages on the
quantitative host. In 29 pages every extracted cell
agrees. The others can include unrelated notes or merged
headings. Do not discard a readable table because the
two readers position its caption differently. Verify the
before and after titles on both sides and require matching
quantity and ratio headers, row sequence and every cell in
the relevant rows. Keep the [image results](cn-paired-share-scans-results-20261228.md)
outside the two-reader evidence.

- [Physical rules](../../scripts/cn_paired_table_rules.py)
  come from the original PDF paths. The same cells hold the
  independent positioned text on the same grid. Merge
  duplicate borders within 2.8 points of the first edge.
  Require fully specified integral counts, exact restricted
  plus unrestricted totals and domestic plus other disclosed
  classes. Test printed proportions at their displayed
  half-unit precision and present change subtotals. Do not
  convert an empty restricted balance into zero.
- Read the [ten-column tables](../../scripts/cn_paired_table_readings.py)
  with the prescribed before and after quantity columns.
  Opening and closing refer to the report window. Preserve
  all readings locally. A later report is not proof of
  timely publication on the reference date.

| Issuer | Report end | Publication | Physical page |
| --- | --- | --- | --- |
| 600109 | 2013-12-31 | 2014-03-15 | [49](https://static.cninfo.com.cn/finalpage/2014-03-15/63679841.PDF#page=49) |
| 601838 | 2018-12-31 | 2019-04-25 | [62](https://static.cninfo.com.cn/finalpage/2019-04-25/1206094512.PDF#page=62) |
| 600933 | 2020-06-30 | 2020-08-19 | [36](https://static.cninfo.com.cn/finalpage/2020-08-19/1208194761.PDF#page=36) |
| 603421 | 2020-06-30 | 2020-08-26 | [34](https://static.cninfo.com.cn/finalpage/2020-08-26/1208246295.PDF#page=34) |
| 600378 | 2020-06-30 | 2020-08-28 | [44](https://static.cninfo.com.cn/finalpage/2020-08-28/1208275955.PDF#page=44) |
| 603603 | 2020-06-30 | 2020-08-29 | [50](https://static.cninfo.com.cn/finalpage/2020-08-29/1208321907.PDF#page=50) |
| 601127 | 2020-06-30 | 2020-08-29 | [40](https://static.cninfo.com.cn/finalpage/2020-08-29/1208326809.PDF#page=40) |

## Leave the exceptions visible

- The 601838 correction on May 11 has identical observed
  labels and cells. Keep its distinct publication time.
  002358 has arithmetic support but incomplete printed
  identity, period and unit checks. The marked 002357
  report fails an opening percentage and the period and
  unit checks. Neither is admitted by arithmetic alone.
- Keep the missing restricted readings on 600110,
  601002 and 603269. The 601828 opening domestic
  quantity is incomplete and another share class matters.
  The 603813 quantities do not meet the integer syntax.
- 600023, 600026, 603839, 603838 and 603602 lack a complete
  single-page table under these column tests. The last two
  span a page break. Other dates or [earlier printed tables](cn-turnover-earlier-results-20261227.md)
  remain separate. No change to a daily source.

Reproduce on the quantitative computer in Conda deepstock
using the original pinned PDFium and pypdf modules.

```bash
python -B -m scripts.cn_paired_table_rules --save
python -B -m scripts.cn_paired_table_readings --save
```

Rules SHA-256 `3a56300e69229c9acf72736b9b6a557eec9241f99448cd238562c07a829e902d`.
Readings SHA-256 `eeb757081571e60d2860129c614eb0d4ad23b461a352e0d241856baba75c207a`.
Next compare the [change notices](cn-paired-share-action-results-20261228.md).
