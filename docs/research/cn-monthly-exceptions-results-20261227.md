# C1 input exceptions on one development calendar

December 27, 2026. Replaying the [fixed evidence](cn-monthly-exceptions-plan-20261227.md)
gave **20,949 issuer-months with at least one of six conditions**.
Of these 19,996 have one, 850 have two and 103 have three. Count
every issuer and cutoff once across 253,720 observations. These
are review flags. Their absence cannot establish data admission,
a valid factor value or a tradable security.

## Where the conditions overlap

| Condition at the cutoff | Observations | With no other listed condition |
| --- | ---: | ---: |
| Missing or incomplete earnings under types 1 and 5 | 240 | 207 |
| Different or unresolved type 4 comparative | 19,068 | 18,764 |
| Incomplete 250-session turnover history | 1,543 | 624 |
| Complete 250-session denominator equal to zero | 252 | 232 |
| Reported rate discrepancy in the historical windows | 145 | 132 |
| Calendar or status issue on the cutoff | 757 | 37 |

One period can support an already-reported amount while having
a different comparison printed the following year. Keep all
[504 sensitivity cases](cn-comparative-replay-results-20261227.md)
as diagnostics only. Among 19,068 comparisons, 273 also have
a missing rolling observation including 75 with a cutoff issue.
Another 18 overlap zero denominators and 13 overlap a disputed
reported rate. Of 240 incomplete calculations, 30 also have
missing windows, 29 have a cutoff issue, 28 have both, and two
have a zero long denominator.

The [rolling inputs](cn-turnover-window-results-20261227.md)
include 760 incomplete short histories, all with missing long
histories. Long gaps comprise 299 from listing age, 1,241 during
a suspension of listing and three with invalid indicators. Of
8,295 all-zero short windows, 8,020 have a positive complete
long history, 252 an all-zero long history and 23 an incomplete
one. The [date test](cn-turnover-alignment-results-20261227.md)
does not support shifting a rate to a neighboring session.

## Independent checks

Rebuild the [release register](cn-dated-repairs-results-20261227.md)
and check its keys against the separate SQL and daily calendars.
The 8,411 exceptional histories include 3,058 with a separate
documentary total. The original arithmetic is still incomplete
for 97 of the 3,058. Of 120 documented observations with at least
one of the listed conditions, 45 have a window gap and 46 a
calendar issue. Do not add 3,058 to 253,480. The other 2,961
already have computable totals.

The [two-sided report review](cn-preceding-comparison-results-20261227.md)
covers 2,487 changes in fiscal period. Twelve of 1,080 clear
later histories have other data issues. Of the 760 clear on
both sides, eight have disputed rates and none of the 115 clear
sign changes have another listed issue. The accounting outcome
remains dependent on the selected period.

Preserve the [calendar controls](cn-joint-coverage-results-20261227.md)
outside the cutoff. There are 16,798 sparse records on the
following five sessions including halts, known opening delays and
eight cessations. Of 973 with a calendar issue, 720 have one at
the cutoff and 735 have at least one of the six conditions.
Later days never add or remove a cutoff flag.

## Offline use

Run on the archive server in the deepstock Conda environment.
The source replay reads the development archive. Later lookups
read the verified registers and preserve the historical code
and continuous identity. Daily history detail is sparse. An
empty window field means no registered window exception.
An empty list of issues does not authorize any action.

```bash
python -B -m scripts.cn_monthly_exception_sources --save
python -B -m scripts.report_cn_comparative_replay --save
python -B -m scripts.cn_monthly_exceptions --save
python -B -m scripts.cn_monthly_exceptions --symbol 000022.SZ --cutoff 20180531 --following
python -B -m scripts.cn_monthly_exceptions --symbol 600090.SH --cutoff 20200630
```

The first example retains the earlier exchange code, a documentary
calculation, incomplete source arithmetic and separately a subsequent
halt. The second retains an annual report published on the cutoff,
a missing calculation and a status issue. Timing checks also covered
001896.SZ on May 31, 2018, 000408.SZ on September 30, 2019 and
000760.SZ on May 29, 2020. All five cutoff responses remained
identical when the subsequent fields were requested separately.

| Evidence | SHA-256 |
| --- | --- |
| Original registers and both calendars | `ff00992946ec6a701a412125a29df3ccb67ec5faad67aa6589ed9185ea145f11` |
| Cutoff only | `fad921e0ae25edd23481555f0964e9b72a7d92ed1dc0b3e52b4e31c229988890` |
| Admission-independent subsequent status | `88e0a55b8e19e80a5f9350e67ff700e2453be37a76f32f0da1c073addb1a1869` |
| Issuer and cutoff classifications | `a7d2d87eb9e8105ce1389b0808baf7082e500874b03c1f1aa5d7c5be01dca32c` |
| Joint summary | `0cb55ce6d1946f6111cf8d09dc00e3c9d6f60112c8425e4b898078fba3d1e6fa` |

No eligibility, factor value, ranking, return, sealed observation
or admission change was generated.
