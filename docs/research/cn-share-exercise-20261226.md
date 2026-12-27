# Reconciling all 15 invalid C1 development indicators

All 15 instances of reported unrestricted shares exceeding total shares
belong to 603882.SH. The [offline check](../../scripts/report_cn_share_exercise.py)
covers the 26 sessions from September 11 through October 26, 2020.
It uses only the frozen daily and [daily indicator](https://tushare.pro/document/2?doc_id=32)
requests, the exercise announcement and a later quarterly cross-check.
No values or strategy filters have changed.

## Which dates establish which facts

The [September 17 notice, pages 5 and 6](https://static.cninfo.com.cn/finalpage/2020-09-17/1208449730.PDF#page=5)
announced 1,603,000 additional shares with trading on September 22.
Both the unrestricted category and the total rose from 457,884,577
to 459,487,577. It also disclosed a six-month restriction on transfer
of 205,000 shares for executives. Use separate concepts for the category
in the share table and the ability of individual holders to sell.

| Sessions | Count | What the original daily indicators show |
| --- | ---: | --- |
| Through the notice day | 5 | Both fields use the earlier level |
| September 18 and 21 | 2 | Both retain that level after the notice and before trading |
| September 22 through October 20 | 15 | Unrestricted shares rise first, total remains at the earlier level |
| October 21 through October 26 | 4 | Both fields agree on 459,487,577 |

The [October 28 quarterly filing](https://static.cninfo.com.cn/finalpage/2020-10-28/1208625952.PDF#page=10)
gives September 15 as the registration date. Pages 10 to 12, 14 and
16 reconcile the exercise and amounts. This is later information.
It cannot establish contemporaneous knowledge on September 15. The
September 17 announcement confirms completion. The original September
18 and 21 observations still require a rule separating registration
from admission to trading.

## Independent arithmetic

At each of the 15 conflicts, volume in lots multiplied by 100 and
divided by reported unrestricted shares reproduces turnover to four
decimal places in percent. Neither the earlier total nor the new
unrestricted amount less 205,000 matches on any day. Multiplying the
close by each reported share count separately reproduces its own market
value to within CNY 0.44 over all 26 days. The original columns use
different update dates. The two share increases in the table agree
with the size of the daily gap.

One month-end and its first subsequent trading session are in the
15-day interval. Four more sessions fall in the second through fifth
session slots. Nine are outside the monthly windows. This narrows the
review to a specific field and clock. No price was marked executable,
no denominator was substituted, and no strategy effect was estimated.

In the server's deepstock Conda environment with Poppler, run
`python -B -m scripts.report_cn_share_exercise`. The retained notice
set is `dca52a1d0ab83927ef1ef75b3670bc5a3707479372e53475d35a5c3d7b3e8aa3`.
The full development session manifest has SHA-256
`79a42128c1630dea3efffc836863e3399920fa119486b19eaf7f9dbd2af6c571`.
The 26-session input trace has SHA-256
`96f3345a47c63816c6fc6850533b44d6ca22c0c58ed706051297e1e43958231d`.
The December 28 replay corrected the label on the original
calendar digest and verified both inputs separately.
