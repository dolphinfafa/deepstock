"""Inspect complete all-category directories for the public trading-day evidence review."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from scripts.cn_listing_directory import window
from scripts.cn_paired_share_lookups import (
    DEFAULT, IDENTITY, PUBLIC, ROOT, SAFETY, _command_lock, ask, exact, gate, httpx,
    inspect as previous, load, params, persist, pin, public, publication, read_page, require,
)
from scripts.cn_primary_intervals import title


SPANS = "e046c07ac5e64a0e0e2b48f35bd0c82ed7e4f396339cd8b065d6bdc74d229814"
FIRST = "03c21d5c405eec0ebabff437af7812fa78aff9f015626eb571ce96e708f42c90"
ALL = "a211ca564ceda477cc45692829ebc981161598acede185825aa1c79f5dee9208"
SUMMARY = "finalpage/2020-08-26/1208246294.PDF"
PAGES = 240
MAX_BYTES = 64 * 2**20


def searches(base):
    earlier = public(base)
    stored = load(base / ROOT / "issuers", IDENTITY)
    require(stored == previous(base) and pin(earlier["days"]) == SPANS, "Changed public lookups")
    keys = dict(earlier["existing"])
    for c, result in stored["records"].items():
        if c == "603421":
            d = earlier["lookups"][c]
            doc, receipt = read_page(base / ROOT / "codes", ask(c, d), None)
            only, = doc["announcements"]
            record = publication(only, "", "", d, d)
            require(receipt in stored["pages"].values() and pin([record]) == result["rows"]
                    and record[0] == c and record[1] == SUMMARY and record[7] == "dated"
                    and title(record[2]) == ("20200630", "summary", True) and not result["issuer"],
                    "Different interim summary identity")
            keys[c] = record[5]
        else:
            require(result["issuer"] and result["anchors"], "Unresolved full report identity")
            keys[c] = result["issuer"]
    require(len(keys) == len(set(keys.values())) == 56, "Issuer or organization reused")
    return [(c, keys[c], a, b) for c, a, b in earlier["days"]], stored["records"]


def bound(root, assignments):
    planned = {pin(x): x for c, org, a, b in assignments for p in range(1, 21)
               if (x := params(c, org, a, b, p))}
    def allow(args):
        return planned.get(pin(args)) == args
    authorize = gate(root, PAGES, allow)
    def before(request):
        sizes = sum(len(gzip.decompress(f.read_bytes())) for f in (root / "directory").glob("*.json.gz"))
        require(sizes + 2**22 <= MAX_BYTES, "Insufficient remaining response budget")
        authorize(request)
    return before


def check(rows, assignment, anchors):
    code, org, start, end = assignment
    require(len(rows) == len({v[1] for v in rows})
            and all(v[0] == code and v[5] == org and start <= v[6] <= end for v in rows),
            "Changed identity or date in public history")
    names = {v[1] for v in rows if v[7] == "dated"}
    if code == "603421":
        require(SUMMARY in names and any(v[7] == "dated" and v[6] != "20200826" for v in rows),
                "No other dated publication for the summary issuer")
    elif code in anchors:
        require(set(anchors[code]["anchors"]) <= names, "Original full report missing in broader search")


def collect(base, *, first=False, client=None, progress=False):
    queue, earlier = searches(base)
    root = base / ROOT / "complete"
    require(not (root / "refused.json").exists(), "Earlier directory refusal")
    pages, spans, records, total = {}, [], {}, 0
    for i, assignment in enumerate(queue[:1] if first else queue, 1):
        current, receipts, count = window(root, *assignment, client)
        require(count == len(current) and 1 <= len(receipts) <= 20 and not receipts.keys() & pages.keys(),
                "Incomplete window or same page twice")
        check(current, assignment, earlier)
        for v in current:
            require(v[1] not in records, "Ambiguous document across issuers")
            records[v[1]] = v
        total += sum(len(gzip.decompress((root / "directory" / (k + ".json.gz")).read_bytes())) for k in receipts)
        pages.update(receipts)
        spans.append([*assignment, count, sorted(receipts)])
        require(total <= MAX_BYTES and len(pages) <= PAGES, "Exceeded directory bounds")
        if progress and (i == 1 or i % 8 == 0):
            print("intervals", i, "pages", len(pages), "records", len(records), flush=True)
    if first:
        starts = [json.loads((root / "attempts" / (k + ".json")).read_bytes())["time"] for k in pages]
    else:
        starts = exact(root, pages)
        original = load(base / ROOT / "directories", FIRST)
        require(original == collect(base, first=True), "The first search changed")
    return dict(host="quantitative", identity=IDENTITY, source=PUBLIC, bounds=SPANS, windows=spans,
                pages=pages, starts=sorted(starts), bytes=total, records=records, **SAFETY)


def acquire(base, *, first, authorization, progress=False):
    require(authorization == (PUBLIC, IDENTITY, SPANS), "Unverified scope")
    root = base / ROOT / "complete"
    with _command_lock(root, "history") as owned:
        require(owned, "Concurrent directory query")
        queue, _ = searches(base)
        if not first:
            require(load(base / ROOT / "directories", FIRST) == collect(base, first=True), "Incomplete first check")
        hook = bound(root, queue[:1] if first else queue)
        with httpx.Client(trust_env=False, follow_redirects=False, event_hooks={"request": [hook]}) as client:
            collect(base, first=first, client=client, progress=progress)
    return collect(base, first=first)


def stats(packet):
    return dict(spans=len(packet["windows"]), pages=len(packet["pages"]), records=len(packet["records"]),
                statuses=Counter(v[-1] for v in packet["records"].values()), size=packet["bytes"])


def report(base=DEFAULT.parent, *, first=False, save=False):
    packet = collect(base, first=first)
    require(pin(packet) == (FIRST if first else ALL), "Changed publication history")
    if save:
        persist(base / ROOT / "directories", packet)
    return dict(proof=pin(packet), counts=stats(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--first", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
