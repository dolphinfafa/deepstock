"""M3 week-6 kill-test kit: rule baseline, documents stage, selection and runner (synthetic data only)."""
from __future__ import annotations

from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from deepstock.research import ledger
from deepstock.research.provenance import text_sha256
from deepstock.strategies.us.sec_events import rules, study

from tests.test_research_kit import inject, synthetic_panel

POLICY = Path(__file__).resolve().parents[1] / "config/us_sec_event_history_v1.json"
LAG_AMENDMENT = Path(__file__).resolve().parents[1] / "config/us_sec_event_lag_calibration_a4.json"


# ---------- rule baseline ----------

ABRUPT = ("<html><body><p>Item 5.02 Departure of Directors or Certain Officers.</p><p>On March 2, 2020, John Doe "
          "resigned as Chief Executive Officer of the Company, effective immediately. The Board appointed Jane Roe "
          "as interim Chief Executive Officer.</p><p>Item 9.01 Financial Statements and Exhibits.</p></body></html>")
PLANNED = ("Item 5.02. On March 2, 2020, the Company announced that its Chief Financial Officer will retire "
           "effective June 30, 2020 under the Board's succession plan. Item 9.01 Exhibits.")
DIRECTOR = "Item 5.02. On March 2, 2020, Mr. Smith resigned from the Board of Directors, effective immediately."


def test_departure_rule_abrupt_planned_and_director():
    abrupt = rules.departure_rule(rules.html_to_text(ABRUPT))
    assert abrupt["abrupt"] and abrupt["roles"] == "ceo" and "effective immediately" in abrupt["abrupt_markers"]
    planned = rules.departure_rule(PLANNED)
    assert planned["officer_departure"] is False or planned["planned"]
    assert planned["abrupt"] is False
    assert rules.departure_rule(DIRECTOR)["abrupt"] is False


def test_item_section_stops_at_next_item_and_text_is_deterministic():
    text = rules.html_to_text(ABRUPT)
    section = rules.item_section(text, "5.02")
    assert "interim Chief Executive Officer" in section and "Financial Statements" not in section
    assert rules.html_to_text(ABRUPT) == text
    assert rules.item_section("no items here", "5.02") == ""


# ---------- documents stage ----------

class DocResponse:
    def __init__(self, status, body):
        self.http_status, self.body = status, body
        self.capture_version = "cap-doc"
        self.observed_at = datetime(2026, 12, 9, tzinfo=timezone.utc)


class DocClient:
    def __init__(self, fail=(), stop_on=None):
        self.fail, self.stop_on, self.urls = set(fail), stop_on, []

    def enabled(self):
        return True, "test"

    def get(self, endpoint, url):
        from deepstock.strategies.us.sec_events.fair_access import SecAccessStopped
        assert endpoint == "filing-primary-document" and url.startswith("https://www.sec.gov/Archives/edgar/data/")
        self.urls.append(url)
        if self.stop_on and self.stop_on in url:
            raise SecAccessStopped("HTTP 403 for filing-primary-document", datetime(2026, 12, 9, tzinfo=timezone.utc))
        if any(f in url for f in self.fail):
            return DocResponse(404, "")
        return DocResponse(200, ABRUPT)


def _write_doc_submissions(root):
    rows = [
        {"cik": 1, "accession": "0000000001-20-000001", "form": "8-K", "filing_date": "2020-03-02",
         "acceptance_bulk": "2020-03-02T16:05:00.000Z", "items_raw": "5.02,9.01", "primary_document": "a8k.htm"},
        {"cik": 1, "accession": "0000000001-20-000002", "form": "8-K", "filing_date": "2020-04-02",
         "acceptance_bulk": "2020-04-02T16:05:00.000Z", "items_raw": "2.02,9.01", "primary_document": "b8k.htm"},
        {"cik": 2, "accession": "0000000002-20-000003", "form": "8-K/A", "filing_date": "2020-05-02",
         "acceptance_bulk": "2020-05-02T16:05:00.000Z", "items_raw": "4.02", "primary_document": "c8k.htm"},
        {"cik": 2, "accession": "0000000002-20-000004", "form": "8-K", "filing_date": "2020-06-02",
         "acceptance_bulk": "2020-06-02T16:05:00.000Z", "items_raw": "4.02,2.02", "primary_document": "d8k.htm"},
        {"cik": 3, "accession": "0000000003-14-000005", "form": "8-K", "filing_date": "2014-03-02",
         "acceptance_bulk": "2014-03-02T16:05:00.000Z", "items_raw": "2.06", "primary_document": "e8k.htm"},
    ]
    for cik in {r["cik"] for r in rows}:
        path = root / "submissions" / f"{cik}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"cik": cik, "rows": [r for r in rows if r["cik"] == cik]}))
    (root / "submissions-manifest.json").write_text(json.dumps({"complete": True, "incomplete_reasons": []}))


def test_documents_stage_targets_resumes_and_flags_failures(tmp_path):
    from scripts import build_sec_event_history as build
    _write_doc_submissions(tmp_path)
    client = DocClient(fail={"d8k.htm"})
    manifest = build.stage_documents(tmp_path, client)
    # only original 8-Ks with 4.02/5.02/2.06 from 2014-10-01: not the 2.02-only, the 8-K/A or the 2014-03 filing
    assert manifest["targets"] == 2 and manifest["fetched"] == 1 and manifest["failed"] == 1
    assert manifest["complete"] is False
    text = build.load_document_text(tmp_path, "0000000001-20-000001")
    assert "interim Chief Executive Officer" in text and "<p>" not in text
    assert build.load_document_text(tmp_path, "0000000002-20-000004") is None
    again = build.stage_documents(tmp_path, DocClient())
    assert again["skipped"] == 1 and again["fetched"] == 1 and again["complete"] is True


def test_documents_stage_stops_on_403_and_records_it(tmp_path):
    from scripts import build_sec_event_history as build
    from deepstock.strategies.us.sec_events.fair_access import SecAccessStopped
    _write_doc_submissions(tmp_path)
    with pytest.raises(SecAccessStopped):
        build.stage_documents(tmp_path, DocClient(stop_on="a8k.htm"))
    manifest = json.loads((tmp_path / "documents-manifest.json").read_text())
    assert manifest["complete"] is False and manifest["stopped"]


def test_document_url_rejects_unexpected_names():
    from scripts import build_sec_event_history as build
    assert build.document_url(320193, "0000320193-20-000010", "a8-k.htm").endswith("/320193/000032019320000010/a8-k.htm")
    for bad in ("../x.htm", "a.exe", None, "https://evil/x.htm"):
        with pytest.raises(ValueError):
            build.document_url(1, "0000000001-20-000001", bad)


# ---------- selection ----------

def _config(draws=20):
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    return study.StudyConfig.from_policy(policy, draws=draws)


def test_policy_amendment_a1_recorded_without_changing_frozen_rules():
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    assert policy["m3"]["amendment_id"] == "A1" and 0 < policy["m3"]["calendar_slot_weight"] <= 0.1
    assert policy["ai"]["budget_usd"] == 100
    assert "week_6" in policy["stop_rules"] and "week_11" in policy["stop_rules"]
    assert all(spec["max_variants"] == 4 for spec in policy["hypotheses"].values())
    assert policy["statistics"]["nulls"]["pseudo_event"]["draws"] == 1000
    config = _config(draws=None)
    assert config.draws == 1000 and config.hold == 5
    assert config.terminal_haircut == 0.3 and config.terminal_report_threshold == 0.02


def test_terminal_report_uses_priced_events_and_strict_two_percent_threshold():
    config = _config()
    sessions = pd.bdate_range("2020-01-02", periods=50)

    def results(affected):
        truncated = [index < affected for index in range(len(sessions))]
        return pd.DataFrame({
            "accession": [f"a{index}" for index in range(len(sessions))],
            "session": sessions,
            "status": "ok",
            "truncated": truncated,
            "signed_net_stress": 0.01,
            "signed_terminal_stress_net": [0.01 if not value else -0.10 for value in truncated],
        })

    at_threshold = study.terminal_report(results(1), config)
    assert at_threshold["affected"] == 1 and at_threshold["priced_events"] == 50
    assert at_threshold["affected_share"] == 0.02 and at_threshold["report_both"] is False
    above = study.terminal_report(results(2), config)
    assert above["affected_share"] == 0.04 and above["report_both"] is True
    assert above["affected_accessions"] == ["a0", "a1"]
    assert above["last_close_stress"]["mean"] == pytest.approx(0.01)
    assert above["terminal_haircut_stress"]["mean"] < above["last_close_stress"]["mean"]


def test_with_item_counts_multi_item_filings_once_per_symbol_session():
    events = pd.DataFrame({
        "accession": ["a1", "a2", "a3", "a4"], "symbol": ["X", "X", "Y", "Y"],
        "session": pd.to_datetime(["2020-03-02", "2020-03-02", "2020-03-02", "2020-03-03"]),
        "items": ["5.02,2.02", "2.02", "4.02,5.02", "1.01"], "event_type": ["officer_director_change",
                  "results_of_operations", "non_reliance", "material_agreement"]})
    assert list(study.with_item(events, "H3")["accession"]) == ["a1"]
    assert list(study.with_item(events, "H2")["accession"]) == ["a1", "a3"]
    assert list(study.with_item(events, "H1")["accession"]) == ["a3"]
    assert study.with_item(events, "H5").empty


def test_development_window_is_enforced():
    config = _config()
    late = pd.DataFrame({"session": pd.to_datetime(["2024-12-31", "2025-01-02"])})
    with pytest.raises(ValueError):
        study.assert_development_only(late, config)
    assert len(study.development_events(late.assign(symbol="X", accession="a", items="4.02"), config)) == 1


def test_load_events_refuses_ungated_files(tmp_path):
    path = tmp_path / "events-lag30.csv.gz"
    pd.DataFrame({"session": [], "prior_session": [], "public_session": []}).to_csv(path, index=False)
    with pytest.raises(ValueError):
        study.load_events(path)
    (tmp_path / "events-lag30-audit.json").write_text(json.dumps({"live_lag": {"status": "insufficient_sessions"}}))
    with pytest.raises(ValueError):
        study.load_events(path)
    (tmp_path / "events-lag30-audit.json").write_text(json.dumps({"live_lag": {"status": "calibrated"}}))
    assert study.load_events(path).empty


def _h3_events(symbols, dates, rng, n=700):
    rows = []
    for i in range(n):
        pos = int(rng.integers(80, len(dates) - 12))
        rows.append({"accession": f"e{i:05d}", "symbol": symbols[int(rng.integers(len(symbols)))],
                     "session": dates[pos], "prior_session": dates[pos - 1], "public_session": dates[pos],
                     "timing": "overnight" if i % 2 else "intraday", "items": "2.02,9.01",
                     "event_type": "results_of_operations"})
    return pd.DataFrame(rows).drop_duplicates(["symbol", "session"]).sort_values("session").reset_index(drop=True)


def test_h3_expanding_deciles_do_not_cap_selection_at_twenty_percent(monkeypatch):
    dates = pd.bdate_range("2017-01-03", periods=400)
    events = pd.DataFrame({"session": dates[5:355], "symbol": "AAA", "items": "2.02",
                           "timing": "overnight", "accession": [str(i) for i in range(350)]})
    panel = {symbol: pd.DataFrame(index=dates) for symbol in ("SPY", "AAA")}
    monkeypatch.setattr(study, "shrunk_beta", lambda *args: (1., None))
    # Every successive reaction exceeds the full prior sample.
    monkeypatch.setattr(study, "window_abnormal_return",
                        lambda prices, symbol, start, end, beta, market: dates.get_loc(end) / 10000)
    config = _config()
    selected, counts = study.select_h3(events, panel, config.beta, config)
    assert counts["insufficient_history"] == 203
    assert len(selected) == 147 > len(events) * 0.20
    assert selected["leg"].eq("top").all()


def test_h3_breakpoints_use_only_embargoed_earlier_events():
    panel, symbols, dates = synthetic_panel(n_symbols=30, n_days=600, seed=7)
    events = _h3_events(symbols, dates, np.random.default_rng(3))
    config = _config()
    full, info = study.select_h3(events, panel, config.beta, config)
    assert info["insufficient_history"] > 0 and len(full) > 20
    cutoff = full["session"].iloc[len(full) // 2]
    # perturb every event decided after the cutoff: earlier selections must not change
    later = events["session"] > cutoff
    shuffled = events.copy()
    shuffled.loc[later, "symbol"] = shuffled.loc[later, "symbol"].sample(frac=1, random_state=1).to_numpy()
    shuffled = shuffled.drop_duplicates(["symbol", "session"])
    again, _ = study.select_h3(shuffled, panel, config.beta, config)
    early = lambda f: f[f["entry_pos"] <= panel["SPY"].index.get_loc(cutoff)][["accession", "leg"]].reset_index(drop=True)
    pd.testing.assert_frame_equal(early(full), early(again))
    assert set(full["leg"]) == {"top", "bottom"}
    assert (full["session"] > full["decision_session"]).all()


def test_h2_counts_missing_text_and_never_guesses():
    events = pd.DataFrame({"accession": ["a", "b", "c"], "symbol": ["X", "Y", "Z"],
                           "session": pd.to_datetime(["2020-03-02"] * 3), "items": ["5.02"] * 3})
    texts = {"a": rules.html_to_text(ABRUPT), "b": PLANNED}
    selected, info = study.select_h2(events, texts.get)
    assert list(selected["accession"]) == ["a"]
    assert info == {"candidates": 3, "missing_text": 1, "missing_item_502_section": 0,
                    "missing_item_502_accessions": [], "selected": 1}


def test_week6_decision_pads_family_conservatively():
    def ev(p, ok):
        return {"stage1": {"net_base": {"p": p}, "passes_before_family_control": ok}}
    stop = study.week6_decision({"H1": ev(0.2, False), "H2": ev(0.5, False), "H3": ev(0.3, False), "H5": ev(0.9, False)})
    assert stop["decision"] == "stop_8k_price_reaction_line"
    go = study.week6_decision({"H1": ev(1e-6, True), "H2": ev(0.5, False), "H3": ev(0.3, False), "H5": ev(0.9, False)})
    assert go["decision"] == "continue_8k_line" and go["passed"] == ["H1"]
    # p = 0.01 passes alone but not after Holm over seven members
    marginal = study.week6_decision({"H1": ev(0.01, True), "H2": ev(0.5, False), "H3": ev(0.3, False), "H5": ev(0.9, False)})
    assert marginal["decision"] == "stop_8k_price_reaction_line"


# ---------- runner end to end ----------

def _write_prices(folder, panel, symbols):
    for symbol in symbols:
        path = folder / "prices" / f"{symbol}.csv.gz"
        path.parent.mkdir(parents=True, exist_ok=True)
        panel[symbol].reset_index().to_csv(path, index=False)


def _write_price_inventory(folder, symbols, dates, *, status="captured_inventory_not_backtest_input",
                           membership_version="membership-v1", failures=()):
    records = [{"symbol": symbol, "status": "ready", "file": f"prices/{symbol}.csv.gz",
                "quality": {"missing_sessions": 0}} for symbol in symbols]
    manifest = {"status": status, "failures": list(failures),
                "native_membership_capture_version": membership_version,
                "native_membership_status": "required_scope_observed",
                "source_start": dates[0].date().isoformat(), "source_end": dates[-1].date().isoformat(),
                "symbol_count": len(records), "records": records}
    text = json.dumps(manifest)
    (folder / "manifest.json").write_text(text, encoding="utf-8")
    (folder / "summary.json").write_text(json.dumps({
        "manifest_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "backtest_admitted": False}),
        encoding="utf-8")


def _study_inputs(tmp_path, effect=-0.03):
    panel, symbols, dates = synthetic_panel(n_symbols=40, n_days=700, seed=11)
    rng = np.random.default_rng(5)
    rows = []
    for hypothesis, item, n in (("H1", "4.02", 120), ("H2", "5.02", 120), ("H5", "2.06", 120), ("H3", "2.02", 700)):
        for i in range(n):
            pos = int(rng.integers(80, len(dates) - 12))
            rows.append({"accession": f"{hypothesis}-{i:05d}", "cik": 1, "symbol": symbols[int(rng.integers(40))],
                         "session": dates[pos], "prior_session": dates[pos - 1], "public_session": dates[pos],
                         "timing": "overnight", "items": f"{item},9.01", "event_type": "x"})
    events = pd.DataFrame(rows).drop_duplicates(["symbol", "session"]).reset_index(drop=True)
    for record in events[events["items"].str.startswith("4.02")].to_dict("records"):
        inject(panel, record["symbol"], record["session"], effect)
    history_root = tmp_path / "history"
    history_root.mkdir()
    events.to_csv(history_root / "events-lag45.csv.gz", index=False)
    (history_root / "events-lag45-audit.json").write_text(json.dumps({
        **a4_audit(),
        "membership_capture_version": "membership-v1",
        "membership_source_start": dates[0].date().isoformat(),
        "membership_source_end": dates[-1].date().isoformat(),
    }))
    for record in events[events["items"].str.startswith("5.02")].to_dict("records"):
        path = history_root / "documents" / record["accession"][:10] / f"{record['accession']}.json.gz"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(gzip.compress(json.dumps({"text": rules.html_to_text(ABRUPT)}).encode()))
    (history_root / "documents-manifest.json").write_text(json.dumps({"complete": True, "incomplete_reasons": []}))
    _write_prices(tmp_path / "stocks", panel, symbols)
    _write_price_inventory(tmp_path / "stocks", symbols, dates)
    _write_prices(tmp_path / "bench", panel, ["SPY"])
    frng = np.random.default_rng(9)
    factors = pd.DataFrame({"date": dates, **{c: frng.normal(0, 0.005, len(dates)) for c in study.FACTOR_COLUMNS},
                            "RF": 0.0001})
    factors.to_csv(tmp_path / "factors_daily.csv", index=False)
    return history_root


def a4_audit(lag=45):
    """Events-audit fields written by the A4 events stage."""
    return {"lag_minutes": lag,
            "live_lag": {"status": "calibrated", "lag_minutes": lag, "stop": False, "amendment_id": "A4"},
            "lag_amendment_id": "A4", "lag_amendment_sha256": text_sha256(LAG_AMENDMENT),
            "lag_amendment_commit": "a" * 40, "lag_amendment_status": "approved_by_owner",
            "lag_amendment_owner_approval": {"date": "2026-12-13", "approved_by": "owner", "reference": "thread"},
            "replay_record": {"file": "live-header-replay-20261221T120000Z.json", "sha256": "b" * 64,
                              "accession_set_sha256": "c" * 64, "code_commit": "d" * 40, "accession_count": 0}}


def _args(tmp_path, history_root, out="run1", extra=()):
    return ["--events", str(history_root / "events-lag45.csv.gz"), "--prices", str(tmp_path / "stocks"),
            "--benchmarks", str(tmp_path / "bench"), "--factors", str(tmp_path / "factors_daily.csv"),
            "--ledger", str(tmp_path / "ledger.jsonl"), "--out", str(tmp_path / out), "--draws", "20", *extra]


def test_pre_return_counts_are_pinned_and_boundary_is_inclusive(tmp_path, monkeypatch):
    from scripts import run_sec_event_study as runner
    cfg = study.StudyConfig.from_policy(json.loads(runner.POLICY.read_bytes()))
    audit = {"lag_minutes": 30, "membership_capture_version": runner.POWER_MEMBERSHIP}
    with pytest.raises(runner.Refused, match="power evidence"):
        runner.power_state(tmp_path, audit, cfg, 500)
    path = tmp_path / "power-20261224/power-counts.json"
    path.parent.mkdir()
    rows = [{"hypothesis": name, "events": n} for name, n in
            [("H1", 20), ("H2_abrupt_rule", 225), ("H3_upper_bound_20pct_of_2.02", 500), ("H5", 224)]]
    path.write_text(json.dumps({"membership": audit, "development_window": ["2015-01-01", "2024-12-31"],
                                "reads_prices": False, "results": {"lag30": {"member_events_dev": 500, "rows": rows}}}))
    monkeypatch.setattr(runner, "POWER_SHA256", runner.sha256_file(path))
    decision = runner.power_state(tmp_path, audit, cfg, 500)
    assert decision["descriptive_only"] == ["H1", "H5"]
    assert decision["h3_is_upper_bound"] is False and decision["counts"]["H3"] == 500
    assert decision["h3_count_basis"] == "20pct_planning_estimate"
    with pytest.raises(runner.Refused, match="pre-return"):
        runner.power_state(tmp_path, audit, cfg, 499)
    with pytest.raises(runner.Refused, match="pre-return"):
        runner.power_state(tmp_path, {**audit, "lag_minutes": 120}, cfg, 500)
    path.write_text("{}")
    with pytest.raises(runner.Refused, match="power evidence"):
        runner.power_state(tmp_path, audit, cfg, 500)


def test_power_exclusions_never_evaluate_or_count_as_completed_trials(tmp_path, monkeypatch):
    from scripts import run_sec_event_study as runner
    history_root = _study_inputs(tmp_path)
    decision = {"descriptive_only": ["H1", "H5"], "minimum_selected": 100000,
                "counts": {"H1": 20, "H5": 167}, "sha256": "9" * 64}
    monkeypatch.setattr(runner, "power_state", lambda *a: decision)
    monkeypatch.setattr(study, "evaluate", lambda *a: pytest.fail("Underpowered sample reached evaluation"))
    code = runner.main(_args(tmp_path, history_root), code_commit="d" * 40)
    report = json.loads((tmp_path / "run1/report.json").read_text())
    assert code == 5 and report["week6"]["decision"] == "incomplete"
    assert set(report["skipped"]) == {"H1", "H2", "H3", "H5"}
    assert report["trial_count"] == 0 and report["data_versions"]["pre_return_power"] == "9" * 64


def test_runner_end_to_end_ledger_report_and_rerun_guard(tmp_path):
    from scripts import run_sec_event_study as runner
    history_root = _study_inputs(tmp_path)
    code = runner.main(_args(tmp_path, history_root), code_commit="c0ffee" * 6 + "abcd")
    report = json.loads((tmp_path / "run1" / "report.json").read_text())
    assert code in (0, 5)
    assert set(report["evaluations"]) == {"H1", "H2", "H3", "H5"}
    h1 = report["evaluations"]["H1"]["stage1"]
    assert h1["net_base"]["mean"] > 0.01  # injected -3% drift, short
    assert report["price_inventory"]["membership_capture_version"] == "membership-v1"
    assert report["price_inventory"]["ready_securities"] == 40
    assert report["price_inventory"]["generic_backtest_admitted"] is False
    assert "terminal" in report["evaluations"]["H1"]
    assert report["week6"]["decision"] in ("continue_8k_line", "stop_8k_price_reaction_line", "incomplete")
    rows = ledger.verify(tmp_path / "ledger.jsonl")
    assert [r["hypothesis"] for r in rows] == ["H1", "H2", "H3", "H5"]
    assert all(r["stage"] == "stage1" and r["variant"] == "v1_horizon" and r["amendment_id"] == "A1" for r in rows)
    assert rows[0]["data_versions"]["events"] and rows[0]["policy_sha256"] == report["policy_sha256"]
    assert (tmp_path / "run1" / "report.md").read_text().startswith("# US SEC event history M3")
    # second run under the same policy is refused without a reason, then recorded with one
    assert runner.main(_args(tmp_path, history_root, out="run2"), code_commit="x" * 40) == 4
    runner.main(_args(tmp_path, history_root, out="run3", extra=["--hypotheses", "H1", "--rerun-reason", "audit"]),
                code_commit="x" * 40)
    rows = ledger.verify(tmp_path / "ledger.jsonl")
    assert len(rows) == 5 and rows[-1]["rerun_reason"] == "audit"


@pytest.mark.parametrize(("change", "reason"), [
    ({"status": "blocked"}, "status"),
    ({"native_membership_capture_version": "membership-v2"}, "different membership captures"),
    ({"failures": [{"symbol": "A", "error": "missing"}]}, "failures"),
    ({"source_end": "2024-12-31"}, "source_end"),
])
def test_runner_refuses_price_inventory_provenance_failures(tmp_path, change, reason):
    from scripts import run_sec_event_study as runner
    history_root = _study_inputs(tmp_path)
    path = tmp_path / "stocks" / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest.update(change)
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(runner.Refused, match=reason):
        runner.run(runner.build_parser().parse_args(_args(tmp_path, history_root)), code_commit="z" * 40)


def test_runner_refuses_missing_ready_price_file(tmp_path):
    from scripts import run_sec_event_study as runner
    history_root = _study_inputs(tmp_path)
    manifest = json.loads((tmp_path / "stocks" / "manifest.json").read_text())
    (tmp_path / "stocks" / manifest["records"][0]["file"]).unlink()
    with pytest.raises(runner.Refused, match="ready files"):
        runner.run(runner.build_parser().parse_args(_args(tmp_path, history_root)), code_commit="z" * 40)


def test_runner_refuses_stale_price_inventory_summary(tmp_path):
    from scripts import run_sec_event_study as runner
    history_root = _study_inputs(tmp_path)
    (tmp_path / "stocks" / "summary.json").write_text(
        json.dumps({"manifest_sha256": "0" * 64, "backtest_admitted": False}), encoding="utf-8")
    with pytest.raises(runner.Refused, match="summary does not match"):
        runner.run(runner.build_parser().parse_args(_args(tmp_path, history_root)), code_commit="z" * 40)


def test_runner_refuses_unexpected_price_inventory_status(tmp_path):
    from scripts import run_sec_event_study as runner
    history_root = _study_inputs(tmp_path)
    path = tmp_path / "stocks" / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest["records"][0]["status"] = "blocked"
    text = json.dumps(manifest)
    path.write_text(text, encoding="utf-8")
    (tmp_path / "stocks" / "summary.json").write_text(json.dumps({
        "manifest_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "backtest_admitted": False}),
        encoding="utf-8")
    with pytest.raises(runner.Refused, match="unexpected record statuses"):
        runner.run(runner.build_parser().parse_args(_args(tmp_path, history_root)), code_commit="z" * 40)


def test_runner_skips_h2_when_documents_incomplete_and_refuses_ungated(tmp_path):
    from scripts import run_sec_event_study as runner
    history_root = _study_inputs(tmp_path)
    (history_root / "documents-manifest.json").write_text(json.dumps({"complete": False, "incomplete_reasons": ["3 not fetched"]}))
    code = runner.main(_args(tmp_path, history_root, extra=["--hypotheses", "H1", "H2"]), code_commit="y" * 40)
    report = json.loads((tmp_path / "run1" / "report.json").read_text())
    assert code == 5 and "H2" in report["skipped"] and report["week6"]["decision"] == "incomplete"
    (history_root / "events-lag45-audit.json").write_text(json.dumps({"live_lag": {"status": "insufficient_sessions"}}))
    assert runner.main(_args(tmp_path, history_root, out="run2", extra=["--rerun-reason", "r"]), code_commit="y" * 40) == 4


def test_benchmark_export_layout_and_failures(tmp_path):
    from scripts import export_norgate_benchmarks as bench
    dates = pd.bdate_range("2020-01-02", periods=5)
    frame = pd.DataFrame({"Date": dates, "Open": 1.0, "High": 1.1, "Low": 0.9, "Close": 1.0, "Volume": 10, "Turnover": 10})

    def fetch(symbol, mode):
        if symbol == "XLC":
            raise RuntimeError("no data")
        return frame

    manifest = bench.export(tmp_path / "b", "2020-01-02", "2020-01-08", fetch=fetch, symbols=("SPY", "XLC"))
    assert manifest["spy_ok"] and not manifest["complete"] and manifest["failures"][0]["symbol"] == "XLC"
    spy = pd.read_csv(tmp_path / "b" / "prices" / "SPY.csv.gz")
    assert {"open", "close", "adjusted_open", "adjusted_close"} <= set(spy.columns)


# ---------- owner review of 0b9d3c6: regression tests ----------

OTHER_ITEM_ONLY = ("Item 7.01 Regulation FD Disclosure. The press release states that the Chief Executive Officer "
                   "resigned effective immediately and an interim CEO was named. Item 9.01 Exhibits.")
HEADING_LIST_ONLY = ("This report covers Item 5.02 Item 9.01. Item 8.01 Other Events. The Chief Financial Officer "
                     "was terminated for cause, effective immediately. Item 9.01 Exhibits.")
DIRECTOR_THEN_OTHER = ("Item 5.02 Departure of Directors. On May 1, 2020, Mr. Smith resigned from the Board of Directors "
                       "for personal reasons. Item 8.01 Other Events. Our Chief Executive Officer resigned, effective "
                       "immediately; an interim CEO was appointed. Item 9.01 Exhibits.")


def test_departure_rule_never_reads_outside_item_502():
    for text in (OTHER_ITEM_ONLY, HEADING_LIST_ONLY, ""):
        result = rules.departure_rule(text)
        assert result["section_found"] is False and result["abrupt"] is None and result["section_chars"] == 0
    inside = rules.departure_rule(DIRECTOR_THEN_OTHER)
    assert inside["section_found"] is True and inside["abrupt"] is False and inside["roles"] == ""
    events = pd.DataFrame({"accession": ["o", "h", "d", "a"], "symbol": ["W", "X", "Y", "Z"],
                           "session": pd.to_datetime(["2020-05-04"] * 4), "items": ["5.02,7.01"] * 4})
    texts = {"o": OTHER_ITEM_ONLY, "h": HEADING_LIST_ONLY, "d": DIRECTOR_THEN_OTHER, "a": rules.html_to_text(ABRUPT)}
    selected, info = study.select_h2(events, texts.get)
    assert list(selected["accession"]) == ["a"]
    assert info["missing_item_502_section"] == 2 and info["missing_item_502_accessions"] == ["o", "h"]


def test_departure_rule_does_not_read_item_cross_references_as_headings():
    other_item = rules.html_to_text(
        "<p>Item 8.01 Other Events.</p><p>See Item 5.02 of a prior report. The chief executive officer resigned "
        "effective immediately.</p><p>Item 9.01 Exhibits.</p>")
    assert not rules.departure_rule(other_item)["section_found"]
    actual_item = rules.html_to_text(
        "<p>Item 5.02 Departure of Officers.</p><p>See Item 8.01 for more information. The chief executive "
        "officer resigned effective immediately.</p><p>Item 9.01 Exhibits.</p>")
    assert rules.departure_rule(actual_item)["abrupt"]


def shifted_panel(start, n_days, n_symbols=30, seed=3):
    panel, symbols, _ = synthetic_panel(n_symbols=n_symbols, n_days=n_days, seed=seed)
    dates = pd.bdate_range(start, periods=n_days)
    for key, frame in panel.items():
        frame = frame.copy()
        frame.index = pd.DatetimeIndex(dates, name="date")
        panel[key] = frame
    return panel, symbols, dates


def test_december_2024_entry_never_uses_a_2025_exit():
    config = _config(draws=10)
    panel, symbols, dates = shifted_panel("2023-06-01", 450)
    assert dates[-1] > pd.Timestamp("2025-01-31")
    windowed = study.window_prices(panel, config)
    assert all(frame.index.max() <= config.dev_end for frame in windowed.values())
    entries = study.admissible_entries(windowed["SPY"].index, config)
    last = windowed["SPY"].index[windowed["SPY"].index <= config.dev_end]
    assert entries[-1] == last[-config.hold] and last[-1] == pd.Timestamp("2024-12-31")
    late = pd.DataFrame({"accession": ["late"], "symbol": [symbols[0]], "session": [pd.Timestamp("2024-12-30")],
                         "direction": [-1]})
    kept, dropped = study.restrict_to_window(late, windowed["SPY"].index, config)
    assert kept.empty and dropped == 1
    # even if a late entry slipped through, windowed prices make it unpriceable rather than reading 2025
    raw = study.run_study(late, windowed, config)
    assert raw["status"].iloc[0] == "horizon_incomplete"
    fake = pd.DataFrame({"session": [pd.Timestamp("2024-12-30")], "status": ["ok"], "exit_session": ["2025-01-03"]})
    with pytest.raises(ValueError):
        study.assert_inside_window(fake, config)
    # full evaluation: events through year end, factors through 2025; every trade exits by 2024-12-31
    rng = np.random.default_rng(2)
    rows = [{"accession": f"x{i}", "symbol": symbols[int(rng.integers(len(symbols)))],
             "session": dates[int(rng.integers(80, len(dates)))], "items": "4.02"} for i in range(400)]
    events = study.development_events(pd.DataFrame(rows).drop_duplicates(["symbol", "session"]), config)
    selected = study.select_simple(events, "H1")
    assert (selected["session"] > pd.Timestamp("2024-12-24")).any()
    factors = pd.DataFrame({c: rng.normal(0, 0.005, len(dates)) for c in study.FACTOR_COLUMNS}, index=dates).assign(RF=0.0001)
    evaluation = study.evaluate("H1", selected, events, panel, factors, config)
    assert evaluation["dropped_outside_window"] >= 1
    assert evaluation["calendar_time"]["n_days"] <= int((dates <= config.dev_end).sum())


def test_placebo_trades_stay_inside_the_window():
    config = _config(draws=30)
    panel, symbols, dates = shifted_panel("2023-06-01", 450)
    windowed = study.window_prices(panel, config)
    allowed = study.admissible_entries(windowed["SPY"].index, config)
    events = pd.DataFrame({"accession": [f"p{i}" for i in range(40)], "symbol": symbols[:40] if len(symbols) >= 40 else
                           [symbols[i % len(symbols)] for i in range(40)],
                           "session": [allowed[-1 - (i % 3)] for i in range(40)], "direction": -1})
    events = events.drop_duplicates(["symbol", "session"])
    from deepstock.research import nulls
    for seed in range(5):
        draw = nulls.pseudo_event_sessions(events, allowed, {}, np.random.default_rng(seed))
        assert draw["session"].max() <= allowed[-1] and draw["session"].min() >= config.dev_start
    null = study.pseudo_null(events, events, windowed, config)  # assert_inside_window runs on every draw
    assert null["draws"] > 0


def test_h3_reaction_window_entry_and_exit_inside_window():
    config = _config()
    panel, symbols, dates = shifted_panel("2014-06-02", 2800, n_symbols=20, seed=4)
    windowed = study.window_prices(panel, config)
    sessions = windowed["SPY"].index
    first = sessions[sessions >= config.dev_start][0]
    rows = [
        # overnight on the first session: EAR would start on 2014-12-31 -> outside
        {"accession": "early", "symbol": symbols[0], "session": first, "prior_session": sessions[sessions.get_loc(first) - 1],
         "timing": "overnight", "items": "2.02"},
        # decided 2024-12-24: entry 2024-12-26, exit after the window -> outside
        {"accession": "late", "symbol": symbols[1], "session": pd.Timestamp("2024-12-24"),
         "prior_session": pd.Timestamp("2024-12-23"), "timing": "intraday", "items": "2.02"},
    ]
    _, info = study.select_h3(pd.DataFrame(rows), windowed, config.beta, config)
    assert info["outside_window"] == 2 and info["with_ear"] == 0


@pytest.mark.parametrize("change,reason", [
    ({"lag_amendment_id": None}, "amendment A4 as committed"),
    ({"lag_amendment_sha256": "0" * 64}, "amendment A4 as committed"),
    ({"lag_amendment_commit": None}, "amendment commit"),
    ({"lag_amendment_status": "proposed_pending_owner_approval"}, "owner approval"),
    ({"lag_amendment_owner_approval": None}, "owner approval"),
    ({"live_lag": {"status": "calibrated", "lag_minutes": 45, "stop": True, "amendment_id": "A4"}}, "stop flag"),
    ({"live_lag": {"status": "calibrated", "lag_minutes": 45, "stop": False}}, "under A4"),
    ({"lag_minutes": 30}, "below the calibrated"),
    ({"replay_record": None}, "replay-record summary"),
    ({"replay_record": {"file": "r.json", "sha256": "b" * 64, "accession_set_sha256": "c" * 64,
                        "accession_count": 0}}, "replay-record summary"),
])
def test_runner_refuses_events_not_built_under_a4(tmp_path, change, reason):
    from scripts import run_sec_event_study as runner
    history_root = _study_inputs(tmp_path)
    path = history_root / "events-lag45-audit.json"
    audit = json.loads(path.read_text())
    audit.update(change)
    path.write_text(json.dumps(audit))
    with pytest.raises(runner.Refused, match=reason):
        runner.run(runner.build_parser().parse_args(_args(tmp_path, history_root)), code_commit="z" * 40)


def test_runner_records_the_a4_hash_in_ledger_data_versions(tmp_path):
    from scripts import run_sec_event_study as runner
    history_root = _study_inputs(tmp_path)
    runner.main(_args(tmp_path, history_root, extra=["--hypotheses", "H1"]), code_commit="a" * 40)
    stage1 = [r for r in ledger.verify(tmp_path / "ledger.jsonl") if r["stage"] == "stage1"]
    expected = text_sha256(LAG_AMENDMENT)
    assert stage1 and all(r["data_versions"]["lag_amendment_a4"] == expected for r in stage1)
    assert all(r["data_versions"]["replay_record"] == "b" * 64 for r in stage1)
