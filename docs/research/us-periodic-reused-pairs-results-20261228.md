# Which additional SEC originals support a year-over-year check

December 28, 2026 in China. Of 38 additional complete
comparisons, 33 have a matched reporting period and a
single registrant on both sides. **14 of those 33**
also meet both existing section checks in both years.
All 14 are annual. The work is limited to source quality.

## What the archive contains

The [offline review](us-periodic-reused-pairs-plan-20261228.md)
verified 97 additional originals from the [earlier inventory](us-periodic-receipt-inventory-results-20261228.md).
All 97 have common fiscal facts within each document.
Six have multiple registrants. The 38 complete pairs
cover 38 issuers across five first filing months.

| Check on complete comparisons | Annual | Quarterly | All |
| --- | ---: | ---: | ---: |
| Available | 37 | 1 | 38 |
| Fiscal match | 35 | 1 | 36 |
| Match and single registrant | 32 | 1 | 33 |
| Above and linked MD&A on both sides | 18 | 0 | 18 |
| Above identity and linked risk on both sides | 18 | 0 | 18 |
| Both sections plus identity and fiscal match | 14 | 0 | 14 |

Length alone qualifies both sections on 34 comparisons
before the identity and navigation checks. Keep two
fiscal conflicts, multi-registrant filings and missing
section links separate. Avoid generalizing the section
coverage from this annual-heavy, receipt-selected group.

The other 21 held originals are all single-registrant
with common fiscal facts. Fourteen need a current annual,
four an earlier annual and three an earlier quarterly.
This makes a bounded next check possible. The two
additional records without a candidate remain separate.
No request was issued for this review. There is no
historical delivery claim, model, score or outcome test.

## Replay

Run [the verifier](../../scripts/report_sec_periodic_reused_pairs.py)
in Windows Conda deepstock with the same ten original
receipt stores and the two previous inventories.

```bash
python -B -m scripts.report_sec_periodic_reused_pairs --save
```

SHA-256 `14e333bd5e67cea04c9c0cfc0b8da2aa13fdc6431efe799336a9f8bf4340731e`.
