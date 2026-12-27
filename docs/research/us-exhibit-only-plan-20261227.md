# Which EPS comparisons are identifiable from the original 8-K alone

December 27, 2026. The [two-year comparison](us-exhibit-history-20261227.md)
used both periodic reports to locate the fiscal years. Test the
dependency on that information. The previous findings are known.
This is a separate **input isolation** check of the existing
algorithm, without training, a new sample or an out-of-sample claim.

## Before using any periodic information

1. Take the unchanged 200 original 2024 results events and all
   retained 263 attachments. Preserve both events with no attachment.
   Use the event CIK, accession, primary links, form and SEC acceptance.
   Verify every attachment on the original host. Do not select
   an attachment using the earlier study. Do not consult its
   exhibit choices, fiscal metadata, news coverage, issuer release,
   10-Q, 10-K, later outcomes or manual EPS reviews in this pass.
2. Apply the original [HTML screen](us-exhibit-eps-20261227.md)
   unchanged across all attachments. For each of the two durations
   separately, keep the latest explicit end date. Exclude a future
   or same-day end relative to the acceptance day in New York.
   No fallback when the newest end is incomplete. Never choose a
   concept, a report or a period by closeness to another value.
3. For each duration require exactly one basic and one diluted
   location with that end date across the entire event. Require one
   document, table, column and two different rows. Preserve duplicate
   and conflicting locations separately. Check both rows using the
   independent HTML reader and the existing empty-formatting check.
   Retain the strict reading separately.
4. For the earlier column require a unique earlier end of the same
   duration 350 through 380 days before the later one. Require both
   concepts again, no competing or repeated locations, same document,
   same table, same labeled rows and a different nonoverlapping
   column. Apply the same two readings. Separate quarterly and full
   year results even if both occur on a single end date. No fourth
   quarter subtraction. If several years are shown, never use the
   nearest available alternative outside the defined range.
5. Record attrition across all 200 events, calendar differences,
   fiscal year and quarter overlap, source references and signed
   cell digests. Keep the fixed event and date order. Freeze the
   full output digest before looking up any periodic information.
   Test attachment reordering, duplicate tables, conflicting
   measures, single-period failures, year boundaries, prior-quarter
   mismatches and exclusion of future references.

## After the digest is fixed

Check the resulting documents, dates, durations, placements and
signed amounts against the archived [periodic review](us-native-eps-20261227.md)
and earlier 39 and 37 results. Retain missed cases, alternative
durations, ambiguous matches, coverage outside the joint clock
and every failure. Compare [possible windows](us-filing-day-results-20261227.md)
and [actual local timestamps](us-observed-clocks-results-20261227.md)
separately. This check cannot prove contemporary delivery or issuer
independence. No new retrieval, price data, forecasts, scoring,
outcomes, A4 or review-sample changes, new strategy evaluation,
subscriptions or scheduled collection.
