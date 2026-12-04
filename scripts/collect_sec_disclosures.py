"""Collect SEC 8-K observations, headers and daily-index reconciliation.

Research-only event logs for us_sec_event_shadow_v1 milestone 1. No prices,
signals or orders. Without DEEPSTOCK_SEC_USER_AGENT and
DEEPSTOCK_SEC_LIVE_ENABLED=true the command records a blocked_not_enabled run
and makes no request.

    python -m scripts.collect_sec_disclosures --once
    python -m scripts.collect_sec_disclosures --loop --until-et 22:05
    python -m scripts.collect_sec_disclosures --reconcile-daily-index 2026-12-04
    python -m scripts.collect_sec_disclosures --status
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from deepstock.data.disclosure_store import DEFAULT_ROOT, open_disclosure_store
from deepstock.data.sec_edgar import SecClient
from deepstock.strategies.us.sec_events import collector, sessions

MAX_OUTPUT_BYTES = 16 * 1024
EXIT_CODES = {"ok": 0, "partial": 0, "outside_window": 0, "skipped_locked": 0, "blocked_not_enabled": 2}


def emit(payload: dict) -> None:
    text = json.dumps(payload, sort_keys=True, default=str, separators=(",", ":"))
    if len(text.encode("utf-8")) > MAX_OUTPUT_BYTES:
        text = json.dumps({"status": payload.get("status"), "truncated": True}, separators=(",", ":"))
    print(text, flush=True)


def parse_until(value: str):
    return datetime.strptime(value, "%H:%M").time()


def reconcile_day(value: str):
    return value if value == "previous" else date.fromisoformat(value)


def previous_edgar_day(now: datetime) -> date:
    day = now.astimezone(sessions.NEW_YORK).date() - timedelta(days=1)
    while not sessions.is_edgar_business_day(day):
        day -= timedelta(days=1)
    return day


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--once", action="store_true")
    mode.add_argument("--loop", action="store_true")
    mode.add_argument("--reconcile-daily-index", type=reconcile_day, metavar="YYYY-MM-DD|previous",
                      help="Daily form index date, or 'previous' for the prior EDGAR business day (New York)")
    mode.add_argument("--status", action="store_true")
    parser.add_argument("--until-et", type=parse_until, default=parse_until("22:05"))
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    return parser


def main(argv=None, *, client: SecClient | None = None, now=None, sleep=time.sleep, max_cycles=None) -> int:
    from deepstock.strategies.cn.auction.forward import _command_lock

    args = build_parser().parse_args(argv)
    now = now or (lambda: datetime.now(timezone.utc))
    connection = open_disclosure_store(args.root)
    try:
        if args.status:
            emit({"status": "ok", "collector": "sec", "summary": collector.status_summary(connection)})
            return 0
        with _command_lock(args.root, "sec-collector") as acquired:
            if not acquired:
                emit({"status": "skipped_locked", "collector": "sec"})
                return 0
            if client is None:
                import deepstock.web.config  # noqa: F401  (loads the node-local .env into the environment)
                client = SecClient(now=now)
            if args.once:
                result = collector.run_cycle(client, connection, now=now)
            elif args.loop:
                result = collector.run_loop(client, connection, until_et=args.until_et, now=now, sleep=sleep,
                                            max_cycles=max_cycles)
            else:
                day = args.reconcile_daily_index
                day = previous_edgar_day(now()) if day == "previous" else day
                result = collector.reconcile_daily_index(client, connection, day, now=now)
                result["status"] = {"ok": "ok", "partial": "partial"}.get(result.get("status"), result.get("status"))
        emit(result)
        return EXIT_CODES.get(result.get("status"), 1)
    finally:
        connection.close()


if __name__ == "__main__":
    sys.exit(main())
