# Which digits carry information in the second turnover rate

December 28, 2026 in China. **All 164 observations in
the 2020 part of the paired sample end in at least two
zeros after the fourth decimal.** All 82 controls reproduce
the displayed rate by rounding their own daily volume times
100 divided by recorded circulating shares to four places.
Only one of those controls also fits six-place rounding.
A six-place comparison alone overstates the frequency of
a numerical difference in this selected period.

## Fixed population

Reopen [367 cases and their peers](cn-turnover-controls-results-20261227.md)
using the [same precision review](cn-paired-rate-scale-plan-20261228.md).
Keep all six original decimal places for each comparison.
For each share class separately, divide the unrounded
integer numerator by the recorded share count. Compare
the printed field with round-half-up to four and six places.
Also retain inclusive tolerance around the printed center
and flag exact half increments independently.

| Circulating base | Records | Two or more final zeros | Within four-place tolerance | Round to 4 | Round to 6 | Both | Either |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Cases | 367 | 86 | 108 | 45 | 65 | 2 | 108 |
| Controls | 367 | 86 | 314 | 85 | 233 | 4 | 314 |
| 28 cases with different rates | 28 | 23 | 26 | 22 | 4 | 0 | 26 |
| Their controls | 28 | 23 | 28 | 23 | 5 | 0 | 28 |
| 2020 cases | 82 | 82 | 43 | 43 | 0 | 0 | 43 |
| 2020 controls | 82 | 82 | 82 | 82 | 1 | 1 | 82 |

These groups overlap. In 82 pairs both observations have
the last two decimals zero, in 277 neither does and in
eight only one does. Trailing zeros alone do not show how
a rate was computed. The selected 2020 dates give strong
evidence for retaining the four-place comparison. Neither
the transition date nor a contract for the entire vendor
history follows from this sample.

- On 601126, October 23, 2020, the original secondary
  rate rounds exactly on the [June unrestricted basis](cn-paired-share-repurchase-results-20261228.md)
  with full daily volume. Both final zeros are present.
  The yearly reported circulating amount fails both
  tests. See the [separate auction comparison](cn-paired-share-quantity-results-20261228.md).
- On 002357, July 15, 2013, the last decimal is nonzero.
  Its second rate fails both tests on the unrestricted
  amount, which equals total shares. The 002358 comparison
  has a nonzero last decimal and fits at six places.
  Preserve the earlier release and the price checks.
- Among controls there are 53 disagreements between the
  two distributors. The [calendar tracing](cn-monthly-control-dates-results-20261228.md)
  treats these as observations in their own right. The
  314 other controls give no guarantee for the universe.

Run [the server replay](../../scripts/report_cn_paired_rate_scale.py)
in Conda deepstock with
`python -B -m scripts.report_cn_paired_rate_scale --save`.

- Evidence SHA-256 `18b29720ecabc90d347a398465ac68089f343872d491765529db5aa58f9b81d8`.

No adjustment, license change, trade or access to sealed data.
