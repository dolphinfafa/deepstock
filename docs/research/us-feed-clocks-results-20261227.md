# SEC discovery and earlier broadcasts at the decision clock

December 27, 2026. Of 1,274 filings in the A4 timing check, **two
first reached the feed after 09:00 Eastern on their modeled public
date**. Both were originally parsed. The previous poll was
successful in each case. Neither missed decision can be attributed
to an observed error response. On December 14 both collectors
went more than 19 minutes between successes. A filing during that
outage suffered an observable delay without missing a decision.

Use [the fixed plan](us-feed-clocks-plan-20261227.md) and the
[original operating window](us-live-receipts-20261226.md) from
December 7 through 24. This is an audit of header timing and
warning coverage. It has no security, price or outcome join.

## The original responses

- Reconcile all 13,562 SEC polling receipts to their raw bytes,
  capture version, endpoint, observation clock, status, error
  and accession counts. Of these, 13,475 were usable, each with
  100 entries. Forty timed out and 40 had other transport or HTTP
  errors. Seven more returned HTTP 200, including five invalid
  structures and two parse failures. Preserve all 87.
- Within 1,347,500 entries, 14,344 repeated the accession within
  the same response. This count does not test duplication of
  registrants. Deduplicate only within each poll. All 3,051
  distinct accessions on the feed had one continuous run of
  successful sightings each. None occurred in only one successful
  poll and 100 remained at the last complete broadcast. No inference
  about what an unusable response would have contained.
- All 3,155 filings have a [daily index receipt](us-index-recovery-20261227.md).
  The feed came first for 2,951. For 100 the index came first and
  the feed followed. Another 104 had only the index. All 204
  index-first filings had acceptance before pilot startup. Each
  of the 104 index-only filings was accepted on December 3 or 4.
  This separation matters when judging the live channel.

## How many minutes had a recent earlier poll

Apply the operational definition first, allowing a successful
observation at a distance of up to two minutes in either direction.
Recreate every reported coverage value and stored gap list. For
the second check require a success in the two minutes strictly
before the minute boundary, including the left end. A failure
means there was an unsuccessful receipt in that interval. Absence
of a receipt cannot establish whether a request was sent.

| Feed | Scheduled days | Minutes | Missing either-side coverage | Missing earlier coverage | Only failed receipts in earlier interval | No receipt in earlier interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SEC, 06:00 to 22:00 | 13 | 12,480 | 44 | 67 | 50 | 17 |
| Nasdaq, 04:00 to 20:00 | 14 | 13,440 | 31 | 36 | 1 | 35 |

The SEC earlier-only gaps include 20 minutes during trading and
47 after the close. Nasdaq had 19 before the open and 17 during
trading. Exclude [December 24](sec-edgar-calendar-20261225.md)
from the SEC denominator despite recorded attempts. Keep the
13:00 stock market close on that date. At the 09:00 decision
instant and 09:30 open each scheduled day had a recent earlier
success on each required feed. The oldest receipts at those clocks
were respectively 56.28 and 56.62 seconds old for the SEC and
56.22 and 115.40 seconds old for Nasdaq.

There are 10,920 common scheduled minutes. Both had recent earlier
successes for 10,900. Three were missing on the SEC side alone,
all on December 18 at 13:21 through 13:23. The other 17 were
missing on both sides on December 14 at 11:09 through 11:25
inclusive. The exact successes bracket that interval differently
from the minute observations.

| Feed | Earlier success | Next success | Elapsed seconds | Intermediate failed receipts |
| --- | --- | --- | ---: | ---: |
| SEC | 11:06:04.208 | 11:25:08.197 | 1,143.989 | 0 |
| Nasdaq | 11:06:04.132 | 11:25:08.880 | 1,144.748 | 0 |

Both streams switched run identifiers. Both earlier runs retained
a running status and no finish time. The following runs started at
11:25:07.506 and 11:25:07.513 respectively. Those records do not
resolve the cause. A later pilot receipt cannot repair the
[missed halt warning](us-halt-warning-results-20261227.md).

## Filing decisions

Of 3,155 headers, 3,116 parsed at capture, 37 more parse in the
offline replay and two remain unreadable. Among the 3,153 complete
headers, 215 predate the first successful SEC feed poll, 162
additional cases have deferred public time and 2,776 are active
without deferral. This broader split places startup first. Preserve
the original A4 convention separately, which checks deferral first
and uses only qualifying events.

The first live decision followed the modeled public decision in
40 cases, including 38 index-only startup observations and two
active feed discoveries. No additional delay across 09:00 arose
from header retrieval. Within the 2,776 active observations, 1,177
had at least one successful poll strictly after modeled publication
and before the earlier of discovery or the decision. Within A4
the count was 556 out of 1,274, including the December 21 example.
Do not equate a receipt time with a server-side snapshot time.

| Eastern date | Modeled publication | Previous successful receipt | First discovery | Header after discovery | Assigned session |
| --- | --- | --- | --- | ---: | --- |
| December 21 | 08:58:36 | 08:59:05.602 | 09:00:08.078 | 217 ms | December 22 |
| December 23 | 08:59:10 | 08:59:05.454 | 09:00:06.931 | 365 ms | December 24 |

The December 21 accession did not occur in that intermediate
success. For December 23 there was no intermediate receipt at
all. One other active case outside A4 had a failed poll between
publication and discovery without crossing the cutoff.

For each public, discovery and detail timestamp also test the
minute containing that instant and the immediately adjacent
minutes. Only one active filing was in a missed minute, at all
three stages. Its modeled public time was December 14 at 11:19:48.
It appeared in the first resumed SEC broadcast 320.197 seconds
later and the header followed in 289 ms. The 11:25 boundary
already lacked a recent earlier success when this receipt arrived.
No active cases fell in the adjacent minute on either side.
These comparisons do not establish completeness beyond the
retained filing list.

## Reproduction and limits

Run [the poll replay](../../scripts/report_us_feed_polls.py)
and [the two-clock comparison](../../scripts/report_us_feed_clocks.py)
in Conda `deepstock` on the quantitative computer with `--save`.
Both open the collector stores read-only. No new HTTP call,
subscription, collector, assignment or A4 change. Keep 1,260
originally parsed timing events and 14 later replays distinct.
Retain the [two failed development tests](sec-m3-development-20261224.md)
and the sealed historical sample. The [next review](us-feed-redundancy-plan-20261227.md)
tests dependence on individual broadcast receipts.

| Private evidence | SHA-256 |
| --- | --- |
| Feed metadata | `113f8a55e232d96c0d3a55bef0d5cb097b06db5cdded93a4e428b2af47dd69a3` |
| SEC receipt replay | `d2381467ec2d1b71e659c574652332923cc13c9ab5f111b2393afd14ee8d96ce` |
| Nasdaq replay | `a77550b51fe457a5fea5e096a5c5e9318899248057ca9e78ea3e7ef35ccef588` |
| Earlier comparison | `96214789047b99870cc57450b63a2fd2f65d43acb4a7acbe40089d813abaaa3c` |
