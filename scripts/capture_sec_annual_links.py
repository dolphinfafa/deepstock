"""Retrieve only the eight separately filed annual exhibits on the original SEC accessions."""
from __future__ import annotations

import argparse
from datetime import datetime
import gzip
from hashlib import sha256
import json
import re
import shutil

import httpx

from deepstock.data.sec_edgar import SecClient, TokenBucket
from deepstock.data.store import write_json
from deepstock.strategies.cn.auction.forward import _command_lock
from deepstock.strategies.us.sec_events.fair_access import FairAccessClient
from scripts.capture_sec_periodic_pairs import OUTPUT, SOURCE, inspect_raw, pin
from scripts.report_sec_annual_links import INVENTORY, reference, selected
from scripts.report_sec_source_pilot import canonical, require

ENDPOINT = "annual-exhibit-13"


def queue(output):
    source = json.loads((output / "linked-annual" / (INVENTORY + ".json")).read_bytes())
    return selected(source)


def read_version(root, url, source, version):
    require(source["form"] == "10-K" and reference(source, url) == url
            and re.fullmatch("[0-9a-f]{64}", version), "Wrong annual response identity or version")
    raw = gzip.decompress((root / "raw" / (version + ".json.gz")).read_bytes())
    entry = json.loads(raw)
    require(sha256(raw).hexdigest() == version and entry["provider"] == "SEC" and entry["endpoint"] == ENDPOINT,
            "Different annual receipt")
    packet = entry["data"]
    text = inspect_raw(url, packet)
    require(datetime.fromisoformat(packet["observed_at"]) > datetime.fromisoformat(source["accepted"]),
            "Receipt precedes acceptance")
    return text, dict(observed=packet["observed_at"], primary=source["url"], url=url, version=version,
                      body_sha256=sha256(text.encode()).hexdigest())


def archive(root, provider, endpoint, value, market, restricted=False):
    require((provider, endpoint, market, restricted) == ("SEC", ENDPOINT, "US", False), "Unexpected capture")
    body = canonical(dict(provider=provider, endpoint=endpoint, data=value))
    version = sha256(body).hexdigest()
    target = root / "raw" / (version + ".json.gz")
    target.parent.mkdir(exist_ok=True, parents=True)
    if not target.exists():
        temp = target.with_suffix(".part")
        with temp.open("xb") as stream:
            stream.write(gzip.compress(body, compresslevel=5, mtime=0))
        temp.replace(target)
    require(gzip.decompress(target.read_bytes()) == body, "Inconsistent private response")
    return version


def document(root, url, source, client=None):
    require(source["form"] == "10-K" and reference(source, url) == url, "Unlinked annual exhibit")
    path = root / "receipts" / (pin(url) + ".json")
    if not path.exists():
        require(client is not None and shutil.disk_usage(root).free >= 12 * 2**30 + 96 * 2**20,
                "Missing annual receipt or insufficient space")
        result = client.get(ENDPOINT, url)
        require(not result.redirects and result.url == url and result.http_status == 200, "Different SEC response")
        text, ref = read_version(root, url, source, result.capture_version)
        require(text == result.body and datetime.fromisoformat(ref["observed"]) == result.observed_at,
                "Annual observation mismatch")
        write_json(path, ref)
    known = json.loads(path.read_bytes())
    text, actual = read_version(root, url, source, known["version"])
    require(known == actual, "Unexpected attachment evidence")
    return text, actual


def run(output=OUTPUT, fetch=False):
    selection = queue(output)
    root = output / "linked-annual" / "supplement"
    if fetch:
        root.mkdir(parents=True, exist_ok=True)
    summary = root / "manifest.json"
    require(root.is_dir(), "Missing annual capture directory")
    expected = set()

    def guard(request):
        require(request.method == "GET" and str(request.url) in expected, "Unselected or redirected target")
        expected.remove(str(request.url))

    def record(*args, **kwargs):
        return archive(root, *args, **kwargs)

    with _command_lock(root, "capture") as obtained, httpx.Client(
            timeout=httpx.Timeout(60, connect=5), follow_redirects=False, event_hooks={"request": [guard]}) as http:
        require(obtained, "Annual capture active")
        client = None
        if fetch and not summary.exists():
            import deepstock.web.config  # noqa: F401
            raw = SecClient(http=http, limiter=TokenBucket(1.0), capture=record)
            client = FairAccessClient(raw, SOURCE / "sec-cooldown.json", backoff=())
            require(client.enabled()[0] and client.cooldown_until() is None, "SEC gated or in cooldown")
        references = {}
        for url, row in sorted(selection.items()):
            expected = {url}
            _, references[url] = document(root, url, row, client)
            if client:
                print(json.dumps(dict(verified=len(references), **client.stats)), flush=True)
        require(len({r["version"] for r in references.values()}) == 8, "Incomplete annual receipts")
        result = dict(count=len(references), selection=INVENTORY, receipts=pin(references),
                      strategy_input_approved=False, holdout_locked=True, historical_delivery_verified=False)
        if fetch and not summary.exists():
            write_json(summary, result)
        require(json.loads(summary.read_bytes()) == result, "Annual receipts changed")
        return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    print(json.dumps(run(fetch=cli.parse_args().fetch), sort_keys=True))
