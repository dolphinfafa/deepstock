# Retrieve the missing originals for the 17 other SEC issuers

December 28, 2026 in China. The [historical member inventory](us-periodic-other-issuers-results-20261228.md)
leaves 61 unique issuer-months without either side of the
periodic comparison. Freeze those 44 quarterly and 17
annual pairs before retrieval. Do not collect the expired
mapping, the completed pair, or any previously linked
issuer. This is a descriptive source check, conditional
on the earlier roster and receipt gaps.

1. Verify the original submissions, member assessment,
   report and year-earlier keys and absence from the 482
   prior receipts. Require 122 distinct original keys.
   First take the lowest quarterly key, then the lowest
   annual key. Next take the lowest remaining key for
   each issuer and form combination still unrepresented,
   then the remaining keys in order. Pair keys refer to
   the current original. Request the current followed by
   its prior original. Require an offline verification
   hash for each complete stage before proceeding.
2. On the quantitative computer use Conda deepstock,
   the existing SEC client and its declared contact,
   cooldown and pacing. Check for competing collectors,
   use an exclusive lock and enforce disk and response
   limits. Allow only one request per known primary
   URL and preserve the attempt before sending. Stop
   before 09:00 UTC and on any transport error, changed
   submission, mixed receipt or failed content check.
   No retry, fallback, trial or added service.
3. Check archived version, acceptance time, receipt
   time and original document identity. Apply the
   existing fiscal and section rules equally to all
   pairs. Retain incomplete facts, multiple registrants
   and unsupported sections. Measure only availability
   and structural agreement. Keep the prior completed
   pair and excluded issuer-month separate. No similarity
   score, outcome, trading trial or sealed-period review.
   The command-line entry point is offline only.
