# C1 publication coverage at the original turnover cutoffs

December 27, 2026. **All 495 quoted month-ends missing a
250-session history because of suspension of listing have
supporting issuer documents dated before the month-end.**
Requiring a document before each missing session itself
reduces this to 493. All 41 such quoted 20-session histories
pass both timing checks. Neither count requires press reports.
These are conditional coverage counts. No new observation was
written to the data and no ranking or trading test was run.

The [original 250-session review](cn-turnover-window-results-20261227.md)
found 1,543 incomplete windows, including 1,241 with a suspension
of listing. If every covered absence were independently verified
as a full-session halt with a zero rate, 880 of those 1,241 would
have support and a positive denominator under the cutoff test.
Another 361 have no positive rate and cannot support the division.
The other 302 remain incomplete. The same issue exists in 252
previously complete histories without a positive rate. This gives
613 zero denominators under that comparison.

## Daily evidence and known dates

Following the [plan](cn-turnover-suspensions-plan-20261227.md),
the server regenerated the original activity flags for all 3,086
listing histories and 2,674 development sessions. The exact
window and daily hashes matched the first review. The second
distributor marked all 28,915 missing issuer-days as halted and
the [original issuer review](cn-listing-dates-results-20261227.md)
matched all 74 dated intervals. They remain different kinds of
evidence. A historical marker seen today does not establish
contemporaneous knowledge. The scope includes the 2010-2011
warm-up. Holdout remains closed.

For a day strictly within a suspension, require the effective start
on or before that session, a missing quote, the separate halt
indicator, and a dated explanation of the start. The stop is
exclusive. Later ending notices are used to audit the retrospective
interval only. The comparison uses no future ending to establish
public knowledge. Keep the stricter public date when earlier
records conflict. There are four ways to check the dates.

- Daily issuer requires the strict issuer date to precede the
  absent session itself.
- Cutoff issuer requires it to precede the original month-end.
  A later confirmation can support an earlier gap in a rolling
  history only once it has been published. It leaves earlier
  cutoffs unchanged.
- Earlier notes adds the three earlier issuer records outside
  the original search window to the daily test. The seven
  associated observations have expired before the development
  cutoffs. This version has no effect on the daily totals.
- Press adds prior calendar dates in the [retrospective news
  review](cn-listing-press-results-20261227.md) to the prior
  comparison. It gives the same aggregate coverage as the
  cutoff issuer comparison here, under different evidence.

## All month-ends with at least 365 calendar days since listing

The unit in the table is one issuer and month-end. The positive
and no-positive columns refer only to conditional resolutions of
the listing-related gaps. Remaining incomplete and total with no
positive activity include the earlier observations. A zero short
history does not by itself invalidate the longer denominator.

| Sessions | Clock | Positive | No positive | Listing gap still open | Remaining incomplete | Total without positive activity among complete |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 20 | Daily issuer | 46 | 708 | 4 | 6 | 9003 |
| 20 | Cutoff issuer | 46 | 712 | 0 | 2 | 9007 |
| 20 | Earlier notes | 46 | 708 | 4 | 6 | 9003 |
| 20 | Press | 46 | 712 | 0 | 2 | 9007 |
| 250 | Daily issuer | 834 | 361 | 46 | 348 | 613 |
| 250 | Cutoff issuer | 880 | 361 | 0 | 302 | 613 |
| 250 | Earlier notes | 834 | 361 | 46 | 348 | 613 |
| 250 | Press | 880 | 361 | 0 | 302 | 613 |

All 108 cutoffs contain affected histories at each length.
For 20 sessions there are 758 affected observations on 57
issuers. Their 14,452 absence slots represent 13,848 distinct
issuer-days from 59 intervals. Of these days 604 appear twice.
For 250 sessions, 1,241 affected observations on 68 issuers
contain 193,719 slots from just 21,574 issuer-days in 70 intervals.
Of these days 20,853 occur more than once, up to 13 times.
No individual window contains two listing suspensions.

With daily issuer dates four distinct days remain open in four
short windows. Five distinct dates remain open in 46 long windows.
Only two of those long windows have a quoted cutoff. They depend
on the same issuer-day. These exceptions are distinct from the
[turnover arithmetic issues](cn-turnover-intraday-results-20261227.md).

## What still matters on quoted dates

| Sessions | Quoted affected | Missing slots | Covered daily | Covered by cutoff | Other incomplete |
| --- | ---: | ---: | ---: | ---: | ---: |
| 20 | 41 | 461 | 41 | 41 | 2 |
| 250 | 495 | 61,368 | 493 | 495 | 291 |

All the quoted histories with improved coverage contain some
reported positive activity. Among all 1,241 affected long histories
383 include a withheld opening, 397 a float capitalization tie
and 336 a total capitalization tie. Six include a quoted zero.
Among the 758 short histories these counts are 18, six, two
and three. These flags overlap. Quoted zeros differ from absences.
No opening decision, effective share count or correction follows.

Under the cutoff condition 354 histories have a short window
covered by suspension evidence without any positive rate and
a longer window with a positive rate. The daily comparison gives
310 such histories and leaves the longer window unresolved on 40
other short histories with no positive rate. Preserve the 299
listing histories with fewer than 250 sessions and the three
[invalid daily indicator](cn-share-exercise-20261226.md) histories.
For quoted observations the corresponding counts are 288 and
three. The latter also affect two short histories.

## Private reproduction

Use the development server and the deepstock Conda environment.

1. Verify the [dated issuer clock](../../scripts/report_cn_listing_press.py)
   against the existing sources and persist only the separate review.
2. Run `python -B -m scripts.report_cn_activity_masks --rebuild`.
   The [mask cache](../../scripts/report_cn_activity_masks.py)
   holds only the original status and issue arrays. The command
   without the rebuild option verifies both the retained arrays
   and the original window report.
3. Run `python -B -m scripts.report_cn_turnover_suspensions --save`.
   The [clock comparison](../../scripts/report_cn_turnover_suspensions.py)
   checks the affected windows against each daily state and flag.
   No source is requested on replay.

| Evidence | SHA-256 |
| --- | --- |
| Original flags | `5d7b5010e7fc040afdbe54db4e4dc42405ea87d0d87fd2c61c358783867d7a44` |
| Original windows | `2dc724cf9737d48ebff1634642e7105fae953e0159c879f76dae0d64af133d9b` |
| Listing exceptions | `16b9db42a1bc9762702abe97c0c82b8eb179817b03257e2f5ff799c313fe9df3` |
| Dated window impact | `96a2a4762e0de9c73cc1f8776b6b986890af5f6169729c434f3879fd4b2c1aff` |
