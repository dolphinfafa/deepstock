# The first quoted day can be later than restoration of listing

December 28, 2026 in China. The [transition plan](cn-monthly-listing-edges-plan-20261228.md)
covers 401 distinct security-days on 240 dates. It
links every boundary of the [74 listing spells](cn-monthly-listing-events-results-20261228.md)
to the actual original normalized sessions. The 26
spells active on January 4, 2010 have no preceding day
in the sample. All 48 other spells begin after a
reported full halt. Every first, second and last
absence has missing turnover. None is replaced by a
zero or an observed quote.

| Ending | Spells | Quote on that day | Rate already zero on quoted day | First quotes with timing blocked | First quotes outside supplied band | Both |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Restoration of listing | 47 | 46 | 0 | 23 | 44 | 22 |
| Start of delisting trading | 14 | 14 | 1 | 0 | 0 | 0 |
| Direct delisting | 4 | 0 | n/a | n/a | n/a | n/a |
| No ending before cutoff | 9 | n/a | n/a | n/a | n/a | n/a |

The four direct delistings have no later in-scope
observations. The nine open spells have no invented
transition. The reported zero on a quoted day belongs
to the original activity field and is different from
a zero set on an unquoted full halt. The checks do
not establish a transaction at the open.

## A non-trading restoration

000520.SZ was restored on August 18, 2015. It remained
halted for 81 sessions before the next quote, on
December 18. This first later quote has both an
unverified opening clock and a price outside the
supplied band. The corresponding [opening notice](cn-opening-notices-20261225.csv)
is dated on that December day. The other 43 of the 44
price exceptions on first post-restoration quotes occur
on the actual restoration date. A listing event alone
cannot supply a tradable price, a new trade date or
the first session of a fill.

## The five pending starts

| Symbol | Missing first day with no prior statement | First session with that statement |
| --- | --- | --- |
| 000820.SZ | 2011-04-28 | 2011-04-29 |
| 000545.SZ | 2012-05-07 | 2012-05-08 |
| 000693.SZ | 2018-07-13 | 2018-07-16 |
| 000939.SZ | 2019-05-13 | 2019-05-14 |
| 000760.SZ | 2020-07-06 | 2020-07-07 |

All five publications are visible by the next
session under the strict date test. Both affected
fourth sessions remain unresolved on the original
dates. [Earlier press](cn-listing-press-results-20261227.md)
is retained separately. The ending and the next
quoted day are retrospective diagnostics only.
There is no revision to an earlier observation.

Replay the [offline command](../../scripts/report_cn_monthly_listing_edges.py)
on the server in Conda deepstock with
`python -B -m scripts.report_cn_monthly_listing_edges --save`.
SHA-256 `442983df8f4c923de3bf4ab404dc1452759479d47ae2b3bae48983fe31dd9274`.
The original coverage decisions, timelines, and sealed
period are unchanged.
