"""Fetch and verify only missing development amendment primaries in the fixed H2 inventory."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import json
import re
import time

import httpx

from deepstock.data.sec_edgar import MAX_BODY_BYTES, SecClient, TokenBucket
from deepstock.strategies.cn.auction.forward import _command_lock
from deepstock.strategies.us.sec_events.fair_access import FairAccessClient
from scripts.capture_sec_periodic_pairs import canonical, inspect_raw
from scripts.capture_sec_spacing_supplement import allow
from scripts.us_h2_development_references import (
    ACCESSION, AREA, BASE, END, GUARDS, PROOF as INDEX, SOURCE, document_url, load, persist, pin, require, sessions,
)


NEW = "h2-development-amendment"
DEST = BASE / AREA / "amendment-primaries"
PLAN = "7da91372a9bc5f4b5797e0e4cdff4b5fee845808d4d362e688e0149649876f10"
PROOF = "94471e7c9794c1ce904b690bdc71c361897296362b19d60b17346e50696fcc28"
FIRST = "b44198636ef64f795523bc0598521c66a1f457eb7fb20aed9afe036c8999808b"
BUDGET = 40 * 2**20


def validate(row):
    key = row["accession"]
    name = row["primary"]
    require(ACCESSION.fullmatch(key) and key[11:13] == row["filed"][2:4] and row["form"] == "8-K/A"
            and type(row["cik"]) is int and row["cik"] > 0 and "2024-01-01" <= row["filed"] <= END.isoformat()
            and datetime.fromisoformat(row["accepted"]).astimezone(sessions.NEW_YORK).date().isoformat() <= row["filed"]
            and re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,128}\.html?", name, re.I) and ".." not in name
            and row["url"] == document_url(row["cik"], key, name), "Wrong development amendment identity")


def queue():
    saved = load(BASE / AREA / "references", INDEX)
    records = [r for item in saved["records"] for r in item["related"] if r["amendment"]]
    rows = saved["requests"]
    require(pin(rows) == PLAN and len(rows) == len(records) == len({r["url"] for r in rows}) == 7
            and {d["request"] for d in records} == {pin(r) for r in rows} and not any(d["retained"] for d in records),
            "Unverified amendment list")
    for row in rows:
        validate(row)
        key = row["accession"]
        require(not (SOURCE / "documents" / key[:10] / (key+".json.gz")).exists(), "Local primary now present")
    return rows


def verify(data, row):
    validate(row)
    blob = json.loads(data)
    require(blob["provider"] == "SEC" and blob["endpoint"] == NEW and blob["request"] == row
            and canonical(blob) == data, "Different SEC message or relationship")
    raw = blob["data"]
    html = inspect_raw(row["url"], raw)
    require(datetime.fromisoformat(raw["observed_at"]) > datetime.fromisoformat(row["accepted"]),
            "Invalid SEC receipt time")
    return html, dict(request=row, reuse=None, evidence=sha256(data).hexdigest(),
                      observed=raw["observed_at"], body=sha256(html.encode()).hexdigest())


def path(row):
    return DEST / (pin(row) + ".json.gz")


def fetch_one(row):
    import deepstock.web.config  # noqa: F401

    validate(row)
    local = datetime.now(timezone.utc).astimezone(sessions.NEW_YORK)
    require(not sessions.is_edgar_business_day(local.date()) or local.hour < 5 or local.hour >= 23,
            "Overlaps the operating SEC window")
    require(row in queue(), "Unknown amendment")

    def capture(provider, endpoint, value, market, restricted=False):
        require((provider, endpoint, market, restricted) == ("SEC", NEW, "US", False), "Unexpected SEC response")
        target = path(row)
        temp = target.with_suffix(".part")
        data = canonical(dict(provider=provider, endpoint=endpoint, request=row, data=value))
        with temp.open("xb") as stream:
            stream.write(gzip.compress(data, mtime=0))
        require(not target.exists(), "Repeated SEC observation")
        temp.rename(target)
        return sha256(data).hexdigest()

    url = row["url"]
    with httpx.Client(timeout=httpx.Timeout(60, connect=5), follow_redirects=False, trust_env=False,
                      event_hooks={"request": [allow(url, DEST)]}) as http:
        raw = SecClient(http=http, limiter=TokenBucket(1.0), capture=capture, timeout=60)
        client = FairAccessClient(raw, SOURCE / "sec-cooldown.json", backoff=())
        require(client.enabled()[0] and not client.cooldown_until(), "SEC not enabled or in cooldown")
        time.sleep(1.1)
        result = client.get(NEW, url)
        require(client.stats["requests"] == raw.requests == 1 and result.url == url
                and result.http_status == 200 and not result.redirects, "Unapproved SEC response")
        html, receipt = verify(gzip.decompress(path(row).read_bytes()), row)
        require(receipt["evidence"] == result.capture_version and result.body == html, "Changed SEC amendment")


def gather(missing, *, fetch=False, progress=False, first=False):
    require(pin(missing) == PLAN and not any(DEST.glob("*.part")) and not (DEST / "blocked.json").exists(),
            "Changed queue, unfinished file or refusal")
    files = set(DEST.glob("*.json.gz"))
    require(files == {path(row) for row in missing[:len(files)]}, "Unverified receipt prefix")
    current, total, last = {}, 0, None
    for index, row in enumerate(missing[:1] if first else missing):
        name = path(row)
        if name not in files:
            require(fetch and total + MAX_BODY_BYTES <= BUDGET, "Missing amendment or insufficient allowance")
            try:
                fetch_one(row)
            except Exception as error:
                with (DEST / "blocked.json").open("xb") as f:
                    f.write(canonical(dict(index=index, request=pin(row), failure=type(error).__name__)))
                raise
        html, receipt = verify(gzip.decompress(name.read_bytes()), row)
        stamp = datetime.fromisoformat(receipt["observed"])
        total += len(html.encode())
        require(total <= BUDGET and (last is None or (stamp-last).total_seconds() >= 1.0),
                "Combined budget or request interval violated")
        current[row["url"]] = (html, receipt)
        last = stamp
        if progress and (index < 2 or index == 6):
            print("verified", index+1, "bytes", total, "last", stamp.isoformat(), flush=True)
    return current, total


def inspect(*, fetch=False, progress=False, first=False):
    rows = queue()
    if fetch:
        with _command_lock(DEST, "h2-amendments") as exclusive:
            require(exclusive, "Concurrent amendment collection")
            gather(rows, fetch=True, progress=progress, first=first)
    files, size = gather(rows, first=first)
    selected = rows[:1] if first else rows
    result = [files[r["url"]] for r in selected]
    require(len({v["evidence"] for _, v in result}) == len(selected), "Duplicate primary capture")
    return dict(host="quantitative", inputs=[INDEX, PLAN], records=[r for _, r in result], size=size, **GUARDS), result


def report(*, save=False, fetch=False, progress=False, first=False):
    data, _ = inspect(fetch=fetch, progress=progress, first=first)
    require(pin(data) == (FIRST if first else PROOF), "Different amendment evidence")
    if save:
        persist(BASE / AREA / "amendment-receipts", data)
    return dict(proof=pin(data), files=len(data["records"]), size=data["size"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for flag in ("--save", "--fetch", "--first", "--progress"):
        cli.add_argument(flag, action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
