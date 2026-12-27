# C1 statement scope and the 2016 sign conflict

December 27, 2026. These are two separate source checks within the
[initial 1,109 documents](cn-comparative-scope-plan-20261227.md).
They do not alter that register or the original warnings. All amounts
below are CNY as printed in public reports. No provider value was used
to choose a column.

## 600250, September 2010

[Page 9](https://static.cninfo.com.cn/finalpage/2010-10-29/58594663.PDF#page=9)
contains the consolidated income statement. Page 10 has a separate
company-only statement. In the native text of page 10, the title
followed the data. A reader could inherit the preceding title even
though the printed heading on page 10 clearly says company-only.
The two original readers returned different orders for the company
amounts. Neither order was credited.

| Period | Consolidated parent profit | Company-only profit |
| --- | ---: | ---: |
| January through September 2010 | 8,204,448.69 | 28,195,801.53 |
| January through September 2009 | 14,573,058.58 | 22,286,970.12 |
| July through September 2010 | 2,418,658.84 | 12,896,429.78 |
| July through September 2009 | 3,093,039.15 | 5,685,604.65 |

The [summary on page 3](https://static.cninfo.com.cn/finalpage/2010-10-29/58594663.PDF#page=3)
independently confirms both 2010 durations and the change in quarterly
profit. Each consolidated parent amount plus minority interest
equals the corresponding total. On page 10 all four totals equal
the company-only amounts and the minority line has four dashes.
A dash supplies no numeric observation.
[The separate check](../../scripts/report_cn_comparative_grid.py)
preserves the two grids and the original conflict by fingerprint.
Its digest is `0a1a9b02cc2d8bd4288b8c481e0c7c7d6622d7b8dbc4ebd8b9e1a7ae3cd5d642`.

The other known interim conflict remains the
[2013 half-year report of 002002](cn-prior-documents-results-20261227.md).
The two original readers agree on current income, but pages 7
and 36 show a different comparison from page 17. No preference
was inferred from the repetition or the provider.

## 600321, December 2016

The [annual summary and quarterly grid](https://static.cninfo.com.cn/finalpage/2017-03-29/1203216902.PDF#page=5)
have opposite signs in the original. We verified the
[annual study](cn-advanced-layout-results-20261227.md) again and
located all three earlier reports in the retained archive of
1,747 public filings. Each was filed in 2016. Two native readers
agree on the used rows, their dates and the company identity.
All calculations use signed integer fen.

| Through | Quarter in the annual table | Cumulative sum | Printed cumulative profit |
| --- | ---: | ---: | ---: |
| [March](https://static.cninfo.com.cn/finalpage/2016-04-30/1202283082.PDF#page=3) | -18,938,004.31 | -18,938,004.31 | -18,938,004.31 |
| [June](https://static.cninfo.com.cn/finalpage/2016-08-26/1202618396.PDF#page=5) | -111,671,783.57 | -130,609,787.88 | -130,609,787.88 |
| [September](https://static.cninfo.com.cn/finalpage/2016-10-26/1202786152.PDF#page=3) | 35,308,231.66 | -95,301,556.22 | -95,301,556.22 |
| [December](https://static.cninfo.com.cn/finalpage/2017-03-29/1203216902.PDF#page=62) | 91,145,457.43 | -4,156,098.79 | 4,156,098.79 |

The difference of 8,312,197.58 is exactly twice the positive
annual figure. The third-quarter report also states the separate
July to September amount on page 17. Flipping one quarterly sign
would not reconcile the two annual totals. No fourth quarter was
inferred. The annual report marked the quarterly differences
explanation as inapplicable.

- On [pages 115 and 116](https://static.cninfo.com.cn/finalpage/2017-03-29/1203216902.PDF#page=115)
  opening retained earnings of 45,615,593.25 plus positive parent
  profit of 4,156,098.79 less the statutory reserve of 1,639,020.14
  reconcile exactly to 48,132,671.90. The year also appears with the
  positive sign in the ordinary-shareholder tables on pages 153 and
  154. These checks inside the same filing leave the December
  quarter unconfirmed.
- In the first quarter, printed consolidated net profit less parent
  profit and minority interest is negative one fen. The other nine
  tested columns balance. Preserve this separate exception.
- The interim comparison has a second risk. The [June summary](https://static.cninfo.com.cn/finalpage/2016-08-26/1202618396.PDF#page=5)
  shows 2015 half-year parent profit of 12,378,253.69 after
  adjustment and 18,578,459.37 before adjustment. The
  [statement on page 34](https://static.cninfo.com.cn/finalpage/2016-08-26/1202618396.PDF#page=34)
  shows -57,109,858.14 in the prior column. Both that figure and
  the prior revenue of 564,425,720.51 equal the 2015 annual values
  printed in the 2016 annual report. The two June presentations
  agree on the current amount. The prior statement column does
  not establish a usable six-month comparison. A later annual
  check cannot establish what was available on the earlier date.

[The four-report check](../../scripts/report_cn_comparative_bridge.py)
binds the same cover, code, period, currency, amount, receipt and
position to the original register. It reproduces
`cf745e82da1c0a80e95272cbcb7ecdafdd9726b6a9c05a1174be490745ef889e`.
Neither case amends a production input. All failed admissions
and the sealed dates remain unchanged.
