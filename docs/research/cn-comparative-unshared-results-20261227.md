# C1 income statements for all 2,061 missing shared columns

December 27, 2026. The [physical statement check](cn-comparative-unshared-plan-20261227.md)
adds documentary support for **872 issuer-months**, including
**19 of the 309** sign reversals. All 19 lack an explicit
before-adjustment amount on the later statement. The evidence
supports a comparison of published versions. It does not tell
us to backfill a revised number or which version was delivered
by a supplier at the cutoff. Keep C1 closed.

## Trace every failed document

The [initial population](cn-comparative-fields-results-20261227.md)
had 12,141 reports. The 2,061 without a shared column include
three incomplete originals and 492 other reports without an
agreed interval. The 1,566 with agreed intervals gave 3,289
physical pages. Both readers saw text on 3,288 pages. Preserve
the empty page. Replaying the new check with a separate
preparer field reproduced every earlier reading, including
every failure.

| Scope | Checked | Both readers agree | Preparer printed | Second reading SHA-256 |
| --- | ---: | ---: | ---: | --- |
| server | 23 | 6 | 4 | `697c9ea8e7ae6545df32a4ebc6a999f505f72f347576a06b19e6e72c1715eced` |
| previous | 47 | 14 | 11 | `c476dc5fed2c89bd485a47718749e2e5faecc06245100c1470efe1ce1c425039` |
| large | 0 | 0 | 0 | `d55619482e14fc1f35c1144b38ebc7db9b8acce2940d9b4b3c25dd9125548524` |
| additional | 1496 | 305 | 198 | `c33e44e787ecdbc5c4ab6a05c5d33a4d92be47da017e754b1381543fd07557bd` |

The following primary results are disjoint. The two engines
can disagree about an individual reason. No failure was
converted to a reported zero.

| Physical result | Documents |
| --- | ---: |
| Both agree on period, header, positions, signs and arithmetic | 325 |
| Scaled unit flag | 293 |
| Fiscal period unresolved | 246 |
| No qualifying sales row | 159 |
| Readers differ on status | 105 |
| Missing total, parent or minority allocation | 85, 15, 48 |
| Currency unresolved | 71 |
| Row order unresolved | 65 |
| No heading, multiple headings or other scope | 61, 37, 7 |
| Column header unresolved | 47 |
| Different physical positions | 1 |
| Unreconciled printed allocation | 1 |

The 325 matches include 22 single-page, 250 two-page
and 53 three-page readings. In September, both cumulative
columns and both stand-alone quarters must reconcile. The
first two columns never contribute to trailing income.
For a December filing only the current year may be added.
The other column is necessary for the accounting check.

Of those 325, 34 fail the earlier controls. By first failure,
seven lack direct identity, eight have another reading or
an adjustment, eight have a version warning, four already
have other column evidence and seven fail the quarter check.
The objections overlap. All three preparer disagreements
also fail identity. Twelve have another reading or adjustment.
Of the 65 annuals, 42 lack quarter evidence, 15 have a shared
matching sum, seven have incomplete support and one has a
different sum. All eight with partial or different totals
remain out, including one with another earlier veto. For
601999 FY2019 the annual and quarterly readings warrant
separate review. No balancing quarter was created.

This leaves 291 direct reports, 86 March, 37 June, 117
September and 51 annual. Of those, 202 also identify the
preparer on the statement. An earlier [September check](cn-comparative-leads-results-20261227.md)
already supported 21 of the 291. All 21 pairs agree exactly.
The other 270 reports have no such overlap. These are counts
of reports before comparing supplied amounts.

## Change only these statement positions

Reconstruct each [original decision](cn-comparative-fields-results-20261227.md)
from the registered keys, including the distinct original
interim, annual, current interim and comparison roles. For
1,310 histories touching a target, 1,298 have an exact-date
use. The 2,279 role uses on 287 reports agree with the
respective archived amount, including 195 earlier interim,
368 annual, 856 current and 860 comparative uses. Support
for a single component is insufficient to clear a month.

| Fixed population | Original | With statement check alone | Change |
| --- | ---: | ---: | ---: |
| Four roles at their dates, out of 17,432 | 7,334 | 8,206 | 872 |
| Including explicit before amount | 1,938 | 2,031 | 93 |
| Without explicit before amount | 5,396 | 6,175 | 779 |
| Single unmarked histories | 6,735 | 7,509 | 774 |
| Opposite trailing signs, out of 309 | 144 | 163 | 19 |
| Opposite with explicit before amount | 23 | 23 | 0 |
| Opposite on single unmarked histories | 133 | 146 | 13 |

There are no losses. The 872 gains span 232 period pairs
and 147 issuers. The 19 opposite gains are on six pairs for
six issuers, with 31 uses of six documents. Of those months
13 have a single unmarked version and six have multiple
versions. Keep the other 146 open. The 402 date gaps, 72
split days and 11 transition histories stay unsupported.
There are no new repeated annual readings. Do not add gains
from the September, issuer or title experiments to these
counts. The arithmetic comparison is retrospective. There is
no ranking, performance result or change to input dates.

## Reproduction

Use Conda `deepstock` on the original hosts. Run
`scripts.report_cn_unshared_income` with the scope and
`--folder` for its private pages. Verify the four second
reading receipts above with `scripts.report_cn_income_controls`,
then use `scripts.report_cn_income_months` on the server.
No new filing download is needed. All three commands accept
`--save` for content-addressed research records only.

- Source controls `f75d59dae74bccae7209f68a645a52f53e833780783d2e3dc1af5b5e59b9cde7`
- Dated changes `9852952330ce019e42e7b3bb14bd26d4000c240fb2fb1cc2f406ca8679d25a7b`
- Full comparison `22e94e2b8aa2c0341378432e384812f9fe5533ea809ea1f2ba7b6166b5018eb7`
