# Two apparently active 15:00 labels during a suspension

December 28, 2026 in China. Both fixed [additional files](cn-monthly-isolated-close-plan-20261228.md)
were available from the previously verified public
directory. The two transfers totaled 169,246,589 bytes.
The observations for each date are from the original
clocks without shifting or aggregating labels.

| Symbol | Date | Morning positives, first / second | Last morning, both | Afternoon positives, first / second | Last positive, first / second |
| --- | --- | ---: | --- | ---: | --- |
| 002089.SZ | 20130805 | 121 / 120 | 11:30 | 118 / 119 | 15:00 / 15:00 |
| 002089.SZ | 20130806 | 121 / 120 | 11:30 | 1 / 0 | 15:00 / 11:30 |
| 002418.SZ | 20130201 | 105 / 103 | 11:29 | 112 / 112 | 15:00 / 15:00 |
| 002418.SZ | 20130204 | 121 / 120 | 11:30 | 1 / 0 | 15:00 / 11:30 |

There is exactly one positive afternoon label on the
first source on each question date. Each has an odd
remainder in shares. The second source has a complete
grid, zero positive afternoon labels and no reported
pause on either day. Both feeds have activity starting
at 13:01 on the corresponding ordinary controls. Both
primary minute sums on the disputed dates and both
ordinary controls match both daily histories exactly.
None of the four new alternate sums agrees in shares
with its primary total.

- For 002089, the [halt notice](https://static.cninfo.com.cn/finalpage/2013-08-07/62912835.PDF)
  and [resumption announcement](https://epaper.stcn.com/paper/zqsb/page/1/2013-08/10/B033/20130810B033_pdf.pdf#page=1)
  specify 13:00 on August 6. The first calendar did
  not supply an exact interval.
- For 002418, the [printed disclosure](https://epaper.stcn.com/paper/zqsb/page/1/2013-02/05/B040/20130205B040_pdf.pdf#page=1)
  and [next-day summary](https://finance.dzwww.com/licai/gupiao/gonggao/201302/t20130205_8005624.html)
  specify 13:00 on February 4. The earlier calendar
  already had a 13:00 to 15:00 interval.

The 15:00 label is a boundary. The evidence does not
identify a trade, a correction mechanism or a time for
that quantity. Keep both original grids and the later
dates of the notices. No deletion or new opening flag.
The [paired server check](cn-monthly-quantity-precision-results-20261228.md)
retains each earlier source.

After the Windows resolution check replay offline
in Conda deepstock with the same private Arrow reader
using `python -B -m scripts.cn_monthly_isolated_close --save`.
Proof `ab8484e6fa18fe6512c857bd4034e511bbad947d312cd9faedec19b48c98bd39`.
