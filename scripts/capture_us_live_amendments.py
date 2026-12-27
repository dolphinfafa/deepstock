"""Verify the 45 sequence-one SEC pilot amendment documents in a separate research archive."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import json
import re
import time

import httpx

from deepstock.data.sec_edgar import SecClient, TokenBucket
from deepstock.strategies.cn.auction.forward import _command_lock
from deepstock.strategies.us.sec_events.fair_access import FairAccessClient
from scripts.build_sec_event_history import document_url
from scripts.capture_sec_periodic_pairs import SOURCE, inspect_raw
from scripts.capture_sec_spacing_supplement import allow
from scripts.report_sec_source_pilot import canonical
from scripts.report_us_feed_redundancy import GUARDS, TARGET, locked, parse_utc, pin, preserve, require, sessions


BOUNDARY = "57bca08a8c474a28469a6d44b7588a554cef2c7632789ee50d22eada3c832e21"
LIST = "0378d7870a21d56dfd7b66f308832183cbd50e443d30fa966b9e22dcf499e2c7"
ENDPOINT = "operating-amendment-primary"
ORIGINAL = "operating-original-primary"
ORIGINALS = "84e9fb1df002dc81b5765b8dda5b099c98869e9566c865d81cfe4147ae0303b8"
FOLDER = TARGET.parent / "us-live-amendments-20261228"
DEST = FOLDER / "primary"
DOCUMENTS = FOLDER / "originals"


def validate(row, *, original=False):
    key, url = row["accession"], row["url"]
    name = url.rsplit("/", 1)[-1]
    require(row["form"] == ("8-K" if original else "8-K/A") and re.fullmatch(r"\d{10}-26-\d{6}", key)
            and type(row["cik"]) is int and row["cik"] > 0 and re.fullmatch("[a-f0-9]{64}", row["header"])
            and re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,128}\.html?", name, re.I) and ".." not in name
            and url == document_url(row["cik"], key, name)
            and "2026-12-04" <= row["filed"] <= "2026-12-23"
            and parse_utc(row["accepted"]) <= parse_utc(row["observed"]), "Different primary request")


def queue():
    bundle = locked(TARGET / "amendments", BOUNDARY)
    rows = bundle["requests"]
    require(pin(rows) == LIST == bundle["summary"]["originals"]
            and len(rows) == len(set(r["url"] for r in rows)) == len(set(r["accession"] for r in rows)) == 45,
            "Changed primary cohort")
    for row in rows:
        validate(row)
        require(row["header"] == bundle["records"][row["accession"]]["sha"], "Unknown amendment header")
    return rows


def stored(dest, row, *, original=False):
    validate(row, original=original)
    raw = gzip.decompress((dest / (pin(row) + ".json.gz")).read_bytes())
    receipt = json.loads(raw)
    require(canonical(receipt) == raw and receipt["source"] == row and receipt["endpoint"] == (ORIGINAL if original else ENDPOINT)
            and receipt["provider"] == "SEC", "Unexpected primary evidence")
    data = receipt["data"]
    body = inspect_raw(row["url"], data)
    require(parse_utc(data["observed_at"]) > parse_utc(row["observed"]), "Backdated primary")
    return body, dict(accession=row["accession"], request=pin(row), evidence=sha256(raw).hexdigest(),
                      body=sha256(body.encode()).hexdigest(), observed=data["observed_at"], size=len(body.encode()))


def archive(dest, row, provider, endpoint, value, market, restricted=False, *, original=False):
    validate(row, original=original)
    expected = ORIGINAL if original else ENDPOINT
    require((provider, endpoint, market, restricted) == ("SEC", expected, "US", False)
            and value["url"] == row["url"], "Unapproved SEC response")
    raw = canonical(dict(provider=provider, endpoint=endpoint, source=row, data=value))
    path = dest / (pin(row) + ".json.gz")
    require(not path.exists(), "Primary response already present")
    temp = path.with_suffix(".part")
    with temp.open("xb") as stream:
        stream.write(gzip.compress(raw, compresslevel=4, mtime=0))
    temp.rename(path)
    require(gzip.decompress(path.read_bytes()) == raw, "Response changed")
    return sha256(raw).hexdigest()


def acquire(row, *, selected=None):
    import deepstock.web.config  # noqa: F401

    original = selected is not None
    validate(row, original=original)
    if original:
        require(pin(selected) == ORIGINALS and row in selected, "Different original allowlist")
    else:
        require(row in queue(), "Outside the closed operational list")
    dest, endpoint = (DOCUMENTS, ORIGINAL) if original else (DEST, ENDPOINT)
    local = datetime.now(timezone.utc).astimezone(sessions.NEW_YORK)
    require(not sessions.is_edgar_business_day(local.date()) or local.hour < 5 or local.hour >= 23,
            "Do not overlap the operating SEC window")
    url = row["url"]
    with httpx.Client(timeout=httpx.Timeout(45, connect=5), follow_redirects=False,
                      event_hooks={"request": [allow(url, dest)]}) as http:
        def capture(*a, **kw):
            return archive(dest, row, *a, original=original, **kw)

        raw = SecClient(http=http, limiter=TokenBucket(1.0), capture=capture)
        client = FairAccessClient(raw, SOURCE / "sec-cooldown.json", backoff=())
        require(client.enabled()[0] and not client.cooldown_until(), "SEC disabled or SEC cooldown active")
        time.sleep(1.1)
        response = client.get(endpoint, url)
        require(raw.requests == client.stats["requests"] == 1 and response.http_status == 200
                and response.url == url and not response.redirects, "Different SEC response")
        body, receipt = stored(dest, row, original=original)
        require(body == response.body and receipt["evidence"] == response.capture_version,
                "Changed primary content")


def prefix(dest, rows):
    names = [pin(r) + ".json.gz" for r in rows]
    held = {p.name for p in dest.glob("*.json.gz")}
    require(len(set(names)) == len(names) and not any(dest.glob("*.part"))
            and held == set(names[:len(held)]), "Unexpected, duplicate or interrupted primary receipt")
    return len(held)


def collect(*, fetch=False, progress=False, selected=None):
    original = selected is not None
    if original:
        require(pin(selected) == ORIGINALS, "Wrong original requests")
    rows = selected if original else queue()
    dest = DOCUMENTS if original else DEST

    def visit():
        length = prefix(dest, rows)
        result = []
        for i, row in enumerate(rows):
            if i >= length:
                require(fetch, "Missing local primary evidence")
                acquire(row, selected=selected)
            _, record = stored(dest, row, original=original)
            result.append(record)
            if progress and (i == 0 or (i + 1) % 5 == 0):
                print("verified", i + 1, len(rows), flush=True)
        require(len({r["evidence"] for r in result}) == len(rows), "Duplicate observation")
        return result

    if fetch:
        with _command_lock(dest, "fixed-originals" if original else "fixed-amendments") as exclusive:
            require(exclusive, "Amendment work active")
            return visit()
    return visit()


def report(*, fetch=False, save=False, progress=False):
    records = collect(fetch=fetch, progress=progress)
    summary = dict(documents=len(records), size=sum(r["size"] for r in records),
                   first=min(r["observed"] for r in records), last=max(r["observed"] for r in records))
    output = dict(records=records, summary=summary, sources=[BOUNDARY, LIST], **GUARDS)
    return dict(proof=preserve(FOLDER, "receipts", output, save=save), **summary, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
