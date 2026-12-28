# Can the daily display locate a deficit on the missing Shanghai minutes?

December 28, 2026 in China. [The full comparison](cn-monthly-quantity-precision-results-20261228.md)
distinguishes all 61 incomplete totals from their
daily references. The source clocks are still
incomplete. Verify only these days and their original
55 ordinary controls. This is a conditional volume
test, independent of the existence of any single trade.

## Fixed sample before acquisition

Derive the triples in original halt register order.
The symbol, day and actual preceding control or null
have digest `bbc8235d47937cbd96bc33032bef5ea57c109573ea93ece326d7991ad326ea61`.
There are 60 Shanghai codes, including two questions
on 600281. No replacements for six unpaired days.
The eight first-session cases are on August 1. The
remaining dates are March 6 and 7 and August 2, 3, 6
and 7, 2012. Preserve each request's exact span.

- On Windows use only the existing [public daily pages](https://q.stock.sohu.com/cn/600052/lshq.shtml)
  and history reader. At most 60 header checks for
  code and lot units on this collection and 61 exact
  ranges of one or two trading dates. Reuse the header
  for both 600281 ranges. 600656 has an earlier check
  on the server for a different 2016 period. Require
  the current header at this collector, with no new
  history over that earlier window.
- Proceed in register order. Pilot the three March
  observations. Check all eight August 1 dates next,
  then the remaining 50. Serialize requests at least
  two seconds apart, up to one MiB each, direct HTTPS,
  no redirect, account, premium service or retries.
  Stop on refusal or unexpected identity or format.
  Keep an empty response as unavailable. Do not
  pursue a substitute site for an absent observation.
- Preserve each file, timestamp and checksum privately.
  Read only whole lots and dates, verify the earlier
  native minute inputs and sums. Reuse the [isolated reader](cn-monthly-minute-source-results-20261228.md).
  Compare [prespecified bounds](cn-monthly-gap-comparison-plan-20261228.md)
  after server reconciliation. No price reading, sealed
  dates, ranking or market study. Conda deepstock only.
