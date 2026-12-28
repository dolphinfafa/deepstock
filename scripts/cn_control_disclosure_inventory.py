"""Identify 002564 in the original archive and require both prior inventories before any request."""
from __future__ import annotations

import argparse
from datetime import datetime
import gzip
import json
from pathlib import Path

from scripts.cn_listing_directory import publication
from scripts.cn_paired_share_titles import observation, resolve, stores
from scripts.cn_preceding_share_inventory import (
    ADDITIONAL, API, DEFAULT, EVIDENCE, KNOWN, ROOT as EARLIER, SAFETY, digest, load, persist, pin, require,
)


ROOT = "cn-control-shares-20261228"
CODE = "002564"
ORG = "f3f5e76496615ce2ae4de4eed7954f140d31b45bf37a837a6fe1604be449ba25"
PRIOR = "46fa2d798f2123b883206a1bec673a3a12d811e88e9f8eb59534ceaab8c891d8"
COVERAGE = "973469835f70f8bd301720c5b89b6fa6c5f537cd10388b0f89e4adbf02208fd4"
ORIGINAL = "11ab8eb4eff7a84a79ad63dc9e56f0a3fc89b01de3d3af1669455cfbfd4d3179"
LOCAL = "f61cd9d8b6d4894663b198bd62691807181b39c8f8d4be5525f5c44a970301ca"


def assignments(org):
    require(pin(org) == ORG, "Unverified issuer")
    return [[CODE, org, str(y)+"0101", str(y)+"1231"] for y in (2015, 2014, 2013)]


def earlier(base, host):
    legacy = base / EVIDENCE.name / "raw"
    roots = sorted(set(KNOWN + ADDITIONAL + (EARLIER + "/complete",)))
    anchors = {}
    count = 0
    key = None
    for folder in [*[base / n / "directory" for n in roots], legacy]:
        for file in sorted(folder.glob("*/*.json" if folder == legacy else "*.json")):
            header = json.loads(file.read_bytes())
            if header.get("url") != API:
                continue
            args = header["params"]
            code, _, org = args["stock"].partition(",")
            if code != CODE:
                continue
            count += 1
            payload = file.with_name(file.name + ".gz")
            require(host == "server" and folder != legacy and count == 1 and pin(header) == PRIOR and
                    header["http"] == 200 and datetime.fromisoformat(header["received_at"]).utcoffset() is not None
                    and args["category"] and not args["searchkey"] and args["seDate"] == "2015-04-01~2017-02-28"
                    and int(args["pageNum"]) == 1 and pin(args) == file.stem and digest(payload) == header["sha256"]
                    and pin(org) == ORG, "Changed inventory or earlier unfiltered overlap")
            data = json.loads(gzip.decompress(payload.read_bytes()))
            rows = [publication(r, CODE, org, "20150401", "20170228") for r in data["announcements"]]
            require(len({v[1] for v in rows}) == data["totalAnnouncement"] == len(rows) == 16
                    and all(r[-1] == "dated" for r in rows), "Incomplete earlier issuer record")
            anchors = {v[1]: pin(v) for v in rows if v[6] <= "20151231"}
            key = org
    require((host, count, len(anchors)) in {("server", 1, 8), ("quantitative", 0, 0)},
            "Missing or additional organization")
    return (key, anchors) if count else (None, {})


def files(base, previous):
    roots = [s for s in stores(base) if s != base / ROOT / "additional"]
    return {p: observation(*found) for p in sorted(previous) if (found := resolve(p, roots))}


def server(base):
    controls = load(base / EARLIER / "control-dates", COVERAGE)
    disputed = [r for r in controls["controls"] if r["different"]]
    require(len(disputed) == 53 and all(r["code"] == CODE+".SZ" for r in disputed), "Changed control observations")
    org, anchors = earlier(base, "server")
    return dict(host="server", prior=PRIOR, coverage=COVERAGE, queue=assignments(org),
                anchors=anchors, held=files(base, anchors), **SAFETY)


def quantitative(base):
    original = load(base / ROOT / "inventory", ORIGINAL)
    require(original["host"] == "server" and original["prior"] == PRIOR and original["coverage"] == COVERAGE
            and original["queue"] == assignments(original["queue"][0][1]) and len(original["anchors"]) == 8
            and earlier(base, "quantitative") == (None, {}), "Changed server or local evidence")
    return dict(host="quantitative", prior=ORIGINAL, held=files(base, original["anchors"]), **SAFETY)


def report(host, base=DEFAULT.parent, *, save=False):
    require(host in {"server", "quantitative"}, "Unexpected evidence host")
    packet = server(base) if host == "server" else quantitative(base)
    require(pin(packet) == (ORIGINAL if host == "server" else LOCAL), "Unverified historical coverage")
    if save:
        persist(base / ROOT / "inventory", packet)
    return dict(proof=pin(packet), held=len(packet["held"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=["server", "quantitative"])
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
