# Full C1 development replay with the proposed indicator copy

December 28, 2026 in China. The [unchanged
reader](../../src/deepstock/research/portfolio/adapters/cn.py)
rejects 15 daily indicators in the original and zero
in the detached research copy. All 2,990 withheld opening
observations remain withheld. The full development
replay reproduces the [285-session checks](cn-monthly-indicator-replay-results-20261228.md)
and their complete record hash. The other 2,389 sessions
have neither an application nor a changed field.

## Original coverage and proposed copy

The [full check](cn-monthly-indicator-development-plan-20261228.md)
includes the 2010 and 2011 warm-up. It streams 13,370
date and source combinations on the 2,674 exchange dates
through the end of 2020, with all 3,086 listing identities.
All raw inputs stay on the archive host. The second join
also reverses provider row order. Every normalized field
and control is compared before any outcome calculation.

| Security-days or diagnostic | Original | Detached copy |
| --- | ---: | ---: |
| Active | 6,313,226 | 6,313,226 |
| Quoted | 5,977,679 | 5,977,679 |
| Full trading halt | 306,632 | 306,632 |
| Other absence in original join | 28,915 | 28,915 |
| Quoted with untimed halt | 2,011 | 2,011 |
| Unclear halt timing | 101 | 101 |
| Explicit delay | 878 | 878 |
| Opening outside supplied band | 395 | 395 |
| Invalid indicator | 15 | 0 |

There are 270 daily proposals and two same-day
publications held back. Normalized differences comprise
233 float market values, 15 total market values and
15 turnover observations. These are exactly the
[previously reviewed fields](cn-monthly-indicator-reconstruction-results-20261228.md).
The 12 external controls and one internal suspension
are unchanged. There are 12,741 rows under an earlier
code and 10,324 matching alias pairs in each replay.
No code, activity status, split adjustment, opening,
close, limit, volume or traded amount changed.

[Original development and sealed coverage](cn-monthly-coverage-20261225.md)
remain blocked. Other evidence, clocks and contradictory
sources require separate review. This check includes no
sealed record, changed filter, return or trial. It cannot
prove a version was received by its historical cutoff.
The [monthly review](cn-monthly-indicator-use-results-20261228.md)
identifies which fields a calendar would read.

Run the [offline replay](../../scripts/report_cn_monthly_indicator_development.py)
on the original server in Conda deepstock after the
two private indicator records have been verified.
Use `python -B -m scripts.report_cn_monthly_indicator_development --save`.
The full report has SHA-256
`bc95b3123ae2ff2209b34f7d043c06630dd247b4e99ab94d83b29fef48fa2c5e`.
