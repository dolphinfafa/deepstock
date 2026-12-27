# C1 trailing arithmetic under the later comparative

December 27, 2026. **504 of 18,925 unambiguous differences would
reverse the sign of trailing profit if the subtracted amount alone
were replaced.** They cover 133 pairs, 92 companies and 99 monthly
cutoffs. No total moves to or from zero. The other 143 issuer-months
have no unique comparison and remain unresolved.

| Original versus comparative amount | Pairs | Months | Opposing trailing signs | Same trailing sign | Unresolved |
| --- | ---: | ---: | ---: | ---: | ---: |
| Opposing component signs | 409 | 1,493 | 195 | 1,298 | 0 |
| Other unique differences | 4,831 | 17,432 | 309 | 17,123 | 0 |
| Ambiguous comparative | 41 | 143 | 0 | 0 | 143 |
| Total | 5,281 | 19,068 | 504 | 18,421 | 143 |

The [fixed test](cn-comparative-replay-plan-20261227.md) reconstructs
all original terms and keeps dated type 4 information outside the
recorded amount. In integer fen the baseline equals the current
cumulative amount plus the intervening annual minus the original
prior cumulative amount. The change from using the later comparative
is exactly the original prior amount minus that comparative.
Compute both independently in memory. Retain just the categorical
result and references. Check the original arithmetic against the
independent SQL reconstruction and the 253,720 dated observation keys.

**Checking only the sign of the disputed component would miss 309
of the 504 changes.** The 309 observations span 82 pairs for 59
issuers and the other 195 span 51 pairs for 38 issuers. Five
issuers are in both groups. In the full set of 504, 476 already
had arithmetic under type 1 and 28 had a gap. All 504 have a
single dated prior version and a single dated current version.
The comparative day is the selected current day in every one.
Annual entries show a single day in 495 cases, repeated equal
amounts on different dates in seven and a revision in two.
Eleven have another release on the cutoff, which stays withheld.

Of the 504, 32 have another condition in the
[joint diagnostic](cn-monthly-exceptions-results-20261227.md).
There are 27 incomplete histories, six calendar issues already
included in the 27, and five zero denominators. No other listed
condition would draw attention to the remaining 472 observations.
A stable sign does not prove an amount is correct, nor is an
opposing sign evidence of misconduct or a trading opportunity.

The [original physical study](cn-prior-documents-results-20261227.md)
checked all 450 opposing or ambiguous pairs. The other 4,831 involve
1,260 companies and 11,543 company periods across 108 cutoffs.
The comparative predates the selected current report on 42 uses
and follows it on 30. The [separate inventory](cn-comparative-directory-plan-20261227.md)
therefore retains both dates. No sign or price screen determines
which companies to check.

Run `python -B -m scripts.report_cn_comparative_replay --save`
in the archive server's deepstock Conda environment after verifying
the source register. Two replays reproduced
`2c8bce373e1b176e5c6c62d9fc7d5de8d18649d406fa306a52095baabc47cc70`.
Both original admissions remain blocked. No provider amount was
overwritten, no factor created and no sealed dates examined.
