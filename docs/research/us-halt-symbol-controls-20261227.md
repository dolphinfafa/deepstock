# Secondary controls for same-second halt prints

December 27, 2026. The [exact symbol comparison](us-halt-resolution-plan-20261227.md)
shows 36 common unique keys for the main market, 28 in the
American versus AMEX comparison and 30 for Arca. At a matching
market and second there are 29, two and zero further keys with
a different symbol, respectively. We have observed that the
public symbols in those groups have suffixes for units, preferred
shares or warrants, that some seconds have multiple prints and
that one American feed suffix is .W. This secondary check is
exploratory. It must leave the strict comparison untouched.

1. Use the [NYSE group spec](https://www.nyse.com/publicdocs/nyse/data/NYSE_Symbology_Spec.pdf)
   and [Nasdaq's published convention matrix](https://nasdaqtrader.com/Trader.aspx?id=CQSSymbolConvention).
   For a CMS-style public symbol with one space after the root,
   check units U against .U, preferred PR plus a single letter
   against the corresponding class in the matrix, and WS against
   .W. Distinguish CQS, Nasdaq integrated and ACT/CTCI conventions.
   The definition of the halt service does not guarantee any of
   those protocols. Keep alternative representations distinct.
2. Compare only public and feed records still unpaired under
   the raw symbol test. Require the original second and market,
   same root and an explicit suffix. Check for multiple candidates
   in either direction, including collisions with strict matches.
   Report counts by convention, initial reason, timing and
   resumption. A simultaneous print alone cannot establish an
   identity. No ticker, identifier or strategy record may be
   changed or matched via this check.
3. For each residual public key measure the presence of functioning
   feed polls within the existing two-minute radius before and after,
   using timestamps of receipt. Separately check other dates or
   seconds for the same exact symbol inside the pilot and whether
   an earlier alert was still active. Do not infer a missing trade,
   free passage through a halt or comprehensive coverage from a
   poll. Treat the Christmas Eve session and outside hours explicitly.
4. Do not inspect any equity prices or returns. Remain in the 14
   original operational sessions, with no service calls or database
   writes. Freeze the strict, diagnostic and unresolved groups
   independently. A future trading time remains a schedule.
