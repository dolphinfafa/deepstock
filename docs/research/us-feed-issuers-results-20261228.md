# SEC registrants in the original operating pilot

December 28, 2026 in China. **Each of the 3,051 first feed
responses for a filing contains every filer CIK in its verified
header.** The later disappearance of individual CIKs in 21
accessions is fully explained by the rolling limit of 100 rows.
This does not establish which listed security, if any, a joint
disclosure concerns.

## Reconciliation

Follow the [original plan](us-feed-issuers-plan-20261228.md) on the
closed December 7 to 24 operating window. Use the original response
bytes, [earlier delivery evidence](us-feed-redundancy-results-20261228.md)
and a read-only pilot snapshot. The first index rows across 14
index files and the stored filer set agree with all 3,155 headers
and 3,192 accession-CIK links. No current security map is involved.

| Group | Filings | Joint | Header links | Stored event links |
| --- | ---: | ---: | ---: | ---: |
| All filings | 3,155 | 31 | 3,192 | 1,427 |
| Stored complete | 3,116 | 31 | 3,153 | 1,427 |
| Replayed only | 37 | 0 | 37 | 0 |
| Empty item | 2 | 0 | 2 | 0 |
| Daily index only | 104 | 2 | 106 | 47 |
| A4 timing cases | 1,274 | 14 | 1,290 | 1,276 |
| Joint filings in A4 | 14 | 14 | 30 | 30 |
| A4 including Item 2.02 | 158 | 1 | 161 | 160 |
| A4 including Item 5.02 | 661 | 5 | 666 | 659 |
| A4 including both | 5 | 0 | 5 | 5 |

Rows overlap. The daily index was first for 204 filings,
including the 104 without any observed feed appearance. The
other 2,951 were first known from the feed. The 104 index-only
filings are outside the 1,274 included cases. Fourteen included
replay-only filings each have a single filer. They have no
original live event. All 1,260 originally parsed filings in the
timing set agree on CIKs, priority and trigger list. Thirteen
have two filers and one has four, for 1,276 original links.

## Why the observed CIK set shrank

Reopen the immediately preceding and following successful responses
for each composition change. Compare accession, form, filer CIK
and link in their exact order, retaining noncontiguous appearances
of joint filings. Require a unique ordered overlap. Verify that the
retained prefix of the old response equals the suffix of the next
and that every missing party fell outside the retained range.

| Rows retained in order | Changes |
| ---: | ---: |
| 99 | 17 |
| 98 | 3 |
| 97 | 1 |
| 94 | 2 |

All 23 transitions across 21 filings satisfy that test. There
were no failed attempts between those paired successes. Ten of
the 21 are included in the timing set. Using only the last feed
response would omit at least one party from each of the ten.
First appearances remain complete even when rows from another
filing intervene. This finding is limited to the retained pilot.

Under Conda `deepstock`, run [the issuer audit](../../scripts/report_us_feed_issuers.py)
with `--save --progress` on the quantitative computer. The register
SHA-256 is `a177380ff167bcea724b4029b71abd1ddf82901ff69448afb01004867921ab43`. Reconcile
[original event groups](us-live-groups-plan-20261228.md)
separately. No public queries, collector changes, price joins or
new evaluations. Keep both failed trials and the historical seal.
