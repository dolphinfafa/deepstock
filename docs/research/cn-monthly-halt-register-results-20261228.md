# Trace all 307 monthly interruption questions on the original dates

December 28, 2026 in China. The [register](cn-monthly-halt-register-plan-20261228.md)
connects the same 204 historical securities, 307 dates
and 269 original controls to the 108 development cutoffs.
There are 288 separate issuer-months at 22 cutoffs.
Nineteen have two disputed dates. Preserve all six
slots, including the last four separately.

| Offset from month-end | Dates | First listings or other dates not mature at cutoff | Complete and exact | Complete difference | Partial | No symbol | Exact and first at or after 10:30 | Both the date and its ordinary control exact |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 35 | 4 | 29 | 5 | 0 | 1 | 27 | 24 |
| 1 | 31 | 0 | 22 | 1 | 8 | 0 | 17 | 20 |
| 2 | 113 | 4 | 65 | 11 | 37 | 0 | 57 | 57 |
| 3 | 55 | 4 | 44 | 6 | 5 | 0 | 41 | 38 |
| 4 | 42 | 4 | 33 | 4 | 5 | 0 | 26 | 25 |
| 5 | 31 | 3 | 20 | 5 | 6 | 0 | 19 | 18 |
| All | 307 | 19 | 213 | 32 | 61 | 1 | 187 | 182 |

Every one of the 31 first following dates meets the
age rule. Of all 307, 12 were not listed by the relevant
cutoff and seven were listed for less than 365 calendar
days. Thirteen observations are on the listing day itself.
The different listing and activity rules stay separate.
The [cross-check of the source keys](cn-monthly-source-intersections-results-20261228.md)
uses both the actual date and the preceding cutoff.

## Source evidence retained

- The original disputed flags are 282 quotes during
  untimed interruptions and 25 ambiguous halts.
  17 dates also have a band issue. Neither a band
  flag nor the presence of a quote identifies an opening.
- Of 67 without a prior precise interval, three have
  dated issuer-hour evidence. Of the remaining 64,
  [44 have an exact complete primary grid](cn-monthly-minute-volume-results-20261228.md).
  Seven of those start before 10:30, 17 at 10:30 and
  20 after. Distinguish the single absent identifier
  from the 15 partial days and four complete differences.
- The [alternate source](cn-monthly-minute-paired-results-20261228.md)
  has 62 monthly records, including 47 with a full
  exact primary day. At least one source provides
  some timing on all 307 dates. The [seconds review](cn-monthly-minute-seconds-results-20261228.md)
  covers every original positive interior question.
  [Both daily quantities](cn-monthly-minute-daily-results-20261228.md)
  agree on 306 dates. Preserve the original disagreements.

## Offline lookup

Run the following in server Conda deepstock. The second
command uses the historical 000043.SZ code and returns
the identity, date, offset, controls, evidence references
and clock fields. No price, portfolio or execution
authorization is provided. The lookup cannot save a
partial result.

```bash
python -B -m scripts.report_cn_monthly_halt_register --save
python -B -m scripts.report_cn_monthly_halt_register --symbol 000043.SZ --day 20120131
```

Proof `6d4d44f305e464f0ebd408c1b61ea8563268aae46268904db720bd15d6557c7d`.
