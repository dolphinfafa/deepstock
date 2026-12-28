# A document before month end can still be later than the trading day

December 28, 2026 in China. The [two clocks](cn-monthly-document-dates-plan-20261228.md)
differ for 1,857 of 4,046 uses of the 357 additional
turnover differences in 79 normal quoted issuer-months.
**21 of 79** have at least one use with no matching amount
strictly before cutoff. The other 58 each have earlier
numerical references for all their uses. A numerical match
does not establish the share class, effective date, provider
receipt or the availability of this comparison in production.

| Earliest known matching reference | Observations | Long uses | Short uses | At cutoff |
| --- | ---: | ---: | ---: | ---: |
| Before observation | 124 | 1,530 | 125 | 6 |
| After observation, before cutoff |  | 1,857 | 27 | 0 |
| On cutoff |  | 1 | 0 | 0 |
| After cutoff |  | 294 | 165 | 11 |
| All later than observation | 189 | 2,152 | 192 | 11 |
| No match | 44 | 364 | 35 | 2 |
| Total | 357 | 4,046 | 352 | 19 |

The three subrows of the later group overlap by date. A
document can move from later to earlier across successive
cutoffs. The single use on the cutoff date is the 002357
December 31, 2013 comparison on February 28, 2014. No
publication on a trading observation itself. Require
strictly earlier dates even for an end-of-day comparison.

| Issuer | Earliest printed or combined evidence by date and count |
| --- | --- |
| 002357 | 2013-03-09 (113), 2013-08-22 (38), 2014-02-28 (1) |
| 002563 | 2014-03-10 (24), 2014-04-16 (28) |
| 002564 | 2014-04-19 (43), 2015-04-22 (65), 2016-03-10 (1), unresolved (44) |

The [March revision](cn-control-pre-release-results-20261228.md)
is preserved alongside prior versions. Keep its pre-release
qualification and the conditional 002357 transfer. The 44
with no match all belong to 002564. The 12 single-day uses
of these added questions all have an intervening publication,
one for each of two year-end dates. This is a statement about
those dates only.

| Scope | Width | Distinct months | Uses | At least one missing before cutoff | All references intervening |
| --- | ---: | ---: | ---: | ---: | ---: |
| All affected | 250 | 85 | 4,396 | 25 | 23 |
| All affected | 20 | 24 | 360 | 14 | 2 |
| Normal quoted | 250 | 79 | 4,046 | 21 | 21 |
| Normal quoted | 20 | 23 | 352 | 13 | 2 |
| Both groups at cutoff | 1 | 19 | 19 | 13 | 0 |

Other mixed windows can have several types of evidence.
No original flag or eligibility has been cleared. Run on
the server with Conda deepstock after the March revision.
`python -B -m scripts.report_cn_monthly_document_dates --save`.
SHA-256 `2abc8bdd039a76d761ac3b68dea22f5301eed6f813fb915e3f22a2c657809748`.
