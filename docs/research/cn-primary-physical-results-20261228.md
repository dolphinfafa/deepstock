# Physical columns in C1 primary reports

December 28, 2026 in China. The [21 outstanding originals](cn-primary-physical-plan-20261228.md)
supply **16** additional statement readings. These cover 51
stamped term uses and five appearances on other dates. All
51 agree to the fen at the stated publication. The 679 cases
now contain 641 with all three amounts, up from 606.
The other five files account for 27 stamped uses and remain
outside this result. See the [scan check](cn-primary-scan-plan-20261228.md).

## Identify the field before consulting an amount

Reopen the 21 files and five controls and require the two
original text digests, public date and actual period. Locate
every new statement by its ownership heading, unit, cumulative
period and physical column. Recheck both native readings where
available. For the two 000511 forms and 600425 use PDFium and
the Poppler layout rendering. Keep both readings of a single
location as one physical cell. The column selection does not
search for an expected number. The work is retrospective and
benefits from earlier examination of these reports.

| Issuer | Original reports | Statement location and direction |
| --- | ---: | --- |
| 000511 | 2 | 2010 and 2011 Q3, pages 8-9, first consolidated column |
| 600111 | 2 | 2010 and 2011 Q3, page 8, January through September under consolidated |
| 000155 | 6 | 2011-12 Q1, half-year and 2011 Q3, including the second 2011 half-year version. Verify the repeated heading and ownership order. |
| 002240 | 2 | 2011 half-year, page 26, leftmost consolidated cell with separate parent columns |
| 600425 | 1 | 2012 annual, page 53, current amount |
| 002132 | 1 | Revised 2014 Q3, pages 17-19, first cumulative cell |
| 600318 | 2 | 2015 and 2016 Q3, page 15, third column for year to date |

For 600318 in 2015 the first quarterly field has interrupted
digits. Leave those digits unassigned. The separate 2015
cumulative amount is intact in both readers and at the expected
physical cell. Do not infer amounts in blank parent columns.
For 000155 and 002240 the narrower rows require the original
physical coordinates and the unambiguous first consolidated
column.

## Controls and differences

- For [600425](https://static.cninfo.com.cn/finalpage/2013-04-11/62345174.PDF#page=7)
  the first financial table ends with a unit of ten thousand
  yuan. Another table uses yuan. Use physical coordinates
  for the current year, the first ownership amount and both
  footers. Compare the rounded summary at CNY 100 precision.
  It agrees with the [consolidated amount](https://static.cninfo.com.cn/finalpage/2013-04-11/62345174.PDF#page=53)
  at that precision. Both consolidated allocation sums balance.
  Only the consolidated statement supplies a fen reading.
- For [600054](https://static.cninfo.com.cn/finalpage/2012-04-26/60913307.PDF#page=3)
  the Q1 and cumulative summary positions coincide. The
  [consolidated figure](https://static.cninfo.com.cn/finalpage/2012-04-26/60913307.PDF#page=11)
  differs by CNY 20 without a sign reversal. Both readings
  reproduce the discrepancy. Keep it open.
- Re-read both 002247 Q1 and both 002781 Q3 2019 versions.
  Each independently agrees with the earlier position for
  that particular publication. An additional change in
  [002132](cn-002132-versions-plan-20261228.md) concerns the
  March 2015 cutoff. The original October 28, 2014 amount
  differs from the March 23, 2015 revision. Do not move
  a later publication back to the original report date.

## Counts before the additional identity review

Of 2,037 uses, 1,999 agree, 27 lack a complete reading and 11
have no full report at the exact date. There are 485 matching
keys among 495 different keys. The 35 newly complete cases
involve 26 identity questions, five other field cautions and
four that pass the listed tests. Fifteen months have different
amounts across visible releases. Preserve the previously
disputed 600054 case in its own class, even where one figure
matches. The [combined evidence](cn-primary-evidence-results-20261228.md)
separates numerical readings and issuer evidence.

In Conda deepstock, run the [fixed positions](../../scripts/cn_primary_locations.py)
and [reconciliation](../../scripts/report_cn_primary_positions.py)
on the development server. No new OCR or publication request.

```bash
python -B -m scripts.report_cn_primary_positions --save
```

Evidence SHA-256
`53436f626866436417b2038467291d714538584ff328c8d146ff1866c74a9b45`.
