# Check an interval implied by a nearest-lot public reading

December 28, 2026 in China. All records and observations
are fixed in the [collection design](cn-monthly-gap-reference-plan-20261228.md).
The [original quantities](cn-monthly-quantity-precision-results-20261228.md)
are kept on their original machines.

1. For a whole-lot display P, test daily D against the
   same nearest-lot and tie convention on the server
   using the original two daily series. Treat equality
   as a prerequisite for the interval, never as evidence
   of source independence. Report ties, a missing display,
   different daily amounts and other disagreements.
2. Let S be the sum of observed positive minute quantities.
   For an untied daily match D lies in [100P-49, 100P+49]
   shares. Keep both endpoints for a tie as [100P-50,
   100P+50]. Calculate the relation of S to each range
   privately. A strictly positive D-S is consistent
   with an omitted positive contribution. If S exceeds
   the upper endpoint, adding a nonnegative missing
   term alone could not reconcile the sources.
3. For positive deficits compare the entire interval
   with the largest observed single-minute volume.
   Report below or equal, above or straddling. Also test
   the full interval against 1%, 5%, 10%, 25% and 50%
   of daily shares by integer cross multiplication.
   The fraction (D-S)/D increases with D. Count both
   definite and possible exceedances. Do not read or
   retain hypothetical replacement prices or bars.
4. Verify both daily quantities and the original missing
   minute before describing any bound. Keep the 55
   controls, unique slots, first-session subset, March
   and August separate. Use only digests, date fields
   and comparison flags in transfer. No raw volumes
   exchanged, no guessed missing sizes or imputation.
   Offline server Conda deepstock. No approval change.
