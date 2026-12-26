# Accounting fields across the complete prior-comparison register

December 27, 2026. The scaled report review explains the arithmetic
of both candidate amounts for two issuers. That finding concerns 28
pairs. Do not extend it to other companies by assumption. Preserve
all 5,281 pairs, 19,068 original uses and 1,302 issuers in the
[earlier reconciliation](cn-prior-sources-20261227.md).

## Fixed restricted source review

The original seven fields include the attributable amount alone.
Query the existing [income endpoint](https://tushare.pro/document/2?doc_id=33)
only for the original development requests and identifiers required
for these observations. Add net income including minority interests,
minority interests themselves, revenue, total profit and basic EPS.
Keep each original issuer, period, announcement fields, report type
and update flag. Reuse the original type 1 request shape, checking
the returned type explicitly. Compare every original row and its
multiplicity before any use. Use exact decimals. Preserve nulls,
excess precision, changed responses and unknown release dates.
Do not infer a zero from a missing minority interest.

- The sorted 2,715 issuer and report-type pairs have SHA-256
  `8b2ddd47456e9bb4bb202c2a2fbe2310ef15c234469d4dd5eb8718a83a42740a`.
  There are 1,302 type 4 requests, 1,301 type 1 and 112 type 5.
  Keep January 2010 through December 2020 only. Never use a later
  actual publication even if its nominal date is in range.
- Test the 11 required requests covering 000063, 600188, 000856,
  002002 and 600848 first. Stop if identity, original fields, access
  or the available disk reserve fail. Preserve any refusal. Use
  the existing server transport, credential and one serial request
  per second. No access changes, purchase, new vendor or key export.
- Keep restricted response bodies and verifiable receipt manifests
  on the server in an independent archive. Reserve at least 12 GiB.
  Keep collection times separate from historical publication dates.
  Do not alter production data, scheduled jobs or any source receipt.

## Predefined comparisons

For each prior release, active current report, intervening annual
and corresponding comparative, check net income less minority
interests against the attributable amount. Compare candidate values
in a common row only. Preserve disagreement even for repeated
attributable amounts. Count earlier and later differences separately
by revenue, profit, consolidated income, minority interests and basic
EPS. Cross-tabulate missing items and source flags. An exact identity
is an arithmetic check. Require direct independent evidence before
interpreting a residual as a specific allocation or treating a
comparative change as an accounting revision. No replacement,
input promotion, listing or investment mask, trial, return,
trading or access to the sealed study.
