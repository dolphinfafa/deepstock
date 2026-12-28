# Check C1 quote, opening and activity states at listing transitions

December 28, 2026 in China. The [dated listing replay](cn-monthly-listing-events-results-20261228.md)
locates every development absence and withholds
five first sessions. Check the following transitions
using only the existing development archive.

- Verify all 74 intervals against the complete absence
  grid and their private listing, indicator and activity
  records. Inspect the observation before each in-sample
  start, the first two missing observations, the last
  missing one, and up to two sessions at the end. Leave
  nine right-censored spells open. Keep the 26 spells
  already in progress on the first session separate.
- Compare original normalized quotes, blocked opening
  times, supplied limits and trading-halt indicators
  on each of those dates. Keep direct delistings
  outside the security lifetime. Count a return to
  quotation separately from a restoration of listing.
  Locate the first subsequent quote within the same
  listing spell, as a retrospective check only.
- Check the five withheld starts against the next
  session's visible issuer publication and preserve
  the press notes separately. No press source, future
  observation or daily open establishes a first
  executable trade.
- Use server Conda deepstock. No new data requests,
  missing-value replacements, signals, changes to
  inputs, positions, performance tests or sealed data.
