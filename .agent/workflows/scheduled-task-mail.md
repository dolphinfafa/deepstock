# Scheduled task result mail

## Current owner decision: twice-daily digests (November4)

The owner explicitly selected09:50 and20:00 Asia/Shanghai, with failures and
blocks included in these digests and no extra per-run exception emails. This
supersedes the October13 separate-result rule and provisional `results` scope
below. Production uses `DEEPSTOCK_SCHEDULED_EMAIL_SCOPE=digest`; `results` and
`all` remain compatible legacy modes. Independent severe-risk alerts, session
reminders and email-origin completion replies retain their existing rules.
No task action, time, quota, strategy gate or order permission changes.

The existing30-second bridge sends one nonempty digest per due boundary,
without Codex/model availability or another timer. Morning covers the previous
20:00 through09:50; evening covers09:50 through20:00. Queue-local first arrival
assigns late uploads to the next boundary; actual data dates remain visible.
Empty windows advance their watermark without sending. Activation adopts only
pending/unclaimed receipts; sent/suppressed/previously claimed history never
replays. High-frequency successes remain queued for digest counts.

Deterministic English templates group announcement collection, auction,
minute backfill, ADX, Granville, defensiveETF and maintenance. Each task/node
gets invocation/status counts, latest effective status, distinct reasons and
relevant aggregates. Benign skips cannot clear an actual failure. Later success
does not erase earlier exceptions or establish input repair. Additions/fills/
closures sum per invocation; coverage/backlog/returns use the latest measured
receipt, never the sum of repeated snapshots. Unconfirmed causes say so;
raw logs, accounts, credentials and per-security data stay local.

Private outbox schema version2 adds arrival timestamps, digest settings,
immutable prepared batches and batch members without changing the three-column
results table or HTTP receipt schema. Old arrivals are conservatively dated at
migration. Receipt retries retain first arrival. Before production migration,
back up both private databases; machine-local state never enters Git.
An OS-owned delivery lock spans preparation/SMTP; SQLite receipt writers are
not held during SMTP. A single transaction freezes body/members and advances
the covered boundary. A never-contact-claimed preparation missed during an
outage may be superseded by one catch-up batch, retaining its text/membership
audit; only the replacement is sent. Already-claimed batches are reconciled,
never re-submitted. Contact state persists the digest Message-ID/session/token/
quoted text before SMTP, preserving direct-reply routing. Crashes and ambiguous
SMTP outcomes never auto-resend or reassign those receipts; subsequent nonempty
digests report the number of unconfirmed batches. Only SMTP-accepted batches
are marked sent. Recovery merges missed boundaries into one catch-up message.

November4 deployment verification: server672/full tests passed; quantitative
Windows670/full tests passed with2Unix-only skips after clean GitHub fast-forward.
Both private outboxes passed schema2 integrity checks with original receipts
retained. Production switched to `digest` at19:44China after fresh private
backups; original dashboard/mail services are healthy and crontab is identical.
The first production watermark is the actual cutover time, before any batch;
older pending receipts remain eligible. A real post-cutover ingestion receipt
is pending with no per-run email and no missing arrival metadata.
The first actual20:00SMTP delivery is pending its natural boundary; local
preview and hermetic SMTP/reply tests do not claim that live acceptance.

## December 5 Norgate connectivity check

The owner requested a fresh Norgate check before each morning and evening
scheduled-task digest. The existing mail bridge probes the quantitative
computer through the documented FRPS SSH route using the server-local
`DEEPSTOCK_NORGATE_PROBE_SSH_IDENTITY` configuration. It requests recent
unpadded SPY daily bars from the Norgate SDK, compares the latest returned
date with the latest completed XNYS session, and reports the check time in
Beijing time, connectivity, and data dates if available. The worker runs
in an isolated child with a 25-second limit. The enclosing SSH operation has
a 50-second limit. Missing output, SDK failure or timeout, remote command
failure and stale quotes have distinct result text.

Only a new nonempty digest invokes the check. The bridge releases the
SQLite write transaction before the probe, then freezes the result with
the selected receipts in the normal durable preparation. Prepared batch
recovery preserves its saved body; a catch-up batch gets a fresh check.
A failed check still allows the digest to be sent. The existing 09:50/20:00
times, empty-window behavior, claim/ambiguity handling and reply routing
remain in force. The probe sends only status and dates, with no prices,
credentials or raw error output in the email; it creates no strategy plan,
order, separate notification or new timer.

## Historical October13 behavior and deployment record

The verified October13 owner reply to the08:28 result email explicitly
requests a separate result email when scheduled tasks complete. This extends
the session-contact scope; it does not authorize strategy promotion or orders.

`scripts/run_scheduled_task.py` invokes the original approved command once,
using the same dedicated interpreter, cwd and arguments. All existing cron
times, waits, quota rules and the Windows07:30 trigger stay fixed. The wrapper
retains the original exit code; mail/reporting failures never rerun research or
change task success. A bounded stdout tail is used locally to extract the last
JSON summary for legacy tasks. October21 auction commands instead emit a marked
single-line `DEEPSTOCK_RESULT_V1` aggregate JSON envelope when invoked by the
wrapper (`DEEPSTOCK_SCHEDULED_SUMMARY=1`), capped at16KiB. Full report files and
ordinary CLI output remain available locally. This prevents a large report's
opening JSON from falling outside the128KiB tail. Marked malformed output fails
closed, and lock skips with string date lists remain `skipped_locked`.
Raw stdout/stderr, prices, securities, trades and credentials are
never emailed or uploaded by this flow. Original task logging stays local.

Receipts contain only a random execution ID, allowlisted task/node/status,
timezone-aware start/end, exit code, data date and approved numeric/boolean
aggregates. Failure, quota wait, missed signal cutoff and no-op statuses remain
distinct. A successful command is task completion, not strategy validation.
Aggregate receipts also expose pending/recovered announcement identity counts
and a no-progress flag for minute backfill. An incomplete attempted date returns
`input_blocked`, not a successful backfill; quota waits remain distinct.
Private SQLite outbox `artifacts/scheduled-mail/private/outbox.sqlite3` is
ignored by Git and protected with0700/0600 on the server.

The owner was asked whether high-frequency successful collection/ingestion
should each send mail. Pending a reply, the stated working assumption is
`results`: report, backfill, backup, signal/fill/settlement and Windows defensive
observation completions each get a separate message; failed/blocked/skipped
high-frequency invocations also get messages. Only completed successful
`auction-collect`/`app-ingest` invocations are suppressed. `all` is available
if the owner prefers every invocation. No previous executions are mailed
retroactively. This assumption must not be represented as an explicit owner
selection.

Server tasks queue locally. The existing session-mail service drains that
queue every poll, independently of Codex socket or IMAP availability. Windows
keeps its scheduler action, now invoking the same core pipeline through the
receipt wrapper. The October13 complete-route follow-up adds a separate
ADX task at07:45China while preserving the defensive07:30action. Windows
The later authorized Granville prospective scope adds
Deepstock_Granville_Shadow at08:10China, preserving both prior tasks. Windows
publishes only allowlisted defensive-observation, adx-shadow and granville-shadow receipts to
`/api/agent/scheduled-results` with the existing node token. The endpoint
requires node authentication, rejects extra fields/nonfinite stats/unexpected
tasks/future timestamps and immutable-ID conflicts. Identical receipts are
idempotent. A transport failure retains the local receipt for publication at
the next scheduled execution, without rerunning the earlier task.

Enable only on the server in local `.env`:

```text
DEEPSTOCK_SCHEDULED_EMAIL_ENABLED=true
DEEPSTOCK_SCHEDULED_EMAIL_SCOPE=digest
DEEPSTOCK_SCHEDULED_EMAIL_THREAD_ID=<the owner's originating primary session>
```

The existing SMTP recipient remains the locally configured session owner;
From/Reply-To display name remains `deepstock`. Each result has a separate
subject and unpredictable token. Contact state stores its originating session,
Message-ID and durable claim before SMTP. A crash or ambiguous SMTP outcome
never automatically resends. Replies follow the existing strict owner/nearest
parent checks. The later October13 authorization permits local read-only
all-folder header scans; only confirmed unprocessed Deepstock replies download
bodies, as documented in session-mail-contact.md. Original session reminders and
email-origin completion results retain their existing rules.

Before deployment, back up private contact state and crontab. Follow server
edit/test → GitHub → quantitative clean ff-only pull/test; never edit the
Windows checkout or transfer mail secrets/state. Reinstall only the managed
server command blocks, verifying identical timing fields and retained unrelated
jobs. Restart the existing server services; install no second mail receiver.

The receipt wrapper must start to capture a task outcome. A machine/interpreter
outage that prevents startup, or a killed process before receipt persistence,
does not produce a completion receipt. This flow does not claim an independent
machine-availability monitor.

Verified deploymentOctober13: server434/full tests, native432/full tests with
2 Unix-only skips; frontend build passed. Both checkouts cleanly synchronized
throughGitHub. Backups passed;17 server cron command lines updated with all
timing fields unchanged, Windows action/time retained. The actual09:38 fill
check (nothing pending, exit0) produced one separate SMTP-accepted message
at09:38:06CST, while successful high-frequency ingestion remained quiet.
Production node auth/schema/login/logout/restricted-preview and original
Granville report/metric invariance checks passed. At that deployment,
provider-side automatic reply discovery still failed and was explicitly reported as unreliable. The later incremental-discovery upgrade
replaces provider reply/subject searching with local UID-based classification.
