"""Export SPY and SPDR sector ETF benchmarks (raw + TOTALRETURN, unpadded) for the SEC event study.

Windows Norgate node only; the output stays there (licensed data). Writes the
same per-symbol layout as the stock inventory (``prices/<symbol>.csv.gz``) so
``scripts.run_sec_event_study --benchmarks`` can read it. SPY is required; a
sector ETF that fails is recorded and makes the manifest incomplete.

    python -m scripts.export_norgate_benchmarks --start 2013-01-02 --end 2026-12-07 ^
        --output-dir artifacts/research/us_sec_event_history/benchmarks-20261207
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

import pandas as pd

from scripts.download_norgate_stock_ohlc_inventory import stock_frame

SYMBOLS = ("SPY", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "XLRE", "XLC")


def export(output: Path, start: str, end: str, fetch=None, symbols=SYMBOLS) -> dict:
    """``fetch(symbol, mode)`` returns a Norgate-style frame; mode is 'NONE' or 'TOTALRETURN'."""
    if fetch is None:
        import norgatedata as n

        def fetch(symbol, mode):
            return pd.DataFrame(n.price_timeseries(
                symbol, stock_price_adjustment_setting=getattr(n.StockPriceAdjustmentType, mode),
                padding_setting=n.PaddingType.NONE, start_date=start, end_date=end))
    output.mkdir(parents=True, exist_ok=False)
    records, failures = [], []
    for symbol in symbols:
        try:
            bars = stock_frame(fetch(symbol, "NONE"), fetch(symbol, "TOTALRETURN"), symbol)
            path = output / "prices" / f"{symbol}.csv.gz"
            path.parent.mkdir(parents=True, exist_ok=True)
            bars.to_csv(path, index=False, compression={"method": "gzip", "mtime": 0})
            records.append({"symbol": symbol, "rows": int(len(bars)), "first_date": str(bars["date"].min().date()),
                            "last_date": str(bars["date"].max().date()),
                            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        except Exception as error:  # recorded, never silently dropped
            failures.append({"symbol": symbol, "error": str(error)[:250]})
    manifest = {"provider": "Norgate", "restricted": True, "start": start, "end": end,
                "adjustment": "raw_NONE_and_TOTALRETURN", "padding": "NONE", "records": records, "failures": failures,
                "spy_ok": any(r["symbol"] == "SPY" for r in records), "complete": not failures,
                "written_at_utc": datetime.now(timezone.utc).isoformat()}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--start", default="2013-01-02")
    parser.add_argument("--end", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    manifest = export(args.output_dir, args.start, args.end)
    print(json.dumps({k: v for k, v in manifest.items() if k != "records"}))
    if not manifest["spy_ok"]:
        return 4
    return 0 if manifest["complete"] else 5


if __name__ == "__main__":
    sys.exit(main())
