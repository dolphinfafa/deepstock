# ARC and ADX prospective continuity, December 25, 2026

Keep the [original observation](../../.agent/workflows/adx-prospective.md)
running. Through December 24 there are two plans, one settled session and
no ADX switches in the current segment. This leaves at least 125 additional
settlements and four ADX switches before a human review. A new gap can
restart progress. This study cannot authorize any order.

## Recorded history

| Segment | First plan | Last plan | Prior gap in XNYS sessions | Plans | Settlements | ADX switches | ARC switches |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 2026-10-13 | 2026-10-13 | 0 | 1 | 0 | 0 | 0 |
| 2 | 2026-10-21 | 2026-11-02 | 5 | 9 | 8 | 0 | 1 |
| 3 | 2026-11-04 | 2026-11-04 | 1 | 1 | 0 | 0 | 0 |
| 4 | 2026-11-06 | 2026-11-10 | 1 | 3 | 2 | 0 | 0 |
| 5 | 2026-12-07 | 2026-12-11 | 17 | 5 | 4 | 1 | 0 |
| 6 | 2026-12-23 | 2026-12-24 | 7 | 2 | 1 | 0 | 0 |

All 21 plans map to distinct local capture manifests. Every consecutive
transition inside a segment has a settlement. The 15 settlements reconcile
all 45 controller accounts using the previous plan, the pinned price export
for the settlement, previous segment-local weights, turnover, 5 bp per side,
gross and net return, equity and high-water mark. Recorded routes lag the
prior signal as expected. Checks include the time of each plan relative to
the completed close and next open. No gap earns a return or switch.
Do not pool performance across segments.

## Five interruptions

The on-node task receipts were mapped to the last completed session at
task start. Multiple attempts for one session count once.

- The five missing closes between October 13 and October 21 have no matching
  ADX task receipt. The [October recovery](../../milestone/2026-10-22.md)
  documented interactive login constraints. Individual causes remain unknown.
- November 3 and 5 returned input blocks. Each retained capture has two
  unknown quote lifetimes. A failed attempt on October 30 was followed by
  a usable plan for that session. Count the actual missing session only.
- The 17 sessions between November 10 and December 7 and the seven between
  December 11 and December 23 returned `result_unavailable`. They have
  task evidence without a usable completion summary. The [December recovery](../../milestone/2026-12-24.md)
  documented the SDK early-exit hazard. The old receipts alone cannot
  establish that as the root cause of all 24 missing observations.

## Verification and next checks

The [offline audit](../../scripts/report_adx_continuity.py) opens both local
SQLite files read-only. It pins the ordered plan, settlement and incident
rows through December 24, including the earlier segments. It reads the
saved local manifests and the matched settlement exports without running
the SDK, rebuilding plans, contacting a broker or publishing data.

```sh
conda run -n deepstock python -m scripts.report_adx_continuity
```

- Historical rows SHA-256 `219cd3d63d5e484a51097b0ba68f8c1e53760383f75bc5138a9c4161f26c5530`
- Fixed policy SHA-256 `6d16ec01377b278044cd68fbf6d8721f7dedb221ffcb0e66290056eb1bd970a6`

Keep the original daily task and confirm the status, latest completed date,
input identity, registration acknowledgement and server summary together.
A holiday duplicate must preserve the ledger. A fresh close must advance
from an adjacent plan. A task exit code alone cannot verify either case.
