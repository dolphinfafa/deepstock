# EPS in the retained annual and quarterly reports

December 27 in China. The [fixed native check](us-native-eps-plan-20261227.md)
matched both the fiscal dates and the prior-year column for 174
diluted EPS comparisons. Seven of those columns differ from the
earlier filing. Only 39 of the 174 clear the original time screen.
One of those 39 differs. The current and prior filings each belong
on their own information timeline. Neither a same-period match nor
an early public clock proves local availability.

## Source checks

Replayed all 364 original documents from their hashes on the quantitative
host. All parsed as XML with network loading disabled. All retained
filing identities, acceptance times, period ends and archive signatures
were checked. There are 4,190 matching standard tags before context
checks. Excluding 345 with dimensions leaves 3,845 numeric tags.
Twelve tags were explicitly hidden, separately counted. A hidden-only
observation cannot pass the strict current or prior check. Three
instances encode a dash with a [fixed zero transformation](https://www.xbrl.org/Specification/inlineXBRL-transformationRegistry/REC-2020-02-12/inlineXBRL-transformationRegistry-REC-2020-02-12.html).
A bare dash never supplies a zero.

Join on SEC CIK in the context and resolve the unit's USD numerator and
shares denominator by namespace. Keep the signed value, decimals,
duration, context and source position. Multiple tags for one term
must agree. Distinguish a visible amount from one outside the
`ix:hidden` element. The latter is the structural check applied here.
Browser rendering, the first public earnings release, adjusted EPS and
data vendor delivery have no verification in this test.

## Coverage

Thirty-two of 40 periodic reports at the original information bound
have a single registrant. Keep the rest identifiable. A row under
"Three" requires current, previous original and current comparative,
including exact agreement of both prior start and end dates.
"Differ" compares the two prior values, never the earnings of two years.

| Group | EPS | Events | Paired | Current | Current with repeated tags | Three | Three with single registrants | Differ |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Quarterly | Diluted | 132 | 131 | 130 | 80 | 128 | 116 | 4 |
| Annual | Diluted | 51 | 50 | 47 | 35 | 46 | 44 | 3 |
| Quarterly | Basic | 132 | 131 | 130 | 79 | 129 | 116 | 4 |
| Annual | Basic | 51 | 50 | 46 | 34 | 45 | 43 | 3 |
| Timely at most, quarterly | Diluted | 32 | 32 | 31 | 23 | 31 | 24 | 1 |
| Timely at most, annual | Diluted | 8 | 8 | 8 | 7 | 8 | 7 | 0 |
| Timely at most, quarterly | Basic | 32 | 32 | 31 | 23 | 31 | 24 | 1 |
| Timely at most, annual | Basic | 8 | 8 | 7 | 6 | 7 | 6 | 0 |

The 17 unresolved events stay in the 200-event denominator. For
diluted EPS, 167 comparable prior amounts agree. There are six missing
prior readings and one hidden-only reading among 181 paired filings.
For basic EPS, 167 agree and seven prior readings are missing. Counts
for the two concepts overlap. Do not add them. The annual observations
cannot be treated as fourth-quarter earnings.

Run `conda run -n deepstock python -B -m scripts.report_sec_periodic_eps --save`
on Windows after the [section index](us-text-evidence-20261226.md).
The two complete parses agreed on the aggregate report and local
register `57ffdfcc56a131a59afc1d4503e35af37df7292cb23a5b52cf7bdf4bf8501328`.
No online retrieval, signal, surprise estimate or performance test.
All trading, timing and holdout rules remain unchanged.

## Next source checks

Use the union of changed standard basic and diluted prior comparisons
from the register. Keep absence and hidden-only cases separate. Recheck
the two original documents for each difference with an independent
visible-table check. Check exact currency, sign, period and table
wording. Look separately for dated split or consolidation language,
revisions, restatements and other retrospective presentations of EPS.
Use only the retained pair. Keep a textual reference distinct from a
verified reason for a particular amount. No adjustment or inference of
an unreported value is allowed.
