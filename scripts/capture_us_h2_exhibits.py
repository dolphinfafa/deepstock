"""Original SEC Exhibit 99 files for the fixed 2024 Item 5.02 sample, on the collection host only."""
from __future__ import annotations

import argparse
from datetime import datetime
import gzip
from hashlib import sha256
import json
import shutil
import time

import httpx

from deepstock.data.sec_edgar import MAX_BODY_BYTES, SecClient, TokenBucket
from deepstock.strategies.cn.auction.forward import _command_lock
from deepstock.strategies.us.sec_events.fair_access import FairAccessClient
from scripts.capture_sec_intervening_exhibits import version as earlier
from scripts.capture_sec_notice_exhibits import DEST as PAST, ENDPOINT as OLD
from scripts.capture_sec_periodic_pairs import (
    ARCHIVE_CHECKS, BASE, SOURCE, canonical, history, inspect_raw, sessions,
)
from scripts.capture_sec_spacing_supplement import allow
from scripts.report_cn_dated_repairs import load
from scripts.report_sec_departure_context import submission
from scripts.report_us_h2_exhibit_inventory import (
    AREA, EVIDENCE, GUARDS, PUBLIC, ROOT, digest, document_url, inventory, persist, pin, require,
)


TARGETS = "6a821d735a15f151bc8134fe871a48043bfbfc205792fbc6e1dba49b39504f76"
REMAINDER = "2dcd1d023e030d4d484d8d80bda4b6abcc34cf5421d4844d43580bac93e3ba2e"
SHARED = "fe17694958e7b4ccfca4176170a013c77ecbe98b2ae6b160f4738d6c52c2c44d"
SEARCH = {
    "sec-spacing-supplement-20261227/between/supplements": "bdbc86a7a8189d0643de04e3900c3b3878f1fd56b72529f14481e33f675e407f",
    "sec-pairs-20261226/prior-outlook/releases": "71f00e08fc13c547897e392bff191c1c0dbf4c086f2cf17a613fe3e9d04ebdf5",
    "sec-pairs-20261226/prior-outlook/notices/exhibits": "d34927d149d24e50a2929e60e625b97c3fad7645f8fc417bd14bf41afcff1ea1",
    "sec-pairs-20261226/linked-annual/supplement/raw": "061304299eba2c72d18bfe962d7633d9dd0c5b1252897c5f78fa35b71b74ab9a",
}
NEW = "h2-same-accession-99"
DEST = BASE / AREA / "exhibits"
PLAN = "80498e31680977742e519fdbf3476ccd01e490ad2faf67afc740ced6410b8466"
CLOCKS = "33a8e4309acf91eec158b643e743c6b30a4f97525ee09d10fff8807dbc60ab46"
RECEIPTS = "5fd889566eb09275c1cc6246b9293e7c254500284462cbe5e9ddd8fc524f629f"
BUDGET = 100 * 2**20


def acceptance(rows):
    config = SOURCE / "calibration.json"
    require(digest(config) == ARCHIVE_CHECKS[config.name], "Different SEC clock calibration")
    mode = json.loads(config.read_bytes())["mode"]
    result = []
    for row in rows:
        c, k, day = row["filing"]
        doc, filed, raw, _ = submission(SOURCE, int(c), k)
        stamp = history.bulk_acceptance_to_utc(raw, mode)
        require(filed == day and "2024-01-01" <= stamp.astimezone(sessions.NEW_YORK).date().isoformat()
                <= day <= "2024-12-31" and stamp < datetime.fromisoformat(row["observed"]),
                "Unverified 2024 acceptance date")
        result.append(dict(filing=row["filing"], accepted=stamp.isoformat(), primary=doc))
    return dict(host="quantitative", public=PUBLIC, records=result, **GUARDS)


def collect(rows, times):
    """Only labelled attachments in the original accession and retained issuer directory."""
    queue = []
    for i, (r, stamp) in enumerate(zip(rows, times, strict=True)):
        cik, acc, filed = r["filing"]
        require(r["filing"] == stamp["filing"], "Changed public filing index")
        primary = document_url(r["archive"], acc, stamp["primary"])
        for name, item in sorted(r["links"]["documents"].items()):
            if item["status"] != "label":
                continue
            url = document_url(r["archive"], acc, name)
            require(url.rsplit("/", 1)[0] == primary.rsplit("/", 1)[0] and url != primary
                    and name.lower().endswith((".htm", ".html")) and not any(c in name for c in "%/?#"),
                    "Unexpected file location")
            queue.append(dict(i=i, accession=acc, cik=cik, directory=r["archive"], filed=filed,
                              accepted=stamp["accepted"], url=url, primary=r["version"], label=pin(item)))
    return queue


def legacy(rows, urls):
    prior = BASE / "sec-news-20261225"
    for r in rows:
        acc = r["filing"][1]
        for role in ["receipts", "extra"]:
            path = prior / role / (acc + ".json")
            if path.exists():
                data = json.loads(path.read_bytes())
                papers = data["exhibits"] if role == "receipts" else data
                require(not any(document_url(r["archive"], acc, name) in urls for name in papers),
                        "Pilot exhibit available")
    linked = {}
    for folder, sha in SEARCH.items():
        seen = set()
        for f in (BASE / folder).glob("*.json.gz"):
            blob = json.loads(gzip.decompress(f.read_bytes()))
            url = blob["data"]["url"]
            require(url not in seen, "Overlapping legacy receipt")
            seen.add(url)
            if url in urls:
                require(f.parent == PAST and blob["endpoint"] == OLD and pin(blob) == SHARED
                        and url not in linked, "Different or repeated existing receipt")
                linked[url] = blob
        require(pin(sorted(seen)) == sha, "Changed supplemental exhibits")
    return linked


def queue():
    sample, symbols = inventory(ROOT)
    base = BASE / AREA
    require(sample == load(base / "exhibit-inventory", EVIDENCE) and symbols == load(base / "public-symbols", PUBLIC),
            "Different original 2024 inventory")
    rows = sample["records"]
    clocks = acceptance(rows)
    planned = collect(rows, clocks["records"])
    urls = {r["url"] for r in planned}
    require(len(planned) == len(urls) == 67 and pin(sorted(urls)) == TARGETS, "Unexpected departure exhibit")
    existing = legacy(rows, urls)
    saved, missing = {}, []
    for row in planned:
        if row["url"] not in existing:
            missing.append(row)
            continue
        old = existing[row["url"]]
        prior = old["source"]
        require(prior["accession"] == row["accession"] and int(prior["cik"]) == row["directory"]
                and prior["filed"] == row["filed"]
                and datetime.fromisoformat(prior["accepted"]) == datetime.fromisoformat(row["accepted"]),
                "Existing exhibit not bound to the same SEC filing")
        html, receipt = earlier(PAST, prior, expected=OLD)
        saved[row["url"]] = (html, dict(request=row, reuse=SHARED, evidence=receipt["evidence"],
                                        observed=old["data"]["observed_at"], body=receipt["body"]))
    require(len(saved) == 1 and len(missing) == 66 and pin(sorted(urls - saved.keys())) == REMAINDER,
            "Changed residual SEC URLs")
    return clocks, planned, missing, saved


def preflight():
    clocks, planned, missing, saved = queue()
    return dict(proof=pin(missing), clocks=pin(clocks), targets=len(planned), reused=len(saved),
                requests=len(missing), space=shutil.disk_usage(BASE).free // 2**20, **GUARDS)


def verify(data, row):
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
        require(receipt["evidence"] == result.capture_version and result.body == html, "Changed SEC attachment")


def gather(missing, *, fetch=False, progress=False):
    require(pin(missing) == PLAN and not any(DEST.glob("*.part")) and not (DEST / "blocked.json").exists(),
            "Changed queue, unfinished file or refusal")
    files = set(DEST.glob("*.json.gz"))
    require(files == {path(row) for row in missing[:len(files)]}, "Unverified receipt prefix")
    current, total, last = {}, 0, None
    for index, row in enumerate(missing):
        name = path(row)
        if name not in files:
            require(fetch and total + MAX_BODY_BYTES <= BUDGET, "Missing exhibit or insufficient allowance")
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
        if progress and (index < 2 or (index+1) % 10 == 0):
            print("verified", index+1, "bytes", total, "last", stamp.isoformat(), flush=True)
    return current, total


def all_files(*, fetch=False, save=False, progress=False):
    clocks, planned, missing, saved = queue()
    require(pin(clocks) == CLOCKS and pin(missing) == PLAN, "Different SEC queue or acceptance times")
    if save:
        persist(BASE / AREA / "public-acceptance", clocks)
    if fetch:
        with _command_lock(DEST, "same-accession") as exclusive:
            require(exclusive, "Concurrent SEC collection")
            gather(missing, fetch=True, progress=progress)
    current, size = gather(missing)
    require(not saved.keys() & current.keys() and len(current) + len(saved) == len(planned), "Wrong coverage")
    files = saved | current
    ordered = [files[q["url"]] for q in planned]
    records = [item for _, item in ordered]
    require(planned == [r["request"] for r in records] and len({r["evidence"] for r in records}) == len(planned),
            "Different observed selection")
    packet = dict(host="quantitative", selection=EVIDENCE, clocks=CLOCKS, plan=PLAN, records=records,
                  new_bytes=size, **GUARDS)
    return packet, ordered


def report(*, fetch=False, save=False, progress=False):
    packet, ordered = all_files(fetch=fetch, save=save, progress=progress)
    require(pin(packet) == RECEIPTS, "Changed SEC receipts")
    if save:
        persist(BASE / AREA / "exhibit-receipts", packet)
    return dict(proof=pin(packet), size=packet["new_bytes"], clocks=CLOCKS, exhibits=len(ordered),
                reused=sum(bool(r["reuse"]) for _, r in ordered), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--inventory", action="store_true")
    opts = vars(cli.parse_args())
    if opts.pop("inventory"):
        require(not any(opts.values()), "Read-only SEC inventory")
        output = preflight()
    else:
        output = report(**opts)
    print(json.dumps(output, sort_keys=True))
