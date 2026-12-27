# Local processing time on the original exhibit sample

December 27, 2026. A [retained pilot header](us-results-delivery-results-20261227.md)
left 114.085 seconds before its first public decision. There is
no timing evidence for a complete release in the archived 200
development events. Measure only local receipt checks and extraction.
Do not time a current network response as a historic delivery.
No external requests, outcomes, subscription, pilot write or new
strategy trial. The existing 30-minute allowance remains fixed.

1. On the quantitative workstation open the same 200 primary
   receipts and all 263 attachments in the deepstock Conda environment.
   Use the [existing attachment-only reader](us-exhibit-only-results-20261227.md).
   Recompute its complete register and per-event evidence on every
   pass, including no attachment, unavailable cell and rejected
   pairs. Require identical evidence for every ordinal. Do not
   inspect subsequent filings, alignment or prices in the timed code.
2. After import and event selection, measure serial end-to-end
   elapsed time per accession using a monotonic high resolution clock.
   Include receipt validation, file reads, decompression, parsing,
   both table checks when applicable, and proof construction. Check
   elapsed time for an entire pass. Keep process CPU usage separate.
   Use three orders fixed here, original, reversed, and rotated by
   73 places. Do not clear the operating system cache. Never treat
   the first pass as a cold storage measurement. Preserve observed
   durations including outliers and event ordering on the original
   machine. No minimum performance criterion for selecting an event.
3. Report nearest-rank median and p95, maximum elapsed time,
   total time, and the slowest observed time for each event across
   the three passes. Also report sets with either verified duration,
   any dated cell without a verified pair, and neither. Show timing
   by number of files and verify every denominator.
4. Keep the original 152 pilot headers and 14 sessions separate from
   the historic 200. Compare the slowest single elapsed time and the
   sum of the 23 slowest distinct per-event maxima with the smallest
   header interval. Twenty-three was the largest number of results
   headings assigned to a single decision. This is an artificial
   serial load and cannot establish that those particular attachments
   were present, how long downloads took, queue behavior or any live
   decision time. Report any overrun. Keep handling of retries,
   amendments and market cutoffs unchanged.
