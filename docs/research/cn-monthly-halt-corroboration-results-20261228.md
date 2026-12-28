# Direct corroboration of six missing historical calendar identities

December 28, 2026 in China. **All 12 periods on six dates**
without a usable identifier in the other calendar match
the recorded minutes in previously retained notices.
Ten of the 12 have an exchange sign-off and matching date
in the reproduced body. The two on 000622 lack that
attribution. Retain them separately. This is a textual
check, with no electronic signature authentication.

## Repeated interruptions

The [design](cn-monthly-halt-corroboration-plan-20261228.md)
covers 47 multiple suspensions, 52 blank S/R pairs, two
open ends and 20 control differences. It reuses the
registered original, supplemental and [residual pages](cn-halt-results-20261226.md)
and the [quantitative archive](cn-monthly-minute-notices-results-20261228.md).
A matching heading is insufficient. Keep the linked body,
its receipt, date bounds, original precision and copies.

| Security | Date | Retained source | Printed starts in order |
| --- | --- | --- | --- |
| 000038.SZ | 2013-02-08 | [Page 16](https://q.stock.sohu.com/cn/000038/bw_16.shtml) | 09:30:02 and 10:32:42 |
| 000622.SZ | 2013-02-08 | [Page 15](https://q.stock.sohu.com/cn/000622/bw_15.shtml) and [16](https://q.stock.sohu.com/cn/000622/bw_16.shtml) | 09:30:03 and 10:31 at minute resolution or finer |
| 603555.SH | 2014-01-24 | [Page 1](https://q.stock.sohu.com/cn/603555/bw_1.shtml) | 09:30 and 14:06 |
| 002711.SZ | 2014-01-27 | [Page 1](https://q.stock.sohu.com/cn/002711/bw_1.shtml) | 09:30:01 and 10:31 |
| 002717.SZ | 2014-02-19 | [Page 1](https://q.stock.sohu.com/cn/002717/bw_1.shtml) | 09:30 and 10:30 |
| 600385.SH | 2014-08-06 | [Page 26](https://q.stock.sohu.com/cn/600385/bw_26.shtml) | 09:31 and 10:02 |

Of the 47, 17 have timed copies here, with 35 periods
and 33 attributed sign-offs. Sixteen match the daily
minutes throughout. [002703's third start](cn-monthly-halt-validation-results-20261228.md)
is confirmed at 13:13:42 on the retained page. Keep
the original discrepancy. Thirty other dates rely on
the previously checked calendar. All eight multiple
dates in monthly windows have timed, attributed bodies
covering 17 periods. Nine starts have nonzero seconds.

## Two open-ended strings

- The [000078 issuer announcement](https://epaper.stcn.com/paper/zqsb/page/1/2015-03/31/B006/20150331B006_pdf.pdf#page=1)
  reports an intraday interruption on March 20, 2015,
  with resumption at the March 31 open. Six complete
  intervening sessions have S markers, followed by R.
  The daily start 10:30:00 differs from 10:29 in the
  other calendar. Keep the unresolved minute.
- The [000979 issuer announcement](https://pdf.dfcfw.com/pdf/H2_AN201808281184081482_1.pdf#page=3)
  gives the August 29, 2018 open after the August 28
  interruption. The [contemporary report](https://www.cs.com.cn/ssgs/gsxw/201808/t20180829_5865199.html)
  gives 10:37 on August 28. The [historical memo](https://q.stock.sohu.com/cn/000979/bw_43.shtml)
  lists the same day as the return date. The daily
  file lacks an R on August 29. Do not attach a
  subsequent unrelated resumption marker.

The two return references are manually reviewed public
evidence. Replay verifies the archived markers and linked
memo copies, without re-fetching the publications. Leave
both same-day endpoints empty. Neither is a monthly date.

Use [the reader](../../scripts/report_cn_monthly_halt_corroboration.py)
in server Conda deepstock, after the 2,990 original records.

```bash
python -B -m scripts.report_cn_monthly_halt_corroboration --save
```

SHA-256 `b5ca97aecaf2ae9555dac6364e274b1fc5fd56bd2236873222d76f163295e372`.
