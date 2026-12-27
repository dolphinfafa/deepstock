# What changed in the September control discrepancies?

December 27, 2026. Under the [exception plan](cn-september-exceptions-plan-20261227.md),
nine archived PDFs were checked twice from their original bytes,
including a fresh decode. An independent lookup in the frozen
title register agreed on all nine paths, release dates, periods,
version markers and sizes. No vendor values or market outcomes
entered this review. The observations remain separate from the
original comparison and from the historical inputs.

## 600735, same parent profit and a later change to total profit

The [October 31 release](https://static.cninfo.com.cn/finalpage/2013-10-31/63219359.PDF#page=9)
and [November 2 revision](https://static.cninfo.com.cn/finalpage/2013-11-02/63228437.PDF#page=9)
are both for September 2013. Each has four columns on page 9.
We checked 12 physical rows in cents. The sole affected column
was the January through September 2012 comparison.

| Test on that column, CNY | October 31 | November 2 |
| --- | ---: | ---: |
| Fair value gain or loss | Blank | -95,300 |
| Operating profit less revenue plus cost less investment income | 0 | -95,300 |
| Operating profit plus other income less other expenses less pretax profit | 0 | 0 |
| Pretax profit less tax less net profit | 0 | 0 |
| Net profit less parent and minority profit | +95,300 | 0 |

In the second document, operating, pretax and net profit each
fell by CNY 95,300 in that column. Among the tested rows, the
other eight did not change. Neither allocation moved. The original
empty cell stays empty. All four columns reconcile in the revision.
This observation can explain a disagreement between releases.
It gives no basis to move the November release into October.

## 600739, two labels and one amount

The [October 29, 2014 filing](https://static.cninfo.com.cn/finalpage/2014-10-29/1200346297.PDF#page=3)
reports identical before and after amounts for the prior period.
Both agree with the consolidated amount on page 15. The current
year agrees as well. Retain one comparison. Company name evidence
alone still fails the direct code requirement.

## 600795, two definitions and a testable difference

The [September 2016 disclosure](https://static.cninfo.com.cn/finalpage/2016-10-29/1202803538.PDF#page=3)
explains on pages 3 and 4 that the shareholder measure accounts
for two medium-term notes within other equity instruments. Each of
the six reviewed reports contains a link between the measures and
the notes. The consolidated parent amount appears on page 15 of
the September 2016 filing. The prior September statement spans
pages 15 and 16, including a split parent label. The two text
readings and the separate grid check agree on both September pairs.

The [issuer prospectus](https://pdf.dfcfw.com/pdf/H2_AN201510130011032206_1.pdf#page=36)
lists the two issues as outstanding, with five-year initial
terms and extension provisions. A [later exchange-hosted disclosure](https://static.sse.com.cn/bond/bridge2/disclosure/announcement/c/201710/006127_20171016_RT04.pdf#page=37)
provides a retrospective check only. The common inputs are
CNY 1 billion at 6.60% and CNY 1.7 billion at 5.45%. The income
reports show December 20, 2013 and November 14, 2014. The two
debt tables give December 18 and November 14, and December 18 and
November 16 respectively. We rely only on the months for full
subsequent quarters. The documents do not establish a complete
interest payment history or rule out every deferral or rate reset.

The diagnostic uses initial principal times the stated coupon
times elapsed months divided by twelve. Only issues already
outstanding before the calendar year enter. Figures below are
cumulative CNY, consolidated parent less the shareholder summary.

| Current period | Printed difference | Nominal calculation | Residual |
| --- | ---: | ---: | ---: |
| [2015 Q1](https://static.cninfo.com.cn/finalpage/2015-04-30/1200946330.PDF) | 47,380,000 | 39,662,500 | 7,717,500 |
| [2015 H1](https://static.cninfo.com.cn/finalpage/2015-08-25/1201486164.PDF) | 79,325,000 | 79,325,000 | 0 |
| [2015 Q3](https://static.cninfo.com.cn/finalpage/2015-10-31/1201744224.PDF) | 118,987,500 | 118,987,500 | 0 |
| [2016 Q1](https://static.cninfo.com.cn/finalpage/2016-04-29/1202274444.PDF) | 39,662,500 | 39,662,500 | 0 |
| [2016 H1](https://static.cninfo.com.cn/finalpage/2016-08-30/1202643800.PDF) | 79,325,000 | 79,325,000 | 0 |
| [2016 Q3](https://static.cninfo.com.cn/finalpage/2016-10-29/1202803538.PDF) | 118,987,500 | 118,987,500 | 0 |

All three 2016 comparatives reproduce both printed amounts from
2015, including the unresolved March difference. Among the twelve
current and comparative positions, seven fit the nominal calculation,
two repeat one unresolved period, and three adjusted 2014 comparisons
show no difference. Retain their explicit pre-adjustment columns.
The second note was issued after September 2014. The matching
arithmetic cannot establish an accrual convention, actual payment,
EPS adjustment or a general rule for replacing either definition.

## Evidence

- Run `scripts.report_cn_september_exceptions` on the archived
  collection with the comparative cache, the shared page folder
  and `--refresh` to rebuild the evidence. File identities and
  content hashes are pinned separately in the module.
- Document proof `14073c22f591a656de23dc00f12b2b84e848a29c0333c35057059606a7abb2bb`.
- Title subset proof `7e390372aab650246e2d8fdd0131640f2e2efd4fa96e9ee5ed97f92792e65370`.
- Keep all three exclusions in the original series. Any subsequent
  rule requires its own chronological test.
