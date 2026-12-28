# What the opening restrictions explain on 395 dates

December 28, 2026 in China. The [offline replay](../../scripts/report_cn_monthly_opening_classes.py)
re-read original daily and limit rows on 877 dates.
It matches all 1,426 first listings and all 58 mature
exceptions. No opening price was restored or replaced.
A first observed daily price inside an allowed auction
range does not prove that the price was set during that
auction. The [original controls](cn-band-results-20261226.md)
and the [admission decision](cn-monthly-coverage-20261225.md)
are unchanged.

## The 337 first listings outside the supplied band

| Issuer evidence | Cases |
| --- | ---: |
| Earlier complete IPO evidence with exact issue-register match | 316 |
| Earlier complete IPO evidence with printed amount only | 5 |
| Incomplete or conflicting literal readings | 7 |
| Only a cancelled title | 2 |
| Current statement available on listing day only | 1 |
| Merger or absorption | 4 |
| Separation | 2 |

The [planned comparison](cn-monthly-opening-classes-plan-20261228.md)
first retained the 326 exact provider amounts. The
daily references agree in all cases. The supplied
endpoints fit ordinary ten-percent calculations with
direct rounding in 318 cases and the [half-fen
difference](cn-band-results-20261226.md) in eight.
This provider check includes seven literal exceptions,
two cancelled titles and one same-day current paper.

The separate [issuer review](cn-issue-results-20261227.md)
reproduced both textual readings for all 362 earlier
subjects, including the 20 earlier issuer-only amounts.
The five additional outside cases are [002329](https://static.cninfo.com.cn/finalpage/2010-01-05/57467561.PDF),
[002330](https://static.cninfo.com.cn/finalpage/2010-01-05/57467675.PDF),
[002331](https://static.cninfo.com.cn/finalpage/2010-01-05/57467990.PDF),
[002332](https://static.cninfo.com.cn/finalpage/2010-01-11/57487617.PDF) and
[002333](https://static.cninfo.com.cn/finalpage/2010-01-11/57487915.PDF).
Their amounts match the daily references to a fen,
and all five ordinary endpoint pairs and early opening
checks reproduce. The six special transactions do not
receive an IPO amount. The eleven originally missing
supply rows remain missing.

## Contemporaneous market rules

- For the 252 early Shenzhen and 50 early Shanghai
  matches in 2010 through 2012, all 302 observed prices
  fall inside their indicative historical ranges. For
  Shenzhen see the [2006 text](https://www.szse.cn/disclosure/notice/general/t20060515_499577.html),
  [2011 exchange explanation](https://investor.szse.cn/video/t20110720_537881.html)
  and [2012 rules, page 10](https://docs.static.szse.cn/www/disclosure/notice/general/W020180328432730577292.pdf#page=10).
  The Shenzhen opening ceiling here is nine times the
  issue reference. No Shanghai-style floor is imputed.
- For Shanghai the historical opening range is 50 to
  900 percent. The [2007 amendment text](https://www.110.com/fagui/law_288591.html)
  and [contemporaneous report](https://finance.sina.com.cn/stock/y/20070425/02593536444.shtml)
  give the change to the earlier ceiling. The [later
  exchange notice](https://www.sse.com.cn/lawandrules/sselawsrules/repeal/rules/c/c_20210531_5478087.shtml)
  identifies the prior circular and its repeal. Treat
  the calculation as a historical range check. A current
  rule or an issue amount is insufficient to certify
  an individual order.
- For January 17 through February 19, 2014 the earlier
  [Shenzhen circular](https://www.szse.cn/disclosure/notice/company/t20140127_508750.html)
  and [Shanghai notice](https://big5.sse.com.cn/site/cht/www.sse.com.cn/aboutus/mediacenter/hotandd/c/c_20150912_3988714.shtml)
  dated December 13, 2013 describe the opening range
  from 80 to 120 percent of the issue price. All 18
  Shenzhen and six Shanghai cases equal the indicative
  upper bound to the fen. Every one has a separate
  blocked opening clock. A daily open can also come
  from subsequent continuous trading. Do not substitute
  a later or a full-session range.

## The remaining 58 and the calendar

[Earlier notices](cn-opening-notices-20261225.csv) are
dated before the day for 56 of 58 mature securities.
000509.SZ on January 14, 2014 and 000520.SZ on
December 18, 2015 remain same-day. There are 43
[restoration-date exceptions](cn-monthly-listing-edges-results-20261228.md),
one delayed first quote for 000520 and 14 other notices.
These include 26 records with a second clock issue.

| Calendar role | First listing | Mature | Total | Separate timing block |
| --- | ---: | ---: | ---: | ---: |
| Prior month-end | 2 | 3 | 5 | 4 |
| First session | 0 | 0 | 0 | 0 |
| Sessions two to five | 14 | 6 | 20 | 16 |
| Other | 321 | 49 | 370 | 75 |
| Total | 337 | 58 | 395 | 95 |

Of the 16 first listings in the two affected calendar
groups, 15 have earlier complete issuer evidence and
one is a merger. The 95 timing blocks overlap the
existing 2,990 opening exclusions. No new exception
or trading instruction is introduced.

Reproduce after the transition check on the server
in Conda deepstock with
`python -B -m scripts.report_cn_monthly_opening_classes --save`.
SHA-256 `087c695c995b1e878d8120882fa40889a63d7aa022988918ac42d46544d03964`.
