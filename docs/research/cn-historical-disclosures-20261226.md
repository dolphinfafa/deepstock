# Former listings and dated exceptions in C1

December 26, 2026. [Follow-up question](cn-vintage-followup-20261226.md).
The [reader](../../scripts/report_cn_historical_disclosures.py) rechecked
the raw PDFs and their original receipts or new downloads against the
pinned document identities. It works on signed integer fen and actual
disclosure dates. It does not publish any issuer input. The previous
failed admission remains in force.

## Reconstructing the 71 empty issuer-months

The two earlier listings have 33 [indexed originals](cn-filing-notices-20261225.csv).
Each of the 33 PDF hashes matched on fresh retrieval and the registered
signed amount appeared on one distinct line on each cited page. Use only
those documents, on the original identifier and before the end of its
listing. Do not read data under the new listing. The reports are
cumulative, so take current year to date plus prior annual less the
same interim a year earlier. Use annual results directly. For every
month require publication strictly before the session. Hash all input
periods, dates, amounts and the resulting arithmetic on the evidence host.

| Former listing | Original reports sufficient | Requires a comparative on its actual date | Missing after this check |
| --- | ---: | ---: | ---: |
| 600087.SH | 30 | 0 | 0 |
| 601268.SH | 37 | 4 | 0 |

The [2011 Q3 filing for 601268.SH](https://static.cninfo.com.cn/finalpage/2011-10-25/60104892.PDF#page=13)
has two quarterly and two nine-month columns. Pages 13-14 show the
2010 nine-month parent result in the fourth column. Its first supported
date here is October 25, 2011. Only use this comparison in the four
otherwise incomplete cases. The earlier [identifier comparison](cn-filing-review-20261225.md)
also had four incomplete observations. Those occurred on the *other*
issuer. The two 67/71 counts describe different inputs. The independent
originals include the positive 2010 result of 600087.SH before the
later negative comparison.

These 71 observations were in the no-visible-filing group. They do not
overlap the separate 6,204 missing-component observations. This exercise
establishes dated arithmetic on the located copies, without attesting
completeness of the amendment chain or contemporaneous receipt.

## Two missing pre-listing comparisons

- [002669.SZ listing notice, pages 13-14](https://static.cninfo.com.cn/finalpage/2012-04-13/60824100.PDF#page=13)
  gives 2012 Q1 parent income of CNY 7,257,760.40. The
  [2013 Q1 report, pages 3 and 16](https://static.cninfo.com.cn/finalpage/2013-04-23/62404769.PDF#page=3)
  shows the same prior column. The type 5 and 4 entries agree with the
  two amounts on their respective April 13, 2012 and April 23, 2013
  publication dates. Both precede all four cutoffs in question.
- [601558.SH, pages 14-15](https://static.cninfo.com.cn/finalpage/2011-10-31/60140358.PDF#page=14)
  discloses the 2010 nine-month comparison on October 31, 2011.
  The parent row in column four agrees with the prior net result on
  page 6. Never move this date into 2010. The original gap recurred
  15 times. In 12 instances the supplemental source shows a subsequent
  fiscal period by the cutoff, beginning with the
  [2011 annual report](https://static.cninfo.com.cn/finalpage/2012-04-11/60811600.PDF).
  Recompute the component set in those cases. Only three still call
  for that comparison.

All 19 original gaps now have a document lead. Seven retain the original
question after allowing the more recent periods. Do not add 19 or seven
to any other coverage result. No sealed observation was inspected.

## The vendor's pre-adjustment date can be misleading

The [April 27, 2011 original for 000030.SZ](https://static.cninfo.com.cn/finalpage/2011-04-27/59345664.PDF#page=5)
reports a 2010 profit of CNY 1,065,244,069.53. Its
[July 21 revision](https://static.cninfo.com.cn/finalpage/2011-07-21/59704928.PDF#page=5)
shows a loss of CNY 391,658,480.00. The
[March 16, 2012 comparison](https://static.cninfo.com.cn/finalpage/2012-03-16/60677453.PDF#page=5)
gives that loss before a further correction and CNY 388,775,880.00
loss after it. The provider's type 5 row pairs the July amount with
the April date. Types 1 and 4 give the later amount in March.

Using the type 5 row unconditionally would introduce the sign change
before its documented revision. The three affected development cutoffs
in this gap register, December 2011 through February 2012, are **after**
the July revision. They have a date mismatch only. Do not claim a
realized sign error at these cutoffs. The regression test also checks
the months before the July disclosure and the disclosure day itself.

For [000587.SZ](https://static.cninfo.com.cn/finalpage/2020-04-30/1207704387.PDF#page=7),
the amount agrees but the type 5 date is May 1 versus the April 30
original. The original is marked cancelled in the present directory.
Keep the [June 17 update](https://static.cninfo.com.cn/finalpage/2020-06-17/1207932263.PDF)
separate. Never apply it to the May 29 cutoff.

## Reproduction

On the Linux evidence host with Poppler and the deepstock Conda environment
run `python -B -m scripts.report_cn_historical_disclosures`. The original
location digest is `602a731f2a833c6b686eefefb6003c6fe9323035d7e234469db5025058d9175d`.
Local receipts are under `cn-former-reports-20261226` and
`cn-doc-evidence-20261226` alongside the existing development evidence.
All strategy, portfolio and admission inputs remain unchanged.
