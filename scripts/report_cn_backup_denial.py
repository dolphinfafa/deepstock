"""Verify a single retained endpoint denial offline. No transport, token, account action or retry."""
from __future__ import annotations

import argparse
from datetime import datetime
import gzip
from hashlib import sha256
import json
from pathlib import Path

from deepstock.data.cn_panel import KIND
from deepstock.data.store import DataStore, digest, write_json
from scripts.cn_backup_inventory import (
    API, DEFAULT, FOLDER, QUEUE, SAFETY, SAMPLE, inspect, load, persist, pin, require,
)


STOP = "69a92a2b4e79c077b7fe28e2182a183323967835d99a7cbed3e554615e927d36"
PROOF = "6cc5a086f17563b830a067d4055836e78d2ae0050b56528dc1901052070163cb"


def validate(key, attempt, response, failure, body):
    started, observed, stopped = [datetime.fromisoformat(t) for t in
                                  (attempt["started"], response["observed"], failure["time"])]
    require(all(t.utcoffset() is not None for t in (started, observed, stopped))
            and started <= observed <= stopped and attempt["queue"] == QUEUE
            and attempt["key"] == response["key"] == failure["key"] == key, "Unbound request identity or time")
    require(0 < len(body) <= 65536 and sha256(body).hexdigest() == response["digest"]
            and response["http"] == failure["http"] == 200 and failure["reason"] == "DataQualityError",
            "Unexpected transport or response bytes")
    packet = json.loads(body)
    require(packet["code"] == failure["code"] == 40203 and packet["data"] is None
            and "\u60a8\u6ca1\u6709" in packet["msg"] and "\u6743\u9650" in packet["msg"], "Unknown response type")


def archive(root, raw, req, observed, *, register=False):
    record = root / "rejection.json"
    store = DataStore(root)
    contract = dict(kind=KIND, provider="Tushare", origin="provider_response", market="CN", endpoint=API,
                    restricted=True, retrieved_at_utc=observed)
    if register and not record.exists():
        result = store.import_file(raw, contract)
        require(result["status"] == "evidence" and not result["preview_allowed"], "Unexpected response preview")
        write_json(record, dict(version=result["id"], request=req.body, original=STOP, digest=digest(raw)))
    item = json.loads(record.read_bytes())
    evidence = store.get(item["version"])
    identity = dict(source=str(raw.resolve()), sha256=digest(raw), rules=evidence["rules"],
                    metadata=contract, node=store.node)
    require(item == dict(version=evidence["id"], request=req.body, original=STOP, digest=identity["sha256"])
            and sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest() == evidence["id"]
            and evidence["source_path"] == identity["source"] and evidence["contract"] == contract
            and evidence["node"] == store.node and evidence["market"] == "CN" and evidence["provider"] == "Tushare"
            and evidence["raw_sha256"] == evidence["source_sha256"] == item["digest"]
            and evidence["status"] == "evidence" and not evidence["preview_allowed"]
            and store.verified_path(evidence, "raw").read_bytes() == raw.read_bytes(), "Different refusal receipt")
    return item


def review(base, *, register=False):
    plan, _, jobs = inspect(base)
    root = base / FOLDER
    require(len(jobs) == 170 and pin(plan["jobs"]) == QUEUE and plan == load(root / "plan", SAMPLE),
            "Different backup plan")
    req = jobs[0]
    key = req.key
    failure = json.loads((root / "stopped.json").read_bytes())
    require(pin(failure) == STOP and not any((root / "requests").glob("*")), "Missing refusal or unexpected data")
    names = [root / kind / (key + suffix) for kind, suffix in
             (("attempts", ".json"), ("responses", ".json"), ("native", ".json.gz"))]
    require(all(list(p.parent.glob("*")) == [p] for p in names), "Additional or missing historical requests")
    attempt, response = (json.loads(p.read_bytes()) for p in names[:2])
    raw = names[-1]
    body = gzip.decompress(raw.read_bytes())
    validate(key, attempt, response, failure, body)
    item = archive(root, raw, req, response["observed"], register=register)
    return dict(scope=SAMPLE, queue=QUEUE, request=key, status=STOP, first=pin(attempt), last=pin(response),
                archive=pin(item), payload=len(body), response_code=40203, attempts=1, unrequested=len(jobs)-1,
                observations=0, **SAFETY)


def report(base=DEFAULT.parent, *, save=False):
    packet = review(base)
    require(pin(packet) == PROOF, "Changed endpoint status")
    if save:
        persist(base / FOLDER / "verified", packet)
    return dict(proof=PROOF, calls=1, unrequested=packet["unrequested"], status=packet["response_code"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
