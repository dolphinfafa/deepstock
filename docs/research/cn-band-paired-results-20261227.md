# C1 limit discrepancies on the original dates

December 27, 2026 in China. **The daily previous close agrees
with the limit table on every one of 2,380,788 matched quotes.
A second distributor agrees on all 698 targeted records.** These
agreements do not resolve the limits. Of 193 unexplained pairs,
70 have different reference bases for the two endpoints, 121
are concentrated on six Shanghai Fridays, and two concern exceptional
trading sessions. Keep the original data admission blocked.

## What was compared

The [paired check](cn-band-paired-plan-20261227.md) obtained the
additional previous close from the existing [Tushare limit table](https://tushare.pro/document/2?doc_id=183).
The six initial dates contained 16,481 raw rows. In all, 1,045
development dates yielded 3,060,496 rows including out-of-scope
listings. Every original date, symbol and both endpoint fields
matched including multiplicities. No missing references or repeated
raw symbol in these responses. Use the historical code and keep
the [alias reconciliation](cn-monthly-identity-20261224.md).

The selected in-scope quotes cover all 251,801 quoted month-end
observations, all 1,426 first listings, all 395 outside openings
and all 349 exceptional band cases. These groups overlap. There
was no change to any original category. The remaining 1,629 dates
have the original [daily calculation](cn-band-results-20261226.md)
only. Two tables at the same vendor share a source risk.

The [external check](cn-band-verification-plan-20261227.md) kept all
349 and gave each a different same-session, same-exchange control.
Across 559 codes and 171 dates, 698 one-day responses from
[BaoStock](https://www.baostock.com/mainContent?file=stockKData.md)
matched the previous close exactly and both flags from the earlier
[status comparison](cn-status-results-20261227.md). This includes
000022.SZ on June 20, 2011. Its newer identifier cannot be used
on this date. All 349 controls had an ordinary pair and no mixed
pair. The two services may have common upstream data.

## Which endpoints can fit one reference

In integer fen, for an observed upper limit U and percentage p,
the original half-up reference interval is
`[(100U-50)/(100+p), (100U+50)/(100+p))`. For the lower limit replace
U with L and use 100 minus p. Intersect both intervals separately
for p equal to 5 and 10. Keep the right endpoint excluded. A
nonempty interval need not contain any integer, or contain a price
that rounds to the observed daily reference. The calculation makes
no change to a field.

| Among the 193 | Any integer | Fractional only | Neither | Total |
| --- | ---: | ---: | ---: | ---: |
| Changed factor, Shenzhen | 0 | 0 | 70 | 70 |
| Unchanged factor, Shanghai | 120 | 1 | 0 | 121 |
| No immediate prior quote or first listing | 0 | 0 | 2 | 2 |
| Total | 120 | 1 | 72 | 193 |

Only six allow a fractional value rounding to the observed
reference. With the actual reference, 70 match only the upper
endpoint, six only the lower and 117 neither under either ordinary
width. The entire supplied pair repeats from the preceding exchange
session in four cases. That cannot identify the intended price.

### Shenzhen distributions

See [all 70 distributions](cn-band-cash-20261227.csv) and
[the document check](cn-band-dividends-20261227.md). On each
date the upper endpoint matches 110% of the daily reference.
The lower endpoint matches 90% of the immediately preceding raw
close. Neither reverse calculation agrees. Both references are
seen directly. All 70 also match the previous raw close less gross
cash per share, rounded once to the fen. One printed ex year and
one printed payment year conflict with the record dates.

The [full denominator check](cn-band-denominators-20261227.md)
uses all 5,977,679 quotes. Of these, 5,947,431 have a comparable
prior close on the same code. The others include 1,595 first
archive days, 1,426 listings, two code changes and 27,225 without
a quote on the preceding session. Of 17,912 adjustment factor
changes, 17,909 have a lower daily reference and three have the
same value. No unchanged factor with an adjacent quote coincides
with a different reference. These are archive relationships.
An adjustment factor cannot identify a particular action.

| Group | Quoted | Comparable | Different references | Match using both | Distinct mixed match |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full development including warm-up | 5,977,679 | 5,947,431 | 17,909 | 139 | 70 |
| Shanghai | 2,905,176 | 2,891,719 | 8,750 | 31 | 0 |
| Shenzhen | 3,072,503 | 3,055,712 | 9,159 | 108 | 70 |
| Shenzhen on the 18 dates | 18,578 | 18,344 | 97 | 70 | 70 |
| Mature month-end | 239,754 | 238,904 | 845 | 4 | 0 |
| Mature first session | 239,915 | 238,963 | 453 | 2 | 0 |
| Mature sessions two to five | 959,876 | 957,406 | 2,459 | 10 | 0 |

"Mature" refers to age of 365 days on that actual date. The
last column requires that neither complete ordinary pair of the
same width matches. Without that condition, 69 rounding coincidences
would be included. All 139 use the same direction and 10 percent
width. The 70 distinct cases exactly reproduce the 70 above.
There is no distinct case at any of the three mature monthly slots.

### The Shanghai cluster

The 121 cases cover 106 issuers. The dates are November 14 (20),
November 21 (41), December 5 (3), December 12 (27), December 19 (9)
and December 26 (21), 2014. These six sessions have 5,410 quotes
in scope. The two other Fridays in those months have 1,787 quotes,
and the 35 other sessions have 31,493. Neither comparison group has
an unexplained pair. These dates were identified from discrepancies.
This pattern cannot establish a weekday effect or a vendor cause.

Of the 120 with an integer solution, 116 permit a one-fen shift,
69 down and 47 up. All four requiring a larger change concern
600182.SH. The only fractional-only case is 600069.SH on December 26.
The reported 5% convention is possible on ordinary-looking names.
The [Shanghai exchange's January 2014 notice](https://big5.sse.com.cn/site/cht/www.sse.com.cn/lawandrules/sselawsrules2025/stocks/reform/c/c_20250520_10779478.shtml)
covers unreformed S shares and the [issuer notice](https://static.cninfo.com.cn/finalpage/2014-05-01/63958943.PDF#page=1)
identifies S Giti. Five of the six 5% integer fits are 600182.SH.
The external ST flag is zero in those five and one for 600871.SH.
Never infer ST from the width.

The three mature monthly exceptions are all December 5, 2014,
session five. For 600182.SH a 5% fit needs a different reference
by more than one fen. For 600829.SH and 601818.SH a 10% fit needs
one fen higher and lower respectively. All three daily references
agree with the preceding raw close, the second publisher and the
paired field. None of those supports an inferred replacement.
There is no unexplained pair on a mature cutoff or first session.

### Remaining two

The supplied pair for 601975.SH on January 8, 2019 happens to
fit 144% and 56% of the same-day reference, distinct from the
144% and 64% calculation tested originally. This was observed
after the initial review. The [issuer reminder](https://static.cninfo.com.cn/finalpage/2019-01-08/1205714481.PDF#page=1)
states no first-day price limit for that relisting. The
[December 15 update for 000995.SZ](https://static.cninfo.com.cn/finalpage/2020-12-15/1208902001.PDF#page=1)
likewise identifies the unrestricted December 16 resumption.
Keep the cancelled version separate. Neither permits an inferred
execution, a synthetic limit or a link across separate listings.

## Reproduction

Use the Linux private archives and the deepstock Conda environment.
The default readers are offline. Keep receipts, evidence and the
strategy archive separate. The hashes are over the verification
packets, excluding subsequent narrative.

| Module | SHA-256 |
| --- | --- |
| `scripts.capture_cn_band_pairs` | `75c7d01d0ace82a7493338083b842cd695cbb8cc474fa00590159c8066a65161` |
| `scripts.report_cn_band_pairs --save` | `d933fa2fa37e402512285d2a0a9c80cce547a0e1872399d2b92c99ca3f91fe8d` |
| `scripts.capture_cn_preclose` | `6df3dfc551f8b450c4ff29e1557d82675c7992fbc115d9eb214695da8414efe4` |
| `scripts.report_cn_preclose --save` | `82eb3644a78cc76a19e4e115b7f6ee5aa7f9a688a10fab376372f28c52de49d6` |
| `scripts.report_cn_band_denominators --save` | `12c7976b10a2a58c015f2588dfc39f2bd3f330b82b72c17d772fff8e0b4f8f4d` |

The work inspects no sealed decisions or outcomes. Leave all opening
restrictions, strategy calculations, configuration and payments unchanged.
