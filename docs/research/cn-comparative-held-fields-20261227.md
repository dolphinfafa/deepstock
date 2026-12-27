# Signed C1 positions before matching provider amounts

December 27, 2026. The [signed field protocol](cn-comparative-fields-plan-20261227.md)
has been run on the three complete collections. The [1,109 documents](cn-comparative-positions-results-20261227.md)
include 524 on the server, 583 in the quantitative archive and
the two separately authorized large files. All 104,961 pages
are present. These are filing counts. The 17,432 company-month
observations cannot be evaluated from this subset.

| Evidence retained | Current | Current and comparison together | Also an explicit before amount |
| --- | ---: | ---: | ---: |
| Native text | 661 | 445 | 85 |
| With additional positioned layouts | 713 | 480 | 85 |
| Also check statement title | 709 | 477 | 85 |
| Also check signed positions | 708 | 476 | 85 |

All rows require an unmarked title, a complete record, a direct
issuer or an earlier direct report under the same historical code
and exact legal name, and no competing amount or quarter warning.
A single common location must contain both current and prior
columns. An explicit before amount requires all three on one row.
A later document cannot supply the earlier identity. Additional
orders and positions can create vetoes that also apply to native
evidence. A filing with only a valid summary does not acquire an
independent statement check.

Of the 1,109 records, 809 have direct identity and 134 have
earlier anchors. Another 120 lack earlier anchors. Fourteen have
uncertain names, fourteen have uncertain periods and 18 have a
conflict. Before identity and title restrictions, two reports
have competing positions, 109 have no common current amount and
13 have a quarterly warning. Of the 362 annual reports, 141
common sums agree, 198 lack quarterly positions and 11 lack a
comparable total. The remaining 12 sums include one opposite sign.
Keep quarter warnings even when the underlying text has only
one usable signed position. The original [case controls](cn-comparative-grid-results-20261227.md)
remain in force.

## Independent segment check

The first 16 of 44 segments for the additional archive cover
4,096 files and 297,490 pages. Their ordered proof, recalculated on
both the quantitative computer and MacBook, is
`e8cd5943a50a5240caf7ad84e979794ae2159851b7bba0ecabe5c2f1708d859c`.
The original transcript includes a lone surrogate in a pypdf
reading of page 11 of 61135174 and page 20 of 63929687. Preserve
the escaped code points, flag those reports as incomplete and
do not drop either page. This is an intermediate prefix. The
[segment check](../../scripts/report_cn_comparative_segments.py)
requires complete ledger, document, transcript, supplement and
error equality with the final full replay.

Use `python -m scripts.cn_comparative_fields --save` on the development
server in the deepstock Conda environment. The private register in
`fields-held` has SHA-256
`25cb956d8689d431c7aaa2894a89acc15a54389b5b4556eaaab739b78c7bd546`.
The collection is deliberately kept separate from the full evidence
register. It uses neither licensed amounts nor future investment
outcomes. No production input or admission decision changes.
