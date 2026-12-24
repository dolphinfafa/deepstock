# Why quotes are missing on four development dates

The [disclosure table](cn-listing-suspensions-20261224.csv) reconstructs
listing suspensions for a deliberately selected set of exceptions. It
covers 45 securities in 46 intervals. One code appears in two separate
periods. Each row identifies its issuer or exchange source and any further
evidence used for the ending date. Some issuer reports and historical
exchange digests are hosted by third parties.

| Session | Missing quotes inside a disclosed listing suspension | Separate halt and quote disputes |
| --- | ---: | ---: |
| 2011-01-31 | 31 | 3 |
| 2012-01-31 | 24 | 2 |
| 2015-12-31 | 2 | 0 |
| 2020-12-31 | 9 | 0 |
| Total | 66 | 5 |

## Reading the dates

Check the effective start inclusively. Exclude the resumption or delisting
date. For example, the [SZSE notice](https://www.szse.cn/disclosure/notice/general/t20100401_500404.html)
gives the April 9, 2010 effective date for 000657. The
[exchange follow-up](https://investor.szse.cn/warning/education/relatedtip/t20130208_550310.html)
and the [issuer report](https://static.cninfo.com.cn/finalpage/2013-03-21/62236522.PDF)
place the return to trading on February 8, 2013. Use the actual trading
date even if an approval had already been granted.

Thirty-three intervals end at a resumption and two end at delisting. The
eleven `coverage_limit` endpoints are artificial upper bounds solely for
this check. A later disclosure documents suspension through the relevant
year-end, so checking stops on January 1. Never interpret those boundaries
as real corporate events. Examples include the [2015 disclosure follow-up](https://static.cninfo.com.cn/finalpage/2016-01-09/1201902930.PDF)
and the [2020 suspension case](https://www.sse.com.cn/disclosure/announcement/listing/stock/c/c_20210305_80770476.shtml).

## Reproduction and limits

Run `conda run -n deepstock python -m scripts.report_cn_anchor_suspensions`
on the input host. This offline command checks the 32-version anchor
manifest, security/date query and disclosure table digests. It requires
exact equality between all missing codes and interval overlaps on each
anchor. Repeated intervals, an extra code, a missing case, or an overlap
with the disputed halts or reference sample fail the check. The source
links record the manual interpretation and are never fetched by the command.

These cases were selected after observing the gaps. The result cannot
estimate population accuracy. A listing suspension differs from a dated
[daily trading halt](https://tushare.pro/document/2?doc_id=214). A later
filing can explain an absence retrospectively without establishing the
historical information cutoff. No status, zero turnover, price, position,
valuation or date is written to the panel. All 66 original absences and the
five halt disagreements remain on the admission report. Resolving them
requires evidence for the full period, contemporaneous notices and explicit
rules for held names. No return was calculated.
