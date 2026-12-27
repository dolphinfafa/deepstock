# Date and share-unit controls on the turnover exceptions

December 27, 2026. The [indicator check](cn-indicator-identity-results-20261227.md)
found 284 inconsistent unrestricted rates. The 38 rows with a
possible factor of ten, 219 rows for another repeated issuer,
20 on October 23, 2020 and seven others reach 145 long and
40 short mature windows. All of those windows have observations.

- Use the identical 734 case and control pairs of rows in the
  original archive. Preserve the exact provider decimals, original
  daily volumes and prices, indicator prices, total, unrestricted
  and free share units and all issue flags. Confirm the prior
  hashes, secondary coverage and both previous controls first.
  No new network calls or changes to any raw data.
- Test same-issuer date alignment on the exchange calendar. Take
  two sessions before, the stated day and two after. Check both
  published turnover rates against the same candidate volume,
  each with its own original denominator. Check the indicator
  price against the candidate close and the two market amounts
  against that close and their respective shares. Compare prices
  at the quoted precision. Never use an absent quote, a different
  issuer, a future correction or a different listing as a match.
- Require all identities at a single offset for a complete match.
  Keep unique shifts, ties, missing neighboring sessions and
  non-matches. Keep the prior factor-of-ten diagnostic separate
  and use it only on the stated day. Also test the two adjacent
  sessions independently on either side for the same reported
  price and rate values. Report exact counts, including controls
  that would match on more than one day through coincidence.
- Link only the original rate discrepancies to the fixed 20 and
  250-session exceptions. Count distinct affected dates and
  overlapping windows, the warm-up and expiry of a disputed date,
  and overlaps with both fiscal samples. Treat the future-neighbor
  results as diagnostics only. Never change a date, fill a missing
  field or infer a usable observation from these tests. No return,
  turnover score, ranking, policy, admission or sealed sample.
