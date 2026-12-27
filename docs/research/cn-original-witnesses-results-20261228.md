# C1 original reports and changes visible at month-end

December 28, 2026 in China. **1,897 of 2,027 issuer-months** have
one same-day periodic publication per role with the supplier's
signed amount in each. This is an increase of 327 since the
[common reader pass](cn-other-readings-results-20261228.md).
**38** of the 1,897 already have a different amount in a later
version before the cutoff. The count is 19 in the overlapping
normal, quoted subset. Do not apply these as input corrections.

## Recheck of later publications

The [predeclared review](cn-original-witnesses-plan-20261228.md)
covers every earlier signed register entry, every unresolved
report and every role. The [revision script](../../scripts/report_cn_later_releases.py)
checked all 52 months previously flagged for a different or
unreadable final figure within the 1,570. The 37 changes on
eight issuers were confirmed. The 15 unknowns on 000056 and
002470 agree with both original tables. For 600671, the
[correction](https://static.cninfo.com.cn/finalpage/2019-08-28/1206654227.PDF#page=25)
has both summaries on pages 25-26 and separate consolidated
statements on pages 30-32. Check net income against parent plus
minority in each of four columns and use the January-September
column only. For 000511, corroborate the code and issuer on
page 5 and the year on page 6. Preserve the automatic identity
warnings on those reports.

**One more case appeared in the expanded population.** For
600844's 2019 annual, the [April 30 report](https://static.cninfo.com.cn/finalpage/2020-04-30/1207694243.PDF#page=5)
and [June 3 revision](https://static.cninfo.com.cn/finalpage/2020-06-03/1207889775.PDF#page=5)
agree. The [July 1 revision](https://static.cninfo.com.cn/finalpage/2020-07-01/1207979096.PDF#page=5)
differs. The earlier signed register used pages 5 and 57 in all
three, and both new summary reads agree on page 5. July 31 is
the only affected cutoff in this population. The [next accounting
check](cn-revised-amounts-plan-20261228.md) includes all nine
issuers and the converse chronology on 000030.

## Coverage after rechecking the 121 reports

Of 411 earlier reports, 355 had agreeing exact amounts in the
original common reading, 54 add a signed amount and two have
only rounded evidence. Recheck all 97 server reports and 24 on
the quantitative computer without seeing supplier figures.
The [additional reader](../../scripts/report_cn_original_supplement.py)
uses the full ownership caption and current period, treating
an earlier standalone Q3 column separately. 115 summaries and
31 annual readings overlap. Four summaries have one fragmented
view and require an intact amount from the other reader.

Of 1,532 periodic files, 1,411 have the earlier common reading.
Add 103 exact new readings, including 52 also supported by the
previous tables. Two further originals have prior testimony
alone. The result is 1,516 exact current amounts. The 14 coarse
displays and two still unreadable reports remain separate. Replay
[600250's original physical grid](cn-comparative-grid-results-20261227.md)
on pages 3, 9 and 10. The independent summary equals the
consolidated amount. Retain the company-only reading conflict.

| Field population | Unique date and equal | Tied equal | Different | Coarse equal | Coarse other | Unreadable | Absent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Added, 282 | 276 | 1 | 1 | 1 | 1 | 0 | 2 |
| Retained, 1,044 | 1,006 | 10 | 0 | 11 | 1 | 2 | 14 |
| Distinct, 1,326 | 1,282 | 11 | 1 | 12 | 2 | 2 | 16 |
| Uses, 6,081 | 5,910 | 48 | 3 | 48 | 12 | 11 | 49 |

All 11 tied positions agree on amount, including 000820 and
601113. No same-day order inferred. Among 113 uses with a
different figure somewhere in their history, 38 have a newly
visible different amount, 37 lack a periodic title on the supplier
date and have an earlier different amount, 35 agree on the
supplier and latest dates despite a different first amount,
and three on 000030 agree only with the later amount.

| Three-role cohort | Total | Original | Unique match | With ties | With other evidence | First match | Last match | Changed later |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Same amount | 826 | 672 | 797 | 812 | 823 | 776 | 803 | 0 |
| Comparative caution | 420 | 293 | 399 | 409 | 409 | 399 | 392 | 7 |
| Other | 781 | 605 | 701 | 724 | 756 | 690 | 674 | 31 |
| All | 2,027 | 1,570 | 1,897 | 1,945 | 1,988 | 1,865 | 1,869 | 38 |
| Normal and quoted | 1,575 | 1,223 | 1,478 | 1,503 | 1,544 | 1,456 | 1,462 | 19 |

The final row overlaps the others. First and last use unique
periodic dates strictly before the cutoff. Changing the scope can
also omit a same-day correction or introduce a different version.
Do not subtract these columns to infer the number of revisions.
The 1,988 include separate dated corroboration, including annual
quarterly sums. None establishes a missing periodic publication.
Of the 1,897 unique matches, only 735 have direct issuer evidence
in every report and 1,208 have a marked title in at least one
position. Retain all warnings.

The remaining 39 months comprise 20 with coarsely printed
summaries on 600036 and 601186, 11 unreadable exact positions
by use on 002506 and 000519, three with only an earlier match
on 000587 and 002291, two prospectus-only uses on 002715 and
three different amounts on 000030. [Check displayed precision and
remaining sources](cn-final-displays-plan-20261228.md) separately.
Both blocked admissions, the 240 distinct fiscal gaps, and all
sealed samples are unchanged. There is no score, return or trade.

## Reproduction

Use Conda deepstock and the pinned readers. Run the revision
script on the server with `--save`, the additional reader with
`server --save` or `quantitative --save` on the corresponding
host, then the [witness comparison](../../scripts/report_cn_original_witnesses.py)
with `--save` on the server. Share only signed receipts, status
and digests. Retain originals on the collecting hosts.

| Output | SHA-256 |
| --- | --- |
| Revision check | `a03a95336c7b884adfb356c04784f3f62a56aec478ce54bd92cfa3ccbeee0fc2` |
| Server supplement | `4301a942a4ecff0d76d22c0bccca7ae2671907294de1a6eb87577cfca847758e` |
| Quantitative supplement | `689478439cde9851b96f798f0c87abdd3b23e77ad463fc5f96b4d311eb88d3d8` |
| Corroboration | `201f3caa5ef350c99e49b870e1d5c706032a5666adccf615feaf53a32ce4706c` |
