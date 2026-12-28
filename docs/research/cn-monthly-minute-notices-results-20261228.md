# Distinct clocks in the dated public reproductions

December 28, 2026 in China. Under the [source plan](cn-monthly-minute-notices-plan-20261228.md)
the quantitative host retained 29 public pages for 23
securities. All dates were located, including two pages
needed for the first and second notices on
[000751](https://q.stock.sohu.com/cn/000751/bw_21.shtml)
and [600733](https://q.stock.sohu.com/cn/600733/bw_30.shtml).
The later pages for [600751](https://q.stock.sohu.com/cn/600751/bw_27.shtml)
and [600610](https://q.stock.sohu.com/cn/600610/bw_51.shtml)
contain the target dates. No request was repeated.
The prior [600455.SH page](cn-monthly-minute-clocks-results-20261228.md)
brings total date coverage to 24.

- 22 of 23 new dates contain timed reproductions with
  the instrument and an exchange signature for the
  exact day. Of 138 timed rows, 87 have that signature.
  The 39 distinct periods each have at least one signed
  copy. No overlapping distinct intervals. A signature
  in reproduced text does not authenticate the original.
- There are 26 starts with explicit seconds on 15 Shenzhen
  dates, including 24 with nonzero seconds. Only two ends
  give seconds, both on [000995](https://q.stock.sohu.com/cn/000995/bw_36.shtml).
  The first resumption is 10:30:01 and the second halt is
  10:30:21 on December 16, 2020. The 20-second gap is also
  mentioned in the [contemporary press](https://www.nbd.com.cn/articles/2020-12-16/1573047.html).
  The other 13 starts, on seven Shanghai dates, give
  minutes only. Never fill omitted seconds with an
  assertion of a halt at exactly the minute boundary.
- [002211.SZ on April 2, 2013](https://q.stock.sohu.com/cn/002211/bw_10.shtml)
  has three date-only reproductions. The [same-day report](https://www.chinanews.com/stock/2013/04-02/4697902.shtml)
  also gives no time. Neither the date nor the time of
  publication establishes the 10:42 halt start in the
  earlier calendar. Keep it unresolved.

Preliminary uncited output from a parser counting absent
optional seconds as present was rejected. A repeated check
keeps omitted seconds distinct from explicit zero seconds.
The [interval comparison](cn-monthly-minute-seconds-results-20261228.md)
uses only the verified output below. No raw announcements
or price series were transferred.

On the quantitative host in Conda deepstock replay
`python -B -m scripts.cn_monthly_minute_notices --save`.
Proof `7009fbebb146763683a9f921adbd33e0a6b76d407e71c016b773cdcf6430ad7f`.
