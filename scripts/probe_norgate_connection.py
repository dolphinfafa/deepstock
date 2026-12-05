"""Read-only Windows Norgate probe for the scheduled mail digest."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import subprocess
import sys

from deepstock.norgate_health import MARKER, ProviderResult, read_provider_result


def query_provider() -> ProviderResult:
    try:
        import exchange_calendars as xcals
        import pandas as pd

        now = datetime.now(timezone.utc)
        start = now.date() - timedelta(days=14)
        calendar = xcals.get_calendar("XNYS", start=start.isoformat(), end=now.date().isoformat())
        expected = next(session.date() for session in reversed(calendar.sessions)
                        if calendar.session_close(session) < pd.Timestamp(now))

        import norgatedata as n

        frame = pd.DataFrame(n.price_timeseries(
            "SPY", stock_price_adjustment_setting=n.StockPriceAdjustmentType.TOTALRETURN,
            padding_setting=n.PaddingType.NONE, start_date=start.isoformat(), end_date=expected.isoformat(),
        ))
        if frame.empty or "Date" not in frame:
            return ProviderResult(status="no_quotes", expected_date=expected)
        latest = pd.to_datetime(frame["Date"], errors="raise").max().date()
        if latest > expected:
            return ProviderResult(status="sdk_error", expected_date=expected)
        return ProviderResult(status="connected" if latest == expected else "stale",
                              expected_date=expected, latest_date=latest)
    except SystemExit:
        return ProviderResult(status="sdk_exit")
    except Exception:
        return ProviderResult(status="sdk_error")


def run_probe() -> ProviderResult:
    # The SDK can exit or hang before returning a result. Isolate it in a
    # bounded child process so the parent always emits a truthful status.
    try:
        child = subprocess.run([sys.executable, "-u", "-m", "scripts.probe_norgate_connection", "--worker"],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=25,
                               stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return ProviderResult(status="sdk_timeout")
    except OSError:
        return ProviderResult(status="sdk_error")
    if child.returncode:
        return ProviderResult(status="sdk_error")
    try:
        return read_provider_result(child.stdout)
    except ValueError:
        return ProviderResult(status="sdk_exit")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    result = query_provider() if args.worker else run_probe()
    print(MARKER + result.model_dump_json(), flush=True)


if __name__ == "__main__":
    main()
