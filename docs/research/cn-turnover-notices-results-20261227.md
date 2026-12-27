# Three repeated C1 share discrepancies in dated disclosures

December 27, 2026. **The 219 Senma observations have a common
turnover denominator of 70 million shares.** The dated registration
shows that exact number after a restriction. Both reported market
values use 670 million. The other two cases involve different
price precision and scale. Keep arithmetic and what was known at
the time separate.

Follow the [notice plan](cn-turnover-notices-plan-20261227.md)
and [daily comparison](cn-turnover-controls-results-20261227.md).
The seven CNINFO windows have 221 rows across ten receipts.
Read 23 selected PDF originals twice, 732 physical pages per
reader. Compare 13 material pages across PDFium and pypdf,
including the table and effective-date markers. Check adjacent
exchange sessions separately. All dates below use China time.

## 000901.SZ from January 4 to April 1, 2010

The [September 2009 table, page 21](https://static.cninfo.com.cn/finalpage/2009-09-19/57071157.PDF#page=21)
reports 221,759,998 unrestricted and total shares. The
[2009 annual report, page 7](https://static.cninfo.com.cn/finalpage/2010-03-26/57730764.PDF#page=7)
shows the same closing count. The first document precedes all
57 observations. The second was only dated March 26.

The 57 turnover intervals at four decimals admit 221,758,846
through 221,760,216 shares. Six decimals in the other archive
narrow this to exactly 221,759,998. The two market values fail
against the rounded daily close on all 57. Both reproduce on
the [indicator table's own price](cn-indicator-identity-results-20261227.md).
April 2 has no such issue. The 57 dates are in warm-up.

## 002563.SZ from April 16, 2014 to March 11, 2015

The [first release](https://static.cninfo.com.cn/finalpage/2014-03-10/63650795.PDF#page=1)
set March 12 for 600 million shares. The original series changes
from 70 million to 670 million on that date. An
[April 1 commitment, page 2](https://static.cninfo.com.cn/finalpage/2014-04-01/63763175.PDF#page=2)
extends the restriction through March 11, 2015. The
[completed registration, page 1](https://static.cninfo.com.cn/finalpage/2014-04-16/63850640.PDF#page=1)
reports a drop in unrestricted shares from 596,492,022 to
70,000,000 with the total unchanged at 670,000,000. Keep those
intermediate classifications distinct.

On each of 219 observations both source share columns show
670 million. The individual market values jointly imply exactly
670 million using the raw closes. The four-decimal turnover
intervals intersect at 69,999,972 through 70,000,000 shares.
The six-decimal ones intersect at 70,000,000 through 70,000,001.
Their sole common integer is the registered unrestricted count.
The April 16 notice is dated on the first discrepancy. It precedes
the remaining 218, including all 11 monthly cutoffs. Its exact
intraday availability remains unknown.

The [interim report, page 28](https://static.cninfo.com.cn/finalpage/2014-08-27/1200172906.PDF#page=28)
and [annual report, page 44](https://static.cninfo.com.cn/finalpage/2015-03-17/1200706614.PDF#page=44)
corroborate the figures at different publication dates. The
[March 11, 2015 notice](https://static.cninfo.com.cn/finalpage/2015-03-11/1200687041.PDF#page=1)
announces March 12 as the new release date. The mismatch ends
on March 12. The annual report is later still.

## 002862.SZ from July 2 to August 24, 2020

The [April notice](https://static.cninfo.com.cn/finalpage/2020-04-08/1207461689.PDF#page=1)
describes 44,340,000 shares available on April 13. The
[distribution effective May 29, page 2](https://static.cninfo.com.cn/finalpage/2020-05-23/1207851921.PDF#page=2)
takes total shares from 80 to 120 million and unrestricted shares
from 42,890,300 to 64,335,450. It lists 48,914,550 locked executive
shares separately from 6,750,000 other restricted shares.
The [interim table, pages 35 and 36](https://static.cninfo.com.cn/finalpage/2020-08-19/1208196082.PDF#page=35)
uses 113,250,000 unrestricted and 6,750,000 restricted. The
difference between the unrestricted counts equals the executive
category exactly. No actual release of those shares is inferred.

| Original interval | Days | Printed unrestricted | Implied by capitalization | Implied total |
| --- | ---: | ---: | ---: | ---: |
| July 2 through August 18 | 34 | 643,354,500 | 64,335,450 | 120,000,000 |
| August 19 through August 24 | 4 | 1,132,500,000 | 113,250,000 | 120,000,000 |

All 38 reported total counts are 1.2 billion. The four-decimal
turnover bounds include the respective counts implied by market
values. The other distributor prints the same rates with two
trailing zeros. No common integer exists at six-decimal precision
in either interval. Agreement between the two displays adds no
such precision.

The May distribution precedes all 38 dates. The interim report
is dated August 19. Only three cases follow it. For July 31,
the only affected month-end, retain only the earlier disclosure.
The [August 19 proposed transfer](https://static.cninfo.com.cn/finalpage/2020-08-19/1208196090.PDF#page=1)
was conditional. The [August 25 notice](https://static.cninfo.com.cn/finalpage/2020-08-25/1208233889.PDF#page=1)
also addresses pledges. Neither establishes the cause of a data
refresh. July 1 and August 25 have counts at the expected scale.

## Reproduction

Run `python -B -m scripts.report_cn_turnover_notices --refresh --save`
under deepstock on the server with the two PDF readers. The
[offline check](../../scripts/report_cn_turnover_notices.py)
requires the same issuer map, original documents, native readings
and dated pairs. The register hash is
`d57c10c0e8bafe6e82c1275ca19f3788388daed36661ef8bc678168b95f5a312`.
No adjustment, eligibility, order, price assumption or performance
calculation follows from these diagnostics.
