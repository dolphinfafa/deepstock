"""Reconcile the original 2015 issuer anchors before earlier public disclosure windows."""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path

from scripts.cn_control_disclosure_inventory import (
    DEFAULT, LOCAL, ORIGINAL, ROOT, SAFETY, assignments, load, persist, pin, require,
)
from scripts.cn_paired_share_windows import _command_lock, check, exact, gate, httpx, params, stats, window


FIRST = "0a5a101a06f82afaf6bdd11e3151652a5d4ee48f2fe7e98437f18a39c0ed71d3"
ALL = "a36df6049ff2c5afee5245207d0a44ce1752d4416c729d8da4e0475610f3f5cd"
MAX_PAGES = 60
PER_SPAN = 20
MAX_BYTES = 16 * 2**20


def verified(base):
    prior = load(base / ROOT / "inventory", ORIGINAL)
    local = load(base / ROOT / "inventory", LOCAL)
    queue = prior["queue"]
    require(local["prior"] == ORIGINAL and local["host"] == "quantitative" and prior["host"] == "server"
            and queue == assignments(queue[0][1]) and local["held"].keys() <= prior["anchors"].keys(),
            "Invalid public assignments")
    return queue, prior["anchors"]


def compare(records, anchors):
    require(len(anchors) == 8 and all(p in records and pin(records[p]) == sha for p, sha in anchors.items()),
            "The two directory views disagree on an original path, subject, title, size or date")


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
    queue, anchors = verified(base)
    folder = base / ROOT / "complete"
    require(not (folder / "refused.json").exists(), "Previous refusal")
    pages, spans, records, total = {}, [], {}, 0
    for assignment in queue[:1] if first else queue:
        rows, proof, count = window(folder, *assignment, client)
        require(count == len(rows) and not proof.keys() & pages.keys() and 1 <= len(proof) <= PER_SPAN,
                "Invalid page count")
        check(rows, assignment, {})
        for row in rows:
            require(row[1] not in records, "Repeated public file")
            records[row[1]] = row
        if not spans:
            compare(records, anchors)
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
    return dict(host="quantitative", inputs=[ORIGINAL, LOCAL], windows=spans, pages=pages,
                starts=sorted(starts), bytes=total, records=records, **SAFETY)


def acquire(base, *, first, authorization, progress=False):
    require(type(first) is bool and authorization == (ORIGINAL, LOCAL), "Missing original request confirmation")
    folder = base / ROOT / "complete"
    with _command_lock(folder, "earlier") as owned:
        require(owned, "Concurrent earlier directory request")
        queue, _ = verified(base)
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
