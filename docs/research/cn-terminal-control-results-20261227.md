# Effect of using later releases for earlier C1 periods

December 27, 2026. Assigning the last development version to the
same fiscal periods at earlier cutoffs would **change 5,736 trailing
totals and reverse the sign of 414** in the joined history. This is
the [deliberately invalid control](cn-terminal-control-plan-20261227.md).
It measures sensitivity to look-ahead in data construction. No
money amount, stock ranking, actual error rate or performance
conclusion follows.

## Independent reconstruction

The [SQL check](../../scripts/report_cn_terminal_control.py) opens
the archived release timeline again. It fixes the period and all
component roles from the historical cutoff, then chooses the last
release per period and source through December 2020. Sum the exact
integer fen only with all terms present. Compare signs strictly,
excluding zero. Type 4 never supplies a value. The check compares
all counts to the independent ordered [replay](cn-dated-repairs-results-20261227.md).
No later value or terminal table enters a dated identity.

| Classification | Original | Combined |
| --- | ---: | ---: |
| No later version and already complete | 247,213 | 246,812 |
| Later copy with the same terms | 0 | 914 |
| Changed terms offset exactly | 0 | 18 |
| Different complete total | 232 | 5,736 |
| Missing becomes computable | 4,818 | 166 |
| Still incomplete | 1,386 | 3 |
| No known period at the cutoff | 71 | 71 |
| Total | 253,720 | 253,720 |
| Of the different totals, strictly opposite signs | 20 | 414 |

The combined history encounters 6,834 later versions, of which
5,920 change at least one term. The 5,736 different sums span 443
issuers, 107 cutoffs and 1,110 distinct changes. Of these, 5,674
use versions only after the cutoff, 59 only on it and three both.
The 414 opposite signs represent 100 distinct changes for 62
issuers across 105 cutoffs. One is an equal-day case and 413 use
strictly later publications. A change can affect several successive
months. Never count the 414 observations as independent events.

## Where the differences enter

| Historical group in the combined source | Months | Different totals | Opposite signs | Missing becomes computable |
| --- | ---: | ---: | ---: | ---: |
| Complete in both, same period | 245,309 | 224 | 20 | 0 |
| Complete in both, advanced period | 2,099 | 1,346 | 135 | 0 |
| Added same period | 5,721 | 3,892 | 230 | 0 |
| Added advanced period | 351 | 274 | 29 | 0 |
| Persistent gap | 132 | 0 | 0 | 129 |
| New gap | 37 | 0 | 0 | 37 |
| No period | 71 | 0 | 0 | 0 |

These subgroups overlap the table. Among 3,694 primary proposals,
2,459 totals would change and 130 would cross zero. Even among
2,961 with a contemporaneous documentary sum, 2,003 would change
and 105 would cross zero. Of the 19,068 comparative warnings,
455 would change and 37 would cross zero. The comparative flag
alone cannot isolate the risk.

All 143 annual reports already known to be unavailable would appear
to fill a gap, including 27 on the cutoff and 116 later. The other
23 apparent fills come from the [26 previous-term cases](cn-residual-terms-results-20261227.md)
with separate public evidence. Three of those 26 stay incomplete
even with terminal source data. A dated independent filing must
stand on its own. The terminal version cannot establish what was
known earlier.

## Reproduction

After the two dated registers have been verified on the server,
run `python -B -m scripts.report_cn_terminal_control` inside the
deepstock Conda environment. The report digest is
`3fdec00fcb6539a7d1e0f50617530523549930a4444b638429bae57e4a595820`.
Temporary SQL data stays in memory. No new acquisition, changes to
historical data or strategy, prices, outcomes or holdout use.
