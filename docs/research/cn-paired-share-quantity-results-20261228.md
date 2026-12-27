# Turnover by reported share class and recorded volume

December 28, 2026 in China. On **601126, October 23,
2020**, the two daily quantities agree. Subtracting the
reported closing auction makes both original Tushare
rates fit on their own recorded bases. The unrestricted
amount for the first rate equals the [2019 fiscal
amount](cn-paired-treasury-timing-results-20261228.md).
The second distributor fits the **full day** at four
places with the [June unrestricted amount](cn-paired-share-repurchase-results-20261228.md),
which equals total shares. It fails a six-place test.
The data do not establish either production formula.

## Fixed 2020 pairs

Reopen all 46 [auction comparisons](cn-turnover-intraday-results-20261227.md)
and the earlier July 2013 pair under the
[quantity plan](cn-paired-share-quantity-plan-20261228.md).
Apply the three original rate intervals to integer shares.
Check turnover on circulating and issued amounts separately.
Free-share turnover always uses the reported free shares.
Do not round the six-place center to four before comparison.

| Group and volume | Primary, circulating | Free | Both primary | Second, circulating at 4 | Second, issued at 4 | Second at 6 on either |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 23 cases, either daily source | 0 | 0 | 0 | 22 | 11 | 0 |
| Cases, Tushare less auction | 20 | 22 | 20 | 1 | 1 | 0 |
| Cases, BaoStock less auction | 21 | 22 | 21 | 1 | 1 | 0 |
| 23 controls, either daily source | 23 | 23 | 23 | 23 | 13 | 0 |
| Controls, either less auction | 0 | 0 | 0 | 0 | 0 | 0 |

- No rounding ties on these 46 checks. Circulating and
  issued are equal on ten cases and thirteen controls.
  Of the eleven cases that fit full secondary turnover
  at four places on issued shares, only 601126 has a
  distinct circulating amount. The [source precision](cn-paired-rate-scale-results-20261228.md)
  changes between earlier and later dates in this set.
- 601801 and 603813 remain the two cases with at least
  one Tushare rate failing even after auction subtraction
  on the second volume. The first fits free turnover.
  Its second rate fits at four places before and after
  subtraction. The second fits neither Tushare rate
  after subtraction. Each has the same issued and
  circulating count. Keep these two arithmetic differences
  separate from the 601126 share definition issue.
- On July 15, 2013 both Tushare rates fit the original
  002357 quantities. Its paired distributor fails at
  both resolutions. The 002358 control fits the two
  original rates and the second at both resolutions
  on circulating shares. There is no auction observation
  here for either. No inference from a missing quantity.

Run [the check](../../scripts/report_cn_paired_share_quantities.py)
as `python -B -m scripts.report_cn_paired_share_quantities --save`
in Conda deepstock on the server. The original fields,
admissions and restricted period are unchanged.

- Verification SHA-256 `8e8811a4c3ec184c48e47b6fe633b68442268fdc431278b345ab15ba18908193`.
