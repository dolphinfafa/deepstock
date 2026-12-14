from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from deepstock.web.config import settings
from deepstock.markets import StrategyMarket
from deepstock.research_control import research_pause
from deepstock.observation_reporting import validate_bundle
from deepstock.strategy_governance import evaluate_snapshot, load_registry
from deepstock.web.models import (
    DataSourceStatus,
    JobStatus,
    Metric,
    ProgressEvent,
    ResearchReport,
    ResearchRun,
    Strategy,
    StrategyVersion,
    SystemSetting,
    utcnow,
)


def _hash_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _hash_json(value: Any) -> str:
    return _hash_bytes(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _upsert(session: Session, model, key: Any, values: dict[str, Any]):  # type: ignore[no-untyped-def]
    instance = session.get(model, key)
    if instance is None:
        instance = model(**values)
        session.add(instance)
    else:
        for name, value in values.items():
            setattr(instance, name, value)
    return instance


def _seed_settings(session: Session) -> None:
    defaults = {
        "global_kill_switch": settings.global_kill_switch,
        "live_trading_enabled": settings.live_trading_enabled,
        "live_notional_cap_usd": settings.live_notional_cap_usd,
        "email_configured": settings.email_configured,
        "email_test_passed": False,
    }
    for key, value in defaults.items():
        if session.get(SystemSetting, key) is None:
            session.add(SystemSetting(key=key, value=value))
    configured = session.get(SystemSetting, "email_configured")
    if configured is not None:
        configured.value = settings.email_configured


def ingest_catalog(session: Session, catalog_path: Path | None = None) -> dict[str, int]:
    path = catalog_path or settings.project_root / "config/strategy_catalog.json"
    catalog = _load_json(path)
    # Validate the entire catalogue before any write, not halfway through ingestion.
    for item in catalog["strategies"]:
        StrategyMarket(item["market"])
    removed = catalog.get("removed_strategies", [])
    if {item["id"] for item in removed} & {item["id"] for item in catalog["strategies"]}:
        raise ValueError("Removed strategy cannot remain registered")
    # Retain FK-linked evidence, but retire existing rows on upgraded databases.
    # A fresh installation never creates a deleted strategy.
    for item in removed:
        strategy = session.get(Strategy, item["id"])
        if strategy is not None:
            strategy.status = "removed"
            strategy.execution_status = "removed_research_no_orders"
            strategy.live_eligible = False
            strategy.is_archived = True
            strategy.archived_at = datetime.fromisoformat(item["removed_at"]).replace(tzinfo=timezone.utc)
            strategy.archive_reason = item["reason"]
            for version in session.scalars(select(StrategyVersion).where(StrategyVersion.strategy_id == strategy.id)):
                version.active = False
    strategy_count = 0
    metric_count = 0
    for item in catalog["strategies"]:
        strategy_count += 1
        strategy = _upsert(
            session,
            Strategy,
            item["id"],
            {
                "id": item["id"],
                "display_name": item["display_name"],
                "code": item["code"],
                "market": item["market"],
                "asset_class": item["asset_class"],
                "summary": item["summary"],
                "thesis_md": item["thesis_md"],
                "status": item["status"],
                "execution_status": item["execution_status"],
                "spec_path": item["spec_path"],
                "current_version": item["version"],
                "live_eligible": False,
                "is_archived": item.get("is_archived", False),
                "archived_at": datetime.fromisoformat(item["archived_at"]) if item.get("archived_at") else None,
                "archive_reason": item.get("archive_reason"),
                "updated_at": utcnow(),
            },
        )
        # The objects below reference the strategy, but the models intentionally do
        # not expose ORM relationships. Flush the parent first so SQLite foreign-key
        # enforcement does not depend on SQLAlchemy's insert ordering heuristics.
        session.flush()
        config_hash = _hash_json(
            {
                "version": item["version"],
                "thesis": item["thesis_md"],
                "metrics": item.get("metrics", {}),
            }
        )
        version = session.scalar(
            select(StrategyVersion).where(
                StrategyVersion.strategy_id == item["id"],
                StrategyVersion.version == item["version"],
            )
        )
        if version is None:
            session.add(
                StrategyVersion(
                    strategy_id=item["id"],
                    version=item["version"],
                    config_hash=config_hash,
                    config={"catalog_schema": catalog["schema_version"]},
                    frozen=True,
                    frozen_at=utcnow(),
                    active=not item.get("is_archived", False),
                )
            )
        else:
            version.config_hash = config_hash
            version.active = not item.get("is_archived", False)

        run_id = f"catalog-{item['id']}-{item['version']}"
        run = _upsert(
            session,
            ResearchRun,
            run_id,
            {
                "id": run_id,
                "strategy_id": item["id"],
                "run_type": "data_requirement" if item.get("research_status") == "paused_missing_data" else "latest_research",
                "status": item.get("research_status") or ("complete" if item["metrics"] else "planned"),
                "as_of_date": item.get("as_of_date", "2026-10-04"),
                "config_hash": config_hash,
                "summary": item["summary"],
                "artifact_path": item["spec_path"],
                "source_hash": config_hash,
                "details": {"catalog_version": catalog["schema_version"],
                            "research_status": item.get("research_status"), "pause_reason": item.get("pause_reason"),
                            "data_requirements": item.get("data_requirements", [])},
            },
        )
        session.flush()
        session.execute(delete(Metric).where(Metric.run_id == run.id))
        for name, metric in item.get("metrics", {}).items():
            session.add(
                Metric(
                    run_id=run.id,
                    scope=metric.get("scope", "overall"),
                    name=name,
                    value=metric.get("value"),
                    text_value=metric.get("text_value"),
                    unit=metric.get("unit"),
                    benchmark=metric.get("benchmark"),
                )
            )
            metric_count += 1

        session.execute(
            delete(ProgressEvent).where(
                ProgressEvent.strategy_id == item["id"],
                ProgressEvent.source == "catalog",
            )
        )
        for progress in item.get("progress", []):
            session.add(
                ProgressEvent(
                    strategy_id=item["id"],
                    stage=progress["stage"],
                    title=progress["title"],
                    detail=progress.get("detail", ""),
                    status=progress.get("status", "current"),
                    source="catalog",
                )
            )

        spec_path = settings.project_root / item["spec_path"]
        if spec_path.exists():
            content = spec_path.read_text(encoding="utf-8")
            content_hash = _hash_bytes(content.encode("utf-8"))
            report_id = f"spec-{item['id']}-{content_hash[:12]}"
            existing_reports = session.scalars(
                select(ResearchReport).where(
                    ResearchReport.strategy_id == item["id"],
                    ResearchReport.report_type == "strategy_specification",
                )
            ).all()
            for existing in existing_reports:
                if existing.id != report_id:
                    session.delete(existing)
            _upsert(
                session,
                ResearchReport,
                report_id,
                {
                    "id": report_id,
                    "strategy_id": item["id"],
                    "run_id": run.id,
                    "title": f"{item['display_name']} research protocol",
                    "report_type": "strategy_specification",
                    "as_of_date": item.get("as_of_date", "2026-10-04"),
                    "format": "markdown",
                    "content": content,
                    "artifact_path": item["spec_path"],
                    "content_hash": content_hash,
                },
            )
    _seed_settings(session)
    session.commit()
    return {"strategies": strategy_count, "metrics": metric_count}


def _upsert_metric(
    session: Session,
    run_id: str,
    name: str,
    value: float | None,
    *,
    unit: str = "number",
    scope: str = "live",
) -> None:
    metric = session.scalar(
        select(Metric).where(
            Metric.run_id == run_id,
            Metric.scope == scope,
            Metric.name == name,
        )
    )
    if metric is None:
        session.add(
            Metric(run_id=run_id, scope=scope, name=name, value=value, unit=unit)
        )
    else:
        metric.value = value
        metric.unit = unit


def ingest_auction_forward(session: Session) -> dict[str, Any]:
    paused = research_pause("csi300_opening_auction", settings.project_root)
    if paused:
        return paused
    report_path = settings.project_root / "artifacts/short_term_forward/reports/latest.json"
    manifest_path = settings.project_root / "artifacts/auction_history_tushare/minute_manifest.json"
    sync_path = settings.project_root / "artifacts/csi300_sync/latest.json"
    backfill_path = settings.project_root / "artifacts/csi300_sync/minute_backfill_status.json"
    backfill = _load_json(backfill_path) if backfill_path.exists() else {}
    result: dict[str, Any] = {"status": "missing"}
    if report_path.exists():
        report = _load_json(report_path)
        source_hash = _hash_bytes(report_path.read_bytes())
        run_id = f"auction-forward-{report['as_of_date']}"
        run = _upsert(
            session,
            ResearchRun,
            run_id,
            {
                "id": run_id,
                "strategy_id": "csi300_opening_auction",
                "run_type": "forward_observation",
                "status": "complete",
                "as_of_date": report["as_of_date"],
                "data_end": report["as_of_date"],
                "config_hash": "auction_context_v1_frozen_20260829",
                "summary": "Latest official CSI 300 opening-auction forward simulation report.",
                "artifact_path": str(report_path.relative_to(settings.project_root)),
                "source_hash": source_hash,
                "details": report,
                "finished_at": datetime.fromtimestamp(
                    report_path.stat().st_mtime, timezone.utc
                ),
            },
        )
        session.flush()
        baseline = report["strategies"].get("model_baseline", {})
        gate = report.get("evaluation_gate", {})
        for name, value, unit in (
            ("completed_cohorts", gate.get("completed_baseline_cohorts"), "count"),
            ("cumulative_return", baseline.get("cumulative_return"), "ratio"),
            ("mean_daily_return", baseline.get("mean_daily_return"), "ratio"),
            ("daily_win_rate", baseline.get("daily_win_rate"), "ratio"),
            ("daily_t_stat", baseline.get("daily_t_stat"), "number"),
        ):
            _upsert_metric(session, run.id, name, value, unit=unit, scope="forward")
        content_path = report_path.with_suffix(".md")
        content = (
            content_path.read_text(encoding="utf-8")
            if content_path.exists()
            else "```json\n" + json.dumps(report, ensure_ascii=False, indent=2) + "\n```"
        )
        report_id = f"auction-forward-report-{report['as_of_date']}"
        _upsert(
            session,
            ResearchReport,
            report_id,
            {
                "id": report_id,
                "strategy_id": "csi300_opening_auction",
                "run_id": run.id,
                "title": f"Opening auction forward report · {report['as_of_date']}",
                "report_type": "forward_observation",
                "as_of_date": report["as_of_date"],
                "format": "markdown",
                "content": content,
                "artifact_path": str(report_path.relative_to(settings.project_root)),
                "content_hash": _hash_bytes(content.encode("utf-8")),
            },
        )
        result = {
            "status": "ok",
            "as_of_date": report["as_of_date"],
            "completed_cohorts": gate.get("completed_baseline_cohorts"),
        }

    completed = 0
    remaining = 21
    if manifest_path.exists():
        manifest = _load_json(manifest_path)
        target_entries = {
            key: value
            for key, value in manifest.items()
            if "20260831_20260831" <= key <= "20260929_20260929"
            and len(set(key.split("_"))) == 1
        }
        completed = sum(
            1 for key, value in target_entries.items()
            if value.get("status") == "ok" and value.get("coverage", 0) >= 0.90
            and (manifest_path.parent / "minute_entries" / f"{key}.csv.gz").exists()
        )
        remaining = 21 - completed
        _upsert(
            session,
            DataSourceStatus,
            "tushare-auction-minute-backfill",
            {
                "id": "tushare-auction-minute-backfill",
                "provider": "Tushare stk_mins",
                "node": "darwen-server",
                "status": "complete" if remaining == 0 else "backfilling",
                "data_date": "2026-09-29" if remaining == 0 else None,
                "checked_at": utcnow(),
                "details": {**backfill, "completed": completed, "total": 21, "remaining": remaining},
            },
        )
        _upsert(
            session,
            JobStatus,
            "auction-minute-backfill",
            {
                "id": "auction-minute-backfill",
                "display_name": "Opening auction 09:31 historical minute backfill",
                "status": "complete" if remaining == 0 else backfill.get("status", "running"),
                "last_finished_at": datetime.fromtimestamp(
                    manifest_path.stat().st_mtime, timezone.utc
                ),
                "message": f"{completed}/21 complete,  {remaining}  dates remaining. Backfill at 11:30 and 12:35, up to twice daily.",
                "details": {**backfill, "completed": completed, "remaining": remaining},
            },
        )
    frozen_path = manifest_path.parent / "execution_backtest_20260929_frozen.json"
    if remaining == 0 and frozen_path.exists():
        frozen = _load_json(frozen_path)
        run_id = "auction-september-frozen-prospective"
        _upsert(session, ResearchRun, run_id, {
            "id": run_id, "strategy_id": "csi300_opening_auction", "run_type": "frozen_prospective",
            "status": "complete", "as_of_date": "2026-09-29", "data_start": frozen["data_start"],
            "data_end": frozen["data_end"], "config_hash": "auction_context_v1_frozen_20260829",
            "source_hash": _hash_bytes(frozen_path.read_bytes()), "summary": "Frozen evaluation after all 21 minute-label windows were completed. Excluded from retrospective parameter selection.",
            "artifact_path": str(frozen_path.relative_to(settings.project_root)), "details": frozen,
        })
        session.flush()
        markdown = frozen_path.with_suffix(".md")
        content = markdown.read_text(encoding="utf-8") if markdown.exists() else json.dumps(frozen, ensure_ascii=False, indent=2)
        _upsert(session, ResearchReport, run_id + "-report", {
            "id": run_id + "-report", "strategy_id": "csi300_opening_auction", "run_id": run_id,
            "title": "September opening auction frozen evaluation", "report_type": "frozen_prospective", "as_of_date": "2026-09-29",
            "format": "markdown", "content": content, "content_hash": _hash_bytes(content.encode()),
            "artifact_path": str(frozen_path.relative_to(settings.project_root)),
        })
    if sync_path.exists():
        sync = _load_json(sync_path)
        _upsert(
            session,
            JobStatus,
            "csi300-artifact-sync",
            {
                "id": "csi300-artifact-sync",
                "display_name": "Darwen → Deepstock opening auction sync",
                "status": sync.get("status", "unknown"),
                "last_finished_at": datetime.fromisoformat(sync["completed_at_utc"]),
                "message": "Consistent SQLite backup and incremental file sync",
                "details": sync,
            },
        )
    session.commit()
    return {**result, "minute_completed": completed, "minute_remaining": remaining}


def ingest_defensive_observation(session: Session) -> dict[str, Any]:
    bundle_path = settings.project_root / "artifacts/defensive_node/latest.json"
    if bundle_path.exists():
        result = ingest_defensive_bundle(session, _load_json(bundle_path))
        session.commit()
        return result
    plan_path = settings.project_root / "artifacts/paper/defensive-etf/latest.json"
    observations_path = (
        settings.project_root / "artifacts/paper/defensive-etf/observations.jsonl"
    )
    if not plan_path.exists():
        return {"status": "missing"}
    plan = _load_json(plan_path)
    observations = []
    if observations_path.exists():
        observations = [
            json.loads(line)
            for line in observations_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    unique_sessions = len({row.get("plan_id") for row in observations if row.get("plan_id")})
    data_date = str(plan.get("data_date", "")) or None
    _upsert(
        session,
        DataSourceStatus,
        "defensive-etf-observation",
        {
            "id": "defensive-etf-observation",
            "provider": "Norgate Data",
            "node": "DESKTOP-ORNLESD",
            "status": "shadow_observation",
            "data_date": data_date,
            "checked_at": utcnow(),
            "details": {
                "plan_id": plan.get("plan_id"),
                "plan_status": plan.get("status"),
                "shadow_sessions": unique_sessions,
            },
        },
    )
    _upsert(
        session,
        JobStatus,
        "defensive-etf-observation",
        {
            "id": "defensive-etf-observation",
            "display_name": "Daily Defensive ETF shadow observation",
            "status": "ok",
            "last_finished_at": datetime.fromtimestamp(plan_path.stat().st_mtime, timezone.utc),
            "message": f"Data date  {data_date} · Shadow sessions  {unique_sessions}",
            "details": {"data_date": data_date, "shadow_sessions": unique_sessions},
        },
    )
    session.commit()
    return {"status": "ok", "data_date": data_date, "shadow_sessions": unique_sessions}


def ingest_defensive_bundle(session: Session, bundle: dict[str, Any]) -> dict[str, Any]:
    validate_bundle(bundle)
    snapshot, summary, plan = (bundle[key] for key in ("snapshot", "summary", "plan"))
    assessment = evaluate_snapshot(snapshot, load_registry(settings.project_root / "config/strategy_registry.json"))
    captured = datetime.fromisoformat(bundle["captured_at_utc"])
    data_date = snapshot["data_date"]
    run_id = f"defensive-observation-{snapshot['as_of_date']}-{snapshot['config_hash'][:8]}"
    run = _upsert(session, ResearchRun, run_id, {
        "id": run_id, "strategy_id": "adaptive_defensive_etf", "run_type": "shadow_observation",
        "status": "complete", "as_of_date": snapshot["as_of_date"],
        "data_start": summary["start"], "data_end": data_date,
        "config_hash": snapshot["config_hash"], "source_hash": _hash_json(bundle),
        "summary": f"Frozen settings verified. Data through  {data_date} · Valid observations:  {snapshot['shadow_sessions']} . Continue shadow observation.",
        "artifact_path": "artifacts/defensive_node/latest.json", "finished_at": captured,
        "details": {"snapshot": snapshot, "assessment": assessment, "target_weights": plan["target_weights"],
                    "data_versions": summary.get("data_versions", []),
                    "annualization": {"value": summary["annualized_return"], "scope": "full_history", "sessions": summary.get("trading_days"),
                                      "data_start": summary.get("start"), "data_end": summary.get("end"), "short_sample": summary.get("trading_days", 252) < 252,
                                      "source": "validated_node_daily_report", "cost_basis": "Frozen Defensive ETF setup, using continuous equity after costs"}},
    })
    session.flush()
    for name in ("total_return", "annualized_return", "sharpe_ratio", "maximum_drawdown", "total_transaction_cost", "benchmark_total_return"):
        _upsert_metric(session, run.id, name, summary[name], scope="full_history", unit="number" if name == "sharpe_ratio" else "ratio")
    for name in ("rolling_oos_sharpe", "rolling_oos_max_drawdown", "annualized_turnover", "walk_forward_windows", "negative_walk_forward_windows", "shadow_sessions", "shadow_observation_calendar_days"):
        _upsert_metric(session, run.id, name, snapshot[name], scope="governance", unit="ratio" if name == "rolling_oos_max_drawdown" else "number")
    message = f"Data date  {data_date} · Valid shadow sessions  {snapshot['shadow_sessions']} over  {snapshot['shadow_observation_calendar_days']}  days"
    _upsert(session, JobStatus, "defensive-etf-observation", {
        "id": "defensive-etf-observation", "display_name": "Daily Defensive ETF shadow observation",
        "status": "ok", "last_finished_at": captured, "message": message,
        "details": {**snapshot, "assessment": assessment},
    })
    _upsert(session, DataSourceStatus, "defensive-etf-observation", {
        "id": "defensive-etf-observation", "provider": "Norgate Data", "node": "DESKTOP-ORNLESD",
        "status": "shadow_observation", "data_date": data_date, "checked_at": captured,
        "details": {**snapshot, "plan_id": plan["plan_id"]},
    })
    _upsert(session, ProgressEvent, "defensive-node-observation", {
        "id": "defensive-node-observation", "strategy_id": "adaptive_defensive_etf",
        "stage": "shadow", "title": "Latest observation on the quantitative computer", "detail": message,
        "status": "current", "source": "quant-computer", "occurred_at": captured,
    })
    failed = [key for key, passed in assessment["checks"].items() if not passed]
    content = (
        f"# Defensive ETF daily report with frozen parameters\n\nEvaluation date: {snapshot['as_of_date']} · Data through: {data_date}.\n\n"
        f"Parameters: 252-day momentum, 200-day trend and market filter, top two, 20% position cap, and 5 bps costs.\n\n"
        f"Full history: {summary['start']} — {data_date} · Annualized return  {summary['annualized_return']:.2%}, "
        f"Sharpe {summary['sharpe_ratio']:.2f} · Maximum drawdown  {summary['maximum_drawdown']:.2%}.\n\n"
        f"Last 252 sessions · Sharpe  {snapshot['rolling_oos_sharpe']:.2f} · Drawdown  {snapshot['rolling_oos_max_drawdown']:.2%}.\n\n"
        f"Walk-forward: {snapshot['walk_forward_windows']}  windows, {snapshot['negative_walk_forward_windows']}  with negative returns.\n\n"
        f"Valid observations:  {snapshot['shadow_sessions']}  over {snapshot['shadow_observation_calendar_days']}  calendar days.\n\n"
        f"Failed checks: {', '.join(failed) or 'None'}. Orders are disabled.\n\n"
        "This report corrects the discrepancy between a former default backtest and the frozen settings. Prior governance decisions are retained. The metrics reflect the latest verified evaluation.\n"
    )
    _upsert(session, ResearchReport, f"{run_id}-report", {
        "id": f"{run_id}-report", "strategy_id": "adaptive_defensive_etf", "run_id": run.id,
        "title": f"Defensive ETF frozen-parameter daily report · {snapshot['as_of_date']}", "report_type": "shadow_observation",
        "as_of_date": snapshot["as_of_date"], "format": "markdown", "content": content,
        "artifact_path": "artifacts/defensive_node/latest.json", "content_hash": _hash_bytes(content.encode()),
    })
    return {"status": "ok", "data_date": data_date, "shadow_sessions": snapshot["shadow_sessions"], "run_id": run.id}


def ingest_tail_momentum(session: Session) -> dict[str, Any]:
    """Publish the preregistered primary case, not the best-performing candidate."""
    paused = research_pause("cn_etf_tail_momentum", settings.project_root)
    if paused:
        return paused  # Keep prior evidence; never generate/import new research while paused.
    relative = Path("artifacts/research/cn-etf-tail-momentum/latest/research.json")
    path = settings.project_root / relative
    if not path.exists():
        return {"status": "missing"}
    report = _load_json(path)
    strategy_id = "cn_etf_tail_momentum"
    if report.get("strategy_id") != strategy_id or report.get("execution_status") != "research_only_no_orders":
        raise ValueError("Independent tail-momentum report identity/status mismatch")
    if report.get("status") not in {"complete", "blocked_data"}:
        raise ValueError("Unsupported tail-momentum report status")
    captured = datetime.fromisoformat(report["recorded_at_utc"])
    source_hash = _hash_bytes(path.read_bytes())
    run_id = f"tail-{report['as_of_date']}-{source_hash[:12]}"
    blocked = report["status"] == "blocked_data"
    pilot = report.get("evidence_stage") == "short_sample_pilot_not_validated"
    message = (f"Data blocked: {report['reason']}" if blocked else
               f"{report['data_start']} — {report['data_end']}, {report['sessions']} sessions. Fixed primary path and 10 bp costs. Candidate selection remains preregistered."
               + ("Short-sample diagnostic only. Strategy validation is pending." if pilot else "Historical diagnostic only. Prospective trading evidence is pending."))
    primary = None
    if not blocked:
        expected = {(p, c) for p in ("r6_next_open", "r6_next_close", "r6_r7_next_open")
                    for c in ("primary_10bp", "stress_6bp", "stress_20bp", "video_1bp_idealized")}
        if len(report["cases"]) != 12 or {(c["path"], c["cost_case"]) for c in report["cases"]} != expected:
            raise ValueError("All twelve fixed tail-momentum cases must be retained")
        primary = next(c for c in report["cases"] if c["path"] == "r6_next_open" and c["cost_case"] == "primary_10bp")
    _upsert(session, ResearchRun, run_id, {
        "id": run_id, "strategy_id": strategy_id,
        "run_type": "tail_momentum_data_blocked" if blocked else "tail_momentum_pilot" if pilot else "tail_momentum_diagnostic",
        "status": report["status"], "as_of_date": report["as_of_date"],
        "data_start": report.get("data_start"), "data_end": report.get("data_end"),
        "config_hash": report["config_hash"], "source_hash": source_hash,
        "summary": message, "artifact_path": str(relative), "finished_at": captured, "details": report,
    })
    session.flush()
    # Never inherit catalogue/video performance when market input is blocked.
    session.execute(delete(Metric).where(Metric.run_id == run_id))
    if primary:
        s = primary["summary"]
        scope = "short_sample_pilot" if pilot else "historical_diagnostic"
        for name in ("total_return", "maximum_drawdown", "average_exposure"):
            _upsert_metric(session, run_id, name, s[name], scope=scope, unit="ratio")
        _upsert_metric(session, run_id, "matched_window_return", primary["matched_benchmark"]["total_return"], scope=scope, unit="ratio")
        for name in ("commission_cny", "slippage_cny"):
            _upsert_metric(session, run_id, name, s[name], scope=scope, unit="CNY")
        for name, value in {"trading_days": report["sessions"], "completed_trades": s["completed_trades"],
                            "walk_forward_windows": len(primary["walk_forward"]), "unclosed_shares": s["unclosed_shares"]}.items():
            _upsert_metric(session, run_id, name, value, scope=scope, unit="count")
        # Short samples are shown as actual period returns, not exaggerated annualisation.
        if not pilot:
            for name in ("annualized_return", "sharpe_ratio"):
                _upsert_metric(session, run_id, name, s[name], scope=scope, unit="ratio" if name == "annualized_return" else "number")
    markdown = path.with_name("report.md")
    content = markdown.read_text(encoding="utf-8")
    _upsert(session, ResearchReport, run_id + "-report", {
        "id": run_id + "-report", "strategy_id": strategy_id, "run_id": run_id,
        "title": f"ETF Afternoon Momentum · {'Data blocked' if blocked else 'Short-sample pilot' if pilot else 'Fixed historical diagnostic'} · {report['as_of_date']}",
        "report_type": "tail_momentum_research", "as_of_date": report["as_of_date"],
        "format": "markdown", "content": content, "artifact_path": str(markdown.relative_to(settings.project_root)),
        "content_hash": _hash_bytes(content.encode()),
    })
    strategy = session.get(Strategy, strategy_id)
    if strategy is not None:
        strategy.status = "Research blocked by data" if blocked else "Short-sample pilot · Longer history pending" if pilot else "Fixed historical diagnostic"
        strategy.live_eligible = False
    _upsert(session, ProgressEvent, "tail-latest-research", {
        "id": "tail-latest-research", "strategy_id": strategy_id, "stage": "backtest",
        "title": "Latest independent strategy research", "detail": message, "status": "blocked" if blocked else "current",
        "source": "tail-momentum-research", "occurred_at": captured,
    })
    _upsert(session, DataSourceStatus, "cn-etf-tail-minutes", {
        "id": "cn-etf-tail-minutes", "provider": report.get("input_manifest", {}).get("provider", report.get("access", {}).get("provider", "ETF minute data")),
        "node": "deepstock-server", "status": "blocked" if blocked else "pilot_price_only" if pilot else "historical_diagnostic",
        "data_date": report.get("data_end"), "checked_at": captured,
        "details": report.get("input_manifest", report.get("access", {})),
    })
    session.commit()
    return {"status": report["status"], "run_id": run_id, "sessions": report.get("sessions", 0)}


def ingest_all(session: Session) -> dict[str, Any]:
    from deepstock.web.evidence_notices import ingest_evidence_notices
    from deepstock.web.data_catalog import ingest_datasets
    from deepstock.web.reclean_runs import ingest_reclean_runs
    from deepstock.web.granville_stock_runs import ingest_granville_stock_runs
    from deepstock.web.granville_optimization_runs import ingest_granville_optimization_runs
    from deepstock.web.granville_audit_reports import ingest_granville_audit_reports
    catalog = ingest_catalog(session)
    reruns = ingest_reclean_runs(session, settings.project_root)
    return {
        "catalog": catalog,
        "auction": ingest_auction_forward(session),
        "defensive": ingest_defensive_observation(session),
        "tail_momentum": ingest_tail_momentum(session),
        "reclean": reruns,
        "granville_stocks": ingest_granville_stock_runs(session, settings.project_root),
        "granville_optimization": ingest_granville_optimization_runs(session, settings.project_root),
        "granville_sizing": ingest_granville_stock_runs(session, settings.project_root, subdirectory="granville-stock-sizing", sizing=True),
        "granville_audits": ingest_granville_audit_reports(session, settings.project_root),
        "evidence_notices": ingest_evidence_notices(session, settings.project_root),
        "datasets": ingest_datasets(session, settings.project_root),
    }
