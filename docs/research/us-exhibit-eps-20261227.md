# EPS in the 8-K exhibits themselves

December 27, 2026. Retain the selected 8-K exhibits as a distinct
source of earnings information. In the [fixed sample](us-exhibit-eps-plan-20261227.md)
**39 events from 35 issuers have both signed EPS figures confirmed**
by the two HTML readings of the attachment and the separate periodic
statement check, after allowing tightly scoped empty formatting cells.
The unchanged strict reading has 20 events. Both describe evidence
in the documents. Neither establishes the real historical receipt
time or an investable signal.

## Fixed sample

The quantitative host reopened the selected raw receipts with their
CIK, accession, filename, body digest, observed time and text. It
used exactly the [same 200 events](us-source-pilot-20261225.md)
and 198 selected attachments. The two missing selections remained
missing. The 183 [periodic associations](us-periodic-coverage-20261225.md)
include 51 annual and 132 quarterly reports.

Of 198 attachments, 189 contain HTML tables. The reader counted
4,036 tables, 639 with a basic or diluted marker in a readable
structure, and 600 with a further currency and concept check. It
excluded 359 of those under the screen for secondary measures,
adjusted, outlook, forecast and other unsupported contexts. It
retained 357 potential rows in 150 events. Only 89 events had any
cell with both an explicit duration and ending date. The 464 dated
cells can include several periods, coexisting tables and both
concepts. They are not unique current-period matches.

| First comparison, 183 current reports | Basic | Diluted |
| --- | ---: | ---: |
| No same-period dated exhibit cell | 114 | 100 |
| Multiple registrants | 2 | 2 |
| No unique periodic term | 2 | 3 |
| Competing exhibit values | 4 | 8 |
| Repeated location with the same value | 2 | 5 |
| One signed match | 59 | 65 |
| One signed difference | 0 | 0 |

The parser chose table positions, date and term independently of
the [filed amounts](us-native-eps-20261227.md). Seventy events match
at least one concept. Fifty-four match both, including 16 annual
and 38 quarterly events. An annual amount is for the fiscal year.
The screening losses prevent any estimate of overall EPS accuracy.

## Independent check

The standard-library HTML reader checked both positions in the same
table and column. A second reading of the current periodic original
matched the visible basic and diluted cells in a common statement
for 53 of 54. Both contexts had the same duration and end in all 54.
The final check requires both source readings on the same event.

| Original periodic clock | Joint first matches | Strict table check | Including verified empty elements |
| --- | ---: | ---: | ---: |
| Potentially timely, 40 | 9 | 4 | 5 |
| Beyond that screen, 143 | 45 | 16 | 34 |
| Total | 54 | 20 | 39 |

The last column includes the strict check. Its 12 annual and 27
quarterly events account for 35 distinct issuers. Of the 39, the 34
beyond the periodic timing bound represent 30 issuers. These events
show why the exhibit is worth storing promptly. Assign its own SEC
clock, retain the separate issuer release time where established,
and record actual ingestion. A matching later original cannot be
substituted for the earlier release or used to backdate information.

The [follow-up plan](us-exhibit-eps-plan-20261227.md#printed-layout-and-empty-cells)
preserves the first implementation error and the initial 20-case
result. The follow-up allowed empty formatting only, required the
same period heading and relative position before and after removing
non-displayed spacers, and rejected actual hidden content. A negative
test caught a broad header that still contained a shifted amount.
Checking its displacement removed that ambiguity and left the
aggregate unchanged. Fifteen cases still lack complete support.
Seven have unsupported markup, three fail the period column check,
two fail the EPS context, two have different physical positions
and one fails the cell amount check. That last case does not
establish a disagreement between issuers' reported figures.

## Reproduction

In the Windows deepstock Conda environment run
`python -B -m scripts.report_sec_exhibit_eps --save` and
`python -B -m scripts.report_sec_exhibit_pairs --save`
after the retained periodic EPS register. Independent replays
verified the first register at
`ff116c1a131a955fd108c24af13adcf74e364618cb41785e683f3070d56d8a22`
and the joint check at
`40c3cfd806bac22a74b63d4b9d13a0b449898bd89bdbadd43f7f52a036f0e7f1`.
The reports use the two original document types on the quantitative
node. No online retrieval, paid inference, market outcomes, portfolio
evaluation, new trial, change in clocks or holdout access.
