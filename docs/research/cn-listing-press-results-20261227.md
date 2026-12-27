# Twelve C1 listing exceptions on their original dates

December 27, 2026. Every missing quote in the 74 intervals has
an earlier dated explanation **only if** we accept both the
pre-2010 issuer notes outside the original window and prior media
dates. The [fixed issuer register](cn-listing-dates-results-20261227.md)
continues to support 28,903 of 28,915 dates. Neither explanation
establishes when a participant saw the decision. No price,
availability, status or admission changes.

## Twelve original issuer-days

The [plan](cn-listing-press-plan-20261227.md) was recorded
after discovering two additional articles. The original dates
are unchanged. The server replayed the original 2,674 sessions
and verified each interval, announcement, preceding halt, version
and daily exception against the original hashes. The public checks
below are manual readings of current pages. They are separate
from the retained historical directory. The earlier halt-collection
stop remains in effect.

| Code | Effective | Sessions at issue | Original clock relative to those sessions | Additional evidence |
| --- | --- | --- | --- | --- |
| 000156 | Apr 13, 2006 | Jan 4, 5, 6, 2010 | later, later, same day | [Apr 30, 2008](https://disc.static.szse.cn/disc/disk01/finalpage/2008-04-30/4cb138ed-7a70-4268-8161-0d9a96f10e33.PDF#page=1) |
| 000403 | Apr 27, 2007 | Jan 4, 5, 2010 | later, same day | [May 4, 2009](https://static.cninfo.com.cn/finalpage/2009-05-04/52034098.PDF#page=1) |
| 000732 | May 11, 2007 | Jan 4, 5, 2010 | later, same day | [Apr 25, 2008](https://static.cninfo.com.cn/finalpage/2008-04-25/39118780.PDF#page=1), consistent with [Oct 14, 2008](https://static.cninfo.com.cn/finalpage/2008-10-14/44159334.PDF#page=3) |
| 000820 | Apr 28, 2011 | Start | same day | [Apr 27 at 17:39](https://m.cj.sina.cn/page/aHR0cDovL2ZpbmFuY2Uuc2luYS5jb20uY24vc3RvY2svcy8yMDExMDQyNy8xNzM5OTc2MDkwMy5zaHRtbA?from=redirect) |
| 000545 | May 7, 2012 | Start, session four | same day | [May 6 at 17:55](https://finance.sina.cn/sa/2012-05-06/detail-ikftssan7113347.d.html) |
| 000693 | Jul 13, 2018 | Start | same day | [Jul 13 at 06:56](https://finance.sina.com.cn/stock/s/2018-07-13/doc-ihfhfwmu3448235.shtml), same day in the original comparison |
| 000939 | May 13, 2019 | Start | same day | [May 12 at 17:44](https://www.cs.com.cn/ssgs/gsxw/201905/t20190512_5948371.html) |
| 000760 | Jul 6, 2020 | Start, session four | same day | [Jul 5 at 20:01](https://finance.sina.com.cn/stock/s/2020-07-05/doc-iircuyvk2149880.shtml) |

The pre-2010 notices refer to existing suspensions. Their
publication dates do not imply knowledge on the original start
days. The dates are before the January 2010 observations. Keep
the stricter confirmation date for the earlier source conflict.

## What changes with the press

All clocks use China time. We checked the issuer and effective
date in all five [original articles](cn-listing-publication-20261227.csv).
For 000545 we also read the same mobile page without the display
parameter. The 000693 [issuer decision](https://disc.static.szse.cn/download/disc/disk01/finalpage/2018-07-13/40f49187-2d30-44a2-a031-e8b8d8ec5208.PDF#page=1)
records receipt on July 12. Do not use private receipt as public
release. Two other news roundups explicitly name the issuer
under its historical warning abbreviation and give July 13 as
the effective date of suspension of listing.

- [Yicai](https://www.yicai.com/news/5438691.html) displays
  July 12 at 18:35:15. The issuer appears under its own heading
  with the dated decision in the following paragraph. No separate
  update time was established.
- [National Business Daily](https://www.mrjjxw.com/articles/2018-07-12/1234551.html)
  displays July 12 at 21:07 and an update on January 23,
  2019 at 01:17. The specific company paragraph gives the year
  and effective date. The later update prevents attributing this
  exact wording to the first version.

Both may reflect a common upstream source. There is no preserved
contemporaneous receipt of either version. A reported article
timestamp cannot establish publication of a particular passage.

| Scenario | Supported | Still open | Month-end | First next session | Second to fifth | Other |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed | 28,903 | 12 | 715 | 714 | 2,841 | 24,633 |
| Plus three earlier issuer notices | 28,910 | 5 | 715 | 714 | 2,841 | 24,640 |
| Plus those notes and original media | 28,914 | 1 | 715 | 714 | 2,843 | 24,642 |
| Also Yicai alone | 28,915 | 0 | 715 | 714 | 2,843 | 24,643 |
| Also National Business Daily alone | 28,915 | 0 | 715 | 714 | 2,843 | 24,643 |
| Both additions | 28,915 | 0 | 715 | 714 | 2,843 | 24,643 |
| Earlier issuer notes and only the two new outlets | 28,911 | 4 | 715 | 714 | 2,841 | 24,641 |

Seven early issuer-days fall outside the monthly review slots,
as do three subsequent starts. The two fourth-session cases have
a halt on the preceding cutoff and on each of the next three dates.
Both then have no quote on the fourth and fifth. Including both
new sources changes one other date only. No inference about
a month's tradability follows from these comparisons.

## Offline verification

Run the [reconciliation](../../scripts/report_cn_listing_press.py)
on the development server using the original reader environment
in deepstock Conda. The command is
`python -B -m scripts.report_cn_listing_press --cache artifacts/takeover-20261224/filing-readers30/listing --save`.
The script verifies the original local evidence and joins the
two additional manual references. It cannot verify past website
content or reconstruct a publication delivery timestamp.

- Additional references `e92a862a66c12c14926cb8082469d1efd077bfdd74183e1043896ec0c40de1fd`
- Exception records `ae0cd4f0faaa123e744e9e4817f6fff78d4ed96684b31ea0d14caeaa7ed40eb6`
- Result `16b9db42a1bc9762702abe97c0c82b8eb179817b03257e2f5ff799c313fe9df3`
