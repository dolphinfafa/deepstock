# Honeywell's two EPS labels reconcile after the original cutoff

December 27, 2026. The [incomplete disclosure review](us-incomplete-cells-results-20261227.md)
still has two confirmed statement matches under its original rule
and one literal caption failure. A [separate diagnostic](us-assuming-dilution-rules-20261227.md)
confirms that both concepts are on the same statement in the
Honeywell case. Even with zero processing time, the later 10-Q
misses the decision by 38 minutes and 50 seconds. The accounting
result cannot make this observation timely.

## What was on the page

The [2023 10-Q](https://www.sec.gov/Archives/edgar/data/773840/000077384023000073/hon-20230630.htm)
was accepted July 27, 2023. We saved its own registration first.
The [2024 10-Q](https://www.sec.gov/Archives/edgar/data/773840/000077384024000082/hon-20240630.htm)
was then checked separately. For both periods the retained
2022 through 2024 filing calendar has a single original and no
quarterly amendment. The previously identified rows for basic
EPS remain visible in both documents.

Each statement includes an empty two-row corner above the row
labels. The old streaming reader rejects vertical merges. The
independent special check reserves exactly three columns on
the second heading row for this empty cell. The two parsers
then agree on every grid position. Both statements have the
same two common-stock captions in physical rows 21 and 22 of
table 5, with zero-based indices. The second refers to assuming
dilution and carries the diluted EPS concept. The notes in
other tables are separate, as are the weighted share counts.

| Quarter and role | Column | Basic fact | Diluted fact | Match to the dated exhibit |
| --- | ---: | ---: | ---: | --- |
| Original April to June 2023 | 4 | 66 | 70 | Both |
| Original April to June 2024 | 4 | 66 | 70 | Both |
| Copy of April to June 2023 in 2024 | 10 | 67 | 71 | Both |

Fact numbers are one-based within each document's inline numeric
tags. Each signed value agrees with the printed amount, exact
duration, reporting entity and unit. Six-month columns were
checked separately and never counted as quarter observations.
The six checks concern four unique quarter and concept pairs.

## Original clock, July 25, 2024, New York

- The [wire publication](https://www.prnewswire.com/news-releases/honeywell-delivers-strong-second-quarter-results-and-beats-earnings-guidance-updates-2024-outlook-302206009.html)
  shows 06:00 to the minute. Its four signed values were checked
  in the [existing page register](us-incomplete-publication-20261227.csv).
  The SEC accepted the results filing at 06:03:44.
- The decision was at 09:00. The SEC accepted the current
  quarterly report at 09:38:50. The fixed 30-minute processing
  allowance puts it at 10:08:50, or 4,130 seconds after cutoff.
  The release and event could have been available, but the
  mandatory periodic statement could not.
- No arrival time is inferred for a historical subscription.
  The original 37 accounting matches, 35 publication checks and
  four joint windows, two failed trials, A4 and the sealed period
  remain unchanged.

Run `scripts.report_sec_assuming_earlier` and then
`scripts.report_sec_assuming_pair` on the local SEC archive
with `--save`. Both are offline. The respective proofs are
`1314d66bccd631f1dfc7dd49bab10c11caa5a66f5d3404f243f10ca380d6e190`
and `94d8c46e2c687d1d31a804b489a874557f5e5f78f5e761ac4f3cf929ae0e3b69`.
