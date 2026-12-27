# C1 evidence when a before column is split across lines

December 27, 2026. In the [1,109 retained filings](cn-comparative-held-fields-20261227.md),
123 had at least one explicit adjustment row. The first two
readers agreed on the current, adjusted and former amounts
in 122. Only one was recognized by just one native parser.
A [separate check](cn-comparative-wrapped-plan-20261227.md)
reproduced its three positions without using provider values.

## 600381, first nine months of 2013

The [printed summary on page 4](https://static.cninfo.com.cn/finalpage/2013-10-31/63218336.PDF#page=4)
shows the reporting currency and unit on line 5. The two text
engines place the end of the parent earnings caption on lines 23
and 31. The second position falls outside the 24-line unit check.
In physical order both see the same nine-month duration, unit,
column headings, revenue row and split earnings caption.
The parent earnings row shows current earnings of CNY
-1,858,158,323.94 and a loss of CNY 60,070,928.01 in both
earlier columns. The first prior column is after adjustment
and the second is before. A heading alone does not establish
an actual change.

The [additional position test](../../scripts/report_cn_comparative_wrapped.py)
requires the exact unit and duration on the same page. It
locates the two adjustment captions before reading the cells
and checks both glyph and run positions on the revenue and
parent earnings rows. It deliberately accepts only this limited
layout. Of 122 other pages from the first collections, eight
fit these constraints. All eight agreed. The other 114 did not
supply this layout. Their native evidence is unchanged.
This is a known case, with eight comparison pages, not an
independent performance sample.

| Scope | Pages | Reproduced positions | Equal former and adjusted | Register |
| --- | ---: | ---: | ---: | --- |
| Server | 66 | 5 | 2 | `eac49c5af7dc06f1df9d31921f0279ea332a88bb62ff0cd0143be894cb6a2b23` |
| Quantitative computer, earlier files | 57 | 4 | 0 | `32ac4839d41e8186a7814baf8520a91a775c0d61929b7694f7c35c1be5860433` |

The two large files have no selected explicit position. The
123-page check is independent of the 11,032-file review.
The selected page set and before-column evidence reproduce
`a500416e60fe680d8a0ae4a4c305e668548c0ce02644cd873381308893e60801`.
For these same 1,109 files the [repeat check](cn-comparative-repetition-plan-20261227.md)
found no interim amount equal to a prior annual in this subset,
digest `669d7e3a3c5a81a36d2d354f20293bdd83aadd4636b998877619ca83bf0cdf1e`.
The subset excludes many earlier annual reports. This cannot
resolve the 600321 case or establish the full incidence.

Reproduce with the original collection, receipt ledger, private
page cache and pinned versions in deepstock Conda. Use
`python -B -m scripts.report_cn_comparative_wrapped "$scope" --archive "$reading" --cache "$pages" --refresh`.
Keep every one-sided observation outside strict approval and preserve
both dated readings. No change to the 476, no data purchase and
no change to investment decisions.
