"""Append-only aggregate report linked to an existing run; creates no metrics."""
from __future__ import annotations

import hashlib
import json

from deepstock.web.models import ProgressEvent, ResearchReport, ResearchRun

REPORT_TYPE = "granville_us_ledger_history_audit"
TOP_KEYS = {"id", "strategy_id", "report_type", "as_of_date", "source_run_id", "source_run_sha256", "source_summary_sha256",
            "config", "code_provenance", "cycles_sha256", "captured_at_utc", "ledgers", "history", "diagnostic_only",
            "new_backtest", "paper_authorized", "live_authorized"}
SECURITY_KEYS = {"symbol", "assetid", "first_quote", "last_quote", "quote_lifetime_outside_scope", "outside_quote_lifetime_sessions",
                 "pre_member_warmup_outside_lifetime_sessions", "effective_member_sessions", "observed_price_sessions",
                 "missing_price_sessions", "member_missing", "pre_member_warmup_missing", "other_internal_missing", "unknown_membership",
                 "status", "blocking_reason", "member_version", "price_version", "metadata_version", "price_raw_sha256", "price_clean_sha256", "member_raw_sha256", "member_clean_sha256"}


def validate_publication(value, cfg):
    if (set(value) != TOP_KEYS or value["strategy_id"] != "granville_stock_portfolio" or value["report_type"] != REPORT_TYPE or
            value["config"] != cfg or not value["diagnostic_only"] or value["new_backtest"] or
            value["paper_authorized"] or value["live_authorized"]):
        raise ValueError("Invalid diagnostic-only fixed publication boundary")
    for key in ["source_run_sha256", "source_summary_sha256", "cycles_sha256"]:
        if len(value[key]) != 64 or any(c not in "0123456789abcdef" for c in value[key]):
            raise ValueError("Invalid immutable audit hash")
    cases = value["ledgers"]["cases"]
    expected = {(v, e, c) for v in cfg["variants"] for e in cfg["exit_policies"] for c in ["base", "stress"]}
    if len(cases) != 12 or {(c["variant"], c["exit_policy"], c["cost_case"]) for c in cases} != expected:
        raise ValueError("All twelve original cases required")
    for case in cases:
        if set(case).difference({"variant", "exit_policy", "cost_case", "source_status", "status", "blocking_reason", "diagnostics", "artifact_hashes"}):
            raise ValueError("Nonaggregate ledger publication")
        if case["status"] not in {"diagnosed", "source_blocked", "diagnostic_failed"}:
            raise ValueError("Invalid diagnostic status")
        if case["status"] != "diagnosed" and (not case.get("blocking_reason") or "diagnostics" in case):
            raise ValueError("Failed audit cannot fabricate statistics")
        if case["source_status"] not in {"completed", "blocked"} or (case["source_status"] == "blocked") != (case["status"] == "source_blocked"):
            raise ValueError("Original case status changed")
        if case["status"] == "diagnosed":
            stats = case["diagnostics"]
            if set(stats["periods"]) != {"full", "2025", "2026_ytd"} or not stats["verification"]["marks_verified"]:
                raise ValueError("Full/year/marked-account audit required")
    pairs = value["ledgers"]["cost_path_pairs"]
    if len(pairs) != 6 or {(p["variant"], p["exit_policy"]) for p in pairs} != {(v, e) for v in cfg["variants"] for e in cfg["exit_policies"]}:
        raise ValueError("All actual-path cost pairs required")
    history = value["history"]
    history_keys = {"start", "end", "calendar", "sessions", "calendar_sha256", "historical_list_count", "membership_version",
                    "membership_manifest_sha256", "inventory_version", "inventory_manifest_sha256", "membership_contract", "coverage_totals",
                    "securities", "verification_failures", "outside_quote_lifetime_count", "terminal_evidence_gaps", "plan", "research_input_status",
                    "execution_evidence_gaps", "full_strategy_admitted", "strategy_run", "prices_filled"}
    if set(history).difference(history_keys):
        raise ValueError("Nonaggregate long-history publication")
    if (history["start"] != "2005-01-01" or history["end"] != "2026-09-29" or history["historical_list_count"] != 1305 or
            history["strategy_run"] or history["full_strategy_admitted"] or history["prices_filled"]):
        raise ValueError("History scope/admission boundary changed")
    rows = history["securities"]
    if len(rows) != 1305 or len({r["symbol"] for r in rows}) != 1305 or any(set(r).difference(SECURITY_KEYS) for r in rows):
        raise ValueError("Full historical identity or aggregate security schema differs")
    plan = history["plan"]
    if [plan[k] for k in ["warmup_sessions", "history_sessions", "test_sessions", "step_sessions"]] != [252, 504, 252, 252] or plan["strategy_run"]:
        raise ValueError("Fixed unexecuted history windows required")
    for window in [*plan["windows"], *([plan["tail"]] if plan["tail"] else [])]:
        if window["strategy_run"] or window["terminal_holdings_verified"]:
            raise ValueError("Unexecuted window cannot claim terminal-holding validation")
    # No licensed rows, cycles, per-entry audits or price payloads, even nested.
    forbidden = {"trades", "daily", "cycles", "sizing_audit", "analytical_execution_price", "analytical_units", "cash_after",
                 "reference_entry_price", "adjusted_close", "adjusted_open", "open", "high", "low", "close", "volume"}
    def walk(item):
        if isinstance(item, dict):
            if forbidden.intersection(item):
                raise ValueError("Restricted ledger/price details cannot be published")
            for child in item.values():
                walk(child)
        elif isinstance(item, list):
            for child in item:
                walk(child)
    walk(value)
    def no_rows(item):
        if isinstance(item, list):
            raise ValueError("Only aggregate diagnostic fields may be published")
        if isinstance(item, dict):
            for child in item.values():
                no_rows(child)
    for case in cases:
        if case["status"] == "diagnosed":
            no_rows(case["diagnostics"])
    json.dumps(value, allow_nan=False)


def render_report(value):
    def pct(x):
        return "—" if x is None else f"{x:.2%}"
    def num(x):
        return "—" if x is None else f"{x:.2f}"
    label = {"time_exit": "Time exit", "signal_exit": "Trend or reversion signal exit", "close_stop": "Close stop"}
    cases = value["ledgers"]["cases"]
    history = value["history"]
    lines = ["# US Granville: trading costs, exit attribution, and long-history admission", "",
             "**Diagnostic only. No new backtest.** All 12 original cases remain available. The headline retains trend pullback with a seven-day exit. A-share results, fixed parameters, past annualized returns, prior reports, and trading authorization retain their original state.", "",
             f"Corrected run: `{value['source_run_id']}`. Account values, costs, and P&L allow up to USD 0.01 of rounding error. Failed cases have no invented statistics.", "",
             "## Audit status for 12 cases", "", "| Entry | Exit | Costs | Original run | Diagnostic | Block reason |", "|---|---|---|---|---|---|"]
    for c in cases:
        lines.append(f"|{c['variant']}|{c['exit_policy']}|{c['cost_case']}|{c['source_status']}|{c['status']}|{c.get('blocking_reason', '—')}|")
    lines += ["", "## Account results and cash-date expenses (USD)", "",
              "Subperiod returns use continuous account equity, starting 2026 at year-end 2025 equity. Realized P&L is tracked separately. Subperiod annualization describes the original ledger, and periods below 252 sessions are indicative.", "",
              "| Candidate / exit / costs | Period | Sessions | Start equity | End equity | Cumulative | Annualized | Drawdown | Commission | Slippage |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in cases:
        if c["status"] != "diagnosed":
            continue
        for name, part in c["diagnostics"]["periods"].items():
            a, f = part["account"], part["fees_paid"]
            lines.append(f"|{c['variant']}/{c['exit_policy']}/{c['cost_case']}|{name}: {a['start']}—{a['end']}|{a['trading_days']}|{num(part['opening_nav'])}|{num(part['closing_nav'])}|{pct(a['total_return'])}|{pct(a['annualized_return'])}|{pct(a['maximum_drawdown'])}|{num(f['commission'])}|{num(f['slippage'])}|")
    lines += ["", "## Exit attribution for completed holding cycles (USD)", "",
              "Partial sales allocate entry commission and slippage using the actual quantity sold. Each complete cycle is counted once at its final close date and exit reason. Cross-year expenses belong to the final exit segment, while the previous table assigns cash expenses by date. Gross P&L uses actual path fills at the reference price before slippage. Net P&L includes entry and exit commission and slippage. US personal taxes are excluded.", "",
              "| Candidate / exit / costs | Segment | Final exit reason | Cycles | Mean / median hold | Gross / net win rate | Gross P&L | Net P&L | Commission | Slippage | Profit lost to costs |",
              "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in cases:
        if c["status"] != "diagnosed":
            continue
        for name, part in c["diagnostics"]["periods"].items():
            for reason, s in part["exit_reasons"].items():
                lines.append(f"|{c['variant']}/{c['exit_policy']}/{c['cost_case']}|{name}|{label[reason]}|{s['closed_positions']}|{num(s['mean_holding_sessions'])}/{num(s['median_holding_sessions'])}|{pct(s['gross_win_fraction'])}/{pct(s['net_win_fraction'])}|{num(s['gross_realized_pnl'])}|{num(s['net_realized_pnl'])}|{num(s['commission'])}|{num(s['slippage'])}|{s['gross_profit_to_nonpositive_net_count']}|")
    lines += ["", "## Open positions at period end", "",
              "Reported expenses include entry costs not yet allocated to sales. Partial-sale realized P&L and remaining gross unrealized P&L are shown separately. Open positions are carried to period end.", "",
              "| Candidate / exit / costs | Open positions | Partial sales | Realized net P&L | Gross unrealized P&L | Commission incurred | Slippage incurred | Unallocated entry commission / slippage |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for c in cases:
        if c["status"] == "diagnosed":
            s = c["diagnostics"]["open_positions"]
            lines.append(f"|{c['variant']}/{c['exit_policy']}/{c['cost_case']}|{s['count']}|{s['sell_fills']}|{num(s['net_realized_pnl'])}|{num(s['gross_unrealized_pnl'])}|{num(s['commission'])}|{num(s['slippage'])}|{num(s['unallocated_entry_commission'])}/{num(s['unallocated_entry_slippage'])}|")
    lines += ["", "## Actual base and 10 bp stress paths", "",
              "Net cumulative difference equals the change in realized and end-marked gross P&L less the change in direct expenses. Values are fractions of initial capital. Slippage is one component, and no zero-cost annualized return is estimated.", "",
              "| Entry / exit | Stress less base net return | Additional direct costs | Change in gross path P&L | Status |", "|---|---:|---:|---:|---|"]
    for p in value["ledgers"]["cost_path_pairs"]:
        lines.append(f"|{p['variant']}/{p['exit_policy']}|{pct(p.get('stress_minus_base_net_return'))}|{pct(p.get('additional_direct_cost_initial_capital_ratio'))}|{pct(p.get('changed_position_path_gross_pnl_initial_capital_ratio'))}|{p['status']}|")
    totals = history["coverage_totals"]
    lines += ["", "## Long-history admission: 2005-01-01 to 2026-09-29", "",
              f"All {history['historical_list_count']} symbols retained across {history['sessions']} XNYS sessions. {history['outside_quote_lifetime_count']} quote lifetimes are outside the period. Each security was checked using historical identity. Research input status: **{history['research_input_status']}**.", "",
              f"Missing quote security-dates during membership: {totals['member_missing']}, before membership in warm-up: {totals['pre_member_warmup_missing']}, elsewhere within the quote lifetime: {totals['other_internal_missing']}, unknown membership: {totals['unknown_membership']}. Multiple securities can contribute to a single market date. Dates outside the quote lifetime are reported separately. Prices and membership intervals are preserved.", "",
              "Input blocks include missing prices during effective membership, unknown membership, and failed verification. Warm-up gaps remain and future signals require continuous indicators. Signals were not computed in this run. Industry, listing eligibility, and terminal payouts require independent execution evidence beyond coverage and cleaning.", "",
              "## Fixed windows for coverage review", "",
              f"Initial 252-session warm-up: {history['plan']['warmup']['start']}—{history['plan']['warmup']['end']}. Then 504 history sessions, 252 test sessions, and a 252-session step. The tail contains fewer than 252 sessions.", "",
              "| Type | 504-session history | Test period | Test sessions | Missing member quotes in history / test | Unknown members in history / test | Coverage |", "|---|---|---|---:|---:|---:|---|"]
    windows = [("Complete", w) for w in history["plan"]["windows"]] + ([("Tail", history["plan"]["tail"])] if history["plan"]["tail"] else [])
    for kind, w in windows:
        h, t = w["history"], w["test"]
        lines.append(f"|{kind}|{h['start']}—{h['end']}|{t['start']}—{t['end']}|{t['sessions']}|{h['coverage']['member_missing']}/{t['coverage']['member_missing']}|{h['coverage']['unknown_membership']}/{t['coverage']['unknown_membership']}|{w['status']}|")
    lines += ["", "The long-history strategy was not run. The windows show input coverage only and do not verify actual holdings of terminated securities.", "", "## Independent evidence gaps", ""]
    lines += ["- " + gap for gap in history["execution_evidence_gaps"]]
    lines += ["", "Historical members with terminated quotes and unverified payouts (evidence inventory):", "",
              "| Security | Last quote | Holding check | Payout check |", "|---|---|---|---|"]
    lines += [f"|{r['symbol']}|{r['last_quote']}|Strategy not run|Independent evidence incomplete|" for r in history["terminal_evidence_gaps"]]
    lines += ["", "The two WBA cases remain blocked until cash and contingent-right valuation and settlement are complete.", "",
              "## All-security coverage", "", "Prices and daily membership stay on the quantitative computer. The table lists identifiers, counts, blocks, and versions. Member, warm-up, and other quote gaps all refer to dates within quote lifetimes.", "",
              "| Security / asset ID | Quote lifetime | Effective member sessions | Observed quote sessions | Member gaps | Warm-up gaps | Other gaps | Unknown membership | Status | Membership version | Price version |",
              "|---|---|---:|---:|---:|---:|---:|---:|---|---|---|"]
    for r in history["securities"]:
        def ref(key):
            version = r.get(key)
            return f"[{version[:12]}](/deepstock/data?version={version})" if version else "—"
        lines.append(f"|{r['symbol']}/{r['assetid']}|{r['first_quote']}—{r['last_quote'] or 'Active'}|{r.get('effective_member_sessions', '—')}|{r.get('observed_price_sessions', '—')}|{r.get('member_missing', '—')}|{r.get('pre_member_warmup_missing', '—')}|{r.get('other_internal_missing', '—')}|{r.get('unknown_membership', '—')}|{r['status']}: {r.get('blocking_reason', '')}|{ref('member_version')}|{ref('price_version')}|")
    lines += ["", "## Immutable versions and hashes", "",
              f"Original published run SHA-256: `{value['source_run_sha256']}`. Original corrected result SHA-256: `{value['source_summary_sha256']}`.",
              f"Membership version: `{history['membership_version']}`. Manifest SHA-256: `{history['membership_manifest_sha256']}`.",
              f"Raw and total-return quote inventory version: `{history['inventory_version']}`. Manifest SHA-256: `{history['inventory_manifest_sha256']}`.",
              f"XNYS calendar SHA-256: `{history['calendar_sha256']}`. Restricted holding-cycle detail SHA-256: `{value['cycles_sha256']}`.",
              f"Diagnostic source commit: `{value['code_provenance']['base_commit']}`. Source fingerprint: `{value['code_provenance']['source_sha256']}`.",
              "Daily equity, trades, OHLC, daily membership, and holding cycles stay on the quantitative computer. Aggregate publication records separate per-case ledger hashes and per-security snapshot hashes.",
              "Expense attribution supports future review. Strategy research status, exit rules, and live safeguards remain in force.", ""]
    return "\n".join(lines)


def ingest_granville_audit_reports(session, root):
    cfg = json.loads((root / "config/granville_portfolio_v1.json").read_text(encoding="utf-8"))
    count = 0
    for path in sorted((root / "artifacts/research/granville-us-audits").glob("*/publication.json")):
        value = json.loads(path.read_text(encoding="utf-8"))
        validate_publication(value, cfg)
        run = session.get(ResearchRun, value["source_run_id"])
        if (run is None or run.strategy_id != value["strategy_id"] or run.run_type != "granville_stock_us_effective_correction" or
                run.source_hash != value["source_run_sha256"]):
            raise ValueError("Existing immutable US correction run must reconcile")
        original = run.details["market_results"]["US"]
        if original.get("original_summary_sha256") != value["source_summary_sha256"]:
            raise ValueError("Original corrected summary hash differs")
        old_cases = {(c["variant"], c["exit_policy"], c["cost_case"]): c for c in original["cases"]}
        for case in value["ledgers"]["cases"]:
            old = old_cases[(case["variant"], case["exit_policy"], case["cost_case"])]
            if case["source_status"] != old["status"] or (old["status"] == "blocked" and case["blocking_reason"] != old["blocking_reason"]):
                raise ValueError("Original status/blocking reason changed")
            if case["status"] == "diagnosed":
                if case["diagnostics"]["periods"]["full"]["account"] != old["periods"]["full"]:
                    # Floating recomputation can differ at machine precision.
                    for name, observed in case["diagnostics"]["periods"]["full"]["account"].items():
                        expected = old["periods"]["full"][name]
                        if isinstance(observed, float) and expected is not None:
                            if abs(observed - expected) > 1e-9:
                                raise ValueError("Audited original performance differs")
                        elif observed != expected:
                            raise ValueError("Audited original performance differs")
                if any(original["artifact_hashes"].get(k) != h for k, h in case["artifact_hashes"].items()):
                    raise ValueError("Original ledger hashes differ")
        for key, name in [("membership_version", "fresh_membership_capture_version"), ("inventory_version", "price_inventory_version")]:
            if value["history"][key] != original[name]:
                raise ValueError("Long-history source identity differs from correction")
        # Preserve a canonical envelope alongside the visible Markdown, so an
        # unchanged report cannot hide mutated aggregate fields on reimport.
        envelope_hash = hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
        content = render_report(value) + f"\nAggregate publication SHA-256: `{envelope_hash}`.\n"
        checksum = hashlib.sha256(content.encode()).hexdigest()
        legacy = session.get(ResearchReport, value["id"])
        if legacy:
            # Verify the original report and its source envelope before appending a translation.
            legacy_footer = f"\n\u805a\u5408\u53d1\u5e03\u5185\u5bb9SHA256\uff1a`{envelope_hash}`\u3002\n"
            if (legacy.run_id != run.id or legacy.strategy_id != run.strategy_id or legacy.report_type != REPORT_TYPE
                    or hashlib.sha256(legacy.content.encode()).hexdigest() != legacy.content_hash
                    or not legacy.content.endswith(legacy_footer)):
                raise ValueError("Immutable aggregate audit changed; add a new report")
        report_id = value["id"] + "-en"
        existing = session.get(ResearchReport, report_id)
        if existing:
            if existing.content_hash != checksum or existing.run_id != run.id or existing.report_type != REPORT_TYPE:
                raise ValueError("Immutable aggregate audit changed; add a new report")
            continue
        session.add(ResearchReport(id=report_id, strategy_id=value["strategy_id"], run_id=run.id,
                                   title="US Granville: cost and exit attribution and long-history admission (diagnostic)", report_type=REPORT_TYPE,
                                   as_of_date=value["as_of_date"], format="markdown", content=content,
                                   content_hash=checksum, artifact_path=str(path.relative_to(root))))
        diagnosed = sum(c["status"] == "diagnosed" for c in value["ledgers"]["cases"])
        failed = sum(c["status"] == "diagnostic_failed" for c in value["ledgers"]["cases"])
        session.add(ProgressEvent(strategy_id=value["strategy_id"], stage="diagnostic",
                                  title="Cost and exit attribution, long-history admission · Diagnostic only. No new backtest.",
                                  detail=f"All 12 original cases retained. {diagnosed} ledgers diagnosed and {failed} diagnostics failed. Original payout blocks remain. Long-history input status for 1,305 symbols: {value['history']['research_input_status']}. Windows show coverage only.",
                                  status="blocked" if failed or value["history"]["research_input_status"] == "blocked" else "done",
                                  source=REPORT_TYPE))
        count += 1
    session.commit()
    return {"reports": count}
