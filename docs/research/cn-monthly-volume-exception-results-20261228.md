# Whole lots do not distinguish the 000751.SZ daily totals

December 28, 2026 in China. [Fixed unit check](cn-monthly-volume-exception-plan-20261228.md)
on August 6, 2014, the only disagreement among
[576 daily observations](cn-monthly-minute-daily-results-20261228.md).
The Tushare daily observation is eight shares below
BaoStock. All four quantities yield the same nearest
whole-lot presentation at the [public source](https://q.stock.sohu.com/cn/000751/lshq.shtml).
None fits whole-lot truncation. There are three distinct
underlying share counts. A display at that precision
cannot decide which one was correct.

| Quantity | Same as primary daily | Same as secondary daily | Nearest whole lot agrees |
| --- | --- | --- | --- |
| First daily | Yes | No | Yes |
| Second daily | No | Yes | Yes |
| First minute source | No | No | Yes |
| Alternate minute source | Yes | No | Yes |

The earlier calendar describes 09:52 to 10:53 and 10:54
to 14:57. The two minute grids first show activity at
09:30 and 09:31, end at 15:00, and record 24 and 23
positive labels before 10:30. Both show one interior label
in each interval. The [earlier comparison](cn-monthly-minute-paired-results-20261228.md)
retains both historical time conventions. This check
used no prices, retroactive symbol substitution or
new indicator. Keep the three distinct quantities.

Under Conda deepstock on Windows use the [pinned reader](cn-monthly-minute-source-results-20261228.md)
and `python -B -m scripts.cn_monthly_volume_exception --local --save`.
On the server after verification transfer run
`python -B -m scripts.cn_monthly_volume_exception --save`.

- Local comparison `753b3efd0de7fe052c7f29995dcdec3431285c98b89d758e65a68fa8332caa20`
- Server evidence `3a86256960ad9aa2b05dead7e8f96adfb2ed3927ed9b1fcf74f13ea427298271`
