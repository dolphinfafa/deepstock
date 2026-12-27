"""Verify only the four linked prior 99.2 exhibits, separately from the original SEC pilot."""
from __future__ import annotations

import argparse
from datetime import datetime
import gzip
from hashlib import sha256
import json
import time

import httpx

from deepstock.data.sec_edgar import SecClient, TokenBucket
from deepstock.strategies.cn.auction.forward import _command_lock
from deepstock.strategies.us.sec_events.fair_access import FairAccessClient
from scripts.capture_sec_intervening import AREA, BINDING, LOCKS, collect, locked, pin, require, supplemental
from scripts.capture_sec_periodic_pairs import SOURCE, inspect_raw
from scripts.capture_sec_spacing_supplement import allow
from scripts.report_sec_source_pilot import canonical


PLAN = "452e37a4939ed7a1d7766d458684c931d110c281277db462bb098331be65200f"
ENDPOINT = "earnings-exhibit-99-2"
DEST = AREA / "supplements"


def queue():
    prior = locked(AREA / "notices", BINDING)
    require(prior == collect() and not prior["current_periodic_inputs"], "Changed primary evidence")
    papers = supplemental(prior["records"])
    require(pin(papers) == PLAN and len({p["url"] for p in papers}) == len(papers) == 4,
            "Changed attachment selection")
    return papers


def version(folder, row, *, expected=ENDPOINT):
    require(expected in (ENDPOINT, "prior-results-release", "outlook-notice-exhibit"), "Unknown exhibit endpoint")
    path = folder / (pin(row) + ".json.gz")
    raw = gzip.decompress(path.read_bytes())
    packet = json.loads(raw)
    require(packet["source"] == row and packet["provider"] == "SEC" and packet["endpoint"] == expected
            and canonical(packet) == raw, "Different original receipt or relationship")
    data = packet["data"]
    html = inspect_raw(row["url"], data)
    require(datetime.fromisoformat(data["observed_at"]) > datetime.fromisoformat(row["accepted"]),
            "Invalid receipt clock")
    return html, dict(request=pin(row), evidence=sha256(raw).hexdigest(), body=sha256(html.encode()).hexdigest())


def get(folder, row, *, expected=ENDPOINT):
    import deepstock.web.config  # noqa: F401

    require(expected in (ENDPOINT, "prior-results-release", "outlook-notice-exhibit"), "Unknown exhibit endpoint")

    def capture(provider, endpoint, value, market, restricted=False):
        require((provider, endpoint, market, restricted) == ("SEC", expected, "US", False), "Wrong capture")
        raw = canonical(dict(provider=provider, endpoint=endpoint, source=row, data=value))
        target = folder / (pin(row) + ".json.gz")
        temp = target.with_suffix(".part")
        require(not target.exists(), "Response already present")
        with temp.open("xb") as stream:
            stream.write(gzip.compress(raw, mtime=0))
        temp.rename(target)
        require(gzip.decompress(target.read_bytes()) == raw, "Unverified response")
        return sha256(raw).hexdigest()

    url = row["url"]
    with httpx.Client(timeout=httpx.Timeout(60, connect=5), follow_redirects=False,
                      event_hooks={"request": [allow(url, folder)]}) as http:
        raw = SecClient(http=http, limiter=TokenBucket(1.0), capture=capture, timeout=60)
        client = FairAccessClient(raw, SOURCE / "sec-cooldown.json", backoff=())
        require(client.enabled()[0] and not client.cooldown_until(), "SEC disabled or cooling down")
        time.sleep(1.1)
        result = client.get(expected, url)
        require(client.stats["requests"] == raw.requests == 1 and result.url == url
                and result.http_status == 200 and not result.redirects, "Unapproved SEC response")
        html, receipt = version(folder, row, expected=expected)
        require(receipt["evidence"] == result.capture_version and result.body == html, "Changed attachment bytes")


def capture_all(*, fetch=False):
    rows = queue()
    expected = [pin(r) + ".json.gz" for r in rows]

    def visit():
        found = {p.name for p in DEST.glob("*.json.gz")}
        require(found == set(expected[:len(found)]) and not any(DEST.glob("*.part")), "Unverified prefix")
        observations = []
        for name, row in zip(expected, rows, strict=True):
            if name not in found:
                require(fetch, "Missing prior filing")
                get(DEST, row)
            observations.append(version(DEST, row))
        return observations

    if not fetch:
        return visit()
    with _command_lock(DEST, "exhibits") as acquired:
        require(acquired, "Concurrent SEC capture")
        return visit()


RECEIPTS = "56d4afdf7c1eb30f79db2187ab4c08f986ce18f9b8b99d0c6e1b5d8aa8be5f60"


def report(*, fetch=False):
    papers = capture_all(fetch=fetch)
    require(pin([r for _, r in papers]) == RECEIPTS, "Different prior supplements")
    return dict(proof=RECEIPTS, exhibits=len(papers), plan=PLAN, **LOCKS, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
