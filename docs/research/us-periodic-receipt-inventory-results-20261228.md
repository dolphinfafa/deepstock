# Reuse across the retained periodic document collections

December 28, 2026 in China. **38 additional comparisons**
have both originals locally, including 37 annual pairs.
A further 21 require one document each. Start with these
existing files and the small one-sided set. The substantial
annual bias rules out generalizing this coverage to the
full [issuer inventory](us-periodic-issuer-inventory-results-20261228.md).

## Document accounting

The [offline review](us-periodic-receipt-inventory-plan-20261228.md)
mapped 687 filings and 683 unique earlier candidates to
1,370 distinct accession numbers, source URLs and request
keys. Ten scoped receipt stores and the earlier event
document paths were checked. All 461 exact local originals
passed their original provider, hash, body, version,
timestamp and receipt checks. No competing receipt was
observed in this inventory. All observations were later
than 2024. This review makes no real-time assertion.

| Population | Filings | Current held | Earlier held | Both | Current only | Earlier only | Neither | No candidate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 687 | 228 | 233 | 219 | 7 | 14 | 443 | 4 |
| Linked to earlier sample | 183 | 183 | 181 | 181 | 0 | 0 | 0 | 2 |
| Additional | 504 | 45 | 52 | 38 | 7 | 14 | 443 | 2 |
| Additional annual | 122 | 41 | 51 | 37 | 4 | 14 | 67 | 0 |
| Additional quarterly | 382 | 4 | 1 | 1 | 3 | 0 | 376 | 2 |

The first two availability counts include any held
current originals without a comparator. The last five
classifications partition the filings. Of 97 extra
documents, 91 came from annual risk references,
four from the prior outlook investigation and two
from spacing work. Of 909 missing files, 907 belong
to paired metadata and two lack an earlier candidate.
These are inventory counts, not an acquisition order.

## Replay

Run [the verifier](../../scripts/report_sec_periodic_receipt_inventory.py)
in Windows Conda deepstock after the issuer inventory.
No network access, score calculation or sealed outcome.

```bash
python -B -m scripts.report_sec_periodic_receipt_inventory --save
```

SHA-256 `9c7e61de32ea5901a84f703edbff88db7c6fea1b677d4f83cd8b52e522bc5d99`.
