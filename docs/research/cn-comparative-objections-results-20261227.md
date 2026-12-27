# C1 physical and quarterly statement objections

December 27, 2026. Reconstructing the [full objection list](cn-comparative-units-plan-20261227.md)
from 2,061 original failures gives 34 dual-reader matches with
subsequent objections, one arithmetic failure and one position
failure. The eight quarter panels below are a subset of these
36 reports. All eight now have independent physical confirmation
of the four quarterly amounts. **Seven add up to the annual
statement exactly. One differs by one fen.** The new check
does not change the [prior decision](cn-comparative-unshared-results-20261227.md)
for any document.

## Original annuals

The last column is the annual parent profit minus the four
separately printed quarterly allocations in integer fen. It
does not use the supplier file. Verify each release and
both physical readers independently, including both versions
of 600162.

| Code | Year | Report number | Annual statement page | Quarter page | Earlier quarterly evidence | Difference |
| --- | ---: | --- | ---: | ---: | --- | ---: |
| 600325 | 2018 | [1206021783](https://static.cninfo.com.cn/finalpage/2019-04-16/1206021783.PDF) | 94 | 8 | PDFium | 0 |
| 600048 | 2018 | [1206021832](https://static.cninfo.com.cn/finalpage/2019-04-16/1206021832.PDF) | 80 | 6 | PyPDF | 0 |
| 600662 | 2019 | [1207543136](https://static.cninfo.com.cn/finalpage/2020-04-21/1207543136.PDF) | 104 | 9 | PDFium | 0 |
| 600162 | 2019 | [1207548708](https://static.cninfo.com.cn/finalpage/2020-04-22/1207548708.PDF) | 81 | 7 | PDFium | 0 |
| 600162 | 2019 | [1207554703](https://static.cninfo.com.cn/finalpage/2020-04-23/1207554703.PDF) | 81 | 7 | PDFium | 0 |
| 601999 | 2019 | [1207611421](https://static.cninfo.com.cn/finalpage/2020-04-25/1207611421.PDF) | 82 | 9 | Both | -1 |
| 600809 | 2019 | [1207634812](https://static.cninfo.com.cn/finalpage/2020-04-28/1207634812.PDF) | 63 | 6 | PyPDF | 0 |
| 600764 | 2019 | [1207656178](https://static.cninfo.com.cn/finalpage/2020-04-29/1207656178.PDF) | 83 | 7 | PyPDF | 0 |

For each filing both engines identify the same calendar-year
heading, CNY unit, ordered quarter names and four explicit
three-month ranges. The two independent rows for revenue and
parent income must each have four signed cells. A comparison
of every text-run start with its PDFium glyph also works on
the split second-quarter token in 600048. All four amounts
and all four cumulative sums agree with every earlier reading.
The earlier single-reader assessment, the 600162 version
warning and the 601999 discrepancy remain in the register.
No quarter was computed as a balancing difference.

## The two original position failures

- On [600648 FY2010](https://static.cninfo.com.cn/finalpage/2011-03-16/59126099.PDF)
  page 43, all additions balance. One horizontal difference
  reaches 43.8 points. The allowed maximum is five. Agreement
  on the amounts cannot cure the positioning issue.
- On [600821 September 2020](https://static.cninfo.com.cn/finalpage/2020-10-31/1208665347.PDF)
  page 19, net income less the parent and minority allocations
  is 1, -2, -1 and -2 fen. The order is current and previous
  stand-alone third quarters, followed by current and previous
  nine months. Both readers give the same residuals. No
  rounding cause or missing item was assumed.

## Offline evidence

Use the original Conda deepstock environment. On the server
run `python -B -m scripts.report_cn_income_objection_list`.
On the quantitative computer run
`python -B -m scripts.report_cn_income_objections --folder "$ROOT/scope-pages" --cache "$ROOT/comparative" --save`
using the pinned reader path and private reader folder as ROOT.

- List `d32ef235201d9975f4c08f03208e30153b7a5ee98e4f0d2cc07e2230ac71cf16`
- Original readings `81215dbcbf92253b3414cae17b6844710e3547109c478954e6f291805251834c`
- Sixteen page grids `3b9de479be8ff2b95a0cb3983555a31614fec4d77f344471e2cbf86e84678234`
- Reconciliation `6b8015e2e35821495c868cffac85bdd1d1ddd33ee1c69d7afa5abcad29602e15`

No supplier amounts, new prices, observations, inputs, orders
or results were used. The separate unit and currency follow-up
has its own denominator.
