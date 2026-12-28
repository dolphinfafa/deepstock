# Garmin on May 1, 2024

One of the [178 paired release and filing clocks](us-periodic-public-bounds-results-20261228.md)
falls in the same minute. The [fixed check](us-periodic-coincident-minute-plan-20261228.md)
preserved the earliest and latest permissible release
times and checked the original archive. Reviewed on
December 28, 2026 in China.

| Item | Displayed local time | UTC |
| --- | --- | --- |
| [PR Newswire](https://www.prnewswire.com/news-releases/garmin-announces-first-quarter-2024-results-302132614.html) | 07:00 ET | [11:00, 11:01) |
| [Issuer newsroom](https://www.garmin.com/en-US/newsroom/press-release/corporate/garmin-announces-first-quarter-2024-results/) | 06:00 CDT | [11:00, 11:01) |
| [SEC 8-K detail](https://www.sec.gov/Archives/edgar/data/1121788/000095017024050880/0000950170-24-050880-index.htm) | 07:00:11 ET | 11:00:11 |
| [SEC 10-Q detail](https://www.sec.gov/Archives/edgar/data/1121788/000095017024050879/0000950170-24-050879-index.htm) | 07:00:29 ET | 11:00:29 |

EDGAR accepted the 8-K first, by 18 seconds. The
two release pages display only a minute. Treat the
issuer copy as another presentation of the announcement.
Relative to 11:00 UTC the release could fall in [0,11),
at 11, in (11,29), at 29 or in (29,60) seconds. Neither
the document numbers nor matching public minutes
establish a press dissemination order. A later page
view cannot reconstruct original delivery.

Under the existing 30-minute allowance on each source,
the latest required source time is bounded by
[11:30:29, 11:31:00) UTC. Remaining time to the
13:00 UTC cutoff lies in (5,340, 5,371] seconds.
These are optimistic clock bounds. The retained primary
and exhibit receipts are from December 25, 2026, both
quarterly receipts from December 26 and both referenced
annual receipts from December 28, all UTC. No historical
on-time arrival is verified. No new trial or change to
the four possible combined events.

Replay offline in Windows Conda deepstock with
`python -B -m scripts.report_sec_periodic_coincident_minute --save`.
Digest `f3c1a75f04ab7117ef0f9d590807eef8923926bab8b98b66da7f97e79eb68f24`.
