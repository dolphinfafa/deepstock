"""Locate six uncovered public announcement intervals after the original controls."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import gzip
from hashlib import sha256
import json
from pathlib import Path

from scripts.cn_control_disclosure_inventory import ORG, ROOT as CONTROL
from scripts.cn_listing_directory import publication
from scripts.cn_preceding_share_inventory import (
    ADDITIONAL, API, DEFAULT, EVIDENCE, KNOWN, PAIRS, PUBLIC, ROOT as EARLIER, SAFETY, digest, load, persist, pin, require,
)
from scripts.report_cn_control_daily import PROOF as SERIES


ROOT = "cn-next-shares-20261228"
SCOPE = [
    ["002357", "20130716", "20131231"], ["002358", "20130716", "20131231"],
    ["002357", "20140101", "20140430"], ["002358", "20140101", "20140430"],
    ["002564", "20160101", "20160430"], ["002563", "20150326", "20150430"],
]
IDENTITIES = {
    "002357": "aaf1b4b01d09114428aa18caee2bafb963ded226482e47a2e9e5a17989732d4e",
    "002358": "f9b5c7cb1ecee7f1d0604f1c17fb299fb570fab9385d272ff2f9b896a068f95f",
    "002563": "a9819a0ea88fad836a1baabe0fbbb4525b4124f1c28237e4100f1cdfe0952456",
    "002564": ORG,
}
PROOFS = {"server": "7d5e4a802d609caa0fc3d49a4de05d62885a19396256714bd799669ebf431de4", "quantitative": "7303fa68df8989b3f61ecc21c1c6df344ecd1a98ea0f1990f99176670307d8a0"}


def overlap(code, start, stop):
    require(date.fromisoformat(start) <= date.fromisoformat(stop), "Unexpected public time range")
    return any(code == c and left <= stop and right >= start for c, left, right in SCOPE)


def queue(orgs):
    require({k: pin(v) for k, v in orgs.items()} == IDENTITIES and len(set(orgs.values())) == 4,
            "Different public issuer assignment")
    return [[c, orgs[c], begin, end] for c, begin, end in SCOPE]


def scan(base, host):
    original = load(base / PAIRS / "queries", PUBLIC)
    names, observed, anchors = {}, {}, {}
    legacy = base / EVIDENCE.name / "raw"
    folders = sorted(set(KNOWN + ADDITIONAL + (EARLIER + "/complete", CONTROL + "/complete")))
    for folder in [*[base / n / "directory" for n in folders], legacy]:
        for path in sorted(folder.glob("*/*.json" if folder == legacy else "*.json")):
            header = json.loads(path.read_bytes())
            if header.get("url") != API:
                continue
            query = header["params"]
            code, _, org = query["stock"].partition(",")
            if code not in IDENTITIES:
                continue
            require(header["http"] == 200 and pin(org) == IDENTITIES[code]
                    and (code not in original["existing"] or org == original["existing"][code])
                    and names.setdefault(code, org) == org, "Different original organization")
            start, end = query["seDate"].replace("-", "").split("~")
            limited = bool(query.get("category") or query.get("searchkey"))
            repeated = overlap(code, start, end)
            require(limited or not repeated, "Full interval overlap requires subtraction")
            compressed = path.with_name(path.name+".gz")
            data = gzip.decompress(compressed.read_bytes())
            sha = sha256(data).hexdigest()
            require((sha if folder == legacy else digest(compressed)) == header["sha256"]
                    and (folder == legacy or path.stem == pin(query)) and header.get("response", sha) == sha,
                    "Changed original public request")
            observed[path.relative_to(base).as_posix()] = [code, start, end, limited, pin(header)]
            if repeated:
                for raw in json.loads(data).get("announcements") or []:
                    row = publication(raw, code, org, start, end)
                    if overlap(code, row[6], row[6]):
                        entry = [code, row[6], pin(row)]
                        require(row[-1] == "dated" and anchors.setdefault(row[1], entry) == entry,
                                "Conflicting original title or announcement")
    if host == "server":
        original = load(base / CONTROL / "full-comparison", SERIES)
        require({c[:6] for c in original["records"]} == names.keys() and len(observed) == 16,
                "Changed control population or prior archive")
    else:
        prior = load(base / ROOT / "inventory", PROOFS["server"])
        require(host == "quantitative" and prior["host"] == "server" and not anchors and len(observed) == 29
                and names.keys() == IDENTITIES.keys()-{"002563"}, "Unexpected local prior records")
        names.update({c: o for c, o, _, _ in prior["queue"] if c == "002563"})
        require(queue(names) == prior["queue"], "Changed server assignment")
    return dict(host=host, inputs=[PUBLIC, SERIES], queue=queue(names), original=observed, anchors=anchors, **SAFETY)


def report(host, *, base=DEFAULT.parent, save=False):
    data = scan(base, host)
    require(pin(data) == PROOFS[host], "Different archive or control history")
    if save:
        persist(base / ROOT / "inventory", data)
    return dict(proof=pin(data), requests=len(data["original"]),
                anchors=Counter(v[0] for v in data["anchors"].values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=list(PROOFS))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
