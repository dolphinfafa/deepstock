# Separate the closing auction from the final five minutes

December 27, 2026. This check follows the finding that the joint
quantity intervals for 23 of 23 cases were inside the last bar.
All 23 controls fit at the daily volume. No case fit on a
five-minute boundary. This is a follow-up on known discrepancies,
not an independent test of a trading rule.

- Use only the 46 original [case and peer keys](cn-turnover-intraday-plan-20261227.md).
  Use the existing server entitlement to the
  [15:00 auction interface](https://tushare.pro/document/2?doc_id=354)
  if available. Access is separate from the historical minute
  interface. Do not consume the CSI 300 minute allocation. Do not
  subscribe or change permissions. Request only existing historical
  codes with their original dates, close, shares and yuan.
- Probe the first case on February 21. If refused, record the
  denial and stop. No retry of an access failure. If allowed,
  finish the three pairs in the original probe and verify them
  before the rest. Retain empty records and stop on unexpected
  identity or response shape. No altered dates or expanded universe.
- Verify units and record the auction close relative to the two
  daily prices. Compare shares times price to amount in fen as
  printed. Count incomplete records, zero activity, quantities
  greater than the final five-minute volume, and prices or amounts
  that disagree separately. Never silently scale or impute.
- Check both original rate intervals separately and together with
  (a) total volume and (b) total less reported auction volume.
  Compute both versions on each of the two published quantities,
  including the two March disagreements. Report on the original
  dates and the October price groups. Check if implied quantity
  lies strictly before, at, or strictly after this subtraction.
  Reproduce all results for controls, keeping full coverage and
  matched-source subsets distinct. Treat a match as an arithmetic
  relationship. It cannot identify a dissemination time, a trading
  decision or the source of any error.
- Keep a separate version for any new response. No data changes,
  paid service, purchase, account or broker action, rankings,
  portfolio testing, performance or sealed period.
