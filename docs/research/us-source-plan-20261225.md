# US issuer source feasibility plan, December 25

This is an input diagnostic. The original M3 results, publication rule,
trial ledger, four-evaluation review and sealed window stay unchanged.
No trades, return comparisons, revised selection, tuning, subscriptions
or external model calls are part of this check.

## Freeze before matching

Use the Windows development file `events-lag30.csv.gz` with the
[existing digest](sec-m3-development-20261224.md). Read identifiers,
event type and dates only. Require original 8-K results-of-operations
events with both filing date and decision session in 2024. Deduplicate
by CIK and accession. Within each decision quarter order by the hex
SHA-256 of `sec-news-20261225/` followed by the dashed accession.
Take the first 50 distinct CIKs per quarter. An issuer may recur in
another quarter. There are 533, 514, 505 and 510 candidates respectively.
The 200 selected records represent 174 CIKs.

The compact, sorted-key, newline-terminated JSON list digest is
`b54ba998914848831eb176c60647f96030061286602d436234f74805aa00ad56`.
Include accession, form, primary_document, session, filing_date,
acceptance_at, hist_available_at, decision_cutoff, integer cik and
integer q. Keep all misses and ambiguities. Do not replace any record.
The dates were selected for news feasibility, with no claim about other years.

## Evidence and timing

1. Retrieve the archived SEC primary and linked release exhibits under
   the existing contact, limiter and cool-down. Preserve the identifier,
   response, time and digest separately. Use the contemporaneous cover
   symbol and the corresponding issuer. Flag missing or multiple matches.
2. On the existing Massive host, use only public search keys. Compare
   ordinary ticker news from seven calendar days before through one day
   after the filing date, by New York day, capped at the development end.
   Record any truncated result. Check issuer, release content, fiscal period
   and source. A ticker match alone is insufficient. Separate issuer
   releases, syndicated copies and commentary. Do not treat one release
   repeated by multiple sites as independent events.
3. Compare publication with acceptance and the recorded eligible session.
   Report if a verifiable earlier public timestamp would cross the strict
   09:00 New York cutoff under the same 30-minute allowance. Never use
   the archive retrieval time as proof of historical delivery. Never
   impute a time from a date alone. Keep ambiguous evidence separate.
   This sensitivity is diagnostic only.
4. Inspect the first eight cases per quarter in the frozen order for a
   small guidance extraction exercise. Keep absent and ambiguous cases.
   Require explicit forward guidance and evidence for any direction.
   Keep missing guidance distinct from a cut. Compare a fixed phrase
   rule with a textual reading. Treat the exercise as a pilot, with no
   independent gold label, no model ranking and no investment conclusion.

Assess availability, version history, duplicate coverage, timing and
incremental information before considering paid data. Exclude all
2025-2026 outcomes, licensed price rows, positions, credentials and
private research files from the shared report.

## Additional public clock checks

After reading the SEC headers and inspecting the first ordinary news
responses, make a separate targeted search of publisher and issuer pages.
Inspect all selected acceptances before 16:00 New York whose recorded
session is later than the local date of acceptance. Include the entire
32-record guidance subset as a comparison. The seven time-sensitive
indices are 69, 100, 102, 118, 126, 169 and 181. Two are also in the
guidance subset. This is a targeted examination of 37 events. Report
missing clocks, exact sources and precision. Keep the 200-event provider
comparison and these direct searches separate. No extrapolation from
this selection or assumption about historical API delivery is justified.

## Additional source availability review

The permission and ordinary-news checks motivated two more descriptive
questions. Reuse the 32 fixed guidance cases without replacements. This
is a source inventory. No new trial, score, label tuning or return check
is part of this step.

- Look for original issuer relations pages and public filing links for
  a call for the specific announcement. Count a full transcript only when
  there is evidence of both presentation and questions or a clearly
  identified complete call. Keep prepared remarks, event invitations,
  webcasts and unverified links separate. A recorded call time cannot
  establish when a transcript first became available. Retain the
  non-earnings announcement and any unsuccessful searches. Do not use
  paywalled transcript copies or log in to an additional service.
- Inspect the archived ordinary news for the literal word consensus,
  case insensitive, in a headline or description. Count event coverage
  for all 200, then isolate the 32 and check only strictly pre-publication
  mentions where a displayed issuer minute exists. Keep comparisons
  before the earlier of that minute and SEC acceptance. Include title
  and description only, without article bodies. A mention can concern
  another issuer or period. Require the right issuer, fiscal period,
  metric definition, estimate, vintage and a reproducible first receipt
  to use any expectation as a historical model input. Do not derive
  an earnings surprise from this test.
