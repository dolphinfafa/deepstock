# C1 five-minute checks for 23 turnover inconsistencies

December 27, 2026. The [calendar displacement check](cn-turnover-alignment-results-20261227.md)
found no nearby daily volume that explained even one of the 284
unrestricted turnover differences. We already know that 20 Shanghai
cases cluster on one day, that half of these have a close inconsistent
with the daily table and that two March daily volumes differ between
distributors. Test whether both turnover fields and both amounts
can be reconciled at a common **earlier five-minute endpoint**.
These are selected anomalies. The comparison cannot estimate market
frequency or establish how either provider built its daily table.

1. Keep the 734 earlier rows. Among the 28 arithmetic cases outside
   the three recurring codes, take every 2020 case and the exact
   original date and venue peer. This is the start of comparable
   [minute coverage](cn-status-results-20261227.md) in the previous
   study. The result is one February 21 pair, two March 18 pairs
   and 20 October 23 pairs. Preserve the 5 older cases outside this
   coverage. The ordered case and peer list has SHA-256
   `a2502f908e508b2da5bc441adae618161ec8131f2175ac96f5697b9a0132e414`.
2. Use [BaoStock](https://www.baostock.com/mainContent?file=stockKData.md)
   on the private archive host only. One public session using the
   existing serial lock, verified SDK and request pacing. Ask once
   for each issuer and day, unadjusted date, time, code, close and
   volume only. No opening price, tick data, returns or later session.
   First check the earliest case and its peer and the first pair on
   each other day. Stop at a refusal, invalid identity, changed
   receipt or insufficient local storage. Preserve empty and partial
   responses. Never turn a missing interval into a zero.
3. Check ordered intervals, positive price precision, nonnegative
   shares and the full 48-slot grid. Require complete price and
   quantity fields for joint tests. First reconcile the final price
   and sum of volumes to the two daily sources at native precision.
   Report evidence conditional on each comparison. Keep any last-bar
   differences explicit. Do not re-scale or drop rows.
4. At each endpoint compare cumulative shares with both turnover
   fields using the retained denominators, separately and together.
   Apply the original inclusive half-unit bounds. Test bar close
   against the indicator close and both market values. Report 15:00
   separately, 14:55 separately, and the number and uniqueness of
   earlier common matches among the 47 endpoints. Separate a price
   coincidence from a joint match. Identify whether the two rate
   bounds admit any common integer count, its relation to the daily
   total and the last five-minute interval. Preserve cases, controls,
   day and the October close differences separately.
5. A fit within a final bar is only an arithmetic bound. A bar
   cannot date a vendor snapshot, separate an auction from the rest
   of that bar or show what was known to a particular user. Keep
   the published series, all source conflicts and admission failures
   intact. No imputation, ranking, portfolio, strategy execution or
   evaluation of the sealed period.
