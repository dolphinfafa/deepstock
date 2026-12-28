# Replay suspensions of listing from dated start and exit notices

December 28, 2026 in China. The [prior comparison](cn-listing-dates-results-20261227.md)
matched the 74 retrospectively identified intervals. Build
a separate stream that consumes only events published before
the date of use. A start never exposes a future exit. A
restoration, direct delisting or delisting-trading notice
can end the suspension only after its own publication and
at its own effective date. Never infer a return from the
last observed absence or a development boundary.

1. Replay all 2,674 sessions. Verify each historical
   identity and its development inputs. Compare the
   original issuer clocks with the separately verified
   [supplement](cn-monthly-warmup-issuers-plan-20261228.md).
   Preserve the earlier 28,903 and twelve exceptions.
   No substitution of publication with exchange receipt
   or press time. Test prefix and announcement-order
   invariance, same-day and future events, the nine open
   intervals and all real endings.
2. Compare exact issuer-date keys to absent quotes.
   Keep confirmed trading halts, listing suspensions,
   pending evidence and quoted disputes distinct in a
   detached daily view. Do not overwrite coverage counts
   or fill any price or turnover. Compare all month-ends,
   the following five sessions and the two delayed clocks.
3. Reproduce the verified indicator replay alongside
   the listing observations and reconcile totals across
   the two views. Use only the development archive in
   server Conda deepstock. No price output, ranking,
   return, strategy admission or live command.
