from datetime import date
import json
import subprocess
from types import SimpleNamespace

import pytest

from deepstock import norgate_health as health
from scripts import probe_norgate_connection as probe


def marked(status, **kwargs):
    return health.MARKER + json.dumps({"status": status, **kwargs})


@pytest.mark.parametrize("status,latest,fragment", [
    ("connected", "2026-12-04", "Connected."),
    ("stale", "2026-12-03", "data are stale"),
])
def test_provider_status_requires_dates_and_reports_freshness(status, latest, fragment):
    result = health.read_provider_result("SDK logging\n" + marked(
        status, expected_date="2026-12-04", latest_date=latest))
    assert result.latest_date == date.fromisoformat(latest)
    assert fragment in health.format_provider_result(result)


@pytest.mark.parametrize("payload", [
    "no marker",
    marked("connected"),
    marked("stale", expected_date="2026-12-04", latest_date="2026-12-04"),
    marked("sdk_error", secret="synthetic private diagnostic"),
    marked("sdk_exit") + "\n" + marked("connected"),
])
def test_invalid_remote_evidence(payload):
    with pytest.raises(ValueError):
        health.read_provider_result(payload)


@pytest.mark.parametrize("mode,expected", [
    ("timeout", "sdk_timeout"),
    ("silent_exit", "sdk_exit"),
    ("nonzero", "sdk_error"),
    ("result", "connected"),
])
def test_native_probe_isolates_sdk(monkeypatch, mode, expected):
    def run(*args, **kwargs):
        assert kwargs["timeout"] == 25
        if mode == "timeout":
            raise subprocess.TimeoutExpired("child", 25)
        if mode == "silent_exit":
            return SimpleNamespace(returncode=0, stdout="private log")
        if mode == "nonzero":
            return SimpleNamespace(returncode=1, stdout="private log")
        return SimpleNamespace(returncode=0, stdout=marked(
            "connected", expected_date="2026-12-04", latest_date="2026-12-04"))
    monkeypatch.setattr(probe.subprocess, "run", run)
    assert probe.run_probe().status == expected


@pytest.mark.parametrize("mode,fragment", [
    ("timeout", "timed out"), ("failed", "remote command failed"),
    ("invalid", "no valid result"), ("sdk_exit", "SDK exited"),
    ("success", "Latest SPY daily bar: 2026-12-04"),
])
def test_server_probe_reports_only_bounded_status(tmp_path, monkeypatch, mode, fragment):
    identity = tmp_path / "test key"
    identity.touch()
    monkeypatch.setenv("DEEPSTOCK_NORGATE_PROBE_SSH_IDENTITY", str(identity))
    def run(args, **kwargs):
        assert args[-2:] == ["admin@127.0.0.1", health.REMOTE_COMMAND]
        assert "-p" in args and "20008" in args
        assert "StrictHostKeyChecking=yes" in args and "BatchMode=yes" in args
        assert "root@frps.yios.cn" in next(a for a in args if a.startswith("ProxyCommand="))
        assert kwargs["timeout"] == 50
        if mode == "timeout":
            raise subprocess.TimeoutExpired("ssh", 50)
        stdout = "private log"
        if mode == "sdk_exit":
            stdout += "\n" + marked("sdk_exit")
        elif mode == "success":
            stdout += "\n" + marked("connected", latest_date="2026-12-04", expected_date="2026-12-04")
        return SimpleNamespace(returncode=1 if mode == "failed" else 0, stdout=stdout)
    monkeypatch.setattr(health.subprocess, "run", run)
    result = health.check_norgate()
    assert fragment in result and "private log" not in result
    assert "Beijing time" in result


@pytest.mark.parametrize("provided,expected_status", [
    ("2026-12-04", "connected"),
    ("2026-12-03", "stale"),
    (None, "no_quotes"),
])
def test_native_worker_queries_latest_completed_market_date(monkeypatch, provided, expected_status):
    from datetime import datetime, timezone
    import sys

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 5, 12, tzinfo=timezone.utc).astimezone(tz)

    def prices(symbol, **kwargs):
        assert symbol == "SPY"
        assert kwargs["end_date"] == "2026-12-04"
        assert kwargs["padding_setting"] == "none"
        return {"Date": [provided], "Close": [123.45]} if provided else []

    monkeypatch.setattr(probe, "datetime", Clock)
    monkeypatch.setitem(sys.modules, "norgatedata", SimpleNamespace(
        price_timeseries=prices, StockPriceAdjustmentType=SimpleNamespace(TOTALRETURN="adjusted"),
        PaddingType=SimpleNamespace(NONE="none")))
    result = probe.query_provider()
    assert result.status == expected_status
    assert result.expected_date == date(2026, 12, 4)
    if provided:
        assert result.latest_date == date.fromisoformat(provided)
    assert "123.45" not in result.model_dump_json()
