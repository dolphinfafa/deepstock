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
