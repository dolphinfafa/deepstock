# A single historical C1 timing lookup with both minute checks

December 28, 2026 in China. **1,809 of 2,112 disputed
development observations have candidate times.** The 303
others include 28 of 307 relevant to the monthly dates.
The [retrospective lookup](cn-monthly-halt-overlay-plan-20261228.md)
combines the [original comparison](cn-monthly-halt-candidates-results-20261228.md)
with the [37 additional dates](cn-monthly-halt-edge-times-results-20261228.md)
without rewriting either. All 2,112 openings remain withheld.

## Where the evidence holds

The 1,809 include 1,336 with only a separate calendar.
The first start on 1,670 dates is 09:30 with unspecified
seconds. Two are explicitly at 09:30:00, five are later
in that minute and the remaining 132 are in a later minute.
The full 307-date review preserves each date and the
primary or alternate receipt for each observed grid.

| Calendar slot | Disputes | Bounded | Intervals | Full primary matching daily | Partial primary | Different primary | Missing primary |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| At cutoff | 35 | 34 | 37 | 28 | 0 | 5 | 1 |
| First next session | 31 | 27 | 27 | 18 | 8 | 1 | 0 |
| Second to fifth | 241 | 218 | 228 | 141 | 53 | 24 | 0 |
| Total | 307 | 279 | 292 | 187 | 61 | 30 | 1 |
| Mature at cutoff | 288 | 261 | 266 | 174 | 61 | 25 | 1 |

The last four columns refer only to bounded dates. The two
daily distributors agree on 278 of 279. Only four of the
53 alternate minute totals match both daily sources.
Keep [the earlier source limitations](cn-monthly-minute-paired-results-20261228.md).
The missing primary date has an alternate record.

| Within the bounded dates | Primary | Alternate |
| --- | ---: | ---: |
| Positive volume on the day | 278 | 53 |
| Dates with positive labels strictly within periods | 19 | 10 |
| Positive interior labels | 30 | 17 |
| Strictly inside as a minute start | 30 | 17 |
| Strictly inside as a minute end | 0 | 0 |
| Reported seconds leave some preceding time free | 16 | 15 |

No full minute is strictly inside under both readings.
The 14 other primary labels have minute-only starting
times. This result is conditional on the evidence and
does not establish actual participation or tradability.

## Preserve the competing schedules

On 600455 the [original calendar](cn-monthly-minute-clocks-results-20261228.md)
has 11 positive labels in the interior, including a robust
conflict. Moving the start from 09:36 to 09:46 as stated
in the reproduction leaves one label and no robust conflict.
On 002703 [the third start differs](cn-monthly-halt-validation-results-20261228.md).
The observed, calendar and reproduced schedules show
two, three and three interior labels respectively and no
robust conflict. Neither schedule was substituted.

In server Conda deepstock run [the offline comparison](../../scripts/report_cn_monthly_halt_overlay.py)
and, optionally, a historical symbol and date lookup. The
latter opens the verified table. All times in interval
records are seconds since midnight local time. First
positive activity labels remain minutes since midnight.

```bash
python -B -m scripts.report_cn_monthly_halt_overlay --save
python -B -m scripts.report_cn_monthly_halt_overlay --symbol 600455.SH --day 20120703
```

SHA-256 `96f9194bcbd3b88a30c64a04612905e9a1e3cb1a0a25cc1711e3826848dcdd31`.
