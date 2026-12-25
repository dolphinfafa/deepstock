# Are available development statements the same version?

The [existing register](cn-statement-evidence-20261225.md) matches at
least one precisely readable component for 1,192 of 247,445 issuer-months
with available earnings after 365 days of listing. In 283 of these
months the provider has another amount on a later disclosure date.
A later correction can explain a difference. A full statement alone
cannot always identify the version in force. Never overwrite the earlier
statement or treat the later amount as available before its own date.

**Keep C1 blocked.** These reports were located for other, incomplete
observations. They cover only a small, selected subset of the available
sample and never cover all required components for an issuer-month.
The difference count gives no population error rate or investment result.

## Original population

The [measurement plan](cn-available-plan-20261225.md) precedes this
comparison. The [offline reader](../../scripts/report_cn_available_evidence.py)
reconstructed the component dates for 108 development month-ends from
3,086 pinned histories. The original publication must precede the cutoff.
Same-day versions enter together. The check uses the latest visible
fiscal period and each component's own date. A later update to an old
component need not change the current period. The original availability,
conflicts, period, disclosure clock and arithmetic were checked separately.

All categories match the [initial audit](cn-monthly-input-review-20261224.md),
including 266,050 listed issuer-months, 259,238 available before the age
check, 253,720 after the age check and 247,445 both old enough and
available. Only the last group is compared with the registers.

| Component uses | Unreviewed period | Precision unresolved | Same to the fen | Different |
| --- | ---: | ---: | ---: | ---: |
| Current period | 247,445 | 0 | 0 | 0 |
| Prior annual | 232,333 | 17 | 908 | 269 |
| Prior matching interim | 233,510 | 0 | 3 | 14 |
| Total | 713,288 | 17 | 911 | 283 |

- 1,211 uses in 1,209 issuer-months had a registered issuer and period.
  Every such key had a strictly earlier document and a unique latest
  date with one copy. Seventeen lacked reliable precision.
- 911 equal amounts accounted for 909 issuer-months. The public date
  was earlier for 78 uses, identical for 760 and later for 73.
- The 283 differences represent 70 distinct issuer-periods across 66
  issuers. All corresponding public copies predated the provider version.
  Both dates were before the cutoff. Thirteen different readings and
  14 equal readings have a current cancellation or prior-version label.
  The labels have no independently verified historical timestamp.
- An independent, in-memory SQL reconstruction grouped issuer, period
  and actual date, rejected conflicting ties, and used separate as-of joins
  on the filings and histories. It reproduced the two age-qualified
  population counts, the 1,211 uses and the 283, 66 and 70 counts above.

## Follow-up after the comparison

Reused the [correction review](cn-statement-evidence-20261225.md#additional-arithmetic-and-date-checks).
This follow-up was prompted by the differences. Require the same issuer,
period, later disclosure date, earlier amount and later amount. Each
difference belongs to its strongest matching evidence level below.

| Original 414-document check | Issuer-periods | Issuer-months |
| --- | ---: | ---: |
| Reviewed column positions | 9 | 39 |
| Additional exact equations with unconfirmed column meaning | 30 | 118 |
| Additional same-line pairs without the equation | 7 | 38 |
| No matching line | 24 | 88 |
| Total | 70 | 283 |

For the final 24 keys, used the retained [CNINFO](https://www.cninfo.com.cn/new/index)
directory for the issuer and provider disclosure date. Reviewed a
68-document subset of reports, corrections, audit materials and board
decisions for 22 keys. There were 26 cached PDFs and 42 additional public
downloads. Of the 68 files, 24 also belonged to the 414-document check.
No new date was inferred. Keep the first comparison unchanged.

| Additional evidence for the 24 keys | Issuer-periods | Issuer-months |
| --- | ---: | ---: |
| Adjustment columns with exact signed arithmetic | 3 | 9 |
| Previous period with separate before and after columns | 2 | 2 |
| Later amount on the parent profit row only | 10 | 33 |
| Scanned adjustment table requiring separate review | 2 | 13 |
| No matching full-precision tokens in the selected text | 5 | 23 |
| No document in that issuer-date search | 2 | 8 |
| Total | 24 | 88 |

The first three rows use the recorded table headings and signed amounts.
In two adjustment tables the adjustment sits between the old and new
amounts. In one it follows both. The two comparative reports place the
before and after columns after the current period. One has a current
cancellation label. The ten later-amount matches check a parent profit
line in the consolidated statement. Even when both numbers appear in
a document set, a number elsewhere cannot establish their relationship.

Seven PDFs had little searchable text. Among still unmatched records,
three relevant scans comprised 33 pages. Two rows had legible headings
and three matching OCR readings per row with signed amounts that
reconcile to the fen. Other render settings misread punctuation or
signs. The two rows remain leads. The stored column digests verify the
retained readings without treating OCR agreement as independent evidence.

## Offline reproduction

Run in the development archive checkout on the server.

```sh
conda run -n deepstock python -B -m scripts.report_cn_available_evidence --evidence artifacts/research/cn-issuer-evidence-20261225
```

The report verifies the issuer versions, 949 full statements, retained
correction inventory, PDF and layout digests and reviewed column indices.
It checks the private sorted document manifest with SHA-256
`46258bdaa33a0e0ac5381da0e2b13ed70823802fe2a5673cf1a67fcc56e422f5`.
Provider extracts, the case mapping and private page evidence
stay on their owning host. Only aggregates and integrity digests are
reported. No sealed decisions, prices, rankings, returns, orders,
admission rules or policy settings enter this comparison.
