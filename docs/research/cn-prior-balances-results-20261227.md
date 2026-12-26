# C1 income components across all 5,281 comparisons

December 27, 2026. **A zero residual does not identify a historical
version.** In two of the ambiguous cases, both candidates balance
using different components. In another, the only balancing amount
appears in the following day's corrected public statement. Preserve
the original publication clock and both supplier rows. The
[page evidence](cn-prior-residuals-results-20261227.md) shows why
an update flag is insufficient.

Of the 409 earlier and later attributable amounts with opposite
signs, 407 also change at the consolidated net-income level. The
other two, 000912 for September 2015 and 600249 for September 2012,
retain consolidated income but change the amount allocated to
minority interests. These two findings concern the differences
between the supplier components. A separate document review is
needed to explain the accounting treatment of each change.

## Integrity and coverage

The [fixed extension](cn-prior-balances-plan-20261227.md) used
the existing [income access](https://tushare.pro/document/2?doc_id=33).
Start with 11 requests across five issuers, then verify all 2,715
original request identities. This includes the probe. Each response
matches the original seven fields and their row counts, including
repeats. Keep all 172,024 rows in a restricted archive. The three
types have 65,653 consolidated, 106,004 comparison and 367
pre-adjustment rows. All 1,302 issuers in the [source register](cn-prior-sources-20261227.md)
are accounted for. No new credential, plan or data subscription.

Replaying the first 2,100 completed receipts after a transport
interruption required no additional request for any verified copy.
A second complete offline read confirmed the same source digest.
The date checks retain 159,257 rows, set aside 410 releases after
the development boundary, and exclude 12,357 outside the required
fiscal and publication order. None of these extra rows supplies
a missing component. The accepted date range includes 19,822
missing minority amounts, 31 missing net-income cells, eight
missing parent amounts, two sub-fen minority cells and one sub-fen
parent cell. Null and zero are distinct.

## Earlier versus later

Use each pair once. For each field require one nonmissing amount
at each end with no unresolved precision. Keep the rest together
in the final column, retaining the exact breakdown in the report.
Use exact numerals, including all available decimals for EPS.
Different values can reflect changed scope, classification,
corrections or measurement differences.

| Field | Different | Same | Missing, competing or excess precision |
| --- | ---: | ---: | ---: |
| Attributable to parent | 5,240 | 0 | 41 |
| Consolidated net income | 5,048 | 228 | 5 |
| Minority interests | 2,885 | 1,662 | 734 |
| Revenue | 4,012 | 1,239 | 30 |
| Total profit | 4,956 | 320 | 5 |
| Basic EPS | 4,131 | 1,086 | 64 |

A pair enters the next table if both ends have a single value
per component and every original row balances. Define the residual
as consolidated net income less minority interests less the
amount attributable to the parent. All three must be available
to the fen. Test the identity on each literal row without combining
a total from one flag with the allocation from another.

| Source group | Both net and minority changed | Only net changed | Only minority changed | Inconclusive |
| --- | ---: | ---: | ---: | ---: |
| Opposite signs | 228 | 44 | 2 | 135 |
| Other unambiguous changes | 2,484 | 1,572 | 152 | 623 |
| Competing comparisons | 0 | 0 | 0 | 41 |
| Total | 2,712 | 1,616 | 154 | 799 |

The first three columns account for 4,482 distinct pairs. Agreement
of the two totals is an arithmetic observation. It cannot establish
the cause of a revision or which annual belongs in the calculation.

## Same-day rows can disagree even with equal parent amounts

There are 114 single comparison rows. Among the other 5,167 pairs,
5,134 agree on all five additional fields. The 33 with a difference
include 21 with a single parent amount and 12 with competing parent
amounts. One opposite-sign pair for 600737 has a difference in total
profit between its two comparison rows. Treat repeated parent amounts
as insufficient evidence of duplicate records.

- In the 28 comparisons for the issuers reporting in thousands, both
  supplier candidates have the same consolidated and minority amounts.
  The residual is positive under flag 0 and zero under flag 1 in
  every pair. Independent printed labels distinguish the allocation
  to the separate instruments. Their units limit the conclusion.
- Of the remaining 13 pairs, nine lack the components or precision
  for a complete test. In 000856 and 600597 both versions balance
  against different components. Both sets of columns appear in
  the dated originals. For 000070 only flag 0 balances and for
  600307 only flag 1 balances. In both cases the candidate on the
  dated comparative page is the other one. Do not prefer the zero
  residual.

## All four dated roles

The same pair can recur at a different cutoff. Reconstruct each
of the 19,068 uses separately and verify the active dates, periods,
roles, row multiplicities, flag assignments and signed amount
digests against the original timeline. Count a role as balanced
only where every row has a zero residual.

| Role | Balanced uses | All remaining uses |
| --- | ---: | ---: |
| Earlier interim | 16,660 | 2,408 |
| Current interim | 17,364 | 1,704 |
| Intervening annual | 17,344 | 1,724 |
| Subsequent comparison | 17,269 | 1,799 |
| All four roles together | 15,913 | 3,155 |

The 33 pairs with competing additional fields affect 123 uses.
There is one other discrepancy outside the comparative rows,
in basic EPS for the prior record of 601916 at the November 2020
cutoff. Keep those flags and amounts separate. The [independent
annual comparison](cn-prior-annual-results-20261227.md) remains a
different test. No price, eligibility decision, ranking, trial,
performance or sealed observation was examined.

## Reproduction

On the development host use the deepstock Conda environment.
The [receipt reader](../../scripts/capture_cn_prior_balances.py)
runs offline by default. Run [the four dated checks](../../scripts/report_cn_prior_balances.py)
with `--save` and [the public column comparison](../../scripts/report_cn_prior_columns.py)
against the same verified receipts. Do not export the raw rows.

| Evidence | SHA-256 |
| --- | --- |
| Original issuer pairs | `8b2ddd47456e9bb4bb202c2a2fbe2310ef15c234469d4dd5eb8718a83a42740a` |
| Five-issuer probe | `208c532d8875842cb3c4c4a73530653741c7cac3154aca7dbeaf1fd6b9d14f2b` |
| All response versions | `6bc26bcfe7f3bcd97c1f8f9ce441084c50ee56b67522c6aa3f83b12297dfcf50` |
| Complete four-role evidence | `82feb2ed28249fe0e1117e9395d9dea6f0c3a94a380fb1a42d1757c1c4727b40` |
