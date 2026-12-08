# Deepstock: US SEC event research phase, implementation plan (for review)

Date: 2026-12-08. Planning only. No code, commits, schedules or live runs were changed.
Scope: US equities only, shadow-only, no orders, no ARC routing, strict point-in-time (PIT).
Code reference: `codex/main` `cdec295` on the London Mac. Note that the Mac's local `main` and `origin/main` are still at `7846a20` and the working tree is on `research/us-sec-event-shadow` `f160b16`, so new work must branch from `cdec295` (or a later fetched `main`), not from the Mac's local `main`.
Builds on: `/mnt/project-files/review/deepstock-independent-review-20261206.md` (Track 0 and Track A).
Window: 13 weeks, 2026-12-08 to 2027-03-05.

---

## 1. Summary

1. **The live pilot is a good operational base but cannot produce alpha evidence in this window.** `us_sec_event_shadow_v1` is collecting SEC 8-K and Nasdaq halt logs on Windows since the first prospective session on 2026-12-07. It has no prices, signals or registry entry, and a 10-session counter measures collection health, not returns. Even a year of forward events would be underpowered for the rare item types.
2. **The phase is a historical event study first, forward shadow last.** Ten years of EDGAR filings carry immutable acceptance timestamps, and Norgate holds survivorship-free PIT index membership and daily prices for delisted names. Together they support a proper PIT study at near-zero data cost. This needs one rule change from you: allow EDGAR archive data with a conservative availability lag, under a new policy id (§6.1). The live v1 pilot stays as it is.
3. **Seven preregistered hypotheses, a capped trial budget, and kill-by-default gates.** Primary tests use the already-frozen v1 horizon, beta-adjusted benchmark and cost tiers. Every variant goes into a trial ledger. Promotion needs t ≥ 3 after multiple-testing control, positive net returns at stress cost and sign stability across years.
4. **AI is evaluated in three layers, cheapest and most credible first:** (a) extraction accuracy against a hand-checked gold set, (b) incremental predictive information over rule-based features on blinded text, and (c) net economic value on filings the model cannot have seen (accepted after its training cutoff). Because the model's training data overlap the frozen 2025–2026 holdout, AI claims are only accepted on post-cutoff or blinded evidence.
5. **Honest prior.** For S&P 500 large caps, published 8-K drift effects are small, and many are below a 20–45 bp round trip. I put the odds of at least one rule-based signal surviving net of cost at about 20–30%, and the odds that AI adds statistically detectable net alpha on top of good rule features in this window at about 10–20%. The phase is designed so a negative answer arrives by week 6 for 8-K items and week 11 for the whole family, and so the PIT text pipeline is reusable either way.

---

## 2. Review of the existing SEC event shadow pilot

### 2.1 What exists (on `codex/main` `cdec295`)

| Component | Location | State |
|---|---|---|
| Policy (frozen v1) | `config/us_sec_event_shadow_v1.json` | Cutoff 09:00 ET, horizon open t to close t+4, beta-adjusted vs SPY (60-session beta, shrunk 0.67/0.33), costs 2.5 bp commission (min USD 1), open slippage 10/25/50 bp, exit 5/15 bp, capacity 1% of prior volume, development 2015–2024 with yearly walk-forward and 5-session embargo, holdout 2025-01-01 to 2026-12-31, event set 2.02, 5.02, 4.02, 2.06, 1.01 |
| SEC client and parsers | `src/deepstock/data/sec_edgar.py` | Gated by three env switches, at most 5 req/s, manual redirects to sec.gov only, every response captured before parsing, XML entity rejection |
| Event logic | `src/deepstock/strategies/us/sec_events/` (`sessions.py`, `taxonomy.py`, `events.py`, `collector.py`) | EDGAR business days, 17:30 ET after-hours rule, XNYS decision session, availability = max(public, discovery, details), buckets, amendment linking, 3-day clusters, insert-only events |
| Halts | `src/deepstock/data/nasdaq_halts.py` | 60 s pacing, coverage and staleness accounting, verified absence |
| Ops | `scripts/collect_sec_disclosures.py`, `collect_nasdaq_halts.py`, `report_us_event_logs.py`, `install_us_event_tasks.py` | Three Windows tasks; scheduled live collection authorised 2026-12-05; first prospective session 2026-12-07 |
| Tests | `tests/test_us_sec_events.py`, `test_nasdaq_halts.py`, `test_us_event_scheduler.py` | Synthetic fixtures; 49 SEC/Nasdaq tests passed on Windows |

### 2.2 Strengths worth keeping

- The timing model is the hard part of any 8-K study, and it is already specified carefully: acceptance time, the 17:30 ET dissemination rule, EDGAR vs NYSE holiday differences, late-observed buckets and amendment handling. The historical study should reuse `sessions.py`, `taxonomy.py` and `events.py` unchanged, so history and live use identical event semantics.
- Capture-before-parse, insert-only events and atomic writes mean the live log can later serve as a clean calibration and audit set for the historical data.
- The v1 horizon, benchmark and costs were frozen before any return was seen. That makes them a legitimate preregistered primary test.

### 2.3 Gaps and risks found

| # | Gap | Effect | Proposed handling |
|---|---|---|---|
| G1 | "Historical replay must use retained point-in-time captures, never a later re-download" | Blocks any study of 2015–2024 | New research policy `us_sec_event_history_v1` that allows archive acceptance times plus a lag (§6.1). Live v1 unchanged |
| G2 | The collector reads filing headers only, not the 8-K body or exhibits (99.1 press releases) | No text for AI or dictionary features | New archive document fetcher (history) and a later, separately reviewed live body fetch (M7) |
| G3 | No security mapping from SEC CIK to Norgate symbol, and no PIT ticker history | Events cannot be priced | PIT CIK-to-Norgate crosswalk with a measured match rate (M2) |
| G4 | No price, beta, abnormal-return or cost engine for events | Nothing to test | Research kit v1 (M1) |
| G5 | Strategy not in registry or catalog; scheduled-task receipts not on the allowlist | Pilot health invisible in the usual digests | Register when the first results publish (as already planned); add receipts as a small reviewed ops change |
| G6 | Intraday freshness (Atom latency, stale limit, 95% coverage) not yet validated | Live availability lag unknown | Use the first 10–20 live sessions to measure discovery and details lags, and set the historical lag from them (§6.1) |
| G7 | Event set is 8-K only | Misses 10-Q/10-K text, XBRL fundamentals and Form 4 insider data, which have the stronger literature | Add as separate hypotheses with their own ledger entries (§4) |
| G8 | Frozen holdout 2025–2026 overlaps the training data of any current LLM | AI results on that holdout are contaminated | Holdout stays clean for rule-based tests; AI judged only on blinded and post-cutoff evidence (§7.4) |
| G9 | Holdout ends 2026-12-31 but data end 2026-12-07; long horizons need 60 sessions after the event | Last months unusable for long horizons | Holdout event window ends at the last date with a complete horizon (about 2026-09 for 60-day tests); record this before unblinding |
| G10 | Nasdaq halt feed coverage of NYSE-listed names is unverified | Halt flags may be incomplete for NYSE names | Halts are an exclusion and diagnostic flag only in this phase; verify coverage against a sample of known NYSE halts before relying on them |

---

## 3. Data plan: point-in-time requirements

### 3.1 Sources (existing subscriptions and free official sources only)

| Need | Source | PIT key | Notes |
|---|---|---|---|
| Filing list, form, items, acceptance time | EDGAR quarterly `full-index`/`daily-index`, `data.sec.gov/submissions` bulk (`submissions.zip`), filing `-index-headers.html` | `ACCEPTANCE-DATETIME` | Acceptance time is immutable. The bulk JSON is a later snapshot, so it is checked against headers (A2.2) |
| 8-K body and exhibits | EDGAR Archives | Acceptance time | About 10 req/s allowed by SEC fair-access policy; keep the pilot's 5 req/s pacer |
| 10-Q/10-K text | EDGAR Archives | Acceptance time | For the filing-change hypothesis (H6) |
| Fundamentals | SEC Financial Statement Data Sets (from 2009) and `companyfacts` API | `accepted` timestamp in `sub.txt` | Use the first-reported value; never a later restated value |
| Insider trades | SEC Insider Transactions Data Sets / Form 4 XML | Form 4 acceptance time | Optional H7 |
| Sector | SIC code from EDGAR submissions | Approximately PIT | SIC rarely changes; flag as a limitation. Norgate has no PIT sector history |
| Universe | Norgate "S&P 500 Current & Past" (PIT, effective membership contract `norgate-effective-membership-v1`) | Effective date | Check in M0 whether your Platinum tier also has S&P 400/600/1500 or Russell 1000/3000 Current & Past |
| Prices | Norgate daily OHLCV, raw and TOTALRETURN, no padding, delisted included | Session date | Windows only; outputs to the Mac are derived research tables, not raw Norgate exports (to confirm against your licence) |
| Market and sector benchmark | Norgate SPY and SPDR sector ETFs | Session date | |
| Halts | Live Nasdaq feed (pilot) | First observed | Prospective only; no history |
| Optional, not official | Kenneth French data library (factors), Loughran-McDonald dictionary | Published | Free academic sources. Needs your OK (§9); a Norgate-built alternative is the fallback |

Not available, and handled by design: intraday and opening-auction prices (entry is the official open after the 09:00 ET cutoff, so no intraday price is needed), consensus estimates (use earnings-announcement return and XBRL-based surprise proxies), PIT sectors (SIC approximation plus sector ETF benchmark).

### 3.2 PIT rules for the historical dataset

1. **Availability.** `hist_available_at = max(sec_public_at, acceptance + L)`, where `sec_public_at` follows the existing 17:30 ET rule and L is a conservative lag (§6.1). Decision session = the first XNYS session whose 09:00 ET cutoff is strictly after `hist_available_at`. Entry at that session's official open, exactly as v1.
2. **Universe membership** is evaluated on the decision session (member that day), using Norgate effective membership. No current-constituent lists anywhere.
3. **Delisted firms stay in.** Events whose horizon crosses a delisting use the last traded price plus a documented terminal-value rule: verified cash proceeds where the existing `terminal_events` evidence exists, otherwise last close as base and −30% for performance-related delistings as a stress case. Report the share of events affected; if it exceeds 2% of any hypothesis's events, the result is reported both ways.
4. **Fundamentals** are as first reported at their acceptance time. Restated values are only used after the restatement's own acceptance time.
5. **Beta and factor exposures** use data ending D−1 only.
6. **Text features** use only the document as filed; no later amendments, no company names in AI prompts during development (§7.4).
7. **Amendments never trigger** (v1 rule), and 8-K/A linking follows `events.py`.
8. **Leakage tests in CI.** Each derived table carries `available_at`; a test asserts every feature's `available_at` is before the decision cutoff and every price used is at or after the entry open.

---

## 4. Testable hypotheses (preregistered)

Each hypothesis names its economic source of edge, its rule-based baseline and its primary test. Primary tests use the frozen v1 settings (entry open t, exit close t+4, beta-adjusted vs SPY, v1 cost tiers). Longer horizons are secondary and logged as separate trials. Expected direction is stated before data are seen.

| ID | Event and signal | Economic mechanism | Direction | Rule baseline | AI feature (tested separately) |
|---|---|---|---|---|---|
| H1 | 8-K Item 4.02 non-reliance (restatement) | Investors underreact to accounting credibility shocks; forced selling by quality-screened funds lags | Short / avoid; negative drift t..t+20 | Item code alone; size of restated periods (count) | Severity: periods affected, revenue vs non-cash, auditor-initiated, fraud language |
| H2 | 8-K Item 5.02 CEO/CFO departure | Abrupt departures signal bad private news; planned retirements do not | Abrupt: negative | Keywords: "effective immediately", "resign", absence of successor, no "retire" | Abrupt vs planned classification; interim successor; disagreement language |
| H3 | 8-K Item 2.02 earnings release, earnings-announcement return (EAR) as surprise proxy | Post-earnings drift: slow incorporation of earnings news | Top EAR decile long, bottom short; t+1..t+60 secondary | EAR decile using day t−1..t+1 abnormal return, entry after the window | None (pure price) |
| H4 | 8-K Item 2.02 release text: guidance change and tone | Guidance revisions and tone carry information beyond the headline number | Raise/positive long, cut/negative short | Loughran-McDonald net tone; regex for "raises/lowers guidance/outlook" | Structured guidance direction and magnitude; EPS and revenue vs prior-year from exhibit 99.1 |
| H5 | 8-K Item 2.06 material impairment | Impairments reveal deteriorating asset value; partial underreaction | Negative | Item code; impairment size vs market cap (regex number extraction) | Impairment size, recurrence, goodwill vs operating asset |
| H6 | 10-Q/10-K text change vs the firm's prior filing ("lazy prices") | Investors ignore changes buried in long filings | Low similarity underperforms; monthly rebalance | Cosine or Jaccard similarity of risk-factor and MD&A sections | Classify the nature of changes (new risk, litigation, going concern) |
| H7 (optional) | Form 4 open-market insider purchases, clustered (≥2 insiders in 30 days) | Insiders have private information; purchases are more informative than sales | Long | Count and dollar value | None in this phase |

**Item 1.01 (material agreements)** stays in the v1 event set but is a *diagnostic*, not a hypothesis: the item is too heterogeneous for a signed prior. Item 1.01 results do not count towards any pass.

**Trial budget.** Seven primary hypotheses, each with at most 4 preregistered variants (for example horizon or size bucket), for at most 28 logged trials in the development phase, plus AI variants (§7). Anything beyond the budget needs a written amendment before its data are seen.

---

## 5. Methods: statistics, costs and validation

### 5.1 Abnormal returns and portfolio construction

- **Primary:** v1 beta-adjusted return (stock total return minus shrunk 60-day beta x SPY total return) from entry open to exit close.
- **Robustness (required before promotion):** (a) sector-ETF-adjusted return using the SIC-mapped SPDR ETF; (b) characteristic-matched return vs a size and 12-1 momentum matched portfolio built from the same PIT universe; (c) calendar-time portfolio alpha: form the daily long, short or long-short portfolio of all open event positions and regress on market (and on size, value and momentum factors if §9 approves Ken French data, otherwise Norgate-built factors). Calendar-time alpha is the implementable test and handles event clustering.
- **Standard errors** clustered by decision date; for overlapping horizons, Newey-West in calendar time.

### 5.2 Nulls

- **Pseudo-event null:** for each real event, sample a random non-event date for the same firm within ±250 sessions (excluding ±10 sessions of any 8-K in the same item family), 1,000 draws. The real statistic must exceed the null 95th percentile.
- **Random-firm null:** same date, random PIT universe member matched on size decile.

### 5.3 Costs (v1 tiers, plus checks)

| Tier | Entry | Exit | Commission | Round trip |
|---|---|---|---|---|
| Base | 10 bp | 5 bp | 2.5 bp x 2 | ≈20 bp |
| Stress | 25 bp | 15 bp | 2.5 bp x 2 | ≈45 bp |
| Large gap (abs open gap > 5%) | 50 bp | as tier | as tier | ≈60–70 bp |

Short legs add a borrow cost of 50 bp per year for general collateral as a placeholder, and are reported separately because you may not short in practice; the long-only or avoid-list version of each signal is also reported. A daily-data spread estimate (Abdi-Ranaldo or Corwin-Schultz) checks that the 10 bp base is not too optimistic for any mid-cap expansion. Capacity: at most 1% of prior-session volume, reported at your stated deployable capital (§9).

### 5.4 Power, computed before looking at returns

With daily abnormal volatility of about 2% for S&P 500 names, the 5-session CAR has a standard deviation of roughly 4.5%. The minimum detectable mean CAR at t = 3 is about 3 x 4.5% / √N:

| Events N | Minimum detectable 5-day CAR (t = 3) | vs 2x base round trip (40 bp) |
|---|---|---|
| 150 (typical 4.02 count, to be measured) | ≈1.1% | Only large effects detectable |
| 500 | ≈0.6% | Borderline |
| 2,000 | ≈0.3% | Adequate |
| 20,000 (2.02 releases) | ≈0.1% | Ample |

M2 replaces these with measured counts and dispersions before any return is computed. Any hypothesis whose MDE exceeds 2x stress cost after M2 is either merged into a broader universe (if Norgate allows) or demoted to descriptive, and that decision is logged.

### 5.5 Multiple-testing control

- **Trial ledger** (append-only, one row per trial: hypothesis, variant, data hash, code commit, prompt hash for AI, statistic, p-value, date run). Nothing is run outside the ledger.
- **Primary family:** Holm correction across the 7 primary tests at α = 0.05, plus the absolute hurdle t ≥ 3.
- **Secondary and AI variants:** Benjamini-Hochberg at q = 0.10, reported as exploratory.
- **Strategy level:** deflated Sharpe ratio using the ledger's total trial count; must be > 0 (probability > 0.95).

### 5.6 Out-of-sample design

- **Development** 2015-01-01 to 2024-12-31, yearly walk-forward folds with 5-session embargo (v1 as frozen). 2014 is used only for beta and similarity warm-up.
- **Policy freeze:** at the end of development, the surviving rule set, horizon and costs are written into `us_sec_event_history_v1` with a hash, committed before the holdout is touched.
- **Holdout** 2025-01-01 to the last date with a complete horizon (about 2026-11 for 5-day tests and 2026-09 for 60-day tests), run exactly once for rule-based signals.
- **Post-cutoff AI window:** filings accepted after the training cutoff of the model used (for Claude Opus 5.5, June 2026), through the end of the phase. This is the only clean window for AI-only signals (§7.4).
- **Forward shadow:** 20–40 sessions on the live pilot, judged on operations and tracking, not returns.

### 5.7 Pass and kill rules per hypothesis

**Stage 1 (development, kill test) passes only if all hold:**
1. Mean net CAR (base cost) > 0 and gross CAR > 2x base round trip.
2. t ≥ 3 with date-clustered errors and survives Holm across the primary family.
3. Beats the pseudo-event null 95th percentile.
4. Same sign in ≥ 70% of yearly folds, and positive net at stress cost.
5. Calendar-time alpha t ≥ 2 after market (and factor) adjustment.
6. Not driven by one year or by less than 10% of events (drop the top 1% of contributions and re-test).

**Holdout passes** if the frozen rule keeps the predicted sign, net CAR at base cost is > 0, and the holdout estimate is within the development 95% confidence interval. A holdout fail retires the signal; there is no second holdout.

---

## 6. Decisions on PIT design

### 6.1 Historical availability lag (requires your approval)

Proposal: `hist_available_at = max(sec_public_at, acceptance + L)` with L = max(30 minutes, p99 of the live pilot's details-minus-acceptance lag over the first 10 complete sessions). Because the decision cutoff is 09:00 ET and entry is the next open, L only matters for filings accepted between about 08:00 and 09:00 ET (and, for the timing bucket, near the 16:00 close). Sensitivity runs with L = 2 hours and with "next session only" are logged as trials. The live v1 policy and its "retained captures only" rule stay unchanged; the new policy id carries the archive rule.

### 6.2 Same-day reaction is out of scope

Filings accepted during market hours are traded at the next open, after the market has reacted. This is conservative, needs no intraday data, and matches what you could actually do with a 09:00 ET decision. The study therefore tests *drift after the reaction*, not the reaction itself. The intraday-timing share is reported as a diagnostic.

---

## 7. AI vs rule-based evaluation

### 7.1 What AI can plausibly add

| Channel | What it does | Prior value | How it is measured |
|---|---|---|---|
| A. Research throughput | Agents build the kit, replicate literature and run kill tests quickly | High, already proven on engineering | Median time-to-kill per hypothesis (target < 7 working days) |
| B. Structured extraction | Turn unstructured filing text into facts: guidance direction, EPS vs prior year, abrupt vs planned departure, restatement severity | Moderate to high; the most credible edge | Accuracy vs a gold set; incremental IC over rule features |
| C. Direct judgment | "Will this stock outperform?" scores | Low and most prone to leakage | Only on post-cutoff filings; treated as exploratory |

### 7.2 Benchmarks AI must beat

For each AI feature there is a rule baseline built from the same text: item code alone; regex and keyword rules (H2, H4, H5); Loughran-McDonald tone (H4); filing similarity (H6). The comparison is always "rules" vs "rules + AI" on the same events, costs and folds, never AI vs nothing.

### 7.3 Protocol

1. **Gold set (M4).** 300 filings stratified across H1, H2, H4 and H5 (about 75 each), labelled by a rules-and-schema pass, then independently by a second model run, with every disagreement and a random 20% of agreements checked by you (estimated 4–6 hours of your time). Target agreement and the labelling guide are fixed before AI runs.
2. **Extraction prompts** are versioned, use a fixed model id, temperature 0 and a JSON schema; every output is stored immutably with prompt hash and model id in the ledger. Prompts are tuned on 100 gold items and scored once on the other 200.
3. **Blinding during development:** company names, tickers, CIKs, executive names, addresses and absolute dates are replaced with placeholders; numeric values are kept. Prompts never include price data.
4. **Leakage probes** before any AI feature is used for returns: (a) re-identification: ask the model to name the company and year from 200 blinded texts; if it succeeds for more than 5% above a random-guess baseline, the blinding is strengthened and re-tested; (b) outcome recall: ask the model for the stock's next-month return direction from the blinded text without any analysis instruction; accuracy significantly above 50% on pre-cutoff events but not on post-cutoff events is treated as memorisation, and pre-cutoff AI return results are then discarded.
5. **Predictive tests:** within each hypothesis, regress beta-adjusted CAR on rule features, then add the AI feature. Report incremental rank IC, incremental R² and the change in net calendar-time alpha, with date-clustered errors.
6. **Clean evaluation:** AI-only or AI-improved signals are judged on (i) blinded development folds and (ii) the post-cutoff window. Because the post-cutoff window will hold few events (for example a few hundred 2.02 releases per month across the S&P 500 but very few 4.02s), the post-cutoff test is a sign-consistency and direction check, not a t ≥ 3 test. AI is only promoted to a trading input if both (i) passes Stage 1 and (ii) has the same sign and at least half the development effect size.

### 7.4 How "AI value" is reported

A single table at the end of M6 answers your question 6 with numbers:

| Metric | Rule baseline | Rules + AI | Difference and CI |
|---|---|---|---|
| Extraction accuracy / F1 (gold set) | | | |
| Incremental rank IC (dev, blinded) | | | |
| Net calendar-time alpha, bp per year (dev) | | | |
| Post-cutoff sign agreement | | | |
| Deflated Sharpe | | | |
| Cost per 1,000 filings (USD) and latency | | | |
| Leakage probe results | | | |

The decision rule: AI is adopted as a **trading input** only if the incremental net alpha clears §7.3 step 6; as a **data-extraction tool** if extraction F1 beats the rule baseline by at least 10 points at acceptable cost; otherwise its role stays research engineering.

---

## 8. Milestones (13 weeks)

Week 1 starts 2026-12-08. US market holidays on 12-25 and 01-01 are planning slack.

| # | Weeks (dates) | Milestone | Main outputs | Acceptance criteria |
|---|---|---|---|---|
| M0 | 1 (12-08 to 12-14) | Decisions, preregistration and data inventory | Your answers to §9; preregistration doc (this plan's §4–§7 frozen with a hash); Norgate tier probe (which Current & Past index watchlists exist, symbol and delisted counts); EDGAR bulk feasibility note | Preregistration committed before any return is computed; Norgate universe list recorded; trial ledger schema agreed |
| M1 | 1–3 (to 12-28) | Research kit v1 (Track 0) | Event-study engine (v1 beta, CAR, calendar-time alpha), pseudo-event and random-firm nulls, cost tiers, power calculator, Holm/BH, deflated Sharpe, append-only trial ledger, PIT leakage assertions | (a) Recovers an injected synthetic effect of 0.5% on 2,000 events with t within ±0.5 of theory; (b) zero false positives at 5% ± 1.5% over 200 null simulations; (c) reproduces the recorded Granville random-null p within ±0.05 and SPY mean reversion OOS 2.85% annualised; (d) leakage assertions fail on a deliberately leaked test fixture |
| M2 | 2–4 (to 01-04) | PIT historical event and price dataset | 8-K list 2014–2026 with acceptance, items, availability, decision session; CIK-to-Norgate crosswalk; Norgate price panel for the universe; 2.02/4.02/5.02/2.06 body and exhibit text; event counts and MDE table | (a) ≥ 98% of 8-K filers that were S&P 500 members on the filing date map to a Norgate symbol, with every unmatched case listed; (b) 500 random filings: bulk-JSON acceptance time and items equal the filing header in 100% (any mismatch class is explained and resolved before use); (c) live-vs-archive check: every event the pilot captured since 12-07 appears in the historical build with the same items, and archive acceptance equals live header acceptance; (d) no use of current constituent lists (test); (e) MDE table produced before returns |
| M3 | 4–6 (to 01-18) | Rule-based 8-K kill tests: H1, H2, H3, H5 | Development results on v1 horizon plus logged secondaries; null distributions; cost sweep; fold table | Each hypothesis has a pass or kill against §5.7, recorded in the ledger. **Week 6 gate:** if no 8-K item hypothesis passes Stage 1, the 8-K price-reaction line stops (review rule) and capacity moves to M5 |
| M4 | 5–9 (to 02-08) | AI extraction and blinded evaluation | Gold set; versioned prompts; blinded extraction for H1, H2, H4, H5 development filings; leakage probe report; incremental-IC results | Gold set fixed before scoring; leakage probes run before any return regression; extraction F1 and incremental IC reported for every AI feature with CIs; total AI spend within the approved cap |
| M5 | 6–10 (to 02-15) | Earnings and filing-text hypotheses: H4, H6 (H7 optional) | XBRL first-reported fundamentals (shared with Track B); 10-Q/10-K section similarity; H4 rule vs AI | Same Stage 1 rules; H6 additionally reported as a monthly long-short calendar-time portfolio. **Week 11 gate:** if M3 and M5 together have no Stage 1 pass, the US event family is retired and capacity moves to Tracks B and D |
| M6 | 10–11 (to 02-22) | Policy freeze and one-shot holdout | `us_sec_event_history_v1` frozen with hash; holdout run once; AI post-cutoff sign check; AI value table (§7.4) | Freeze commit precedes the holdout run (git order checked); holdout result recorded whatever it is; no parameter changes after the run |
| M7 | 11–13 (to 03-05) | Shadow v2 design and operations check (only if a signal survives M6) | Reviewed change adding prices and signals to the pilot as a new policy id (no orders); 20–40 session tracking plan; phase report and go/no-go | Shadow decisions saved by 09:25 ET on ≥ 95% of sessions; simulated vs shadow entries within a predeclared tracking band; returns explicitly not a gate. If nothing survives M6, M7 is the closing report instead |

Live pilot in parallel: keep `us_sec_event_shadow_v1` collecting. Use its first 10 complete sessions for the lag calibration (§6.1) and the live-vs-archive check (M2c). Pilot ops work is limited to fixes and the receipt allowlist change.

### 8.1 Phase stop rules

- **Per hypothesis:** over its 5-working-day kill-test budget without a pass → retired, not extended. One pre-data amendment is allowed and logged.
- **Week 6:** no 8-K item passes Stage 1 → stop the 8-K price-reaction line.
- **Week 11:** no Stage 1 pass across H1–H6 → retire the US event family for this cycle; document the negative result; capacity to Track B (multi-factor baseline) and Track D (screens).
- **Holdout fail** → retire that signal; no re-tuning on the holdout.
- **AI:** if leakage probes show memorisation that blinding cannot remove, pre-cutoff AI return results are discarded and AI is judged on post-cutoff data only. If AI spend reaches the cap before M4 completes, stop and report.
- **Data:** if the crosswalk match rate is below 95% after one week of work, restrict to matched firms and report the bias, rather than building more data tooling.

---

## 9. Decisions needed from you

1. **Approve the archive rule:** a new research policy `us_sec_event_history_v1` that allows EDGAR archive acceptance times with the lag in §6.1, leaving the live v1 rule untouched. (Required for everything after M1.)
2. **Universe:** S&P 500 only, or also S&P 400/600 or Russell 1000 PIT if your Norgate tier includes them (I'll confirm in M0). Mid caps raise power and likely effect size but also costs.
3. **AI budget and model:** approve an LLM API budget cap for M4 (my estimate: about 30–60 million input tokens for blinded extraction of 2.02/4.02/5.02/2.06 development filings with exhibits, plus gold-set and probe runs; I will price it against the current list price before spending) and confirm the model family. Batch processing and a pinned model id are proposed.
4. **Free academic sources:** may we use the Kenneth French factor library and the Loughran-McDonald dictionary? They are free but not official. If not, factors are built from Norgate data and tone uses a small in-house word list.
5. **Short side:** report long-short results for research, but judge deployability on long-only or avoid-list versions? (Recommended, since no live shorting is planned.)
6. **Objective and capital** (open from the Dec 6 review): beta-adjusted alpha or information ratio as the target metric, and the deployable capital used for capacity and minimum-commission effects.
7. **Gold-set review time:** about 4–6 hours of your time in weeks 5–6.

---

## 10. Resource requirements

| Resource | Use | Estimate |
|---|---|---|
| Windows quant machine | Norgate extracts (prices, membership, possibly broader universes); live pilot keeps running | 2–4 batch runs of a few hours each in M0–M2; then light weekly refreshes |
| London Mac | Development, research kit, analysis on derived tables | Existing conda env `deepstock` (Python 3.12); you run any package installs (Claude Code settings block installers) |
| Storage | EDGAR headers, 8-K bodies and exhibits; 10-Q/10-K text; XBRL data sets; derived price tables | ≈ 30–80 GB depending on 10-K/10-Q coverage |
| SEC requests | Historical download at the existing 5 req/s cap with the declared User-Agent | 8-K bodies and exhibits for about 50–60k filings: about 1–2 days of paced downloads; 10-Q/10-K text: a few more days; bulk index and XBRL files are single downloads |
| LLM API | Blinded extraction, gold-set second labeller, leakage probes | Capped budget per §9.3 |
| Agent sessions | Kit, data build, tests, analysis, reviews | Roughly 60% of project capacity for 13 weeks (Track 0 plus Track A share from the Dec 6 review) |
| Your time | M0 decisions (≈1 h), gold-set review (4–6 h), milestone reviews at M2, M3, M6 (≈1 h each), M7 go/no-go | ≈ 10–12 hours over the phase |
| Data subscriptions | None new | Norgate (existing), SEC (free) |

---

## 11. Deliverables and reporting

- In-thread English reports at M0, M2, M3 (week 6 gate), M5 (week 11 gate), M6 (holdout and AI value table) and M7.
- Repo artefacts on a new branch from `codex/main` `cdec295` or later: research kit module and tests, preregistration and trial ledger, historical policy config, data-build scripts (Windows-only Norgate steps clearly separated), result reports under `artifacts/`.
- No changes to live collectors, schedules or the v1 policy without a separate, reviewed change and your go-ahead.

## 12. Key risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| Effects real but below cost in S&P 500 | High | Report long-only/avoid versions; consider mid-cap universe; stop at gates |
| CIK-to-symbol mapping errors bias returns | Medium | Match-rate acceptance, manual review of unmatched, exclusion test |
| Bulk EDGAR metadata differs from original headers | Low–medium | 500-filing header check, live-vs-archive comparison |
| LLM memorisation inflates AI results | High for pre-cutoff | Blinding, re-identification and outcome-recall probes, post-cutoff evaluation |
| Small post-cutoff sample | Certain | Treat as sign check only; continue forward collection after the phase |
| Scope creep into infrastructure | Medium (history of the project) | 10% ops cap, no new collectors without a Stage 1 pass |
