# Earlier share counts and their daily comparisons

December 28, 2026 in China. Of 28 cases with differing
turnover rates and their 28 fixed peers, only **one case
and six peers** have a complete share table in this pass.
Four of the 14 tables have both after quantities equal to
the original daily unrestricted and issued shares. The
other ten have a different unrestricted amount. This
does not date each change or establish a source correction.

## The four matching after columns

| Issuer | Source day | Document compared | First rate, four decimals | Second rate, four-place width | Second rate, six places |
| --- | --- | --- | --- | --- | --- |
| 600109 case | 2014-05-29 | 2013 annual, page 49 | Fail | Pass | Pass |
| 600378 peer | 2020-10-23 | 2020 interim, page 44 | Pass | Pass | Fail |
| 600933 peer | 2020-10-23 | September 23 unlock, page 5 | Pass | Pass | Fail |
| 601127 peer | 2020-10-23 | September 30 conversion report, page 2 | Pass | Pass | Fail |

The [annual amount](cn-paired-share-columns-results-20261228.md)
on 600109 supports the [earlier bond documents](cn-turnover-earlier-results-20261227.md).
This is additional evidence for one known disagreement.
The [third quarter report on conversions](cn-paired-share-action-results-20261228.md)
for 601127 resolves the difference from the June quantities
on that control. It supplies no issuer evidence for 601126.
The other after columns on that control do not agree with
the October daily count. Their coarsely overlapping
100,000-share groups cannot prove agreement. The September
23 peer example is still a scenario without date evidence
in the table itself.

Of 14 tables, nine have a dated period and nine match the
issued count, with potentially different membership. Four
match the unrestricted amount and all four also match
issued. The other 49 issuers have no comparison here.
Preserve the [two residual cases](cn-paired-distribution-results-20261228.md)
and [104 affected monthly uses](cn-monthly-field-uses-results-20261228.md).
None of these checks establishes timely availability,
unchanged shares through a trading day or general accuracy
at either distributor. ADX, Defensive, the C1 decision
and both admissions remain unchanged.

## Offline checks

On the server in Conda deepstock use
`python -B -m scripts.report_cn_paired_endpoints --save`.
The [verifier](../../scripts/report_cn_paired_endpoints.py)
reproduces all 367 original pairs, 28 selected pairs,
56 public windows, daily inputs and indicators. Compare
the three archived share fields directly by receipt. Use
four-place width on the unrounded six-place alternate
center and check its own precision separately. Also keep
all before comparisons, unavailable exact tests, broad
boundaries and empty intervals. No number is recovered
from a receipt. No backdating or strategy input.

Public SHA-256 `9faaf7987894d1037af4f7ddd86907dd0d45f44b656c8a49e15ee4c9cdbd5342`.
Comparison SHA-256 `b1c44d237e8f3f7205483ecb70dc7d4a33474a11b1e8602d921fce7732050f9e`.
