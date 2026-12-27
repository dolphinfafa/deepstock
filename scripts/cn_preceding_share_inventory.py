"""Inventory older public directory coverage on the original paired review hosts. No calls."""
from __future__ import annotations

import argparse
from datetime import date, timedelta
import gzip
from hashlib import sha256
import json
from pathlib import Path

from scripts.cn_listing_directory import API, EVIDENCE, digest
from scripts.cn_paired_share_inventory import (
    DEFAULT, KNOWN, PUBLIC, ROOT as PAIRS, SAFETY, load, persist, pin, require,
)

ROOT = "cn-earlier-shares-20261228"
SCOPE = {
    "002357": ("20120101", "20130317", "20130715"),
    "002358": ("20120101", "20130317", "20130715"),
    "601126": ("20190101", "20200625", "20201023"),
    "601127": ("20190101", "20200625", "20201023"),
}
ADDITIONAL = (
    "cn-advanced-preceding-20261227/same-day", "cn-advanced-releases-20261227/notices",
    "cn-advanced-releases-20261227/organizations", "cn-comparative-periods-20261227/day-index",
    "cn-comparative-periods-20261227/organizations", "cn-comparative-periods-20261227/unfiltered",
    "cn-missing-chronology-20261227/ipo", "cn-turnover-evidence-20261227/older",
    "cn-002132-revisions-20261228", "cn-issuer-disclosures-20261228", "cn-issuer-updates-20261228",
    PAIRS + "/codes", PAIRS + "/complete", "cn-primary-anchors-20261228", "cn-tied-versions-20261228",
)
SEEN = {"server": "3f00a73f256fe13bd96f0fa073de805ccb2e271d26242cbde314e7438812e35f", "quantitative": "5e8cd8f437a4915bdc52029833cca6bb5beb5a793c0cc6619626ed114869c963"}
QUEUE = "cfb9c2019a278f4c4100cfbf5958c7ad84ff2401446e98538dd36ba433090b11"


def days(source):
    require(pin(source) == PUBLIC and source["host"] == "server", "Different public request")
    results = []
    for code, (first, right, target) in sorted(SCOPE.items()):
        require([code, right, target] in source["days"] and source["existing"][code], "Wrong original pair")
        boundary = right[:4] + "0101"
        for start, stop in ((first, boundary), (boundary, right)):
            last = (date.fromisoformat(stop)-timedelta(days=1)).strftime("%Y%m%d")
            require(first <= start <= last < right < target and first[:4] != right[:4], "Out of historical scope")
            results.append([code, source["existing"][code], start, last])
    return results


def overlaps(code, start, end, filtered):
    first, stop, _ = SCOPE[code]
    require(date.fromisoformat(start) <= date.fromisoformat(end), "Invalid directory window")
    return not filtered and first <= end and start < stop


def scan(base, host):
    source = load(base / PAIRS / "queries", PUBLIC)
    queue = days(source)
    seen = {}
    legacy = base / EVIDENCE.name / "raw"
    dirs = [base / name / "directory" for name in sorted(set(KNOWN + ADDITIONAL))]
    for folder in [*dirs, legacy]:
        for file in sorted(folder.glob("*/*.json" if folder == legacy else "*.json")):
            data = json.loads(file.read_bytes())
            if data.get("url") != API:
                continue
            args = data["params"]
            code, _, issuer = args["stock"].partition(",")
            if code not in SCOPE:
                continue
            interval = args["seDate"].replace("-", "").split("~")
            filtered = bool(args.get("category") or args.get("searchkey"))
            require(len(interval) == 2 and data["http"] == 200 and issuer == source["existing"][code],
                    "Different earlier issuer or response")
            path = file.with_name(file.name + ".gz")
            receipt = sha256(gzip.decompress(path.read_bytes())).hexdigest() if folder == legacy else digest(path)
            require(receipt == data["sha256"] and (folder == legacy or file.stem == pin(args)),
                    "Unverified historical receipt")
            require(not overlaps(code, *interval, filtered), "Earlier all-category coverage requires subtraction")
            seen[file.relative_to(base).as_posix()] = [code, interval, filtered, pin(args), receipt]
    require(host in SEEN and len(queue) == 8 and len(seen) == (14 if host == "server" else 7),
            "Unexpected directory inventory")
    return dict(host=host, source=PUBLIC, queue=pin(queue), prior=seen, **SAFETY)


def request(base):
    source = load(base / PAIRS / "queries", PUBLIC)
    dates = days(source)
    for host, proof in SEEN.items():
        inventory = load(base / ROOT / "inventory", proof)
        require(inventory["host"] == host and inventory["source"] == PUBLIC and inventory["queue"] == pin(dates)
                and all(not overlaps(c, *window, filtered) for c, window, filtered, _, _ in inventory["prior"].values()),
                "Different earlier coverage report")
    return dict(host="server", source=PUBLIC, inventory=SEEN, assignments=dates, **SAFETY)


def report(host, *, base=DEFAULT.parent, save=False):
    if host == "request":
        packet = request(base)
        proof, folder = QUEUE, "requests"
        counts = dict(queries=len(packet["assignments"]))
    else:
        packet = scan(base, host)
        proof, folder = SEEN[host], "inventory"
        counts = dict(earlier=len(packet["prior"]), filtered=sum(row[2] for row in packet["prior"].values()))
    require(pin(packet) == proof, "Changed earlier share coverage")
    if save:
        persist(base / ROOT / folder, packet)
    return dict(host=host, proof=proof, counts=counts, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=[*SEEN, "request"])
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
