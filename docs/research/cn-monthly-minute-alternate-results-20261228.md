# The historical 000043.SZ file covers all six missing dates

December 28, 2026 in China. The [older-code pilot](cn-monthly-minute-alternate-plan-20261228.md)
found the missing January 31, 2012 activity date. The
[previous source](cn-monthly-minute-source-results-20261228.md)
remains missing on this identifier. Counting the sources
separately, at least one now supplies minute activity on
every one of the 307 disputed dates. Only the original
213 pass the original complete grid and exact total test.

## Identifier and quantity

The first repository has no 000043.SZ file. Its metadata
for 001914.SZ begins December 16, 2019 and marks the six
2012 dates as lacking minutes. The [second file](https://huggingface.co/datasets/adrianteller8838/StockChina-Minute/blob/dc0aab6652a63cd1a6e3997b988663175b476428/000043.XSHE.csv)
explicitly identifies the historical security. No current
code was substituted. The [repository description](https://huggingface.co/datasets/adrianteller8838/StockChina-Minute/blob/dc0aab6652a63cd1a6e3997b988663175b476428/README.md)
states broader coverage, but its pinned catalog contains
1,450 Shenzhen CSV files and no Shanghai file. It declares
MIT licensing. The underlying providers, amount adjustment
and historical receipt time remain unverified.

| 2012 dates | Ordinary first positive | Following date first positive | Following date positive labels |
| --- | --- | --- | ---: |
| January 30 and 31 | 09:31 | 10:31 | 178 |
| March 14 and 15 | 09:31 | 10:31 | 179 |
| October 22 and 23 | 09:31 | 10:31 | 179 |

All six have 240 observed time labels ending at 15:00,
no blank or fractional quantity, and no positive pause
flag. A zero pause flag on these delayed dates does not
establish continuous trading. Each ordinary day has 59
positive labels before 10:30. Each following day has
none. No raw total matches the primary daily quantity.
The second file supplies timing evidence only. Its
09:31 label cannot verify any 09:30 execution.

## Reproduction

The quantitative host checked the metadata, README and
the 90,862,548 bytes of the initial symbol file against
the immutable public listing. The date test preceded
parsing of the selected time, activity and pause fields.
Other periods, prices and adjustment factors were not
projected. Keep original files and receipt dates private.
For the pilot and [prespecified extension](cn-monthly-minute-paired-plan-20261228.md)
in Windows Conda deepstock, run
`python -B -m scripts.cn_monthly_minute_alternate --stage N --save`
for stages one, two and three. No new requests.

| Stage | Cumulative files | Days | Complete | Rows | Proof |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 1 | 6 | 6 | 1,440 | `77c64d6e465b966d8ce56e07ac299358587d307b8226612e65a186a8cbe18114` |
| 2 | 5 | 32 | 32 | 7,680 | `b3eeecc17ab399bc225136a3abd5236ecdadb8fd6e98ad066f36e5bed1b0d17a` |
| 3 | 45 | 227 | 227 | 54,480 | `6b880093ab79a39f821f7410f904333f98393f2f7d550e884f0054dee0afbb7d` |

The [server results](cn-monthly-minute-paired-results-20261228.md)
keep both clocks separate. Neither admission was changed.
