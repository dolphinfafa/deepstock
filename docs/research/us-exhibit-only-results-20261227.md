# EPS before looking up the associated periodic reports

December 27, 2026. **The attachment-only procedure recovered the
earlier 39 verified events and five others.** All 39 have the same
source, fiscal ends, rows, columns and signed figures as before.
It would be incorrect to call all 44 comparable. One has only a
quarterly reading against an annual filing, two involve multiple
registrants, and two lack unique standardized amounts. The five
failures are part of the result.

## What the exhibit alone identifies

The previous conclusions were known. To isolate the dependency on
later evidence, the [fixed procedure](us-exhibit-only-plan-20261227.md)
reopened the original 8-Ks and all 263 attachments across 200 events.
All attachments had links from the primary. The first reader used
only their own dated headings and labeled rows. The second checked
layout and displayed values. The program used no period from a
subsequent filing, event-specific choice of attachment or reference
number. Freeze the signed cell digests before any later comparison.
All 200 events and 174 issuers remain in the denominator.

| Stage | Quarterly | Full year | Events with either | Events with both |
| --- | ---: | ---: | ---: | ---: |
| At least one dated EPS cell | 91 | 29 | 91 | 29 |
| Current basic and diluted checked by both readers | 43 | 14 | 44 | 13 |
| Earlier column also verified on the same rows | 43 | 14 | 44 | 13 |
| Both years using the strict markup check | 20 | 8 | 20 | 8 |

Among 373 quarterly and 126 annual cells, a current observation
requires exactly one location per concept in a common column and
separate rows. Per duration the remaining losses include 7 and 5
conflicting values, 7 and 2 repeated locations, 16 and 3 incomplete
pairs, 3 and 1 position failures and 15 and 4 secondary reader
failures. Cells on different dates or in different tables are
separate observations. No implied fourth quarter was constructed.

## What changes under independent comparison

The next program verifies the frozen extraction first. Then it
uses the [periodic originals](us-native-eps-20261227.md) and
[previous two-year checks](us-exhibit-history-20261227.md).

| Comparison of 57 event and duration pairs | Pairs |
| --- | ---: |
| Same end date, different fiscal duration | 14 |
| Same duration and both ends, multiple registrants | 2 |
| Same duration and both ends, unresolved filed concepts | 2 |
| Single registrant with comparable amounts | 39 |

All 57 current end dates agree. The 14 duration differences are
quarterly readings with annual filing matches. In 13 events a
separate annual column is also readable. Keep those populations
separate. For 43 pairs the original and earlier columns agree on
their source locations. Of those, the two multiple-registrant
cases also agree arithmetically, but the issuer criterion fails.
The two unresolved pairs lack the corresponding standard fields
in the earlier periodic reading. Keep them unresolved.

For the 39 comparable events from 35 issuers, the 27 quarterly
and 12 annual readings each pass six signed comparisons. These
are two current values, two from the preceding report and two
from the later comparative, giving 234 agreements. The existing
duration and statement requirements still reduce that 39 to 37.
The [two documented exceptions](us-exhibit-history-20261227.md#why-two-quarterly-cases-stay-separate)
retain their original status. Identifying a number and confirming
the accounting context are different questions.

Seven of the 44 have [possible joint intervals](us-filing-day-results-20261227.md).
The two additional potentially timely cases share an issuer with
multiple registrants. Five of the 39 and four of the 37 remain.
None has [contemporaneous local receipt evidence](us-observed-clocks-results-20261227.md).
The earlier public evidence corroborates the text. No decision date,
live collection, signal, outcome test or A4 decision changed.

## Reproduction

Use the quantitative computer's deepstock Conda environment. Run
the two readers in order. No external request is made.

- [Attachment-only extraction](../../scripts/report_sec_exhibit_only.py)
  with `python -B -m scripts.report_sec_exhibit_only --save`
  and digest `13223c492caa68aae4b52156f04bd184c938d4148cf5291a81d239396fd5c911`.
- [Subsequent comparison](../../scripts/report_sec_exhibit_alignment.py)
  with `python -B -m scripts.report_sec_exhibit_alignment --save`
  and digest `dcd5f16ada55628bcb1bc9ff317219606158d97c8209c0eb6c95424650681f08`.
