# Why 20 of the 21 longer quarterly passages now have both boundary links

December 28, 2026 in China. **All 21 printed sections end
before Item 2.** None crosses an intervening item. The
[original reading](us-periodic-other-coverage-results-20261228.md)
of the text and length is unchanged. In 20 cases the
directory directs the reader to an exact return link
immediately preceding the printed heading. The remaining
document supplies two links labeled only with page 53.
The [review](us-periodic-quarterly-boundaries-plan-20261228.md)
retains the original verdicts alongside both comparisons.

## Verify a linked header without a search into the text

The [offline check](../../scripts/report_sec_periodic_quarterly_boundaries.py)
requires a unique forward destination, a printed link back
to the earlier directory, qualified risk and next-item
captions, and exact alignment with the actual printed
ending. Only the exact header "Table of Contents" at the
original destination is skipped. Its backward destination
can be a company title or the start of the contents.
Preserve the full visible projection, any trailing page
furniture, all text digests, the original captions and
the original length classification.

1. With one linked header, 17 longer documents agree.
   Two start links also point to the same kind of header.
2. Where two touching links concatenate exactly to that
   header and share the same target, another three agree.
   Two are CIK 1043604 and one is 38777. Preserve a
   separate proof of the single-link calculation.
3. Leave the 264-word September 2024 filing of CIK 49071
   unconfirmed. A page number alone cannot stand for a
   verified caption. Do not remove intervening material,
   repeated pages or an unlinked number. Any change to
   a previously verified boundary stops the check.

| Quarterly sample | Originals | Both before | Single header | Including split header |
| --- | ---: | ---: | ---: | ---: |
| Additional long | 21 | 0 | 17 | 20 |
| Additional controls | 67 | 63 | 63 | 64 |
| Earlier long | 35 | 26 | 31 | 31 |
| Earlier other | 236 | 160 | 179 | 180 |

Of the 21 additional longer filings, 12 had pointed to a
later qualified heading, six to Item 3, four to Item 5
and two to Item 6. Those targets were 1,081 to 1,488
nonspace characters after the actual stop. Six had only
a start, two had imprecise targets and one lacked a
caption. The 20 recoveries come from four issuers,
six each from 712515, 1043604 and 872589 and two from
38777. Repeated templates limit independent evidence.

The 67 controls gain one short reference. The other
three retain disagreement at a page number before the
header, including two that now have a later link.
Across the 271 earlier quarterlies, retain all 186 prior
confirmations and recover 25. Four long unresolved
originals all have CIK 1535527. Two other older filings
show intervening item markers that fail the section
caption test. Preserve those markers in the record.
The samples are retrospective checks on retained original
filings. None establishes predictive value or a trading
event. No similarity, trial, market outcome or sealed
observation was read.

On Windows in Conda deepstock after the [fiscal
replay](us-periodic-other-coverage-results-20261228.md)
run `python -B -m scripts.report_sec_periodic_quarterly_boundaries --save`.
The [offline command](../../scripts/report_sec_periodic_quarterly_boundaries.py)
verifies both sets of originals and writes the two
private records before the aggregate manifest.

- Earlier quarterlies, SHA-256 `6dae637df2aded84fb84f1d22ff16b3baac357656de8af2b076c7f22f0167a70`.
- Additional quarterlies, SHA-256 `a9e5556d04dab50902e25321bfce5ad3b1bf5949402c20f10145dff76a5b2c24`.
- Manifest, SHA-256 `79cdc166ceb2d8da1f3dba9eb8499c12ff8f9d13b16c35b9a084f4ec8972fcef`.
