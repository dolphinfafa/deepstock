# What the remaining five scanned reports actually support

December 28, 2026 in China. Of 13 earlier numeric positions,
three are other rows in the same report. The two scanned
002506 reports have additional support on both the summary
and consolidated statement. That accounts for **15 of 27**
dated uses, including **zero of nine** originally normal
quoted uses. A search seeded by expected digits cannot
supply a blind reading. Keep all 27 separate, with **737 of
810** [agreements](cn-primary-evidence-results-20261228.md)
unchanged under the prior evidence rules.

## Evidence on the original server

Reopen the [44 label pages](cn-primary-scan-plan-20261228.md)
and both earlier profiles. Check the [13 row coordinates](cn-primary-row-plan-20261228.md),
[two pairs of column headings](cn-scan-headings-plan-20261228.md)
per report and the [one incorrect heading boundary](cn-scan-boundaries-plan-20261228.md).
Use unmodified 275 and 400 dpi grayscale. The 275 dpi source
raster agrees with the original coordinate receipt. Keep the
whole cell including space for the sign. Read only complete
signed, grouped values with two decimal places. Preserve the
spacing diagnostic separately. No choice of a preferred sign
or replacement of a failed digit.

| PDF and period | Uses | Normal quoted | Locations checked | Result |
| --- | ---: | ---: | --- | --- |
| 63013640, 002506 H1 2013 | 3 | 0 | 7 and 72 | Both cells repeated with sign, both captions located |
| 63200114, 002506 Q3 2013 | 12 | 0 | 3 and 31 | Same, using the cumulative column |
| 63944877, 600242 Q1 2014 | 3 | 0 | 4 and 12 | Bad summary digits and an extra stroke before a statement amount at 275 dpi |
| 1200935270, 600490 Q1 2015 | 4 | 4 | 3 and 18 | Both cells have internal spaces, earlier summary overlap persists |
| 1205545626, 002228 Q3 2018 | 5 | 5 | 3 and 25 | Both signed amounts repeated, incomplete owner caption in the statement |

The two other placements on page 7 of 63013640 are accounting
basis comparisons. The second position on page 12 of 63944877
is comprehensive income. All three repeat the target without
being another direct owner-profit cell. Of all 13 positions
including controls, nine give complete contiguous cells at both
scales. Two more have a consistent space after every separator.
The final two fail one scale. Ten of the 26 wider context
readings return blank and are retained.

For the two linked documents require the complete ownership
phrase on both target rows in at least one crop per row, an
unflagged original position, consolidated title, period and
currency evidence, and readable original pairs of current
and adjacent headings. Both signed cells must agree with the
earlier position at **both** scales. These are diagnostics.
A current heading can be legible at a different resolution
from the ownership label. Page 17 of 1200935270 initially
included a note above the first table rule. The next complete
band gives both current and prior headings at both resolutions.
This correction does not resolve its overlapping or spaced digits.

## Offline reproduction

In Conda deepstock on the original server, use the saved
[local cell archive](../../scripts/cn_scan_rows.py) and
[column checks](../../scripts/report_cn_scan_columns.py).
No network data, OCR text or pixels are transferred.

```bash
python -B -m scripts.report_cn_scan_columns --save
```

| Result | SHA-256 |
| --- | --- |
| Initial rows | `83cc9a595539f1b96f051209a6ddc09c8e7aa9da01742b83a4ca0965dca9dc34` |
| First headings | `6f0bed05d54257e1581949131188d0f98c42ca20b3287ca3e53991d8f1063331` |
| Repeated heading | `38397eb0bd5b02d8dc4189235b12760b80987217d78ada4b463a7d8419332a56` |
| Reconciled evidence | `bd4968278d57b3fd8396c0858bdb15579ae8b26a10890b3436f06290349f6f24` |
