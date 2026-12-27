"""Find original action notices for the 70 identified Shenzhen dates only."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

import httpx

from deepstock.data.store import digest
from scripts.cn_listing_directory import (
    API as DIRECTORY, DIRECTORIES, EVIDENCE, params, publication, read_page, window,
)
from scripts.report_cn_band_pairs import DEFAULT, pin, prior_rows, require

FOLDER = "cn-band-announcements-20261227"
SOURCE = "281195361171634ba3a290355278751d6a4479175ff931a751f89ac3819a9eec"
KNOWN = "7323642a8001f55531e5b88b367a77b7fcc08b5daff32d195c561caf430cae84"
IDENTITIES = "185531bebcf4aeadb2cd607f57f218a9ba7aca18d193d500a72ea70135c79ef9"
ENTRY_PROOF = "5aa5814b8183181f82655782c303c41a231e80d754ab66c55d667d75b600a9a7"
EVENTS = "6925be62656d18464b6c4dc56c66b5291aa690ef2b4ce6b03f904a0a7d3aab8b"
PAPERS = {
    "000637": ("20110924", "\u8302\u5316\u5b9e\u534e", "\u6743\u76ca\u5206\u6d3e"),
    "002062": ("20110608", "\u5b8f\u6da6\u5efa\u8bbe", "\u5229\u6da6\u5206\u914d"),
    "002112": ("20110617", "\u4e09\u53d8\u79d1\u6280", "\u6743\u76ca\u5206\u6d3e"),
    "002208": ("20110614", "\u5408\u80a5\u57ce\u5efa", "\u6743\u76ca\u5206\u6d3e"),
}


def subjects(base):
    rows = sorted([d, c] for (d, c), item in prior_rows(base).items()
                  if item["factor"] == "changed" and item["method"] == "unexplained")
    require(len(rows) == 70 and all("20110503" <= d <= "20140425" and c.endswith(".SZ") for d, c in rows),
            "Different action set")
    return rows


def historical(base, codes, *, directories=DIRECTORIES):
    legacy = base / EVIDENCE.name / "raw"
    mapping, refs = defaultdict(set), {}
    for folder in [base / k / "directory" for k in directories] + [legacy]:
        for meta in sorted(folder.glob("*/*.json" if folder == legacy else "*.json")):
            head = json.loads(meta.read_bytes())
            if head.get("http") != 200 or head.get("url") != DIRECTORY:
                continue
            path = meta.with_name(meta.name + ".gz")
            raw = gzip.decompress(path.read_bytes())
            batch = [r for r in json.loads(raw).get("announcements") or [] if r["secCode"] in codes]
            if not batch:
                continue
            params = head["params"]
            version = sha256(raw).hexdigest() if folder == legacy else digest(path)
            require(head["sha256"] == version and (folder == legacy or pin(params) == meta.stem),
                    "Unverified historical key")
            first, last = (s.replace("-", "") for s in params["seDate"].split("~"))
            for item in batch:
                key = item["secCode"]
                org = str(item["orgId"])
                require(item["orgId"] and re.fullmatch("[0-9a-zA-Z]+", org)
                        and (not params["stock"] or params["stock"] == key + "," + org)
                        and "20100101" <= first <= last <= "20201231", "Mismatched issuer identity")
                mapping[key].add(org)
            refs[meta.relative_to(base).as_posix()] = [pin(params), version]
    return mapping, refs


def keys(root, base, events, client=None):
    codes = {c[:6] for d, c in events}
    mapping, prior = historical(base, codes)
    require(len(mapping) == 64 and pin({c: sorted(k) for c, k in mapping.items()}) == KNOWN
            and pin(prior) == SOURCE and all(len(v) == 1 for v in mapping.values())
            and codes - mapping.keys() == PAPERS.keys(), "Different prior action issuers")
    orgs = {code: next(iter(keys)) for code, keys in mapping.items()}
    entries, lookup = {}, {}
    for code, (day, name, title) in sorted(PAPERS.items()):
        require(any(c[:6] == code and 0 < (date.fromisoformat(d) - date.fromisoformat(day)).days <= 30
                    for d, c in events), "Lookup outside action window")
        args = dict(params(code, "lookup", day, day, 1), searchkey=name, stock="")
        doc, proof = read_page(root, args, client)
        batch = doc.get("announcements") or []
        require(len(batch) == doc["totalAnnouncement"] <= 30, "Incomplete dated issuer search")
        rows = [publication(v, "", "", day, day) for v in batch if v["secCode"] == code]
        named = {v["adjunctUrl"] for v in batch if v["secName"] == name and v["secCode"] == code}
        candidates = [v for v in rows if v[1] in named and title in v[2] and v[7] == "dated"]
        require(len(candidates) == 1 and {v[5] for v in rows} == {candidates[0][5]}, "Unverified action notice")
        orgs[code] = candidates[0][5]
        lookup[pin(args)] = proof
        entries[code] = candidates[0][1]
    require(len(orgs) == len(set(orgs.values())) == 68, "Historical identity conflict")
    return orgs, entries, lookup


ACTION = re.compile("\u9664\u6743|\u9664\u606f|\u5206\u6d3e|\u6d3e\u606f|\u914d\u80a1|\u5206\u7ea2|\u5229\u6da6\u5206\u914d|\u73b0\u91d1\u7ea2\u5229|\u9001\u80a1|\u8f6c\u589e|\u8f6c\u80a1")
WARNING = re.compile("\u53d6\u6d88|\u66f4\u6b63|\u4f5c\u5e9f|\u8865\u5145|\u4fee\u8ba2|\u66f4\u65b0|\u64a4\u9500|\u53d8\u66f4|\u8c03\u6574")


def history(base, *, fetch=False, progress=False):
    root = base / FOLDER
    if fetch:
        root.mkdir(mode=0o700, exist_ok=True)
    events = subjects(base)
    require(pin(events) == EVENTS, "Wrong action dates")
    receipts, found, links, other = {}, {}, {}, {}
    with httpx.Client(follow_redirects=False) as http:
        reader = http if fetch else None
        orgs, entries, lookup = keys(root, base, events, reader)
        require(pin(orgs) == IDENTITIES and pin(lookup) == ENTRY_PROOF, "Different action identities")
        for idx, (day, symbol) in enumerate(events, 1):
            code = symbol[:6]
            first = (date.fromisoformat(day) - timedelta(days=30)).strftime("%Y%m%d")
            rows, proofs, _ = window(root, code, orgs[code], first, day, reader)
            require(not receipts.keys() & proofs.keys()
                    and (code not in entries or entries[code] in {r[1] for r in rows}),
                    "Duplicate query or absent original")
            name = day + "-" + code
            receipts.update(proofs)
            found[name] = rows
            links[name] = [v for v in rows if ACTION.search(v[2])]
            other[name] = [v for v in rows if WARNING.search(v[2]) and v not in links[name]]
            if progress and (idx == 1 or idx % 10 == 0):
                print(json.dumps(dict(windows=idx, pages=len(receipts), rows=sum(map(len, found.values())))), flush=True)
    result = dict(cases=EVENTS, identities=IDENTITIES, original=SOURCE, lookup=ENTRY_PROOF,
                  pages=len(receipts), receipts=pin(receipts), row_count=sum(map(len, found.values())),
                  versions=pin(found), states=Counter(v[7] for rows in found.values() for v in rows),
                  subjects=Counter(len(v) for v in links.values()), actions=pin(links), warnings=pin(other),
                  extra=sum(map(len, other.values())), strategy_input_approved=False,
                  holdout_locked=True, outcomes_examined=False)
    return result, links, other, found


def related(extra, actions):
    result = {}
    for group in (actions, extra):
        for k, rows in sorted(group.items()):
            day, code = k.split("-")
            for r in rows:
                if group is extra and "\u4e34\u65f6\u516c\u544a" not in r[2] and "\u4e34\u65f6\u62a5\u544a" not in r[2]:
                    continue
                require(r[0] == code and r[7] == "dated" and r[6] <= day and r[1] not in result,
                        "Repeated or inconsistent action title")
                result[r[1]] = [code, r[6], r[4]]
    return result


def export(base):
    from deepstock.data.store import write_json
    from scripts.capture_cn_band_announcements import SOURCES

    meta, actions, extra, _ = history(base)
    require(pin(meta) == "3d7e18dfb3e10fb0b53a0681b81431fd0c4a93e5bbfa7d0eb232c63ae4629153",
            "Different title archive")
    selected = related(extra, actions)
    require(pin(selected) == SOURCES and len(selected) == 73, "Different action PDF set")
    output = base / FOLDER / "subjects.json"
    if not output.exists():
        write_json(output, selected)
    require(json.loads(output.read_bytes()) == selected, "Changed exported set")
    return dict(meta, subjects_sha256=SOURCES)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--export", action="store_true")
    args = cli.parse_args()
    require(not (args.fetch and args.export), "Export is offline only")
    result = export(args.base) if args.export else history(args.base, fetch=args.fetch, progress=args.progress)[0]
    print(json.dumps(result, sort_keys=True))
