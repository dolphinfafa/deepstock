# C1 opening reference prices and the supplied limits

December 26, 2026. The strongest result from checking all 5,977,679
quoted development sessions is that **all 395 openings outside the
supplied limits had a pair based on an ordinary 10% calculation**.
For 380 the endpoints match direct half-up rounding. For the remaining
15 the lower value differs by one fen under the two rounding methods.
The open is outside under either method. These mechanisms explain the
provider's arithmetic. They do not demonstrate that ordinary limits
applied or that an opening auction matched.

## First listings

The [fixed issuance check](cn-first-session-plan-20261226.md) used
eleven year-bounded [Tushare issue queries](https://tushare.pro/document/2?doc_id=123)
on the original host. The 2,479 source entries include 1,088 outside
the exact board and date check or missing the date. No out-of-window
entry was used. A subscription date and a listing date are different
fields. The 1,391 exact matches all agree between the issue price and
the daily reference, on their original symbols and dates. These fields
share a provider. Independent issuer evidence is still needed.

| First session group | Quotes | Exact issue | Ordinary endpoints from daily reference | Ordinary with half-fen difference | 144% and 64% pair | Other |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All first listings | 1,426 | 1,391 | 486 | 10 | 926 | 4 |
| Outside supplied band | 337 | 326 | 329 | 8 | 0 | 0 |
| Within supplied band | 1,089 | 1,065 | 157 | 2 | 926 | 4 |

The exact-issue column overlaps the arithmetic categories. Within the
337 exceptions there were 319 above and 18 below. Of the 326 with an
exact listing and issue price, 318 pairs match direct rounding of the
10% endpoints and eight have the half-fen discrepancy. Preserve the 11
without such an issue match, including possible shares issued through
an absorption or separation. Do not assign an IPO price based on the
first quote. The three wide pairs in the full set have lower and upper
prices of CNY 0.01 and 100,000. The remaining unexplained first listing
is 601975.SH on January 8, 2019.

## Full calendar comparison

Follow the [first pass](cn-band-audit-plan-20261226.md) and preserve
the [second reference check](cn-band-references-20261226.md). The
calendar denominator is the full quote set before any investability
filters, including all delayed opens. An observation only qualifies
for the age column after 365 calendar days on its **own date**. These
are distinct from positions or eligibility at the preceding cutoff.

| Arithmetic category | All quoted | Aged 365 days or more |
| --- | ---: | ---: |
| 10% pair | 5,748,004 | 5,418,464 |
| 5% pair | 228,400 | 228,165 |
| 144% upper and 64% lower | 926 | 0 |
| 10% pair with change rounded before subtraction | 145 | 135 |
| More than one formula fits | 7 | 7 |
| Wide pair | 3 | 0 |
| Non-integer fen endpoint | 1 | 1 |
| Unexplained | 193 | 186 |
| Total | 5,977,679 | 5,646,958 |

No separate 120% and 80% pair was found. The formulas have no role in
ST classification. Within the 395 exceptions, 58 are beyond listing
and have [separate dated issuer notices](cn-monthly-coverage-20261225.md#dated-exceptions-to-the-price-bands).
The remaining 337 belong to the first-session study. There are 95
overlaps with openings already withheld for timing. Neither adding
these numbers nor assuming unlimited trading is appropriate.

### The lower endpoint

If the reference is CNY 10.05, directly rounding 90% gives CNY 9.05.
Rounding 10% of the reference first and then subtracting gives CNY 9.04.
The supplied upper price is the same. This is the pattern in all 145
cases. The raw opening's relationship to the endpoint remains the same
in every one, including the 15 already outside. That fact does not
validate either convention for any other session.

| Monthly observations aged 365 days | Quotes | Half-fen cases | Multiple matches | Unexplained pair | Outside quoted band |
| --- | ---: | ---: | ---: | ---: | ---: |
| Prior month-end | 239,754 | 8 | 0 | 0 | 3 |
| First session | 239,915 | 3 | 0 | 0 | 0 |
| Sessions two through five | 959,876 | 18 | 3 | 3 | 6 |

The last column is a separate dimension. Of the seven multiple
matches, five belong to [600401.SH](https://static.cninfo.com.cn/finalpage/2019-07-04/1206425285.PDF)
and two to [000939.SZ](https://static.cninfo.com.cn/finalpage/2020-12-16/1208910312.PDF#page=2)
in their respective delisting trading periods. Those references can
be later than a reviewed day. An arithmetic tie is not a disagreement
between two observed prices. The sub-fen lower limit for 600610.SH
on August 17, 2020 and the unmatched pair for 000995.SZ on December
16, 2020 both coincide with withheld opens. The December 9 filing
was marked cancelled. Use the [December 15 update](https://static.cninfo.com.cn/finalpage/2020-12-15/1208902001.PDF#page=1)
and the [issuer notice review](cn-issue-results-20261227.md#trading-notices)
to distinguish the resumption dates from ordinary sessions.

### Why replacing the reference would be unsafe

The 349 cases outside the first three rows of the full-calendar table
span 171 dates and 305 securities. Preserve 14 listing dates and 12
without an immediate prior quote. In the other 323, 253 had an unchanged
factor and the same prior close. All 70 differing references coincided
with a changed adjustment factor. One differs by one fen and 69 differ
by more. Do not infer a specific action from the factor alone.

None of the 193 unexplained pairs became an exact ordinary 5% or 10%
pair against the prior raw close. All 193 opens were inside their
supplied bands. They include 121 unchanged references, the 70 changed
references, one first listing and one missing adjacent quote. A previous
price is insufficient grounds to replace the reference.

## Reproduction

On the evidence host use the existing deepstock Conda environment
with these modules in order. The registers are private, keyed by their
contents and separate from strategy inputs.

| Module with `--save` | Register SHA-256 |
| --- | --- |
| `scripts.report_cn_first_listings` | `2b146c94fe0df2ac719f20f54b0834abcea7876d5756e7edf1462eaff95beea1` |
| `scripts.report_cn_band_precision` | `354cba68adae319cec494de43319c41a97730631d0583775655ad55b6a4ac565` |
| `scripts.report_cn_band_references` | `ff75518e5b806cd9c1e66bf50f4473dd13af003c7ed6623e793e21ad65f1b2e5` |

The issue receipt set is
`857928846a9b9979db40f0c5b77fa3b44f4dab5033d2f1c4d443bbdae63a65ce`.
These checks have no network dependency. No price, status, holding,
input admission or historical strategy decision is modified.
