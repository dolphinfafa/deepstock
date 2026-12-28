# Detached C1 replay on 285 full sessions

December 28, 2026 in China. The original reader rejected
15 indicator records on these days. All 15 normalize in
the proposed copy. **All 118 withheld opens stay withheld.**
This [development test](cn-monthly-indicator-replay-plan-20261228.md)
contains 664,829 active security-days, including 621,299
quotes. It leaves the [admission decision](cn-monthly-coverage-20261225.md)
and live inputs as originally recorded.

| Applied or retained condition | Sessions | Difference after the existing join |
| --- | ---: | --- |
| Senma registration | 218 | Float capitalization only |
| Distribution and interim share units | 34 + 3 | Neither count is a normalized output |
| Exercise | 15 | Float and total capitalization and turnover become available |
| Publication day | 2 | Original indicators retained |
| Adjacent control dates | 12 | No application |
| July 4, 2014 internal suspension | 1 | No daily or indicator record, no filled price |

The 12 controls are the two dates before and after each
of the three contiguous discrepancy ranges. The distribution
and reclassification windows abut. The independent
[replay](../../scripts/report_cn_monthly_indicator_replay.py)
checks all five source tables, 3,086 symbol slots and 12
output fields per session before and after each proposed
change. It also reverses the input rows. Only the target
name differs. The sole change to daily accounting is one
fewer invalid indicator on each of 15 exercise sessions.
The original turnover percentage remains unchanged in
the [source copy](cn-monthly-indicator-reconstruction-results-20261228.md).
The exercise fixes an inconsistent total. The existing reader
then accepts three previously missing fields together.

Across all dates, 233 normalized float capitalizations,
15 total capitalizations and 15 turnover observations
differ. The 13 direct month-ends account for 12, one
and one respectively. No tradeability conclusion follows.
All original records, including the two publication-day
observations, are retained. Inputs from later disclosures
remain unavailable at earlier clocks.

Run `python -B -m scripts.report_cn_monthly_indicator_replay --save`
in Conda deepstock on the original server after the
private [reconstruction](cn-monthly-indicator-reconstruction-results-20261228.md).
The replay has SHA-256
`7a8dd330de722c199e8e434431ff1cb34188f918e206d0ed458a30c0d14b487d`.
No quote values or raw provider data leave the server.
