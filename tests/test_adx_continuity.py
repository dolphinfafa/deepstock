"""Synthetic continuity, calendar and accounting checks with no broker or data client."""
from copy import deepcopy
import json
import sqlite3

import pytest

from deepstock.adx_shadow import CONTROLLERS, POLICY_HASH
from deepstock.data.store import DataQualityError
from scripts.report_adx_continuity import continuity, ledger, receipt_coverage, settle


def plan(day, segment):
    return {"date": day, "segment": segment, "policy_hash": POLICY_HASH,
            "targets": {k: {"weights": {"x": 1.}, "route": "r"} for k in CONTROLLERS},
            "captured_at_utc": day + "T23:45:00+00:00"}


def sample():
    first, second, third = "2026-11-04", "2026-11-06", "2026-11-09"
    plans = {first: plan(first, 1), second: plan(second, 2), third: plan(third, 2)}
    incidents = [{"date": second, "reason": "missing_prior_plan"}]
    return plans, {third: {}}, incidents


def test_continuity_has_no_returns_across_gaps():
    plans, settlements, incidents = sample()
    segments, missing = continuity(plans, settlements, incidents)
    assert list(map(len, segments.values())) == [1, 2]
    assert missing == {"2026-11-06": 1}
    with pytest.raises(DataQualityError):
        continuity(plans, {}, incidents)
    with pytest.raises(DataQualityError):
        continuity(plans, settlements, [])
    with pytest.raises(DataQualityError):
        continuity(plans, {**settlements, "2026-11-06": {}}, incidents)
    plans["2026-11-06"]["segment"] = 1
    with pytest.raises(DataQualityError):
        continuity(plans, settlements, incidents)


def test_position_lag_fees_and_account_arithmetic():
    prior = plan("2026-11-06", 2)
    prices = {("2026-11-06", "x"): 80., ("2026-11-09", "x"): 84.}
    row = {"plan_date": "2026-11-06", "date": "2026-11-09", "segment": 2,
           "accounts": {k: dict(weights={"x": 1.}, execution_route="r", cost=.0005, turnover=.5,
                                equity=1.0495, peak=1.0495, net_return=.0495, gross_return=.05)
                        for k in CONTROLLERS}}
    settle(prior, row, {}, prices)
    for field in ("net_return", "peak", "weights", "cost", "execution_route"):
        wrong = deepcopy(row)
        wrong["accounts"]["arc"][field] = 0
        with pytest.raises(DataQualityError):
            settle(prior, wrong, {}, prices)
    with pytest.raises(DataQualityError):
        settle(prior, row, {}, {})
    with pytest.raises(DataQualityError):
        settle(prior, dict(row, segment=3), {}, prices)


def test_receipts_use_the_last_completed_session_and_preserve_unknowns(tmp_path):
    path = tmp_path / "copy.sqlite3"
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE results (payload TEXT)")
    for task in ("adx-shadow", "defensive-observation"):
        item = dict(task_id=task, reason="input_blocked", started_at="2026-11-06T02:00:00+00:00")
        db.execute("INSERT INTO results VALUES (?)", (json.dumps(item),))
    db.commit()
    db.close()
    before = path.read_bytes()
    assert receipt_coverage(path, {"2026-11-04", "2026-11-09"}) == {
        "input_blocked": 1, "no_matching_receipt": 1}
    assert path.read_bytes() == before
    missing = tmp_path / "missing.sqlite3"
    with pytest.raises(sqlite3.OperationalError):
        ledger(missing)
    assert not missing.exists()
