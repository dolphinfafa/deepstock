"""Historical EDGAR event build and CIK-to-Norgate crosswalk (policy us_sec_event_history_v1)."""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
from pathlib import Path
import sqlite3

import pandas as pd
import pytest

from deepstock.data.disclosure_store import SCHEMA
from deepstock.strategies.us.sec_events import crosswalk, history

POLICY = Path(__file__).resolve().parents[1] / "config/us_sec_event_history_v1.json"


def submissions_doc():
    return {
        "cik": "0000012345", "name": "Example Widgets Inc.", "tickers": ["EXW"], "exchanges": ["NYSE"],
        "sic": "3571", "formerNames": [{"name": "Example Gadgets Corp", "from": "2010-01-01T00:00:00.000Z",
                                         "to": "2016-06-30T00:00:00.000Z"}],
        "filings": {
            "recent": {
                "accessionNumber": ["0000012345-20-000001", "0000012345-20-000002", "0000012345-20-000003",
                                    "0000012345-20-000004", "0000012345-20-000005", "0000012345-20-000006"],
                "filingDate": ["2020-03-02", "2020-03-03", "2020-03-04", "2020-03-04", "2020-03-05", "2020-03-06"],
                "reportDate": ["2020-03-02", "2020-03-02", "2020-03-04", "2020-03-04", "", ""],
                "acceptanceDateTime": ["2020-03-02T16:05:00.000Z", "2020-03-03T18:10:00.000Z",
                                       "2020-03-04T08:45:00.000Z", "2020-03-04T08:50:00.000Z",
                                       "2020-03-05T10:00:00.000Z", "2020-03-06T11:00:00.000Z"],
                "form": ["8-K", "8-K", "8-K", "8-K/A", "8-K", "10-Q"],
                "items": ["2.02,9.01", "5.02", "4.02", "4.02", "8.01,9.99", ""],
                "primaryDocument": ["a.htm", "b.htm", "c.htm", "d.htm", "e.htm", "q.htm"],
            },
            "files": [{"name": "CIK0000012345-submissions-001.json", "filingCount": 10}],
        },
    }


def filings_frame():
    parsed = history.parse_submissions(submissions_doc())
    return pd.DataFrame(parsed["rows"]), parsed


def test_parse_submissions_rows_meta_and_pages():
    frame, parsed = filings_frame()
    assert parsed["tickers"] == ["EXW"] and parsed["pages"] == ["CIK0000012345-submissions-001.json"]
    assert set(frame["form"]) == {"8-K", "8-K/A", "10-Q"}
    assert history.submissions_url(12345) == "https://data.sec.gov/submissions/CIK0000012345.json"
    with pytest.raises(ValueError):
        history.submissions_page_url("../etc/passwd")


def test_acceptance_modes_and_calibration_requires_unique_full_match():
    eastern = history.bulk_acceptance_to_utc("2020-03-02T16:05:00.000Z", "eastern_labelled_utc")
    assert eastern == datetime(2020, 3, 2, 21, 5, tzinfo=timezone.utc)
    pairs = [{"accession": "a", "acceptance_bulk": "2020-03-02T16:05:00.000Z", "acceptance_raw": "20200302160500",
              "items_bulk": ["2.02", "9.01"], "items_header": ["9.01", "2.02"]}]
    result = history.calibrate_acceptance(pairs)
    assert result["mode"] == "eastern_labelled_utc" and result["accepted"]
    pairs.append({"accession": "b", "acceptance_bulk": "2020-03-02T21:05:00.000Z", "acceptance_raw": "20200302160500",
                  "items_bulk": ["2.02"], "items_header": ["2.02"]})
    mixed = history.calibrate_acceptance(pairs)
    assert mixed["mode"] is None and not mixed["accepted"]
    bad_items = history.calibrate_acceptance([{**pairs[0], "items_bulk": ["2.02"]}])
    assert not bad_items["accepted"]


def test_history_events_rules():
    frame, _ = filings_frame()
    events, audit = history.history_events(frame, lag_minutes=30, acceptance_mode="eastern_labelled_utc")
    assert audit["amendments"] == 1 and audit["unparsed"] == 1 and audit["events"] == 3
    by_acc = events.set_index("accession")
    # 16:05 ET earnings release: next session, overnight
    first = by_acc.loc["0000012345-20-000001"]
    assert first["session"] == pd.Timestamp("2020-03-03") and first["timing"] == "overnight"
    assert first["event_type"] == "results_of_operations"
    # 18:10 ET 8-K: public 06:00 ET next EDGAR day, decision session that day
    second = by_acc.loc["0000012345-20-000002"]
    assert second["sec_public_at"] == datetime(2020, 3, 4, 11, 0, tzinfo=timezone.utc)
    assert second["session"] == pd.Timestamp("2020-03-04")
    # 08:45 ET + 30 min lag = 09:15 > 09:00 cutoff, so the lag moves it a session
    third = by_acc.loc["0000012345-20-000003"]
    assert third["session"] == pd.Timestamp("2020-03-05") and bool(third["lag_moved_session"])
    assert (events["hist_available_at"] < events["decision_cutoff"]).all()
    with pytest.raises(ValueError):
        history.history_events(frame, lag_minutes=10, acceptance_mode="utc")
    with pytest.raises(ValueError):
        history.history_events(frame, lag_minutes=30, acceptance_mode="guess")


def test_history_uses_next_open_edgar_day_even_when_filing_date_uses_closure():
    rows = [{"cik": 1, "accession": f"0000000001-18-00000{i}", "form": "8-K", "filing_date": day,
             "acceptance_bulk": f"{accepted}.000Z", "items_raw": "5.02"}
            for i, (day, accepted) in enumerate([
                ("2018-12-19", "2018-12-19T10:00:00"),
                ("2018-12-24", "2018-12-21T18:00:00"),
                ("2018-12-27", "2018-12-27T10:00:00"),
            ])]
    events, _ = history.history_events(pd.DataFrame(rows), lag_minutes=30, acceptance_mode="eastern_labelled_utc")
    late = events.iloc[1]
    assert late["filing_date"] == "2018-12-24"
    assert late["sec_public_at"] == datetime(2018, 12, 26, 11, 0, tzinfo=timezone.utc)
    assert late["session"] == pd.Timestamp("2018-12-26")
    assert late["prior_session"] == pd.Timestamp("2018-12-24")
    assert events["cluster_first"].tolist() == [True, False, True]


def test_cluster_flag_anchors_at_first_filing():
    rows = []
    for i, day in enumerate(["2020-03-02", "2020-03-04", "2020-03-06", "2020-03-12"]):
        rows.append({"cik": 1, "accession": f"0000000001-20-00000{i}", "form": "8-K", "filing_date": day,
                     "acceptance_bulk": f"{day}T10:00:00.000Z", "items_raw": "5.02"})
    events, _ = history.history_events(pd.DataFrame(rows), lag_minutes=30, acceptance_mode="eastern_labelled_utc")
    assert events["cluster_first"].tolist() == [True, False, True, True]


def live_db(tmp_path, rows):
    connection = sqlite3.connect(tmp_path / "events.sqlite3")
    connection.executescript(SCHEMA)
    now = "2026-12-07T15:00:00.000000+00:00"
    connection.execute("INSERT INTO sec_feed_poll (observed_at_utc, http_status, status) "
                       "VALUES ('2026-12-07T10:55:00.000000+00:00', 200, 'ok')")
    for accession, cik, accepted, details, items in rows:
        connection.execute(
            "INSERT INTO sec_filing (accession, form, is_amendment, acceptance_at_utc, sec_public_at_utc, "
            "details_available_at_utc, items_json, event_type, status, created_at_utc, updated_at_utc) "
            "VALUES (?, '8-K', 0, ?, ?, ?, ?, 'results_of_operations', 'complete', ?, ?)",
            (accession, accepted, accepted, details, json.dumps(items), now, now))
        connection.execute("INSERT INTO sec_filing_party (accession, cik, role, source) VALUES (?, ?, 'filer', 'header')",
                           (accession, cik))
        connection.execute(
            "INSERT INTO sec_event (accession, cik, event_type, items, sec_public_at_utc, first_observed_at_utc, "
            "first_channel, details_available_at_utc, availability_at_utc, session_date, public_session_date, timing, "
            "bucket, cluster_first, assigned_at_utc) VALUES (?, ?, 'results_of_operations', '2.02', ?, ?, 'feed', ?, ?, "
            "'2026-12-08', '2026-12-08', 'intraday', 'intraday', 1, ?)",
            (accession, cik, accepted, details, details, details, now))
        connection.execute(
            "INSERT OR IGNORE INTO sec_observation (channel, accession, first_observed_at_utc, last_observed_at_utc, "
            "capture_version, last_capture_version) VALUES ('feed', ?, ?, ?, 'feed-v', 'feed-v')",
            (accession, details, details))
    connection.commit()
    return connection


def test_lag_from_live_requires_ten_complete_sessions_and_uses_only_them(tmp_path):
    rows = [(f"0000012345-26-00000{i}", 12345, f"2026-12-07T15:0{i}:00.000000+00:00",
             f"2026-12-07T15:{i + 2:02d}:00.000000+00:00", ["2.02", "9.01"]) for i in range(5)]
    connection = live_db(tmp_path, rows)
    nine = pd.bdate_range("2026-12-08", periods=9).date
    short = history.lag_from_live(connection, nine)
    assert short["status"] == "insufficient_complete_sessions" and short["lag_minutes"] is None
    ten = pd.bdate_range("2026-12-08", periods=10).date
    lag = history.lag_from_live(connection, ten)
    assert lag["status"] == "calibrated" and lag["n"] == 5 and lag["lag_minutes"] == 30
    assert lag["p99"] == pytest.approx(2.0)
    other = history.lag_from_live(connection, pd.bdate_range("2026-12-09", periods=10).date)
    assert other["status"] == "no_live_evidence"  # the filings' session is not among the complete sessions


def test_live_comparison_scopes_to_fetched_ciks_and_fetch_time(tmp_path):
    rows = [(f"0000012345-26-00000{i}", 12345, f"2026-12-07T15:0{i}:00.000000+00:00",
             f"2026-12-07T15:{i + 2:02d}:00.000000+00:00", ["2.02", "9.01"]) for i in range(5)]
    rows.append(("0000099999-26-000001", 99999, "2026-12-07T15:00:00.000000+00:00",
                 "2026-12-07T15:01:00.000000+00:00", ["8.01"]))
    connection = live_db(tmp_path, rows)
    filings = pd.DataFrame([{"accession": a, "cik": c, "items_raw": "2.02,9.01",
                             "acceptance_bulk": acc.replace("+00:00", "")[:19] + ".000Z"}
                            for a, c, acc, _, _ in rows if c == 12345])
    fetched = {12345: datetime(2026, 12, 8, tzinfo=timezone.utc)}
    report = history.compare_live(connection, filings, "utc", fetched)
    assert report["passes"] and report["compared"] == 5 and report["out_of_scope_cik"] == 1
    broken = filings.iloc[1:].copy()
    broken.loc[broken.index[0], "items_raw"] = "2.02"
    report = history.compare_live(connection, broken, "utc", fetched)
    assert not report["passes"] and report["missing_count"] == 1 and report["item_mismatch_count"] == 1
    early = history.compare_live(connection, filings, "utc", {12345: datetime(2026, 12, 7, 15, 2, tzinfo=timezone.utc)})
    assert early["after_archive_fetch"] == 3 and early["compared"] == 2


def test_membership_window_excludes_sessions_after_capture_end():
    events = pd.DataFrame({"session": pd.to_datetime(["2026-09-28", "2026-09-29", "2026-09-30", "2026-12-07"])})
    inside, report = history.membership_window(events, "2005-01-03", "2026-09-29")
    assert len(inside) == 2 and report["excluded_membership_unknown"] == 2 and report["excluded_after_end"] == 2


# ---------- crosswalk ----------

def test_name_normalisation_and_symbols():
    assert crosswalk.normalise_name("Alphabet Inc. Class A") == crosswalk.normalise_name("ALPHABET INC.")
    assert crosswalk.normalise_name("JOHNSON & JOHNSON /NJ/") == "JOHNSON AND JOHNSON"
    assert crosswalk.base_symbol("ABC-201905") == "ABC"
    assert crosswalk.base_symbol("BRK.B") == crosswalk.normalise_ticker("BRK-B")


def test_crosswalk_accepts_open_quote_lifetime_but_not_undated_delisting():
    index = pd.DataFrame([{"cik": 1, "company": "Example Widgets", "date_filed": "2025-06-01"},
                          {"cik": 1, "company": "Example Widgets", "date_filed": "2026-12-01"}])
    evidence = crosswalk.evidence_from_index(index, {1: {"tickers": ["EXW"]}})
    row = {"security_name": "Example Widgets Inc Common", "first_quote": "2020-01-01", "last_quote": "NaT"}
    securities = pd.DataFrame([dict(row, symbol="EXW"), dict(row, symbol="EXW-202201"),
                               dict(row, symbol="BAD", last_quote="invalid")])
    table = crosswalk.build_crosswalk(securities, evidence, as_of=date(2026, 12, 7)).set_index("symbol")
    assert table.loc["EXW", "status"] == "matched"
    assert table.loc["EXW", "method"] == "ticker+name"
    assert pd.isna(table.loc["EXW", "last_quote"])
    assert table.loc["EXW", "valid_to"] <= date(2026, 12, 7)
    assert table.loc["EXW-202201", "warnings"] == "invalid_quote_lifetime"
    assert table.loc["BAD", "status"] == "review"


def test_submissions_refuses_an_empty_cik_crosswalk(tmp_path):
    from scripts import build_sec_event_history as build

    (tmp_path / "crosswalk.csv").write_text("cik,candidates\n,\n", encoding="utf-8")
    with pytest.raises(build.IncompleteInput, match="No candidate CIKs"):
        build.stage_submissions(tmp_path, None)


AS_OF = date(2026, 12, 8)


def _security(symbol, name, first, last):
    return {"symbol": symbol, "security_name": name, "first_quote": first, "last_quote": last}


def _rows(cik, company, dates):
    return [{"cik": cik, "company": company, "date_filed": d} for d in dates]


def test_crosswalk_methods_ambiguity_override_and_coverage():
    index_rows = pd.DataFrame(
        _rows(1, "Example Widgets Inc", ["2016-01-04", "2020-05-01", "2026-11-04"])
        + _rows(2, "Twin Name Corp", ["2016-01-04", "2017-06-01"])
        + _rows(3, "Twin Name Corporation", ["2016-03-04", "2017-01-04"])
        + _rows(4, "Old Gadgets Corp", ["2015-02-01", "2015-12-01"]))
    evidence = crosswalk.evidence_from_index(index_rows, {1: {"tickers": ["EXW"], "former_names": []}})
    securities = pd.DataFrame([
        _security("EXW", "Example Widgets Inc", "2010-01-01", "2026-12-07"),
        _security("TWN-201812", "Twin Name Corp", "2010-01-01", "2018-12-01"),
        _security("OLD-201601", "Old Gadgets Corp", "2010-01-01", "2016-01-15"),
        _security("NONE", "Nobody Ltd", "2010-01-01", "2026-12-07"),
    ])
    table = crosswalk.build_crosswalk(securities, evidence, as_of=AS_OF).set_index("symbol")
    assert table.loc["EXW", "method"] == "ticker+name" and table.loc["EXW", "cik"] == 1
    assert table.loc["EXW", "valid_from"] == date(2016, 1, 4)
    assert table.loc["TWN-201812", "status"] == "ambiguous"
    assert table.loc["OLD-201601", "method"] == "name" and table.loc["OLD-201601", "valid_to"] == date(2015, 12, 8)
    assert table.loc["NONE", "status"] == "unmatched"
    fixed = crosswalk.build_crosswalk(securities, evidence, as_of=AS_OF,
                                      overrides={"TWN-201812": {"cik": 3, "reason": "reviewed"}})
    assert fixed.set_index("symbol").loc["TWN-201812", "method"] == "override"
    membership = {"EXW": [{"start": "2016-01-01", "end": "2016-12-31"}],
                  "NONE": [{"start": "2016-01-01", "end": "2016-01-31"}]}
    days = list(pd.bdate_range("2016-01-01", "2016-12-31").date)
    report = crosswalk.coverage(table.reset_index(), membership, days)
    assert 0.9 < report["share"] < 0.95 and report["unmapped_symbols"] == 2  # EXW uncovered before 2016-01-04
    symbol, how = crosswalk.symbol_for_event(1, "2016-06-01", table.reset_index(), membership)
    assert symbol == "EXW" and how == "unique"
    assert crosswalk.symbol_for_event(1, "2018-06-01", table.reset_index(), membership)[0] is None


def test_reused_ticker_never_maps_a_delisted_company_to_the_current_issuer():
    index_rows = pd.DataFrame(
        _rows(10, "Alpha Brewing Corp", ["2015-01-05", "2016-06-01", "2017-03-01"])
        + _rows(20, "Zeta Robotics Inc", ["2019-01-07", "2023-01-05", "2026-11-02"]))
    meta = {20: {"tickers": ["ABC"], "former_names": []}}
    evidence = crosswalk.evidence_from_index(index_rows, meta)
    securities = pd.DataFrame([_security("ABC-201703", "Alpha Brewing Corp", "2005-01-03", "2017-03-15"),
                               _security("ABC", "Zeta Robotics Inc", "2019-01-02", "2026-12-07")])
    table = crosswalk.build_crosswalk(securities, evidence, as_of=AS_OF).set_index("symbol")
    assert table.loc["ABC-201703", "cik"] == 10 and table.loc["ABC-201703", "method"] == "name"
    assert "20" not in str(table.loc["ABC-201703", "candidates"]).split(",")
    assert table.loc["ABC", "cik"] == 20 and table.loc["ABC", "method"] == "ticker+name"
    # Ticker-only evidence is not admitted for a delisted symbol even without a name match.
    renamed = pd.DataFrame([_security("ABC-201703", "Something Else Inc", "2005-01-03", "2017-03-15")])
    assert crosswalk.build_crosswalk(renamed, evidence, as_of=AS_OF).iloc[0]["status"] == "unmatched"


def test_sequential_ciks_split_windows_and_events_follow_dates():
    index_rows = pd.DataFrame(
        _rows(30, "Gamma Holdings Inc", ["2015-02-02", "2016-11-01"])
        + _rows(31, "Gamma Inc", ["2017-01-03", "2026-11-02"])
        + _rows(30, "Gamma Inc", ["2014-02-03", "2016-12-01"]))
    evidence = crosswalk.evidence_from_index(index_rows)
    securities = pd.DataFrame([_security("GAM", "Gamma Inc", "2010-01-04", "2026-12-07")])
    table = crosswalk.build_crosswalk(securities, evidence, as_of=AS_OF)
    assert set(table["status"]) == {"matched"} and set(table["cik"]) == {30, 31}
    assert all(m.endswith("_sequential") for m in table["method"])
    membership = {"GAM": [{"start": "2010-01-04", "end": "2026-12-07"}]}
    assert crosswalk.symbol_for_event(30, "2016-06-01", table, membership)[0] == "GAM"
    assert crosswalk.symbol_for_event(31, "2016-06-01", table, membership)[0] is None
    assert crosswalk.symbol_for_event(31, "2020-06-01", table, membership)[0] == "GAM"
    assert crosswalk.symbol_for_event(30, "2020-06-01", table, membership)[0] is None


def test_cik_outliving_delisted_symbol_needs_review():
    index_rows = pd.DataFrame(_rows(40, "Delta Foods Inc", ["2015-02-02", "2016-02-01", "2019-06-03"]))
    evidence = crosswalk.evidence_from_index(index_rows)
    securities = pd.DataFrame([_security("DLT-201603", "Delta Foods Inc", "2010-01-04", "2016-03-01")])
    row = crosswalk.build_crosswalk(securities, evidence, as_of=AS_OF).iloc[0]
    assert row["status"] == "review" and "cik_outlives_symbol" in row["warnings"]


def test_history_policy_records_owner_decisions():
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    assert policy["policy_id"] == "us_sec_event_history_v1"
    assert policy["owner_decisions"]["date"] == "2026-12-08"
    assert policy["availability"]["lag_minutes_floor"] >= 30
    assert policy["universe"]["index"] == "S&P 500"
    assert policy["ai"]["budget_usd"] == 100
    assert policy["paper_authorized"] is False and policy["live_authorized"] is False
    frozen = json.loads((POLICY.parent / "us_sec_event_shadow_v1.json").read_text(encoding="utf-8"))
    assert policy["horizon"] == frozen["horizon"] and policy["costs"] == frozen["costs"]
    assert policy["benchmark"] == frozen["benchmark"] and policy["evaluation"]["development"] == frozen["evaluation"]["development"]
    assert set(policy["hypotheses"]) == {"H1", "H2", "H3", "H4", "H5", "H6", "H7"}
    assert sum(h["max_variants"] for h in policy["hypotheses"].values()) <= 28


# ---------- build script ----------

class FakeResponse:
    def __init__(self, status, body):
        self.http_status, self.body = status, body
        self.capture_version = "cap-1"
        self.observed_at = datetime(2026, 12, 8, tzinfo=timezone.utc)


class FakeClient:
    def __init__(self, index_text, gate=True):
        self.index_text, self.gate, self.days = index_text, gate, []

    def enabled(self):
        return self.gate, "test"

    def daily_form_index(self, day):
        from deepstock.data.sec_edgar import SecGateClosed
        if not self.gate:
            raise SecGateClosed("DEEPSTOCK_SEC_LIVE_ENABLED is not true")
        self.days.append(day)
        return FakeResponse(200, self.index_text)


def test_index_stage_fetches_business_days_and_resumes(tmp_path):
    from scripts import build_sec_event_history as build
    fixture = (Path(__file__).parent / "fixtures/us_events/form.20260310.idx").read_text(encoding="utf-8")
    client = FakeClient(fixture)
    assert build.main(["index", "--root", str(tmp_path), "--start", "2026-03-06", "--end", "2026-03-10"], client=client) == 0
    assert [d.isoformat() for d in client.days] == ["2026-03-06", "2026-03-09", "2026-03-10"]
    saved = json.loads((tmp_path / "index/2026/form.20260310.json").read_text())
    assert saved["status"] == "ok" and all(r["form"] in build.INDEX_FORMS for r in saved["rows"])
    client.days.clear()
    assert build.main(["index", "--root", str(tmp_path), "--start", "2026-03-06", "--end", "2026-03-10"], client=client) == 0
    assert client.days == []


def test_index_stage_blocked_without_gate(tmp_path):
    from scripts import build_sec_event_history as build
    assert build.main(["index", "--root", str(tmp_path), "--start", "2026-03-09", "--end", "2026-03-09"],
                      client=FakeClient("", gate=False)) == 2


# ---------- review fixes: completeness, fair access, refusal chain ----------

class ScriptedClient:
    """Fake fair-access-wrapped client: index responses by day, headers by accession."""

    def __init__(self, index=None, headers=None, stop_on=None):
        self.index, self.headers, self.stop_on = index or {}, headers or {}, stop_on
        self.calls = 0

    def enabled(self):
        return True, "test"

    def daily_form_index(self, day):
        from deepstock.strategies.us.sec_events.fair_access import SecAccessStopped
        self.calls += 1
        if self.stop_on == day:
            raise SecAccessStopped("HTTP 403 for daily-form-index", datetime(2026, 12, 8, 15, tzinfo=timezone.utc))
        status, body = self.index.get(day, (200, INDEX_TEXT))
        return FakeResponse(status, body)

    def filing_header(self, cik, accession):
        self.calls += 1
        if accession in self.headers:
            return FakeResponse(200, self.headers[accession])
        return FakeResponse(404, "")


INDEX_TEXT = (Path(__file__).parent / "fixtures/us_events/form.20260310.idx").read_text(encoding="utf-8")


def test_index_failures_404s_and_bad_lines_leave_stage_incomplete(tmp_path):
    from scripts import build_sec_event_history as build
    client = ScriptedClient(index={date(2026, 3, 9): (404, ""), date(2026, 3, 10): (500, "")})
    code = build.main(["index", "--root", str(tmp_path), "--start", "2026-03-06", "--end", "2026-03-10"], client=client)
    manifest = json.loads((tmp_path / "index-manifest.json").read_text())
    assert code == 4 and not manifest["complete"] and manifest["missing_count"] == 2
    bad = ScriptedClient(index={date(2026, 3, 9): (200, INDEX_TEXT + "garbage line without columns\n"),
                                date(2026, 3, 10): (200, INDEX_TEXT)})
    build.main(["index", "--root", str(tmp_path), "--start", "2026-03-06", "--end", "2026-03-10"], client=bad)
    assert json.loads((tmp_path / "index-manifest.json").read_text())["missing_days"] == ["2026-03-09"]
    ok = ScriptedClient()
    assert build.main(["index", "--root", str(tmp_path), "--start", "2026-03-06", "--end", "2026-03-10"], client=ok) == 0
    assert ok.calls == 1 and json.loads((tmp_path / "index-manifest.json").read_text())["complete"]


def test_listed_closure_404_is_accepted(tmp_path):
    from scripts import build_sec_event_history as build
    client = ScriptedClient(index={date(2018, 12, 5): (404, "")})
    assert build.main(["index", "--root", str(tmp_path), "--start", "2018-12-05", "--end", "2018-12-05"], client=client) == 0
    assert client.calls == 1
    record = json.loads((tmp_path / "index/2018/form.20181205.json").read_text())
    assert record["status"] == "not_found_closure" and record["http_status"] == 404


@pytest.mark.parametrize("day, http, code", [("2019-12-24", 404, 0), ("2019-12-24", 500, 4),
                                             ("2026-12-24", 404, 4)])
def test_live_closure_cannot_waive_archive_checks(tmp_path, day, http, code):
    from scripts import build_sec_event_history as build
    client = ScriptedClient(index={date.fromisoformat(day): (http, "")})
    assert build.main(["index", "--root", str(tmp_path), "--start", day, "--end", day], client=client) == code
    manifest = json.loads((tmp_path / "index-manifest.json").read_text())
    assert client.calls == manifest["days"] == 1
    assert manifest["missing_days"] == ([day] if code else [])


def test_unlisted_index_is_only_accepted_on_registered_closure(tmp_path):
    from deepstock.data.sec_edgar import SecIndexUnavailable
    from scripts import build_sec_event_history as build

    class MissingIndex:
        def daily_form_index(self, day):
            raise SecIndexUnavailable("Unlisted index", "directory-capture")

    client = MissingIndex()
    counts = {"rows": 0}
    path = tmp_path / "index.json"
    assert build._fetch_index_day(client, date(2018, 12, 5), path, counts, {"2018-12-05"}) == "not_found_closure"
    assert json.loads(path.read_text())["capture_version"] == "directory-capture"
    assert build._fetch_index_day(client, date(2026, 12, 7), tmp_path / "missing.json", counts, set()) == "failed"


def test_registered_unlisted_day_can_use_exact_quarterly_rows(tmp_path):
    from deepstock.data.sec_edgar import SecIndexUnavailable
    from scripts import build_sec_event_history as build

    master = ("CIK|Company Name|Form Type|Date Filed|Filename\n---\n"
              "1|Example Co|8-K|2016-03-31|edgar/data/1/0000000001-16-000001.txt\n"
              "1|Example Co|8-K|2016-03-30|edgar/data/1/0000000001-16-000002.txt\n"
              "2||485BPOS|2016-02-26|edgar/data/2/0000000002-16-000003.txt\n")

    class UnlistedDay:
        def daily_form_index(self, requested):
            raise SecIndexUnavailable("Unlisted day", "daily-directory")

        def get(self, endpoint, url):
            if endpoint.endswith("directory"):
                return FakeResponse(200, '{"directory":{"item":[{"name":"master.zip"}]}}')
            return FakeResponse(200, master)

    archive = build.QuarterlyRecovery(UnlistedDay(), {"2016-03-31", "2016-03-29"})
    path = tmp_path / "gap.json"
    counts = {"rows": 0}
    assert build._fetch_index_day(UnlistedDay(), date(2016, 3, 31), path, counts, set(), archive) == "quarterly_recovered"
    data = json.loads(path.read_text())
    assert data["source_kind"] == "quarterly_master" and data["daily_listing_capture_version"] == "daily-directory"
    assert [row["accession"] for row in data["rows"]] == ["0000000001-16-000001"]
    assert build._fetch_index_day(UnlistedDay(), date(2016, 3, 29), path, counts, set(), archive) == "failed"
    invalid = master.replace("Example Co|8-K|2016-03-31", "|8-K|2016-03-31")
    with pytest.raises(ValueError, match="Missing company name in an in-scope quarterly filing"):
        build.quarterly_rows(invalid, 2016, 1, {"2016-03-31"})


def test_sec_403_stops_index_stage_with_exit_3(tmp_path):
    from scripts import build_sec_event_history as build
    client = ScriptedClient(stop_on=date(2026, 3, 9))
    code = build.main(["index", "--root", str(tmp_path), "--start", "2026-03-06", "--end", "2026-03-10"], client=client)
    manifest = json.loads((tmp_path / "index-manifest.json").read_text())
    assert code == 3 and client.calls == 2 and not manifest["complete"]
    assert manifest["missing_days"] == ["2026-03-09", "2026-03-10"]


def _write_submissions(root, n, complete=True):
    rows = [{"cik": 1000 + i, "accession": f"{1000 + i:010d}-20-{i:06d}", "form": "8-K", "filing_date": "2020-03-02",
             "acceptance_bulk": "2020-03-02T16:05:00.000Z", "items_raw": "2.02,9.01"} for i in range(n)]
    for row in rows:
        path = root / "submissions" / f"{row['cik']}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"cik": row["cik"], "rows": [row], "fetched_at_utc": "2026-12-08T00:00:00+00:00"}))
    (root / "submissions-manifest.json").write_text(json.dumps({"complete": complete, "incomplete_reasons": []}))
    return rows


def _header(accession):
    return HEADER_TEMPLATE.replace("{ACC}", accession)


HEADER_TEMPLATE = """<SEC-HEADER>
ACCESSION NUMBER:		{ACC}
CONFORMED SUBMISSION TYPE:	8-K
ITEM INFORMATION:		Results of Operations and Financial Condition
ITEM INFORMATION:		Financial Statements and Exhibits
FILED AS OF DATE:		20200302
<ACCEPTANCE-DATETIME>20200302160500
FILER:
	COMPANY DATA:
		COMPANY CONFORMED NAME:			EXAMPLE CO
		CENTRAL INDEX KEY:			0000001000
</SEC-HEADER>"""


def test_calibration_requires_all_500_and_resumes(tmp_path):
    from scripts import build_sec_event_history as build
    rows = _write_submissions(tmp_path, 520)
    headers = {r["accession"]: _header(r["accession"]) for r in rows}
    partial = ScriptedClient(headers=dict(list(headers.items())[:300]))
    assert build.main(["calibrate", "--root", str(tmp_path)], client=partial) == 4
    calibration = json.loads((tmp_path / "calibration.json").read_text())
    assert not calibration["accepted"] and calibration["pairs"] < 500
    first_pairs = calibration["pairs"]
    with pytest.raises(build.IncompleteInput):
        build.require_calibration(tmp_path)
    full = ScriptedClient(headers=headers)
    assert build.main(["calibrate", "--root", str(tmp_path)], client=full) == 0
    calibration = json.loads((tmp_path / "calibration.json").read_text())
    assert calibration["accepted"] and calibration["pairs"] == 500 and calibration["mode"] == "eastern_labelled_utc"
    assert full.calls == 500 - first_pairs  # verified pairs are reused; only the missing ones are fetched
    assert build.require_calibration(tmp_path)["mode"] == "eastern_labelled_utc"


def test_calibration_refuses_small_pool(tmp_path):
    from scripts import build_sec_event_history as build
    _write_submissions(tmp_path, 120)
    assert build.main(["calibrate", "--root", str(tmp_path)], client=ScriptedClient()) == 4


def test_events_stage_refuses_incomplete_inputs_and_low_lag(tmp_path, monkeypatch):
    from scripts import build_sec_event_history as build
    args = ["events", "--root", str(tmp_path), "--membership-capture", str(tmp_path / "m"), "--live-root", str(tmp_path)]
    assert build.main(args, client=ScriptedClient()) == 4  # nothing built yet
    (tmp_path / "index-manifest.json").write_text(json.dumps({"complete": True}))
    (tmp_path / "crosswalk-report.json").write_text(json.dumps({"complete": False, "incomplete_reasons": ["coverage 0.9"]}))
    assert build.main(args, client=ScriptedClient()) == 4
    (tmp_path / "crosswalk-report.json").write_text(json.dumps({"complete": True, "membership_capture_version": "m"}))
    (tmp_path / "calibration.json").write_text(json.dumps({"complete": True, "pairs": 500, "mode": "utc"}))
    (tmp_path / "live-check.json").write_text(json.dumps({"complete": True}))
    assert build.main(args, client=ScriptedClient()) == 4  # A4: no run-day replay record
    monkeypatch.setattr(build, "a4_inputs", lambda live_root, record, sha: ({"lag_amendment_id": "A4"}, {"records": []}))
    monkeypatch.setattr(build, "live_lag", lambda root, today, replay_records=None: {
        "status": "insufficient_complete_sessions", "complete_sessions": 6, "required_sessions": 10})
    assert build.main(args, client=ScriptedClient()) == 4
    monkeypatch.setattr(build, "live_lag", lambda root, today, replay_records=None: {
        "status": "calibrated", "lag_minutes": 45, "stop": False, "stop_above_minutes": 120,
        "complete_sessions": 10, "required_sessions": 10})
    assert build.main(args + ["--lag-minutes", "30"], client=ScriptedClient()) == 4


def test_membership_requires_full_development_scope(tmp_path, monkeypatch):
    from scripts import build_sec_event_history as build, download_norgate_membership as download

    manifest = {"status": "required_scope_observed", "source_start": "2005-01-01",
                "source_end": "2026-09-29", "required_start": "2024-12-31", "failures": [],
                "watchlist": "S&P 500 Current & Past",
                "membership_contract": {"contract_id": "norgate-effective-membership-v1"}}
    monkeypatch.setattr(download, "load_capture", lambda *a, **k: ({}, manifest, "m"))
    with pytest.raises(build.IncompleteInput, match="after the first development session"):
        build.load_membership(tmp_path)
    manifest["required_start"] = "2015-01-02"
    assert build.load_membership(tmp_path)[1]["membership_capture_version"] == "m"
    manifest["membership_contract"] = None
    with pytest.raises(build.IncompleteInput, match="effective membership"):
        build.load_membership(tmp_path)


def test_filings_before_calendar_start_are_counted_not_crashing():
    rows = [
        # Before the XNYS calendar (2014-01-02): previously raised DateOutOfBounds.
        {"cik": 1, "accession": "0000000001-13-000001", "form": "8-K", "filing_date": "2013-10-29",
         "acceptance_bulk": "2013-10-29T16:05:00.000Z", "items_raw": "2.02"},
        # Public before the first session's 09:00 ET cutoff: its prior session is outside the calendar.
        {"cik": 1, "accession": "0000000001-14-000001", "form": "8-K", "filing_date": "2014-01-02",
         "acceptance_bulk": "2014-01-02T07:30:00.000Z", "items_raw": "5.02"},
        # First admissible: public after the first cutoff, decision session 2014-01-03.
        {"cik": 1, "accession": "0000000001-14-000002", "form": "8-K", "filing_date": "2014-01-02",
         "acceptance_bulk": "2014-01-02T10:00:00.000Z", "items_raw": "4.02"},
    ]
    events, audit = history.history_events(pd.DataFrame(rows), lag_minutes=30, acceptance_mode="eastern_labelled_utc")
    assert audit["before_calendar_start"] == 2 and audit["events"] == 1
    assert events["accession"].tolist() == ["0000000001-14-000002"]
    assert events["session"].iloc[0] == pd.Timestamp("2014-01-03")
