# C1 statement dates and versions, December 25, 2026

**Keep the mainland monthly candidate blocked.** Public reports can
explain many missing inputs. A later published amount would change the
information set in at least 177 issuer-months across 44 issuers in this
diagnostic. No amount, date, eligibility flag, position or return changed.
The sealed window was excluded.

## Scope and evidence

Extend the [initial review](cn-filing-review-20261225.md) to every distinct
missing prior annual and prior matching interim period in that exercise.
The unit is an issuer and a development month-end, subject to the recorded
listing dates and the 365-day check. Start from the most recent filing
strictly before the cutoff, using the existing clock and excluding
conflicting or already complete records. The three previously rejected
nonstandard histories remain rejected. The 6,204 observations contain
6,069 annual gaps and 159 interim gaps, with 24 overlaps. This is a
selected history of problems, with no population error-rate interpretation.

The [first-copy register](cn-statement-pages-20261225.csv) has 695 annual
reports for 417 issuers and 44 interim reports. The development archive
needed 46 interim periods. The two missing reports predate listing
(002669.SZ, March 2012 and 601558.SH, September 2010). Their 19 observations
remain unresolved. The register uses the code printed at publication,
including historical codes, and verifies the prior 12 annual checks.

The [additional copies](cn-statement-revisions-20261225.csv) cover 210
other reports for 185 of those issuer-periods. They include 208 annual
and two interim copies from the same searches. The annual search used
the year immediately following the reporting year. This bounded search
can miss later corrections and reissued comparative columns. The directory
contained 2,071 annual entries before title, year and full-statement
filtering. Its retained SHA-256 is
`f6f2c77427aa253de412c696db7850e55b7c6c6c93428ad58c61c7fbf43dfe5d`.

Use CNINFO publication dates, title status, one-based PDF page numbers,
source URLs and document hashes. The first copy is the earliest located
full original, including currently cancelled copies. A title marked
unmodified does not certify a historically effective version. Current
cancellation labels do not supply a cancellation time. Never sequence two
same-day documents from the filenames. See the [first](https://static.cninfo.com.cn/finalpage/2012-04-27/60921991.PDF)
and [additional](https://static.cninfo.com.cn/finalpage/2012-04-27/60923082.PDF)
2011 reports for 000820.SZ. Their amounts agree, but publication order
remains unknown.

Compare consolidated profit attributable to owners of the parent.
Use year-to-date values for interim reports, including nine months for
September. The amount digest is SHA-256 of the signed integer number of
fen in ASCII, without a line break. Two independent locations within a
report support the reading. Most checks use the summary and consolidated
income statement. Other methods use a retained-earnings note, a separate
column, split rows or visual page inspection. These are evidence locations,
not independent attestations. The CSV records the reading method.
685 first copies and 191 additional copies matched paired table readings
directly. Keep blank amounts for inadequate precision or conflict.
For example, [002355.SZ](https://static.cninfo.com.cn/finalpage/2020-06-15/1207923762.PDF)
differs by one fen between pages 6 and 77. Four other first copies and one
additional copy lack sufficient precision.

## Findings

Compare the first located copy against the earliest dated entry in the
pinned archive for the same period. A match is to the fen. The units in
this table are distinct issuer-periods.

| First publication relative to archive | Annual | Interim | Same amount | Different | Insufficient precision |
| --- | ---: | ---: | ---: | ---: | ---: |
| Earlier | 498 | 33 | 73 | 456 | 2 |
| Same day | 61 | 0 | 58 | 0 | 3 |
| Later | 1 | 0 | 1 | 0 | 0 |
| No archived amount | 135 | 11 | - | - | - |
| No located report | 0 | 2 | - | - | - |

The exception is [603085.SH](https://static.cninfo.com.cn/finalpage/2020-06-29/1207961413.PDF).
Its 2019 annual report is dated June 29, 2020 in the directory, while
the archived date is June 25. Neither date proves first receipt. An
amount difference on different dates is evidence to investigate versions
and definitions. It is insufficient to declare a vendor error.

For every issuer-month, check **all** its missing components together.
A document on the cutoff date does not pass the strict date test.

| First-copy diagnostic | Issuer-months |
| --- | ---: |
| All earlier, measured and without a title warning | 4,758 |
| All earlier and measured, at least one title warning | 1,306 |
| Earlier but precision or internal disagreement unresolved | 20 |
| First located publication on or after the cutoff | 101 |
| Missing document | 19 |

Of the 101 late records, 16 are on the cutoff and 85 are later. Of the
739 first copies, 565 have no title warning, 173 are now marked cancelled
and one is a prior version. None of these counts authorizes backfilling
or certifies the complete input history.

Compare each additional copy to the first. 155 agree, 54 differ and one
is unresolved. The archive has a matching publication date in 62 cases.
All 62 amounts agree. In the remaining 148 cases there is no same-day
entry. At each cutoff the latest strictly earlier copy differs from the
first in 37 issuer-months across nine issuers. Twelve component checks have
a same-day tie. Separately, for 177 issuer-months a later or same-cutoff
document differs from the unique latest earlier reading. This last
diagnostic inspects future differences only to quantify the danger of
using a later copy. It returns counts and never selects a strategy input.

## Reproduce offline

On the development host in the deepstock conda environment, run
`python -B -m scripts.report_cn_statement_evidence --evidence artifacts/research/cn-issuer-evidence-20261225`.
The [checker](../../scripts/report_cn_statement_evidence.py) rebuilds the
gaps from the pinned development manifest, checks both registers and
verifies all 949 PDF receipts and binary digests with that option.
The register readings are reviewed inputs. The checker does not repeat
OCR, assume a historical receipt or contact an API.

## Check explicit corrections separately

The same frozen entries produce 534 issuer-period-date combinations
whose provider day differs from the first located publication, or for
which no first publication was found. There are 392 distinct issuer
dates. The CNINFO directory returned 6,505 announcements on 382 of
them. A title match alone cannot identify the reporting year or amount.

The first pass selected up to one small candidate correction for each
of 334 issuer dates. It prioritized public accounting-error notices,
then related correction and restatement titles, using title rank, file
size and URL for ordering. This covered 457 combinations. Both the
first amount and the different dated amount appeared to the fen on
the same line in 277 combinations. A targeted follow-up of 80 additional
documents on 60 dates, concentrating on unresolved differences, covered
four previously unchecked combinations and located 16 further pairs.
There are 414 documents at 413 distinct binary hashes. In 29 cases the
extracted text contained fewer than 300 characters. Missing text is
inconclusive. A hit requires both signed tokens on one extracted line.
Counts are deduplicated by issuer, period and date, including across
the two passes. The follow-up is selected and cannot estimate a
population match rate.

The resulting **293 same-line pairs** provide locations to inspect.
This count is separate from the 62 same-date full-report matches above.
The initial [13 column checks](cn-correction-columns-20261225.csv) have an
additional layout review in this diagnostic. Within the first pass,
screen for nearby parent income wording, the year in the preceding
text and explicit before/after headers. Take the first such match in
sorted issuer, period and date order for each of the ten annual periods
and each interim period type. Check the row's subject, period, units
and column order. The page and line are one-based positions in the
retained PDF layout. The original, signed adjustment and later amount
reconcile to one fen in all 13 examples across 12 notices. These examples
were selected for readability and do not validate every pair.

For [000066.SZ, page 2](https://static.cninfo.com.cn/finalpage/2012-04-13/60823596.PDF)
the second number is the revised amount. For
[600256.SH, page 9](https://static.cninfo.com.cn/finalpage/2020-08-26/1208248661.PDF)
it is the adjustment. [000670.SZ, page 4](https://static.cninfo.com.cn/finalpage/2020-04-28/1207638295.PDF)
addresses two different reporting years in one notice. Never assign
a single revised value to the entire publication history.

Run `python -B -m scripts.report_cn_correction_evidence --evidence artifacts/research/cn-issuer-evidence-20261225`
under the same environment. The [correction check](../../scripts/report_cn_correction_evidence.py)
verifies the frozen search and candidate inventories, PDF hashes, layout
text, token locations and reviewed arithmetic. It does not infer column
identity for unreviewed pairs. No revised amount is emitted or passed
to the strategy.

## Additional arithmetic and date checks

The [offline layout review](../../scripts/report_cn_correction_layouts.py)
revisits the same 414 documents and 293 issuer-period-date matches.
The two amounts co-occurred on 372 rows. 62 keys appeared on multiple
rows. Among the 293, 262 have at least one line with three distinct
parsed full-precision amounts satisfying the signed equation in one of
the orders below. No key has two such orders. A row can belong to the
wrong financial concept even when the calculation is exact.

| Token order | Exact lines | Distinct keys |
| --- | ---: | ---: |
| Original, adjustment, revised | 249 | 208 |
| Original, revised, adjustment | 32 | 27 |
| Revised, original, adjustment | 32 | 27 |

The other 59 lines include 25 with only two parsed values, 28 with more
than three, five without exact addition and one in another order.
The conservative tokenizer ignores amounts smaller than 1,000 yuan,
percentages, partial decimals and uncertain signs. A failed check is
inconclusive. Compare [000833.SZ, page 4](https://static.cninfo.com.cn/finalpage/2013-04-13/62358654.PDF).
The income and comprehensive income lines share the two endpoint values,
but their adjustment columns differ. Two equal amounts are insufficient
to identify either the row or the adjustment.

### Layout evidence

The [33 additional layout checks](cn-correction-layouts-20261225.csv)
record one-based page and line numbers for the signed amount, column
heading, fiscal period and unit. Keep only explicit parent-shareholder
net income labels on the same line. Exclude comprehensive, minority,
per-share, percentage and deduction labels. Inspect the nearest relevant
headings within 40 preceding lines on the same page. Require column
order consistent with the equation, a matching stated period and a yuan
unit on the row or above. Review the retained locations. This screen
misses split labels, multi-page tables and other valid layouts. It was
designed after inspecting the documents and cannot estimate precision
or coverage in unseen material.

Among the 33 locations, 29 put the adjustment second, three put the revised
amount second and one prints the revised amount first. Compare
[000793.SZ, page 6](https://static.cninfo.com.cn/finalpage/2015-03-25/1200737063.PDF)
and [000921.SZ, page 2](https://static.cninfo.com.cn/finalpage/2019-03-29/1205956807.PDF).
32 cover annual periods and one a half year. The 33 checks overlap
the initial 13 by two, giving 44 separate keys in 33 documents. These
are assisted readings with mechanical checks, without independent
adjudication. The reports make no claim about unreviewed rows.

### Would the correction have been available?

Use the original 6,204 missing-history issuer-months. For each subset,
count an issuer-month once when at least one missing component matches.
Compare the earliest matching correction with the cutoff. A date-only
record on the cutoff cannot enter that day's comparison. The rows below
are nested. The publication dates come from searches tied to the
provider's dated records. This design selects for later corrections.

| Evidence | Issuers | Issuer-months | Earlier | Same day | Later |
| --- | ---: | ---: | ---: | ---: | ---: |
| Both tokens on one line | 191 | 2,749 | 0 | 23 | 2,726 |
| A three-value equation | 177 | 2,510 | 0 | 21 | 2,489 |
| Reviewed columns | 32 | 439 | 0 | 4 | 435 |

In all 439 reviewed issuer-months the first located statement for
each matched component had an earlier date. 356 have no warning in
those titles and 83 involve a version now marked cancelled or prior.
These are retrospective labels. They cannot establish what was known
at the original cutoff. Do not use these observations to impute a
missing component or a trading decision. The 439 and the earlier 177
issuer-months concern different searches and can overlap.

On the development host run
`python -B -m scripts.report_cn_correction_layouts --evidence artifacts/research/cn-issuer-evidence-20261225`
in the deepstock Conda environment. The check verifies the original
PDFs, candidate files, retained text and both layout reviews. It returns
counts only.

Continue reviewing unresolved corrections and contemporaneous
exchange status. The [panel decision](cn-monthly-coverage-20261225.md)
also depends on opening times, risk designations, shares and the actual
fee schedule. Do not recompute C1 ranks or returns from this register.
