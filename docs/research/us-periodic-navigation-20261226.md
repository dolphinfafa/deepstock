# SEC filing navigation and section boundaries

December 26, 2026. The [navigation check](us-periodic-navigation-plan-20261226.md)
uses the [retained originals and frozen text](us-text-evidence-20261226.md).
All 364 primary documents matched their version and section fingerprints.
The independent DOM walk reproduced the visible non-whitespace characters
of each document. 343 had a local text link. No duplicated visible target ID
was found. No external reference was followed.

## What the links support

A forward reference must carry a recognizable caption and point to a
unique visible anchor. Check the form and part against the printed
heading. The next link needs a form-specific endpoint. A quarterly
Part I reference to market risk has a different meaning from a Part II
reference to debt defaults, even when the item number is the same.
Compare both printed boundaries against the frozen section slice.
See [Form 10-K](https://www.sec.gov/files/form10-k.pdf) and
[Form 10-Q](https://www.sec.gov/files/form10-q.pdf).

| Document condition | Annual MD&A | Quarterly MD&A | Annual risks | Quarterly risks |
| --- | ---: | ---: | ---: | ---: |
| Total | 101 | 263 | 101 | 263 |
| No original bounded text | 4 | 13 | 6 | 20 |
| No matching link caption | 12 | 38 | 8 | 27 |
| Destination lacks the exact heading | 28 | 108 | 25 | 7 |
| Competing starts | 0 | 2 | 0 | 2 |
| Start mismatch | 0 | 2 | 0 | 0 |
| Start only | 0 | 1 | 0 | 7 |
| Different end | 0 | 7 | 1 | 18 |
| Both boundaries agree | 57 | 92 | 61 | 182 |

There were 28 discrepancies in 27 documents. In every one of the 26
end discrepancies the first qualifying next link pointed to a later
item number than the earlier section reader found. For quarterly
discussion, all seven pointed to Item 4 while the reader stopped at
Item 3. For quarterly risk, 14 skipped Item 2 and four skipped Item 5.
One annual risk end differed between Items 1B and 1C. Two quarterly
discussion links disagreed at the start. The printed end may be valid
when an item is unlinked. No original section was changed.

## Pair-level limits

Both current and earlier documents must pass for a section to be
confirmed. Keep every one of the original 200 event records. 17 lack
a current match, two lack a comparable original a year earlier, and
181 have a pair. The final column below overlaps the annual and
quarterly columns. It retains the possible original 8-K timing screen
and does not certify a historical receipt.

| Both years | Annual | Quarterly | All | Original timing screen |
| --- | ---: | ---: | ---: | ---: |
| Pairs | 50 | 131 | 181 | 40 |
| MD&A links support both boundaries | 27 | 42 | 69 | 16 |
| MD&A also meets the earlier text screen | 25 | 42 | 67 | 16 |
| Same, with sole registrants | 25 | 38 | 63 | 15 |
| Risk links support both boundaries | 29 | 82 | 111 | 27 |
| Risk also meets the earlier text screen | 28 | 7 | 35 | 11 |
| Same, with sole registrants | 28 | 6 | 34 | 10 |
| Both sections, both years, text and link checks | 20 | 3 | 23 | 8 |
| Same, with sole registrants | 20 | 3 | 23 | 8 |

Of the 50 sole-registrant pairs previously long in both fields,
23 received both kinds of structural support. This measures available
corroboration. It neither estimates extraction precision nor rules
out useful text among unconfirmed cases. Link design can vary with
issuer and form. Selecting only linked reports could introduce
additional sample bias. Preserve the periodic report's own disclosure
clock and the unchanged original 8-K study. No new membership, H6
signal, outcome, similarity, performance, cost or holdout computation.

## Offline replay

After the [section reader](../../scripts/report_sec_periodic_sections.py)
has retained its section index, use
`python -B -m scripts.report_sec_navigation --save-index` in the
quantitative host's deepstock Conda environment. The
[navigation reader](../../scripts/report_sec_navigation.py) checks
all receipts and printed offsets. It retains only per-document
coordinates and checks on that host. Its private digest is
`7047ff6e5d700bb798a757d030c2dd8df1efce25bb752c58e30cf350fc0b4570`.
