# Strict listing starts and exits match 28,910 absent quote dates

December 28, 2026 in China. The [separate listing
reader](../../src/deepstock/research/portfolio/adapters/cn_listing_events.py)
recognizes 28,903 of 28,915 absences using the fixed
issuer register, increasing to **28,910** with the
[four earlier statements](cn-monthly-warmup-issuers-results-20261228.md).
It leaves five observations without an earlier issuer
notice. No zero turnover, price or replacement bar
is inserted. Both [original admission reports](cn-monthly-coverage-20261225.md)
remain in force.

| Observation | All absences | Earlier issuer in fixed set | With pre-2010 issuer sources | Pending |
| --- | ---: | ---: | ---: | ---: |
| Prior month-end | 715 | 715 | 715 | 0 |
| Next session | 714 | 714 | 714 | 0 |
| Sessions two to five | 2,843 | 2,841 | 2,841 | 2 |
| Other dates | 24,643 | 24,633 | 24,640 | 3 |
| Total | 28,915 | 28,903 | 28,910 | 5 |

## What was visible

The [event plan](cn-monthly-listing-events-plan-20261228.md)
uses 74 starts on 71 securities, 47 restorations of
listing, 14 starts of delisting trading and four direct
delistings. All 65 actual endings have their own prior
notices. Nine suspensions remain open on the last day.
No end is emitted on an administrative cutoff.
The extra statements support three starts without
creating a new spell. In the fixed group 000732 still
requires the later corroborating disclosure.

For each session the reader checks the effective date
and requires a publication strictly before the as-of
date. A later recording of the same earlier start cannot
supply an earlier publication. Replaying after removing
unpublished announcements and reversing the remaining
events produces exactly the same visible suspensions on
all 2,674 days. It uses no future exit to label a start.
Failure to find a visible suspension establishes no
trading status.

The [independent activity history](cn-status-results-20261227.md)
and the [full indicator replay](cn-monthly-indicator-development-results-20261228.md)
agree on the active, quoted, missing and halted counts.
No listing status overlaps the 5,977,679 quotes or
306,632 full trading halts. The original 2,990
withheld opens and 395 band issues remain unchanged.

## Five same-day cases

Keep 000820 on April 28, 2011, 000545 on May 7, 2012,
000693 on July 13, 2018, 000939 on May 13, 2019 and
000760 on July 6, 2020 pending. The second and fifth
fall on session four after a cutoff. The [existing press
comparisons](cn-listing-press-results-20261227.md)
are retained separately. Neither public delivery nor
a first executable trade is established on these dates.

Replay in server Conda deepstock using the [offline
command](../../scripts/report_cn_monthly_listing_events.py)
after verifying the indicator coverage and the supplemental
metadata. Run `python -B -m scripts.report_cn_monthly_listing_events --save`.
SHA-256 `15680bb6b1a5551f808797b0aaab17e4c00e7bb2117874162d3d2e31466acb09`.
