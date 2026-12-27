"""Verify the eight bounded upstream announcement periods of the two fixed pairs."""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path

from scripts.cn_paired_share_windows import (
    ALL as ORIGINAL, MAX_BYTES, _command_lock, check, exact, gate, httpx, params, stats, window,
)
from scripts.cn_preceding_share_inventory import (
    DEFAULT, PAIRS, PUBLIC, QUEUE, ROOT, SAFETY, SEEN, days, load, persist, pin, require,
)

FIRST = "6475eac7b56511ab998bad783a3966530e78f809297b95982c5e03ce03920add"
ALL = "d2d685db71dcfee3cfe678d2f1103d11c99d06a6339550062a7d05e05d63f5ed"
MAX_PAGES = 160
PER_SPAN = 40


def assignments(base):
    expected = days(load(base / PAIRS / "queries", PUBLIC))
    local = load(base / ROOT / "inventory", SEEN["quantitative"])
    request = dict(host="server", source=PUBLIC, inventory=SEEN, assignments=expected, **SAFETY)
    original = load(base / PAIRS / "directories", ORIGINAL)
    require(local["host"] == "quantitative" and local["queue"] == pin(expected) and pin(request) == QUEUE,
            "Changed original issuer window inventory")
    for code, org, a, b in expected:
        matched = [r for r in original["windows"] if r[0] == code]
        require(len(matched) == 1 and matched[0][1] == org and a <= b < matched[0][2],
                "Wrong assigned issuer or overlapping date")
    return expected


def limiter(root, queue):
    args = {pin(entry): entry for c, org, a, b in queue for p in range(1, PER_SPAN+1)
            if (entry := params(c, org, a, b, p))}
    allow = gate(root, MAX_PAGES, lambda values: args.get(pin(values)) == values)
    def before(request):
        size = sum(len(gzip.decompress(f.read_bytes())) for f in (root / "directory").glob("*.json.gz"))
        require(size + 2**22 <= MAX_BYTES, "Insufficient earlier response budget")
        allow(request)
    return before


def collect(base, *, first=False, client=None, progress=False):
    queue = assignments(base)
    original = load(base / PAIRS / "directories", ORIGINAL)["records"]
    folder = base / ROOT / "complete"
    require(not (folder / "refused.json").exists(), "Previous refusal")
    pages, spans, records, total = {}, [], {}, 0
    for assignment in queue[:1] if first else queue:
        rows, proof, count = window(folder, *assignment, client)
        require(count == len(rows) and not proof.keys() & pages.keys() and 1 <= len(proof) <= PER_SPAN,
                "Invalid page count")
        check(rows, assignment, {})
        for row in rows:
            require(row[1] not in records and row[1] not in original, "Repeated public file")
            records[row[1]] = row
        pages.update(proof)
        spans.append([*assignment, count, sorted(proof)])
        total += sum(len(gzip.decompress((folder / "directory" / (k + ".json.gz")).read_bytes())) for k in proof)
        require(total <= MAX_BYTES and len(pages) <= MAX_PAGES, "Public folder limit exceeded")
        if progress:
            print("periods", len(spans), "pages", len(pages), "records", len(records), flush=True)
    if first:
        starts = [json.loads((folder / "attempts" / (k + ".json")).read_bytes())["time"] for k in pages]
    else:
        starts = exact(folder, pages)
        require(collect(base, first=True) == load(base / ROOT / "directories", FIRST), "Changed initial search")
    return dict(host="quantitative", inputs=[ORIGINAL, QUEUE], windows=spans, pages=pages,
                starts=sorted(starts), bytes=total, records=records, **SAFETY)


def acquire(base, *, first, authorization, progress=False):
    require(type(first) is bool and authorization == (QUEUE, ORIGINAL), "Missing original request confirmation")
    folder = base / ROOT / "complete"
    with _command_lock(folder, "earlier") as owned:
        require(owned, "Concurrent earlier directory request")
        queue = assignments(base)
        if not first:
            require(collect(base, first=True) == load(base / ROOT / "directories", FIRST), "No verified first span")
        hook = limiter(folder, queue[:1] if first else queue)
        with httpx.Client(trust_env=False, follow_redirects=False, event_hooks={"request": [hook]}) as client:
            packet = collect(base, first=first, client=client, progress=progress)
        exact(folder, packet["pages"])
    return collect(base, first=first)


def report(base=DEFAULT.parent, *, first=False, save=False):
    packet = collect(base, first=first)
    require(pin(packet) == (FIRST if first else ALL), "Changed earlier publication evidence")
    if save:
        persist(base / ROOT / "directories", packet)
    return dict(proof=pin(packet), counts=stats(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--first", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
