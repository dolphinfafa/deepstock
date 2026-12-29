# US SEC 8-K Event Shadow Pilot

## Status

On December 28 the owner closed 8-K and filing-language research and
retained SEC and Nasdaq collection. The [first post-holiday session](../../milestone/2026-12-29.md#december-28-us-collection)
completed both minute windows and the scheduled index reconciliation.
Preserve the SEC collector's partial status for two failed polls. The
15-session streak measures coverage. Keep the research stops and the
holdout in place. Earlier design and release notes follow.

- Strategy ID: `us_sec_event_shadow_v1` (market `US`)
- Policy file: `config/us_sec_event_shadow_v1.json`
- Milestone: `m1_event_logs_only`
- Execution status: research only, no orders. `paper_authorized=false`,
  `live_authorized=false`. IBKR is an optional later step and is not used.
- The owner directs the project. Codex handles development on the MacBook
  Pro. London Mac advises the owner on request.
  The original Milestone 1 release used `35ff92b` and `f160b16` on `main`.
- Registry/catalog: not registered yet. Adding a strategy changes the fixed
  strategy counts asserted by `tests/test_web_platform.py`, so registration is
  deferred to the reviewed change that first publishes results.

December 4 owner instruction: proceed with the US-equities research and shadow
pilot under the original plan and add the free Nasdaq Trader trade-halt RSS
feed. Milestone 1 collects SEC 8-K event logs and Nasdaq halt/resumption logs
for 10 consecutive complete US sessions, with no prices, signals or orders.
Norgate data stays on Windows. On December 5 the owner supplied the SEC
User-Agent contact and authorized release and offline verification. Keep the
contact value in the quantitative computer's local `.env`. The two live gates
stayed disabled during release verification. The owner subsequently authorized
scheduled live collection on December 5. The owner also authorized emailing
important SEC correspondence attributable to this pilot to the owner's
configured address. Handle only pilot correspondence through the existing
shared-mailbox boundaries.

## Frozen policy (from the original plan)

| Item | Value |
| --- | --- |
| Decision cutoff | 09:00 America/New_York; decision saved by 09:25 ET |
| Primary horizon | Official open of entry session t to official close of t+4 |
| Benchmark | Stock total return minus beta x SPY total return |
| Beta | 60 sessions ending D-1, shrunk 0.67 x beta + 0.33 |
| Commission | 2.5 bp, minimum USD 1 |
| Open slippage | 10 bp/side base, 25 bp stress, 50 bp when abs(opening gap) > 5% |
| Exit slippage | 5 bp base, 15 bp stress |
| Capacity | 1% of prior-session volume |
| Development | 2015-01-01 to 2024-12-31, yearly walk-forward folds, 5-session embargo |
| Holdout | 2025-01-01 to 2026-12-31, untouched until the policy hash is frozen |
| Event set v1 | Items 2.02, 5.02, 4.02, 2.06, 1.01; co-items 7.01/9.01 only |
| Type priority | 4.02 > 2.06 > 5.02 > 2.02 > 1.01 |

Costs, the coverage threshold and the stale-feed limit are provisional. Any
change needs a new policy identifier, not an edit of v1. Milestone 1 does not
use the horizon, benchmark or costs; they are frozen now so later evidence
cannot select them.

## Milestone 1 scope

- `src/deepstock/data/sec_edgar.py`: gated SEC client, single-slot request pacer (at most 5
  requests/second), Atom/header/daily-index parsers, XML DOCTYPE/ENTITY
  rejection.
- `src/deepstock/data/disclosure_store.py`: SQLite at
  `artifacts/us_sec_events/events.sqlite3` (WAL, ignored by Git).
- `src/deepstock/strategies/us/sec_events/`: `sessions.py` (EDGAR business
  days, federal holidays, 17:30 rule, XNYS assignment), `taxonomy.py`,
  `events.py` (immutable events), `collector.py` (feed/header/daily index).
- `src/deepstock/data/nasdaq_halts.py`: halt collector and SQLite at
  `artifacts/us_sec_events/halts.sqlite3`.
- Scripts: `collect_sec_disclosures.py`, `collect_nasdaq_halts.py`,
  `report_us_event_logs.py`. Each emits one bounded JSON line on stdout.
- No prices, Norgate, signals, plans, orders or IBKR. Three Windows tasks
  maintain the collection windows.

## Source contracts

### SEC EDGAR

Live requests require all of `DEEPSTOCK_SEC_USER_AGENT` (non-empty, the
owner-supplied contact), `DEEPSTOCK_SEC_LIVE_ENABLED=true` and not
`DEEPSTOCK_SEC_OFFLINE=true`. Otherwise the collector records a
`blocked_not_enabled` run and makes no request (exit code 2). Redirects are
followed manually, at most twice, and only to HTTPS `www.sec.gov` or
`data.sec.gov`. Timeouts are bounded (20 s read, 5 s connect).

Every response, error status and transport failure is captured via
`capture_response('SEC', endpoint, {url, http_status, observed_at, body}, 'US',
restricted=False)` before parsing. `observed_at` is the UTC response-read time.

| Channel | URL | Role |
| --- | --- | --- |
| Current 8-K Atom | `https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=8-K&company=&dateb=&owner=include&start=0&count=100&output=atom` | Latency only, not completeness |
| Filing header | `https://www.sec.gov/Archives/edgar/data/{cik}/{accession_no_dashes}/{accession}-index-headers.html` | ACCEPTANCE-DATETIME, CONFORMED SUBMISSION TYPE, ITEM INFORMATION, FILED AS OF DATE, CONFORMED PERIOD OF REPORT, FILER CIK/name |
| Daily index | `https://www.sec.gov/Archives/edgar/daily-index/{YYYY}/QTR{q}/index.json` and its listed `form.{YYYYMMDD}.idx` or `company.{YYYYMMDD}.idx` | Completeness reconciliation |

The accession number is the document identity across channels. A multi-filer
accession maps to each filer CIK. ITEM INFORMATION lines are descriptions, not
numbers; they map to items through the Form 8-K captions. An unrecognised
description, a missing acceptance time, form, filed date or filer marks the
filing `unparsed`; nothing is guessed. Header HTTP failures retry with backoff
from 10 minutes, doubling to a 6-hour cap.

An HTTP 200 counts as a successful poll only when its structure matches. The
current feed must be an Atom-namespace `feed` root with `title` and `updated`;
each entry needs `id`, `title`, `link href`, `updated`, `category term`, an
accession and a CIK, otherwise it is counted unparsed and the poll is
`parse_error`. A well-formed non-Atom 200 (for example a maintenance page) is
`invalid_structure`, a coverage gap. A valid feed with zero entries is `ok`.
The daily index needs its column header line and dashed separator; otherwise
the reconciliation is `invalid_structure`, not done.
Both official index orderings are supported. Check the quarterly directory
before requesting the named file, prefer the listed form index, and use
the listed company index when the form index is absent. A missing listing
is an unresolved index gap. Never switch to another file after a request
returns HTTP 403. The December 7, 2026 form index was absent from the
official directory; the listed company index returned 4,166 parseable
records. On December 4 the two index variants matched all 3,637 filing
identities, forms, CIKs and filing dates with no discrepancies.

### Nasdaq Trader trade halts

Feed `https://www.nasdaqtrader.com/rss.aspx?feed=tradehalts`, live only with
`DEEPSTOCK_NASDAQ_HALTS_LIVE_ENABLED=true` and not
`DEEPSTOCK_NASDAQ_HALTS_OFFLINE=true`. At most one request per 60 seconds is
enforced through a persisted `last_request_at`, written before the request, so
failed requests and restarts also count. Every response, error and timeout is
captured via `capture_response('NasdaqTrader', 'tradehalts-rss', ...)` before
parsing.

Fields: `ndaq:HaltDate`, `ndaq:HaltTime`, `ndaq:IssueSymbol`,
`ndaq:IssueName`, `ndaq:Market`, `ndaq:ReasonCode`, `ndaq:PauseThresholdPrice`,
`ndaq:ResumptionDate`, `ndaq:ResumptionQuoteTime`, `ndaq:ResumptionTradeTime`.
`halt_key = symbol|halt_date|halt_time|market`. Source values are stored as
given plus an ET-aware parse. `first_observed_at` is our read time and is never
overwritten. A halt and its resumption are distinct records; a resumption row
is added when resumption fields first appear and again whenever they change.

Poll statuses: `ok`, `http_error`, `timeout`, `parse_error`,
`invalid_structure`, `stale`, `blocked_not_enabled`. A 200 response is `ok`
only if it is `<rss><channel>` with a channel title and declares the `ndaq`
namespace as `http://www.nasdaqtrader.com/` (to verify). Items need namespaced
HaltDate, HaltTime and IssueSymbol, otherwise the poll is `parse_error`. A
well-formed maintenance page or an RSS channel without the namespace is
`invalid_structure`. A valid channel with zero items is `ok`, so a fully covered
window of such polls is a verified absence of halts. A poll is `stale` when the feed `pubDate`/
`lastBuildDate` is more than 5 minutes (provisional) older than the read time
during 04:00-20:00 ET on an XNYS session. A minute in 04:00-20:00 ET is verified
only if an `ok` poll was read within 2 minutes of it; every other minute is a
coverage gap. "No halts" is reported only as `verified_absence` when the whole
window is verified; otherwise the report says `missing_coverage` or
`no_halts_in_verified_minutes_with_missing_coverage`.

## Timing rules

- EDGAR follows regular observed federal holidays, including Saturday-to-Friday
  and Sunday-to-Monday observance across New Year. Also exclude the documented
  [one-off full-day closures](../../docs/research/sec-edgar-calendar-20261225.md).
  Verify each new notice separately. Keep XNYS and Nasdaq coverage independent.
- `sec_public_at` = acceptance time, except an 8-K or 8-K/A accepted after
  17:30:00 ET (or on a non-EDGAR business day) is public at 06:00 ET on the next
  EDGAR business day.
- Discovery time (`sec_event.first_observed_at_utc`) is the earliest feed or
  daily-index sighting and is never overwritten. Details time
  (`details_available_at_utc`) is the read time of the first header that
  parsed completely (form, items, acceptance time); it is set once.
- `availability_at = max(sec_public_at, discovery, details_available_at)`.
  A filing discovered at 08:59 ET whose header arrives at 09:01 ET belongs to
  the next decision session, and is `late_observed` if `sec_public_at` alone
  would have assigned the earlier session.
- Decision session S: the first XNYS session whose 09:00 ET cutoff is strictly
  after availability. P is the previous XNYS session. Timing is `overnight`
  when availability is at or after P's actual close (early closes respected),
  otherwise `intraday` (diagnostic).
- Bucket: `amendment_only` (8-K/A without a unique original), `recovered_late`
  (first seen only through the daily index), `late_observed` (S from
  availability differs from S from `sec_public_at`), else the timing.
- NYSE holidays such as Good Friday roll forward. Columbus Day and Veterans Day
  are NYSE sessions without EDGAR dissemination.
- Amendments never trigger. An 8-K/A links to the single original 8-K with the
  same filer CIK, the same period of report and an overlapping trigger item;
  otherwise it becomes `amendment_only`.
- Cluster: CIK + event type. An event is `cluster_first` unless a cluster for
  that key started within the prior 3 EDGAR business days (windows anchor at the
  cluster's first filing). The flag is evidence only.
- `sec_event` rows are insert-only; SQLite triggers reject UPDATE and DELETE.

## Atomicity and restart recovery

- Header completion (filing row, parties, header observation, details time)
  and event insertion commit in one SQLite transaction; any exception rolls the
  whole step back and the filing stays `pending_header` for the next cycle.
- Feed sightings and their `sec_feed_poll` row commit together, as do
  daily-index sightings and their reconciliation row.
- Every SEC cycle and reconciliation first runs `recover_missing_events`, which
  derives events for complete filings that lack them (for example a database
  written by an interrupted older writer). It reuses stored discovery and
  details times and never duplicates a row.
- A Nasdaq poll row and its halt/resumption rows commit in one transaction. The
  persisted request time is committed before the request, so a crash still
  counts toward the 60-second limit and leaves a coverage gap, never an `ok`
  poll without rows or rows without a poll.

## Live-response verification

The December 4 New York evening smoke check on Windows used a separate
evidence root and process-local gates. The SEC Atom, three filing headers,
and December 3 daily form index returned HTTP 200. The Atom had 100 entries
and all three headers parsed. The live index wrapped the official column
heading across two adjacent lines. The parser accepts that layout and the
existing single-line layout while requiring the expected ordered columns.

The Nasdaq source returned HTTP 200 with the expected namespace URI
`http://www.nasdaqtrader.com/` and valid halt and resumption fields. The feed
can carry older halts as well as records from the current date. In-session
publication cadence, the provisional 5-minute stale limit, both sources'
95% coverage threshold, and unobserved filing item variants still require
evidence from normal collection windows. A single smoke check does not count
toward the 10-session milestone. Live response bodies stay on Windows.

Fixtures under `tests/fixtures/us_events/` are synthetic. Historical replay
must use retained point-in-time captures, never a later re-download.

## Milestone counter

`python -m scripts.report_us_event_logs --from YYYY-MM-DD --to YYYY-MM-DD`
reports, per XNYS session: SEC events by type/bucket/channel, discovery
minus acceptance and details minus discovery lags (p50/p95), late_observed and recovered_late counts, header
pending/unparsed counts, SEC feed coverage, daily-index reconciliation, halts,
resumptions, Nasdaq polls by status, verified coverage, gaps, stale polls and
collector errors. A finished session is `complete` when Nasdaq coverage and
(on EDGAR business days) SEC feed coverage (06:00-22:00 ET) are both at least
95% and the daily-index reconciliation for that date is `ok`. The current
session is `in_progress`. The target is 10 consecutive complete sessions.

## Windows release verification and collection runbook

On `DESKTOP-ORNLESD` in `D:\workspace\deepstock`, confirm a clean worktree and
fast-forward the reviewed GitHub `main` after server validation.

1. Run `D:\workspace\conda-envs\deepstock\python.exe -m pytest tests/test_us_sec_events.py tests/test_nasdaq_halts.py`.
2. Store the owner-supplied `DEEPSTOCK_SEC_USER_AGENT` in the local `.env` and
   keep `DEEPSTOCK_SEC_LIVE_ENABLED=false` and
   `DEEPSTOCK_NASDAQ_HALTS_LIVE_ENABLED=false`. Run each collector with `--once`
   and an isolated `--root`. Require exit code 2, `blocked_not_enabled` and zero
   provider requests for both. Verify the status and coverage report against
   that same temporary root.
3. At the first live check, enable the two local switches and start with a
   fresh pilot evidence root. Run the following manual checks before scheduling:

   ```text
   D:\workspace\conda-envs\deepstock\python.exe -m scripts.collect_nasdaq_halts --once
   D:\workspace\conda-envs\deepstock\python.exe -m scripts.collect_sec_disclosures --once
   D:\workspace\conda-envs\deepstock\python.exe -m scripts.collect_sec_disclosures --reconcile-daily-index previous
   D:\workspace\conda-envs\deepstock\python.exe -m scripts.collect_sec_disclosures --status
   D:\workspace\conda-envs\deepstock\python.exe -m scripts.collect_nasdaq_halts --status
   ```

   Check each retained capture against the source contracts and verify any
   parser changes against the retained response before scheduling.
4. Run `python -m scripts.install_us_event_tasks` with the persistent live
   gates disabled. Verify the three registered tasks, then enable both gates.
   Task Scheduler design (separate tasks, current-user S4U like the
   existing observers, working directory `D:\workspace\deepstock`, "do not
   start a new instance", restart-safe through the per-collector file lock):

   | Task | Action | China-time triggers (Mon-Fri) | Stop after |
   | --- | --- | --- | --- |
   | `Deepstock_US_Halts` | `-m scripts.collect_nasdaq_halts --loop --until-et 20:05` | 15:55, repeat every 30 min for 18 h | 18 h |
   | `Deepstock_US_SEC` | `-m scripts.collect_sec_disclosures --loop --until-et 22:05` | 17:55, repeat every 30 min for 18 h | 18 h |
   | `Deepstock_US_SEC_Index` | `-m scripts.collect_sec_disclosures --scheduled-index` | 17:25, repeat every 5 min for 90 min | 3 min |

   The repeating weekday triggers cover both New York daylight and standard
   time. The collectors exit with `outside_window` before their respective
   New York windows. Task Scheduler ignores a new instance while a loop is
   running. The repeats restart a crashed loop within 30 minutes. Each loop
   stops itself at the end of its New York window. The index task runs only
   from 05:25 through 05:50 ET on EDGAR business days, retrying incomplete
   reconciliations and skipping dates already recorded as successful. Header
   requests are deferred to the main SEC loop so the shared SEC lock is free
   before 05:55 ET. A missed reconciliation can be rerun manually with an
   explicit `YYYY-MM-DD`. Scheduler console logs are local under
   `artifacts/us_sec_events/scheduler/`. The first prospective session is
   December 7, 2026. Isolated smoke evidence is excluded.
5. Run `-m scripts.report_us_event_logs` daily and review the counter. The
   scheduled-result receipt allowlist does not include these tasks yet; adding
   them is a separate reviewed change.
