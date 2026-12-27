"""Check six historical public issuer identifiers independently of the paired market rows."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
from urllib.parse import parse_qsl

import httpx

from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.cn_listing_directory import API, params, publication, read_page
from scripts.cn_paired_share_inventory import (
    DEFAULT, INVENTORY, LOOKUP, PUBLIC, ROOT, SAFETY, load, persist, pin, require,
)
from scripts.report_cn_component_catalog import CATEGORIES
from scripts.report_cn_interim_comparisons import full_report


SPACE = 12 * 2**30 + 64 * 2**20
IDENTITY = "0ff6ec8f082bac07ce654412da14f9acf64ef44be0d9dd07bfae16c6b5a19876"


def public(base):
    packet = load(base / ROOT / "queries", PUBLIC)
    require(packet["source"] == INVENTORY and packet["host"] == "server" and packet["lookups"] == LOOKUP
            and len(packet["existing"]) == 50 and not packet["existing"].keys() & LOOKUP.keys()
            and len(packet["days"]) == 56 and {v[0] for v in packet["days"]} == LOOKUP.keys() | packet["existing"].keys(),
            "Different scope for public lookups")
    return packet


def ask(code, day):
    require(LOOKUP.get(code) == day, "Unrelated publication day")
    return dict(params(code, "lookup", day, day, 1), stock="", searchkey=code, category=CATEGORIES)


def identified(code, day, packet):
    rows = packet.get("announcements") or []
    require(type(packet["totalAnnouncement"]) is int and len(rows) == packet["totalAnnouncement"] <= 30
            and len({(v["secCode"], v["adjunctUrl"]) for v in rows}) == len(rows), "Incomplete dated lookup")
    group = [publication(v, "", "", day, day) for v in rows if v["secCode"] == code]
    ids = set(v[5] for v in group)
    require(len(ids) <= 1 and all(re.fullmatch("[0-9a-zA-Z]+", v) for v in ids), "Competing issuer keys")
    periods = ["20181231", "20190331"] if code == "601838" else ["20200630"]
    examples = [r[1] for r in group if r[-1] == "dated" and any(full_report(r[2], p) for p in periods)]
    return dict(total=len(rows), matches=len(group), rows=pin(group), anchors=sorted(examples),
                issuer=next(iter(ids)) if examples else None)


def gate(root, limit, approve):
    """Record the attempt before a request. A previous, unsuccessful attempt remains terminal."""
    def check(request):
        fields = parse_qsl(request.content.decode("ascii"), keep_blank_values=True, strict_parsing=True)
        args = dict(fields)
        require(request.method == "POST" and str(request.url) == API and len(args) == len(fields)
                and approve(args) and not (root / "refused.json").exists() and shutil.disk_usage(root).free > SPACE,
                "Unapproved directory request")
        folder = root / "attempts"
        folder.mkdir(exist_ok=True)
        require(len(list(folder.glob("*.json"))) < limit, "Public directory page limit")
        with (folder / (pin(args) + ".json")).open("x", encoding="ascii") as f:
            json.dump(dict(key=pin(args), time=datetime.now(timezone.utc).isoformat()), f)
    return check


def exact(root, pages):
    for folder, extension in (("attempts", ".json"), ("directory", ".json"), ("directory", ".json.gz")):
        names = {p.name for p in (root / folder).glob("*" + extension)}
        require(names == {k + extension for k in pages}, "Incomplete or unexpected directory files")
    moments = []
    for k in pages:
        attempt = json.loads((root / "attempts" / (k + ".json")).read_bytes())
        receipt = json.loads((root / "directory" / (k + ".json")).read_bytes())
        begin = datetime.fromisoformat(attempt["time"])
        end = datetime.fromisoformat(receipt["received_at"])
        require(begin.utcoffset() is not None and begin <= end and attempt["key"] == k, "Unverified query time")
        moments.append((begin, end))
    ordered = sorted(moments)
    require(all((b[0] - a[1]).total_seconds() >= 1.24 for a, b in zip(ordered, ordered[1:])),
            "Unverified serial delay")
    return [v[0].isoformat() for v in ordered]


def inspect(base, client=None):
    earlier = public(base)
    root = base / ROOT / "codes"
    require(not (root / "refused.json").exists(), "Previous refusal")
    records, pages = {}, {}
    for c, day in sorted(LOOKUP.items()):
        args = ask(c, day)
        data, receipt = read_page(root, args, client)
        records[c] = identified(c, day, data)
        pages[pin(args)] = receipt
    stamps = exact(root, pages)
    assigned = [v["issuer"] for v in records.values() if v["issuer"]]
    require(len(set(assigned)) == len(assigned) and not set(assigned) & set(earlier["existing"].values()),
            "Repeated issuer")
    return dict(host="quantitative", public=PUBLIC, pages=pages, starts=stamps, records=records, **SAFETY)


def acquire(base, selection):
    require(selection == PUBLIC, "Scope not verified")
    expected = [ask(k, v) for k, v in LOOKUP.items()]
    root = base / ROOT / "codes"
    with _command_lock(root, "codes") as owned:
        require(owned, "Concurrent identity check")
        hooks = {"request": [gate(root, 6, lambda q: q in expected)]}
        with httpx.Client(trust_env=False, follow_redirects=False, event_hooks=hooks) as client:
            inspect(base, client)
    return inspect(base)


def report(base=DEFAULT.parent, *, save=False):
    packet = inspect(base)
    require(pin(packet) == IDENTITY, "Different lookup evidence")
    if save:
        persist(base / ROOT / "issuers", packet)
    return dict(proof=IDENTITY, pages=len(packet["pages"]),
                counts=Counter("found" if r["issuer"] else "no_result" for r in packet["records"].values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
