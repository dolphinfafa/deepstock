"""SEC 8-K event-log tests. All inputs are synthetic fixtures; no network is used."""
from __future__ import annotations

from base64 import b64decode
import gzip
import json
import sqlite3
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zipfile import ZipFile

import httpx
import pytest

from deepstock.data import disclosure_store as store
from deepstock.data import sec_edgar
from deepstock.data.nasdaq_halts import open_halt_store
from deepstock.strategies.us.sec_events import collector, sessions, taxonomy
from deepstock.strategies.us.sec_events.events import assign_events

FIXTURES = Path(__file__).parent / "fixtures/us_events"
NY = sessions.NEW_YORK
ENABLED = {"DEEPSTOCK_SEC_USER_AGENT": "Synthetic Test Agent test@example.invalid", "DEEPSTOCK_SEC_LIVE_ENABLED": "true"}
ALPHA, BETA, ALPHA_A, DELTA = "0001000001-26-000001", "0001000002-26-000007", "0001000001-26-000002", "0001000005-26-000011"
ITEM_TEXT = {"2.02": "Results of Operations and Financial Condition", "9.01": "Financial Statements and Exhibits",
             "1.01": "Entry into a Material Definitive Agreement", "7.01": "Regulation FD Disclosure",
             "5.02": "Departure of Directors or Certain Officers; Election of Directors; Appointment of Certain "
                     "Officers: Compensatory Arrangements of Certain Officers",
             "4.02": "Non-Reliance on Previously Issued Financial Statements or a Related Audit Report or Completed "
                     "Interim Review", "8.01": "Other Events"}


def et(*args) -> datetime:
    return datetime(*args, tzinfo=NY).astimezone(timezone.utc)


def header(accession, acceptance, form="8-K", items=("2.02", "9.01"), filers=((1000001, "Synthetic Alpha Corp"),),
           period="20260310", filed=None, item_lines=None) -> str:
    template = (FIXTURES / "header_template.html").read_text(encoding="utf-8")
    block = (FIXTURES / "filer_block.txt").read_text(encoding="utf-8")
    lines = item_lines if item_lines is not None else [f"ITEM INFORMATION:\t\t{ITEM_TEXT[i]}" for i in items]
    filer_text = "".join(block.replace("__NAME__", name).replace("__CIK__", f"{cik:010d}") for cik, name in filers)
    return (template.replace("__ACCESSION__", accession).replace("__ACCEPTANCE__", acceptance)
            .replace("__FORM__", form).replace("__PERIOD__", period).replace("__FILED__", filed or acceptance[:8])
            .replace("__ITEMS__", "\n".join(lines)).replace("__FILERS__", filer_text))


class Capture:
    def __init__(self):
        self.calls = []

    def __call__(self, provider, endpoint, value, market, restricted=False):
        assert market == "US" and restricted is False
        self.calls.append((provider, endpoint, value))
        return f"{len(self.calls):064x}"


class Clock:
    def __init__(self, value: datetime):
        self.value = value

    def __call__(self) -> datetime:
        return self.value

    def advance(self, **kwargs):
        self.value += timedelta(**kwargs)


def make_client(routes: dict, clock: Clock, env=ENABLED, capture=None, seen=None):
    seen = seen if seen is not None else []

    def handler(request: httpx.Request):
        seen.append(str(request.url))
        result = {str(httpx.URL(key)): value for key, value in routes.items()}.get(str(request.url))
        if result is None:
            return httpx.Response(404, text="not found")
        if callable(result):
            return result(request)
        status, body = result
        return httpx.Response(status, text=body)

    http = httpx.Client(transport=httpx.MockTransport(handler))
    limiter = sec_edgar.TokenBucket(5.0, clock=lambda: 0.0, sleep=lambda s: None)
    limiter.acquire = lambda: 0.0
    return sec_edgar.SecClient(env=env, http=http, capture=capture or Capture(), limiter=limiter, now=clock), seen


def feed_routes():
    return {sec_edgar.CURRENT_FEED_URL: (200, (FIXTURES / "current_feed_8k.atom.xml").read_text(encoding="utf-8")),
            sec_edgar.header_url(1000001, ALPHA): (200, header(ALPHA, "20260310163005")),
            sec_edgar.header_url(1000002, BETA): (200, header(BETA, "20260310162000", items=("1.01", "7.01"),
                                                                filers=((1000002, "Synthetic Beta Holdings"),
                                                                        (1000003, "Synthetic Beta Finance LLC")))),
            sec_edgar.header_url(1000001, ALPHA_A): (200, header(ALPHA_A, "20260310164000", form="8-K/A",
                                                                   items=("2.02", "9.01")))}


def index_listing(*names):
    return (200, json.dumps({"directory": {"item": [{"name": name} for name in names]}}))


def company_index_body():
    original = (FIXTURES / "form.20260310.idx").read_text(encoding="utf-8")
    rows = sec_edgar.parse_daily_form_index(original)["rows"]
    lines = ["Company Name                                                  Form Type   CIK",
             "      Date Filed  File Name", "-" * 145]
    for row in rows:
        lines.append(f"{row['company']:<62}{row['form']:<17}{row['cik']:<12}"
                     f"{row['date_filed'].replace('-', '')}    edgar/data/{row['cik']}/{row['accession']}.txt")
    return "\n".join(lines)


def test_index_directory_selects_published_company_index_and_parses_same_rows():
    day = date(2026, 3, 10)
    clock = Clock(et(2026, 3, 11, 7, 0))
    directory = sec_edgar.daily_index_directory_url(day)
    company = sec_edgar.daily_index_url(day, "company")
    client, seen = make_client({directory: index_listing("company.20260310.idx"),
                                company: (200, company_index_body())}, clock)
    response = client.daily_form_index(day)
    expected = sec_edgar.parse_daily_form_index((FIXTURES / "form.20260310.idx").read_text())
    assert sec_edgar.parse_daily_form_index(response.body) == expected
    assert seen == [directory, company]


@pytest.mark.parametrize("content_encoding", [None, "gzip"])
def test_index_directory_reads_listed_gzip_with_or_without_http_encoding(content_encoding):
    day = date(2026, 3, 10)
    clock = Clock(et(2026, 3, 11, 7, 0))
    directory = sec_edgar.daily_index_directory_url(day)
    url = sec_edgar.daily_index_url(day, compressed=True)
    text = (FIXTURES / "form.20260310.idx").read_text(encoding="utf-8")
    payload = gzip.compress(text.encode(), mtime=0)
    capture = Capture()
    headers = {"Content-Encoding": content_encoding} if content_encoding else {}
    client, seen = make_client({directory: index_listing("form.20260310.idx.gz"),
                                url: lambda _: httpx.Response(200, content=payload, headers=headers)},
                               clock, capture=capture)
    assert client.daily_form_index(day).body == text
    assert seen == [directory, url]
    evidence = capture.calls[-1][2]
    if content_encoding:
        assert evidence["body"] == text
    else:
        assert b64decode(evidence["gzip_b64"]) == payload


def test_invalid_gzip_is_captured_and_refused():
    day = date(2026, 3, 10)
    capture = Capture()
    url = sec_edgar.daily_index_url(day, compressed=True)
    client, _ = make_client({url: lambda _: httpx.Response(200, content=b"\x1f\x8b")},
                            Clock(et(2026, 3, 11, 7, 0)), capture=capture)
    with pytest.raises(sec_edgar.SecRequestFailed, match="Invalid compressed daily index"):
        client.get("daily-form-index", url)
    assert b64decode(capture.calls[-1][2]["gzip_b64"]) == b"\x1f\x8b"


def test_quarterly_master_zip_validates_member_and_keeps_raw_bytes():
    from io import BytesIO

    url = "https://www.sec.gov/Archives/edgar/full-index/2016/QTR1/master.zip"
    for filename in ("master.idx", "other.idx"):
        archive = BytesIO()
        with ZipFile(archive, "w") as writer:
            writer.writestr(filename, "master text\n")
        payload = archive.getvalue()
        capture = Capture()
        client, _ = make_client({url: lambda _: httpx.Response(200, content=payload)},
                                Clock(et(2026, 3, 11, 7, 0)), capture=capture)
        if filename == "master.idx":
            assert client.get(sec_edgar.QUARTER_MASTER_ENDPOINT, url).body == "master text\n"
        else:
            with pytest.raises(sec_edgar.SecRequestFailed, match="Invalid quarterly master archive"):
                client.get(sec_edgar.QUARTER_MASTER_ENDPOINT, url)
        assert b64decode(capture.calls[-1][2]["zip_b64"]) == payload


def test_index_directory_never_tries_unlisted_or_denied_files():
    day = date(2026, 3, 10)
    clock = Clock(et(2026, 3, 11, 7, 0))
    directory = sec_edgar.daily_index_directory_url(day)
    form = sec_edgar.daily_index_url(day)
    client, seen = make_client({directory: index_listing("form.20260310.idx", "company.20260310.idx"),
                                form: (403, "AccessDenied")}, clock)
    assert client.daily_form_index(day).http_status == 403
    assert seen == [directory, form]
    client, seen = make_client({directory: index_listing("company.20260309.idx")}, clock)
    with pytest.raises(sec_edgar.SecIndexUnavailable):
        client.daily_form_index(day)
    assert seen == [directory]


# --- calendars and timing -------------------------------------------------

def test_federal_holidays_apply_observed_date_rules():
    assert date(2021, 12, 31) in sessions.federal_holidays(2021)  # New Year 2022 fell on Saturday
    assert date(2022, 1, 1) not in sessions.federal_holidays(2022)
    assert date(2026, 7, 3) in sessions.federal_holidays(2026)    # July 4 2026 is Saturday
    assert date(2027, 6, 18) in sessions.federal_holidays(2027)   # Juneteenth 2027 is Saturday
    assert date(2022, 12, 26) in sessions.federal_holidays(2022)  # Christmas 2022 is Sunday
    assert date(2020, 6, 19) not in sessions.federal_holidays(2020)
    assert date(2026, 10, 12) in sessions.federal_holidays(2026)  # Columbus Day
    assert date(2026, 11, 26) in sessions.federal_holidays(2026)  # Thanksgiving
    assert not sessions.is_edgar_business_day(date(2026, 1, 19))   # MLK Day
    assert sessions.is_edgar_business_day(date(2026, 4, 3))        # Good Friday: EDGAR open
    assert sessions.is_edgar_business_day(date(2026, 11, 27))      # Day after Thanksgiving
    assert sessions.edgar_business_days_between(date(2026, 10, 9), date(2026, 10, 14)) == 2


@pytest.mark.parametrize("day, following", [
    ("2014-12-26", "2014-12-29"), ("2018-12-05", "2018-12-06"),
    ("2018-12-24", "2018-12-26"), ("2019-12-24", "2019-12-26"),
    ("2020-12-24", "2020-12-28"), ("2024-12-24", "2024-12-26"),
    ("2025-01-09", "2025-01-10"), ("2025-12-24", "2025-12-29"),
    ("2025-12-26", "2025-12-29"), ("2026-12-24", "2026-12-28"),
])
def test_edgar_special_closures_are_separate_from_regular_holidays(day, following):
    day = date.fromisoformat(day)
    assert sessions.is_regular_federal_workday(day)
    assert not sessions.is_edgar_business_day(day)
    assert sessions.next_edgar_business_day(day) == date.fromisoformat(following)


def test_partial_filing_day_is_not_a_full_edgar_closure():
    assert sessions.is_edgar_business_day(date(2015, 12, 24))  # Partial filing day


def test_2026_christmas_rolls_after_hours_filings_past_an_xnys_session():
    eve, monday = date(2026, 12, 24), date(2026, 12, 28)
    assert sessions.is_xnys_session(eve)
    assert sessions.session_close(eve) == et(2026, 12, 24, 13)
    assert sessions.edgar_business_days_between(date(2026, 12, 23), monday) == 1
    cutoff = et(2026, 12, 23, 17, 30)
    assert sessions.sec_public_at(cutoff, "8-K") == cutoff
    assert sessions.assign_session(cutoff) == (eve, date(2026, 12, 23), "overnight")
    public = sessions.sec_public_at(cutoff + timedelta(seconds=1), "8-K")
    assert public == et(2026, 12, 28, 6)
    assert sessions.sec_public_at(et(2026, 12, 24, 8), "8-K/A") == public
    assert sessions.assign_session(public) == (monday, eve, "overnight")


def test_after_hours_8k_rule_including_friday_and_federal_holiday_monday():
    assert sessions.sec_public_at(et(2026, 3, 10, 17, 30, 0), "8-K") == et(2026, 3, 10, 17, 30, 0)
    assert sessions.sec_public_at(et(2026, 3, 10, 17, 30, 1), "8-K") == et(2026, 3, 11, 6, 0)
    assert sessions.sec_public_at(et(2026, 3, 13, 18, 0), "8-K") == et(2026, 3, 16, 6, 0)      # Friday -> Monday
    assert sessions.sec_public_at(et(2026, 1, 16, 19, 0), "8-K/A") == et(2026, 1, 20, 6, 0)    # MLK Monday skipped
    assert sessions.sec_public_at(et(2026, 10, 9, 18, 0), "8-K") == et(2026, 10, 13, 6, 0)     # Columbus Day skipped
    assert sessions.sec_public_at(et(2026, 3, 10, 19, 0), "10-Q") == et(2026, 3, 10, 19, 0)


def test_acceptance_parsing_and_cutoffs_across_dst_transitions():
    assert sessions.parse_acceptance("20260306170000") == datetime(2026, 3, 6, 22, 0, tzinfo=timezone.utc)  # EST
    assert sessions.parse_acceptance("20260309083000") == datetime(2026, 3, 9, 12, 30, tzinfo=timezone.utc)  # EDT
    with pytest.raises(ValueError):
        sessions.parse_acceptance("2026030908300")
    assert sessions.decision_cutoff(date(2026, 3, 6)) == datetime(2026, 3, 6, 14, 0, tzinfo=timezone.utc)
    assert sessions.decision_cutoff(date(2026, 3, 9)) == datetime(2026, 3, 9, 13, 0, tzinfo=timezone.utc)
    assert sessions.decision_cutoff(date(2026, 10, 30)) == datetime(2026, 10, 30, 13, 0, tzinfo=timezone.utc)
    assert sessions.decision_cutoff(date(2026, 11, 2)) == datetime(2026, 11, 2, 14, 0, tzinfo=timezone.utc)
    assert sessions.assign_session(et(2026, 3, 9, 8, 59, 59))[0] == date(2026, 3, 9)
    assert sessions.assign_session(et(2026, 3, 9, 9, 0, 0))[0] == date(2026, 3, 10)
    assert sessions.assign_session(et(2026, 11, 2, 8, 30)) == (date(2026, 11, 2), date(2026, 10, 30), "overnight")
    # Weekend across the November change: Saturday evening rolls to Monday.
    assert sessions.assign_session(et(2026, 10, 31, 20, 0)) == (date(2026, 11, 2), date(2026, 10, 30), "overnight")


def test_session_assignment_holidays_early_close_and_buckets():
    # Good Friday: NYSE closed, EDGAR open; roll to Monday with Thursday as P.
    assert sessions.assign_session(et(2026, 4, 3, 10, 0)) == (date(2026, 4, 6), date(2026, 4, 2), "overnight")
    # Day after Thanksgiving closes 13:00 ET.
    assert sessions.assign_session(et(2026, 11, 27, 13, 30)) == (date(2026, 11, 30), date(2026, 11, 27), "overnight")
    assert sessions.assign_session(et(2026, 11, 27, 12, 0)) == (date(2026, 11, 30), date(2026, 11, 27), "intraday")
    assert sessions.assign_session(et(2026, 3, 10, 11, 0)) == (date(2026, 3, 11), date(2026, 3, 10), "intraday")
    assert sessions.assign_session(et(2026, 3, 10, 16, 0)) == (date(2026, 3, 11), date(2026, 3, 10), "overnight")
    # Columbus Day: NYSE open; the next-day 06:00 public time maps to Tuesday with Monday as P.
    public = sessions.sec_public_at(et(2026, 10, 9, 18, 0), "8-K")
    assert sessions.assign_session(public) == (date(2026, 10, 13), date(2026, 10, 12), "overnight")
    with pytest.raises(ValueError):
        sessions.assign_session(datetime(2026, 3, 10, 12, 0))


# --- taxonomy and parsers -------------------------------------------------

def test_item_taxonomy_and_event_priority():
    assert taxonomy.item_number(ITEM_TEXT["5.02"]) == "5.02"
    assert taxonomy.item_number("Item 2.02 Results") == "2.02"
    assert taxonomy.item_number("Something entirely new") is None
    assert taxonomy.classify_items(["7.01", "9.01"]) is None
    assert taxonomy.classify_items(["1.01", "2.02", "4.02", "9.01"]) == "non_reliance"
    assert taxonomy.classify_items(["2.02", "5.02"]) == "officer_director_change"
    assert taxonomy.classify_items(["1.01", "2.06"]) == "material_impairment"


def test_safe_xml_rejects_doctype_and_entities():
    for text in ('<!DOCTYPE feed [<!ENTITY x "y">]><feed/>', '<?xml version="1.0"?><!ENTITY a "b"><feed/>'):
        with pytest.raises(sec_edgar.UnsafeXml):
            sec_edgar.parse_current_feed(text)


def test_atom_feed_parsing_handles_multi_filer_amendment_and_malformed_entries():
    parsed = sec_edgar.parse_current_feed((FIXTURES / "current_feed_8k.atom.xml").read_text(encoding="utf-8"))
    assert parsed["unparsed"] == 1
    assert [(e["accession"], e["cik"], e["form"]) for e in parsed["entries"]] == [
        (ALPHA, 1000001, "8-K"), (BETA, 1000002, "8-K"), (BETA, 1000003, "8-K"), (ALPHA_A, 1000001, "8-K/A")]


def test_header_parsing_complete_multi_filer_amendment_and_unparsed():
    parsed = sec_edgar.parse_filing_header(header(BETA, "20260310162000", items=("1.01", "7.01"),
                                                  filers=((1000002, "B"), (1000003, "C"))), BETA)
    assert parsed["status"] == "complete" and parsed["items"] == ["1.01", "7.01"]
    assert [p["cik"] for p in parsed["parties"]] == [1000002, 1000003]
    assert parsed["acceptance_raw"] == "20260310162000" and parsed["filed_date"] == "2026-03-10"
    amended = sec_edgar.parse_filing_header(header(ALPHA_A, "20260310164000", form="8-K/A"), ALPHA_A)
    assert amended["is_amendment"] and amended["period_of_report"] == "2026-03-10"
    unknown = sec_edgar.parse_filing_header(header(ALPHA, "20260310163005", item_lines=["ITEM INFORMATION:\tNovel item"]))
    assert unknown["status"] == "unparsed" and "unrecognised ITEM INFORMATION" in unknown["reasons"]
    assert sec_edgar.parse_filing_header("<html>nothing</html>")["status"] == "unparsed"
    mismatch = sec_edgar.parse_filing_header(header(ALPHA, "20260310163005"), BETA)
    assert "accession mismatch" in mismatch["reasons"]


@pytest.mark.parametrize(("item", "caption"), [
    ("2.05", "Cost Associated with Exit or Disposal Activities"),
    ("3.03", "Material Modifications to Rights of Security Holders"),
    ("5.08", "Shareholder Nominations Pursuant to Exchange Act Rule 14a-11"),
])
def test_header_parsing_accepts_archived_item_captions(item, caption):
    body = header(ALPHA, "20200302160500", item_lines=[
        f"ITEM INFORMATION:\t{caption}",
        "ITEM INFORMATION:\tFinancial Statements and Exhibits",
    ])
    parsed = sec_edgar.parse_filing_header(body, ALPHA)
    assert parsed["status"] == "complete"
    assert parsed["items"] == [item, "9.01"]
    assert sec_edgar.item_number(sec_edgar.ITEM_TITLES[item]) == item


@pytest.mark.parametrize("wrapped_header", [False, True])
def test_daily_index_parsing(wrapped_header):
    body = (FIXTURES / "form.20260310.idx").read_text(encoding="utf-8")
    if wrapped_header:
        body = body.replace("Date Filed", "\n      Date Filed", 1)
    parsed = sec_edgar.parse_daily_form_index(body)
    assert parsed["header_found"] and parsed["separator_found"]
    assert parsed["unparsed"] == 0 and len(parsed["rows"]) == 7
    forms = {(row["form"], row["accession"], row["cik"]) for row in parsed["rows"]}
    assert ("8-K/A", ALPHA_A, 1000001) in forms and ("SC 13G/A", "0001000006-26-000001", 1000006) in forms
    assert sum(row["accession"] == BETA for row in parsed["rows"]) == 2
    assert sec_edgar.daily_index_url(date(2026, 3, 10)).endswith("/daily-index/2026/QTR1/form.20260310.idx")
    assert sec_edgar.parse_daily_form_index("no separator here")["separator_found"] is False


# --- client gates, pacing, capture ----------------------------------------

@pytest.mark.parametrize("env", [{}, {"DEEPSTOCK_SEC_LIVE_ENABLED": "true"},
                                 {"DEEPSTOCK_SEC_USER_AGENT": "agent", "DEEPSTOCK_SEC_LIVE_ENABLED": "false"},
                                 {**ENABLED, "DEEPSTOCK_SEC_OFFLINE": "true"}])
def test_live_gate_blocks_requests(env):
    clock = Clock(et(2026, 3, 10, 16, 31))
    client, seen = make_client(feed_routes(), clock, env=env)
    with pytest.raises(sec_edgar.SecGateClosed):
        client.current_feed()
    assert seen == [] and client.requests == 0


def test_collector_script_without_gate_records_blocked_run_and_makes_no_request(tmp_path, capsys):
    from scripts import collect_sec_disclosures as script
    clock = Clock(et(2026, 3, 10, 16, 31))
    client, seen = make_client(feed_routes(), clock, env={})
    assert script.main(["--once", "--root", str(tmp_path)], client=client, now=clock) == 2
    output = json.loads(capsys.readouterr().out)
    assert output["status"] == "blocked_not_enabled" and seen == []
    connection = store.open_disclosure_store(tmp_path)
    assert [tuple(row) for row in connection.execute("SELECT status, requests FROM collector_run")] == [("blocked_not_enabled", 0)]


class FakeMonotonic:
    """Fake clock that fails fast instead of letting a pacing loop hang."""

    def __init__(self, limit=1000):
        self.now, self.calls, self.limit = 0.0, 0, limit

    def clock(self):
        self.calls += 1
        if self.calls > self.limit:
            raise AssertionError("Pacing loop did not terminate")
        return self.now

    def sleep(self, seconds):
        assert seconds > 0
        self.now += seconds


def test_token_bucket_never_exceeds_five_requests_per_second():
    fake = FakeMonotonic()
    limiter = sec_edgar.TokenBucket(5.0, clock=fake.clock, sleep=fake.sleep)
    stamps = []
    for _ in range(50):
        slot = limiter.acquire()
        stamps.append(slot)
        assert fake.now >= slot - 1e-9
    for start in stamps:
        assert sum(start <= value < start + 1.0 - 1e-6 for value in stamps) <= 5
    assert all(b - a >= 0.2 - 1e-12 for a, b in zip(stamps, stamps[1:]))
    assert fake.calls == 50  # one clock read per acquire: no spinning
    with pytest.raises(ValueError):
        sec_edgar.TokenBucket(6.0)


def test_token_bucket_regression_floating_residue_at_point_eight_seconds():
    # The earlier token implementation looped forever once the fake clock
    # reached 0.8 s and the computed wait was too small to advance it.
    fake = FakeMonotonic(limit=20)
    fake.now = 0.8
    limiter = sec_edgar.TokenBucket(5.0, clock=fake.clock, sleep=fake.sleep)
    limiter.next_slot = 0.8 + 1e-17
    assert limiter.acquire() == 0.8 + 1e-17
    assert limiter.acquire() == pytest.approx(1.0)
    fake.now = 5.0  # idle time grants no burst beyond one request per slot
    assert [limiter.acquire() for _ in range(3)] == pytest.approx([5.0, 5.2, 5.4])


def test_redirect_to_non_sec_host_is_refused_and_captured():
    clock = Clock(et(2026, 3, 10, 16, 31))
    capture = Capture()
    routes = {sec_edgar.CURRENT_FEED_URL: lambda r: httpx.Response(302, headers={"location": "https://example.com/x"})}
    client, seen = make_client(routes, clock, capture=capture)
    with pytest.raises(sec_edgar.SecRequestFailed, match="non-SEC"):
        client.current_feed()
    assert len(seen) == 1 and capture.calls[0][2]["http_status"] == 302
    with pytest.raises(sec_edgar.SecRequestFailed):
        sec_edgar._require_sec_url("http://www.sec.gov/insecure")


def test_capture_happens_before_parse_and_errors_are_captured(tmp_path, monkeypatch):
    clock = Clock(et(2026, 3, 10, 16, 31))
    capture = Capture()
    client, _ = make_client(feed_routes(), clock, capture=capture)
    original = collector.parse_current_feed

    def checked(text):
        assert capture.calls and capture.calls[-1][1] == "current-8k-atom"
        assert capture.calls[-1][2]["body"] == text
        assert capture.calls[-1][2]["observed_at"] == clock().isoformat()
        return original(text)

    monkeypatch.setattr(collector, "parse_current_feed", checked)
    connection = store.open_disclosure_store(tmp_path)
    collector.run_cycle(client, connection, now=clock)

    def boom(request):
        raise httpx.ConnectTimeout("synthetic timeout")

    failing, _ = make_client({sec_edgar.CURRENT_FEED_URL: boom}, clock, capture=capture)
    summary = collector.run_cycle(failing, connection, now=clock)
    assert summary["feed"]["status"] == "timeout"
    assert capture.calls[-1][2]["http_status"] is None and "ConnectTimeout" in capture.calls[-1][2]["error"]
    assert connection.execute("SELECT status FROM sec_feed_poll ORDER BY poll_id DESC LIMIT 1").fetchone()[0] == "timeout"


def test_doctype_feed_is_captured_then_marked_parse_error(tmp_path):
    clock = Clock(et(2026, 3, 10, 16, 31))
    capture = Capture()
    client, _ = make_client({sec_edgar.CURRENT_FEED_URL: (200, '<!DOCTYPE x [<!ENTITY e "boom">]><feed/>')}, clock,
                            capture=capture)
    connection = store.open_disclosure_store(tmp_path)
    summary = collector.run_cycle(client, connection, now=clock)
    assert summary["feed"]["status"] == "parse_error" and len(capture.calls) == 1
    assert connection.execute("SELECT COUNT(*) FROM sec_filing").fetchone()[0] == 0


# --- end-to-end store behaviour -------------------------------------------

def run_feed_and_reconcile(tmp_path):
    clock = Clock(et(2026, 3, 10, 16, 31))
    routes = feed_routes()
    client, seen = make_client(routes, clock)
    connection = store.open_disclosure_store(tmp_path)
    first = collector.run_cycle(client, connection, now=clock)
    clock.advance(minutes=1)
    second = collector.run_cycle(client, connection, now=clock)
    clock.value = et(2026, 3, 11, 7, 0)
    routes[sec_edgar.daily_index_directory_url(date(2026, 3, 10))] = index_listing("form.20260310.idx")
    routes[sec_edgar.daily_index_url(date(2026, 3, 10))] = (200, (FIXTURES / "form.20260310.idx").read_text(encoding="utf-8"))
    routes[sec_edgar.header_url(1000005, DELTA)] = (200, header(DELTA, "20260310170000", items=("5.02",),
                                                              filers=((1000005, "Synthetic Delta"),)))
    recon = collector.reconcile_daily_index(client, connection, date(2026, 3, 10), now=clock)
    return connection, first, second, recon, seen


def test_feed_headers_multi_filer_amendment_and_recovered_late(tmp_path):
    connection, first, second, recon, _ = run_feed_and_reconcile(tmp_path)
    assert first["feed"] == {"status": "parse_error", "entries": 4, "new_accessions": 3}  # one malformed entry
    assert first["headers"]["complete"] == 3 and second["feed"]["new_accessions"] == 0
    events = {(row["accession"], row["cik"]): dict(row) for row in connection.execute("SELECT * FROM sec_event")}
    assert set(events) == {(ALPHA, 1000001), (BETA, 1000002), (BETA, 1000003), (DELTA, 1000005)}
    alpha = events[(ALPHA, 1000001)]
    assert (alpha["event_type"], alpha["items"], alpha["bucket"], alpha["session_date"]) == (
        "results_of_operations", "2.02", "overnight", "2026-03-11")
    assert alpha["first_observed_at_utc"] == store.utc_text(et(2026, 3, 10, 16, 31))
    assert events[(BETA, 1000003)]["event_type"] == "material_agreement"
    link = connection.execute("SELECT original_accession, rule FROM sec_amendment_link WHERE accession = ?", (ALPHA_A,)).fetchone()
    assert tuple(link) == (ALPHA, "cik_item_period")
    delta = events[(DELTA, 1000005)]
    assert delta["bucket"] == "recovered_late" and delta["first_channel"] == "daily_index"
    assert delta["session_date"] == "2026-03-11"
    assert recon["status"] == "ok" and recon["eight_k_accessions"] == 4
    assert recon["new_accessions"] == 1 and recon["missing_from_feed"] == 1


def test_first_observed_is_immutable_across_channels(tmp_path):
    connection, *_ = run_feed_and_reconcile(tmp_path)
    rows = {row["channel"]: dict(row) for row in connection.execute(
        "SELECT * FROM sec_observation WHERE accession = ?", (ALPHA,))}
    assert rows["feed"]["first_observed_at_utc"] == store.utc_text(et(2026, 3, 10, 16, 31))
    assert rows["feed"]["last_observed_at_utc"] == store.utc_text(et(2026, 3, 10, 16, 32))
    assert rows["daily_index"]["first_observed_at_utc"] == store.utc_text(et(2026, 3, 11, 7, 0))
    assert store.first_observation(connection, ALPHA) == (et(2026, 3, 10, 16, 31), "feed")
    store.observe(connection, "feed", ALPHA, et(2026, 3, 9, 0, 0), "f" * 64)
    assert store.first_observation(connection, ALPHA)[0] == et(2026, 3, 10, 16, 31)
    with pytest.raises(sqlite3.DatabaseError, match="immutable"):
        connection.execute("UPDATE sec_event SET bucket = 'intraday'")
    with pytest.raises(sqlite3.DatabaseError, match="immutable"):
        connection.execute("DELETE FROM sec_event")


def seed_complete(connection, accession, cik, acceptance_raw, observed, form="8-K", items=("2.02",), period=None):
    store.ensure_filing(connection, accession, form, observed)
    store.record_party(connection, accession, cik, "Synthetic", "filer", "feed")
    store.observe(connection, "feed", accession, observed, "a" * 64)
    from deepstock.strategies.us.sec_events.events import apply_header
    response = sec_edgar.SecResponse("https://www.sec.gov/x", 200, observed, "", "b" * 64)
    parsed = sec_edgar.parse_filing_header(header(accession, acceptance_raw, form=form, items=items,
                                                  filers=((cik, "Synthetic"),), period=period or acceptance_raw[:8]))
    assert apply_header(connection, accession, parsed, response, observed) == "complete"
    return {(row["cik"]): dict(row) for row in connection.execute("SELECT * FROM sec_event WHERE accession = ?", (accession,))}


def test_late_observed_intraday_and_cluster_first(tmp_path):
    connection = store.open_disclosure_store(tmp_path)
    late = seed_complete(connection, "0002000001-26-000001", 2000001, "20260310080000", et(2026, 3, 10, 9, 30))
    assert late[2000001]["bucket"] == "late_observed" and late[2000001]["public_session_date"] == "2026-03-10"
    assert late[2000001]["session_date"] == "2026-03-11"
    intraday = seed_complete(connection, "0002000002-26-000001", 2000002, "20260310110000", et(2026, 3, 10, 11, 0, 30))
    assert intraday[2000002]["bucket"] == "intraday" and intraday[2000002]["timing"] == "intraday"
    first = seed_complete(connection, "0002000003-26-000001", 2000003, "20260310180000", et(2026, 3, 10, 18, 0, 20))
    assert first[2000003]["cluster_first"] == 1
    assert first[2000003]["sec_public_at_utc"] == store.utc_text(et(2026, 3, 11, 6, 0))
    near = seed_complete(connection, "0002000003-26-000002", 2000003, "20260313100000", et(2026, 3, 13, 10, 0, 20))
    assert near[2000003]["cluster_first"] == 0
    other_type = seed_complete(connection, "0002000003-26-000003", 2000003, "20260313110000", et(2026, 3, 13, 11, 0, 20),
                               items=("5.02",))
    assert other_type[2000003]["cluster_first"] == 1
    far = seed_complete(connection, "0002000003-26-000004", 2000003, "20260318100000", et(2026, 3, 18, 10, 0, 20))
    assert far[2000003]["cluster_first"] == 1
    assert assign_events(connection, "0002000003-26-000004", et(2026, 3, 18, 11)) == 0  # idempotent


def test_unlinked_amendment_is_amendment_only_and_non_trigger_filings_have_no_event(tmp_path):
    connection = store.open_disclosure_store(tmp_path)
    orphan = seed_complete(connection, "0003000001-26-000002", 3000001, "20260310120000", et(2026, 3, 10, 12, 1),
                           form="8-K/A", items=("2.02",), period="20260101")
    assert orphan[3000001]["bucket"] == "amendment_only" and orphan[3000001]["cluster_first"] == 0
    assert connection.execute("SELECT rule FROM sec_amendment_link").fetchone()[0] == "original_not_found"
    assert seed_complete(connection, "0003000002-26-000001", 3000002, "20260310120000", et(2026, 3, 10, 12, 1),
                         items=("7.01", "9.01")) == {}


def test_header_retry_backoff_and_due_selection(tmp_path):
    assert [store.retry_delay(n) for n in (1, 2, 3, 6, 7, 20)] == [
        timedelta(minutes=10), timedelta(minutes=20), timedelta(minutes=40), timedelta(minutes=320),
        timedelta(hours=6), timedelta(hours=6)]
    clock = Clock(et(2026, 3, 10, 16, 31))
    routes = feed_routes()
    routes[sec_edgar.header_url(1000001, ALPHA)] = (404, "not yet")
    client, seen = make_client(routes, clock)
    connection = store.open_disclosure_store(tmp_path)
    summary = collector.run_cycle(client, connection, now=clock)
    assert summary["headers"]["retry_scheduled"] == 1
    retry = connection.execute("SELECT attempts, next_attempt_at_utc FROM header_retry WHERE accession = ?", (ALPHA,)).fetchone()
    assert tuple(retry) == (1, store.utc_text(clock() + timedelta(minutes=10)))
    clock.advance(minutes=5)
    collector.run_cycle(client, connection, now=clock)
    assert sum(ALPHA in url for url in seen) == 1  # not due yet
    clock.advance(minutes=6)
    collector.run_cycle(client, connection, now=clock)
    assert connection.execute("SELECT attempts FROM header_retry WHERE accession = ?", (ALPHA,)).fetchone()[0] == 2
    routes[sec_edgar.header_url(1000001, ALPHA)] = (200, header(ALPHA, "20260310163005"))
    clock.advance(minutes=21)
    collector.run_cycle(client, connection, now=clock)
    assert connection.execute("SELECT status FROM sec_filing WHERE accession = ?", (ALPHA,)).fetchone()[0] == "complete"
    assert connection.execute("SELECT COUNT(*) FROM header_retry WHERE accession = ?", (ALPHA,)).fetchone()[0] == 0


def test_loop_respects_window_and_until(tmp_path):
    clock = Clock(et(2026, 3, 10, 21, 58))
    client, _ = make_client(feed_routes(), clock)
    connection = store.open_disclosure_store(tmp_path)
    result = collector.run_loop(client, connection, until_et=datetime.strptime("22:05", "%H:%M").time(), now=clock,
                                sleep=lambda s: clock.advance(seconds=s))
    assert result["status"] in ("ok", "partial") and result["cycles"] == 8 and result["completed_window"]
    outside = Clock(et(2026, 3, 14, 10, 0))  # Saturday
    client, seen = make_client(feed_routes(), outside)
    assert collector.run_loop(client, connection, until_et=datetime.strptime("22:05", "%H:%M").time(), now=outside,
                              sleep=lambda s: None)["status"] == "outside_window"
    assert seen == []


# --- milestone report -----------------------------------------------------

def _fill_polls(connection, table, day, start, end, skip=()):
    minute = datetime.combine(day, start, NY)
    stop = datetime.combine(day, end, NY)
    rows = []
    while minute <= stop:
        if minute.time() not in skip:
            rows.append((store.utc_text(minute + timedelta(seconds=5)),))
        minute += timedelta(minutes=1)
    if table == "sec_feed_poll":
        connection.executemany("INSERT INTO sec_feed_poll (observed_at_utc, status) VALUES (?, 'ok')", rows)
    else:
        connection.executemany("INSERT INTO halt_poll (observed_at_utc, status) VALUES (?, 'ok')", rows)
    connection.commit()


def test_edgar_closure_still_requires_full_nasdaq_window_and_finished_day(tmp_path):
    from scripts import report_us_event_logs as report

    eve, christmas = date(2026, 12, 24), date(2026, 12, 25)
    store.open_disclosure_store(tmp_path).close()
    with open_halt_store(tmp_path) as halt:
        _fill_polls(halt, "halt_poll", eve, time(3, 58), time(13, 0))
        early = report.build_report(tmp_path, eve, eve, today=christmas)["sessions"][0]
        assert early["status"] == "incomplete"
        assert early["incomplete_reasons"] == ["nasdaq_coverage_below_threshold"]
        assert early["halts"]["window_minutes"] == 960
        assert early["sec"]["feed_coverage"] is None
        assert early["sec"]["daily_index_reconciliation"] == "not_required"
        _fill_polls(halt, "halt_poll", eve, time(13, 1), time(20, 2))
        assert report.build_report(tmp_path, eve, eve, today=eve)["sessions"][0]["status"] == "in_progress"
        final = report.build_report(tmp_path, eve, eve, today=christmas)
        assert final["consecutive_complete_sessions"] == 1
        assert final["sessions"][0]["halts"]["verified_minutes"] == 960


def test_report_counts_consecutive_complete_sessions(tmp_path):
    from datetime import time as clock_time
    from scripts import report_us_event_logs as report
    sec = store.open_disclosure_store(tmp_path)
    halt = open_halt_store(tmp_path)
    days = sessions.sessions_between(date(2026, 9, 28), date(2026, 10, 20))
    for day in days:
        _fill_polls(halt, "halt_poll", day, clock_time(3, 58), clock_time(20, 2))
        if sessions.is_edgar_business_day(day):
            _fill_polls(sec, "sec_feed_poll", day, clock_time(5, 58), clock_time(22, 2))
            if day != date(2026, 10, 1):
                sec.execute("INSERT INTO sec_daily_index_run (index_date, run_id, status) VALUES (?, ?, 'ok')",
                            (day.isoformat(), day.isoformat()))
    sec.commit()
    result = report.build_report(tmp_path, date(2026, 9, 28), date(2026, 10, 20), today=date(2026, 10, 20))
    by_day = {row["session"]: row for row in result["sessions"]}
    assert by_day["2026-10-01"]["status"] == "incomplete"
    assert by_day["2026-10-01"]["incomplete_reasons"] == ["daily_index_reconciliation_not_done"]
    assert by_day["2026-10-12"]["status"] == "complete"  # Columbus Day: no EDGAR dissemination required
    assert by_day["2026-10-12"]["sec"]["daily_index_reconciliation"] == "not_required"
    assert by_day["2026-10-20"]["status"] == "in_progress"
    assert result["consecutive_complete_sessions"] == 12  # 10-02 .. 10-19
    assert result["target_met"] and by_day["2026-10-05"]["halts"]["absence_claim"] == "verified_absence"


# --- review fixes: details timestamp, atomicity, structure ----------------

def test_details_after_cutoff_assign_next_session_and_keep_discovery(tmp_path):
    from deepstock.strategies.us.sec_events.events import apply_header
    connection = store.open_disclosure_store(tmp_path)
    accession, cik = "0004000001-26-000001", 4000001
    discovered = et(2026, 3, 10, 8, 59)
    store.ensure_filing(connection, accession, "8-K", discovered)
    store.record_party(connection, accession, cik, "Synthetic", "filer", "feed")
    store.observe(connection, "feed", accession, discovered, "a" * 64)
    connection.commit()
    parsed = sec_edgar.parse_filing_header(header(accession, "20260310085830", filers=((cik, "Synthetic"),)))
    details = et(2026, 3, 10, 9, 1)
    response = sec_edgar.SecResponse("https://www.sec.gov/x", 200, details, "", "b" * 64)
    assert apply_header(connection, accession, parsed, response, details) == "complete"
    event = dict(connection.execute("SELECT * FROM sec_event WHERE accession = ?", (accession,)).fetchone())
    assert event["first_observed_at_utc"] == store.utc_text(discovered)
    assert event["details_available_at_utc"] == store.utc_text(details)
    assert event["availability_at_utc"] == store.utc_text(details)
    assert (event["public_session_date"], event["session_date"], event["bucket"]) == ("2026-03-10", "2026-03-11", "late_observed")
    # A later identical header read never moves details or discovery.
    later = sec_edgar.SecResponse("https://www.sec.gov/x", 200, et(2026, 3, 10, 9, 30), "", "c" * 64)
    apply_header(connection, accession, parsed, later, et(2026, 3, 10, 9, 30))
    filing = connection.execute("SELECT details_available_at_utc FROM sec_filing WHERE accession = ?", (accession,)).fetchone()
    assert filing[0] == store.utc_text(details)
    assert connection.execute("SELECT COUNT(*) FROM sec_event").fetchone()[0] == 1
    # Before the cutoff the same filing would have belonged to 2026-03-10.
    assert sessions.assign_session(et(2026, 3, 10, 8, 59, 59))[0] == date(2026, 3, 10)


def _event_snapshot(connection):
    return sorted(tuple(row) for row in connection.execute(
        "SELECT accession, cik, first_observed_at_utc, details_available_at_utc, session_date, bucket FROM sec_event"))


def test_crash_between_filing_completion_and_event_insert_rolls_back_then_completes(tmp_path, monkeypatch):
    from deepstock.strategies.us.sec_events import events
    clock = Clock(et(2026, 3, 10, 16, 31))
    client, _ = make_client(feed_routes(), clock)
    connection = store.open_disclosure_store(tmp_path)

    def crash(*args, **kwargs):
        raise RuntimeError("simulated crash after filing update")

    monkeypatch.setattr(events, "_insert_event", crash)
    with pytest.raises(RuntimeError, match="simulated crash"):
        collector.run_cycle(client, connection, now=clock)
    connection.close()
    monkeypatch.undo()

    reopened = store.open_disclosure_store(tmp_path)
    assert tuple(reopened.execute("SELECT status, details_available_at_utc FROM sec_filing WHERE accession = ?",
                                  (ALPHA,)).fetchone()) == ("pending_header", None)
    assert reopened.execute("SELECT COUNT(*) FROM sec_observation WHERE channel = 'header'").fetchone()[0] == 0
    assert reopened.execute("SELECT COUNT(*) FROM sec_event").fetchone()[0] == 0
    assert reopened.execute("SELECT COUNT(*) FROM sec_feed_poll").fetchone()[0] == 1  # feed commit survived
    clock.advance(minutes=1)
    summary = collector.run_cycle(client, reopened, now=clock)
    assert summary["headers"]["complete"] == 3
    snapshot = _event_snapshot(reopened)
    assert len(snapshot) == 3 and len({row[:2] for row in snapshot}) == 3
    alpha = next(row for row in snapshot if row[0] == ALPHA)
    assert alpha[2] == store.utc_text(et(2026, 3, 10, 16, 31)) and alpha[3] == store.utc_text(et(2026, 3, 10, 16, 32))


def test_complete_filing_without_events_is_recovered_on_restart_without_duplicates(tmp_path, monkeypatch):
    from deepstock.strategies.us.sec_events import events
    clock = Clock(et(2026, 3, 10, 16, 31))
    client, _ = make_client(feed_routes(), clock)
    connection = store.open_disclosure_store(tmp_path)
    # Simulate the state an interrupted older writer could leave: filings complete, events missing.
    monkeypatch.setattr(events, "_assign_events", lambda *args, **kwargs: 0)
    collector.run_cycle(client, connection, now=clock)
    monkeypatch.undo()
    assert connection.execute("SELECT COUNT(*) FROM sec_filing WHERE status = 'complete'").fetchone()[0] == 3
    assert connection.execute("SELECT COUNT(*) FROM sec_event").fetchone()[0] == 0
    connection.close()

    reopened = store.open_disclosure_store(tmp_path)
    clock.advance(minutes=10)
    summary = collector.run_cycle(client, reopened, now=clock)
    assert summary["recovered_events"] == 3  # Alpha and both Beta filers; the 8-K/A links to Alpha
    snapshot = _event_snapshot(reopened)
    alpha = next(row for row in snapshot if row[0] == ALPHA)
    assert alpha[2] == store.utc_text(et(2026, 3, 10, 16, 31)) and alpha[3] == store.utc_text(et(2026, 3, 10, 16, 31))
    assert reopened.execute("SELECT original_accession FROM sec_amendment_link WHERE accession = ?",
                            (ALPHA_A,)).fetchone()[0] == ALPHA
    assert events.recover_missing_events(reopened, clock()) == 0
    assert _event_snapshot(reopened) == snapshot


def test_crash_during_feed_ingest_leaves_neither_sightings_nor_poll(tmp_path, monkeypatch):
    clock = Clock(et(2026, 3, 10, 16, 31))
    client, _ = make_client(feed_routes(), clock)
    connection = store.open_disclosure_store(tmp_path)
    original = collector.ingest_feed

    def ingest_then_crash(*args, **kwargs):
        original(*args, **kwargs)
        raise RuntimeError("simulated crash before poll row")

    monkeypatch.setattr(collector, "ingest_feed", ingest_then_crash)
    with pytest.raises(RuntimeError):
        collector.run_cycle(client, connection, now=clock)
    connection.close()
    reopened = store.open_disclosure_store(tmp_path)
    for table in ("sec_feed_poll", "sec_observation", "sec_filing", "sec_filing_party"):
        assert reopened.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0


@pytest.mark.parametrize("fixture", ["maintenance_page.xml", "current_feed_wrong_namespace.xml"])
def test_well_formed_non_atom_200_is_invalid_structure_and_a_coverage_gap(tmp_path, fixture):
    from deepstock.data.nasdaq_halts import coverage
    from datetime import time as clock_time
    clock = Clock(et(2026, 3, 10, 12, 0))
    body = (FIXTURES / fixture).read_text(encoding="utf-8")
    client, _ = make_client({sec_edgar.CURRENT_FEED_URL: (200, body)}, clock)
    connection = store.open_disclosure_store(tmp_path)
    summary = collector.run_cycle(client, connection, now=clock)
    assert summary["feed"]["status"] == "invalid_structure" and summary["status"] == "error"
    assert connection.execute("SELECT status FROM sec_feed_poll").fetchone()[0] == "invalid_structure"
    window = coverage(connection, date(2026, 3, 10), (clock_time(11, 59), clock_time(12, 1)), table="sec_feed_poll")
    assert window["verified_minutes"] == 0


def test_genuinely_empty_atom_feed_is_ok_and_verified(tmp_path):
    from deepstock.data.nasdaq_halts import coverage
    from datetime import time as clock_time
    clock = Clock(et(2026, 3, 10, 12, 0))
    body = (FIXTURES / "current_feed_empty.atom.xml").read_text(encoding="utf-8")
    client, _ = make_client({sec_edgar.CURRENT_FEED_URL: (200, body)}, clock)
    connection = store.open_disclosure_store(tmp_path)
    summary = collector.run_cycle(client, connection, now=clock)
    assert summary["feed"] == {"status": "ok", "entries": 0, "new_accessions": 0} and summary["status"] == "ok"
    window = coverage(connection, date(2026, 3, 10), (clock_time(11, 59), clock_time(12, 1)), table="sec_feed_poll")
    assert window["verified_minutes"] == window["minutes"] == 2


def test_daily_index_without_column_header_is_invalid_structure(tmp_path):
    clock = Clock(et(2026, 3, 11, 7, 0))
    body = "Maintenance notice\n" + "-" * 40 + "\nService unavailable\n"
    client, _ = make_client({sec_edgar.daily_index_directory_url(date(2026, 3, 10)): index_listing("form.20260310.idx"),
                             sec_edgar.daily_index_url(date(2026, 3, 10)): (200, body)}, clock)
    connection = store.open_disclosure_store(tmp_path)
    result = collector.reconcile_daily_index(client, connection, date(2026, 3, 10), now=clock)
    assert result["status"] == "invalid_structure" and result["rows"] == 0
    assert sec_edgar.parse_daily_form_index(body)["header_found"] is False


@pytest.mark.parametrize("instant", [et(2026, 3, 11, 6, 30), et(2026, 3, 14, 5, 30),
                                    et(2026, 3, 11, 5, 24), et(2026, 3, 11, 5, 51)])
def test_scheduled_index_outside_window(tmp_path, instant):
    from scripts.collect_sec_disclosures import scheduled_index

    clock = Clock(instant)
    client, seen = make_client({}, clock)
    with store.open_disclosure_store(tmp_path) as connection:
        assert scheduled_index(client, connection, clock)["status"] == "outside_window"
    assert not seen


def test_special_closure_skips_feed_and_reuses_previous_index_after_weekend(tmp_path):
    from scripts.collect_sec_disclosures import previous_edgar_day, scheduled_index

    clock = Clock(et(2026, 12, 24, 5, 25))
    client, seen = make_client({}, clock)
    with store.open_disclosure_store(tmp_path) as connection:
        assert scheduled_index(client, connection, clock)["status"] == "outside_window"
        clock.advance(hours=1)
        run = collector.run_loop(client, connection, until_et=time(22, 5), now=clock,
                                 sleep=lambda _: pytest.fail("unexpected polling"), max_cycles=1)
        assert run["status"] == "outside_window" and not run["edgar_business_day"]
        connection.execute("INSERT INTO sec_daily_index_run (index_date, run_id, status) "
                           "VALUES ('2026-12-23', 'existing', 'ok')")
        clock.value = et(2026, 12, 28, 5, 25)
        assert previous_edgar_day(clock()) == date(2026, 12, 23)
        result = scheduled_index(client, connection, clock)
        assert result["status"] == "already_recorded" and result["index_date"] == "2026-12-23"
    assert not seen


def test_scheduled_index_retries_then_skips_completed_index(tmp_path):
    from scripts.collect_sec_disclosures import scheduled_index

    clock = Clock(et(2026, 3, 11, 5, 25))
    url = sec_edgar.daily_index_url(date(2026, 3, 10))
    directory = sec_edgar.daily_index_directory_url(date(2026, 3, 10))
    routes = {directory: index_listing("form.20260310.idx"), url: (503, "")}
    client, seen = make_client(routes, clock)
    with store.open_disclosure_store(tmp_path) as connection:
        assert scheduled_index(client, connection, clock)["status"] == "error"
        clock.advance(minutes=5)
        routes[url] = (200, (FIXTURES / "form.20260310.idx").read_text(encoding="utf-8"))
        result = scheduled_index(client, connection, clock)
        assert result["status"] == "ok" and result["requests"] == 1
        clock.advance(minutes=5)
        assert scheduled_index(client, connection, clock)["status"] == "already_recorded"
    assert seen == [directory, url, url]


def test_scheduled_index_disabled_and_previous_weekday(tmp_path):
    from scripts.collect_sec_disclosures import previous_edgar_day, scheduled_index

    clock = Clock(et(2026, 3, 16, 5, 25))
    client, seen = make_client({}, clock, env={})
    with store.open_disclosure_store(tmp_path) as connection:
        assert scheduled_index(client, connection, clock)["status"] == "blocked_not_enabled"
    assert previous_edgar_day(clock()) == date(2026, 3, 13)
    assert not seen
