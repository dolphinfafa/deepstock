# Shenzhen code changes in the C1 input archive

The first independent, four-session development coverage audit identified
two codes absent from the current and delisted master. The following issuer
notices establish the continuity of each listed security and the exchange
date of the new code.

| Former code | Current master key | Effective session | Issuer notice |
| --- | --- | --- | --- |
| 000022.SZ | 001872.SZ | 2018-12-26 | [China Merchants Port Group](https://static.cninfo.com.cn/finalpage/2018-12-26/1205690369.PDF) |
| 000043.SZ | 001914.SZ | 2019-12-16 | [China Merchants Property Operation and Service](https://static.cninfo.com.cn/finalpage/2019-12-16/1207164397.PDF) |

At the three development checkpoints before the changes, each pair had
identical daily and basic fields apart from the code. Both price-band
records were present and identical for one pair. The other pair had only
the historical code's band. Neither old code had an independent adjustment
series in these checkpoints.

Keep the original captures unchanged. In the normalized join, use the
current master code as an opaque security key. Before the effective session,
use the former exchange code for any market-facing representation or
tie-break. Never infer a listing, an announcement or a suspension from an
alias. Reject inconsistent overlaps, duplicate records, a conflicting
master and use of obsolete codes after the transition. Re-audit all dates
and retain the earlier blocked reports. No additional discretionary mappings
or changes to the C1 selection policy are implied.
