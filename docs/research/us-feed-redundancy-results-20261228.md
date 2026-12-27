# How much did the SEC pilot depend on the first response?

December 28, 2026 in China. In the original 1,274 timing cases,
**one filing would miss its observed decision if its first
successful broadcast disappeared. Four would miss it if the
first two disappeared.** These four delays would occur even with
instantaneous processing of a replacement. All four originally
qualified earlier than the historical 30-minute rule. No case in
the included set would fall later than that historical assignment
under either optimistic scenario.

## Scope and evidence

Use [the fixed plan](us-feed-redundancy-plan-20261227.md) and
[the earlier clock review](us-feed-clocks-results-20261227.md).
Verify every retained poll, including failures, between December 7
and 24 in the original pilot. The 13,475 usable responses out of
13,562 attempts have 1,347,500 feed rows. Within each response,
group by accession and then by filer CIK. The 14,344 extra rows
all have distinct CIKs within the same accession and response.
There are 1,333,156 distinct response-accession pairs.

Of 3,155 filings, 3,051 appear on the feed. The other 104 have
only a daily index receipt. Another 100 have an index receipt
first and later appear on the feed. Each of the 3,051 appears in
one continuous run of usable responses. Across these runs 3,022
accessions have one observed CIK, 25 have two, two have three
and two have four. For 21 the observed set changes. Check the
[registrants against the headers](us-feed-issuers-plan-20261228.md)
before inferring that a change is just a window boundary.

One hundred accessions still appear on the final successful
response, including 50 timing cases. Stop counting at that
response. Do not assume another observation or a subsequent exit.
Archive both endpoint hashes and each intervening membership
change. None of these counts measures independent news stories.

## Unparsed responses

All 39 original parsing failures have HTTP 200 headers, acceptance
time, filing date, form and a filer. Retain their original failure
status. Replaying the retained bytes with the existing caption
mapping identifies 25 cases of Item 3.03, 11 of 2.05 and one of
5.08. Fourteen of those 37 are in the timing comparison. Two
responses have a literal empty item field. They have 465 and 509
feed appearances before their respective technical cutoffs.
Neither has an inferred event type, actual parse completion or a
hypothetical trading assignment.

## Receipt opportunities before 09:00 Eastern

For the included 1,274 filings there were 884 distinct first
responses and 560,889 response-accession pairs across 14 sessions.
Use strict comparisons to the assigned decision. Count a broadcast
only once per accession even when several legal entities are present.

| Reference decision | Zero | One | Two | Three or more |
| --- | ---: | ---: | ---: | ---: |
| First after modeled public availability | 2 | 1 | 3 | 1,268 |
| First after observed readiness | 0 | 1 | 3 | 1,270 |
| First under the historical allowance | 0 | 0 | 0 | 1,274 |

Independently omit the first one or two appearances per filing.
Use the earlier of the next actually retained appearance and the
observed daily index. Respect public time and allow zero extra
processing. This yields an earliest possible day, without moving
an original header receipt or claiming that processing succeeded.
The two earlier late discoveries remain in their original sample.
A filing-specific scenario is not an estimate of outage frequency.

| Included group | Filings | Later than actual after one loss | Later than actual after two | Later than historical after two |
| --- | ---: | ---: | ---: | ---: |
| Originally parsed | 1,260 | 1 | 4 | 0 |
| Replay only | 14 | 0 | 0 | 0 |
| Any Item 2.02 | 158 | 0 | 2 | 0 |
| Any Item 5.02 | 661 | 0 | 1 | 0 |
| Both | 5 | 0 | 0 | 0 |
| Neither | 460 | 1 | 1 | 0 |

Use all reported items, including secondary ones. These counts
differ from [first-priority event groups](us-results-delivery-results-20261227.md).
Two filings first appeared in the same December 9 response.
All four affected filings had one observed feed CIK.

| Date in 2026 (Eastern) | First appearance | First after losing one | First after losing two | Affected under two losses |
| --- | --- | --- | --- | ---: |
| December 8 | 08:59:04.931 | 09:00:04.450 | 09:01:04.390 | 1 |
| December 9 | 08:58:03.399 | 08:59:05.624 | 09:00:03.408 | 2 |
| December 17 | 08:58:05.654 | 08:59:05.536 | 09:00:05.524 | 1 |

For all 2,776 active, nondeferred filings the corresponding
delays are one and five. The extra case is on December 21 and is
outside the included A4 set. Across all 3,153 technically
comparable filings, 33 startup index-only cases already fall
later than their historical day in both scenarios. Among the 1,274
included cases 63 and 60, respectively, would still be earlier
than the historical day. The actual 30-minute allowance and the
original pilot stay unchanged. Header evidence cannot establish
attachment availability, issuer identity, historical coverage,
price availability or performance. Preserve both failed Stage 1
trials and the sealed historical sample.

## Reproduction

Run [registrants](../../scripts/report_us_feed_registrants.py)
and [loss scenarios](../../scripts/report_us_feed_redundancy.py)
in that order on the quantitative computer with `--save --progress`
under Conda `deepstock`. Use the fixed pilot data and stored raw
responses. No online polling, collector writes or price joins.

| Register | SHA-256 |
| --- | --- |
| Header and party evidence | `3151113b70acad9ef696c8f38941f1343b5a236e6e729b52906e912e8f7a7677` |
| Independent loss scenarios | `0d786afa06fa855ebac4f19337312d98294728bbe3bd1b7d567f95ada074ee6d` |
