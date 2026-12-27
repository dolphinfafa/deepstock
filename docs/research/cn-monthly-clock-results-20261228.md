# C1 market date, provider time and acquisition time

December 28, 2026 in China. The original server archive
identifies all **540 exact versions** for the 108 development
month-ends. It records their local acquisition on December
24 and 25, 2026 in China. It cannot establish that historical
users had those fields by 15:00 on the original day or by the
next opening. No late historical delivery is established
either. Keep this question independent of the [581 input
observations](cn-monthly-field-uses-results-20261228.md).

## Three dates serve different purposes

The [registered C1 signal](../../config/cn_monthly_c1_v1.json)
uses the economic close at 15:00 Asia/Shanghai. All five
request types identify a trading date. The closing price
and activity refer to market events, while dissemination
and actual receipt can occur later. The provider currently
describes updates from 15:00 to 16:00 for [daily bars](https://tushare.pro/document/2?doc_id=27)
and 15:00 to 17:00 for [daily indicators](https://tushare.pro/document/2?doc_id=32).
These general service windows are neither historical
guarantees nor evidence of an exact delivery instant.

Following the [clock check](cn-monthly-clock-plan-20261228.md),
verify exchange sessions, request bounds, manifest and version
identities, restricted raw bytes, original response digests
and the recorded UTC time. Convert to local time with offset
awareness. For each cutoff use the next common exchange date,
without reading that day's price. The second boundary below is
09:30 that day. It only measures the interval.

| Source | Receipts | Recorded by historical close | Recorded after close and before next opening | Recorded at opening or later |
| --- | ---: | ---: | ---: | ---: |
| Daily bars | 108 | 0 | 0 | 108 |
| Daily indicators | 108 | 0 | 0 | 108 |
| Adjustments | 108 | 0 | 0 | 108 |
| Limit prices | 108 | 0 | 0 | 108 |
| Suspensions | 108 | 0 | 0 | 108 |

The [original archive writer](../../src/deepstock/data/cn_panel.py)
records the saved file's modification time on registration.
No historical delivery timestamp is present in the requested
fields. An empty optional suspension result remains a receipt.
The window is December 2011 through November 2020. The file
times cannot determine whether an economic close could have
been reconstructed by the historical decision deadline.

Keep the frozen rule, strict prior dates for announcements,
and original admission failure. Separate proof of the closing
snapshot from proof of actual first receipt. For further
verification retain any earlier timestamped immutable
snapshots with exact as-published content. A demonstration
of present delivery cannot be extrapolated to historical
years. No change to the registered cutoff or to the strategy.

## Existing backup permission

Under the [paired plan](cn-backup-fields-plan-20261228.md)
and [fixed request bounds](cn-backup-requests-20261228.md),
85 of the 367 pairs were in the selected range, comprising
170 proposed lookups. The first response from the
[backup table](https://tushare.pro/document/2?doc_id=255)
was HTTP 200 with a provider permission denial, code 40203,
and no data. The server made one request. The other 169
were not sent. The retained local stop is terminal for this
endpoint. Preserve the 223-byte body as private evidence.
No retry, purchase, additional entitlement, trial or account
action. This says nothing about other endpoint permissions.
The [premarket table](https://tushare.pro/document/2?doc_id=329)
has a later start in 2024 and was excluded.

## Replay

Conda deepstock on the server. These commands read the
original clocks and refusal offline. They do not retrieve
provider data, inspect sealed years or produce forecasts.

```bash
python -B -m scripts.report_cn_cutoff_receipts --save
python -B -m scripts.cn_backup_inventory --save
python -B -m scripts.report_cn_backup_denial --save
```

| Evidence | SHA-256 |
| --- | --- |
| [Receipt clocks](../../scripts/report_cn_cutoff_receipts.py) | `9ef13eeae7b52ec16911d348d84b30a7148d23146a9f2afb2ed7d06a4f42ccd5` |
| [Fixed questions](../../scripts/cn_backup_inventory.py) | `0ce67f2691869c20fae3680473a9701e520086587643a06876f0f3032f75b6a1` |
| [Denial](../../scripts/report_cn_backup_denial.py) | `6cc5a086f17563b830a067d4055836e78d2ae0050b56528dc1901052070163cb` |
