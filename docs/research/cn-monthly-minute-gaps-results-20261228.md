# Location of the 61 missing Shanghai minute labels

December 28, 2026 in China. The [fixed checks](cn-monthly-minute-gaps-plan-20261228.md)
reopened the entire [first source](cn-monthly-minute-source-results-20261228.md)
and preserved its earlier checksums. Every incomplete date
omitted exactly one label immediately before the first
observed positive volume. No gap is at 09:30 or 10:30.
No ordinary date has a missing label on an available file.

| Original group | Dates | Full, equal | Full, unequal | Missing 10:31 | Missing 10:32 | No file |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Priority dates | 66 | 51 | 6 | 8 | 0 | 1 |
| Sessions two to five | 241 | 162 | 26 | 51 | 2 | 0 |
| All monthly | 307 | 213 | 32 | 59 | 2 | 1 |
| Ordinary pairs | 269 | 256 | 12 | 0 | 0 | 1 |
| Other dates | 1,276 | 1,173 | 90 | 9 | 0 | 4 |
| All | 1,852 | 1,642 | 134 | 68 | 2 | 6 |

The 61 monthly gaps on 60 Shanghai issuers comprise three
dates in March 2012 and 58 in August 2012. This is 61 of
163 selected monthly Shanghai dates and nine of 1,020
other Shanghai observations. No Shenzhen file has this
failure. Among the 61, 46 have the earlier 09:30 to 10:30
interval and 15 have no precise calendar interval. Two
have separate issuer-hour evidence. No gap occurs after
the first positive stamp. The selected population is
enriched in trading interruptions.

Across all 1,846 observed dates, adding or subtracting
the actual size of the first positive, final positive
or 09:30 print produces zero additional matches. Zero
values are kept distinct from unobserved times. These
six counterfactuals neither reconstruct the missing bar
nor justify assigning zero volume. There are 204 observed
dates with inconsistent totals. The [second daily source](cn-monthly-minute-daily-results-20261228.md)
checks the 576 original monthly and paired dates separately.

Replay offline in Conda deepstock. On Windows use the
[isolated reader](cn-monthly-minute-source-results-20261228.md)
and `python -B -m scripts.cn_monthly_minute_gaps --save`.
After transferring the ten verification objects run
`python -B -m scripts.report_cn_monthly_minute_gaps --save`
on the server. No prices, raw volumes or source files
are included in the transfer.

- Windows result `c3ee6c8b1c987f702834ef9cc65db5315a4e4c0b37f5e757e6e5a5eef81ecf4c`
- Transfer index `67f26075b1d430607539501955c1df518dbb6e926bc7f4fe2aae13964f7ac4b2`
- Server review `4d5b09ebfd648ad87d2fd636aa42e1abf6c32d43e2c1325ee43a52a534d5e817`

Keep all original missing labels and every withheld open.
