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

## Candidate overrides from London Mac

- Reviewed Mac commit `0fabc97`. Corrected the review-sheet renderer to
  retain and display an unindexed CIK instead of raising a KeyError. The
  report now records the override configuration SHA-256.
- Tested candidate `1af622d` in a separate Windows worktree and output
  directory `override-verification-1af622d`. Server SEC tests passed
  (87); native mapping tests passed (40). Copied and checked the A3
  reports and manifests before the run, then rechecked the active files
  against the same hashes after it.
- Candidate coverage was 1,510,597 of 1,511,998 member-sessions (99.9073%),
  up 18,298 from A3. Of 49 override windows across 30 symbols, 48 passed
  structural checks. Kraft, Allergan, Broadcom and Meredith each retained
  only the intended CIK in the candidate map. This was a candidate run;
  no active mapping was replaced.
- CCEP's correct SEC CIK is 1650107 according to the SEC submissions
  record. The current archive excludes forms 6-K and 20-F used by this
  issuer; the override stays in review pending a mapping-only evidence
  source. The run reported 15 candidate CIKs without refreshed delisting
  metadata and refused admission.
- Noble's joint 2018 Form 10-K (accession 0001628280-19-001707) identifies
  Noble Corporation plc (CIK 1458891) as the NYSE-listed parent for that
  period and Noble-Cayman (CIK 1169055) as its wholly owned subsidiary.
  The candidate still maps NEBLQ-202102 to the subsidiary. Check the dated
  boundaries around redomiciliation, delisting and restructuring before
  correcting the window. No strategy runs were made.
