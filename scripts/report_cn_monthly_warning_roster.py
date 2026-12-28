"""Verify the retained C1 warning-list denial. No network, credentials or strategy input."""
from __future__ import annotations

import argparse
from datetime import datetime
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

from deepstock.data.cn_panel import KIND, Request
from deepstock.data.store import DataStore, digest
from scripts.report_cn_monthly_listing_names import DEFAULT, GUARDS, persist, pin, require
from scripts.report_cn_risk_publication import HOME, NAMES, PROOF as EARLIER, QUERY, fingerprint, prepare


API = "stock_st"
COLUMNS = ["ts_code", "name", "trade_date", "type", "type_name"]
FOLDER = "cn-warning-lists-20261228"
MAXIMUM = 128 * 2**10
QUEUE = "d332c31b6e06faeec96ba659423d3ff310ffd8c91edbc6bef90a66cc8e993f61"
SAMPLE = "0169d40de7bafc0960546ce7b528333179345efad88923bb22e2b7a284d6204f"
STOP = "0778837743d7673207b2acea51d5f32ca3c50f8cbdb8c7b6e7c4b60b7d181052"
RECEIPT = "f920f275d06acef1f461a1a68348132303b134b9dea5a2cfcc9a8df0dc48fbcc"
PROOF = "04858d9ec4f335881a1331c7ef8a6dd33ca30e237c67cc7ac72c645dc8bc2d7d"


class Roster(Request):
    @property
    def body(self):
        require(self.api == API and set(self.params) == {"trade_date"}
                and "20100101" <= self.params["trade_date"] <= "20201231"
                and re.fullmatch("[0-9]{8}", self.params["trade_date"]), "Unexpected warning query")
        return dict(api_name=API, params=self.params, fields=",".join(COLUMNS))


def schedule(base):
    source = base / HOME.name / NAMES / "review" / (EARLIER+".json.gz")
    previous = json.loads(gzip.decompress(source.read_bytes()))
    query, controls = prepare(base)
    require(fingerprint(query) == QUERY and pin(previous) == EARLIER, "Changed treatment sample")
    earlier = {(item["symbol"], item["day"]): item for item in previous["cases"]}
    rows = []
    for i, records in enumerate(query["groups"]):
        for code, before, day, after in records:
            item = earlier.pop((code, day))
            require([item["mature"], *item["controls"]] == list(controls[i]) and before < day < after,
                    "Changed prior, current or following flag")
            rows.append(dict(code=code, days=[before, day, after], flags=item["controls"],
                             mature=item["mature"], source=pin(item)))
    dates = {d for r in rows for d in r["days"]}
    fixed = [r for r in rows if r["mature"]]
    early = {r["days"][1] for r in fixed}
    adjacent = {d for r in fixed for d in r["days"]}
    require(not earlier and len(rows) == 72 and len(fixed) == 8 and len(dates) == 205
            and len(early) == 7 and min(early) == "20130426" and len(adjacent) == 21, "Changed calendar")
    order = sorted(early)+sorted(adjacent-early)+sorted(dates-adjacent)
    return rows, [Roster(API, {"trade_date": d}) for d in order]


def existing(base, requests):
    directories = [p for root in base.glob("cn-*") if root.name != FOLDER
                   for p in (root/"requests", root/"raw", root/"native", root/"responses") if p.is_dir()]
    keys = {r.key for r in requests}
    return [p for d in directories for p in d.iterdir() if p.name.split(".")[0] in keys]


def register(root, req, store):
    body = root / "native" / (req.key+".json.gz")
    meta = json.loads((root/"responses"/(req.key+".json")).read_bytes())
    attempt = json.loads((root/"attempts"/(req.key+".json")).read_bytes())
    start = datetime.fromisoformat(attempt["start"])
    end = datetime.fromisoformat(meta["observed"])
    require(attempt["key"] == req.key == meta["key"] and attempt["queue"] == QUEUE
            and start.tzinfo and end.tzinfo and start <= end and meta["http"] == 200,
            "Changed request or observation")
    raw = gzip.decompress(body.read_bytes())
    require(0 < len(raw) == meta["size"] <= MAXIMUM and sha256(raw).hexdigest() == meta["sha256"],
            "Different warning bytes")
    contract = dict(provider="Tushare", kind=KIND, endpoint=API, origin="provider_response",
                    market="CN", restricted=True, retrieved_at_utc=meta["observed"])
    dest = root/"requests"/(req.key+".json")
    item = json.loads(dest.read_bytes())
    v = store.get(item["version"])
    require(item["request"] == req.body and item["digest"] == v["source_sha256"] == v["raw_sha256"] == digest(body)
            and v["source_path"] == str(body.resolve()) and v["contract"] == contract
            and v["status"] == "evidence" and not v["preview_allowed"] and v["node"] == store.node
            and store.verified_path(v, "raw").read_bytes() == body.read_bytes(),
            "Wrong restricted evidence version")
    return dict(index=attempt["index"], receipt=pin(item), response=pin(meta), attempt=pin(attempt),
                day=req.params["trade_date"], start=attempt["start"], observed=meta["observed"]), json.loads(raw)



def check_stop(root, req, failure):
    require(pin(failure) == STOP and failure["key"] == req.key and failure["index"] == 0 and
            failure["reason"] == "DataQualityError" and failure["status"] == 200 and failure["code"] == 40203,
            "Changed provider refusal")
    for group in ("native", "attempts", "requests", "responses"):
        suffix = ".json.gz" if group == "native" else ".json"
        require([p.name for p in (root/group).iterdir()] == [req.key+suffix], "Additional or missing query")


def confirm(data, stamp, failure):
    require(pin(stamp) == RECEIPT and stamp["index"] == 0 and stamp["day"] == "20130426"
            and datetime.fromisoformat(stamp["observed"]) <= datetime.fromisoformat(failure["time"])
            and data["code"] == failure["code"] == 40203 and data["data"] is None and "\u6743\u9650" in data["msg"],
            "Unexpected daily-list response or observation time")


def inspect(base):
    rows, jobs = schedule(base)
    root = base / FOLDER
    require(pin([r.key for r in jobs]) == QUEUE and pin(rows) == SAMPLE and not existing(base, jobs),
            "Different warning request list or earlier copy")
    failure = json.loads((root / "stopped.json").read_bytes())
    check_stop(root, jobs[0], failure)
    stamp, data = register(root, jobs[0], DataStore(root))
    confirm(data, stamp, failure)
    return dict(inputs=[EARLIER, QUERY, QUEUE, SAMPLE, STOP, RECEIPT], cases=len(rows), planned=len(jobs),
                attempts=1, skipped=len(jobs)-1, response=data["code"], warnings_verified=0,
                host="server", **GUARDS)


def report(base=DEFAULT.parent, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Different roster refusal audit")
    if save:
        require(persist(base / FOLDER / "verified", doc) == PROOF, "Changed stored refusal audit")
    return dict(proof=PROOF, **doc)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
