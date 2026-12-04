"""Poll the Nasdaq Trader trade-halt RSS feed at most once per minute.

Research-only halt and resumption logs for us_sec_event_shadow_v1 milestone 1.
Without DEEPSTOCK_NASDAQ_HALTS_LIVE_ENABLED=true the command records a
blocked_not_enabled poll and makes no request.

    python -m scripts.collect_nasdaq_halts --once
    python -m scripts.collect_nasdaq_halts --loop --until-et 20:05
    python -m scripts.collect_nasdaq_halts --status
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, time as clock, timezone
from pathlib import Path

from deepstock.data import nasdaq_halts as halts

WINDOW = (clock(3, 55), clock(20, 5))
INTERVAL_SECONDS = 60.0
EXIT_CODES = {"ok": 0, "partial": 0, "outside_window": 0, "skipped_locked": 0, "rate_limited": 0,
              "stale": 0, "blocked_not_enabled": 2}


def emit(payload: dict) -> None:
    print(json.dumps(payload, sort_keys=True, default=str, separators=(",", ":")), flush=True)


def in_window(now: datetime) -> bool:
    local = now.astimezone(halts.NEW_YORK)
    return halts.is_xnys_session(local.date()) and WINDOW[0] <= local.time() <= WINDOW[1]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--once", action="store_true")
    mode.add_argument("--loop", action="store_true")
    mode.add_argument("--status", action="store_true")
    parser.add_argument("--until-et", type=lambda v: datetime.strptime(v, "%H:%M").time(), default=WINDOW[1])
    parser.add_argument("--root", type=Path, default=halts.DEFAULT_ROOT)
    return parser


def run_loop(poller: halts.HaltCollector, connection, until_et, now, sleep, max_cycles=None) -> dict:
    started = now()
    if not in_window(started):
        return {"collector": "nasdaq_halts", "status": "outside_window", "requests": 0}
    run_id = halts.new_run_id()
    halts.start_run(connection, run_id, started)
    end = datetime.combine(started.astimezone(halts.NEW_YORK).date(), min(until_et, WINDOW[1]), halts.NEW_YORK)
    statuses: dict[str, int] = {}
    versions, new_rows, cycles = [], 0, 0
    while True:
        tick = now()
        if tick > end or not in_window(tick):
            break
        result = poller.poll(run_id)
        cycles += 1
        statuses[result["status"]] = statuses.get(result["status"], 0) + 1
        if result.get("capture_version"):
            versions.append(result["capture_version"])
        new_rows += result.get("new_halts", 0) + result.get("new_resumptions", 0)
        if result["status"] == "blocked_not_enabled" or (max_cycles is not None and cycles >= max_cycles):
            break
        sleep(max(0.0, INTERVAL_SECONDS - (now() - tick).total_seconds()))
    finished = now()
    reached = finished >= end or finished.astimezone(halts.NEW_YORK).time() >= WINDOW[1]
    failures = sum(n for status, n in statuses.items() if status not in ("ok", "rate_limited"))
    status = "ok" if not failures else "partial"
    halts.finish_run(connection, run_id, finished, status, requests=poller.requests, new_rows=new_rows,
                     error=None if not failures else json.dumps(statuses), versions=versions,
                     window=(started.astimezone(halts.NEW_YORK).isoformat(), finished.astimezone(halts.NEW_YORK).isoformat()),
                     completed_window=reached)
    return {"collector": "nasdaq_halts", "run_id": run_id, "status": status, "cycles": cycles,
            "requests": poller.requests, "poll_statuses": statuses, "new_rows": new_rows, "completed_window": reached}


def main(argv=None, *, http=None, now=None, sleep=time.sleep, env=None, capture=None, max_cycles=None) -> int:
    from deepstock.strategies.cn.auction.forward import _command_lock

    args = build_parser().parse_args(argv)
    now = now or (lambda: datetime.now(timezone.utc))
    connection = halts.open_halt_store(args.root)
    try:
        if args.status:
            emit({"status": "ok", "collector": "nasdaq_halts", "summary": halts.run_summary(connection)})
            return 0
        with _command_lock(args.root, "nasdaq-halts") as acquired:
            if not acquired:
                emit({"status": "skipped_locked", "collector": "nasdaq_halts"})
                return 0
            if env is None:
                import deepstock.web.config  # noqa: F401  (loads the node-local .env into the environment)
            kwargs = {"env": env, "http": http, "now": now}
            if capture is not None:
                kwargs["capture"] = capture
            poller = halts.HaltCollector(connection, **kwargs)
            enabled, reason = poller.enabled()
            if not enabled:
                result = poller.poll()
                result.update(collector="nasdaq_halts", requests=0)
            elif args.once:
                result = {"collector": "nasdaq_halts", **poller.poll()}
            else:
                result = run_loop(poller, connection, args.until_et, now, sleep, max_cycles)
        emit(result)
        return EXIT_CODES.get(result.get("status"), 1)
    finally:
        connection.close()


if __name__ == "__main__":
    sys.exit(main())
