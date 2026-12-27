"""Verify the fixed supplementary cover archive and read its ten-page introductions on the collection host."""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path
import shutil

import httpx

from scripts.capture_cn_advanced_documents import Bounded, _command_lock, observation, refusal, retrieve, write_json
from scripts.cn_advanced_identity import CATEGORIES, PAIR, earlier, fetch_page, params
from scripts.cn_listing_directory import publication
from scripts.cn_public_reports import resolve
from scripts.report_cn_advanced_covers import read_rows
from scripts.report_cn_other_readings import DEFAULT, SAFETY, persist, pin, require, stores
from scripts.report_cn_prior_links import validate

FOLDER = "cn-primary-anchors-20261228"
QUERY = ("002347", "9900010349", "20100101", "20100930")
PAGE = "0a97ee7df1a57fa25ffe1a6bf8957e6c4a7e2abf51d9fb61ccc0cd632d9426b6"
ROWS = "11ad26e86aa2fdc1c7594cbb9c4a4b9fefc75ab05a230a9cb2097f50fb7fb1bc"
CHOICES = "a75aa9c8830d837ad56962ce0d2892c4a1489f9ebc9365d8316b568b15782b9b"
PATHS = "582e50ce29be7f02a5e538d174dbd9819d14bd11d7b8d22ee181feb4c02646bc"
SCOPE = "9ea5a736a0b691487b671b2eb0d0c063c01235bd3502619ff12fb101edcaac65"
PRIOR = "6f6dfe2db5161d92a2004107dc5788d7ad803ae46da654c273ddbf88e4baf551"
SERVER = "f3be8d93eb72ae94bd190c7b5e2f2e1031bc461df32d082566ee58b2fef935e4"
REQUESTS = "5c16dea1630b6573f589021900236137b5787f9f0672d35bbbee79cbb6dd7510"
REVIEW = "fa45a15106c752e9575dd1a8a05155b5abc557107256e7c23e8a30ad14a4b132"
COVERS = "6b0052351fb02e5465ca563de539d9f04ac48b23d5266f775ab028564e0fe1f2"
LIMIT = 24 * 2**20
EACH = 8 * 2**20


def verify_page(root):
    args = dict(params(*QUERY, CATEGORIES, 1), category=PAIR)
    path, digest = fetch_page(root, args, None)
    doc = json.loads(gzip.decompress(path.read_bytes()))
    require(digest == PAGE and len(doc["announcements"]) == doc["totalAnnouncement"] == 4,
            "Different 002347 archive")
    rows = [publication(r, *QUERY) for r in doc["announcements"]]
    require(pin(rows) == ROWS and all(r[-1] == "dated" for r in rows), "Issuer calendar changed")
    item = dict(code=QUERY[0], organization=QUERY[1], day="20101026", period="20100930")
    group = earlier(item, [r[:6] for r in rows])
    require(pin(group) == CHOICES and not group["warnings"], "Different 002347 prior terms")
    return group


def verify_scope(evidence, group):
    scopes = evidence["scope"]
    present = evidence["server"]
    additions = evidence["requests"]
    require(len(scopes) == 76 and pin(scopes) == SCOPE and pin(sorted(scopes)) == PATHS
            and len(present) == 2 and pin(present) == SERVER and present.keys() <= scopes.keys()
            and len(additions) == 10 and pin(additions) == REQUESTS and not (present.keys() & additions.keys())
            and all(scopes.get(p) == v for p, v in additions.items())
            and all(additions.get(r["path"]) == r for r in group["chosen"]), "Wrong prior or additional scope")
    return scopes, additions


def local_inventory(base):
    root = base / FOLDER
    group = verify_page(root)
    raw = json.loads((root / "scope.json").read_bytes())
    scopes, additions = verify_scope(raw, group)
    roots = [p for p in stores(base) if p != root]
    held = {p: record for p in sorted(scopes) if (record := resolve(p, roots))}
    selection = {p: scopes[p] for p in sorted(held.keys() | additions.keys())}
    require(len(held) == 21 and pin({p: v[1] for p, v in held.items()}) == PRIOR
            and not held.keys() & additions.keys() and not held.keys() & raw["server"].keys()
            and pin(selection) == REVIEW, "Different source host or duplicate request")
    return held, additions, selection, group


def verified_size(entries):
    require(all(0 < v[2] <= EACH for v in entries.values()), "Individual cover limit exceeded")
    total = sum(v[2] for v in entries.values())
    require(total <= LIMIT, "Combined cover limit exceeded")
    return total


def recorded(root, requests, client=None):
    require(pin(requests) == REQUESTS and not (root / "refused.json").exists(), "Unknown or refused request")
    ledger = root / "ledger.json"
    entries = {p: observation(*v) for p in requests if (v := resolve(p, [root]))}
    used = verified_size(entries)
    for p in sorted(requests):
        if p in entries:
            continue
        capacity = min(EACH, LIMIT-used, shutil.disk_usage(root).free - 12*2**30)
        require(client is not None and not ledger.exists() and capacity > 0, "Archive incomplete or low storage")
        entries[p] = observation(*retrieve(Bounded(client, capacity), p, root))
        used = verified_size(entries)
    if client is not None and not ledger.exists():
        write_json(ledger, entries)
    require(ledger.exists() and entries == json.loads(ledger.read_bytes()), "Changes to a retained cover receipt")
    return entries


def acquire(base, register):
    """One-time bounded collection only. The report entry point is always offline."""
    root = base / FOLDER
    with _command_lock(root, "covers") as ok:
        require(ok, "Already in use")
        verify_scope(register, verify_page(root))
        path = root / "scope.json"
        if not path.exists():
            write_json(path, register)
        require(json.loads(path.read_bytes()) == register, "Scope already sealed")
        _, additions, _, _ = local_inventory(base)
        with httpx.Client(follow_redirects=False, event_hooks={"response": [lambda r: refusal(root, r)]}) as h:
            captured = recorded(root, additions, h)
        return dict(files=len(captured), size=verified_size(captured), receipt=pin(captured))


def inspect(base):
    root = base / FOLDER
    earlier_files, additions, selected, group = local_inventory(base)
    extra = recorded(root, additions)
    files = {p: observation(*v) for p, v in earlier_files.items()} | extra
    manifest = {p: [r["period"], r["code"], r["kb"]] for p, r in selected.items()}
    readings = read_rows("previous", manifest, files, stores(base), pin(manifest))
    require(readings["host"] == "quantitative" and readings["records"].keys() == selected.keys(),
            "Invalid additions to cover register")
    records = {p: dict(z, valid=validate(z, selected[p]), sha=files[p][0])
               for p, z in readings["records"].items()}
    return dict(host="quantitative", directory=group, prior=PRIOR, server=SERVER, scope=SCOPE, public=REVIEW,
                additional=pin(extra), size=verified_size(extra), texts=readings["texts"], ledger=files,
                records=records, **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = inspect(base)
    require(pin(packet) == COVERS, "Changed retained identity evidence")
    if save:
        persist(base / FOLDER / "covers", packet)
    return dict(proof=pin(packet), records=len(packet["records"]), size=packet["size"],
                eligible=sum(r["valid"] for r in packet["records"].values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
