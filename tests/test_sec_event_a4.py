"""Amendment A4: live-lag calibration sample, run-day header replay and provenance."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess

import pandas as pd
import pytest

from deepstock.data.disclosure_store import SCHEMA
from deepstock.data.store import DataStore, digest
from deepstock.strategies.us.sec_events import history, replay

COMPLETE = list(pd.bdate_range("2026-12-07", periods=10).date)
LIVE_START = "2026-12-07T10:55:00.000000+00:00"
CODE = "c" * 40


def utc(text: str) -> datetime:
    return datetime.fromisoformat(text)


def stamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


def live_db(tmp_path: Path, *, with_poll: bool = True) -> sqlite3.Connection:
    connection = sqlite3.connect(tmp_path / "events.sqlite3")
    connection.executescript(SCHEMA)
    if with_poll:
        connection.execute("INSERT INTO sec_feed_poll (observed_at_utc, http_status, status) "
                           "VALUES ('2026-12-07T10:40:00.000000+00:00', 503, 'http_error')")
        connection.execute("INSERT INTO sec_feed_poll (observed_at_utc, http_status, status) VALUES (?, 200, 'ok')",
                           (LIVE_START,))
    connection.commit()
    return connection


def observe(connection, channel, accession, at, version="v"):
    connection.execute(
        "INSERT INTO sec_observation (channel, accession, first_observed_at_utc, last_observed_at_utc, capture_version, "
        "last_capture_version) VALUES (?, ?, ?, ?, ?, ?)", (channel, accession, stamp(at), stamp(at), version, version))


def add_stored(connection, accession, accepted, details, observations, session, bucket="intraday"):
    """A complete stored 8-K with its event row and discovery observations."""
    first_at, first_channel = min((at, ch) for ch, at in observations)
    connection.execute(
        "INSERT INTO sec_filing (accession, form, is_amendment, acceptance_at_utc, sec_public_at_utc, "
        "details_available_at_utc, items_json, event_type, status, created_at_utc, updated_at_utc) "
        "VALUES (?, '8-K', 0, ?, ?, ?, '[\"2.02\", \"9.01\"]', 'results_of_operations', 'complete', ?, ?)",
        (accession, stamp(accepted), stamp(accepted), stamp(details), stamp(first_at), stamp(details)))
    connection.execute(
        "INSERT INTO sec_event (accession, cik, event_type, items, sec_public_at_utc, first_observed_at_utc, "
        "first_channel, details_available_at_utc, availability_at_utc, session_date, public_session_date, timing, "
        "bucket, cluster_first, assigned_at_utc) VALUES (?, 1, 'results_of_operations', '2.02', ?, ?, ?, ?, ?, ?, ?, "
        "'intraday', ?, 1, ?)",
        (accession, stamp(accepted), stamp(first_at), first_channel, stamp(details), stamp(details), session, session,
         bucket, stamp(details)))
    for channel, at in observations:
        observe(connection, channel, accession, at)
    connection.commit()


def header(accession: str, acceptance_raw: str, items=("Results of Operations and Financial Condition",)) -> str:
    lines = "".join(f"ITEM INFORMATION:\t\t{item}\n" for item in items)
    return (f"<SEC-HEADER>\nACCESSION NUMBER:\t\t{accession}\nCONFORMED SUBMISSION TYPE:\t8-K\n{lines}"
            f"FILED AS OF DATE:\t\t20261208\n<ACCEPTANCE-DATETIME>{acceptance_raw}\nFILER:\n\tCOMPANY DATA:\n"
            "\t\tCOMPANY CONFORMED NAME:\t\t\tEXAMPLE CO\n\t\tCENTRAL INDEX KEY:\t\t\t0000001000\n</SEC-HEADER>")


def capture(store: DataStore, tmp_path: Path, accession: str, captured: datetime, body: str, *,
            endpoint="filing-index-headers", cik=1000) -> str:
    path = tmp_path / "captures" / f"{accession}-{captured.timestamp():.0f}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{accession}-index-headers.html",
        "http_status": 200, "observed_at": captured.isoformat(), "body": body}), encoding="utf-8")
    return store.import_file(path, {"provider": "SEC", "endpoint": endpoint, "market": "US",
                                    "origin": "provider_response"})["id"]


def add_unparsed(connection, store, tmp_path, accession, acceptance_raw, captured, observations, items=None, **kwargs):
    """An unparsed live filing with one retained header capture."""
    body = header(accession, acceptance_raw, items) if items is not None else header(accession, acceptance_raw)
    version = capture(store, tmp_path, accession, captured, body, **kwargs)
    connection.execute("INSERT INTO sec_filing_party (accession, cik, company_name, role, source) "
                       "VALUES (?, 1000, 'EXAMPLE CO', 'filer', 'feed')", (accession,))
    connection.execute(
        "INSERT INTO sec_filing (accession, form, is_amendment, header_capture_version, header_error, status, "
        "created_at_utc, updated_at_utc) VALUES (?, '8-K', 0, ?, 'unrecognised ITEM INFORMATION', 'unparsed', ?, ?)",
        (accession, version, stamp(captured), stamp(captured)))
    observe(connection, "header", accession, captured, version)
    for channel, at in observations:
        observe(connection, channel, accession, at)
    connection.commit()
    return version


def feed_filings(connection, n=5, day="2026-12-08"):
    """Ordinary feed-discovered stored filings with a 1-2 minute delay."""
    for i in range(n):
        accepted = utc(f"{day}T15:0{i}:00+00:00")
        add_stored(connection, f"0000000001-26-00000{i}", accepted, accepted + timedelta(minutes=2),
                   [("feed", accepted + timedelta(minutes=1))], "2026-12-09")


# ---------- lag calibration (A4 tests 1-4, 7) ----------

def test_read_only_report_never_initializes_missing_pilot(tmp_path):
    from scripts import report_us_event_logs as report
    with pytest.raises(sqlite3.OperationalError):
        report.build_report(tmp_path, COMPLETE[0], COMPLETE[-1], COMPLETE[-1])
    assert not list(tmp_path.iterdir())


def test_calibration_index_only_on_private_copy_and_same_result(tmp_path, monkeypatch):
    from scripts import build_sec_event_history as build, report_us_event_logs as report
    connection = live_db(tmp_path)
    feed_filings(connection)
    connection.commit()
    expected = history.lag_from_live(connection, COMPLETE, replay=[])
    connection.close()
    path = tmp_path / "events.sqlite3"
    before = digest(path)
    monkeypatch.setattr(report, "build_report", lambda *a: {
        "sessions": [{"session": day.isoformat(), "status": "complete"} for day in COMPLETE]
    })
    assert build.live_lag(tmp_path, COMPLETE[-1], []) == expected
    reader = report._read_only(path)
    assert not reader.execute("SELECT name FROM sqlite_master WHERE name='lag_observations'").fetchall()
    with pytest.raises(sqlite3.OperationalError):
        reader.execute("CREATE TABLE forbidden(n)")
    reader.close()
    assert digest(path) == before


def test_pre_start_backfill_is_excluded_and_listed(tmp_path):
    connection = live_db(tmp_path)
    feed_filings(connection)
    accepted = utc("2026-12-04T13:00:00+00:00")  # Friday, before the first ok feed poll
    add_stored(connection, "0000000002-26-000001", accepted, utc("2026-12-07T10:56:00+00:00"),
               [("daily_index", utc("2026-12-07T10:25:00+00:00"))], "2026-12-07", bucket="recovered_late")
    lag = history.lag_from_live(connection, COMPLETE)
    assert lag["status"] == "calibrated" and lag["live_start_utc"].startswith("2026-12-07T10:55:00")
    assert lag["excluded_pre_start"] == 1 and lag["excluded_pre_start_accessions"] == ["0000000002-26-000001"]
    assert lag["n"] == 5 and lag["lag_minutes"] == 30 and lag["stop"] is False


def test_post_start_daily_index_recovery_stays_in_and_raises_p99(tmp_path):
    connection = live_db(tmp_path)
    feed_filings(connection)
    accepted = utc("2026-12-08T15:30:00+00:00")
    add_stored(connection, "0000000003-26-000001", accepted, utc("2026-12-09T10:30:00+00:00"),
               [("daily_index", utc("2026-12-09T10:25:00+00:00"))], "2026-12-09", bucket="recovered_late")
    lag = history.lag_from_live(connection, COMPLETE)
    assert lag["n"] == 6 and lag["excluded_pre_start"] == 0
    assert lag["stored"]["by_channel"]["daily_index"]["n"] == 1
    assert lag["lag_minutes"] > 120 and lag["stop"] is True


def test_discovery_uses_first_observation_when_daily_index_follows_feed(tmp_path):
    """Regression for the preflight bug: a later daily-index row must not replace the earlier feed sighting."""
    connection = live_db(tmp_path)
    store = DataStore(project=tmp_path)
    feed_filings(connection, n=3)
    accepted = utc("2026-12-08T15:10:00+00:00")
    add_stored(connection, "0000000004-26-000001", accepted, accepted + timedelta(minutes=1),
               [("feed", accepted + timedelta(seconds=40)), ("daily_index", utc("2026-12-09T10:25:00+00:00"))],
               "2026-12-09")
    add_unparsed(connection, store, tmp_path, "0000000004-26-000002", "20261208102000",
                 utc("2026-12-08T15:21:00+00:00"),
                 [("feed", utc("2026-12-08T15:20:40+00:00")), ("daily_index", utc("2026-12-09T10:25:00+00:00"))])
    record = replay.build_replay_record(connection, store, code_commit=CODE)
    lag = history.lag_from_live(connection, COMPLETE, replay=record["records"])
    assert set(lag["stored"]["by_channel"]) == {"feed"}
    assert lag["stored"]["max"] < 3
    assert lag["replay"]["n"] == 1 and set(lag["replay"]["by_channel"]) == {"feed"}
    assert lag["replay"]["max"] == pytest.approx(1.0)
    assert lag["lag_with_replay"] == 30 and lag["lag_minutes"] == 30 and not lag["stop"]


def test_replayed_header_with_blank_items_is_excluded(tmp_path):
    connection = live_db(tmp_path)
    store = DataStore(project=tmp_path)
    feed_filings(connection)
    add_unparsed(connection, store, tmp_path, "0000000005-26-000001", "20261208103000",
                 utc("2026-12-08T15:31:00+00:00"), [("feed", utc("2026-12-08T15:30:40+00:00"))], items=("",))
    record = replay.build_replay_record(connection, store, code_commit=CODE)
    assert record["accession_count"] == 1 and record["still_unparsed"] == 1
    lag = history.lag_from_live(connection, COMPLETE, replay=record["records"])
    assert lag["replay"]["not_complete"] == 1 and lag["replay"]["n"] == 0 and lag["with_replay"]["n"] == 5


def test_no_ok_feed_poll_is_not_calibrated(tmp_path):
    connection = live_db(tmp_path, with_poll=False)
    feed_filings(connection)
    assert history.lag_from_live(connection, COMPLETE)["status"] == "no_live_feed_start"


# ---------- events stage (A4 tests 5, 6, 8) ----------

def _events_inputs(tmp_path):
    (tmp_path / "index-manifest.json").write_text(json.dumps({"complete": True}))
    (tmp_path / "crosswalk-report.json").write_text(json.dumps({"complete": True, "membership_capture_version": "m"}))
    (tmp_path / "calibration.json").write_text(json.dumps({"complete": True, "pairs": 500, "mode": "utc"}))
    (tmp_path / "live-check.json").write_text(json.dumps({"complete": True}))
    return ["events", "--root", str(tmp_path), "--membership-capture", str(tmp_path / "m"),
            "--live-root", str(tmp_path), "--replay-record", str(tmp_path / "r.json"), "--replay-sha256", "0" * 64]


def test_events_refuses_when_a4_stop_condition_fires(tmp_path, monkeypatch, capsys):
    from scripts import build_sec_event_history as build
    from tests.test_sec_event_history import ScriptedClient
    args = _events_inputs(tmp_path)
    monkeypatch.setattr(build, "a4_inputs", lambda live_root, record, sha: ({"lag_amendment_id": "A4"}, {"records": []}))
    monkeypatch.setattr(build, "live_lag", lambda root, today, replay_records=None: {
        "status": "calibrated", "lag_minutes": 1325, "stop": True, "stop_above_minutes": 120,
        "complete_sessions": 10, "required_sessions": 10})
    assert build.main(args, client=ScriptedClient()) == 4
    assert "A4 stop condition" in capsys.readouterr().out


def test_lag_override_below_the_higher_lag_is_refused(tmp_path, monkeypatch, capsys):
    from scripts import build_sec_event_history as build
    from tests.test_sec_event_history import ScriptedClient
    args = _events_inputs(tmp_path)
    monkeypatch.setattr(build, "a4_inputs", lambda live_root, record, sha: ({"lag_amendment_id": "A4"}, {"records": []}))
    monkeypatch.setattr(build, "live_lag", lambda root, today, replay_records=None: {
        "status": "calibrated", "lag_minutes": 45, "lag_stored": 30, "lag_with_replay": 45, "stop": False,
        "stop_above_minutes": 120, "complete_sessions": 10, "required_sessions": 10})
    assert build.main(args + ["--lag-minutes", "40"], client=ScriptedClient()) == 4
    assert "below the calibrated 45" in capsys.readouterr().out


def test_events_requires_replay_arguments(tmp_path, capsys):
    from scripts import build_sec_event_history as build
    from tests.test_sec_event_history import ScriptedClient
    args = _events_inputs(tmp_path)[:-4]
    assert build.main(args, client=ScriptedClient()) == 4
    assert "--replay-record" in capsys.readouterr().out


def _git(root, *args):
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True)


IMPL = "src/deepstock/strategies/us/sec_events/replay.py"


def _a4_doc(status="approved_by_owner", approval=True, **changes):
    wording = ["**A4, live-lag calibration sample.**", "1. Start of the sample."]
    doc = {"amendment_id": "A4", "policy_id": "us_sec_event_history_v1", "recorded": "2026-12-12",
           "status": status,
           "owner_approval": {"date": "2026-12-13", "approved_by": "owner", "reference": "thread message"}
           if approval else None,
           "wording": wording, "wording_sha256": hashlib.sha256("\n".join(wording).encode()).hexdigest(),
           "evidence": {"preflight.json": "1" * 64}, "parameters": {"floor_minutes": 30}, "base_commit": "cb7c15b",
           "scope": "lag sample only"}
    doc.update(changes)
    return doc


PROPOSAL = _a4_doc(status="proposed_pending_owner_approval", approval=False)


class Repo:
    """A throwaway Git repository for A4 history scenarios."""

    def __init__(self, root: Path):
        self.root = root
        _git(root, "init", "-q")
        _git(root, "config", "user.email", "t@example.com")
        _git(root, "config", "user.name", "t")
        self.commit({"README": "x"}, "base")

    def commit(self, files: dict, message: str) -> str:
        from scripts import build_sec_event_history as build
        for name, content in files.items():
            name = build.LAG_AMENDMENT if name == "A4" else name
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(content) if isinstance(content, dict) else content)
            _git(self.root, "add", name)
        _git(self.root, "commit", "-q", "-m", message)
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.root, capture_output=True, text=True,
                              check=True).stdout.strip()


def _proper_history(tmp_path, approved=None):
    repo = Repo(tmp_path)
    proposal = repo.commit({"A4": PROPOSAL}, "proposal")
    implementation = repo.commit({IMPL: "# replay\n"}, "implementation")
    approval = repo.commit({"A4": approved or _a4_doc()}, "approval")
    return repo, proposal, implementation, approval


def test_a4_accepts_proposal_then_implementation_then_approval_only_commit(tmp_path):
    from scripts import build_sec_event_history as build
    repo, proposal, implementation, approval = _proper_history(tmp_path)
    state = build.a4_state(tmp_path)
    assert state["lag_amendment_commit"] == approval
    assert state["lag_amendment_proposal_commit"] == proposal
    assert state["lag_amendment_implementation_commit"] == implementation
    assert state["lag_amendment_status"] == "approved_by_owner"
    assert state["lag_amendment_sha256"] == hashlib.sha256((tmp_path / build.LAG_AMENDMENT).read_bytes()).hexdigest()
    repo.commit({"src/other.py": "x = 1\n"}, "later unrelated work")  # later commits that leave A4 alone are fine
    assert build.a4_state(tmp_path)["lag_amendment_commit"] == approval


def test_a4_refuses_missing_untracked_uncommitted_or_modified_file(tmp_path):
    from scripts import build_sec_event_history as build
    Repo(tmp_path)
    with pytest.raises(build.IncompleteInput, match="missing"):
        build.a4_state(tmp_path)
    path = tmp_path / build.LAG_AMENDMENT
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(_a4_doc()))
    with pytest.raises(build.IncompleteInput, match="not tracked"):
        build.a4_state(tmp_path)
    _git(tmp_path, "add", build.LAG_AMENDMENT)
    with pytest.raises(build.IncompleteInput, match="running commit"):
        build.a4_state(tmp_path)


def test_a4_refuses_a_working_tree_change_after_approval(tmp_path):
    from scripts import build_sec_event_history as build
    _proper_history(tmp_path)
    path = tmp_path / build.LAG_AMENDMENT
    path.write_text(path.read_text().replace("thread message", "other"))
    with pytest.raises(build.IncompleteInput, match="differs"):
        build.a4_state(tmp_path)


def test_a4_refuses_direct_one_commit_approval(tmp_path):
    from scripts import build_sec_event_history as build
    repo = Repo(tmp_path)
    repo.commit({IMPL: "# replay\n"}, "implementation")
    repo.commit({"A4": _a4_doc()}, "approved directly")
    with pytest.raises(build.IncompleteInput, match="exactly two commits"):
        build.a4_state(tmp_path)


def test_a4_refuses_a_combined_code_and_approval_commit(tmp_path):
    from scripts import build_sec_event_history as build
    repo = Repo(tmp_path)
    repo.commit({"A4": PROPOSAL}, "proposal")
    repo.commit({IMPL: "# replay\n"}, "implementation")
    repo.commit({"A4": _a4_doc(), "src/other.py": "x = 2\n"}, "approval with code")
    with pytest.raises(build.IncompleteInput, match="change only the A4 config"):
        build.a4_state(tmp_path)


def test_a4_refuses_approval_before_implementation(tmp_path):
    from scripts import build_sec_event_history as build
    repo = Repo(tmp_path)
    repo.commit({"A4": PROPOSAL}, "proposal")
    repo.commit({"A4": _a4_doc()}, "approval")
    repo.commit({IMPL: "# replay\n"}, "implementation after approval")
    with pytest.raises(build.IncompleteInput, match="parent does not contain the A4 implementation"):
        build.a4_state(tmp_path)


def test_a4_refuses_wording_changed_in_the_implementation_commit_then_approval_only(tmp_path):
    """The owner review's sequence: the implementation commit edits wording, hash and evidence while still
    pending, then an approval-only commit follows. The approved text is not the proposal, so it must fail."""
    from scripts import build_sec_event_history as build
    repo = Repo(tmp_path)
    repo.commit({"A4": PROPOSAL}, "proposal")
    edited = _rehash({**PROPOSAL, "wording": ["**A4, quietly different wording.**"],
                      "evidence": {"preflight.json": "9" * 64}})
    repo.commit({IMPL: "# replay\n", "A4": edited}, "implementation that also edits the pending proposal")
    approved = {**edited, "status": "approved_by_owner",
                "owner_approval": {"date": "2026-12-13", "approved_by": "owner", "reference": "thread message"}}
    repo.commit({"A4": approved}, "approval only")
    with pytest.raises(build.IncompleteInput, match="exactly two commits"):
        build.a4_state(tmp_path)


@pytest.mark.parametrize("touch", [
    {**PROPOSAL},  # byte-for-byte rewrite with different JSON formatting still counts as a touch
    {**PROPOSAL, "scope": "lag sample only (clarified)"},
])
def test_a4_refuses_an_extra_pending_touch_before_implementation(tmp_path, touch):
    from scripts import build_sec_event_history as build
    repo = Repo(tmp_path)
    repo.commit({"A4": PROPOSAL}, "proposal")
    path = tmp_path / build.LAG_AMENDMENT
    path.write_text(json.dumps(touch, indent=2))
    _git(tmp_path, "add", build.LAG_AMENDMENT)
    _git(tmp_path, "commit", "-q", "-m", "pending to pending edit")
    repo.commit({IMPL: "# replay\n"}, "implementation")
    approved = {**touch, "status": "approved_by_owner",
                "owner_approval": {"date": "2026-12-13", "approved_by": "owner", "reference": "thread message"}}
    repo.commit({"A4": approved}, "approval only")
    with pytest.raises(build.IncompleteInput, match="exactly two commits"):
        build.a4_state(tmp_path)


def test_a4_proposal_with_a_stale_wording_hash_is_refused(tmp_path):
    from scripts import build_sec_event_history as build
    stale = {**PROPOSAL, "wording_sha256": "0" * 64}
    repo = Repo(tmp_path)
    repo.commit({"A4": stale}, "proposal with a wrong wording hash")
    repo.commit({IMPL: "# replay\n"}, "implementation")
    repo.commit({"A4": {**_a4_doc(), "wording_sha256": "0" * 64}}, "approval only")
    with pytest.raises(build.IncompleteInput, match="wording hash"):
        build.a4_state(tmp_path)


def test_a4_refuses_implementation_in_the_proposal_commit(tmp_path):
    from scripts import build_sec_event_history as build
    repo = Repo(tmp_path)
    repo.commit({"A4": PROPOSAL, IMPL: "# replay\n"}, "proposal with code")
    repo.commit({"A4": _a4_doc()}, "approval")
    with pytest.raises(build.IncompleteInput, match="add the A4 config alone"):
        build.a4_state(tmp_path)


def _rehash(doc):
    return {**doc, "wording_sha256": hashlib.sha256("\n".join(doc["wording"]).encode()).hexdigest()}


@pytest.mark.parametrize("approved,reason", [
    (_rehash({**_a4_doc(), "wording": ["**A4, changed wording.**"]}), "changed \\['wording', 'wording_sha256'\\]"),
    (_a4_doc(evidence={"preflight.json": "2" * 64}), "changed \\['evidence'\\]"),
    (_a4_doc(parameters={"floor_minutes": 15}), "changed \\['parameters'\\]"),
    (_a4_doc(base_commit="eb6299d"), "changed \\['base_commit'\\]"),
    (_a4_doc(scope="wider"), "changed \\['scope'\\]"),
    ({**_a4_doc(), "extra": 1}, "adds or removes fields"),
    (_a4_doc(owner_approval={"date": "2026-12-13", "approved_by": "Codex", "reference": "r"}), "approved_by 'owner'"),
    (_a4_doc(owner_approval={"date": "13/12/2026", "approved_by": "owner", "reference": "r"}), "valid ISO date"),
    (_a4_doc(owner_approval={"date": "2026-12-11", "approved_by": "owner", "reference": "r"}), "on or after recording"),
])
def test_a4_approval_commit_may_change_only_status_and_approval(tmp_path, approved, reason):
    from scripts import build_sec_event_history as build
    _proper_history(tmp_path, approved=approved)
    with pytest.raises(build.IncompleteInput, match=reason):
        build.a4_state(tmp_path)


def test_a4_refuses_an_unapproved_or_rehashed_working_state(tmp_path):
    from scripts import build_sec_event_history as build
    repo = Repo(tmp_path)
    repo.commit({"A4": PROPOSAL}, "proposal")
    repo.commit({IMPL: "# replay\n"}, "implementation")
    with pytest.raises(build.IncompleteInput, match="not yet approved"):
        build.a4_state(tmp_path)
    repo.commit({"A4": {**_a4_doc(), "wording": ["changed"]}}, "approval with stale wording hash")
    with pytest.raises(build.IncompleteInput, match="wording hash"):
        build.a4_state(tmp_path)


def test_committed_a4_file_is_owner_approved_with_the_proposed_wording():
    from scripts import build_sec_event_history as build
    amendment = json.loads((build.ROOT / build.LAG_AMENDMENT).read_text(encoding="utf-8"))
    assert amendment["amendment_id"] == "A4" and amendment["recorded"] == "2026-12-12"
    assert amendment["status"] == "approved_by_owner"
    assert amendment["owner_approval"]["approved_by"] == "owner" and amendment["owner_approval"]["date"] == "2026-12-12"
    assert "cmsg_01X9o4P6KCmVNsCka3d2Hp6sBeBHUiQQQBuk7ry5RtkHR6" in amendment["owner_approval"]["reference"]
    assert amendment["base_commit"].startswith("cb7c15b")
    assert set(amendment["evidence"].values()) == {
        "11f1b094c17657b3754e802ef258abd00adb549517893dc120cf9129728b852c",
        "e4bde1c70935cc311e4d88d1783628e7b4efcb0ddbf709ef1020792e043027a5",
        "1abf73279e1f2bfa8352d707982465e7bf3e8de3a43c5a982078d827aee66c30"}
    assert amendment["wording_sha256"] == "41ab8dfe6e6ff88c17331352b672e06a2a2d0b4adeb4da84c64cbd4d34213be1"
    assert amendment["wording_sha256"] == hashlib.sha256("\n".join(amendment["wording"]).encode("utf-8")).hexdigest()
    text = " ".join(amendment["wording"])
    assert "exceeds 120 minutes" in text and "first_observation" in text and "2026-12-07T10:55:04.962879Z" in text
    shallow = subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=build.ROOT, capture_output=True,
                             text=True).stdout.strip()
    if shallow != "false":
        pytest.skip("A4 history guard needs a full clone")
    state = build.a4_state()
    assert state["lag_amendment_status"] == "approved_by_owner"
    assert state["lag_amendment_proposal_commit"].startswith("daef2cc")
    assert state["lag_amendment_implementation_commit"].startswith("8b38a81")


# ---------- replay record ----------

def _replay_setup(tmp_path):
    connection = live_db(tmp_path)
    store = DataStore(project=tmp_path)
    feed_filings(connection)
    add_unparsed(connection, store, tmp_path, "0000000006-26-000002", "20261208102000",
                 utc("2026-12-08T15:21:00+00:00"), [("feed", utc("2026-12-08T15:20:40+00:00"))])
    add_unparsed(connection, store, tmp_path, "0000000006-26-000001", "20261208103000",
                 utc("2026-12-08T15:31:00+00:00"), [("feed", utc("2026-12-08T15:30:40+00:00"))], items=("",))
    return connection, store


def test_replay_record_covers_every_unparsed_filing_once_and_verifies(tmp_path):
    connection, store = _replay_setup(tmp_path)
    record = replay.build_replay_record(connection, store, code_commit=CODE)
    assert [r["accession"] for r in record["records"]] == ["0000000006-26-000001", "0000000006-26-000002"]
    assert record["accession_set_sha256"] == replay.accession_set_sha256(["0000000006-26-000002", "0000000006-26-000001"])
    assert record["replayed_complete"] == 1 and record["still_unparsed"] == 1 and record["code_commit"] == CODE
    assert all(len(r["capture_raw_sha256"]) == 64 for r in record["records"])
    path, sha = replay.write_replay_record(record, tmp_path / "out")
    assert "sha256" not in json.loads(path.read_text()) and sha == digest(path)
    assert Path(str(path) + ".sha256").read_text().split()[0] == sha
    verified = replay.verify_replay_record(path, sha, connection, store, code_commit=CODE)
    assert verified["accession_count"] == 2 and len(verified["records"]) == 2
    with pytest.raises(replay.ReplayError, match="expected hash"):
        replay.verify_replay_record(path, "0" * 64, connection, store, code_commit=CODE)
    with pytest.raises(replay.ReplayError, match="different code commit"):
        replay.verify_replay_record(path, sha, connection, store, code_commit="d" * 40)
    with pytest.raises(replay.ReplayError, match="never overwritten"):
        replay.write_replay_record(record, tmp_path / "out")


def test_replay_record_refuses_new_unparsed_filings_and_changed_captures(tmp_path):
    connection, store = _replay_setup(tmp_path)
    record = replay.build_replay_record(connection, store, code_commit=CODE)
    path, sha = replay.write_replay_record(record, tmp_path / "out")
    version = record["records"][1]["header_capture_version"]
    raw = store.verified_path(store.get(version), "raw")
    original = raw.read_bytes()
    raw.write_bytes(original.replace(b"Results of Operations", b"Results of Operatons"))
    with pytest.raises(replay.ReplayError, match="unavailable or changed"):
        replay.verify_replay_record(path, sha, connection, store, code_commit=CODE)
    raw.write_bytes(original)
    add_unparsed(connection, store, tmp_path, "0000000006-26-000003", "20261209103000",
                 utc("2026-12-09T15:31:00+00:00"), [("feed", utc("2026-12-09T15:30:40+00:00"))])
    with pytest.raises(replay.ReplayError, match="exactly the live unparsed filings"):
        replay.verify_replay_record(path, sha, connection, store, code_commit=CODE)


def test_replay_requires_one_retained_capture_per_accession(tmp_path):
    connection, store = _replay_setup(tmp_path)
    connection.execute("UPDATE sec_observation SET last_capture_version = 'other', "
                       "last_observed_at_utc = '2026-12-08T16:00:00.000000+00:00' "
                       "WHERE channel = 'header' AND accession = '0000000006-26-000002'")
    with pytest.raises(replay.ReplayError, match="more than one header capture"):
        replay.build_replay_record(connection, store, code_commit=CODE)


def test_empty_replay_record_is_valid(tmp_path):
    connection = live_db(tmp_path)
    store = DataStore(project=tmp_path)
    feed_filings(connection)
    record = replay.build_replay_record(connection, store, code_commit=CODE)
    assert record["accession_count"] == 0 and record["records"] == []
    path, sha = replay.write_replay_record(record, tmp_path / "out")
    assert replay.verify_replay_record(path, sha, connection, store, code_commit=CODE)["accession_count"] == 0
    lag = history.lag_from_live(connection, COMPLETE, replay=record["records"])
    assert lag["lag_stored"] == lag["lag_with_replay"] == lag["lag_minutes"] == 30


def test_replay_stage_and_a4_inputs_end_to_end(tmp_path, monkeypatch, capsys):
    from scripts import build_sec_event_history as build
    from tests.test_sec_event_history import ScriptedClient
    connection, store = _replay_setup(tmp_path)
    connection.close()
    before = digest(tmp_path / "events.sqlite3")
    monkeypatch.setattr(build, "clean_code_commit", lambda root=None: CODE)
    monkeypatch.setattr(build, "DataStore", lambda: store)
    out = tmp_path / "history"
    assert build.main(["replay", "--root", str(out), "--live-root", str(tmp_path)], client=ScriptedClient()) == 0
    result = json.loads(capsys.readouterr().out)["result"]
    path = Path(result["file"])
    assert result["accession_count"] == 2 and result["sha256"] == digest(path)
    monkeypatch.setattr(build, "a4_state", lambda root=None: {"lag_amendment_id": "A4", "lag_amendment_sha256": "a" * 64,
                                                             "lag_amendment_commit": "b" * 40})
    amendment, verified = build.a4_inputs(tmp_path, path, result["sha256"])
    assert amendment["lag_amendment_id"] == "A4" and verified["sha256"] == result["sha256"]
    with pytest.raises(build.IncompleteInput, match="expected hash"):
        build.a4_inputs(tmp_path, path, "f" * 64)
    assert digest(tmp_path / "events.sqlite3") == before  # replay and verification open the live DB read-only


def _rewrite(path: Path, record: dict) -> str:
    """Rewrite a record and its receipt consistently (simulates a tampered but re-hashed record)."""
    path.write_text(json.dumps(record, indent=1, sort_keys=True), encoding="utf-8")
    sha = digest(path)
    Path(str(path) + ".sha256").write_text(f"{sha}  {path.name}\n", encoding="utf-8")
    return sha


def test_replay_verification_requires_receipt_counters_and_every_field(tmp_path):
    connection, store = _replay_setup(tmp_path)
    record = replay.build_replay_record(connection, store, code_commit=CODE)
    path, sha = replay.write_replay_record(record, tmp_path / "out")
    receipt = Path(str(path) + ".sha256")
    text = receipt.read_text()
    receipt.unlink()
    with pytest.raises(replay.ReplayError, match="receipt .* missing"):
        replay.verify_replay_record(path, sha, connection, store, code_commit=CODE)
    receipt.write_text(text.replace(path.name, "other.json"))
    with pytest.raises(replay.ReplayError, match="malformed"):
        replay.verify_replay_record(path, sha, connection, store, code_commit=CODE)
    sha = _rewrite(path, {**record, "replayed_complete": 2, "still_unparsed": 0})
    with pytest.raises(replay.ReplayError, match="counters"):
        replay.verify_replay_record(path, sha, connection, store, code_commit=CODE)
    for key, value in (("items", ["2.02", "9.01"]), ("filer_ciks", [1001]), ("unknown_items", []),
                       ("reasons", []), ("header_url", "https://www.sec.gov/x")):
        entries = [dict(r) for r in record["records"]]
        entries[0][key] = value
        sha = _rewrite(path, {**record, "records": entries})
        with pytest.raises(replay.ReplayError, match=f"field {key} "):
            replay.verify_replay_record(path, sha, connection, store, code_commit=CODE)
    entries = [dict(r) for r in record["records"]]
    entries[0]["note"] = "extra"
    sha = _rewrite(path, {**record, "records": entries})
    with pytest.raises(replay.ReplayError, match="unexpected fields"):
        replay.verify_replay_record(path, sha, connection, store, code_commit=CODE)
    sha = _rewrite(path, {**record, "extra": 1})
    with pytest.raises(replay.ReplayError, match="expected structure"):
        replay.verify_replay_record(path, sha, connection, store, code_commit=CODE)


@pytest.mark.parametrize("kwargs,reason", [
    ({"endpoint": "current-8k-atom"}, "not an SEC filing-index-headers"),
    ({"cik": 2000}, "URL is not this filing"),
])
def test_replay_refuses_captures_of_the_wrong_endpoint_or_url(tmp_path, kwargs, reason):
    connection = live_db(tmp_path)
    store = DataStore(project=tmp_path)
    add_unparsed(connection, store, tmp_path, "0000000007-26-000001", "20261208102000",
                 utc("2026-12-08T15:21:00+00:00"), [("feed", utc("2026-12-08T15:20:40+00:00"))], **kwargs)
    with pytest.raises(replay.ReplayError, match=reason):
        replay.build_replay_record(connection, store, code_commit=CODE)


# ---------- Windows defaults: GBK locale and CRLF checkouts ----------

def _gbk_locale_run(real_run):
    """subprocess.run as a Python process on a GBK-locale Windows node behaves without PYTHONUTF8."""
    def run(cmd, *args, **kwargs):
        text = kwargs.pop("text", False) or kwargs.pop("universal_newlines", False)
        encoding, errors = kwargs.pop("encoding", None), kwargs.pop("errors", None)
        result = real_run(cmd, *args, **kwargs)
        if text or encoding or errors:
            codec = encoding or "gbk"  # the locale default, used when no encoding is given
            for name in ("stdout", "stderr"):
                value = getattr(result, name)
                if isinstance(value, bytes):
                    setattr(result, name, value.decode(codec, errors or "strict"))
        return result
    return run


LAG = "config/us_sec_event_lag_calibration_a4.json"
NON_ASCII_WORDING = ["**A4, live-lag calibration sample.**", "Delay is max(discovery, details) \u2212 acceptance."]


def _non_ascii_history(tmp_path):
    wording = NON_ASCII_WORDING
    sha = hashlib.sha256("\n".join(wording).encode("utf-8")).hexdigest()
    proposal_doc = {**PROPOSAL, "wording": wording, "wording_sha256": sha}
    approved_doc = {**_a4_doc(), "wording": wording, "wording_sha256": sha}
    repo = Repo(tmp_path)
    # Non-ASCII author and messages go in as UTF-8 bytes (files, not argv), so the fixture
    # itself works under any locale; their UTF-8 bytes include 0x92.
    with open(tmp_path / ".git" / "config", "ab") as handle:
        handle.write("[user]\n\tname = Owner \u2192 Approver\n".encode("utf-8"))
    message = tmp_path / ".git" / "a4-test-message"
    message.write_bytes("A4 \u2212 config \u2192 step\n".encode("utf-8"))

    def commit(name, content: bytes):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        _git(tmp_path, "add", name)
        _git(tmp_path, "commit", "-q", "-F", str(message))

    def config_bytes(doc):
        return json.dumps(doc, ensure_ascii=False, indent=1).encode("utf-8") + b"\n"

    commit(LAG, config_bytes(proposal_doc))
    commit(IMPL, b"# replay header\n")
    commit(LAG, config_bytes(approved_doc))
    blob = (tmp_path / LAG).read_bytes()
    assert "\u2212".encode("utf-8") in blob and b"\x92" in blob
    return repo, blob



def test_a4_state_is_independent_of_a_gbk_locale(tmp_path, monkeypatch):
    from scripts import build_sec_event_history as build
    from deepstock.research import provenance
    _, blob = _non_ascii_history(tmp_path)
    with pytest.raises(UnicodeDecodeError):  # what the released code did on Windows
        _gbk_locale_run(subprocess.run)(["git", "show", f"HEAD:{LAG}"], cwd=tmp_path, capture_output=True, text=True)
    monkeypatch.setattr(provenance.subprocess, "run", _gbk_locale_run(subprocess.run))
    state = build.a4_state(tmp_path)
    assert state["lag_amendment_status"] == "approved_by_owner"
    assert state["lag_amendment_sha256"] == hashlib.sha256(blob).hexdigest()


def test_a4_state_hashes_the_committed_blob_on_a_crlf_checkout(tmp_path):
    from scripts import build_sec_event_history as build
    from scripts import run_sec_event_study as runner
    _, blob = _non_ascii_history(tmp_path)
    _git(tmp_path, "config", "core.autocrlf", "true")
    (tmp_path / LAG).unlink()
    _git(tmp_path, "checkout", "--", LAG)  # Git itself writes the CRLF working copy, as on Windows
    on_disk = (tmp_path / LAG).read_bytes()
    assert b"\r\n" in on_disk and on_disk != blob
    state = build.a4_state(tmp_path)
    assert state["lag_amendment_sha256"] == hashlib.sha256(blob).hexdigest() != hashlib.sha256(on_disk).hexdigest()
    assert runner.text_sha256(tmp_path / LAG) == state["lag_amendment_sha256"]
    # A content change is still refused on the CRLF checkout.
    (tmp_path / LAG).write_bytes(on_disk.replace(b"owner", b"other", 1))
    with pytest.raises(build.IncompleteInput, match="differs from the committed file"):
        build.a4_state(tmp_path)


def test_a4_state_refuses_a_working_copy_that_differs_beyond_line_endings(tmp_path, monkeypatch):
    from scripts import build_sec_event_history as build
    _, blob = _non_ascii_history(tmp_path)
    # Even if git diff were blind to it, a byte change other than CRLF is refused.
    monkeypatch.setattr(build, "_git", lambda root, *args, check=True: build.git(root, *args, check=check)
                        if args[:1] != ("diff",) else build.git(root, "--version"))
    (tmp_path / LAG).write_bytes(blob.replace(b"\n", b"\r\n").replace(b'"A4"', b'"A5"', 1))
    with pytest.raises(build.IncompleteInput, match="differs from the committed file"):
        build.a4_state(tmp_path)


def test_hashed_configs_are_pinned_to_lf():
    from scripts import build_sec_event_history as build
    from deepstock.research import provenance
    out = provenance.git(build.ROOT, "check-attr", "eol", "--", LAG, "config/us_sec_event_history_v1.json",
                         "config/us_sec_event_crosswalk_amendment_a3.json", check=True).stdout
    assert out.count(": eol: lf") == 3


def test_text_hash_is_line_ending_independent(tmp_path):
    from deepstock.research import provenance
    lf, crlf = tmp_path / "lf.json", tmp_path / "crlf.json"
    lf.write_bytes(b'{\n "a": "\xe2\x88\x92"\n}\n')
    crlf.write_bytes(b'{\r\n "a": "\xe2\x88\x92"\r\n}\r\n')
    assert provenance.text_sha256(lf) == provenance.text_sha256(crlf) == hashlib.sha256(lf.read_bytes()).hexdigest()
    assert provenance.text_sha256_forms(crlf) == (hashlib.sha256(lf.read_bytes()).hexdigest(),
                                                  hashlib.sha256(crlf.read_bytes()).hexdigest())
