# 2026-12-12 SEC A4 live-lag amendment work log

## Intent

Close the live-lag calibration issue found in the M3 preflight before any
historical event file exists. As registered, the lag would have been about
4,208 to 4,248 minutes because of start-up backfill, which would move every
historical decision 2 to 3 sessions later. Record the fix as amendment A4
under an enforced owner-approval procedure.

## Evidence (Windows, read-only)

- Tail breakdown: feed n 296, p99 2.5 minutes. The daily-index tail came
  from filings accepted before the pilot's first ok feed poll
  (2026-12-07T10:55:04.962879Z), discovered by start-up backfill.
- `a4-preflight-20261212T094653Z.json` (11f1b094…852c): its replay
  discovery was wrong, because an accession-keyed mapping let a later
  daily-index row overwrite the earlier feed row.
- `a4-discovery-check-20261212.json` (e4bde1c7…27a5): all 16 post-start
  replayed filings had a feed observation before their header capture.
- `a4-preflight-corrected-20261212T104512Z.json` (1abf7327…6c30): 312
  post-start delays, all feed, p99 2.65 minutes; stored and stored-plus-replay
  lags both 30 minutes; stop false.

## Changes

- Proposal commit: `config/us_sec_event_lag_calibration_a4.json` alone,
  `status: proposed_pending_owner_approval`, `owner_approval: null`, with the
  wording, its `wording_sha256` and the three evidence hashes.
- Implementation commit:
  - `history.lag_from_live`: pre-start exclusion, discovery from
    `first_observation`, the stored and stored-plus-replay lags, and the
    120-minute stop.
  - `sec_events/replay.py`: run-day read-only replay record with a required
    receipt and full verification.
  - `build_sec_event_history`: the `replay` stage, A4 provenance, and the
    Git-history approval guard (exactly two A4 config commits, comparison
    against the proposal commit's config, wording hash recomputed at both).
  - `run_sec_event_study`: the A4 audit guard, plus `lag_amendment_a4` and
    `replay_record` in `data_versions`.
  - Workflow: A4 approval procedure.
- Review rounds with the owner: v1 wrongly marked A4 as owner-approved
  (fixed in v2). v2 lacked history enforcement (v3). v3 compared only the
  approval's immediate parent, so an implementation commit could edit the
  pending wording (v4).

## Verification

- Drafted and tested in Claude's isolated container with Python 3.13, NOT
  the deepstock environment. That run is a development check only: the A4,
  history, M3, crosswalk, scheduler, reporting and research-kit tests passed,
  apart from one collector test that cannot import `sqlalchemy` there.
- Release verification must be run by Codex with the deepstock interpreters:
  - Server: `/opt/miniconda3/envs/deepstock/bin/python -m pytest`
  - Windows: `D:\workspace\conda-envs\deepstock\python.exe -m pytest`

  Report `sys.executable` with the results.
- The owner reproduced v1 to v3 cleanly on cb7c15b: 946, 959 and 972 server
  tests passed, each with one skip.

## Open risks and next steps

- A4 is a proposal. No owner approval exists, and `events` refuses until an
  approval-only commit follows the procedure.
- The history guard needs a full clone on the node that runs `events`.
- The final lag is computed at events time (at least 10 complete sessions,
  about 2026-12-21). If it exceeds 120 minutes, `events` stops for the
  owner's written decision.
- Not applied to main. Events and M3 remain paused.

## Release

- Fast-forwarded `main` from
  `cb7c15b78291c41a4d5d94a2dc3cca5169065b41` to the verified proposal commit
  `daef2ccaa579f9e2942f59f09d8dc575711f5e7d`, then to the verified
  implementation commit
  `8b38a81609c475b0976b347d5afa07b014440cc0`. The commits were preserved
  without squashing or rebasing and were pushed to GitHub.
- At the release checkpoint, the Windows checkout at `D:\workspace\deepstock`
  was clean, had full Git history, and was at
  `8b38a81609c475b0976b347d5afa07b014440cc0`.
- This release record supersedes the earlier note that the amendment was not
  applied to main. A4 remains proposed and unapproved. The `replay`, `events`
  and M3 stages were not run.

## Release verification

- Server full suite, run from the isolated full clone with the deepstock
  environment:
  - `sys.executable=/opt/miniconda3/envs/deepstock/bin/python`
  - `deepstock=/tmp/deepstock-a4-v4-server.nhrJiu/src/deepstock/__init__.py`
  - `976 passed, 1 skipped, 636 warnings in 141.57s`
- Windows focused suite, run from the isolated full clone with the deepstock
  environment:
  - `sys.executable=D:\workspace\conda-envs\deepstock\python.exe`
  - `deepstock=D:\workspace\deepstock-a4-v4-review-20261212210902\src\deepstock\__init__.py`
  - Tests: `tests/test_sec_event_a4.py`,
    `tests/test_sec_event_history.py`, `tests/test_sec_event_m3.py`, and
    `tests/test_us_sec_events.py`
  - `153 passed, 4 warnings in 109.41s`
- The release verification covered the pending-proposal refusal, the refused
  implementation edit followed by an approval-only commit, the refused extra
  pending-to-pending edit, and the accepted proposal, implementation,
  approval-only history sequence.

## Windows encoding and line-ending fix

Intent: the approval-patch verification passed on the server, but on Windows
with default settings it passed only with `PYTHONUTF8=1` and
`core.autocrlf=false`. With the defaults, `a4_state` failed before the history
decision because Python decoded `git show` output as GBK and the A4 config
contains U+2212 (UTF-8 bytes `e2 88 92`). The CRLF working copy also hashed to
`e728bb08...b16f` instead of the blob's value. The code now gives the same
answer whatever the node's defaults are; the release does not depend on
machine settings.

Changes (no change to `config/us_sec_event_lag_calibration_a4.json`, so the
proposal and approval commits remain the only commits that touch it):

- New `src/deepstock/research/provenance.py`: Git runs with bytes output,
  strict UTF-8 decoding and fixed `core.quotepath` and
  `i18n.logOutputEncoding`; committed blobs come from `git cat-file blob`;
  text hashes use LF-normalised bytes.
- `scripts/build_sec_event_history.py`: the A4 history guard and `a4_state`
  use it. The A4 config is parsed and hashed from the HEAD blob; the working
  copy must equal the blob up to CRLF. A3 and archive-recovery hashes use the
  LF-normalised form; A3 ticker records accept the LF or CRLF hash of the same
  committed text, so existing Windows records stay valid.
- `scripts/run_sec_event_study.py`: `clean_commit` uses the same Git access;
  the policy hash and `lag_amendment_a4` use LF-normalised bytes.
- `.gitattributes`: `config/*.json text eol=lf`. `git add --renormalize .`
  changed no tracked file; every config was already LF in the index.
- Tests: a simulated GBK-locale `subprocess.run` with U+2212 in the config
  and U+2192 in the author and commit messages; a CRLF working copy written by
  Git with `core.autocrlf=true`; a non-line-ending change on a CRLF copy is
  refused; the LF pin; line-ending-independent hashes; A3 legacy CRLF records.

Open risk: index manifests written on Windows before this fix record the CRLF
archive-recovery hash. Nothing checks that field. New manifests use the LF
hash.

## Owner approval

- The owner approved the A4 wording in writing in the project thread at
  2026-12-12T14:11:55Z (message
  `cmsg_01X9o4P6KCmVNsCka3d2Hp6sBeBHUiQQQBuk7ry5RtkHR6`, "I approve the A4
  wording"). The approval applies to the wording proposed in `daef2cc`,
  `wording_sha256`
  `41ab8dfe6e6ff88c17331352b672e06a2a2d0b4adeb4da84c64cbd4d34213be1`.
- Approval-only commit "Record owner approval of amendment A4". It changes
  only `status` (to `approved_by_owner`) and `owner_approval` (date
  2026-12-12, approved_by `owner`, reference to the message above) in
  `config/us_sec_event_lag_calibration_a4.json`. The wording, its hash,
  evidence, parameters, base commit and scope are unchanged. The `scope` text
  still says approval "is pending" because the approval commit may not alter
  any other field; `status` and `owner_approval` are authoritative.
- This later commit updates the committed-file test, which expected a
  proposal, to the approved state, and records this note.
- Redrafted on the Windows encoding and line-ending fix (the commit before the
  approval commit), so the approval commit's parent contains the fix. Drafted
  in Claude's container with `/usr/local/bin/python3` (3.13.18), not the
  deepstock environment. `a4_state()` accepted the approval on a full clone:
  proposal `daef2cc`, implementation `8b38a81`, approval as committed, config
  SHA-256 `020180bb111f3bbb9ae5a753add4b3e4ea3e5294d5b90606ad79bc3a377fede1`,
  also on a CRLF checkout and under a simulated GBK locale.
  Release verification must use the deepstock interpreters and report
  `sys.executable`.
- `replay`, `events` and M3 were not run. Next: at least 10 complete pilot
  sessions (expected about 2026-12-21), then `replay`, then `events` with the
  printed record hash. Run M3 only after the events audit shows the approved
  A4, a false stop flag and the replay summary.

## A4 approval release on 2026-12-13

- Fast-forwarded GitHub and server `main` from `3eb0106` through the verified
  server commits `9129771` (Windows compatibility), `80dd7da` (owner approval)
  and `05c8a6a` (approval note and test). The original commit IDs and order
  were preserved. The Windows review commits were excluded from this release.
- Before release, both full-history review clones passed all 176 focused tests.
  The server full suite passed 982 tests with one skip. Verification used
  `/opt/miniconda3/envs/deepstock/bin/python` on the server and
  `D:\workspace\conda-envs\deepstock\python.exe` on Windows. The Windows
  review used cp936, UTF-8 mode 0, an unset `PYTHONUTF8`, and
  `core.autocrlf=true`.
- At `05c8a6a`, the server main checkout had a clean tracked worktree.
  Its deepstock interpreter returned `approved_by_owner` with approval
  `80dd7da32abd66b1c2614131955952fa4a0ec616` and config SHA-256
  `020180bb111f3bbb9ae5a753add4b3e4ea3e5294d5b90606ad79bc3a377fede1`.
- The pending config at `3eb0106` in the Windows CRLF working tree had SHA-256
  `4d3230f4cae779bff703a3d7238651b4ce019601ce30368ff52ec7fc817e5f35`.
  The earlier `e728bb08...b16f` value was for the approved CRLF config.
- The release did not run `replay`, `events` or M3 and did not access the live
  database.
