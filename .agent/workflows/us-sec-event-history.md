# US SEC Event History Study (`us_sec_event_history_v1`)

## Status

- Policy: `config/us_sec_event_history_v1.json` (market `US`). Research
  evidence only: no signals, plans, paper or live orders.
  `paper_authorized=false`, `live_authorized=false`.
- Plan: `docs/research/us-sec-event-research-plan-20261208.md`, approved by
  the owner on 2026-12-08 with the decisions below.
- Relation to the live pilot: the history study reuses the pilot's frozen v1
  horizon, benchmark, costs, development/holdout split, event set, session
  rules and taxonomy. It never writes to the pilot database. The pilot's rule
  "historical replay must use retained point-in-time captures" still governs
  the pilot; this separate policy id carries the archive rule.
- Registry/catalog: not registered. Registration waits for the first
  published results, as for the pilot.

## Owner decisions (2026-12-08)

1. Use the historical SEC EDGAR archive with a conservative publication delay
   and strict point-in-time controls.
2. Limit the initial study to historical S&P 500 constituents.
3. Initial AI analysis budget: USD 100.
4. Use the free Kenneth French factors and the Loughran-McDonald dictionary.
5. Prioritise filings published after the AI model's training cutoff for
   independent validation; anonymisation cannot fully remove leakage.
6. Week 6 and week 11 stopping rules unchanged.

Still open: whether deployability is judged on long-only/avoid versions
(proposed), the target metric, and the capital used for capacity checks.

## Preregistration

The hypotheses H1-H7, variant budgets (at most 4 each), Stage 1 and holdout
pass rules, multiple-testing control (Holm across the primary family at 0.05
with t >= 3; Benjamini-Hochberg q = 0.10 for secondary and AI variants;
deflated Sharpe from the ledger trial count), nulls, costs and stop rules are
frozen in the policy file. The commit that adds this document and the policy
is the preregistration: no event return was computed before it.
Policy file SHA-256 at preregistration:
`79d4210b2bdead8df836dbd0df00dfe288af23960c324c5490c1426d628fb457`.
Any change needs a written amendment before the affected data are seen and a
new ledger amendment id; editing v1 in place is not allowed.

## Research kit (`src/deepstock/research/`)

| Module | Purpose |
| --- | --- |
| `eventstudy.py` | Open(t)-to-close(t+hold-1) TR returns, shrunk 60-session beta ending t-1, v1 cost tiers (base about 20 bp, stress about 45 bp, large gap 50 bp entry), short borrow, explicit statuses (`unpriceable_entry`, `beta_insufficient`, `horizon_incomplete`, `no_price_history`), delisting truncation with adverse 30% terminal stress |
| `stats.py` | Cluster-robust means (by decision session), OLS with Newey-West or clustered errors, Holm, Benjamini-Hochberg, deflated Sharpe, minimum detectable effect, fold sign share, top-1% trim test |
| `nulls.py` | Pseudo-event dates (±250 sessions, ±10-session guard around same-family events) and size-matched random firms |
| `calendar_time.py` | Equal-weight calendar-time portfolios of open positions and factor alpha |
| `gates.py` | Stage 1 criteria, Holm family gate, one-shot holdout gate |
| `ledger.py` | Append-only hash-chained trial ledger with per-hypothesis variant budgets |
| `pit.py` | Leakage guards: availability before cutoff, outcome prices not before entry, PIT membership |
| `factors.py` | Kenneth French daily factor parser (decimals) |
| `lexicon.py` | Loughran-McDonald categories as of the event year, tone |

Validation (`tests/test_research_kit.py`): recovery of an injected 0.5%
effect on about 2,000 synthetic events, false-positive rate near 5%, Holm/BH
reference values, ledger tamper and budget refusal, leakage guards failing on
a deliberately leaked fixture. Reproducing the recorded Granville null p and
SPY mean-reversion result needs the Windows ledgers and is a separate check.

## Historical data build (Windows)

All stages use the gated `SecClient` at 2 requests/second with the existing
SEC contact; responses are captured before parsing. Output root
`artifacts/research/us_sec_event_history/` (ignored by Git).

```text
D:\workspace\conda-envs\deepstock\python.exe -m scripts.export_norgate_security_master --membership-capture <S&P 500 effective capture> --output artifacts\research\us_sec_event_history\security-master.csv
D:\workspace\conda-envs\deepstock\python.exe -m scripts.build_sec_event_history index --start 2014-01-02 --end 2026-12-07
D:\workspace\conda-envs\deepstock\python.exe -m scripts.build_sec_event_history crosswalk --security-master artifacts\research\us_sec_event_history\security-master.csv --membership-capture <capture>
D:\workspace\conda-envs\deepstock\python.exe -m scripts.build_sec_event_history submissions
D:\workspace\conda-envs\deepstock\python.exe -m scripts.build_sec_event_history crosswalk --security-master ... --membership-capture <capture>
D:\workspace\conda-envs\deepstock\python.exe -m scripts.build_sec_event_history calibrate --sample 500
D:\workspace\conda-envs\deepstock\python.exe -m scripts.build_sec_event_history check-live --live-root artifacts\us_sec_events
D:\workspace\conda-envs\deepstock\python.exe -m scripts.build_sec_event_history events --live-root artifacts\us_sec_events --membership-capture <capture>
D:\workspace\conda-envs\deepstock\python.exe -m scripts.fetch_french_factors
```

Rules enforced by the code:

- `calibrate` compares `data.sec.gov` submissions `acceptanceDateTime` and
  `items` with filing headers for a random 500-filing sample. Exactly one
  encoding must match 100% of pairs and every item list must match;
  otherwise `events` refuses to run.
- `crosswalk` maps Norgate symbols to CIKs by ticker and normalised name with
  date overlap; ambiguous symbols stay unmapped until a reviewed entry is
  added to `config/us_sec_event_history_crosswalk_overrides.json`. Target:
  at least 98% of S&P 500 member-sessions mapped (`crosswalk-report.json`).
- `events` sets `lag = max(30, ceil(p99 live discovery/details delay))`,
  derives availability and sessions with the pilot's rules, keeps only
  firms that are index members on the decision session, and asserts the
  PIT guards before writing `events-lag<N>.csv.gz`.
- `check-live` requires every live pilot 8-K since 2026-12-07 to appear in
  the archive build with equal items and acceptance time.

Run the history download outside the live SEC window where possible; the
2 requests/second pacer plus the pilot's 5 stays under SEC's 10/second limit
in any case.

## AI evaluation

Budget USD 100, stop at the cap. Pinned model id, temperature 0, JSON schema,
immutable outputs keyed by prompt hash and logged in the trial ledger.
Primary independent validation uses filings accepted after the pinned
model's published training cutoff; blinded development folds are secondary.
Leakage probes (re-identification, outcome recall) run before any return test.

## Milestones and gates

M0 preregistration and inventory, M1 research kit, M2 PIT dataset, M3 8-K
kill tests (week 6 gate), M4 AI extraction, M5 earnings/text hypotheses
(week 11 gate), M6 policy freeze and one-shot holdout, M7 shadow v2 design
only if a signal survives. Details and acceptance criteria are in the plan.
