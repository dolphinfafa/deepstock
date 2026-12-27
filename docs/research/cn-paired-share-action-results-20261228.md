# Reading the share changes between reports

December 28, 2026 in China. Twenty-five nonperiodic notices
had a movement cue. Seven include a complete printed table
in the reviewed layouts. Both original readers agree on all
cells in each of these tables. The before and after counts
balance, and every numerical change agrees. **Two** specify
the dates of both quantities directly in the headings. Keep
the other five as undated scenarios in the comparison.

## Dated evidence and hypotheses

- The [July 2 notice](https://static.cninfo.com.cn/finalpage/2020-07-02/1207991735.PDF#page=2)
  for 601127 covers March 31 to June 30, 2020. Separate
  issuance and bond conversion. The total row has dashes
  under these changes. Both component changes sum to the
  observed total difference. The June 30 limited, open and
  issued quantities match the [interim report](cn-paired-share-columns-results-20261228.md)
  and the opening figures in the [October 13 notice](https://static.cninfo.com.cn/finalpage/2020-10-13/1208538971.PDF#page=2).
- [July 3](https://static.cninfo.com.cn/finalpage/2020-07-03/1207995730.PDF#page=2)
  has conditional language and mentions July 7. Its
  starting quantities match June 30. Its proposed
  cancellation agrees in all three rows with the
  corresponding change in the October notice for June 30
  through September 30. That later notice distinguishes
  cancellation from conversion and references July 7.
  This supports the quantity retrospectively. Preserve
  the July announcement's own uncertainty. The [July 16
  pre-distribution issued amount](cn-paired-distribution-results-20261228.md)
  differs from every printed endpoint on the four tables.
  It cannot stand in for September 30 or October 23.
- For 600933 the interim report matches the before column
  of [August 19](https://static.cninfo.com.cn/finalpage/2020-08-19/1208194767.PDF#page=4).
  All six percentages agree at printed precision. Only
  unrestricted shares match from its after column to the
  [September 15](https://static.cninfo.com.cn/finalpage/2020-09-15/1208435877.PDF#page=6)
  before column. The next pair of columns agrees across
  all three measures through [September 23](https://static.cninfo.com.cn/finalpage/2020-09-23/1208473323.PDF#page=5).
  This leaves an intervening difference. Check the original
  implementation date before treating a plan as complete.
- On 603421 the [June 30 distribution](https://static.cninfo.com.cn/finalpage/2020-06-30/1207969625.PDF#page=3)
  before column agrees with the June 30 interim ending
  quantities. A same-date document and balance date do
  not establish an intraday order or prove an effective
  distribution.

## Scope and replay

Combine the [periodic tables](cn-paired-share-columns-results-20261228.md)
with the [notice checks](../../scripts/cn_paired_action_tables.py).
Keep all 45 movement candidates and the complete 56
issuer windows. Fourteen tables from seven issuers have
both columns for [comparison](cn-paired-share-endpoints-results-20261228.md).
The other 31 remain in the register. Keep unrecognized
layouts, planned actions, same-day evidence, later dates
and the [scans](cn-paired-share-scans-results-20261228.md)
separate. No market measurements enter this stage.

Use Conda deepstock with the original readers on the
quantitative computer. Retain counts and text locally.
Send only the fixed [public comparisons](../../scripts/cn_paired_endpoint_receipts.py)
with issuer, day, notice, column and share category bound
to each exact and 100,000-share group receipt.

```bash
python -B -m scripts.cn_paired_action_tables --save
python -B -m scripts.cn_paired_endpoint_receipts --save
```

- Movements SHA-256 `546919f5b0278757e598551a1ad01157e02b73c15dd8bd39e50ed3e65272501e`.
- Public comparisons SHA-256 `9faaf7987894d1037af4f7ddd86907dd0d45f44b656c8a49e15ee4c9cdbd5342`.
