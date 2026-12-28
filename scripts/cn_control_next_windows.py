"""Validate six original gaps in the public control directories. CLI reads local files only."""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path

from scripts.cn_control_next_inventory import DEFAULT, PROOFS, ROOT, SAFETY, SCOPE, load, persist, pin, require
from scripts.cn_paired_share_titles import classify
from scripts.cn_paired_share_windows import _command_lock, check, exact, gate, httpx, params, stats, window


ORIGINAL, LOCAL = PROOFS["server"], PROOFS["quantitative"]
FIRST = "71e174ad97d7c30003f3295ed1661fe78166a5b35168306ed17af6d7c7d84fde"
ALL = "c421c8873ecbed38ae097de0fad3a79ae59bc3b0ed449f3186b7595ea6a8e604"
MAX_PAGES = 100
PER_SPAN = 20
MAX_BYTES = 24 * 2**20


def verified(base):
    prior = load(base / ROOT / "inventory", ORIGINAL)
    local = load(base / ROOT / "inventory", LOCAL)
    queue = prior["queue"]
    require(prior["host"] == "server" and local["host"] == "quantitative" and len(prior["anchors"]) == 18
            and local["queue"] == queue and [[c, a, b] for c, _, a, b in queue] == SCOPE,
            "Changed issuer requests")
    return queue, prior["anchors"]


def compare(records, anchors, assignment):
    code, _, start, end = assignment
    targets = {p: v for p, (c, day, v) in anchors.items() if c == code and start <= day <= end}
    require(all(p in records and pin(records[p]) == version for p, version in targets.items()),
            "Earlier announcement not confirmed")
    if [code, start, end] == SCOPE[0]:
        reports = [classify(records[p][2]) for p in targets if records[p][6] == "20130822"]
        require(len(reports) == 2 and sum(v["period"] == "20130630" and v["form"] == "full"
                                         and v["standard"] for v in reports) == 1, "Missing original June report")


def limiter(root, queue):
    args = {pin(entry): entry for c, org, a, b in queue for p in range(1, PER_SPAN+1)
            if (entry := params(c, org, a, b, p))}
    allow = gate(root, MAX_PAGES, lambda values: args.get(pin(values)) == values)
    def before(request):
        size = sum(len(gzip.decompress(f.read_bytes())) for f in (root / "directory").glob("*.json.gz"))
        require(size + 2**22 <= MAX_BYTES, "Insufficient subsequent response budget")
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
        compare(records, anchors, assignment)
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
    with _command_lock(folder, "subsequent") as owned:
        require(owned, "Concurrent subsequent directory request")
        queue, _ = verified(base)
        if not first:
            require(collect(base, first=True) == load(base / ROOT / "directories", FIRST), "No verified first span")
        attempts = {p.stem for p in (folder / "attempts").glob("*.json")}
        exact(folder, attempts)
        hook = limiter(folder, queue[:1] if first else queue)
        with httpx.Client(trust_env=False, follow_redirects=False, event_hooks={"request": [hook]}) as client:
            packet = collect(base, first=first, client=client, progress=progress)
        exact(folder, packet["pages"])
    return collect(base, first=first)


def report(base=DEFAULT.parent, *, first=False, save=False):
    packet = collect(base, first=first)
    require(pin(packet) == (FIRST if first else ALL), "Changed subsequent publication evidence")
    if save:
        persist(base / ROOT / "directories", packet)
    return dict(proof=pin(packet), counts=stats(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--first", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
