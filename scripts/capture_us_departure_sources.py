"""Recheck existing 2024 8-K response coverage. Only a frozen server queue can request missing source records."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import time

import httpx

from deepstock.massive import MASSIVE_BASE_URL, load_env_value
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.report_cn_dated_repairs import load, persist, pin, require
from scripts.report_us_departure_sample import AREA, ROOT, KEYS, GUARDS

BASE = "/stocks/filings/8-K/vX/"
ENDPOINTS = (BASE + "disclosures", BASE + "text")
OLD = "428c4437d8fa41f0941468ec4b52895124cfec21bab297288c6548130657b6f7"
ORDER = "059b32b7aa19b264ec7af776b409ff7071c3ca208e96d49184206c4ed3ec46fb"
LIMIT = 4 * 2**20
BUDGET = 128 * 2**20
RESERVE = 12 * 2**30 + 2**26
DELAY = 14.0
SHA = re.compile("[a-f0-9]{64}")


def span(path, c, start, end):
    require(path in ENDPOINTS and re.fullmatch(r"[0-9]{10}", c) and int(c)
            and "2024-01-01" <= start < end <= "2025-01-01"
            and all(date.fromisoformat(s).isoformat() == s for s in (start, end)), "Wrong endpoint or dates")
    labels = path == ENDPOINTS[0]
    extra = {} if labels else dict(form_type="8-K")
    return {"cik": c, "filing_date.gte": start, "filing_date.lt": end, "limit": 1000 if labels else 100, **extra}


def inside(record, key):
    cik, _, day = key
    p = record["params"]
    return p["cik"] == cik and p["filing_date.gte"] <= day < p["filing_date.lt"]


def verify(record, path, params):
    require(record["path"] == path and record["params"] == params and record["more"] is False
            and record["http"] == 200 and SHA.fullmatch(record["sha256"])
            and datetime.fromisoformat(record["observed"]).utcoffset() is not None
            and type(record["results"]) is list and len(record["results"]) < params["limit"],
            "Incomplete provider response")
    require(params == span(path, params["cik"], params["filing_date.gte"], params["filing_date.lt"]),
            "Changed provider filters")
    for row in record["results"]:
        require(re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", row["accession_number"])
                and inside(record, [row["cik"], None, row["filing_date"]])
                and (path == ENDPOINTS[0] or row["form_type"] == "8-K"), "Different filer or filing day")


def previous(base):
    anchor = base / "resource-audit-20261225" / "filing-coverage" / "native"
    records = [json.loads(gzip.decompress(f.read_bytes())) for f in sorted(anchor.glob("*.json.gz"))]
    require(pin(records) == OLD and Counter(d["path"] for d in records) == {p: 174 for p in ENDPOINTS},
            "Unexpected prior 8-K responses")
    for d in records:
        verify(d, d["path"], d["params"])
    return records


def schedule(keys, records):
    queue, existing = [], {}
    for c, k, day in keys:
        require(re.fullmatch(r"[0-9]{10}-24-[0-9]{6}", k), "Not an original 2024 accession")
        for path in ENDPOINTS:
            available = [d for d in records if d["path"] == path and inside(d, [c, k, day])]
            require(len(available) <= 1, "Ambiguous earlier coverage")
            if available:
                existing[path, k] = available[0]
            else:
                end = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
                queue.append(dict(path=path, params=span(path, c, day, end), accession=k))
    require(len({pin([s["path"], s["params"]]) for s in queue}) == len(queue)
            and len(existing)+len(queue) == len(keys)*2, "Repeated issuer-day request")
    return queue, existing


def inventory(base):
    public = load(base / AREA / "public", KEYS)
    keys = public["filings"]
    require(len(keys) == len({k for _, k, _ in keys}) == 117 and len({c for c, _, _ in keys}) == 92
            and keys == sorted(keys), "Unexpected retained 2024 keys")
    queue, existing = schedule(keys, previous(base))
    require(len(queue) == 230 and len(existing) == 4 and len({k for _, k in existing}) == 2,
            "Changed source inventory")
    return keys, queue, existing


def preflight(base):
    keys, queue, existing = inventory(base)
    return dict(proof=pin(queue), records=len(keys), reused=len(existing), requests=len(queue),
                covered=pin(sorted(pin(r) for r in existing.values())), space=shutil.disk_usage(base).free//2**20,
                **GUARDS)


def unique_dict(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Repeated provider key")
    return obj


def unpack(body, seen, request):
    obj = json.loads(body, object_pairs_hook=unique_dict)
    require(type(obj) is dict and obj.get("status") == "OK" and not obj.get("next_url")
            and type(obj.get("results")) is list, "Unexpected response or incomplete page")
    d = dict(http=200, path=request["path"], params=request["params"], observed=seen, more=False,
             results=obj["results"], sha256=sha256(body).hexdigest())
    verify(d, request["path"], request["params"])
    return d


def entry(dest, row):
    return dest / "native" / (pin(row) + ".json.gz")


def open_record(dest, row):
    packet = json.loads(gzip.decompress(entry(dest, row).read_bytes()))
    require(packet["request"] == row and packet["host"] == "server" and packet["queue"] == ORDER
            and packet["http"] == 200 and 0 < packet["size"] <= LIMIT, "Foreign or missing provider receipt")
    body = packet["body"].encode("utf-8")
    require(packet["size"] == len(body) and packet["proof"] == pin([ORDER, row, packet["observed"],
            sha256(body).hexdigest()]), "Changed provider observation")
    return unpack(body, packet["observed"], row), len(body)


def write_new(path, body):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open("xb") as f:
        f.write(body)


def acquire(client, request, root, dest, limit):
    """No credential in the URL, archived payload, progress log or failure record."""
    require(request["path"] in ENDPOINTS and MASSIVE_BASE_URL == "https://api.massive.com"
            and 0 < limit <= LIMIT, "Unsafe request")
    secret = load_env_value(str(root / ".env"), "MASSIVE_API_KEY")
    require(secret and secret.strip() == secret and len(secret) > 12, "Server credential unavailable")
    url = MASSIVE_BASE_URL + request["path"]
    target = entry(dest, request)
    require(not target.exists() and not (dest / "blocked.json").exists(), "Existing observation or previous stop")
    status, safe_body = None, None
    try:
        with client.stream("GET", url, params=request["params"],
                           headers={"Authorization": "Bearer " + secret}, follow_redirects=False) as response:
            status = response.status_code
            require(status == 200 and str(response.url).split("?")[0] == url, "Unexpected response")
            raw = bytearray()
            for chunk in response.iter_bytes():
                require(len(raw) + len(chunk) <= limit, "Source response over budget")
                raw.extend(chunk)
        moment = datetime.now(timezone.utc).isoformat()
        body = bytes(raw)
        require(secret.encode() not in body and b"apikey=" not in body.lower(), "Unexpected credential echo")
        safe_body = body
        record = unpack(body, moment, request)
        packet = dict(host="server", queue=ORDER, request=request, http=status, observed=moment,
                      size=len(body), body=body.decode("utf-8"), proof=pin([ORDER, request, moment, record["sha256"]]))
        write_new(target, gzip.compress(json.dumps(packet, separators=(",", ":")).encode(), mtime=0))
    except Exception as error:
        event = dict(time=datetime.now(timezone.utc).isoformat(), status=status, key=pin(request),
                     failure=type(error).__name__)
        if safe_body is not None:
            event.update(observed=moment, sha256=sha256(safe_body).hexdigest())
            write_new(dest / "review" / (pin(request) + ".bin.gz"), gzip.compress(safe_body, mtime=0))
        write_new(dest / "blocked.json", json.dumps(event, sort_keys=True).encode())
        require(False, "Stopped at a failed source request. See the local status receipt.")


def read_all(root, *, fetch=False, progress=False):
    base = root / "artifacts/research"
    keys, queue, old = inventory(base)
    dest = base / AREA
    require(pin(queue) == ORDER and not (dest / "blocked.json").exists(), "Changed queue or prior stop")
    files = {entry(dest, r) for r in queue if entry(dest, r).exists()}
    require(files == set((dest / "native").glob("*.json.gz")) == {entry(dest, r) for r in queue[:len(files)]},
            "Responses outside the planned prefix")
    total, added, previous_time = 0, {}, None
    for i, row in enumerate(queue):
        if i >= len(files):
            require(fetch and shutil.disk_usage(base).free > RESERVE + BUDGET-total, "Source missing or low space")
            time.sleep(DELAY)
            with httpx.Client(trust_env=False, timeout=45.0, follow_redirects=False) as client:
                acquire(client, row, root, dest, min(LIMIT, BUDGET-total))
        data, size = open_record(dest, row)
        clock = datetime.fromisoformat(data["observed"])
        require(not previous_time or (clock-previous_time).total_seconds() >= DELAY-0.1, "Unverified interval")
        previous_time = clock
        total += size
        require(total <= BUDGET, "Combined source size exceeded")
        added[row["path"], row["accession"]] = data
        if progress and (i < 2 or (i+1) % 10 == 0):
            print("verified", i+1, "bytes", total, "last", data["observed"], flush=True)
    expected = {(path, k) for c, k, day in keys for path in ENDPOINTS}
    require(old.keys().isdisjoint(added) and old.keys() | added.keys() == expected, "Wrong request coverage")
    return keys, old, added, total


def report(root=ROOT, *, fetch=False, save=False, progress=False):
    base = root / "artifacts/research"
    if fetch:
        with _command_lock(base / AREA, "dated-massive") as owned:
            require(owned, "Concurrent departure source request")
            read_all(root, fetch=True, progress=progress)
    keys, old, added, size = read_all(root)
    clocks = [d["observed"] for d in added.values()]
    sources = [[path, key, pin(v)] for (path, key), v in sorted((old | added).items())]
    receipt = dict(host="server", old=OLD, public=KEYS, order=ORDER, sources=sources, size=size, **GUARDS)
    if save:
        persist(base / AREA / "receipts", receipt)
    return dict(proof=pin(receipt), firms=len({k[0] for k in keys}), new=len(added), reused=len(old),
                size=size, first=clocks[0], last=clocks[-1], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--inventory", action="store_true")
    args = cli.parse_args()
    if args.inventory:
        require(not args.fetch and not args.save, "Read-only inventory")
        output = preflight(ROOT / "artifacts/research")
    else:
        output = report(fetch=args.fetch, progress=args.progress, save=args.save)
    print(json.dumps(output, sort_keys=True))
