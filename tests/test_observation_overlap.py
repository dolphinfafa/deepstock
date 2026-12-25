"""Clock and duplicate controls for the two separate quantitative-computer observation ledgers."""
from datetime import date, datetime, timezone
import json
import sqlite3

import pytest

from deepstock.data.store import DataQualityError
from deepstock.strategies.us.sec_events import sessions
from scripts.report_observation_overlap import TASKS, duplicate_dates, previous_close, read_receipts

CAL = sessions.sessions_between(date(2026, 11, 10), date(2026, 11, 17))


def test_dates_follow_the_most_recent_completed_close():
    assert previous_close(CAL, datetime(2026, 11, 11, 21, tzinfo=timezone.utc)) == "2026-11-10"
    assert previous_close(CAL, datetime(2026, 11, 11, 21, 1, tzinfo=timezone.utc)) == "2026-11-11"
    assert previous_close(CAL, datetime(2026, 11, 15, 12, tzinfo=timezone.utc)) == "2026-11-13"
    assert previous_close(CAL, datetime(2026, 11, 17, 22, tzinfo=timezone.utc)) is None
    with pytest.raises(DataQualityError):
        previous_close(CAL, datetime(2026, 11, 12, 12))


def test_successful_skip_is_not_an_observation_and_cannot_cross_log_blocks():
    heading = "[2026/11/12 Thu  7:30:03.72] observation started\n"
    data = {"status": "skipped_duplicate_plan", "data_date": "2026-11-10", "plan_id": "id"}
    log = heading + "WARNING: Norgate Data: Unable to obtain data\n" + json.dumps(data, indent=2)
    records = duplicate_dates(log + "\n" + log, CAL, {"2026-11-11"}, {"id": "2026-11-10"})
    assert records == [["2026-11-12T07:30:03+08:00", "2026-11-11", "2026-11-10", True, False, False]] * 2
    assert duplicate_dates(log, CAL, set(), {}) == []
    for changed, prior in [(heading + log, "2026-11-10"), (log, "2026-11-11"),
                           (log + "\n" + json.dumps(data), "2026-11-10")]:
        with pytest.raises(DataQualityError):
            duplicate_dates(changed, CAL, {"2026-11-11"}, {"id": prior})


def test_receipts_keep_absences_and_multiple_reasons_separate(tmp_path):
    db = tmp_path / "receipts.sqlite3"
    cx = sqlite3.connect(db)
    cx.execute("CREATE TABLE results (payload TEXT)")
    for task, reason in [(TASKS[0], "a"), (TASKS[0], "a"), (TASKS[0], "b"), ("other", "c")]:
        payload = {"started_at": "2026-11-11T23:30:00+00:00", "task_id": task, "status": "failed", "reason": reason}
        cx.execute("INSERT INTO results VALUES (?)", (json.dumps(payload),))
    cx.commit()
    cx.close()
    before = db.read_bytes()
    assert read_receipts(db, CAL, {"2026-11-11", "2026-11-12"}) == [
        ["2026-11-11", [("failed", "a"), ("failed", "b")], []], ["2026-11-12", [], []]]
    assert db.read_bytes() == before
