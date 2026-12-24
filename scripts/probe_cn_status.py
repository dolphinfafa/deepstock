"""One-time QMT comparison of fixed development coverage exceptions. No broker or signals."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path

from deepstock.data.qmt_runtime import capture, verify_receipt
from deepstock.data.qmt_status import CASES_SHA256, check_cases, summarize
from deepstock.data.store import DataQualityError, ROOT, digest


def prepare():
    """Only public code/date queries with anonymous cohort labels leave the input host."""
    import numpy as np
    from deepstock.data.cn_panel import Archive, DAILY, Request
    from deepstock.research.portfolio.adapters.cn import _join, exchange_symbol, normalize_session
    from scripts.capture_cn_panel_inputs import ANCHORS, DEFAULT, reference
    from scripts.report_cn_panel_admission import verified_manifests

    archive = Archive(DEFAULT)
    days, names, refs = reference(archive, "development")
    versions, pins = verified_manifests(DEFAULT, "development", ["anchors"], days, names, refs)
    if pins["anchors"]["versions_sha256"] != "2d4fb6754b991a81a762d115283ae7cf66f621d5deaa6ea3ec5175de245a9fd1":
        raise DataQualityError("Changed development anchor archive")
    symbols = [r["ts_code"] for r in names]
    cases = {}
    for day in ANCHORS:
        active = np.array([r["list_date"] <= day < (r["delist_date"] or "99991231") for r in names])
        data = {}
        for api in DAILY:
            request = Request(api, {"trade_date": day})
            data[api], version = archive.read(request)
            if version != versions[request.key]:
                raise DataQualityError("Unexpected development anchor version")
        _, counts = normalize_session(day, symbols, active, data)
        indexed, halts = _join(day, data, set(symbols), Counter())
        quotes = set(indexed["daily"])
        flagged = {s for s, rows in halts.items()
                   if any(r["suspend_type"] == "S" and not r.get("suspend_timing") for r in rows)
                   and not any(r["suspend_type"] == "R" for r in rows)}
        alive = set(np.array(symbols)[active].tolist())
        group_a = sorted(exchange_symbol(s, day) for s in alive - quotes - flagged)
        group_b = sorted(exchange_symbol(s, day) for s in alive & quotes & flagged)
        if len(group_a) != counts["unexplained_absence"] or len(group_b) != counts["halt_quote_conflict"]:
            raise DataQualityError("Status sample disagrees with anchor audit")
        cases[day] = {"a": group_a, "b": group_b, "reference": ["000001.SZ", "600000.SH", "600599.SH"]}
    check_cases(cases)
    return cases


def report(run, result, cases):
    if (result.get("status") != "complete" or result.get("local_port_released") is not True
            or result.get("worker_returncode") != 1):
        raise DataQualityError("QMT status comparison did not finish with supervised cleanup")
    receipt = verify_receipt(run, digest(run / "request.json"))
    if receipt != result["receipt"] or receipt.get("strategy_input_approved") is not False:
        raise DataQualityError("QMT status receipt mismatch")
    evidence = run / "status-evidence.json"
    summary = summarize(cases, json.loads(evidence.read_bytes()))
    if [op["result"] for op in receipt["operations"] if op["name"] == "status_coverage"] != [summary]:
        raise DataQualityError("QMT comparison cannot be reproduced from saved evidence")
    return {**summary, "run": run.name, "finished": receipt["finished_at_utc"],
            "evidence_sha256": digest(evidence), "sample_sha256": CASES_SHA256, "local_port_released": True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--prepare", type=Path, help="Write the frozen query on the Tushare host")
    actions.add_argument("--probe", type=Path, help="Read the exact query on Windows and probe once")
    args = parser.parse_args(argv)
    if args.prepare:
        cases = prepare()
        body = json.dumps(cases, sort_keys=True, separators=(",", ":")).encode()
        with args.prepare.open("xb") as output:
            output.write(body)
        print(json.dumps({"sample_sha256": digest(args.prepare), "symbols": len(check_cases(cases))}))
        return 0
    if digest(args.probe) != CASES_SHA256:
        raise DataQualityError("Unexpected QMT status sample file")
    cases = json.loads(args.probe.read_bytes())
    run, result = capture(ROOT, check_cases(cases), date(2020, 12, 31), status_cases=cases, timeout=240)
    print(json.dumps({"run": run.name, "status": result["status"],
                      "port_released": result.get("local_port_released")}), flush=True)
    print(json.dumps(report(run, result, cases)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
