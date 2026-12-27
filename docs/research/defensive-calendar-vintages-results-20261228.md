# Defensive ETF monthly targets across the original files

December 28, 2026 in China. **Nineteen of the 28 daily plans
linked to an original export differ from the carried monthly
target even on that very export.** Across those exports there
are some differences in the adjusted close history. None changes
the monthly decisions in this test. This supports the earlier
[calendar diagnosis](defensive-attribution-20261225.md#calendar-and-extension-check).
Preserve the daily observations and the monthly evaluation as
separate evidence.

## Two different checks

Follow the [offline plan](defensive-calendar-vintages-plan-20261228.md).
Use the frozen December 24 archive for the first comparison.
Use the original export and the exact same session range in
that archive for the second. Confirm every date, symbol, hash,
original plan and clock. The original allocation function sees
history through that session only. The next XNYS trading date
is used solely to determine the month boundary.

| Check | Comparisons | Changes |
| --- | ---: | ---: |
| Scheduled targets within 82 growing prefixes | 201 | 0 |
| Including intervening days carried from the last month-end | 3,403 | 0 |
| Earlier data dates across 28 original exports | 154,770 | 143,651 |
| Scheduled targets using those 28 original exports | 80 | 0 |
| Including intervening dates on these exports | 1,386 | 0 |

Counts include repeated uses of a date across different files
or prefixes. In the third row a difference is any nonidentical
adjusted close in the row. Of 28 exports, 26 have price
differences beyond a relative and absolute tolerance of
`1e-10`, including evidence of changes within the observation
range. Targets agree within the stated tolerance. This test does
not establish why price history changed or its effect on returns.

## Observation limits

From August 31 through December 24, 2026 there are 82 exchange
sessions, 48 distinct daily observations and 34 missing dates.
Of 48, 46 fall within the current clock. All 28 with linked
versions are timely. In the full 48, 21 daily endpoints differ
from their monthly rows. The 19 discrepancies within the 28
linked plans are the same regardless of the source version.

There are four scheduled month-ends. Three have observations and
all three agree with the scheduled target. Only October 30 has
both a timely plan and a linked source. November 30 is absent.
The December 24 endpoint also happens to agree. No retrospective
row replaces a missing observation or certifies deliverability.
The three negative windows, trailing Sharpe below 0.50 and risk
review remain unresolved. No investment or scheduling changes.

## Reproduction

Run the [reader](../../scripts/report_defensive_calendar_vintages.py)
in Conda deepstock offline on the quantitative computer. The
session stops at the frozen date even if later plans exist.

```bash
python -B -m scripts.report_defensive_calendar_vintages
```

The aggregate result has SHA-256
`f17c8c13002204bfef40c82e46123ff5b3b8c56116bf67bdb5875de70b32d853`.
This report writes no observation, recommendation or target.
