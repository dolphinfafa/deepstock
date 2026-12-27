# Actual receipt evidence in the SEC development sample

December 27, 2026. **None of the 200 original 2024 decisions has
a timely local receipt in the tested archives.** All 827 SEC
documents and 203 ordinary news responses were captured in
December 2026. This is expected in a retrospective study. The
[38 joint intervals](us-filing-day-results-20261227.md) are still
useful for testing necessary publication conditions. They cannot
establish delivery, processing by 09:00 Eastern or what another
observer could have received.

## What was verified

Apply the [receipt plan](us-observed-clocks-plan-20261227.md)
on the two hosts. Count an observation only if the source receipt
timestamp is strictly earlier than the original decision in UTC.
Use 13:00 or 14:00 UTC as appropriate for New York daylight time.
Reopen primary responses and compare every attachment to the
registered HTML and visible text. Reopen the original periodic
manifest and compare its body, URL, version, time and accession.
There is no second local copy at the text-rule primary path for
any of these 200 accessions. That archive has a different scope.

| SEC receipt on the quantitative computer | Documents | Date observed UTC | In the 38 | In the four EPS cases |
| --- | ---: | --- | ---: | ---: |
| Original 8-K | 200 | Dec 25, 2026 | 38 | 4 |
| Selected attachment | 198 | Dec 25, 2026 | 38 | 4 |
| Additional attachments | 65 | Dec 25, 2026 | 11 | 0 |
| Current periodic report | 183 | Dec 26, 2026 | 38 | 4 |
| Unique year-earlier report | 181 | Dec 26, 2026 | 38 | 4 |

Two events lack an attachment. Seventeen lack a unique current
match and 19 lack a usable earlier match, including those 17.
None of the available receipts coincides with the cutoff. A
missing record and a late record remain separate states.

On the server, verify all [news queries](us-news-cutoff-results-20261227.md),
including empty responses and duplicate articles across share
classes. Use the earliest observed response for each event and
article. The 203 requests have both request and observation
timestamps. All were observed on December 25, 2026 UTC. Of these
161 contain articles. The 2,222 event and article uses include
607 for 31 of the 38 joint events and 56 for three of the four
EPS events. All are later than the corresponding original decision.

## How to use this result

Keep the archive allowance and retrospective screen intact. The
[live pilot](us-live-receipts-20261226.md) establishes discovery
and header timing in its own 14 sessions. It cannot be used to
assign a latency to a full report, attachment or news article.
A future prospective check would need separate successful source
and field-ready timestamps for each item, including failures and
revisions. No new collector was enabled.

The [reader](../../scripts/report_sec_observed_clocks.py) runs
offline under the deepstock Conda environment. It emits aggregate
evidence only. No holdout, trading trial, purchases or A4 change.

- Quantitative computer `python -B -m scripts.report_sec_observed_clocks sec`
  with digest `55055e2988be721303562ba7b7e3ecf2c90ac6e7a09a989e842243737e592bd6`
- Development server `python -B -m scripts.report_sec_observed_clocks news`
  with digest `18e3160ae335f1db94875ad9faa5e838b57831887715c8f610f9747a9b7ac2d2`
