"""Only complete, prospective XNYS observations can enter the daily ledger."""
from datetime import date, datetime
import json
from types import SimpleNamespace

import pandas as pd
import pytest

from deepstock.us_observation_clock import (
    PlanCutoffMissed, completed_session, expected_observation_date, require_current_session,
)
from scripts import download_norgate_defensive_etfs as download, record_paper_observation as record
from scripts import run_adx_shadow as adx


def test_exchange_clock_respects_half_day_holiday_weekend_and_cutoff():
    assert expected_observation_date(date(2026, 12, 24)) == "2026-12-23"
    assert expected_observation_date(date(2026, 12, 28)) == "2026-12-24"
    assert completed_session(datetime.fromisoformat("2026-12-24T18:00:00Z")).date() == date(2026, 12, 23)
    assert completed_session(datetime.fromisoformat("2026-12-24T18:00:01Z")).date() == date(2026, 12, 24)
    with pytest.raises(ValueError, match="timezone"):
        completed_session(datetime(2026, 12, 24))
    require_current_session("2026-12-23", datetime.fromisoformat("2026-12-24T22:29:59+08:00"))
    with pytest.raises(PlanCutoffMissed):
        require_current_session("2026-12-23", datetime.fromisoformat("2026-12-24T14:30:00Z"))
    with pytest.raises(ValueError, match="Expected completed"):
        require_current_session("2026-12-11", datetime.fromisoformat("2026-12-24T11:00:00Z"))


@pytest.mark.parametrize("mode", ["early_exit", "different_dates", "all_stale"])
def test_failed_export_preserves_last_snapshot(mode, tmp_path, monkeypatch):
    def series(symbol, **kwargs):
        if mode == "early_exit":
            raise SystemExit(0)
        day = "2020-01-03" if mode == "different_dates" and symbol == "SHY" else "2020-01-02"
        return pd.DataFrame({"Date": [day], "Close": [10.]})

    sdk = SimpleNamespace(price_timeseries=series, PaddingType=SimpleNamespace(NONE=0),
                          StockPriceAdjustmentType=SimpleNamespace(TOTALRETURN=1))
    monkeypatch.setitem(__import__("sys").modules, "norgatedata", sdk)
    monkeypatch.setattr(download, "capture_response", lambda *a, **k: None)
    output = tmp_path / "prices.csv"
    output.write_text("original")
    monkeypatch.setattr("sys.argv", ["download", "--require-current", "--output", str(output)])
    with pytest.raises((ValueError, RuntimeError), match="SDK exited|completed session|Expected completed"):
        download.main()
    assert output.read_text() == "original"
    assert not output.with_suffix(".manifest.json").exists()


def test_guard_precedes_duplicate_skip(tmp_path, monkeypatch):
    plan = tmp_path / "plan.json"
    ledger = tmp_path / "records.jsonl"
    plan.write_text(json.dumps({"plan_id": "stale", "data_date": "2020-01-02"}))
    monkeypatch.setattr("sys.argv", ["record", "--require-current", "--skip-duplicate",
                                     "--plan", str(plan), "--records", str(ledger)])
    with pytest.raises(ValueError, match="Expected completed"):
        record.main()
    assert not ledger.exists()


def test_adx_sdk_exit_keeps_blocked_receipt_and_no_plan(tmp_path, monkeypatch):
    def exit_sdk(*args):
        raise SystemExit(0)

    monkeypatch.setattr(adx, "capture", exit_sdk)
    monkeypatch.setattr(adx, "require_before_next_open", lambda *a: None)
    monkeypatch.setattr(adx, "capture_code_provenance", lambda: {"tracked_dirty": False})
    sent = []
    monkeypatch.setattr(adx, "publish", sent.append)
    assert adx.run(SimpleNamespace(publish_only=False), tmp_path) == 0
    assert sent[0]["status"] == "input_blocked" and sent[0]["coverage_failures"] == 1
    assert "SDK exited" in next(tmp_path.glob("captures/*/blocked.json")).read_text()
    db = adx.open_state(tmp_path / "state.sqlite3")
    assert db.execute("SELECT COUNT(*) FROM plans").fetchone()[0] == 0
    db.close()
