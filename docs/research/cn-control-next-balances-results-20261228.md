# Fiscal balances, placements and release events in the next periods

December 28, 2026 in China. [Plan](cn-control-next-balances-plan-20261228.md)
and [adjacent receipts](cn-control-next-periods-results-20261228.md).
Physical pages count from one. Both readers agree on
the tested quantities. Of 81 rows, 74 agree in every
cell. Three tables have an explicit page unit marker.
Keep remaining labels and unit caveats individually.
28 movement checks agree, three lack subtotals, two
dashes accompany an unchanged amount and two aggregate
changes are blank. Component changes are separate.

| Code | CNINFO file | Page | Published | Subject |
| --- | ---: | --- | --- | --- |
| 002357 | 62973393 | 22 | 2013-08-22 | H1 2013 |
| 002358 | 63013805 | 32 | 2013-08-29 | H1 2013 |
| 002358 | 63050153 | 18 | 2013-09-05 | Placement |
| 002358 | 63050154 | 15 | 2013-09-05 | Placement |
| 002357 | 63617078 | 38 | 2014-02-28 | FY 2013 |
| 002358 | 63846694 | 39 | 2014-04-16 | FY 2013 |
| 002563 | 1200890800 | 2 and 3 | 2015-04-23 | Distribution |
| 002564 | 1202033982 | 43 | 2016-03-10 | FY 2015 |
| 002564 | 1202210897 | 3 and 4 | 2016-04-21 | Release |

## Checks across tables

- The two placements list September 12, 2013. Both
  tables have open outer sides. Using the horizontal
  rule extents for those sides preserves the row names
  and closing ratios. Both tables show the increase
  entirely in restricted shares. Unrestricted shares
  are unchanged. All 224 paired rates for 002358
  fit both the earlier February and fiscal evidence.
- The 002563 distribution doubles each aggregate class
  on April 30. Restricted amounts coincide with the
  locked management subrow before and after. The two
  endpoints jointly explain 107 positive dates from
  April 23 through September 24, 2015. Neither explains
  either earlier interval of disagreement.
- In the 002564 release with listing on April 25, 2016
  the aggregate restricted change is blank. Separate
  changes include a rise in locked management shares.
  Require that the subcategories sum on both sides
  and the net reduction equals the unrestricted gain.
  The separate FY 2015 closing matches the second rate
  on December 31, 2015. Keep its publication on March 10.
- For 002357 the two fiscal openings agree. The second
  rate matches the June closing on 38 positive days from
  July 1 until the day before August 22 and the December
  closing on December 31. The first 26 January and February
  observations match those fiscal openings. The earlier
  annual filing and release require a separate chronology
  check.

Reopening the [two February announcements](cn-paired-share-releases-results-20261228.md)
gives 11 documents and 22 endpoints in this step. The
002357 pair includes a conditional calculation from
an earlier capitalization. Do not treat it as a direct
measurement of the two February balances. Use separate
issuer identifiers for every comparison and reproduce
the prior 002564 tests using the original namespace.
Carry forward all differences to the
[full release comparison](cn-control-release-bases-results-20261228.md).

## Receipts

Run the two modules respectively on the quantitative
computer and the server in Conda deepstock with `--save`.
No download or change to C1.

- `scripts/cn_control_next_balances.py`
  `1a2ea4656b96022df9fcd9535622f7f0da53e8a579763d1c64e9a83cf61dfa23`
- `scripts/report_cn_control_next_balances.py`
  `2e8deacd8ac0fed4809dbf32877df313f4c4ab1dc416c48d6f409d31e595413b`
