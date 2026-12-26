# What the seven changed EPS pairs printed in the first retained release

December 27, 2026 in China. **Both columns of Western Digital changed
between its January results and its February report.** GE and
Ameriprise had already printed the revised prior year in other filings
in April 2023. The seven cases establish a version and timing problem.
They provide no estimate of its prevalence outside this selected set.

## Fixed readings

Follow the [plan](us-revision-release-plan-20261227.md) with all
seven differences in the [periodic check](us-native-eps-20261227.md).
Each event has one retained linked 8-K attachment. None passed the
original basic and diluted screen. Keep the [37 joint observations](us-exhibit-history-20261227.md)
unchanged. The seven here were identified using subsequent filings,
so this is a retrospective comparison only.

Freeze the [cited headings](../../scripts/sec_revision_headings.py)
and positions before testing the amounts. Require two readings
of each full table, using lxml and the standard HTML parser, retaining
currency, parentheses, decimal places, column spans, printed
labels and section titles. Require consistent rows and columns
through both years. Two tables have paired percentage headers over
two rows. Ignore only verified empty hidden cells beyond the
relevant columns. Some tables explicitly put the dollar sign
only on the first EPS line. Require that anchor on the adjacent
basic row before accepting the fiscal-year diluted row.
These checks are specific to these eight tables. They cannot be
used in an automated sample selection rule.

The next table shows the original 8-K session and the earliest
possible current periodic session, using the existing timing
rules. Both are US exchange dates. The prior-year filing cleared
the calendar check in all seven. The only current periodic
document within the bound was Axon. The sources link to each
public 8-K exhibit. Each current EPS also has a jointly printed
basic and diluted statement in the later periodic report.

| Issuer | 8-K session | Periodic bound | Printed columns in the results release |
| --- | --- | --- | --- |
| [GE](https://www.sec.gov/Archives/edgar/data/40545/000004054524000024/ge4q2023earningsrelease.htm) | Jan 23 | Feb 2 | The two net measures for each full year agree with the later report. The continuing operations rows refer to a different measure. |
| [Ameriprise](https://www.sec.gov/Archives/edgar/data/820027/000082002724000003/q42023er.htm) | Jan 25 | Feb 23 | The two year-to-date diluted amounts agree with the later years in both tables. Full-year wording appears in the narrative. Keep the summary and reconciliation separate. No basic full-year column in the cited tables. |
| [Western Digital](https://www.sec.gov/Archives/edgar/data/106040/000010604024000003/ex991-pressreleaseq224.htm) | Jan 26 | Feb 13 | The prior quarter still matches its original report. The current quarter disagrees with the later one on both measures. Exclude the six-month columns. |
| [Cardinal Health](https://www.sec.gov/Archives/edgar/data/721371/000072137124000054/a24q4_x063024xex991xnewsre.htm) | Aug 14 | Aug 15 | Both fiscal years agree with the later report. The table says fiscal year without a day. The footnote gives an increase of $0.26 in the prior diluted amount. Keep the fourth quarter separate. |
| [Cooper](https://www.sec.gov/Archives/edgar/data/711404/000071140424000058/cooperq32024pressrelease.htm) | Aug 29 | Aug 30 | Diluted only, already adjusted for the February 16 split. The three-month amounts agree with the later report. |
| [Axon](https://www.sec.gov/Archives/edgar/data/1069183/000106918324000055/axon-20241107xex991.htm) | Nov 8 | Nov 8 | Both three-month amounts for both measures agree with the later report. The announcement names prior errors and points to the later report. The nine-month and June columns stay separate. |
| [Lam Research](https://www.sec.gov/Archives/edgar/data/707549/000070754924000125/lrcx_exhibitx991xq1x2025.htm) | Oct 24 | Oct 29 | Both pre-split prior amounts agree with the older filing. The post-split rows agree with the later filing for both years. Keep both presentations. |

All dates in the table are in 2024. The 34 cells include 18 total
EPS amounts, four continuing operations controls, eight amounts
spanning Lam's two bases and four year-to-date cells including the
repeat. Among the ordinary totals, seven prior-year cells agree
with the later comparative and two with the earlier original.
Seven current cells agree with the later current report and two
do not. This includes the two fiscal-year measures at Cardinal,
which lack an explicit day in the table. Requiring a full date,
unambiguous basis and both fields leaves GE, Western Digital and
Axon for this separate reading. It leaves the existing approval
decision unchanged.

## Additional public chronology

These public documents were inspected separately from the retained
receipts. A dated public appearance gives an upper bound on first
disclosure. It cannot establish the first dissemination or the time
a system received it.

- [GE's original note 18](https://www.sec.gov/Archives/edgar/data/40545/000004054523000023/ge-20221231.htm)
  gives 2022 basic and diluted EPS of -$0.06 and -$0.05.
  The [April 25, 2023 filing](https://www.sec.gov/Archives/edgar/data/40545/000004054523000137/ge-20230425.htm)
  identifies HealthCare reclassification and adoption of ASU 2018-12.
  [Recast note 18](https://www.sec.gov/Archives/edgar/data/40545/000004054523000137/ge-20230425_d2.htm)
  already shows $0.05 for each, as does the [later comparative](https://www.sec.gov/Archives/edgar/data/40545/000004054524000027/ge-20231231.htm).
  In millions, the printed EPS numerators move from 584 plus
  -644 to -1,097 plus 1,151, so the net changes from -60 to 54.
  The diluted denominator changes from 1,101 to 1,096, with basic
  unchanged at 1,096. The two rounded original share components
  sum to 1,102. Use the printed total of 1,101. Do not substitute the statement net income
  for the EPS numerator or allocate the change to a single cause.
  This establishes an intervening recast and the change in sign.
  It is outside the original two-document comparison.
- [Ameriprise's April 13, 2023 filing](https://www.sec.gov/Archives/edgar/data/820027/000110465923045048/tm2312654d1_8k.htm)
  includes a [recast supplement](https://www.sec.gov/Archives/edgar/data/820027/000110465923045048/tm2312654d1_ex99-1.htm)
  with prior basic and diluted EPS of $28.29 and $27.70.
  The [later reconciliation](https://www.sec.gov/Archives/edgar/data/820027/000082002724000015/amp-20231231.htm)
  adds $5.30 to $22.99 and $5.19 to $22.51. Neither earlier public
  number supplies a missing annual row in the January exhibit.
- [Western Digital's January 25 release](https://www.sec.gov/Archives/edgar/data/106040/000010604024000003/ex991-pressreleaseq224.htm)
  reports -$0.87 and -$1.40 for the quarter and the same quarter
  a year earlier, for both concepts. The [February 12 report](https://www.sec.gov/Archives/edgar/data/106040/000010604024000014/wdc-20231229.htm)
  gives -$0.93 and -$1.42. Note 17 shows the prior-period correction
  of -$0.02 and discusses Flash Ventures lease accounting.
  That bridge alone does not explain the entire current change.
- [Axon note 19](https://www.sec.gov/Archives/edgar/data/1069183/000106918324000061/axon-20240930.htm)
  gives the separate reconciliation and discusses accounting for
  resellers. The later filing and the exhibit have different
  acceptance times even though their session bounds coincide.
  Lam explicitly names its October 2 split and Cooper names its
  February split. No retrospective division was applied.

## Reproduction

On Windows after the [attachment inventory](us-other-exhibits-20261227.md),
run `conda run -n deepstock python -B -m scripts.report_sec_release_revisions --save`.
The two offline readings agreed on
`e6e984aa844aad1f62d59979af1a5df3d5bb15ec9b3265f19d729bf2757cd4b7`.
The detailed register stays on the quantitative host. No fresh project
EDGAR requests, prices, scores, paid model, trials, event changes or
holdout access. The original historical study remains closed.
