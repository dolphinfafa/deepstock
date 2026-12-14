"""Owner retirement keeps historical evidence and closes research entry points."""
import importlib
import json
from pathlib import Path
import sys

import pytest

from deepstock.research_control import research_pause

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("strategy", ["stock_turtle", "csi300_opening_auction"])
def test_retirement_overrides_scopes(strategy, tmp_path):
    config = tmp_path / "config"
    config.mkdir()
    for filename, key in [("strategy_registry.json", "strategy_id"), ("strategy_catalog.json", "id")]:
        entries = json.loads((ROOT / "config" / filename).read_text(encoding="utf-8"))["strategies"]
        entry = next(row for row in entries if row[key] == strategy)
        assert entry["authorized_research_scopes"] == []
        assert entry["research_status"] == "retired_owner_decision_20261214"
        if key == "strategy_id":
            entry["authorized_research_scopes"] = ["stale"]
            (config / filename).write_text(json.dumps({"strategies": entries}), encoding="utf-8")
    for scope in (None, "stale", "csi300_auction_falsification_v1"):
        assert research_pause(strategy, tmp_path, scope)["status"] == "retired_owner_decision_20261214"


@pytest.mark.parametrize("command", [
    "short_term_forward signal", "short_term_forward fill", "short_term_forward counterfactual-auction",
    "run_csi300_minute_backfill", "sync_csi300_auction_data", "run_csi300_auction_falsification",
    "check_csi300_e1_capital", "check_csi300_e1_minute_quality", "compare_csi300_e1_auction",
    "auction_state_study enable", "auction_state_study backtest", "backtest_auction_features",
    "run_turtle_robustness", "run_point_in_time_turtle", "run_turtle_backtest",
    "install_short_term_forward_cron --dry-run", "install_csi300_research_cron --dry-run",
    "install_csi300_auction_sync_cron --dry-run",
])
def test_retired_cli_refuses(command, monkeypatch):
    args = command.split()
    monkeypatch.setattr(sys, "argv", args)
    module = importlib.import_module("scripts." + args[0])
    with pytest.raises(SystemExit, match="retired_owner_decision_20261214") as exc:
        module.main()
    print(command, exc.value)


def test_retired_ingestion_does_not_use_session():
    from deepstock.web.ingestion import ingest_auction_forward

    assert ingest_auction_forward(None)["status"] == "retired_owner_decision_20261214"
