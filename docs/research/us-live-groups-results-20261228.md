# Which SEC pilot links represent first events

December 28, 2026 in China. **1,208 of 1,276 included issuer-event
links were first observations under the existing rule.** They span
1,193 accessions. Of those links, 184 are close enough to the left
boundary that an earlier event may be missing. Keep the original
labels, including those 184, in the operating pilot.

## Original scope and order

Follow the [registered comparison](us-live-groups-plan-20261228.md)
and the [original filing parties](us-feed-issuers-results-20261228.md).
Use all 3,155 accessions in the December 7 through 24 receipt window,
including the December 4 index recovered at startup. Of the 3,116
completed headers, only 8-K and 8-K/A filings with a trigger item
can produce an event. Preserve all 39 original parse failures. The
later header replay gives no original event to those filings.

| Original event population | Filings | CIK links | First | Later in group | Amendment only |
| --- | ---: | ---: | ---: | ---: | ---: |
| All | 1,410 | 1,427 | 1,355 | 34 | 38 |
| Included timing cases | 1,260 | 1,276 | 1,208 | 33 | 35 |
| Included Item 2.02 | 157 | 160 | 159 | 1 | 0 |
| Included Item 5.02 | 654 | 659 | 614 | 12 | 33 |
| Included both items | 5 | 5 | 5 | 0 | 0 |

Rows overlap. Use every stored filer CIK. The remaining timing
cases consist of 14 replay-only filings without a live event.
Priority assigns the five joint-item links to officer or director
change. Another 5.02 link is primarily an impairment. Of the
included 1,208 first links, 613 were officer or director changes,
433 agreements, 154 results, six impairments and two non-reliance
notices. A joint filing need not identify a single tradable issue.

The original cluster starts at the first strictly earlier public
time for the same CIK and primary event type. Count EDGAR business
days after that date, including day three. A subsequent event
cannot extend the window. Amendments without a parent cannot open
a cluster. Reconstruct all 1,427 assignment decisions. Re-sort by
public time and by the latest of observed discovery, header and
public availability. The first flags and assigned parents agree in
all three orders. There were no tied clocks or multiple competing
anchors for these groups. This is a result for the observed window.

The 184 included first links near the boundary consist of 85 with
December 7 public times and 99 on December 8. They include 97
officer, 53 agreement and 34 results links under the primary rule.
The count describes direct exposure to the missing earlier days.
A boundary change can also propagate through successive groups.

Seven of the 1,427 rows were recorded before their modeled public
availability. These were deferred overnight rows. Each had a
retained header by assignment and the later public clock governed
the session. No included assignment preceded availability. No
assignment fell at or after its stored decision cutoff. The
operation check gives no assurance of delivery in past years.

## Amendments

Among 108 forms 8-K/A and three 8-K12B/A, 45 original amendment
links on 45 accessions passed the pilot's form and item criteria.
All 45 had a report period. Retain only earlier accepted originals,
allowing the exact same acceptance time under the recorded rule,
with the same CIK and report period and at least one overlapping
item after removing 7.01 and 9.01. The original had to be parsed
by the link time. Later receipts are a separate comparison.

- Seven had exactly one candidate, already public. These comprised
  three officer changes, two agreements, one results announcement
  and one non-reliance notice. None created another event.
- The remaining 38 cover 36 issuers. Of 36 officer changes, three
  were at startup. Both agreements and the other 33 officer links
  were included. No candidate list changed by the end of the
  window. No link was ambiguous under this specific rule.
- In 32 of those 38, the report period precedes December 4. A
  report period is not the filing date. An empty candidate list
  cannot establish whether the original fell outside the archive.
  [Check those boundaries separately](us-live-amendments-plan-20261228.md).

Run [the offline reconstruction](../../scripts/report_us_live_groups.py)
with `--save --progress` on the quantitative computer under Conda
`deepstock`. Retain the operating database in read-only mode. The
result SHA-256 is `58fb39b95bf35f7e193cf0ffb3b03258a093f4456b06a9e19e508c49b9379891`.
No new requests, pilot writes, security or price joins, return
measurement or trial. Preserve the two failed trials, 30-minute
historical timing assumption and sealed sample.
