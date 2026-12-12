"""Crosswalk amendment A3: SEC ticker file, loose names, delisting records, listed window end."""
from __future__ import annotations

from datetime import date, datetime, timezone
import hashlib
import json

import pandas as pd
import pytest

from deepstock.strategies.us.sec_events import crosswalk, history

AS_OF = date(2026, 12, 7)


def _security(symbol, name, first, last):
    return {"symbol": symbol, "security_name": name, "first_quote": first, "last_quote": last}


def _rows(cik, company, dates):
    return [{"cik": cik, "company": company, "date_filed": d} for d in dates]


def _build(index_rows, securities, meta=None, tickers=None):
    evidence = crosswalk.evidence_from_index(pd.DataFrame(index_rows), meta, tickers)
    return crosswalk.build_crosswalk(pd.DataFrame(securities), evidence, as_of=AS_OF), evidence


def test_loose_keys_cover_sec_conformed_name_forms():
    pairs = [("T. Rowe Price Group Inc", "PRICE T ROWE GROUP INC"), ("Moody's Corp", "MOODYS CORP /DE/"),
             ("J.M. Smucker Co", "SMUCKER J M CO"), ("Eli Lilly & Co", "LILLY ELI & CO"),
             ("Charles Schwab Corp Common", "SCHWAB CHARLES CORP"), ("Amazon.com Inc", "AMAZON COM INC"),
             ("Estee Lauder Companies Inc Class A", "LAUDER ESTEE COMPANIES INC"),
             ("Intl Paper Co", "INTERNATIONAL PAPER CO")]
    for norgate, sec in pairs:
        assert crosswalk.loose_keys(norgate) & crosswalk.loose_keys(sec), (norgate, sec)
        assert crosswalk.normalise_name(norgate) != crosswalk.normalise_name(sec) or norgate.startswith("Amazon")
    assert not crosswalk.loose_keys("AB Inc") and not crosswalk.loose_keys("The Co")
    assert not crosswalk.loose_keys("Alpha Beta Corp") & crosswalk.loose_keys("Alpha Gamma Corp")


def test_sec_ticker_file_matches_listed_member_whose_name_differs():
    index = _rows(7, "MOODYS CORP /DE/", ["2014-02-03", "2020-05-01", "2026-11-03"])
    securities = [_security("MCO", "Moody's Corp", "2000-01-03", "2026-12-07")]
    # Before A3 the CIK never became a candidate, so its submissions (and tickers) were never fetched.
    table, _ = _build(index, securities, tickers={7: {"MCO"}})
    row = table.iloc[0]
    assert row["status"] == "matched" and row["cik"] == 7 and row["method"] == "ticker+name_loose"
    assert row["valid_to"] == AS_OF  # A3: listed and still filing, mapped to the quote life's end
    only_loose, _ = _build(index, securities)
    assert only_loose.iloc[0]["method"] == "name_loose"


def test_sec_ticker_file_never_maps_a_delisted_symbol():
    index = _rows(10, "Alpha Brewing Corp", ["2015-01-05", "2017-03-01"]) + _rows(20, "Zeta Robotics Inc", ["2019-01-07", "2026-11-02"])
    table, _ = _build(index, [_security("ABC-201703", "Something Else Inc", "2005-01-03", "2017-03-15")],
                      tickers={20: {"ABC"}})
    assert table.iloc[0]["status"] == "unmatched" and table.iloc[0]["candidates"] == ""


def test_loose_name_is_only_a_fallback_and_respects_ambiguity():
    index = (_rows(1, "Price T Rowe Group Inc", ["2015-01-05", "2020-01-06"])
             + _rows(2, "T Rowe Price Group Inc", ["2015-01-05", "2020-01-06"]))
    table, _ = _build(index, [_security("TRW-202003", "T. Rowe Price Group Inc", "2010-01-04", "2020-03-02")])
    row = table.iloc[0]
    assert row["cik"] == 2 and row["method"] == "name" and row["candidates"] == "2"
    clash = _rows(3, "Lilly Eli & Co", ["2015-01-05", "2020-01-06"]) + _rows(4, "ELI LILLY CO", ["2016-01-05", "2019-01-06"])
    table, _ = _build(clash, [_security("LLY-202003", "Eli & Lilly Corp", "2010-01-04", "2020-03-02")])
    assert table.iloc[0]["status"] == "ambiguous" and table.iloc[0]["candidates"] == "3,4"
    outside, _ = _build(_rows(5, "SMUCKER J M CO", ["2021-01-05", "2022-01-06"]),
                        [_security("SJM-201912", "J.M. Smucker Co", "2010-01-04", "2019-12-02")])
    assert outside.iloc[0]["status"] == "unmatched"  # loose names still need dated overlap with the quote life


def _delisting_meta(*dates):
    return {"tickers": [], "former_names": [], "delisting_filings": [{"form": "25-NSE", "filing_date": d} for d in dates]}


def test_delisting_record_breaks_a_tie_only_when_unique():
    index = (_rows(30, "Twin Foods Inc", ["2015-02-02", "2018-05-01"])
             + _rows(31, "Twin Foods Inc", ["2015-03-02", "2018-04-02"]))
    securities = [_security("TWF-201806", "Twin Foods Inc", "2005-01-03", "2018-06-01")]
    unknown, _ = _build(index, securities)
    assert unknown.iloc[0]["status"] == "ambiguous"
    table, _ = _build(index, securities, meta={30: _delisting_meta("2018-05-22"), 31: _delisting_meta()})
    row = table.iloc[0]
    assert row["status"] == "matched" and row["cik"] == 30 and row["method"] == "name+delisting"
    both, _ = _build(index, securities, meta={30: _delisting_meta("2018-05-22"), 31: _delisting_meta("2018-05-25")})
    assert both.iloc[0]["status"] == "ambiguous"
    far, _ = _build(index, securities, meta={30: _delisting_meta("2017-01-03"), 31: _delisting_meta()})
    assert far.iloc[0]["status"] == "ambiguous"


def test_delisting_record_clears_cik_outlives_symbol_and_ends_at_last_quote():
    index = _rows(40, "Delta Foods Inc", ["2015-02-02", "2016-02-01", "2019-06-03"])
    securities = [_security("DLT-201603", "Delta Foods Inc", "2010-01-04", "2016-03-01")]
    table, _ = _build(index, securities, meta={40: _delisting_meta("2016-02-19")})
    row = table.iloc[0]
    assert row["status"] == "matched" and row["warnings"] == "" and row["valid_to"] == date(2016, 3, 1)
    assert "delisting" in row["method"]
    assert "outlives_symbol_delisting_record" in row["notes"]
    no_record, _ = _build(index, securities, meta={40: _delisting_meta()})
    assert no_record.iloc[0]["status"] == "review" and "cik_outlives_symbol" in no_record.iloc[0]["warnings"]


def test_listed_window_end_needs_an_active_filer():
    index = _rows(50, "Epsilon Corp", ["2015-01-05", "2026-10-30"]) + _rows(51, "Omega Inc", ["2015-01-05", "2024-06-03"])
    securities = [_security("EPS", "Epsilon Corp", "2010-01-04", "2026-12-07"),
                  _security("OMG", "Omega Inc", "2010-01-04", "2026-12-07"),
                  _security("EPX-202611", "Epsilon Corp", "2010-01-04", "2026-11-20")]
    table, _ = _build(index, securities)
    table = table.set_index("symbol")
    assert table.loc["EPS", "valid_to"] == AS_OF
    assert table.loc["OMG", "valid_to"] == date(2024, 6, 10)  # filer stale for more than 400 days
    assert table.loc["EPX-202611", "valid_to"] == date(2026, 11, 6)  # delisted: last filing plus grace


def test_submissions_keep_delisting_records_from_recent_block():
    document = {"cik": "0000000099", "name": "Example", "tickers": [], "formerNames": [],
                "filings": {"recent": {"accessionNumber": ["0000000099-18-000001", "0000000099-18-000002"],
                                       "filingDate": ["2018-05-01", "2018-05-22"],
                                       "acceptanceDateTime": ["2018-05-01T16:05:00.000Z", "2018-05-22T09:00:00.000Z"],
                                       "form": ["8-K", "25-NSE"], "items": ["2.01", ""]},
                            "files": []}}
    parsed = history.parse_submissions(document)
    assert parsed["delisting_filings"] == [{"form": "25-NSE", "filing_date": "2018-05-22"}]
    assert [r["form"] for r in parsed["rows"]] == ["8-K"]


class _Response:
    def __init__(self, body, status=200):
        self.http_status, self.body = status, body
        self.capture_version = "cap-a3"
        self.observed_at = datetime(2026, 12, 9, tzinfo=timezone.utc)


class _Client:
    def __init__(self, bodies):
        self.bodies, self.urls = bodies, []

    def get(self, endpoint, url):
        self.urls.append(url)
        return _Response(self.bodies[url]) if url in self.bodies else _Response("", 404)


def test_ticker_stage_validates_and_records_capture(tmp_path):
    from scripts import build_sec_event_history as build
    body = json.dumps({"fields": ["cik", "name", "ticker", "exchange"],
                       "data": [[7, "MOODYS CORP /DE/", "MCO", "NYSE"], [8, "Other", "OTH", "Nasdaq"]]})
    result = build.stage_tickers(tmp_path, _Client({build.TICKER_FILE_URL: body}))
    assert result["complete"] and result["tickers"] == 2 and result["capture_version"] == "cap-a3"
    tickers, version = build.load_sec_tickers(tmp_path)
    assert tickers == {7: {"MCO"}, 8: {"OTH"}} and version == "cap-a3"
    bad = build.stage_tickers(tmp_path / "bad", _Client({build.TICKER_FILE_URL: json.dumps({"0": {"cik_str": 1}})}))
    assert bad["complete"] is False
    missing = build.stage_tickers(tmp_path / "missing", _Client({}))
    assert missing["complete"] is False and not (tmp_path / "missing" / "sec-company-tickers.json").exists()


def test_ticker_record_hash_is_line_ending_independent(tmp_path):
    """Records written on a CRLF (Windows) checkout before LF pinning stay valid; other hashes do not."""
    from scripts import build_sec_event_history as build
    body = json.dumps({"fields": ["cik", "name", "ticker", "exchange"], "data": [[7, "MOODYS CORP /DE/", "MCO", "NYSE"]]})
    build.stage_tickers(tmp_path, _Client({build.TICKER_FILE_URL: body}))
    path = tmp_path / "sec-company-tickers.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    lf, crlf = build.text_sha256_forms(build.CROSSWALK_AMENDMENT)
    assert record["amendment_sha256"] == lf == hashlib.sha256(
        build.CROSSWALK_AMENDMENT.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    for accepted in (lf, crlf):
        path.write_text(json.dumps({**record, "amendment_sha256": accepted}), encoding="utf-8")
        assert build.load_sec_tickers(tmp_path)[1] == "cap-a3"
    path.write_text(json.dumps({**record, "amendment_sha256": "0" * 64}), encoding="utf-8")
    with pytest.raises(build.IncompleteInput, match="A3 provenance"):
        build.load_sec_tickers(tmp_path)


def test_submissions_refresh_delisting_only_on_request(tmp_path, monkeypatch):
    from scripts import build_sec_event_history as build
    monkeypatch.setattr(build, "OVERRIDES", tmp_path / "no-overrides.json")
    (tmp_path / "submissions").mkdir()
    (tmp_path / "crosswalk.csv").write_text("cik,candidates\n,99\n,\n", encoding="utf-8")
    old = {"cik": 99, "rows": [], "former_names": [], "tickers": []}
    (tmp_path / "submissions" / "99.json").write_text(json.dumps(old), encoding="utf-8")
    document = {"cik": "0000000099", "name": "Example", "tickers": [], "formerNames": [],
                "filings": {"recent": {"accessionNumber": ["0000000099-18-000002"], "filingDate": ["2018-05-22"],
                                       "acceptanceDateTime": ["2018-05-22T09:00:00.000Z"], "form": ["25-NSE"],
                                       "items": [""]}, "files": []}}
    client = _Client({history.submissions_url(99): json.dumps(document)})
    assert build.stage_submissions(tmp_path, client)["skipped"] == 1 and client.urls == []
    manifest = build.stage_submissions(tmp_path, client, refresh_delisting=True)
    assert manifest["refreshed"] == 1 and manifest["complete"]
    saved = json.loads((tmp_path / "submissions" / "99.json").read_text())
    assert saved["delisting_filings"][0]["form"] == "25-NSE"
    client.urls.clear()
    assert build.stage_submissions(tmp_path, client, refresh_delisting=True)["skipped"] == 1 and client.urls == []


def test_gap_diagnostics_lists_nearest_sec_names():
    index = _rows(60, "KAPPA SYSTEMS HOLDINGS INC", ["2015-01-05", "2019-01-07"]) + _rows(61, "Lambda Inc", ["2015-01-05"])
    securities = [_security("KAP-201902", "Kappa Sys Partners Inc", "2010-01-04", "2019-02-01")]
    table, evidence = _build(index, securities)
    assert table.iloc[0]["status"] == "unmatched"
    sheet = crosswalk.gap_diagnostics(table, pd.DataFrame(securities), evidence, {"KAP-201902": 900, "GONE": 5})
    assert list(sheet["symbol"]) == ["KAP-201902", "GONE"]
    assert sheet.iloc[0]["nearest_sec_names"].startswith("60|KAPPA SYSTEMS HOLDINGS INC|2015-01-05..2019-01-07")
    assert sheet.iloc[1]["statuses"] == "not_in_security_master"


def test_crosswalk_stage_uses_ticker_file_and_writes_review_sheets(tmp_path, monkeypatch):
    from scripts import build_sec_event_history as build
    index = pd.DataFrame(_rows(7, "MOODYS CORP /DE/", ["2014-02-03", "2020-05-01", "2026-11-03"])
                         + _rows(9, "Gone Co", ["2015-01-05", "2016-01-04"]))
    monkeypatch.setattr(build, "load_index_rows", lambda root: index)
    membership = {"MCO": [{"start": "2015-01-02", "end": "2026-12-07"}],
                  "NOPE-201601": [{"start": "2015-01-02", "end": "2015-03-31"}]}
    monkeypatch.setattr(build, "load_membership", lambda capture: (membership, {"source_end": "2026-12-07"}))
    (tmp_path / "submissions").mkdir()
    (tmp_path / "submissions" / "7.json").write_text(json.dumps(_delisting_meta()), encoding="utf-8")
    (tmp_path / "sec-company-tickers.json").write_text(json.dumps(
        {"capture_version": "cap-t", "source_url": build.TICKER_FILE_URL, "complete": True,
         "amendment_sha256": build.text_sha256(build.CROSSWALK_AMENDMENT),
         "rows": [{"cik": 7, "ticker": "MCO"}]}), encoding="utf-8")
    master = tmp_path / "security-master.csv"
    pd.DataFrame([_security("MCO", "Moody's Corp Common", "2000-01-03", None),
                  _security("NOPE-201601", "Nope Holdings Inc", "2000-01-03", "2016-01-15")]).to_csv(master, index=False)
    summary = build.stage_crosswalk(tmp_path, master, tmp_path, AS_OF)
    assert summary["by_method"] == {"ticker+name_loose": 1}
    assert summary["sec_ticker_file_capture_version"] == "cap-t" and summary["crosswalk_amendment_sha256"]
    assert summary["coverage"]["largest_unmapped"][0][0] == "NOPE-201601" and "unmapped_counts" not in summary["coverage"]
    assert summary["coverage"]["share"] > 0.97 and summary["submissions_with_delisting_records"] == 1
    assert not summary["complete"] and any("A3 submissions refresh required" in reason for reason in summary["incomplete_reasons"])
    (tmp_path / "submissions-manifest.json").write_text('{"complete": true}', encoding="utf-8")
    assert build.stage_crosswalk(tmp_path, master, tmp_path, AS_OF)["complete"]
    gaps = pd.read_csv(tmp_path / "crosswalk-gaps.csv")
    assert list(gaps["symbol"]) == ["NOPE-201601"] and gaps.iloc[0]["statuses"] == "unmatched"
    review = pd.read_csv(tmp_path / "crosswalk-a3-review.csv")
    assert list(review["symbol"]) == ["MCO"] and review.iloc[0]["sec_names"] == "MOODYS CORP /DE/"

    overrides = tmp_path / "overrides.json"
    overrides.write_text(json.dumps({"overrides": {"MCO": {"cik": 404, "reason": "Proposed candidate"}}}),
                         encoding="utf-8")
    monkeypatch.setattr(build, "OVERRIDES", overrides)
    summary = build.stage_crosswalk(tmp_path, master, tmp_path, AS_OF)
    review = pd.read_csv(tmp_path / "crosswalk-a3-review.csv")
    assert not summary["complete"]
    assert summary["crosswalk_overrides_sha256"] == build.text_sha256(overrides)
    assert review.iloc[0]["warnings"] == "override_cik_not_in_index"
    assert pd.isna(review.iloc[0]["sec_names"])


def test_overrides_are_checked_against_the_archive():
    index = _rows(70, "Old Holdings Inc", ["2015-02-02", "2019-05-01"]) + _rows(71, "New Holdings Inc", ["2019-08-01", "2026-11-02"])
    evidence = crosswalk.evidence_from_index(pd.DataFrame(index))
    securities = pd.DataFrame([_security("NEW", "New Holdings Inc", "2000-01-03", "2026-12-07")])
    good = [{"cik": 70, "valid_to": "2019-07-31", "reason": "predecessor"}, {"cik": 71, "valid_from": "2019-08-01", "reason": "successor"}]
    table = crosswalk.build_crosswalk(securities, evidence, as_of=AS_OF, overrides={"NEW": good})
    assert list(table["status"]) == ["matched", "matched"] and list(table["cik"]) == [70, 71]
    assert table.iloc[0]["valid_from"] == date(2000, 1, 3) and table.iloc[1]["valid_to"] == AS_OF
    bad = {"NEW": [{"cik": 99, "reason": "typo"}]}
    assert crosswalk.build_crosswalk(securities, evidence, as_of=AS_OF, overrides=bad).iloc[0]["warnings"] == "override_cik_not_in_index"
    checks = {"NEW": [{"cik": 70, "valid_from": "2020-01-02", "valid_to": "2020-12-31", "reason": ""},
                      {"cik": 71, "valid_from": "2020-06-01", "valid_to": "2027-01-04", "reason": "late"}]}
    rows = crosswalk.build_crosswalk(securities, evidence, as_of=AS_OF, overrides=checks)
    assert set(rows["status"]) == {"review"}
    assert rows.iloc[0]["warnings"] == "override_without_reason,no_filing_in_window,override_windows_overlap"
    assert rows.iloc[1]["warnings"] == "override_outside_quote_life,override_windows_overlap"


def test_registered_overrides_are_well_formed():
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / "config/us_sec_event_history_crosswalk_overrides.json"
    overrides = json.loads(path.read_text(encoding="utf-8"))["overrides"]
    for symbol, spec in overrides.items():
        entries = spec if isinstance(spec, list) else [spec]
        assert all(int(e["cik"]) > 0 and e["reason"].strip() for e in entries), symbol
        bounds = [(e.get("valid_from", "0000"), e.get("valid_to", "9999")) for e in entries]
        assert all(a <= b for a, b in bounds) and all(bounds[i][1] < bounds[i + 1][0] for i in range(len(bounds) - 1)), symbol


def test_foreign_issuer_override_is_verified_by_submissions_only():
    index = _rows(80, "Old Bottling Inc", ["2015-02-02", "2016-05-25"])
    evidence = crosswalk.evidence_from_index(pd.DataFrame(index))
    securities = pd.DataFrame([_security("BOT", "New Bottling plc", "2000-01-03", "2026-12-07")])
    spec = {"BOT": [{"cik": 80, "valid_to": "2016-05-27", "reason": "predecessor"},
                    {"cik": 81, "valid_from": "2016-05-28", "reason": "foreign private issuer",
                     "identity_forms": ["6-K", "20-F"]}]}
    unverified = crosswalk.build_crosswalk(securities, evidence, as_of=AS_OF, overrides=spec)
    assert unverified.iloc[1]["status"] == "review" and unverified.iloc[1]["warnings"] == "override_cik_not_in_index"
    identity = {81: [["6-K", "2016-05-31", "0000000081-16-000001"], ["20-F", "2017-04-12", "0000000081-17-000002"],
                     ["425", "2015-08-06", "0000000081-15-000001"]]}
    table = crosswalk.build_crosswalk(securities, evidence, as_of=AS_OF, overrides=spec, identity_filings=identity)
    assert list(table["status"]) == ["matched", "matched"]
    assert table.iloc[1]["notes"] == "verified_by_submissions:6-K:2016-05-31:0000000081-16-000001"
    early = {81: [["6-K", "2015-08-06", "0000000081-15-000001"],
                  ["425", "2016-05-31", "0000000081-16-000003"]]}
    assert crosswalk.build_crosswalk(securities, evidence, as_of=AS_OF, overrides=spec,
                                     identity_filings=early).iloc[1]["status"] == "review"


def test_submissions_keep_identity_filings_of_every_form():
    document = {"cik": "0000000081", "name": "New Bottling plc", "tickers": [], "formerNames": [],
                "filings": {"recent": {"accessionNumber": ["0000000081-16-000001", "0000000081-16-000002"],
                                       "filingDate": ["2016-05-31", "2016-05-31"],
                                       "acceptanceDateTime": ["2016-05-31T16:39:04.000Z", "2016-05-31T10:47:31.000Z"],
                                       "form": ["6-K", "8-A12B"], "items": ["", ""]}, "files": []}}
    parsed = history.parse_submissions(document)
    assert parsed["rows"] == []  # no 8-K, 10-K or 10-Q: nothing enters the event set
    assert parsed["identity_filings"] == [["6-K", "2016-05-31", "0000000081-16-000001"],
                                          ["8-A12B", "2016-05-31", "0000000081-16-000002"]]


def test_submissions_refetch_override_ciks_without_identity_filings(tmp_path, monkeypatch):
    from scripts import build_sec_event_history as build
    overrides = tmp_path / "overrides.json"
    overrides.write_text(json.dumps({"overrides": {"BOT": [{"cik": 81, "reason": "fpi"}]}}), encoding="utf-8")
    monkeypatch.setattr(build, "OVERRIDES", overrides)
    (tmp_path / "submissions").mkdir()
    (tmp_path / "crosswalk.csv").write_text("cik,candidates\n,99\n", encoding="utf-8")
    for cik in (99, 81):
        saved = {"cik": cik, "rows": [], "former_names": [], "tickers": [], "delisting_filings": []}
        (tmp_path / "submissions" / f"{cik}.json").write_text(json.dumps(saved), encoding="utf-8")
    document = {"cik": "0000000081", "name": "New Bottling plc", "tickers": [], "formerNames": [],
                "filings": {"recent": {"accessionNumber": ["0000000081-16-000001"], "filingDate": ["2016-05-31"],
                                       "acceptanceDateTime": ["2016-05-31T16:39:04.000Z"], "form": ["6-K"],
                                       "items": [""]}, "files": []}}
    client = _Client({history.submissions_url(81): json.dumps(document)})
    manifest = build.stage_submissions(tmp_path, client, refresh_delisting=True)
    assert manifest["ciks"] == 2 and manifest["refreshed"] == 1 and manifest["skipped"] == 1
    assert client.urls == [history.submissions_url(81)]
