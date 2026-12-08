"""Historical EDGAR event build and CIK-to-Norgate crosswalk (policy us_sec_event_history_v1)."""
from __future__ import annotations

from datetime import datetime, timezone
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
    connection.commit()
    return connection


def test_lag_from_live_and_live_comparison(tmp_path):
    rows = [(f"0000012345-26-00000{i}", 12345, f"2026-12-07T15:0{i}:00.000000+00:00",
             f"2026-12-07T15:{i + 2:02d}:00.000000+00:00", ["2.02", "9.01"]) for i in range(5)]
    connection = live_db(tmp_path, rows)
    lag = history.lag_from_live(connection)
    assert lag["n"] == 5 and lag["lag_minutes"] == 30 and lag["p99"] == pytest.approx(2.0)
    filings = pd.DataFrame([{"accession": a, "cik": c, "items_raw": "2.02,9.01",
                             "acceptance_bulk": acc.replace("+00:00", "")[:19] + ".000Z"} for a, c, acc, _, _ in rows])
    report = history.compare_live(connection, pd.DataFrame(), filings, "utc")
    assert report["passes"]
    broken = filings.iloc[1:].copy()
    broken.loc[broken.index[0], "items_raw"] = "2.02"
    report = history.compare_live(connection, pd.DataFrame(), broken, "utc")
    assert not report["passes"] and report["missing_count"] == 1 and report["item_mismatch_count"] == 1


# ---------- crosswalk ----------

def test_name_normalisation_and_symbols():
    assert crosswalk.normalise_name("Alphabet Inc. Class A") == crosswalk.normalise_name("ALPHABET INC.")
    assert crosswalk.normalise_name("JOHNSON & JOHNSON /NJ/") == "JOHNSON AND JOHNSON"
    assert crosswalk.base_symbol("ABC-201905") == "ABC"
    assert crosswalk.base_symbol("BRK.B") == crosswalk.normalise_ticker("BRK-B")


def test_crosswalk_methods_ambiguity_override_and_coverage():
    index_rows = pd.DataFrame([
        {"cik": 1, "company": "Example Widgets Inc", "date_filed": "2016-01-04"},
        {"cik": 1, "company": "Example Widgets Inc", "date_filed": "2024-01-04"},
        {"cik": 2, "company": "Twin Name Corp", "date_filed": "2016-01-04"},
        {"cik": 3, "company": "Twin Name Corporation", "date_filed": "2017-01-04"},
        {"cik": 4, "company": "Old Gadgets Corp", "date_filed": "2015-02-01"},
    ])
    evidence = crosswalk.evidence_from_index(index_rows, {1: {"tickers": ["EXW"], "former_names": []}})
    securities = pd.DataFrame([
        {"symbol": "EXW", "security_name": "Example Widgets Inc", "first_quote": "2010-01-01", "last_quote": "2026-12-07"},
        {"symbol": "TWN-201812", "security_name": "Twin Name Corp", "first_quote": "2010-01-01", "last_quote": "2018-12-01"},
        {"symbol": "OLD-201601", "security_name": "Old Gadgets Corp", "first_quote": "2010-01-01", "last_quote": "2016-01-15"},
        {"symbol": "NONE", "security_name": "Nobody Ltd", "first_quote": "2010-01-01", "last_quote": "2026-12-07"},
    ])
    table = crosswalk.build_crosswalk(securities, evidence).set_index("symbol")
    assert table.loc["EXW", "method"] == "ticker+name" and table.loc["EXW", "cik"] == 1
    assert table.loc["TWN-201812", "status"] == "ambiguous"
    assert table.loc["OLD-201601", "method"] == "name"
    assert table.loc["NONE", "status"] == "unmatched"
    fixed = crosswalk.build_crosswalk(securities, evidence, {"TWN-201812": {"cik": 3, "reason": "reviewed"}})
    assert fixed.set_index("symbol").loc["TWN-201812", "method"] == "override"
    membership = {"EXW": [{"start": "2016-01-01", "end": "2016-12-31"}],
                  "NONE": [{"start": "2016-01-01", "end": "2016-01-31"}]}
    days = list(pd.bdate_range("2016-01-01", "2016-12-31").date)
    report = crosswalk.coverage(table.reset_index(), membership, days)
    assert 0.9 < report["share"] < 0.95 and report["unmapped_symbols"] == 1
    symbol, how = crosswalk.symbol_for_event(1, "2016-06-01", table.reset_index(), membership)
    assert symbol == "EXW" and how == "unique"
    assert crosswalk.symbol_for_event(1, "2018-06-01", table.reset_index(), membership)[0] is None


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
