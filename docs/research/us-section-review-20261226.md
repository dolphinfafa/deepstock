# What the 28 disputed SEC offsets mean

The [fixed review](us-section-review-plan-20261226.md) checked every
receipt and rebuilt the native HTML structure for all 27 affected
documents. It preserved the [first section reader](us-text-evidence-20261226.md)
and [strict navigation count](us-periodic-navigation-20261226.md).
The 28 disputes occur in 21 pairs. Each has an identifiable structural
explanation or a specific gap in link evidence. None justifies rewriting a
prior offset. Section meaning still needs a separate review.

## Earlier positions in the printed document

At each of 26 disputed ends the earlier reader stopped exactly at a
separate visible block carrying both an item number and the full expected
caption. That item belonged to the correct form and came before the later
linked item. The check excluded prose references and headings in the
wrong part. It required a complete title block with no extra sentence.
This uses [Form 10-K](https://www.sec.gov/files/form10-k.pdf) and
[Form 10-Q](https://www.sec.gov/files/form10-q.pdf) for heading identity.
Two variants of the quarterly Item 2 caption differ in their inclusion of
issuer purchases. The wording in the archived filing controls.

| Evidence at the earlier printed end | 10-K risk | 10-Q MD&A | 10-Q risk | Total |
| --- | ---: | ---: | ---: | ---: |
| Link lands on a contents marker just before the heading | 1 | 3 | 12 | 16 |
| Link lands inside the title | 0 | 4 | 0 | 4 |
| Number link present without an exact title link | 0 | 0 | 2 | 2 |
| Caption link has a different displacement | 0 | 0 | 1 | 1 |
| No matching title or number link before the section | 0 | 0 | 3 | 3 |
| Printed block confirmed | 1 | 7 | 18 | 26 |

The other two cases are quarterly MD&A starts. The issuer link lands on
a separate running caption. The contents marker intervenes before one
numbered Item 2 with the full MD&A heading, followed by the frozen start.
Both spans contain the caption twice. A local link alone cannot select
a safe starting offset.

## Consequences for the fixed events

| Timing group | Pairs affected | Current affected | Prior affected | Both documents affected | Both fields long in both years |
| --- | ---: | ---: | ---: | ---: | ---: |
| At most possible at original clock | 6 | 4 | 4 | 2 | 2 |
| Later | 15 | 10 | 9 | 4 | 3 |

The 26 standalone headings are useful for a future human review.
The independent printed-block check uses the same source as the
navigation check. No disputed pair enters the 23 jointly corroborated
pairs, of which eight pass the original timing screen. Preserve all 200
events, including the 19 without a pair. Never infer historical delivery
from the new observations.

On Windows, use the deepstock Conda environment after the original
offline readers, with their section and navigation indices retained.

```bash
python -B -m scripts.report_sec_disputed_sections --save
```

The private review digest is
`07ccb4839dcefbab516dc02e08c90cf724b703ecf1cb8fb6203c282b9ebcbac9`.
All 364 receipts are verified before completion. No external link was
followed. No scores, orders, performance tests, trial changes, paid
inference, labels or holdout access followed from this review.
