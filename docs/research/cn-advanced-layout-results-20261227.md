# C1 dated earnings after the layout and sentence checks

December 27, 2026. **1,080 of 2,487 advancing issuer months now
have all required new-side amounts on their exact disclosure
dates, without a competing version or other recorded warning.**
This covers 284 issuers, 483 states and all 108 cutoffs. The first
reading had 799 and the [issuer check](cn-advanced-identity-results-20261227.md)
alone had 883. Of these 1,080 months, 445 have a repeated page
for every role. No historical financial input was changed.

## Source checks

Use the [fixed tables and digests](cn-advanced-layout-inventory-20261227.md).
Independent readers must agree on the page, table type, position
in the sequence of fiscal periods and signed amount. The check
uses explicit current versus preceding year headings, cumulative
versus separate quarter columns and consolidated versus parent-only
columns. A trailing change rate is never a monetary field. Withhold
ambiguous units, signs, cross-page conflicts and competing values.

| Original report evidence | Count |
| --- | ---: |
| All full reports | 2,207 |
| Shared under original rules | 1,889 |
| Additional first quarter | 87 |
| Additional half-year | 9 |
| Additional third quarter | 53 |
| Additional year-end | 55 |
| At least one common amount | 2,093 |
| Two or more supporting pages | 1,276 |
| Without a shared column | 114 |

Among the 204 new readings, 137 use the explicit cumulative
current and prior-year table. Some labels occupy two lines
above a numeric line. Require both values and the change-rate
column in the indicated order. For third quarters with a
separate 7-9 month field, bind only the 1-9 month field. For
four-column income statements, require the printed arrangement
of consolidated and separate accounts. The earlier mixed
sentence was a reader error. Replacing that extraction with a
properly headed table explains one more matched role use. The
original error remains reproducible and the original raw source
has its original digest.

## Annual discrepancies

All 372 prior comparisons of a reported full year with four
standalone quarters reproduced independently. Of the 23 unequal
ones, seven differed by at most two fen, seven by over two fen
through one yuan, four by more than one yuan through one percent
of the absolute annual amount and five by more than one percent.
There were no zero annuals or zero sums. The amounts alone do
not establish a rounding or restatement explanation. Preserve
all 23 warnings. No new warning arose on adding the columns.

The 23 reports affect 84 issuer months from 21 issuers, including
29 of the opposite historical cases. One FY2016 report contributes
13 of those 29. Reopen the [separate grids](../../scripts/report_cn_advanced_quarter_grid.py)
of PDF pages 5, 6 and 62 on the original host. Compare positions
from independent glyph boxes and text transformations. The two
annual columns in the summary and the consolidated statement
agree to the fen. The four standalone quarters on page 6 sum
to the opposite sign. The note on differences from previous
periodic data is marked inapplicable. It does not reconcile
the table. Do not replace the reported year, estimate a fourth
quarter or remove the warning.

## Assumptions by column

The first identity rule allows earlier direct full reports.
Independent requires the new earlier-cover rules for every
name-only subject. Union keeps support from either source,
including previous links to marked subjects. All three columns
use the corrected table check. Keep the [prior comparison](cn-advanced-identity-results-20261227.md)
unchanged. Repeated pages are within a document. They are
additional readings of the same source.

| Test | First identity | Independent | Union |
| --- | ---: | ---: | ---: |
| Exact terms out of 2,069 | 1,695 | 1,708 | 1,819 |
| Exact uses out of 6,696 | 5,450 | 5,464 | 5,846 |
| Exact new-side sums out of 2,487 | 1,575 | 1,519 | 1,819 |
| On first versions | 1,560 | 1,505 | 1,803 |
| On last versions | 1,562 | 1,504 | 1,806 |
| Exact with every role repeated | 647 | 665 | 782 |
| Exact and unmarked without warnings | 986 | 1,080 | 1,080 |
| Clear with every role repeated | 391 | 445 | 445 |
| Exact among 357 opposite signs | 216 | 188 | 224 |
| Clear among opposite signs | 127 | 127 | 127 |
| Exact among 351 additions | 245 | 248 | 265 |
| Clear among additions | 165 | 179 | 179 |
| Among 37 missing annuals | 0 | 0 | 0 |

The independent check adds 246 complete months including 197
clear months over the corresponding prior evidence, with no
lost months. Its 5,464 role matches include 549 cancelled,
20 revised and eight qualified titles. The narrower count
excludes these. The 361 unmatched distinct terms include 216
unresolved issuer links, 109 with no shared column, 21 with
quarter warnings, eight missing and seven tied. The same
number of union terms and months is coincidental.

This concerns the advancing side only. The
[original-side review](cn-advanced-earlier-side-plan-20261227.md)
checks the same dated cases separately. No sign interpretation,
asset selection, price check, performance measure, portfolio
input or release follows from this comparison.

## Offline reproduction

Use the original host's deepstock Conda environment and the
[pinned native libraries](cn-advanced-columns-results-20261227.md).
Run `python -B -m scripts.report_cn_advanced_readings SCOPE --cache LOCAL_CACHE --save`,
then `python -B -m scripts.report_cn_advanced_layouts SCOPE --cache LOCAL_CACHE --save`.
Run `python -B -m scripts.report_cn_advanced_quarter_grid --save` on
the quantitative computer. The server uses the redacted readings
and their original ledgers. Run
`python -B -m scripts.report_cn_advanced_physical --save` for
`74b559331bc045455cd735e6413273bc8e0d36beadc6601d089190aa2e0d7eaf`.
Append `--symbol 000070.SZ --cutoff 20200430` to review the original
decision, all method variants, pages and earlier identities in
the private archive.
