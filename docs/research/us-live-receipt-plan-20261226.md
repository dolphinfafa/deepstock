# Actual discovery and complete SEC header times

December 26, 2026. The [historical source comparison](us-information-timing-20261226.md)
can bound availability but cannot establish delivery. Use the
independent [14 complete collection sessions](sec-edgar-calendar-20261225.md)
from December 7 through 24 only for a read-only operational check of
the original 8-K feed. This check has no access to historical holdout
filings, item text research, prices, issuer returns or trading outcomes.
Do not substitute these delays for unmeasured publication channels.

## Scope and checks fixed before reading the timing distribution

- Verify both live databases read-only. Verify completed sessions,
  daily indexes and both coverage thresholds. Compare the 13 sessions
  ending December 23 with those 13 plus December 24, a trading day on
  which EDGAR was closed. Do not infer a filing day from a trading day.
- Count distinct accessions and tabulate duplicate issuer links
  separately. Recompute first non-header observation by UTC timestamp
  and then channel, including recoveries from an index. Check original
  event rows and stored header capture times against retained sources.
  Reparse only retained headers locally. Preserve successes, partial
  captures and non-events. Do not initialize, migrate or re-index the
  source databases or invoke the events stage.
- Reproduce [A4](../../config/us_sec_event_lag_calibration_a4.json)
  on stored records and retained successful header replays independently.
  Compare with the released computation. Keep start-up backfill and
  the separate after-hours rule outside the percentile. Preserve every
  exception including delays above the policy floor. Check the stop
  condition. A diagnostic cannot authorize a change to the historical run.
- On the included filings compare the first possible decision based on
  actual header availability to the one under the frozen 30-minute
  historical allowance. Use a **strict** 09:00 New York cutoff. Show
  counts on either side of that deadline. Distinguish an earlier
  completed header from an earlier decision day. Report delays by
  channel without security identifiers or event results.
- Retain only aggregate diagnostics and hashes outside the observation
  host. Do not change the pilot, approval record, dates, event ledger,
  original decision sessions, subscriptions or the active schedules.
