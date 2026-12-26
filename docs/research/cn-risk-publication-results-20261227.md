# C1 name, warning and resumption dates at eight month-ends

December 27, 2026 in China. **All eight dates remain unresolved under
the original publication rule.** Two of the three warnings have a
timestamped news report before the open on that day. On the other
one, a prior ST designation and halt are documented, but the date of
the subsequent change to `*ST` differs between issuer notices. The
five quoted cases consist of three abbreviation changes and two
proposals. None of these five changes crosses a warning boundary
in the adjacent records.

The [plan](cn-risk-publication-plan-20261227.md) starts from all
72 original dates and the same [issuer window](cn-name-window-results-20261227.md).
All prior and next dated designations agreed with the corresponding
daily controls. In 67 the binary status stayed constant. The secondary
flag changed on the reviewed date in four and on the next session
in one. The [offline change history](cn-risk-cache-results-20261227.md)
has no earlier or same-day entry on five of the eight and a change
to `*ST` on the other three dates. An empty history proves nothing
about a specific day's status.

## Clock precision

The selected directory records show midnight in 56 of the 72
cases and one second after midnight in two. The other 14 show
times between 06:30 and 06:40 in China. On 53 of the 72 dates the
same issuer had another record with exactly the same timestamp.
The mature sample has seven midnight stamps, one at 00:00:01 and
seven repeats. They are all dated on the day. Neither the pattern
nor the extra second establishes when a subscriber could read a
notice. Keep the [separate public references](cn-risk-publication-20261227.csv).
None verifies a preceding evening publication of the final change.

## Warning and trading are separate facts

| Issuer | Facts available at different dates | Retained daily history |
| --- | --- | --- |
| [000958](https://static.cninfo.com.cn/finalpage/2013-04-26/62431919.PDF) | The [April 23 notice](https://static.cninfo.com.cn/finalpage/2013-04-23/62403309.PDF) still has ST and continued suspension. Page 1 on April 26 names that date as the start of `*ST`. Page 3 refers to implementation on resumption. The [later removal notice](https://epaper.stcn.com/paper/zqsb/page/1/2014-04/02/B061/20140402B061_pdf.pdf#page=1) names May 2, 2013. | Already halted the preceding day. All 27 sessions from April 26 through June 6 were halted. First subsequent quote on June 7. The [June 7 notice](https://static.cninfo.com.cn/finalpage/2013-06-07/62567281.PDF) prints `*ST`. No choice among the competing implementation dates. |
| [600074](https://static.cninfo.com.cn/finalpage/2013-04-26/62431778.PDF) | April 26, 2013 warning, one-day halt and planned May 2 resumption. [07:14 bulletin](https://finance.sina.com.cn/stock/s/20130426/071415286206.shtml) on April 26. The [May 2 court reorganization notice, section five](https://epaper.stcn.com/paper/zqsb/page/1/2013-05/02/B009/20130502B009_pdf.pdf#page=1) announced another day of suspension. | April 26 and May 2 were consecutive halted sessions. First new quote on May 3, consistent with the second notice. Do not infer May 2 execution from the first announcement. |
| [600090](https://static.cninfo.com.cn/finalpage/2020-06-30/1207969792.PDF) | Page 1 gives June 30, 2020 as the start and also says trading resumes under the warning on July 1. The [00:24 news report](https://finance.sina.com.cn/roll/2020-06-30/doc-iircuyvk1097470.shtml) on June 30 mentions the halt and the July 1 change. | June 30 halt and July 1 quote. The news report does not establish advance receipt on June 29. |

## Corporate names and proposed abbreviations

The other five issuers have quotes on the preceding session, on the
date and on the next exchange session. A quote does not establish a
tradable opening. A changed legal name does not establish a changed
market abbreviation.

- The [002568 July 31, 2015 decision](https://static.cninfo.com.cn/finalpage/2015-07-31/1201370084.PDF#page=4)
  calls the new name provisional and requires approvals. Page 6
  includes the proposal among those requiring shareholders' votes.
  A [newspaper copy](https://epaper.cs.com.cn/zgzqb/images/2015-07/31/B072/ZQBXP0720731C.pdf#page=1)
  has only a date in this check. The [December notice](https://static.cninfo.com.cn/finalpage/2015-12-23/1201852692.PDF)
  explicitly retained the old abbreviation.
- [002400 on March 29, 2018](https://static.cninfo.com.cn/finalpage/2018-03-29/1204534885.PDF#page=5)
  still required exchange approval. The [March 30 notice](https://static.cninfo.com.cn/finalpage/2018-03-30/1204543439.PDF)
  gives the effective date. Retain the earlier condition.
- [002929 on April 29, 2019](https://static.cninfo.com.cn/finalpage/2019-04-29/1206117448.PDF)
  has the changed legal name and the prior trading abbreviation
  on one page. The [April 30 notice](https://static.cninfo.com.cn/finalpage/2019-04-30/1206163058.PDF)
  gives April 30 as the date of use.
- [002033](https://static.cninfo.com.cn/finalpage/2020-03-31/1207430562.PDF)
  states a March 31, 2020 effective change. No distinct publication
  minute was verified.
- The [002411 October 30, 2020 proposal](https://static.cninfo.com.cn/finalpage/2020-10-30/1208649410.PDF)
  still required approval. The indexed [November 17 voting report](https://epaper.cs.com.cn/zgzqb/html/2020-11/17/nw.D110000zgzqb_20201117_1-B023.htm)
  shows approval on November 16. The full news page was unavailable.
  This reference cannot establish implementation. The [December 9
  issuer paper](https://static.cninfo.com.cn/finalpage/2020-12-09/1208870569.PDF)
  still prints the original abbreviation.

## Reproduction

On Linux use the pinned [PDF readers](../../scripts/cn_prior_text.py)
and the deepstock Conda environment with
`python -B -m scripts.report_cn_risk_publication --cache "$CACHE" --refresh --save`.
Use a private cache on the evidence host. Both readers reopened 13
retained PDFs totaling 42 pages, including the December 2015 follow-up.
The 11 public references are a separate manual register with overlap.
The program verifies the original digests, physical wording, adjacent
sessions and the reference register. It does not retrieve articles.
Two readings and the staged CLI agreed on
`61c7460f7728ee3ad65f9b9f81ad0ab6d33a7680a4c96885b1bc8a4f1ca1a240`.
The date-only rule, status flags, missing values, admissions and
holdout remain unchanged.
