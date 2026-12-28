# Monetary coverage on the original Shanghai dates

December 28, 2026 in China. [The offline projection](cn-monthly-gap-turnover-plan-20261228.md)
verified all 60 headers, 61 exact date ranges, all 116
earlier quantity comparisons and the pinned source units.
No additional market data or software was acquired.
Observed amount is in yuan. The public amount is displayed
in ten thousands of yuan with two decimal places.

| Sample | Days | Minute rows | Sub-fen amounts | Positive amount with zero shares | Positive shares with zero amount |
| --- | ---: | ---: | ---: | ---: | ---: |
| Incomplete | 61 | 14,640 | 0 | 4 | 0 |
| Prior controls | 55 | 13,255 | 0 | 0 | 0 |

The four contradictions are all on August 2, 2012. Local
labels are 13:11 for 600532, 13:45 for 600515, 14:20 for
600608 and 14:32 for 600634. They differ from the absent
morning labels. Preserve all four as additional defects.
Raw quantities and amounts stay with the originals.

Relative to the public display alone, all 61 incomplete
sums fall below both possible intervals. The full 55
controls lie inside the nearest interval. Of these, 31
also fall in the conservative truncation interval.
[The server check](cn-monthly-gap-amounts-results-20261228.md)
determines where each reading convention is supported.
Do not infer a universal convention from the controls.

## Replay

Use the existing isolated Parquet reader in Windows Conda
deepstock with [this script](../../scripts/cn_monthly_gap_turnover.py).
The earlier quantity report is required. No network access.

```bash
python -B -m scripts.cn_monthly_gap_turnover --save
```

SHA-256 `095eae620b4e2e7a5b5485c5eb2bcdef0324b71c767a6625def9d68d80dcf7f3`.
