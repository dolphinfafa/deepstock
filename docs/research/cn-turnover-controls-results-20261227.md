# Daily activity controls for the C1 history review

December 27, 2026. **All 734 closing prices match across two
distributors. Volume matches at single-share precision in 732.**
On 53 of 367 control observations the other turnover field is
outside half a unit of the first distributor's displayed precision.
Agreement on prices cannot establish interchangeability of rates.

## Scope and independent receipt checks

Follow the [fixed pairing](cn-turnover-controls-plan-20261227.md)
for the [original monthly histories](cn-turnover-window-results-20261227.md).
There are 367 cases on 344 exchange dates. Pair each once with
a different quoted observation on that date and venue. Use the next
higher eligible code, wrapping when needed. The paired set contains
79 dated symbols. Keep warm-up observations. No estimates for the
[four daily status disagreements](cn-status-results-20261227.md).

The [BaoStock daily archive](https://www.baostock.com/mainContent?file=stockKData.md)
provided 144 selected blocks with unadjusted values. The 12 initial
blocks preceded the remaining 132. Pause at the local disk reserve
and resume from checked receipts. The completed review verified
each session, symbol, adjustment mode, trading flag and risk flag.
No missing key or empty field. No extrapolation to other dates.
Both distributors could rely on some of the same upstream data.

Compare [daily volumes](https://tushare.pro/document/2?doc_id=27)
as shares and [daily rates](https://tushare.pro/document/2?doc_id=32)
as percentages. The two volume differences occur on March 18, 2020.
The second volume is 20 shares higher for 600301.SH and 34 higher
for 603005.SH. Both are within half a lot. Using these quantities
with the original shares and reported rates leaves both failures.
The rate column below counts absolute differences at or below
0.000050 percentage points. Include five ties in the cases and
three in the controls. Prices are the unadjusted daily observations.

| Group | Observations | Same close | Same shares traded | Rates within tolerance |
| --- | ---: | ---: | ---: | ---: |
| All cases | 367 | 367 | 365 | 339 |
| Same-date controls | 367 | 367 | 367 | 314 |
| Share or value discrepancy | 342 | 342 | 340 | 314 |
| Of these, repeated across three listings | 314 | 314 | 314 | 314 |
| Of these, remaining cases | 28 | 28 | 26 | 0 |
| Of the 28, October 23, 2020 | 20 | 20 | 20 | 0 |
| Quoted with zero reported rate | 9 | 9 | 9 | 9 |
| Inconsistent indicators | 15 | 15 | 15 | 15 |
| Bar on master code only | 1 | 1 | 1 | 1 |

The 342 comprise 235 rate differences alone, 58 involving only
market values and 49 involving both. The 20 October observations
are all Shanghai listings. They disagree on rates despite exact
price and volume matches. The second rate matches the volume and
primary unrestricted shares at four-decimal precision for 19 of
those 20, and at six decimals for none. Even in the 367 controls
only 233 reproduce the second rate at six decimals on that basis.
Trailing zeros can mask differences in effective precision.

All nine quoted zeros have positive volume. Six also show a zero
in the other source and three have a small positive rate. All 15
[invalid share records](cn-share-exercise-20261226.md) have identical
reported rates. Their conflicting capitalization ordering remains.
The historical symbol on November 14, 2013 is available at the
second distributor for [000022.SZ](cn-monthly-identity-20261224.md).

All 12 mature month-end observations with arithmetic discrepancies
have matching daily closes, exact volume and turnover within the
display tolerance. Eleven concern 002563.SZ and one 002862.SZ.
See the [issuer evidence](cn-turnover-notices-results-20261227.md)
and the [same-table tests](cn-indicator-identity-results-20261227.md).
Month-end agreement cannot resolve a shared source defect.

## Reproduction

Use the development server in the deepstock Conda environment.
Run the [capture verifier](../../scripts/capture_cn_turnover_controls.py)
without network options and then
`python -B -m scripts.report_cn_turnover_controls --save`.
Both use the preserved receipts. The [comparison](../../scripts/report_cn_turnover_controls.py)
requires the original development records. The share bounds in the
private packet are integer intersections using inclusive endpoints.
No fitted values enter the panel.

| Register | SHA-256 |
| --- | --- |
| Selection | `3249403810bae84d0878495b00b2c9cb0d7a79b1a219fd4769b9b1f7787dc2e1` |
| Daily fields | `657ef26e409f62cc30b80381eabdf37d65a77900ab689f874d7cffb306ee606c` |
| Other distributor | `8b28be799c7943801697c5cad2cdd2a9252f29e5f6de6b42f77b337741c05850` |
| Comparison | `a92e39bdce7f17ac948e57dcf319c64b360a78f201c7fe2fb1e30c4342d35e73` |

No score, outcome, trading action or access to sealed observations.
