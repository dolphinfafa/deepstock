"""Read ordinary news for the dated 8-K development sample. Do not open provider access by default."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
import shutil
import time

import httpx

from deepstock.massive import MASSIVE_BASE_URL, load_env_value
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_us_departure_sources import (
    BUDGET, DELAY, LIMIT, RESERVE, SHA, entry, unique_dict, write_new,
)
from scripts.report_cn_dated_repairs import load, persist, pin, require
from scripts.report_sec_partner_coverage import COVER, NEWS_HASH, Native, news_params, verified_file
from scripts.report_us_h2_exhibit_inventory import AREA, GUARDS, KEYS, PUBLIC, ROOT, SYMBOL

PATH = "/v2/reference/news"
ORDER = "e240f1dbe423768993e1d5ef07a5a142d3d4d453c099c4a3154bdb8f9fe94f22"
START = "published_utc.gte"
END = "published_utc.lt"


def plans(rows):
    uses = []
    for index, row in enumerate(rows):
        symbols = row["symbols"]
        require(len(symbols) == len(set(symbols)) and all(SYMBOL.fullmatch(t) for t in symbols),
                "Changed or repeated security symbol")
        for sym in symbols:
            p = news_params(sym, row["filing"][2])
            uses.append((sym, p[START], p[END], index))
    queue = []
    for sym, start, end, i in sorted(uses):
        prev = queue[-1]["params"] if queue else None
        if prev and prev["ticker"] == sym and prev[END] > start:
            prev[END] = max(end, prev[END])
            queue[-1]["uses"].append(i)
        else:
            params = news_params(sym, rows[i]["filing"][2])
            queue.append(dict(path=PATH, params=params, uses=[i]))
    return queue


def overlap(a, b):
    return a["ticker"] == b["ticker"] and max(a[START], b[START]) < min(a[END], b[END])


def inventory(base):
    prior = base / "resource-audit-20261225" / "news"
    native = Native(prior)
    seen = []
    for _, day, symbols in verified_file(prior / "public-search.json", COVER):
        for symbol in symbols:
            p = news_params(symbol, day)
            native.read(PATH, p, "records")
            seen.append(p)
    native.check(NEWS_HASH)
    shared = load(base / AREA / "public-symbols", PUBLIC)
    keys = load(base / AREA / "public", KEYS)["filings"]
    rows = shared["records"]
    require(shared["source"] == KEYS and [r["filing"] for r in rows] == keys and len(keys) == 117,
            "Changed public filing inventory")
    queue = plans(rows)
    require(len(seen) == 203 and len(queue) == 109 and sum(len(q["uses"]) for q in queue) == 111
            and all(not overlap(q["params"], p) for q in queue for p in seen), "Changed earlier news bounds")
    return rows, queue


def preflight(base):
    rows, queue = inventory(base)
    return dict(proof=pin(queue), records=len(rows), requests=len(queue), space=shutil.disk_usage(base).free//2**20,
                **GUARDS)


def verify(record, path, params):
    require(path == PATH and record["path"] == path and record["params"] == params and record["more"] is False
            and record["http"] == 200 and SHA.fullmatch(record["sha256"])
            and datetime.fromisoformat(record["observed"]).utcoffset() is not None
            and type(record["results"]) is list and len(record["results"]) < params["limit"] == 1000
            and "2023-12-26T05:00:00Z" <= params[START] < params[END] <= "2024-12-22T05:00:00Z"
            and SYMBOL.fullmatch(params["ticker"]), "Incomplete or different news receipt")
    last = params[START]
    for row in record["results"]:
        time_utc = row["published_utc"]
        require(time_utc == datetime.fromisoformat(time_utc.replace("Z", "+00:00")).strftime("%Y-%m-%dT%H:%M:%SZ")
                and last <= time_utc < params[END] and type(row["tickers"]) is list
                and params["ticker"] in row["tickers"] and type(row["id"]) is str and row["id"],
                "Unexpected provider article time, order, ID or symbol")
        last = time_utc


def unpack(body, seen, request):
    obj = json.loads(body, object_pairs_hook=unique_dict)
    require(type(obj) is dict and obj.get("status") == "OK" and not obj.get("next_url")
            and type(obj.get("results")) is list, "Unexpected response or incomplete page")
    require(obj.get("count", len(obj["results"])) == len(obj["results"]), "Inconsistent returned news count")
    d = dict(http=200, path=request["path"], params=request["params"], observed=seen, more=False,
             results=obj["results"], sha256=sha256(body).hexdigest())
    verify(d, request["path"], request["params"])
    return d


def open_record(dest, row):
    packet = json.loads(gzip.decompress(entry(dest, row).read_bytes()))
    require(packet["request"] == row and packet["host"] == "server" and packet["queue"] == ORDER
            and packet["http"] == 200 and 0 < packet["size"] <= LIMIT, "Foreign or missing provider receipt")
    body = packet["body"].encode("utf-8")
    require(packet["size"] == len(body) and packet["proof"] == pin([ORDER, row, packet["observed"],
            sha256(body).hexdigest()]), "Changed provider observation")
    return unpack(body, packet["observed"], row), len(body)


def acquire(client, request, root, dest, limit):
    """No credential in the URL, archived payload, progress log or failure record."""
    require(request["path"] == PATH and MASSIVE_BASE_URL == "https://api.massive.com"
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
    rows, queue = inventory(base)
    dest = base / AREA / "news"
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
        added[pin(row)] = data
        if progress and (i < 2 or (i+1) % 10 == 0):
            print("verified", i+1, "bytes", total, "last", data["observed"], flush=True)
    require(len(added) == len(queue), "Repeated news request")
    return rows, queue, added, total


def receipt(queue, added, size):
    sources = [[pin(q), pin(added[pin(q)])] for q in queue]
    return dict(host="server", old=NEWS_HASH, public=PUBLIC, order=ORDER, sources=sources, size=size, **GUARDS)


def report(root=ROOT, *, fetch=False, save=False, progress=False):
    base = root / "artifacts/research"
    if fetch:
        with _command_lock(base / AREA, "dated-massive") as owned:
            require(owned, "Concurrent departure source request")
            read_all(root, fetch=True, progress=progress)
    rows, queue, added, size = read_all(root)
    clocks = [d["observed"] for d in added.values()]
    packet = receipt(queue, added, size)
    if save:
        persist(base / AREA / "news" / "receipts", packet)
    return dict(proof=pin(packet), filings=len(rows), new=len(added), entries=sum(len(d["results"])
                for d in added.values()), size=size, first=clocks[0], last=clocks[-1], **GUARDS)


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
