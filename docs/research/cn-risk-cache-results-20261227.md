# C1 treatment flags in the retained quantitative cache

December 27, 2026 in China. **All eight mature month-end gaps stay
open.** On five dates there is no earlier change or same-day entry.
The other three have a same-day change to a special treatment flag.
The history contains dates and cannot establish availability by
the decision time.

Follow the [offline plan](cn-risk-cache-plan-20261227.md) after
verifying the original request, evidence, supervisor and the digest
of the quantitative host's existing post-run file. No additional
worker, login, API call, subscription or market-data transfer.
The [original four-day test](../../.agent/workflows/qmt-vip-data-evaluation.md#frozen-diagnostic-result)
remains separate. The read uses a second fixed sample of 1,475
historical codes, limited through December 31, 2020. The source
carries no earlier or same-day change on any of the 1,424
listing-day unknowns. The table below covers all 72 other dates.
The controls use the [three-session comparison](cn-status-results-20261227.md)
on the same historical symbol. A zero in the dated file is only a
zero flag. An empty record gives no assurance about ordinary status.

| Group | Secondary flags on adjacent sessions | Dates | Last strictly earlier change in cache | Change on date |
| --- | --- | ---: | --- | --- |
| Other | Normal throughout | 57 | 43 absent, 14 zero | None |
| Other | Warning starts next session | 1 | Absent | None |
| Other | Warning starts on date | 2 | One absent, one zero | One to `*ST` |
| Other | Warning throughout | 4 | Four `*ST` | One to ST |
| Mature month-end | Normal throughout | 5 | All absent | None |
| Mature month-end | Warning starts on date | 2 | Two zero | Two to `*ST` |
| Mature month-end | Warning throughout | 1 | One ST | One to `*ST` |

When the secondary series first reports a warning on the date,
three of four cache changes are on that date. The remaining
one occurs on the following exchange session. The single transition
to warning on the next session in the secondary series also has
a change on that next session. A calendar boundary and the time of
investor knowledge are different. These data cannot substantiate
historical receipt or a warning removal. Keep the earlier
[name-window evidence](cn-name-window-results-20261227.md) and
the unchanged failed input decision.

## Replay

Use the deepstock Conda environment on both hosts. On Linux run
`scripts.report_cn_risk_cache --prepare artifacts/research` as a
Python module. Pipe this fixed query directly into the same module
without options on the quantitative host. No raw market data or
licensed cache records are in the query or output. The labels for
groups 0 through 6 are the table rows in their printed order.

| Evidence | SHA-256 |
| --- | --- |
| Original 53-code request | `08361dc718e8ee450f15238abcae632dc089fbc364e459acf245ba03c98a26ec` |
| Offline control request | `2318a34bf950bd4b37bad6d6b0696c45ac2483b8a2edc9307d59f2e92fe9adb1` |
| Cache comparison | `256f21a189a6febcc8920b18d6412ced301562d18b7f37231c936f16d25ef1e0` |
