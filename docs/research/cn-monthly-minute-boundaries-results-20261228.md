# One of eleven interrupted dates has activity away from the endpoints

December 28, 2026 in China. The [clock checks](cn-monthly-minute-boundaries-plan-20261228.md)
apply to all [1,852 dates](cn-monthly-minute-volume-results-20261228.md)
without changing a timestamp or connecting adjacent
intervals. Each full-grid and daily volume requirement
is applied before interpreting any contradiction.

| Population | Verified | Timed | Intervals | Dates with interior activity | Interior labels | Whole bins under both conventions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 1,642 | 632 | 643 | 17 | 36 | 10 |
| Monthly | 213 | 166 | 174 | 11 | 28 | 10 |
| First two monthly slots | 51 | 40 | 41 | 1 | 2 | 0 |
| Literal 09:30 to 10:30 | 145 | 145 | 145 | 0 | 0 | 0 |
| Known delays | 82 | 82 | 82 | 0 | 0 | 0 |
| Paired ordinary | 256 | 0 | 0 | 0 | 0 | 0 |

Rows include overlapping subsets. The rest of the monthly
calendar has 17 verified starts after 09:30, four other
09:30 cases and 47 without a usable interval. Six monthly
dates have multiple recorded periods, with one pair touching.
The 174 periods have 20 positive labels exactly at the start,
93 at the end and 165 with later activity. Of the 18 periods
with any interior activity, each has a label exactly one
minute after the start. None has one a minute before the
end. All 28 interior labels pass the following-minute test,
ten pass the preceding-minute test and the same ten pass
both. These ten are on one date. No literal interior label
is the 09:30 stamp.

- The month-end case, 000820.SZ on April 26, 2013,
  has only 09:31 and 11:19 inside its two periods.
  Each is one minute after its respective start.
- 600455.SH on July 3, 2012 has 09:37 through 09:47
  inside the [09:36 to 10:16 calendar](https://data.eastmoney.com/stockcalendar/600455.html).
  All ten from 09:38 through 09:47 remain internal under
  either minute convention. A separate source review
  is warranted. The earlier issuer and supplemental memo
  classification fields are empty on all eleven dates.
- Six additional monthly cases have interior stamps but
  did not pass the volume tests. Keep them separate.
  A one-minute displacement can reflect reporting
  conventions. It does not resolve conflicting inputs.

Under Conda deepstock on the server, replay offline with
`python -B -m scripts.report_cn_monthly_minute_boundaries --save`.
Result `2e7a536783330768ffa029aa7dafe58b26c185a6252fd3b2fab8a12326a0c6cf`.
No trading status, executable price or admission changed.
