"""Check just three earlier pairs under the existing closing-auction entitlement, offline by default."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import httpx

from scripts.capture_cn_turnover_auction import (
    API, COLUMNS, DEFAULT, SAFETY, DataStore, Request, Transport, _command_lock, evidence, load_env_value,
    pairing, pin, require, write_json,
)
from scripts.report_cn_turnover_controls import REPEAT

FIVE = "f696e7a662430a9083a28c6c2b22c14982379b9413409d173e795755a2252668"
THREE = "66318cc955c107bd597d62df5e92f919e458c6ee3998ca6d996e2fd521bc3591"
TARGET = "cn-earlier-auction-20261227"
DATES = {"20130715": "SZ", "20141225": "SZ", "20190520": "SH"}


def available(day, code):
    return (code.endswith(".SZ") and day >= "20060701") or (code.endswith(".SH") and day >= "20180820")


def sample(pairs):
    rows = [r for r in pairs if r[0] < "20200101" and r[2] not in REPEAT
            and r[1] in ("rate", "both", "capitalization")]
    chosen = [r for r in rows if available(r[0], r[2])]
    require(pin(rows) == FIVE and pin(chosen) == THREE and
            all(c != p and c[-2:] == p[-2:] for _, _, c, p in rows), "Different cases or controls")
    return rows, chosen


class Earlier(Request):
    @property
    def body(self):
        require(self.api == API and set(self.params) == {"trade_date", "ts_code"} and
                DATES.get(self.params["trade_date"]) == self.params["ts_code"][-2:], "Unexpected dated request")
        return dict(api_name=API, params=self.params, fields=",".join(COLUMNS))


class Once:
    """Disallow transport retries. The original transport still enforces throttling and credential handling."""
    def __init__(self):
        self.pending = False

    def authorize(self, request):
        require(self.pending and request.method == "POST" and str(request.url) == "https://api.tushare.pro",
                "No extra or redirected request")
        self.pending = False


def collect(base, *, first=False, fetch=False):
    pairs, _ = pairing(base)
    _, selected = sample(pairs)
    requests = [Earlier(API, dict(trade_date=d, ts_code=c)) for d, _, a, b in selected for c in (a, b)]
    require(len({r.key for r in requests}) == 6, "Unregistered requests")
    root = base / TARGET
    if fetch:
        root.mkdir(mode=0o700, exist_ok=True)
    require(root.is_dir(), "Missing earlier archive")
    proofs, results = {}, {}
    gate = Once()
    with _command_lock(root, "capture") as acquired, httpx.Client(
            follow_redirects=False, event_hooks={"request": [gate.authorize]}) as http:
        require(acquired and not (root / "stopped.json").exists(), "Concurrent or stopped earlier check")
        store = DataStore(root)
        for probe, batch in ((True, requests[:2]), (False, requests[2:])):
            dest = root / ("first.json" if probe else "all.json")
            transport = None
            if not dest.exists():
                require(fetch and first == probe, "Verify first pair before remaining requests")
                token = os.environ.get("TUSHARE_TOKEN") or load_env_value(str(base.parents[1] / ".env"), "TUSHARE_TOKEN")
                transport = Transport(token or "", http, interval=1.2)
            for req in batch:
                gate.pending = transport is not None
                day = req.params["trade_date"]
                code = req.params["ts_code"]
                row, key = evidence(root, store, req, transport, scope=THREE)
                gate.pending = False
                results[day, code] = row
                proofs[req.key] = key
            state = dict(proof=pin(proofs), scope=THREE, source=FIVE, requests=len(proofs),
                         missing=sum(v is None for v in results.values()),
                         partial=sum(v is not None and None in v.values() for v in results.values()), **SAFETY)
            doc = dict(state, receipts=proofs)
            if transport:
                write_json(dest, doc)
            require(json.loads(dest.read_bytes()) == doc, "Wrong earlier receipts")
            if probe == first:
                return results, state
    raise AssertionError("Unreachable stage")


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--first", action="store_true")
    cli.add_argument("--fetch", action="store_true")
    print(json.dumps(collect(**vars(cli.parse_args()))[1], sort_keys=True))
