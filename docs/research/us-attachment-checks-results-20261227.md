# Where dated EPS observations stop in the results exhibits

December 27, 2026. Windows replay of the same 200 filings and
263 original documents. [Loss attribution](us-attachment-losses-plan-20261227.md),
[spacing experiment](us-attachment-spacing-plan-20261227.md)
and [independent checks](us-attachment-checks-plan-20261227.md)
were specified separately. No market data or new filing was
used. No decision or original extraction changed.

## All original events

The original event and column fingerprints agree throughout.
The most advanced stage reached anywhere in each event gives
the following exhaustive partition. A filing can have several
tables and both quarterly and yearly EPS.

| Last stage | Events |
| --- | ---: |
| No file | 2 |
| No table | 7 |
| No recognized EPS term | 8 |
| Excluded table (e.g. adjusted measures) | 13 |
| No eligible row | 16 |
| Recognized row without an accepted amount | 42 |
| Amount without a dated heading | 21 |
| Dated cells without a verified pair | 47 |
| At least one independently confirmed pair | 44 |

The 47 dated failures had 16 incomplete, seven conflicting,
seven repeated, three position and 14 reader failures for the
quarter. For a year the counts were three, five, two, one and
four respectively, plus 32 with no dated year. Of these 18
reader failures, 11 failed markup twice. In seven cases the
second check instead stopped on the amount (two), earnings
context (two) or dated column (three). The 44 original successes
contained 57 durations, 28 under the strict layout.

## Empty cells

Independently compare every physical column, text and span
across the whole table. Only an empty control with agreement
on both representations can be tested. Never move a location,
join a sign or alter a label. The original candidate list is
a required subset, including repeated or conflicting readings.
The displayed-column projection and the second reader still
have vetoes. Font-size alone does not hide a cell in both
readers. No replacement is made on that basis alone.

There were 97 affected rows in 51 tables. Structural checks
rejected 16 tables. The other 35 contained 5,802 empty
locations, including rows outside the EPS sections. In all
200 events there were 144 additional monetary cells and 101
dated observations in 26 events. Of the 42 original amount
failures, 21 gained dates and two gained only amounts. Two
contained verified empty controls but no new amounts, nine
failed the table checks and eight lacked such an unreadable row.

All 57 original positions and pairs survive. A further 12
events have a quarterly pair. One original event now also has
an annual pair. The sensitivity therefore gives **56 events
and 70 durations**. Ten other events moved from no dated
location to an unpaired reading. The remaining 87 still have
no dated cells. The original 47 dated failures remain unpaired.

## Separate historical and retrospective tests

All 13 extra durations belonged to different single registrants
with direct visible links. All had unique earlier filing metadata.
Twelve originals were in the local archive. Both EPS fingerprints
agreed on all 12 but one failed the common statement location
and one failed issuer identity. Ten passed the earlier-only
rule, nine in newly covered events. The final original was not
held. This separation prevents a current 10-Q or 10-K from
selecting the release or validating itself.

| Earlier-only result | Later six-field check | Pairs |
| --- | --- | ---: |
| Verified | Matched | 9 |
| Verified | Different | 1 |
| Statement position missing | Matched | 1 |
| Earlier issuer ambiguous | Multiple issuers | 1 |
| File unavailable | No current comparison | 1 |

The independent later check found 68 equal and four different
amounts across 72 comparisons. The four differences belong to
event 28 (zero-based). Both current and both repeated prior
amounts differ, while both original earlier amounts agree.
The two checks together support eight quarterly pairs from
new events and one annual pair from an already covered event.
Two new events meet the existing retrospective timing flags.
These flags do not establish historical delivery, publisher
availability or any tradable edge. Original denominators,
two unsuccessful trials, locked holdout and investment
decisions remain unchanged.

| Windows offline command under Conda deepstock | SHA-256 |
| --- | --- |
| `python -m scripts.report_sec_attachment_losses` | `385c85dfeb5c1ba582f0a06496b2cf120348fe8aa7e3ad7b7a2714311318310f` |
| `python -m scripts.report_sec_attachment_spacing` | `90422df4b19a6ba174b66f7540a38e5d1d4114bac6c50a878110acd7c418031d` |
| `python -m scripts.report_sec_spacing_earlier` | `a8db4da79fad2d5b2513c3bf7a12c393214759e8a30ada5ac53ad580d4eb75f4` |
| `python -m scripts.report_sec_spacing_alignment` | `275e00590a0bbd74224773ce7281a5c3f11733bb1675714e20c60664b7cdc17f` |
