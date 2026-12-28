# A 29-minute discrepancy hidden inside a multiple suspension

December 28, 2026 in China. **002703.SZ on November 2,
2012** has a third halt recorded at 13:42 in the daily
file. The [reproduced exchange announcements](https://q.stock.sohu.com/cn/002703/bw_1.shtml)
show starts at 09:30:04, 10:31:50 and **13:13:42**.
The [contemporary report](https://business.sohu.com/20121102/n356483388.shtml)
also gives the third start and a 14:57 resumption.
The [other calendar](https://data.eastmoney.com/stockcalendar/002703.html)
has 13:13. This agrees after dropping the seconds. A
literal 13:42:00 is 1,698 seconds later than the printed
event, or 29 minutes apart at minute resolution. A field
mix-up is possible. Its exact mechanism is unknown.

The [offline check](cn-monthly-halt-validation-plan-20261228.md)
preserves all three readings with an explicit alternative
to the archived entry. The session is a new listing in
sessions two through five after the cutoff. This finding
does not change a historical monthly opening.

## Separate the sources

| Original group | Days | Exact full sets | Different sets | Independent set but no complete input | Others |
| --- | ---: | ---: | ---: | ---: | ---: |
| Complete multiple | 47 | 40 | 1 | 0 | 6 |
| Single delay | 878 | 147 | 20 | 0 | 711 |
| Blank S | 2,011 | 0 | 0 | 1,646 | 365 |
| Blank S plus R | 52 | 0 | 0 | 41 | 11 |
| Open-ended | 2 | 0 | 0 | 1 | 1 |

Six of the 47 lack a verified identifier on the separate
calendar page. Of 878 single delays, 677 have no page in
this comparison and 201 fall within its coverage. For 32
of those 201 the identity was unverified, one page was
unavailable and one date missing. Controls are checked
against the external calendar only where available.
Provider agreement cannot rule out common upstream data.

- For 19 Shenzhen controls, the opening suspension ends
  at 11:30 in one record and 13:00 in the other. The
  [Shenzhen trading hours](https://www.szse.cn/disclosure/notice/t20060515_499577.html)
  and [2012 rules](https://docs.static.szse.cn/www/disclosure/notice/general/W020180328432730577292.pdf#page=4)
  place the midday break between those times. The two
  strings cover the same 120 morning minutes. Retain
  their different endpoints.
- For 600732.SH on June 6, 2017, one source gives a
  single span. The [first Shanghai notice](https://www.sse.com.cn/disclosure/announcement/general/c/c_20170606_4321448.shtml)
  confirms 09:30 to 10:00. The [subsequent report](https://www.nbd.com.cn/articles/2017-06-06/1114223.html)
  records the second interruption from 10:00 to 14:55.
  The minute sets coincide. A distinct resumption and
  second halt can still matter within the minute.

## Monthly review

All 307 earlier disputes matched the [archived register](cn-monthly-halt-register-results-20261228.md).
The ten first-listing band exceptions are separate from
the seven mature disputes carrying exemptions. Of eight
multiple records, six interval sets match, one differs
and 600385.SH lacks an identified calendar page. Six
minute grids agree with daily quantity and two differ.
No minute label lies strictly inside a recorded interval
under both boundary conventions. This cannot validate
the first trade or a fill. Eight of 241 monthly delayed
controls differ in formatting or segmentation, with no
difference in covered trading minutes.

The four [April 26 starts](cn-monthly-rule-boundaries-results-20261228.md)
were checked on all three dates. Three starts on the
two withheld records appear in this comparison. The
remaining start on 000672.SZ belongs to an observation
without an opening flag, outside the 2,990 records.

Use the [offline verifier](../../scripts/report_cn_monthly_halt_validation.py)
in server Conda deepstock after the [parsed inventory](cn-monthly-multiple-halts-results-20261228.md).
Keep all 2,990 original restrictions and both failed
coverage gates.

```bash
python -B -m scripts.report_cn_monthly_halt_validation --save
```

SHA-256 `56f594a2b76a0987310dd7c26e922ebf809a6d40ae5eed8f920aaaa6ca560023`.
