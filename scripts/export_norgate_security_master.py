"""Export Norgate security names and quote lifetimes for the SEC crosswalk (Windows only).

Reads the symbols of a registered membership capture (for example the
``S&P 500 Current & Past`` effective-membership capture) and writes one row
per symbol: symbol, security_name, assetid, first_quote, last_quote. Names are
identifiers, not prices; the CSV stays on the quantitative computer with the
other licensed exports.

    python -m scripts.export_norgate_security_master --membership-capture <dir> --output <csv>
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from deepstock.data.store import DataStore


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--membership-capture", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.output.exists():
        raise SystemExit("Output exists; choose a new path (exports are immutable)")
    import norgatedata as n
    from scripts.download_norgate_membership import load_capture
    _, manifest, version = load_capture(args.membership_capture, evidence_only=True)
    rows, failures = [], []
    for record in manifest["records"]:
        symbol = record["symbol"]
        try:
            rows.append({"symbol": symbol, "security_name": n.security_name(symbol), "assetid": n.assetid(symbol),
                         "first_quote": pd.Timestamp(n.first_quoted_date(symbol)).date().isoformat(),
                         "last_quote": pd.Timestamp(n.last_quoted_date(symbol)).date().isoformat()})
        except Exception as error:  # Norgate can reject individual symbols; record, never drop silently.
            failures.append({"symbol": symbol, "error": str(error)[:200]})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(args.output, index=False)
    registered = DataStore().import_file(args.output, {
        "market": "US", "provider": "Norgate", "restricted": True, "origin": "derived_provider_export",
        "kind": "security_master", "upstream_versions": [version]})
    print(json.dumps({"symbols": len(rows), "failures": failures[:20], "failure_count": len(failures),
                      "membership_capture_version": version, "version": registered["id"]}, default=str))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
