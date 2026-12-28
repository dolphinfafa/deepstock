# Minute coverage for all 46 Shanghai auction controls

December 28, 2026 in China. The [unchanged selection](cn-monthly-closing-minutes-plan-20261228.md)
covers February 21, March 18 and October 23 of 2020.
The Windows archive has complete activity grids on all
46 dates. These are volume diagnostics on a preselected
group of exceptions and controls. No price field was
projected from the new source.

## Receipts

- The [pinned archive](https://huggingface.co/datasets/neigezhu/china-a-share-1min-ohlcv/tree/ba589a11534825044fe5a6b84838f50ba8d8d188)
  contains 428,133,925 bytes across the 46 physical
  partitions. Verify the three earlier file hashes and
  reuse those files. Only 43 new originals were needed,
  totaling 398,637,571 bytes. No new account, paid quota,
  service or provider key. Common upstream data remain
  possible.
- The six pilot dates have 1,446 labels, with complete
  activity grids on all six. The complete set has
  11,086 labels. Only a single prespecified 2020
  session was selected per security. Retain the file
  checksums, actual collection times, schema, volume unit
  and the separate metadata receipts.
- All 46 have 241 distinct ordered labels ending at
  15:00. At 09:30, 33 have positive activity. No
  duplicates, gaps or unexpected labels. The final
  15:00 label has positive volume on all 46.

| Positive label | Cases | Controls | Total |
| --- | ---: | ---: | ---: |
| 14:55 | 22 | 23 | 45 |
| 14:56 | 22 | 22 | 44 |
| 14:57 | 22 | 23 | 45 |
| 14:58 | 4 | 6 | 10 |
| 14:59 | 0 | 0 | 0 |
| 15:00 | 23 | 23 | 46 |

A positive label in the [closing call period](https://www.sse.com.cn/aboutus/mediacenter/hotandd/c/c_20180806_4607055.shtml)
does not prove a transaction took place at that instant.
See the [exact aggregation checks](cn-monthly-verified-auction-results-20261228.md).
The ten 14:58 labels must not be silently moved, discarded
or assumed to belong to the call.

Replay on the quantitative computer in Conda deepstock
with the [isolated reader](cn-monthly-minute-source-results-20261228.md)
using `python -B -m scripts.cn_monthly_closing_minutes --stage N --save`
for N equal to one then two. The server received only
clock flags and hash comparisons.

- Pilot `0656e3ac2d83b83a694746f0dbdc40ad0d204662fd91df120ebbdfe079d108cc`
- All `e2d1e0b702b27d024a283d1003867b40eed3d12cdbed59dff20e2a26f7b2e5a1`
