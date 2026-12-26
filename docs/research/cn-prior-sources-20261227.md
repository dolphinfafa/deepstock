# C1 prior values, amendments and same-day conflicts

December 27, 2026. **Neither supplier update flag uniquely identifies
the earlier reported figure.** Both flags occur together on all 41
ambiguous comparisons. Of 33 pairs containing the earlier value, 26
carry it under flag 0 and seven under flag 1. Seven other pairs
exclude it and one involves a sub-fen candidate. Do not break ties
by row order, by the update flag or by the preferred sign.

The [fixed reconciliation](cn-prior-sources-plan-20261227.md) reproduced
all 19,068 uses of earlier interim comparisons from
[the development alerts](cn-vintage-results-20261226.md). These touch
1,302 issuers. Of the uses, 18,559 already had complete arithmetic
and 509 came from the original gaps. All 19,068 are disjoint from
the 3,694 original repair candidates. Dates on the cutoff are withheld.
No portfolio, exclusions, rankings or historical returns were calculated.

## What the dated rows say

The [supplier definitions](https://tushare.pro/document/2?doc_id=33)
distinguish the latest consolidated report, a retained earlier report
and the subsequent comparison. Reconstruct the first two classes
together at every cutoff, preserving all values. Compare the last
class separately on the date it actually became visible under the
rule. A difference alone cannot tell whether the company restated
results, the provider revised a value, or the comparison has a different
basis.

| Later comparison | Distinct pairs | Uses |
| --- | ---: | ---: |
| Different, without opposite signs | 4,831 | 17,432 |
| Opposite nonzero signs | 409 | 1,493 |
| Ambiguous, includes the original | 33 | 114 |
| Ambiguous, two other amounts | 7 | 26 |
| Ambiguous, excess precision | 1 | 3 |
| Total | 5,281 | 19,068 |

- The 5,126 pairs with two rows giving the same value each carry both
  update flags. Another 69 singletons carry only flag 0 and 45 only
  flag 1. The 41 ambiguities also have two rows each, with distinct
  values. One ambiguous pair contains opposite signs, for 000856.SZ
  in September 2010 compared in October 2011. Its three monthly uses
  stay outside the 1,493 with unambiguous opposite signs.
- Nominal and actual release dates match for all candidates in 5,258
  pairs. For 22 the nominal date differs. One further pair contains
  two different nominal dates. None of these alters a lookup date.
- In 19,042 uses the earlier interim comes from type 1 and in 26 from
  type 5. Earlier original versions exist for 179 uses, including
  164 where at least one amount differs. In 43 uses an earlier version
  agrees with a candidate for the subsequent comparative.
- Cross-check the release day against all reports by that issuer. It
  coincides with the selected current report in 18,990 uses, including
  1,582 with another fiscal period released on the same date. In 48
  the comparison appeared with an earlier version of that current
  period. In 30 it arrived later, with no same-day type 1 or 5 release
  in this archive. Those last 30 concern nine distinct source pairs.

## Intervening annual amount

The registered calculation uses current cumulative income, the
previous annual and the previous interim. In 18,759 flagged months
the annual has only one visible source date. In 42 the dates change
without a value change and in 267 at least one value changes. In
19,066 there is no type 4 comparison for that annual before cutoff.
The other two show the same annual amount. A comparative change to
the interim alone cannot establish which annual is compatible.

Of 1,493 uses with opposite signs, 1,464 have just one visible annual
date, 11 have repeated values and 18 have a change. None has a
visible annual comparison. Across the full register, 272 uses have a
separate update **on** the cutoff. These include 270 annual comparisons,
three annual releases and two current interim releases, with overlap.
No same-day amount entered a calculation. Later information cannot
repair the earlier clock.

## Reproduction

On the evidence server, use the deepstock Conda environment and
`python -B -m scripts.report_cn_prior_sources --save-register`.
The [reader](../../scripts/report_cn_prior_sources.py) verifies the
original release replay and raw decimal values, then reopens the
typed comparison receipts and retains every flag. The independent
[document inventory](cn-prior-documents-plan-20261227.md) fixes 450
pairs and 1,636 uses before comparing the originals. All prior
admission failures and the holdout lock remain in force.

| Register | SHA-256 |
| --- | --- |
| Full reconstructed evidence | `0f0cb82b80ce796f402924aae3ad24c8b2798af8b091a53c8be941957327692a` |
| Original-document sample | `7d889910fc09ebb79127e2fe2bb2762c5b5b7fdbadf088677320326dc4d0a963` |
