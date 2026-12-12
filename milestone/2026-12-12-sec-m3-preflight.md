# 2026-12-12 SEC M3 preflight

## Live collector and header replay

- Windows was clean at `eb6299d` during the collector check. Python resolved
  `sec_edgar.py` from `D:\workspace\deepstock\src`, and no SEC collector was
  running at inspection time.
- The SEC loop that wrote the December 11 unparsed rows started at
  2026-12-10T10:55Z, before caption release `c6da8cc` at 13:05Z. The next loop
  started at 2026-12-11T10:55Z, after that release, and added no unparsed row.
  The December 11 rows therefore do not show the current collector using an
  old parser.
- The live database remains unchanged. A read-only replay of all 39 retained
  unparsed headers parsed 37 with the current parser and left two blank item
  descriptions unparsed.
- On the four complete sessions from December 7 through December 10, the
  stored complete filings gave 378 delays, p99 4,207.4468 minutes and a
  4,208-minute lag. Adding the 28 replayed headers eligible for those sessions
  gave 406 delays, p99 4,247.0277 minutes and a 4,248-minute lag.
- `live-header-replay-20261212T072048Z.json` records every replayed header,
  raw capture hash, eligibility decision and both summaries. Its SHA-256 is
  `90bd361929ca0a2f6524ac8d6146e4cc9e15979df32797c73b921854783693be`.
  The result is provisional. Recompute it after ten complete sessions and
  pass the higher lag to the events stage.

## Price inventory admission

- The stock inventory, active membership capture and crosswalk all use
  membership capture
  `009dbb8ca1591269a0d03e628442a92e261ebe1a1ee1fe1be0f85256a7482557`.
  Their source range is 2014-01-02 through 2026-12-07.
- The inventory has 1,307 records, 860 ready securities and files, 447
  securities outside verified quote lifetimes, zero failures and 4,916
  missing sessions across 45 ready symbols. Of the ready symbols, 175 have a
  last price before the development-window end and are mapped in the
  crosswalk. This is a symbol count, not an event count.
- Release `2aa2bcc` adds the study-specific inventory admission check. It
  accepts the registered evidence status only with the required membership
  status, zero failures, every ready file, matching membership provenance and
  source range, and a matching summary hash. The generic
  `backtest_admitted=false` flag remains recorded evidence.
- Windows ran the new check against the real inventory and wrote
  `price-inventory-preflight-2aa2bcc.json`. Its SHA-256 is
  `013f6d87b4390ccc3437cadd55603f2e2239ae910827a4f502a41f35a0091955`.

## Terminal report and verification

- The M3 evaluation now reports the share of priced events truncated by a
  terminal event. It compares the last-close stress result with the adverse
  terminal-haircut stress result at the same cost tier. The registered 2%
  threshold is strict, and the report, trial-ledger result and Markdown output
  retain both results.
- No policy, hypothesis, cost, horizon, timing rule or gate changed. No
  events file was generated and M3 was not run.
- The server suite passed 927 tests with one platform skip. The clean Windows
  checkout at `2aa2bcc` passed 164 focused tests.
