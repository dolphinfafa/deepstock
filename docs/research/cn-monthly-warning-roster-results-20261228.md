# Daily warning roster access check stopped at the first request

December 28, 2026 in China. **No daily warning
rows were obtained.** The existing Tushare permission
returned HTTP 200 with provider code 40203 and no
data on the first date, April 26, 2013. The other
204 requests were never made. This is an access
result. It supplies no evidence about whether any
issuer was under a warning. No permission change,
retry, alternate account, purchase or new subscription.

## Scope before acquisition

The [fixed plan](cn-monthly-warning-roster-plan-20261228.md)
checked the earlier 72 non-listing cases, all their
neighboring days and the eight mature month-ends on
seven dates. Three sessions around each mature case
give 21 distinct dates. The first chosen date has two
cases. No matching prior query was found in the C1
archives. The [documented roster](https://tushare.pro/document/2?doc_id=397)
is a different endpoint from the denied backup
fields. The latter was not requested again. The
[underlying status evidence](cn-risk-publication-results-20261227.md)
remains unchanged.

## Recheck

The server stored the protected response and
registration locally. No response content, API key,
provider name table or historical position is in
this repository. The [verification module](../../scripts/report_cn_monthly_warning_roster.py)
has no network path. Under Conda deepstock run
`python -B -m scripts.report_cn_monthly_warning_roster --save`.
It checks the one request, the absence of additional
attempts, response hash, restriction, source and
capture times, local copy and the original sample.

| Scope | SHA-256 |
| --- | --- |
| 205 dates | `d332c31b6e06faeec96ba659423d3ff310ffd8c91edbc6bef90a66cc8e993f61` |
| Original attempt and response | `f920f275d06acef1f461a1a68348132303b134b9dea5a2cfcc9a8df0dc48fbcc` |
| Offline result | `04858d9ec4f335881a1331c7ef8a6dd33ca30e237c67cc7ac72c645dc8bc2d7d` |

No historical input, trading permission, outcome,
test family or sealed scope changed.
