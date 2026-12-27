# C1 changes in fiscal period, both histories

December 27, 2026. **760 of 2,487 development issuer-months pass
both exact-date checks without a release or version warning.** They
represent 195 issuers, 301 distinct accounting states and 106
cutoffs. Only 114 of the 760 have no common document path across
the two sets of statements and their identity checks. The earlier
and later results are mechanically related. They cannot be treated
as two independent confirmations.

## Which records changed

Follow the [fixed comparison](cn-preceding-comparison-plan-20261227.md)
and keep the [later side](cn-advanced-layout-results-20261227.md)
unchanged. The original history uses type 1 only. The second uses
both retained types 1 and 5 while withholding type 4. A reported
change of sign is a difference between two trailing calculations
for the same cutoff. An addition or gap has no pair of signs.

| Effect of the more recent period | Months | Both exact | Earlier clear | Later clear | Both clear | Same original among both clear | Multiple pages on both |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Same sign | 1,742 | 937 | 1,049 | 774 | 645 | 517 | 163 |
| Opposing signs | 357 | 166 | 190 | 127 | 115 | 99 | 23 |
| Additional complete calculation | 351 | 0 | 0 | 179 | 0 | 0 | 0 |
| New gap | 37 | 0 | 15 | 0 | 0 | 0 | 0 |
| Total | 2,487 | 1,103 | 1,254 | 1,080 | 760 | 616 | 186 |

An exact observation requires one matching original on each
specified date, the correct identity, consistent layout, value and
column, and agreement between readers. Clear also requires a sole
unmarked version without a known comparative or notice warning.
The final column requires clear evidence and at least two pages for
every term in each calculation. Of the 115 clear sign changes,
there are 29 issuers, 44 states and 65 cutoffs. Do not use these
numbers as coverage of all filings or as an eligibility screen.

Of the 760, 616 share a report in the two calculations, 55 share
an earlier identity source, and 162 have a report used for identity
on the other side. These counts overlap. There are 459 with only
direct document identities. Across the full 2,487, 1,648 have one
identical dated value, 85 have a fiscal period in common but a
missing amount, and 754 have no period in common. Of the 1,648,
1,645 share an exact-date path and 160 use the shared value with
the opposite arithmetic weight. A change in the term being
subtracted can affect the sign even with no revision to its amount.

## What was checked

The [earlier directory](cn-advanced-earlier-side-plan-20261227.md)
covers 346,583 issuer days. Reuse of 690 pages left 373 gaps over
66,328 days. Another 373 public pages brought the directory to
7,554 entries. The [frozen selection](cn-preceding-documents-plan-20261227.md)
has 1,706 full originals. Keep 448 previously checked originals
unchanged. Verify the remaining 1,258, covering 84,493 pages,
including 310 held on the server, 12 retained on the quantitative
host and 936 added there. The 936 occupy 1,556,466,500 bytes.

Both native readers finished all 1,258. They had 1,067 reports
with a common current column. Physical layout added 95, out of
which no competing value could be waived. In total 671 reports
had evidence on at least two pages. Preserve 96 without a shared
column, two with competing readings and six quarterly checks with
warnings. No original public amount was imputed. The earlier terms
include 351 missing components (328 annual and 23 interim) and
nine references to three FY2009 annuals outside the fiscal scope.
Among 5,291 in-scope uses, 4,501 have an exact document match.
The remaining 790 comprise 335 with no shared column, 246 without
confirmed identity, 52 quarterly warnings, 129 missing dates, 14
ties and 14 competing values. The [same-day check](cn-preceding-unmatched-results-20261227.md)
preserves the unmatched cases.

Use the [earlier-identity plan](cn-preceding-identity-plan-20261227.md)
and [bound cover selection](cn-preceding-covers-plan-20261227.md).
Of 449 name-only subjects with two readings, 26 are marked and
423 eligible for historical identity checks. Search strictly
earlier annual and half-year releases within 550 days, with no
chain of inferred names. Verified 1,148 of 1,499 chosen paths.
The missing 351 full reports stay explicit. Of 531 additional
public summaries, 520 have a verified printed code. A transport
interruption left 249 original documents. Resume checked all 249
receipts before filling the rest. Final size 184,418,738 bytes.

The identity rule supports 396 subjects from 205 issuers using
976 distinct earlier covers. Of these subjects, 185 use summaries
alone, two use full statements alone and 209 use both. The 27
eligible but unsupported cases remain open. Report identity can
never supply a financial amount.

| Rule for the 1,258 new-to-this-check reports | Earlier exact | Earlier clear | Both exact | Both clear | Both clear and opposite |
| --- | ---: | ---: | ---: | ---: | ---: |
| Printed code only | 1,216 | 926 | 838 | 601 | 109 |
| Plus earlier full reports in the two sets | 1,307 | 992 | 904 | 623 | 109 |
| Separate historical cover search | 1,617 | 1,254 | 1,103 | 760 | 115 |

The third row gains 159 two-sided observations over the first and
137 over the second without losing an earlier clear observation.
Using the first available reports at each cutoff would yield 1,091
two-sided exact matches. Using the last would yield 1,097. Keep
the 1,103 exact-date matches and both alternatives distinct.

## Offline replay

Use the deepstock Conda environment. Read the original host
inventories and pinned PDF reader versions first. Keep document
bytes, text and account inputs on the collecting hosts. Only the
verified redacted registers are joined on the server. No command
below requests a new public file.

```bash
python -B -m scripts.cn_preceding_directory
python -B -m scripts.cn_preceding_reports --save
python -B -m scripts.report_cn_preceding_dates --save
python -B -m scripts.report_cn_preceding_alternatives --save
python -B -m scripts.report_cn_preceding_evidence --save
python -B -m scripts.cn_preceding_identity --save
python -B -m scripts.report_cn_preceding_names --save
python -B -m scripts.report_cn_preceding_comparison --save
python -B -m scripts.report_cn_preceding_comparison --symbol 001896.SZ --cutoff 20180531
```

| Private register | SHA-256 |
| --- | --- |
| Paired controls | `d3a3bee040df14e9da98b9c7251802b1ea42ef163330a90c6a0d1366dcbc1dcd` |
| Historical identities | `1a931ab0cf7fd2e5e36ab241d6de4e78193ed8e87e6315a92e646a4b29c9c729` |
| Both sides | `f2d28ca4b9a0a54f9732a77bd4be507120b59b6c20517c6300944fcd5a5fddba` |

The evidence preserves the original failed admission, the
predeclared strategy rules, all original dates and amounts, and the
sealed sample. No exclusions, holding periods or outcomes examined.
