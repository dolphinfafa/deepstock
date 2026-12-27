# Fiscal staleness hidden by an available C1 earnings field

December 27, 2026 in China. In **357 of 2,099 months with two
complete dated calculations**, the sign of trailing parent earnings
depends on which fiscal period is visible in that history. These
are 133 distinct transitions across 87 issuers and 107 cutoffs.
In 323 of the 357 the earlier-period comparison screen raised no
warning. All 357 would be missed by checking for missing original
earnings alone. The histories use different periods. A sign difference
does not by itself indicate an error, a usable input or an investment
opportunity.

## What the original and supplementary histories contain

Follow the [age plan](cn-advanced-age-plan-20261227.md) with
the [full dated replay](cn-dated-repairs-results-20261227.md).
The two histories apply the same strictly earlier release rule.
One uses the original type 1 statements. The combined history
can also see a type 5 original. For these 2,487 observations the
latest fiscal period advances. This changes the terms of the
calculation, including its prior and annual requirements.

| Result | Issuer-months | Issuers | Distinct transitions | Median fiscal age before | Median fiscal age after |
| --- | ---: | ---: | ---: | ---: | ---: |
| Both sums available | 2,099 | 460 | 822 | 214 | 91 |
| Newly complete | 351 | 92 | 169 | 212 | 91 |
| Newly incomplete | 37 | 24 | 24 | 242 | 59 |
| Total | 2,487 | 504 | 1,014 | 214 | 91 |

A transition is the issuer, original period and later period. An
issuer and a transition can recur across groups. Age is measured
in calendar days since period end. The median of the paired
reductions is 92 days, distinct from subtracting the medians.
The reductions range from 90 to 730 days. In the 357 opposite
signs the median reduction is 182 days. Among the two-sided
cases the other 1,742 sums change without crossing zero. None
has exactly equal amounts or a transition to or from zero.

| Quarters advanced | One | Two | Three | Four | Five | Six | Seven | Eight |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All months | 1,285 | 625 | 383 | 160 | 15 | 11 | 3 | 5 |
| Both complete | 1,090 | 518 | 355 | 106 | 14 | 8 | 3 | 5 |
| Opposite signs | 137 | 94 | 96 | 26 | 3 | 1 | 0 | 0 |

An older fiscal year can have a more recent publication. In
2,298 cases the newer fiscal period has a later current release.
In 166 it has the same release day. In 23 it was published
earlier. Keep both dates. Never choose the fiscal period solely
from the most recent announcement. Among the 37 incomplete
advances, the earlier source has an amount and the new fiscal
period lacks a timely prior annual. Preserve all 37 gaps.

## Title checks and the look-ahead control

Among 357 opposite signs, 197 have a single unmarked title for
each required term. The other 160 have version issues. The current
report title alone has a cancellation flag in 121, a subsequent
visible copy in three and one exact unmarked report in 233.
The [filing review](cn-advanced-documents-plan-20261227.md) checks
the documents separately. A present-day label cannot date a
withdrawal. A single title cannot corroborate a numerical amount.

The separate [invalid reconstruction](cn-terminal-control-results-20261227.md)
keeps the selected fiscal periods fixed and uses later versions.
It reverses 135 signs among the 2,099 months and 29 among the
351 additions. Exactly 37 of the 357 also cross zero under this
different experiment. Within the 357, the other 195 totals change
without crossing zero and 125 stay equal. Do not add 357 to the
414 full-history terminal reversals.

## Reproduction

After the release and [periodic registers](cn-advanced-periods-results-20261227.md)
are available, run `python -B -m scripts.report_cn_advanced_age`
in the deepstock Conda environment on the server. The [reader](../../scripts/report_cn_advanced_age.py)
reopens the original source receipts, verifies the dated roles and
checks exact signed fen against an independent in-memory SQL sum.
The digest is
`c5ccba5a51e1c27ada6492c8a8796d136fb430a7bb3d7fb4ce45b2bfda428c29`.
No amount or later term enters the output. No portfolio, trading
input or admission changed. No holdout use.
