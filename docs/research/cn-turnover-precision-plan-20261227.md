# Precision checks after reconciling closing volumes

December 27, 2026. Already known from the 46 historical closing
matches. Twenty of 23 paired rate bounds contain total Tushare
volume less auction volume. Twenty-one contain the corresponding
BaoStock remainder. No peer matches this subtraction. Seven
reported amounts fail exact price times quantity. Retain every
failure and the original daily observations.

1. Keep every key and source version. Compute discrepancies in
   integer fen on the archive host. Report exact, at most half
   a yuan, above half a yuan but within half of ten, within half
   of one hundred, and larger, using disjoint bands. Check if
   reported amounts are aligned to the corresponding unit. Test
   exact rounding at existing units, nearest integer yuan and
   round-to-nearest binary32 conversion of the exact product.
   Report separately any fractional-yuan truncation and whether
   amount divided by close rounds back to the given quantity.
   Do not infer a format or repair from a fit.
2. Recompute the paired turnover checks by exact decimal division
   of shares by the reported denominator. Compare half-up and
   half-even at four decimal percentage points with the original
   inclusive interval, allowing exact decimal ties to be identified.
   Use an integer quotient and remainder to avoid context rounding.
   Check primary and secondary daily shares, with and without
   auction subtraction. Confirm the two published fields separately.
3. For the cases still outside after the second daily subtraction,
   report whether the difference to the closest integer bound is
   within one share, half a lot, one lot or more. Check the two
   rates individually, date and whether closes differ. Check the
   effect of the two March daily volume disagreements. Retain
   disjoint statement, quote and turnover issues.
4. Enumerate every legal integer volume interval. Test the reported
   auction shares against the implied omission interval. Check
   whether any other issuer's reported auction size on the same
   day and venue could explain a case. Include the real peer and
   all same-day alternatives separately. This is a diagnostic of
   collisions, without a test statistic or alternative selection.
5. Use only existing evidence. No rate, denominator, amount or
   volume changed. No performance, signal, benchmark, new data
   service or holdout.
