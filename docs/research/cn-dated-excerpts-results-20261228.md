# C1 disclosure excerpts and subsequent corrections

December 28, 2026 in China. The two same-day quarter excerpts
give signed, exact monetary support for **11 additional months**
(8 normal with quotes) in the previous 2,027. Broader evidence
now covers **1,999**, including 1,897 with unique full reports,
48 more with matching same-day ties, 43 other earlier checks
and these eleven. The original 1,897 remain distinct. The two
full reports themselves still have no qualifying native text.

## Five new excerpts, two retained ones

Use the [fixed excerpt plan](cn-dated-excerpts-plan-20261228.md)
and [earlier records](cn-revised-amounts-results-20261228.md).
All five missing public files were received on the quantitative
host at 17:54:24-30 UTC December 27, totaling 1,413,184 bytes.
Two earlier prospectus summaries were rechecked on the same
host. The two native PDF readings agree in all seven documents.
No amount was used to locate or choose a column.

- [002506 Q1 2012, page 1](https://static.cninfo.com.cn/finalpage/2012-04-26/60912885.PDF#page=1)
  confirms the parent amount on the same day in three uses.
  Preserve [the separate full report](https://static.cninfo.com.cn/finalpage/2012-04-26/60913129.PDF).
- [000519 Q3 2017, page 3](https://static.cninfo.com.cn/finalpage/2017-10-27/1204078588.PDF#page=3)
  confirms eight. Require January through September in column
  three, with percentages in two and four. Retain the common
  control combination and comparative restatement statement.
  [The scanned report](https://static.cninfo.com.cn/finalpage/2017-10-27/1204078586.PDF)
  remains separate.
- The two 002715 summaries 63464580 and 63465571 cover the
  first half in the printed table on page 56. Page 16 points
  to the full prospectus for January through September. They
  cannot confirm another decimal place on the two monthly uses.
- The other three excerpts match their supplier amounts for
  four term uses in three months. Their public directory dates
  are a day earlier. A signature on August 28 on
  [002291 page 6](https://static.cninfo.com.cn/finalpage/2020-08-31/1208355661.PDF#page=6)
  does not provide the August 31 release time.

## One real discrepancy on 000587

The [original full annual, pages 7-8](https://static.cninfo.com.cn/finalpage/2020-04-30/1207704387.PDF#page=7)
and [summary, page 2](https://static.cninfo.com.cn/finalpage/2020-04-30/1207704379.PDF#page=2)
have identical annual and quarterly figures on all four rows.
For revenue and parent profit the annual total is **lower**
than the sum of the four quarters. Each difference exceeds two
fen. For adjusted parent earnings and operating cash flow the
sums agree. Never substitute a computed fourth quarter or a
quarterly sum.

Verify the [later notice protocol](cn-excerpt-dates-plan-20261228.md).
The [June 17 correction, pages 1-3](https://static.cninfo.com.cn/finalpage/2020-06-17/1207932272.PDF#page=1)
identifies April 30 for the annual and calls out the fourth
quarter. On each line, the two annual tables agree with their
respective original and revised full reports. The same holds
for all sixteen quarterly cells in each version. Each of the
four annual values and fourth quarters changes. None of the
other twelve quarterly values changes. The [June 17 report](https://static.cninfo.com.cn/finalpage/2020-06-17/1207932263.PDF#page=7)
then reconciles on all four rows. Retain the May 1 supplier
date and the April 30 disclosure as separate clocks.

| Original term | Cutoff | Subsequent statement of original day | Notice available before cutoff |
| --- | --- | --- | --- |
| 000587 FY2019 | May 29 | June 17 confirms April 30 | No |
| 000587 Q1 2020 | May 29 | Annual correction does not identify this report | No |
| 002291 H1 2020 | September 30 | October 28 confirms August 31 | No |
| 002291 H1 2020 | October 30 | October 28 confirms August 31 | Yes |

For 002291 one new all-category directory page had five entries.
Check only [the October notice](https://static.cninfo.com.cn/finalpage/2020-10-28/1208626649.PDF#page=1)
(466,636 bytes, received December 27 at 18:08:04 UTC) against
the retained [revision](https://static.cninfo.com.cn/finalpage/2020-10-28/1208626650.PDF).
The notice describes a classification and consolidation issue.
The issuer states the correction has no effect on reported
performance. Retain the September 1 supplier day. Public filing
dates and subsequent statements do not prove historical retrieval.

The remaining 28 months comprise 20 at statement precision, two
at prospectus precision, three with a day mismatch and three
where only a later value agrees. All remain in the original
history. This is a different group from the missing 240.

## Offline reproduction

Use [the five-file queue](../../scripts/capture_cn_dated_excerpts.py)
in check mode on the server and collect mode **without fetch**
on the quantitative host. Run [the abbreviated reader](../../scripts/report_cn_excerpt_fields.py)
on the quantitative host. Compare [the same-day witnesses](../../scripts/report_cn_excerpt_witnesses.py)
on the server and the [dates](../../scripts/report_cn_excerpt_dates.py)
on both, quantitative first. Only the public identifiers, dates,
digests and status receipts cross between machines.

| Receipt | SHA-256 |
| --- | --- |
| Seven documents | `45a5d70b057926379cad0c85f866215e54cc9f99fd732e827c123cfee4233ed3` |
| Dual readings | `f69efbbb2b2ddb60498e0b7a78585f6e34736d6eb377f63efa615b1732036dcd` |
| Remaining cases | `aa34e4453f50f3ba9f83127190742267cd2932b9ab834b379c149cee01eaba06` |
| October notice | `df5d4b085cf23e590e19ce0cb75fbcface9dcfbb3e9a5bee5239bc44e04243dc` |
| Dated corrections | `2d3b2d1fef3e8de274910b31d6520123452012a38ba76f03aa60142bb45720bc` |
