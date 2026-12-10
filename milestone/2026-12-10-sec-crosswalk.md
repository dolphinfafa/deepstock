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

## Verification of the CCEP and Noble follow-up

- Replayed Mac commit `5c23622` on the Windows review branch containing
  `1af622d`. Preserved safe review rendering and restricted submissions-only
  identity evidence to the forms explicitly listed in the override.
  Recorded the supporting accession and kept such rows out of event inputs.
- Windows ran release `ea5a295` in a separate checkout and output directory
  `override-verification-ea5a295`. All 94 focused Windows tests passed.
  The server full suite passed 916 tests with one platform skip.
- SEC submissions completed for all 889 requested candidates: 15 newly
  fetched, 33 refreshed, 841 reused, zero failures. Final crosswalk had
  zero pending metadata and 1,510,597 of 1,511,998 member-sessions matched.
  The 1,401 uncovered member-sessions belong to FRCB and SBNY. All 50
  manual windows passed. A separate automatic mapping for BTUUQ-201704
  stayed in review and contributes no uncovered member-sessions.
- CCEP's successor CIK 1650107 is matched from 2016-05-28, using the
  2016-05-31 6-K (0001193125-16-607803) as identity evidence. Its 641
  identity records yielded zero event input rows. Noble's listed parent
  CIK 1458891 is matched 2009-03-27 through the last quote on 2021-02-08.
  Active A3 files still match their pre-run hashes. No calibration or study
  was started in this review.

## Mapping promotion and header calibration

- Released `4677367` to GitHub `main` and fast-forwarded the clean Windows
  checkout. All 94 focused Windows tests passed. Synced London Mac's
  `codex/main` to the same commit via a verified Git bundle.
- Promoted the 99.9073% Windows candidate after checking the override
  configuration, all 50 manual windows, and the ticker and index inputs.
  The prior files remain in `crosswalk-a3-before-promotion-4677367`.
  `crosswalk-promotion-4677367.json` records the verified hashes.
- Started the 500-header check with seed `20261208`. Three of the first 36
  successful responses used the archived plural caption for Item 3.03;
  the submissions data listed `3.03` in all three cases. Recognize the
  exact normalized caption and retain the existing unparsed rule for
  unknown titles. The server suite passed 917 tests with one skip.
- The first run received HTTP 200 for every sampled filing after four
  transient HTTP 504 responses. It verified 493 of 500 pairs and exited 4.
  All seven failures came from verified historical captions: five for Item
  3.03, one for Item 2.05 and one for Item 5.08. The retained headers agreed
  with those item numbers in the SEC submissions archive. Exact aliases for
  all three captions preserve the registered sample and acceptance rules.
- Released caption fixes in `c6da8cc`. The server suite passed 919 tests
  with one skip, and the clean Windows checkout passed 128 focused tests.
- Verified the hashes of the 500 retained SEC headers and replayed the
  same fixed sample offline. All 500 pairs matched the UTC encoding,
  none matched Eastern labeled as UTC, and all item lists, filing forms
  and filer CIKs agreed. The gate passed with zero header failures.
  `header-calibration-c6da8cc-replay.status.json` records the replay and
  the hashes of the original outputs kept in
  `header-calibration-before-replay-4677367`.
- The live-versus-archive check compared 97 eligible filer records of 863
  complete live filer records with no missing filings, item differences or
  acceptance-time differences. The other 751 filer records came from CIKs
  outside the archive fetch and 15 arrived after their archive snapshot.
  `live-check-c6da8cc.status.json` pins the report and calibration hashes.
- The live pilot recorded three complete sessions from December 7 through
  December 9. The December 10 session was in progress. Historical event
  admission still requires ten complete pilot sessions. The calibration
  and comparison did not fetch filing bodies or run M3.

## Filing document archive

- Compared `4677367` and `eb6299d` across the document builder, SEC client,
  text rules, fair-access client and study policy. The only differences
  are the three archived header caption aliases. The document stage and
  its strict completeness rule are unchanged.
- Preflight on the verified Windows submissions snapshot selected 22,672
  originals filed from 2014-10-01 through 2026-12-09. Every primary filename
  passed validation. There are 19,395 filings dated through 2024 and 3,277
  dated in 2025–26. The registered stage archives the full target set;
  the M3 runner reads text only for development-window events.
- Launched the Windows archive-only job at 13:17 UTC on December 10 using
  `eb6299d`. The two-request-per-second cap gives a theoretical minimum of
  3 hours and 9 minutes. Windows retains the ordered target list, snapshot
  hashes, `console.log` and `status.json` under `documents-run-eb6299d` in
  the history root. The background worker checks the native manifest and
  retained file count against the pinned target count before marking a pass.
  Initial remote inspection verified 33 saved documents and no logged failures.
