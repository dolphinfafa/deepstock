# Opening notices on all nine disputed band dates

December 28, 2026 in China. The original pages of all
nine files state a first-day exception. Seven filings
predate the cutoff, one has the same date, and one is
later. All predate the individual sessions. **Seven
sessions also have a disputed opening.** Another has
a recorded delay. An exception from the ordinary daily
price band cannot resolve the other restrictions.

## Primary pages

The [original register](cn-opening-notices-20261225.csv)
and [dated flags](cn-monthly-dated-flags-results-20261228.md)
identify the following records. Reuse covers eight
originals and three supplementary disclosures. One
additional public request in the [inventory check](cn-monthly-resumption-rules-plan-20261228.md)
recovered 600751 with its original digest. Both text
readers found the exact date, security and rule on
the registered page of all nine originals.

| Security | Cutoff | Session | Offset | Publication and original | Other opening flag |
| --- | --- | --- | ---: | --- | --- |
| 600455 | 2012-06-29 | 2012-07-03 | 2 | [June 27](https://static.cninfo.com.cn/finalpage/2012-06-27/61184834.PDF) | Disputed |
| 600634 | 2012-06-29 | 2012-07-03 | 2 | [June 27](https://static.cninfo.com.cn/finalpage/2012-06-27/61184832.PDF) | Disputed |
| 000863 | 2012-07-31 | 2012-08-03 | 3 | [August 2](https://static.cninfo.com.cn/finalpage/2012-08-02/61363282.PDF) | Disputed |
| 000672 | 2013-04-26 | 2013-04-26 | 0 | [April 19, page 9](https://static.cninfo.com.cn/finalpage/2013-04-19/62385047.PDF#page=9) | None |
| 000688 | 2013-04-26 | 2013-04-26 | 0 | [April 19, page 12](https://static.cninfo.com.cn/finalpage/2013-04-19/62384991.PDF#page=12) | Delayed |
| 000820 | 2013-04-26 | 2013-04-26 | 0 | [April 19](https://static.cninfo.com.cn/finalpage/2013-04-19/62385007.PDF) | Disputed |
| 600751 | 2013-05-31 | 2013-06-04 | 2 | [May 28](https://static.cninfo.com.cn/finalpage/2013-05-28/62529561.PDF) | Disputed |
| 000751 | 2014-07-31 | 2014-08-06 | 4 | [July 30](https://static.cninfo.com.cn/finalpage/2014-07-30/1200086707.PDF) | Disputed |
| 600385 | 2014-07-31 | 2014-08-06 | 4 | [July 31](https://static.cninfo.com.cn/finalpage/2014-07-31/1200090979.PDF) | Disputed |

## Original terms and changes

- On 000672 the initial reference specified 5% from the next
  day. A [public reminder at 22:19 on April 25](https://www.p5w.net/stock/ssgsyj/ssgg/201304/t4789913.htm)
  and the [April 26 original](https://static.cninfo.com.cn/finalpage/2013-04-26/62427189.PDF)
  specify 10% and the new abbreviation. Both retain the
  first-day exception. A [trading bulletin](https://www.cs.com.cn/ssgs/gsxw/201304/t20130426_3964863.html)
  places the interruption at 09:33:23 until 10:34.
- The [000688 reminder](https://static.cninfo.com.cn/finalpage/2013-04-26/62427993.PDF)
  retains 10% for later sessions. The [reproduced bulletin](https://q.stock.sohu.com/cn/000688/bw_16.shtml)
  places the halt at 09:30:02, within the first minute.
  The daily file starts at 09:30. Retain the delay.
  [000820](cn-monthly-minute-seconds-results-20261228.md)
  also has a sub-minute difference. Its status at the
  cutoff is outside the ordinary quoted group.
- On 600751 the A-share return was June 4. The B-share
  listing of additional shares was June 7. Keep both.
  On 600385 the [August 2 correction](https://static.cninfo.com.cn/finalpage/2014-08-02/1200096190.PDF)
  changed the intraday interruption procedure and
  retained the original daily exemption.

The secondary bulletin times are cited references. Their
original local receipt and tick times are unverified.
No price, band, execution, treatment or admission changed.

## Replay

In Windows Conda deepstock with the earlier isolated
PDF libraries, use [the offline check](../../scripts/report_cn_monthly_resumption_rules.py).

```bash
python -B -m scripts.report_cn_monthly_resumption_rules --cache artifacts/takeover-20261224/filing-readers30/listing --save
```

SHA-256 `0953d11595ea02d5a26a31ead6df2c2847763716ea1a7e947825f89c07856358`.
