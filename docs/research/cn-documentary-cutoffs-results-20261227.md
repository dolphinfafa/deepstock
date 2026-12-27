# Historical earnings evidence inside the quoted C1 gaps

December 27, 2026. The [subset plan](cn-documentary-cutoffs-plan-20261227.md)
retains all missing values. Of the 140 originally normal, quoted
observations with missing fiscal calculations, **31 have dated
witnesses without an earlier release warning, 14 have documentary
cautions and 95 have no strictly earlier annual report**. These
are evidence counts, without any claim of admission.

The [complete diagnostic](cn-activity-components-results-20261227.md)
uses the same dates. Reconstruct the 97 original monthly totals
from [the former listings](cn-historical-disclosures-20261226.md)
and [the other 26 cases](cn-residual-terms-results-20261227.md).
Recheck all 287 terms, including two annual-only months, in
integer fen. Cross-check the [original directory](cn-missing-chronology-results-20261227.md),
dated titles and signed tokens. A second witness replaces a
comparative only in a separate research record after both amounts
are independently checked for equality. All 97 totals are identical.
The revised witnesses cite 49 full documents. The 45 quoted
normal cases cite 32 documents for 133 roles, including a single
annual-only calculation.

| Evidence or obstacle | All gaps | Original normal with quote |
| --- | ---: | ---: |
| 600087.SH, earlier exchange lifetime | 30 | 6 |
| 601268.SH, original reports | 37 | 12 |
| 601268.SH, additional 2010 original | 4 | 4 |
| 001872.SZ, unchanged comparison | 5 | 5 |
| 002052.SZ, first quarter | 4 | 4 |
| 001872.SZ, different comparison | 6 | 3 |
| 002052.SZ, forecast correction | 2 | 2 |
| 002052.SZ, later accounting correction | 6 | 6 |
| 601558.SH, prior comparative only | 3 | 3 |
| FY2019 report on the cutoff date | 27 | 13 |
| FY2019 report later | 116 | 82 |
| Total | 240 | 140 |

## Do not move the date of a fact

- Under the earlier 600087.SH identity, the original quarterly
  sources suffice. The FY2012 report and 2013 first-quarter
  statement dated April 20, 2013 concern different periods.
  Keep the original versions at each cutoff and the later
  listing outside the historical record.
- For 601268.SH the [October 22, 2010 report](https://static.cninfo.com.cn/finalpage/2010-10-22/58554677.PDF#page=13)
  now supplies an independent comparison for December 2011 and
  the first three months of 2012. The comparison published on
  October 25, 2011 remains in the first register on that date.
- The reports now indexed under 001872.SZ were issued under
  000022.SZ. All six differences involve the first or second
  quarter comparisons in the 2018 releases. Preserve the
  common-control combination explanation on the later dates.
  The nine-month comparison is unchanged for the other five.
- The [August 18, 2012 correction](https://static.cninfo.com.cn/finalpage/2012-08-18/61440883.PDF)
  at 002052.SZ concerned a forecast. Both versions of the
  half-year report agree. The [August 19, 2014 correction](https://static.cninfo.com.cn/finalpage/2014-08-19/1200136715.PDF#page=2)
  to the 2012 third quarter postdates all six affected months.
  A present cancellation label cannot date the withdrawal.

## What the Sinovel IPO documents actually cover

The unfiltered October 2010 through March 2011 directory contains
28 announcements on one page. Retain the earlier negative search
for a 2010 third-quarter report. Added evidence consists of
three public originals, 27,694,391 bytes and 439 physical pages.
The [listing notice](https://static.cninfo.com.cn/finalpage/2011-01-12/58892130.PDF#page=4)
of January 12 names January 13, 2011 as the listing day.
Page 11 still references June 30, 2010. The [prospectus](https://static.cninfo.com.cn/finalpage/2011-01-12/58892131.PDF#page=195)
identifies the first half of 2010 and the preceding three annual
periods on pages 195 and 330. The income statement on pages
196-197 contains the consolidated parent amount in yuan.
Page 199 reports a different standalone result in yuan.

Check [attachment II](https://static.cninfo.com.cn/finalpage/2010-12-24/58821424.PDF#page=7)
dated December 24, 2010 against the physical scans. Two readers
agree that 24 of its 93 pages have no native text. Local OCR
covered those 24, including noisy tables. Visual checks of
pages 2, 3, 4, 7 and 15 confirm the index, scope, opinion,
consolidated statement and standalone statement. The first
numeric column on both statements is January through June.
Both totals match their respective prospectus rows. A September 30
date in the note on page 46 is a bank bill maturity. A reference
on prospectus page 65 concerns a shareholder. None establishes a
January through September parent amount. This conclusion is
limited to the sources and pages examined.

Keep the earlier-year cumulative comparative in the [2011 third
quarter report](https://static.cninfo.com.cn/finalpage/2011-10-31/60140358.PDF#page=14)
in column four on pages 14 and 15, available only from its
October 31, 2011 publication under the original timing rule.
It cannot supply a standalone 2010 report.

## Reproduction

Use the existing deepstock Conda environment and filing readers
on the development evidence host. The following modules operate
offline. The individual lookup accepts both `--symbol` and
`--cutoff`. It returns the historical documents or a missing
annual status. Retrospective cancellation labels, later
corrections and the diagnostic mask are kept out of that lookup.
No raw amounts are written into a strategy feed.

| Module and options | Evidence SHA-256 |
| --- | --- |
| [IPO coverage](../../scripts/report_cn_ipo_coverage.py) `--refresh --save` | `812f500c23a76c248c865819a39e72b52e3a46fd6fdcf53acb2580a1dba9fb20` |
| [Cutoff witnesses](../../scripts/report_cn_documentary_dates.py) `--save` | `0e97f44ce9966dc0fecae6f31f560a65a3c5e691f5234ef20d73a6d38ba96e7b` |
| Prior documentary chronology | `fba9a8c57aca21edf1c87e4859939620f5536bc89d3dd89559ea9dd2d49912eb` |
