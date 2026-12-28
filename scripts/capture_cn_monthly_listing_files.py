"""Verify only the frozen missing prior listing papers locally. There is no network path in the CLI."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import shutil
import time

import httpx

from deepstock.data.store import write_json
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.cn_public_reports import URL, parse_response
from scripts.report_cn_monthly_listing_title_coverage import (
    DEFAULT, GUARDS, PROOF as REVIEW, ROOT, SECURITY, load, paths, persist, pin, require, resolve,
)


QUEUE = "f2b0f2f6caf12cdecbfdd8d468234a9a2ed4857526a26e61ae6927adb390d246"
PROOF = "520e8e6b48a89c9a2593913c9b9ce2a4b63d96a069f6f81c8cdd69ced7313478"
INTERRUPTED = "finalpage/2016-12-26/1202957130.PDF"
INTERRUPTED_AT = "2026-12-28T09:16:44.812429+00:00"
ATTEMPT = "d12b33a6a0e604c294ebc9529d7dca07d963c3748244310f65224fc57c493409"
PREFIX = "2b0de4adff645209750bf3eefd9949baf52ed83cfc68c3248774270216f2acc5"
FOLDER = "prior-documents"
CHECKPOINTS = (1, 20, 100, 250, 500, 655, 656, 750, 1043)
FILE_LIMIT = 96 * 2**20
TOTAL = 7 * 2**29
RESERVE = 12 * 2**30


def source_list(base):
    doc = load(base / ROOT / "paper-queue", REVIEW)
    selected = [v for r in doc["records"] for v in r["papers"] if v["collect"]]
    queue = [v["path"] for v in selected]
    require(queue == doc["queue"] and len(queue) == len(set(queue)) == 1043 and pin(queue) == QUEUE
            and all(v["prior"] and not v["cancelled"] and not v["host"] and not v["receipt"]
                    and SECURITY.fullmatch(v["path"]) for v in selected), "Different listing originals")
    return queue


def safe_size(n, used, free, *, cap=TOTAL):
    require(type(n) is int and type(used) is int and 0 <= n <= FILE_LIMIT and type(cap) is int and 0 <= used <= cap-n
            and cap <= TOTAL
            and free >= RESERVE + n, "File size, byte budget or reserve exceeded")


def body(client, path, root, used, *, cap=TOTAL):
    require(SECURITY.fullmatch(path), "Unexpected public path")
    exact = URL + path
    with client.stream("GET", exact, follow_redirects=False, timeout=95.0) as response:
        if response.status_code != 200:
            write_json(root / "refused.json", dict(status=response.status_code, path=path,
                       observed=datetime.now(timezone.utc).isoformat()))
            require(False, "Refused public file")
        require(str(response.url) == exact, "Different disclosure URL")
        free = shutil.disk_usage(root).free
        safe_size(int(response.headers.get("Content-Length", "0")), used, free, cap=cap)
        data = bytearray()
        for block in response.iter_bytes(chunk_size=65536):
            safe_size(len(data)+len(block), used, free, cap=cap)
            data.extend(block)
        parse_response(response.status_code, data)
        return data


def capture(root, path, index, client, used, ledger, target, *, cap=TOTAL, reconnect=False):
    if reconnect:
        require(path == INTERRUPTED and index == 655 and root.name == FOLDER
                and ledger == root/"reconnect"/(ATTEMPT+".json")
                and len(list((root/"attempts").glob("*.json"))) == 656
                and len(list((root/"pdf").iterdir())) == 1310, "Unverified reconnect state")
    require(client is not None and not ledger.exists() and not target.exists() and not target.with_suffix(".json").exists()
            and not (root / "refused.json").exists() and 0 <= index < 1043
            and len(list(ledger.parent.glob("*.json"))) == (0 if reconnect else index), "Stopped, incomplete or repeated listing request")
    safe_size(FILE_LIMIT, 0, shutil.disk_usage(root).free, cap=cap)
    safe_size(1, used, shutil.disk_usage(root).free, cap=cap)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    target.parent.mkdir(exist_ok=True)
    time.sleep(1.25)
    with ledger.open("x", encoding="ascii") as f:
        json.dump(dict(path=path, index=index, start=datetime.now(timezone.utc).isoformat()), f)
    raw = body(client, path, root, used, cap=cap)
    stamp = datetime.now(timezone.utc).isoformat()
    safe_size(len(raw), used, shutil.disk_usage(root).free, cap=cap)
    with target.open("xb") as stream:
        stream.write(raw)
    write_json(target.with_suffix(".json"), dict(status=200, path=path, received_at=stamp, nbytes=len(raw),
                                               sha256=sha256(raw).hexdigest(), verified=True))


def validate(ledger, meta, path, index, used, end):
    begun = datetime.fromisoformat(ledger["start"])
    arrived = datetime.fromisoformat(meta["received_at"])
    require(ledger["path"] == meta["path"] == path and ledger["index"] == index
            and begun.tzinfo and arrived.tzinfo and begun <= arrived
            and (end is None or begun >= end) and meta["nbytes"] > 0, "Different request or observation time")
    safe_size(meta["nbytes"], used, RESERVE+FILE_LIMIT)
    return arrived


def interruption(root, part, index, original, end):
    require(index == 655 and part == INTERRUPTED and pin(original) == ATTEMPT
            and original["path"] == part and original["index"] == index
            and end is not None and end <= datetime.fromisoformat(original["start"])
            and not (root/"refused.json").exists(), "Different transport interruption")
    return root / "reconnect" / (ATTEMPT+".json")


def check_prefix(records, used):
    doc = dict(host="quantitative", inputs=[REVIEW, QUEUE], stop=655, records=records, nbytes=used, **GUARDS)
    require(len(records) == 655 and pin(doc) == PREFIX, "Changed pre-interruption receipts")


def inspect(base, stop, *, client=None, progress=False):
    require(stop in CHECKPOINTS, "Unknown listing paper stage")
    queue = source_list(base)
    existing = paths(base)
    root = base / ROOT / FOLDER
    records, used, end = [], 0, None
    for i, part in enumerate(queue[:stop]):
        file = root / "pdf" / part.split("/")[-1].lower()
        ledger = root / "attempts" / (pin(part)+".json")
        require(not resolve(part, existing), "Prior file elsewhere")
        stalled = i == 655
        if stalled:
            check_prefix(records, used)
            ledger = interruption(root, part, i, json.loads(ledger.read_bytes()), end)
        if not file.with_suffix(".json").exists():
            capture(root, part, i, client, used, ledger, file, reconnect=stalled)
        require(ledger.is_file(), "Missing retrieval attempt")
        attempt = json.loads(ledger.read_bytes())
        if stalled:
            require(datetime.fromisoformat(attempt["start"]) > datetime.fromisoformat(INTERRUPTED_AT)
                    and list(ledger.parent.iterdir()) == [ledger], "Changed transport reconnect")
        meta = json.loads(file.with_suffix(".json").read_bytes())
        end = validate(attempt, meta, part, i, used, end)
        require(resolve(part, [root]) == (file, meta["sha256"]), "Unmatched PDF receipt")
        with file.open("rb") as f:
            require(f.read(5) == b"%PDF-", "Invalid original header")
            f.seek(max(0, meta["nbytes"] - 2048))
            require(b"%%EOF" in f.read(), "No original ending")
        used += meta["nbytes"]
        records.append(dict(path=part, receipt=meta["sha256"], start=attempt["start"], read=meta["received_at"],
                            size=meta["nbytes"], proof=pin(meta)))
        if stalled:
            records[-1]["first_attempt"] = ATTEMPT
        if progress and (i < 2 or (i+1) % 25 == 0 or i+1 == stop):
            print("Verified", i+1, used, flush=True)
    if stop == 655:
        check_prefix(records, used)
    if stop == len(queue):
        require({file.stem for file in (root / "attempts").glob("*.json")} == {pin(p) for p in queue}
                and {f.name for f in (root / "pdf").iterdir()} == {
                    Path(p).stem.lower()+ext for p in queue for ext in (".json", ".pdf")},
                "Different stored page set")
    return dict(host="quantitative", inputs=[REVIEW, QUEUE], stop=stop, records=records, nbytes=used, **GUARDS)


def collect(base, stop, *, progress=False):
    require(stop in CHECKPOINTS, "Unapproved retrieval stage")
    root = base / ROOT / FOLDER
    require(not (root / "refused.json").exists(), "Earlier refusal")
    with _command_lock(root, "papers") as acquired:
        require(acquired, "Another collection is active")
        if stop > 1:
            inspect(base, CHECKPOINTS[CHECKPOINTS.index(stop)-1])
        with httpx.Client(trust_env=False, follow_redirects=False) as client:
            return inspect(base, stop, client=client, progress=progress)


def counts(doc):
    rows = doc["records"]
    return dict(total=len(rows), nbytes=doc["nbytes"], unique=len({r["receipt"] for r in rows}),
                years=Counter(r["path"][10:14] for r in rows), first=rows[0]["start"], last=rows[-1]["read"])


def report(base=DEFAULT.parent, *, save=False):
    doc = inspect(base, 1043)
    require(pin(doc) == PROOF, "Changed prior issuer receipts")
    if save:
        require(persist(base / ROOT / "prior-originals", doc) == PROOF, "Unverified listing documents")
    return dict(proof=PROOF, counts=counts(doc), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
