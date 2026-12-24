"""Read-only, allowlisted operational evidence for authenticated dashboard users."""
from __future__ import annotations

from contextlib import closing
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictInt
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from deepstock import adx_shadow, observation_reporting
from deepstock.scheduled_mail import TaskResult
from deepstock.strategy_governance import GovernancePolicy
from deepstock.us_observation_clock import completed_session
from deepstock.web.models import DataVersion


TASKS = {"defensive-observation": "quant", "adx-shadow": "quant",
         "app-ingest": "server", "database-backup": "server"}
BAD_EVIDENCE = (ValueError, TypeError, KeyError, AttributeError, OSError, OverflowError, RecursionError)


def _read(path: Path) -> dict:
    with path.open("rb") as f:
        raw = f.read(1_048_577)
    if len(raw) > 1_048_576:
        raise ValueError("Unexpected evidence size")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Expected a single receipt")
    return data


def _time(value, now):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None or stamp > now + timedelta(minutes=5):
        raise ValueError("Invalid receipt time")
    return stamp.astimezone(timezone.utc)


def _count(value):
    if type(value) is not int or not 0 <= value <= 10**10:
        raise ValueError("Invalid count")
    return value


def _observation(root, name, expected, now):
    try:
        raw = _read(root / "artifacts" / f"{name}_node/latest.json")
        captured = _time(raw["captured_at_utc"], now)
        if name == "adx":
            adx_shadow.validate_bundle(raw)
            day = raw["data_date"]
            extra = {k: _count(raw[k]) for k in ("segment", "sessions", "switches", "coverage_failures")}
            extra.update(review_ready=raw["review_ready"] is True,
                         minimum_sessions=adx_shadow.POLICY["minimum_sessions"],
                         minimum_switches=adx_shadow.POLICY["minimum_switches"])
            blocked = raw["status"] not in ("recorded", "already_recorded") or extra["coverage_failures"] > 0
        else:
            observation_reporting.validate_bundle(raw, new_publication=True)
            snap = raw["snapshot"]
            day = snap["data_date"]
            policy = GovernancePolicy()
            extra = {"sessions": _count(snap["shadow_sessions"]),
                     "minimum_sessions": policy.minimum_shadow_sessions,
                     "negative_windows": _count(snap["negative_walk_forward_windows"]),
                     "windows": _count(snap["walk_forward_windows"]),
                     "maximum_negative_windows": policy.maximum_negative_walk_forward_windows,
                     "risk_review_passed": snap["risk_review_passed"] is True}
            blocked = False
        if date.fromisoformat(day).isoformat() != day or day > expected:
            raise ValueError("Invalid session")
        return {"state": "blocked" if blocked else ("current" if day == expected else "behind"),
                "date": day, "captured_at": captured.isoformat(), **extra}
    except FileNotFoundError:
        return {"state": "unavailable"}
    except BAD_EVIDENCE:
        return {"state": "invalid"}


def _tasks(root, now):
    """Read validated receipts only. Never initialize the mail store or send mail."""
    path = root / "artifacts/scheduled-mail/private/outbox.sqlite3"
    results = {task: {"task": task, "node": node, "state": "unavailable"} for task, node in TASKS.items()}
    if not path.is_file():
        return list(results.values())
    sql = """
        WITH permitted AS (
            SELECT payload, event_id, json_extract(payload, '$.task_id') AS task,
                   julianday(json_extract(payload, '$.finished_at')) AS finished
            FROM results WHERE json_valid(payload) AND length(payload) <= 16384
        ), ranked AS (
            SELECT *, row_number() OVER (PARTITION BY task ORDER BY finished DESC, event_id DESC) AS seq
            FROM permitted WHERE task IN (?, ?, ?, ?)
        ) SELECT task, event_id, payload FROM ranked WHERE seq = 1
    """
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.5)) as db:
            for task, event_id, payload in db.execute(sql, tuple(TASKS)):
                try:
                    entry = TaskResult.model_validate_json(payload)
                    if (entry.event_id != event_id or entry.node != TASKS[task]
                            or entry.finished_at > now + timedelta(minutes=5)):
                        raise ValueError("Invalid scheduled result")
                    results[task].update(state=entry.status,
                                         finished_at=entry.finished_at.astimezone(timezone.utc).isoformat(),
                                         duration_seconds=round((entry.finished_at - entry.started_at).total_seconds()))
                except BAD_EVIDENCE:
                    results[task]["state"] = "invalid"
    except (OSError, sqlite3.Error):
        for item in results.values():
            item["state"] = "unavailable"
    return list(results.values())


class SecCheckpoint(BaseModel):
    model_config = ConfigDict(extra="forbid")
    verified_at: AwareDatetime
    pilot_through: date
    complete_sessions: StrictInt = Field(ge=0, le=100000)
    lag_minutes: Literal[30, 120]
    development_events: StrictInt = Field(ge=0, le=10000000)
    evaluations: StrictInt = Field(ge=0, le=4)
    stage: Literal["events_verified", "incomplete", "review_required"]
    holdout_locked: Literal[True]


def _sec(root, now, expected):
    try:
        report = SecCheckpoint.model_validate(_read(root / "docs/research/sec-event-progress.json"))
        if (report.verified_at > now + timedelta(minutes=5) or report.pilot_through.isoformat() > expected
                or report.pilot_through > report.verified_at.date()
                or (report.stage == "review_required") != (report.evaluations == 4)
                or (report.evaluations and report.stage == "events_verified")):
            raise ValueError("Inconsistent SEC checkpoint")
        return {"state": "verified", **report.model_dump(mode="json")}
    except FileNotFoundError:
        return {"state": "unavailable"}
    except BAD_EVIDENCE:
        return {"state": "invalid"}


def _progress(folder, scope, stage, now):
    try:
        data = _read(folder / "manifests" / scope / f"{stage}-progress.json")
        updated = _time(data["updated_at_utc"], now)
        done, total = _count(data["checked"]), _count(data["total"])
        if (data["scope"] != scope or data["stage"] != stage or data["strategy_input_approved"] is not False
                or not total or done > total or type(data["complete"]) is not bool
                or (data["complete"] and done != total)):
            raise ValueError("Malformed input progress")
        state = "completed" if data["complete"] else (
            "last_seen" if now - updated > timedelta(minutes=10) else "in_progress")
        return {"state": state, "checked": done, "total": total, "updated_at": updated.isoformat()}
    except FileNotFoundError:
        return {"state": "unavailable"}
    except BAD_EVIDENCE:
        return {"state": "invalid"}


def _admission(folder, scope, now):
    for mode in ("complete", "sessions", "issuers", "anchors"):
        try:
            data = _read(folder / "admission" / scope / f"{mode}-latest.json")
            checked = _time(data["written_at_utc"], now)
            if (data["policy_id"] != "cn_monthly_c1_v1" or data["scope"] != scope or data["mode"] != mode
                    or data["strategy_input_approved"] is not False or data["holdout_locked"] is not True
                    or data["returns_evaluated"] is not False or type(data["blockers"]) is not dict):
                raise ValueError("Invalid input audit")
            state = "blocked" if data["blockers"] else ("review_required" if mode == "complete" else "partial")
            if state != data["coverage_status"]:
                raise ValueError("Inconsistent coverage verdict")
            return {"mode": mode, "state": state, "checked_at": checked.isoformat(),
                    "issue_types": len(data["blockers"]), "verified_versions": _count(data["verified_versions"])}
        except FileNotFoundError:
            continue
        except BAD_EVIDENCE:
            return {"state": "invalid"}
    return {"state": "unavailable"}


def overview(root: Path, session: Session, *, now: datetime | None = None):
    now = now or datetime.now(timezone.utc)
    expected = completed_session(now).date().isoformat()
    folder = root / "artifacts/research/cn-monthly-inputs-v1"
    panels = []
    for scope in ("development", "sealed"):
        panels.append({"scope": scope, "admission": _admission(folder, scope, now),
                       **{k: _progress(folder, scope, k, now) for k in ("issuers", "sessions")}})
    return {
        "as_of": now.astimezone(timezone.utc).isoformat(), "expected_xnys": expected,
        "observations": {k: _observation(root, k, expected, now) for k in ("defensive", "adx")},
        "catalog_versions": session.scalar(select(func.count()).select_from(DataVersion)
                                           .where(DataVersion.node == "quant-computer")),
        "tasks": _tasks(root, now), "sec": _sec(root, now, expected), "cn": panels,
    }
