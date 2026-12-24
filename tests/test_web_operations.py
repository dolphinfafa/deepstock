from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import sqlite3

from deepstock.adx_shadow import bundle, open_state
from deepstock.data.store import write_json
from deepstock.web.operations import overview
from test_observation_reporting import valid_bundle


class Catalog:
    def scalar(self, query):
        return 1024


def test_observations_recheck_session_and_never_treat_malformed_as_current(tmp_path):
    stamp = datetime(2026, 9, 2, 11, 30, tzinfo=timezone.utc)
    defensive = valid_bundle()
    defensive["captured_at_utc"] = stamp.isoformat()
    path = tmp_path / "artifacts/defensive_node/latest.json"
    write_json(path, defensive)
    state = open_state(tmp_path / "state.sqlite3")
    adx = bundle(state, "2026-09-01", "a" * 64)
    state.close()
    adx["captured_at_utc"] = stamp.isoformat()
    adx_path = tmp_path / "artifacts/adx_node/latest.json"
    write_json(adx_path, adx)
    first = overview(tmp_path, Catalog(), now=stamp)
    assert first["expected_xnys"] == "2026-09-01"
    assert first["observations"]["defensive"]["state"] == "current"
    assert first["observations"]["adx"]["state"] == "current"
    assert first["observations"]["adx"]["minimum_sessions"] == 126
    assert first["observations"]["adx"]["minimum_switches"] == 4
    assert "summaries" not in json.dumps(first)
    late = overview(tmp_path, Catalog(), now=stamp + timedelta(hours=11))
    assert {v["state"] for v in late["observations"].values()} == {"behind"}
    write_json(adx_path, {**adx, "policy_hash": "b" * 64})
    defensive["snapshot"]["shadow_sessions"] = 999
    write_json(path, defensive)
    assert all(v == {"state": "invalid"} for v in overview(tmp_path, Catalog(), now=stamp)["observations"].values())


def test_early_close_and_holiday_do_not_require_nonexistent_sessions(tmp_path):
    before = datetime(2026, 12, 24, 17, 59, tzinfo=timezone.utc)
    assert overview(tmp_path, Catalog(), now=before)["expected_xnys"] == "2026-12-23"
    for later in (before + timedelta(minutes=2), before + timedelta(days=2)):
        assert overview(tmp_path, Catalog(), now=later)["expected_xnys"] == "2026-12-24"


def test_receipt_projection_validates_latest_completion_without_touching_private_store(tmp_path):
    path = tmp_path / "artifacts/scheduled-mail/private/outbox.sqlite3"
    path.parent.mkdir(parents=True)
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE results(event_id TEXT, payload TEXT, state TEXT)")
    now = datetime(2026, 12, 23, 17, 15, tzinfo=timezone.utc)
    for n, task in enumerate(("app-ingest", "app-ingest", "adx-shadow", "granville-shadow", "database-backup")):
        event_id = str(n) * 32
        finished = now - timedelta(minutes=n)
        r = {"event_id": event_id, "task_id": task, "node": "quant" if n in (2, 3) else "server",
             "started_at": (finished - timedelta(seconds=15)).isoformat(),
             "finished_at": finished.isoformat(), "exit_code": 0, "reason": "completed", "status": "completed"}
        if n == 1:
            r.update(exit_code=1, status="failed", reason="process_failed")
        if n == 4:
            r["private_field"] = "sensitive text"
        db.execute("INSERT INTO results VALUES (?, ?, ?)", (event_id, json.dumps(r), "private-state"))
    db.execute("INSERT INTO results VALUES ('x', 'invalid!', 'pending')")
    db.commit()
    db.close()
    original = path.read_bytes()
    result = {r["task"]: r for r in overview(tmp_path, Catalog(), now=now)["tasks"]}
    assert result["app-ingest"]["state"] == result["adx-shadow"]["state"] == "completed"
    assert result["adx-shadow"]["duration_seconds"] == 15
    assert result["database-backup"]["state"] == "invalid"
    assert result["defensive-observation"]["state"] == "unavailable"
    assert "granville-shadow" not in result and path.read_bytes() == original
    assert not any(key in json.dumps(result) for key in ("event_id", "sensitive", "private-state"))


def test_research_requires_bounded_aggregate_counts_and_stale_capture_is_explicit(tmp_path):
    now = datetime(2026, 12, 24, 12, 30, tzinfo=timezone.utc)
    research = tmp_path / "artifacts/research/cn-monthly-inputs-v1"
    path = research / "manifests/development/issuers-progress.json"
    item = {"scope": "development", "stage": "issuers", "checked": 12, "total": 100,
            "updated_at_utc": now.isoformat(), "complete": False, "strategy_input_approved": False,
            "raw_payload": "sensitive"}
    write_json(path, item)
    write_json(research / "admission/development/anchors-latest.json",
               {"scope": "development", "mode": "anchors", "policy_id": "cn_monthly_c1_v1",
                "written_at_utc": now.isoformat(), "strategy_input_approved": False, "holdout_locked": True,
                "returns_evaluated": False, "blockers": {"sensitive": 2}, "coverage_status": "blocked",
                "verified_versions": 32})
    checkpoint = {"verified_at": now.isoformat(), "pilot_through": "2026-12-23", "complete_sessions": 13,
                  "lag_minutes": 30, "development_events": 40519, "evaluations": 2,
                  "stage": "incomplete", "holdout_locked": True}
    sec = tmp_path / "docs/research/sec-event-progress.json"
    write_json(sec, checkpoint)
    result = overview(tmp_path, Catalog(), now=now)
    assert result["sec"]["stage"] == "incomplete"
    assert result["cn"][0]["admission"]["issue_types"] == 1 and "sensitive" not in json.dumps(result)
    assert result["cn"][0]["issuers"]["state"] == "in_progress"
    assert result["cn"][1]["issuers"]["state"] == "unavailable"
    assert overview(tmp_path, Catalog(), now=now + timedelta(hours=1))["cn"][0]["issuers"]["state"] == "last_seen"
    write_json(path, {**item, "checked": 101})
    write_json(sec, {**checkpoint, "stage": "review_required"})
    invalid = overview(tmp_path, Catalog(), now=now)
    assert invalid["sec"]["state"] == invalid["cn"][0]["issuers"]["state"] == "invalid"
