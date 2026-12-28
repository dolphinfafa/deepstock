"""Smoke-test actual command entry points with read-only help before offline replay."""
from pathlib import Path
import runpy
import sys

import pytest


COMMANDS = (
    "cn_control_final_period", "cn_control_final_titles", "cn_control_final_files",
    "cn_control_final_readings", "cn_control_early_borders", "cn_control_final_balances",
    "report_cn_control_transitions", "us_h2_amendment_candidates", "report_us_h2_amendment_candidates",
    "cn_control_secondary_ledger", "report_cn_control_secondary_ledger", "cn_control_secondary_classes",
    "cn_control_director_limit", "report_cn_control_director_limit",
    "us_h2_amendment_primaries", "report_us_h2_amendment_primaries",
    "report_cn_control_secondary_classes", "cn_control_change_register", "report_cn_control_common_shares",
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
