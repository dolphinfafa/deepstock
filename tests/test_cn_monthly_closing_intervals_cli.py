"""Smoke-test actual command entry points with read-only help before offline replay."""
from pathlib import Path
import runpy
import sys

import pytest


COMMANDS = (
    "cn_monthly_closing_intervals", "report_cn_monthly_closing_intervals", "cn_monthly_minute_notices",
    "report_cn_monthly_minute_seconds", "report_sec_periodic_joint_clocks",
)


@pytest.mark.parametrize("command", COMMANDS)
def test_offline_cli_help(monkeypatch, capsys, command):
    source = Path(__file__).resolve().parents[1] / "scripts" / (command+".py")
    monkeypatch.setattr(sys, "argv", [str(source), "--help"])
    with pytest.raises(SystemExit) as stopped:
        runpy.run_path(str(source), run_name="__main__")
    assert stopped.value.code == 0
    message = capsys.readouterr().out
    assert "--save" in message and "--fetch" not in message
