# Minute completeness and daily quantities on 307 monthly questions

December 28, 2026 in China. The [frozen comparison](cn-monthly-minute-volume-plan-20261228.md)
and [collection receipts](cn-monthly-minute-source-results-20261228.md)
reproduce 213 dates with both 241 ordered labels and an
exact daily share total. This includes 51 of the 66 dates
at month end or the first subsequent session. Positive
labels do not verify a fill or a tradable opening price.

| Population | Dates | No file | Partial | Full but sum differs | Full and exact | First at 10:30 or later among exact |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Monthly | 307 | 1 | 61 | 32 | 213 | 187 |
| Month end | 35 | 1 | 0 | 5 | 29 | 27 |
| First following session | 31 | 0 | 8 | 1 | 22 | 17 |
| Sessions two to five | 241 | 0 | 53 | 26 | 162 | 143 |
| Paired ordinary dates | 269 | 1 | 0 | 12 | 256 | 0 |
| Other preselected dates | 1,276 | 4 | 9 | 90 | 1,173 | 594 |
| All observations | 1,852 | 6 | 70 | 134 | 1,642 | 781 |

Only one disputed session had an earlier five-minute request
and it was empty. All 61 partial grids in the monthly sample
are in Shanghai. Full-grid differences include 18 Shanghai
and 14 Shenzhen cases. No tolerance or scaling was used.
The monthly missing identifier is 000043.SZ on January 31,
2012. Its first preceding control is also absent.

## Direct clock checks

| Monthly calendar | Dates | Complete and exact | First before 10:30 | At 10:30 | After 10:30 | Interior label |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 09:30 to 10:30 | 210 | 145 | 0 | 85 | 60 | 0 |
| Start after 09:30 | 25 | 17 | 17 | 0 | 0 | 9 |
| Other 09:30 start | 5 | 4 | 2 | 0 | 2 | 2 |
| Missing precise interval | 67 | 47 | 7 | 20 | 20 | 0 |

The last four columns use only complete, exact observations.
An absent interval has no comparison. Of the 49 monthly
issuer-supported one-hour cases, 42 meet both checks and
all 42 first show positive volume at or after 10:30.
Among the 64 lacking both issuer-hour evidence and precise
intervals, 44 meet both checks and 37 first show activity
from 10:30. This cannot establish why a trade was delayed.

- Of 269 original paired comparisons, both dates satisfy
  both checks in 182. The ordinary day has a positive
  09:30 label in 178 pairs and the disputed day in ten.
  In 170 pairs the disputed date first shows positive
  volume at 10:30 or later. The ordinary day starts at
  09:30 and the dispute at or after 10:30 in 168 pairs.
  All 256 exact ordinary dates begin before 10:30.
- The separate 104 known delays include 82 complete and
  exact grids, all starting at or after 10:30. Of the
  213 monthly dates, eleven have a positive time strictly
  inside a prior interrupted interval. One falls at month
  end, 000820.SZ on April 26, 2013. The remaining ten
  fall in sessions two to five. Check exact boundaries
  and minute conventions before interpreting these conflicts.

Under Conda deepstock on the server, replay offline with
`python -B -m scripts.report_cn_monthly_minute_volume --save`.
Result `62e7704b7102dd170f0b43d45e8f2d7dcc6b5e3f5e34ecbc3a1af65684f1db61`.
The trial, data admission, holdout, masks and delivery
uncertainty remain unchanged.
