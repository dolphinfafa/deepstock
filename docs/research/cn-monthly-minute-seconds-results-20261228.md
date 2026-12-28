# Interruption precision on the 24 dates with an interior minute

December 28, 2026 in China. Both month-edge cases can
include activity before the exact start **if** the
label ends the minute. The [registered check](cn-monthly-minute-seconds-plan-20261228.md)
uses the [dated reproductions](cn-monthly-minute-notices-results-20261228.md)
and neither moves a bar nor treats it as an executable
opening. The four positive labels below appear on both
minute sources.

| Source and date | Minute label | Stated halt start | Potential seconds before start |
| --- | --- | --- | ---: |
| [000820.SZ](https://q.stock.sohu.com/cn/000820/bw_17.shtml) April 26, 2013 | 09:31 | 09:30:03 | 3 |
| Same | 11:19 | 11:18:10 | 10 |
| [002691.SZ](https://q.stock.sohu.com/cn/002691/bw_1.shtml) July 31, 2012 | 09:35 | 09:34:48 | 48 |
| Same | 10:42 | 10:41:20 | 20 |

Only the first case passed the previous full-grid
volume check. Preserve the daily conflict in the second.

## Complete denominator

The [original activity](cn-monthly-minute-boundaries-results-20261228.md)
has 48 positive labels strictly within calendar periods.
The [earlier alternate Shanghai reading](cn-monthly-minute-clocks-results-20261228.md)
removes ten interior labels. The single 002211.SZ label
has no corroborating time. Keep it outside the following
37, without declaring it resolved.

| Primary group | Dates considered | With timed notices | Original labels | Labels on timed notices | Explicit positive window | Minute-only start | Prior end imprecise |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 24 | 23 | 48 | 37 | 23 | 13 | 1 |
| Monthly | 17 | 16 | 38 | 27 | 17 | 9 | 1 |
| Other | 7 | 7 | 10 | 10 | 6 | 4 | 0 |
| Previous volume check passed | 17 | 16 | 36 | 25 | 15 | 9 | 1 |
| Monthly and volume checked | 11 | 10 | 28 | 17 | 11 | 5 | 1 |
| Month-edge | 2 | 2 | 4 | 4 | 4 | 0 | 0 |

All 37 fall in the first minute after the reported
start. If a label begins a minute, its following full
minute is strictly within the interruption in every
case. None is strictly inside on both interpretations.
A bar touching the start remains ambiguous. Only 14
of 23 timed dates have a possible positive interval
supported to the second for every affected label.

The [002703.SZ prior end](https://q.stock.sohu.com/cn/002703/bw_1.shtml)
is printed as 10:31 and the next start as 10:31:50.
That leaves at most 50 seconds under the displayed
end, without a precise resumption. For 000995.SZ the
first end is explicitly 10:30:01. Only 20 of 21
seconds precede the next start outside the first halt.

## Clock check on the second dataset

The [alternate grid](cn-monthly-minute-paired-results-20261228.md)
overlaps 14 of the timed Shenzhen dates. Of its 25
positive interior labels, 22 have a potential positive
window, one has an imprecise preceding end and two
line up exactly one minute after a stated zero-second
start. These latter two are 10:18 on [000863.SZ](https://q.stock.sohu.com/cn/000863/bw_14.shtml)
and 09:31 on [000995.SZ](https://q.stock.sohu.com/cn/000995/bw_36.shtml).
The simple end-label explanation leaves zero seconds
for these observations. Do not shift auction or boundary
prints. The sources may have common upstream inputs.

These checks identify compatible clocks. They cannot
establish trade-by-trade time, precise venue reporting,
a historical receipt or an actual fill. No changes to
the C1 calendar, admission, sealed coverage or trials.

On the server in Conda deepstock run
`python -B -m scripts.report_cn_monthly_minute_seconds --save`.
Proof `8ec94d676971ffb89e94c60e170c1294049ecd1952e3f2aa0be22d65569d0eac`.
