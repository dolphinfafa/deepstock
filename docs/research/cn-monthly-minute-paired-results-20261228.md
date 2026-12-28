# Two minute sources agree on broad timing while individual labels differ

December 28, 2026 in China. The [fixed Shenzhen comparison](cn-monthly-minute-paired-plan-20261228.md)
reopened 45 symbols and 227 selected development dates.
All 221 overlapping dates agree on whether positive
volume appears strictly before 10:30. Only 56 have the
same activity pattern on every common minute. No minute
offset was fitted. Use the broad comparison as evidence
about the first hour and retain the precision limitations.

## Timing and coverage

| Group | All | Both files | Same activity before 10:30 | Same first label | Same first after opening union | All 240 labels agree | All agree with opening union |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Selected monthly | 62 | 61 | 61 | 7 | 23 | 9 | 9 |
| Of which priority | 32 | 31 | 31 | 2 | 7 | 4 | 4 |
| Ordinary | 48 | 47 | 47 | 2 | 47 | 21 | 21 |
| Other dates | 117 | 113 | 113 | 9 | 65 | 26 | 26 |
| All | 227 | 221 | 221 | 18 | 135 | 56 | 56 |

- Both files have an identical last positive label in
  220 of 221 cases, including all 61 overlapping monthly
  cases. The 324 unequal labels include 84 at 10:30 and
  51 at 14:58. Combining a first-file 09:30 print with
  09:31 changes this count to 323. The earlier 241-label
  grid and the later 240-label grid are unchanged.
- On 36 monthly dates, the first source begins activity
  at 10:30 and the second at 10:31. The first source
  begins at 09:30 against 09:31 on 16 more. None
  of the 35 one-hour cases have a positive label before
  10:30 on either file. All 48 ordinary dates start at
  09:31 in the second file.
- Eleven selected monthly dates show literal interior
  activity on both clocks, including four that had
  previously failed the volume test. The two possible
  full-minute bins never both fit strictly inside an
  interruption on those dates. Keep endpoint uncertainty.

## Quantity checks

Only 17 of 227 additional file sums equal the original
daily amount, and 13 of the 221 equal the earlier minute
source. Among 62 monthly cases, five match the primary
day and four the second daily distributor. Of the 14
original full-grid differences in Shenzhen, only 000751.SZ
on August 6, 2014 matches the original day in the new
file. Its new sum differs from the other distributor
and from the first minute series. This check does not
establish raw share units or endorse a feed. The
[historical identifier](cn-monthly-minute-alternate-results-20261228.md)
supplies timing on six otherwise absent dates.

All 45 archived files totaled 3,923,733,943 bytes on
Windows. Only derived masks and checksums were shared.
After the original source and paired daily checks run
`python -B -m scripts.report_cn_monthly_minute_paired --save`
on the server under Conda deepstock. SHA-256
`171f5bbeba943850cca534b329729b0bdf2c4a677bd916acb049923c48ca5e06`. No new signal,
restored price, strategy admission, execution or holdout.
