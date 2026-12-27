# Halt warnings available at the SEC pilot clocks

December 27, 2026. The [14-session operational sample](us-halt-comparison-results-20261227.md)
contains 89 strict matches with an explicit NYSE group trade
time. **Two minutes after that time, 77 had received a schedule,
11 still had only a warning, and one had not arrived.** All 77
schedules were already elapsed. This feed cannot by itself
establish either execution or timely permission to resume.

Use [the fixed comparison](us-halt-warning-plan-20261227.md).
The sample consists of operational observations from December 7
through 24. It has no filing, position or price join. Keep
the [NYSE group history](https://www.nyse.com/trade/trading-halts),
the [Nasdaq code definitions](https://www.nasdaqtrader.com/Trader.aspx?id=TradeHaltCodes)
and the [RSS publication rule](https://classic.nasdaqtrader.com/Trader.aspx?id=TradeHaltRSS)
separate. A quote time and a trade time are distinct. Use the
last message strictly received before each instant. The printed
exchange start and end are retrospective controls.

## Original messages and schedule revisions

The [presence replay](../../scripts/report_us_halt_presence.py)
reparsed all 13,154 receipts, including seven HTTP errors and one
timeout. Of 772,053 items, 608,398 have a source date in the
pilot. For each of 1,172 keys, every successful poll between
its first and last appearance still contains it. No assertion is
possible about failed calls or actions after disappearance.
The original record list, all 2,092 schedule updates and all
version changes reproduce exactly from retained bytes.

| First message | Last message | Keys |
| --- | --- | ---: |
| Quote time only | Both times | 926 |
| Neither time | Both times | 233 |
| Both times | Both times | 4 |
| Neither time | Neither time | 9 |

There were 69 changes of reason on 45 keys. All 45 ended with
a different reason from their first observation. Of 35 transitions
from T1 to T3, 24 had an intervening T2 message, and eleven had
no observed intermediate reason. Of the 1,163 first trade-time
messages, 1,138 arrived after the advertised time. The 25 early
messages are Nasdaq-labeled T1 to T3 cases. Three of the 25
had both quote and trade times moved 40 minutes earlier together
in a later poll. Even the new trade times were still ahead when
that update arrived. No populated clock was withdrawn or
reinstated. Nine keys ended without a trade time. Five ended at T12, two at H11, one at T1 and one at H10.

## Comparison by clock

For each key consider its own starting date. Of 1,172 keys, 23
had been seen by 09:00 Eastern and 24 by 09:30 on those dates.
The reason visible at 09:00 differs from the first reason in
17 cases and the final reason in six. At 09:30 these counts are
21 and two. Even where the final reason is correct in retrospect
it may not have been announced.

| Time on start date | Known | No trade time yet | Trade time ahead | Trade time elapsed |
| --- | ---: | ---: | ---: | ---: |
| 09:00 | 23 | 6 | 0 | 17 |
| 09:30 | 24 | 3 | 4 | 17 |

For the strict NYSE comparison, partition the 89 fully timed
rows by the phase of the displayed interval. The two elapsed
columns below refer to different facts. The first uses the NYSE
history. The final column requires a locally observed trade time.

| Instant | Not started | Inside interval | At or past displayed end | No message | Warning only | Elapsed trade time received |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 09:00 on start day | 84 | 1 | 4 | 84 | 1 | 4 |
| 09:30 on start day | 83 | 2 | 4 | 84 | 1 | 4 |
| Start | 0 | 89 | 0 | 89 | 0 | 0 |
| Midpoint | 0 | 89 | 0 | 3 | 86 | 0 |
| End | 0 | 0 | 89 | 1 | 88 | 0 |
| End plus two minutes | 0 | 0 | 89 | 1 | 11 | 77 |

At the December 10 open, a 09:26:22 news halt with a
09:50 displayed end had yet to arrive. It first arrived at
09:32:03.938. At the December 22 open, the observed news
warning had no trade time. Its displayed end was 09:30:08.
Neither observation demonstrates a fill.

The two overnight strict intervals also span three subsequent
sessions. On December 10, 11 and 17 those exact keys were in the
last successful poll at **both** clocks with reason H11 and no
announced trade time. Across all venues and prior source dates
in the pilot, 13 unique keys generated 45 unresolved key-days
at each clock. Fifteen of these 45 were absent from the latest
good snapshot at that clock. Missing from the current list
cannot establish clearance of an earlier warning.

## Coverage and unresolved keys

The [original log check](../../scripts/report_us_event_logs.py)
uses a provisional 95% session threshold and a symmetric
two-minute window. Across 13,440 minutes from 04:00 to 20:00
Eastern there are 31 minutes outside the original tolerance and
36 with no successful poll strictly earlier within two minutes.
The latter comprise 17 on December 14 and 19 on December 15.
The longest gap between successful receipts was 1,204.39
seconds. Both 09:00 and 09:30 had a recent prior receipt each
day. That property says nothing about whether the publisher
had included a particular alert.

The five-minute pause on December 14 from 11:16:38 to 11:21:38
first appears at 11:25:08.880 in the original captures. The
predecessor observation is about 934 seconds old at the
displayed end. This example fits within a day rated complete
under the original rule. Preserve that result and record the
outage separately.

The spelling-only comparison has 29 explicit rows. At their
midpoints 28 warnings were visible, and all 29 were visible by
the end. Two minutes later 28 trade schedules were visible.
Eight additional rows across both matching methods have no
independent end. They remain separate. Of the 14 unpaired
keys, one has two alternate spellings. Four earlier same-day
alerts include one elapsed T3 and three H11 warnings without
schedules. Two of the H11 histories acquired a later D message
and schedule. Neither announcement was present at the earlier
instant. Do not infer equivalence to the newer alert.

## Reproduce offline on the quantitative computer

Run each module with `--save` in Conda `deepstock`. Read the
previously pinned pilot receipts and crosscheck. No additional
poll, collector write, strategy decision, subscription or change
to A4 or either Stage 1 failure. The historical sealed sample
remains locked.

| Module | SHA-256 |
| --- | --- |
| [Presence](../../scripts/report_us_halt_presence.py) | `01b880958a441bccecae14dc7d8b4f0e3fec010329dc5221e284f34ad71fe504` |
| [Warning clocks](../../scripts/report_us_halt_warning.py) | `edf5daf08c2cb8d37f2311bd2f44155e5e569b81d99796ae3c3034e970b41608` |
