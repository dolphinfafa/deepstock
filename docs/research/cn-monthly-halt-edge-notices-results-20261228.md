# What the original notice bodies add to 63 incomplete dates

December 28, 2026 in China. The [original register](cn-monthly-halt-candidates-results-20261228.md)
left 65 monthly dates without a usable time. Two retain
disagreements. For the other 63 the [document check](cn-monthly-halt-edge-notices-plan-20261228.md)
verified 49 memo pages and the 54 linked issuer readings
using both PDF readers. **32 dated bodies specify the
complete first hour and three dates have four timed
interruptions in reproduced exchange announcements.**

| Evidence on the same session | Of 63 | Of 13 at month-end or the first session |
| --- | ---: | ---: |
| Dated first hour in body | 32 | 5 |
| Dated first hour in heading | 19 | 2 |
| Heading alone | 3 | 1 |
| One hour without both endpoints | 22 | 4 |
| Reproduction with exchange and date | 3 | 1 |

The categories overlap. Sixteen dated bodies also have
an explicit heading. Treat a heading, a duration and an
issuer's volatility title separately. The 48 title-only
issuer readings provide no additional anchored interval
under this test. Nine dates have no corresponding issuer
document here. For the other six the two readers agree
on the actual wording on the indicated page.

- 000585 mentions a 10:30 resumption on May 4 and
  August 2, 2012 without identifying a start. 000033
  refers to the afternoon on December 5.
- On April 1, 2013 [002260](https://static.cninfo.com.cn/finalpage/2013-04-01/62311183.PDF)
  indicates an immediate morning suspension. Do not
  use an expected April 10 return as an actual timestamp.
  [600086](https://static.cninfo.com.cn/finalpage/2013-04-02/62312419.PDF)
  reports a 13:00 start on April 1 in a later document.
  002089 gives the August 6 start only at 13:00.
- Keep the July 30 reference for 002070 separate from
  the August 1 question. Do not transfer the clock to
  a later day. The [independent June 29 list](https://www.p5w.net/stock/ssgsyj/zqgg/201206/t4338172.htm)
  corroborates two first-hour notices.

The [interval comparison](cn-monthly-halt-edge-times-results-20261228.md)
preserves each start precision, the two earlier conflicts
and the separate manually reviewed public references.

In server Conda deepstock run the [offline check](../../scripts/report_cn_monthly_halt_edge_notices.py)
with the archived readers and retained page verification.

```bash
python -B -m scripts.report_cn_monthly_halt_edge_notices --cache artifacts/takeover-20261224/filing-readers30/names --save
```

SHA-256 `433bc663cd9b58fdd846e602e4a881827fbaf53baaf08e76f6440528ea211991`.
