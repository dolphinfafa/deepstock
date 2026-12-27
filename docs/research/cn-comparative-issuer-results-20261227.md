# C1 complete earlier issuer review

December 27, 2026. The [independent issuer check](cn-comparative-issuer-plan-20261227.md)
establishes 362 of 650 eligible earlier links for 299 issuers.
A stricter full report plus summary requirement on the same
earlier period gives 298 links for 273 issuers. **The original
7,334 supported months rise to 8,055 or 7,973 respectively.**
The findings concern public identity evidence only. No amount
was read from a cover and no issuer was inferred from a current
stock master. Neither supplement changes a production record.

## What was available

Of the 695 name-only reports in the [original statement review](cn-comparative-fields-results-20261227.md),
44 marked titles and one transition remain excluded. The 650
other reports span 456 issuers. An earlier report must precede
the subject's release and period. The time window starts no
earlier than 2010 and extends at most 550 days. The review
excluded 214 same-day directory uses. A previously identified
conflict remains a veto. Existing 2,032 links stayed fixed,
including 113 without a recent anchor and four transition
observations. The 1,346 with multiple earlier periods and
the zero links to multiple issuer codes are unchanged.

The 419 [public searches](https://www.cninfo.com.cn/) each
returned one directory page. Together with 614 earlier
receipts they complete all 285,649 company-days. The 2,100
selected cover paths include 145 reused readings, 25 more
on the server, 201 more from the earlier local holdings and
1,729 other URLs on the collection computer. A completed
directory does not guarantee an accessible document.

| Cover result for the 2,100 | Paths |
| --- | ---: |
| Direct | 1,897 |
| Name uncertain | 88 |
| Period uncertain | 47 |
| Name only | 38 |
| Conflict | 29 |
| Rejected at the file check | 1 |

The [000528 interim PDF](https://static.cninfo.com.cn/finalpage/2016-08-30/1202650497.PDF)
failed the original format check. At the separate observation
on December 27 at 11:43:38 UTC the response was HTTP 200 with
4,330,486 bytes, a PDF header at zero, the last EOF marker at
offset 3,039,756 and no valid ending under the original rule.
Its diagnostic SHA-256 was
`ff9b7df48b6678e7e3353f0e0f13400602daf4070502bf8d3de1c7b9376ba2d0`.
Do not infer the original payload from this second response.
The document was excluded. The 20170331 report released on
20170429 also had a directory warning, independent of this
file failure. All 1,374 preceding and 354 remaining original
receipts passed the same file checks. Their 2,177,100,479
bytes remain on the quantitative computer.

## Resolve identity before consulting the dated values

All 25 earlier supported subjects remain supported. Of the
remaining 337 new links, 328 had incomplete directories and
nine had missing covers. In total the 362 links use 1,183
distinct earlier direct sources. Of those links 298 use
a full report and summary for the same period, 62 use only
a summary and two use only a full report. Each uses a matching
printed code, legal name and historical organization on the
earlier document. There are 577 subjects with some supporting
evidence before the conflict checks.

The other 288 consist of 279 with conflicts, five with no
eligible prior period, three without a qualifying direct
reading and the one rejected cover. Of the 279, 184 have
directory warnings only, 72 have conflicts in cover evidence
only, and 23 have both. The rejected cover is counted apart.

| Eligible finding | All links | Paired covers only |
| --- | ---: | ---: |
| Complete earlier identity | 362 | 298 |
| Also supports signed current or annual amount | 316 | 266 |
| Also supports current and comparative together | 306 | 258 |
| Also has an explicit before amount | 7 | 5 |

## Replay against unchanged publication dates

| Fixed denominator | Original | All links | Paired covers only |
| --- | ---: | ---: | ---: |
| All four positions in 17,432 histories | 7,334 | 8,055 | 7,973 |
| With explicit before amount | 1,938 | 2,121 | 2,108 |
| Without explicit before amount | 5,396 | 5,934 | 5,865 |
| Single unmarked versions | 6,735 | 7,443 | 7,366 |
| Opposite trailing signs in 309 histories | 144 | 155 | 150 |
| Opposite with explicit before amount | 23 | 23 | 23 |
| Opposite with single unmarked versions | 133 | 144 | 139 |

The wider criterion touches 1,378 months with 1,675 uses of
360 files. It adds 721 months on 175 pairs for 164 issuers.
The stricter criterion touches 1,158 months with 1,272 uses
of 297 files. It adds 639 months on 158 pairs for 152 issuers.
Neither loses any prior support. Among the 309 sign differences,
the wider check touches 18 uses, all earlier interims. Sixteen
pass their signed position check. Eleven months on two pairs
for two issuers gain support across all four positions. Under
the stricter check six months on one pair for one issuer gain
that support. None has an explicit before-adjustment value
in the later report. No observation with a date gap, separate
current and comparison days or a transition gained support.

These are alternative comparisons with the same original
[dated decisions](cn-comparative-fields-results-20261227.md).
Keep the [independent statement positions](cn-comparative-unshared-results-20261227.md),
September and title experiments separate. Do not sum changes,
infer delivery dates or change original admissions, sealed
samples, ranks or returns.

## Offline reproduction

Use each original host's deepstock Conda environment and pinned
reader path. The quantitative computer checks the partial
receipt ledger and reads the primary and supplementary covers
with `scripts.capture_cn_issuer_remainder --read --save`.
On the server use the additional reading and ledger below
with `scripts.report_cn_issuer_sources --reading ... --receipt ... --save`.
Run `scripts.report_cn_issuer_months --source ... --save`
with the frozen issuer proof. Repeat with `--paired`.
Never schedule a second collection to rerun these commands.

| Evidence | Reading SHA-256 | Receipt SHA-256 |
| --- | --- | --- |
| server | `0ab8785de99b3748a4017a119f9c3e784cede5338c0d866e2676b85a5b8ba39c` | `284bb37d5de7a1bdcd7aa7e3f814e2d0fd8798b6df0aeb0e9ac7696e2327f642` |
| previous | `a0c1aef53a82b0ce28e2a7bb0caef82fc7a2816446ad9f8ba75fef963eb4002f` | `2940bcc592d37c64f167725a7e77dbe6efc2e9a158177f65049c22d839880817` |
| additional | `0c91dd7ef5d4256cacc4a130280737b47605db949444ec8a930454e22a160f2a` | `3eccaab7a513bceacba90001005f220a94a2df2dcd9b6d55f91fb2b685c5654e` |

- Frozen issuer proof `0ca6fb9adbd110ca15fbd7cb5f21f75d1c5376324047d8f6054ee4dbd616f8e8`
- All dated changes `950e6d1fa83de59c9250b05b41071b372f5354879f0cfe2a71222749fcb20d9c`
- All results `97b86ef0318274a0387ab6fb1f04072aa5cc9aa037412ee4885bb056703363b1`
- Paired dated changes `66a4c4abfc6f501e4fa8fe1d6bce001e1aa1142f2e5beedd8b8aba730b3c1fe2`
- Paired results `6b073ec200595ca5aec0146e56b258812ffbb9c64e4e71ac1f84306c4a2aa929`
