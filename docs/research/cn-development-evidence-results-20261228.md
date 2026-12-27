# C1 development evidence by issuer and cutoff

December 28, 2026 in China. The [fixed review](cn-development-evidence-plan-20261228.md)
reconciles 253,720 issuer-months across 108 month-ends and 2,926
issuers. The provider history still has **240 gaps**. Separate
earlier publications support calculations for 97. **143** lack a
timely annual report. Evidence for a number and the right to use
it under the [registered rule](cn-monthly-c1-preregistration-20261224.md)
are separate questions. Both [admissions](cn-monthly-coverage-20261225.md)
remain blocked. No historical observation has been changed.

## Original and supplementary statements

Replay the [dated stream](cn-dated-repairs-results-20261227.md)
independently of the documentary checks. Reconcile its SQL check,
chronological version digest and the unchanged earlier register.
There are 77,486 distinct issuer states. Group reports with equal
availability dates and retain only releases strictly before a
cutoff. Later reports do not repair an earlier calculation.

| History | All mature months | Normal quoted months |
| --- | ---: | ---: |
| Same period, both complete | 245,309 | 224,877 |
| Later period, both complete | 2,099 | 1,732 |
| Newly complete, same period | 5,721 | 4,667 |
| Newly complete, later period | 351 | 280 |
| Newly incomplete | 37 | 20 |
| Remains incomplete | 132 | 98 |
| No period | 71 | 22 |
| Total | 253,720 | 231,696 |

The 8,411 exceptions match the calendar by issuer and actual date
exactly once. The number of signed trailing totals rises from
247,445 to 253,480, a net gain of 6,035. Among the 2,099 advances
with both totals, 357 signs differ between **different periods**.
See [the preceding comparison](cn-preceding-comparison-results-20261227.md).
Retain the separate 18,925 different and 143 ambiguous comparative
alerts on completed calculations. Those 143 and the 143 absent
annuals below are disjoint.

## What supports the 6,072 additions

This broad count answers how much corroboration is on hand. It
combines different kinds of evidence and includes some observations
with material warnings. Never read the total as a clean sample.

| Evidence class | All | Normal quoted |
| --- | ---: | ---: |
| Primary identity and matching pages | 2,961 | 2,543 |
| Separate annual cell only | 54 | 18 |
| Unique matching full reports on the stated dates | 1,897 | 1,478 |
| Same-day alternatives agree | 48 | 25 |
| Other original checks | 43 | 41 |
| Dated excerpts | 11 | 8 |
| Advanced period with clear original evidence | 179 | 143 |
| Other advanced exact readings | 69 | 57 |
| Broad support | 5,262 | 4,313 |
| Primary evidence unresolved | 357 | 274 |
| Primary release warning | 322 | 257 |
| Advanced period without that support | 103 | 80 |
| Other statement precision | 20 | 19 |
| Prospectus precision | 2 | 2 |
| Earlier date | 3 | 2 |
| Later-only match | 3 | 0 |
| Outside the broad count | 810 | 634 |

The first row includes 2,727 with strong columns. Keep the
[dual native readings](cn-component-native-results-20261227.md)
and 234 other labels distinct. Among the full reports, 38 totals
have [subsequent changes](cn-revised-amounts-results-20261228.md).
Keep the [excerpts and correction dates](cn-dated-excerpts-results-20261228.md)
separate. Review the [first 679 unresolved cases](cn-original-issues-plan-20261228.md)
without selecting issuers by sign or warning status.

## Missing fiscal evidence and trading activity

Recalculate the [287 documentary roles](cn-documentary-cutoffs-results-20261227.md)
from retained evidence and check every signed sum. All 97 match,
17 with prior cautions. Of the other 143, a 2019 annual report
appears on the cutoff in 27 and later in 116. Both fail the
strict clock. Within normal quoted observations 31 have a separate
calculation without those cautions, 14 have one with cautions,
13 lack an annual until the same day and 82 lack it until later.
On May 29, 2020 all 62 fiscal gaps in that slice are unavailable
annuals. Counting all separate arithmetic as **coverage only**
would give 253,577 of 253,720 and 231,601 of 231,696.

Reproduce the [three 250-session clocks](cn-activity-components-results-20261227.md)
for every cutoff. In the normal quoted slice they leave 636, 293
and 291 incomplete observations. The last uses the cutoff issuer
clock. Its 291 comprise 288 with prelisting history and three
invalid windows. Another 150 complete windows have open questions.
The union with the 140 fiscal gaps has 581 observations. Counting
the 45 documentary calculations separately leaves 536 in that
union or 550 if the 14 cautions are retained. These figures exclude
separate issues such as the 757 cutoff flags in the full population,
comparative warnings and unavailable execution evidence.

## Reproduce on the development server

Use Conda deepstock. Run the [income reconstruction](../../scripts/report_cn_development_income.py)
before the [calendar reconciliation](../../scripts/report_cn_development_evidence.py)
with [documentary checks](../../scripts/cn_development_sources.py).
The first command below verifies the original release result.
The second also repeats the dated documentary calculation.

```bash
python -B -m scripts.report_cn_development_income --save
python -B -m scripts.report_cn_development_evidence --save --rebuild
python -B -m scripts.report_cn_development_evidence --symbol 000022.SZ --cutoff 20180531
python -B -m scripts.report_cn_development_evidence --cutoff 20200529
```

The issuer view accepts the historical exchange code or the
permanent code. It shows only earlier source dates, feed names,
roles, missingness, conflicts and separate publication references.
The old code in the example maps to 001872.SZ. The monthly summary
is retrospective and includes later diagnostic classes. Neither
view produces an eligibility list, price, score or outcome.

| Local record | SHA-256 |
| --- | --- |
| Dated states | `4c097cea80b8613eff5e1fa24615667df048c4663e9a59762d9beb611a5cd996` |
| Review | `10fc60047e8bf884c5ecb9825752afe4945cbd956e264a37826b0c967672d44d` |
