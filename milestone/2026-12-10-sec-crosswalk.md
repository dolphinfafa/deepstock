# 2026-12-10 SEC crosswalk work log

- Imported London Mac commit `d11154d`, based on `c97799c`, and
  validated amendment A3 against the frozen 98% membership-session gate.
- Created a SHA-256-verified Windows backup of the A2/M3 crosswalk,
  report and submissions manifest (94.0174% coverage).
- Required a current A3 ticker receipt and refreshed candidate CIK
  submissions before admission. Include each mapping that uses a
  dated delisting in the review sheet, preserve identifier strings in
  CSV reads, and compare precomputed validity intervals for coverage.
  No hypotheses, event timing, trial definitions or gates changed.
- Release `e95dc22` passed 911 server tests with one platform skip and
  85 focused Windows tests. On Windows the ticker file covered 7,953
  CIKs; 851 candidate submissions were refreshed and 29 added with no
  failures. Final coverage was 1,492,299 of 1,511,998 member-sessions
  (98.6972%), up 70,758 mapped member-sessions from the pre-A3 backup.
- The unchanged 98% gate passed with no pending candidate metadata.
  A crosswalk comparison found zero changes to accepted CIK identities
  on overlapping dates and zero delisted mappings using current tickers.
  The review sheet tracks 204 loose-name or delisting records. The
  previous crosswalk hashes still match. Header calibration remains pending.
