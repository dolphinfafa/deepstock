"""Close the original all-category gap for the last 65 positive 002563 dates."""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path

from scripts.cn_control_next_inventory import DEFAULT, IDENTITIES, PROOFS, ROOT as PRIOR, SAFETY, load, persist, pin, require, scan
from scripts.cn_control_next_windows import (
    ALL, MAX_BYTES, PER_SPAN, _command_lock, check, classify, collect as previous, exact, httpx, limiter, window,
)


ROOT = "cn-control-tail-20261228"
CODE = "002563"
START, END = "20150501", "20160430"
SCOPE = [PROOFS["server"], PROOFS["quantitative"], ALL]
PROOF = "ea070f638acb0eb50635631ed91c96f263d63a695f5057cd18f50abf6f2e9b98"


def assignment(earlier, local, completed):
    require(earlier["queue"] == local["queue"] and earlier["host"] == "server" and local["host"] == "quantitative"
            and completed["host"] == "quantitative" and completed["inputs"] == SCOPE[:2], "Different prior hosts")
    rows = [r for r in earlier["queue"] if r[0] == CODE]
    require(len(rows) == 1 and rows[0][2:] == ["20150326", "20150430"] and pin(rows[0][1]) == IDENTITIES[CODE]
            and [a[:4] for a in completed["windows"]] == earlier["queue"], "Unconfirmed prior request")
    for past in (earlier, local):
        require(all(c != CODE or hi < START or lo > END for c, lo, hi, _, _ in past["original"].values()),
                "Overlapping earlier request")
    return [CODE, rows[0][1], START, END]


def scope(base):
    earlier, current = [load(base / PRIOR / "inventory", version) for version in SCOPE[:2]]
    completed = load(base / PRIOR / "directories", ALL)
    require(current == scan(base, "quantitative") and completed == previous(base), "Changed prior directory")
    return assignment(earlier, current, completed)


def validate(rows, request):
    check(rows, request, {})
    details = [classify(r[2]) for r in rows if r[7] == "dated"]
    require(all(any(r["period"] == p and r["form"] == "full" and r["standard"] for r in details)
                for p in ("20150630", "20151231")), "Missing 2015 H1 or FY filing")


def collect(base, client=None):
    request = scope(base)
    folder = base / ROOT / "complete"
    require(not (folder / "refused.json").exists(), "Previous refusal")
    rows, proof, total = window(folder, *request, client)
    require(len(rows) == total and 1 <= len(proof) <= PER_SPAN, "Invalid result count or page range")
    validate(rows, request)
    starts = exact(folder, proof)
    size = sum(len(gzip.decompress((folder / "directory" / (k + ".json.gz")).read_bytes())) for k in proof)
    require(size <= MAX_BYTES, "Combined response budget exceeded")
    return dict(host="quantitative", inputs=SCOPE, request=request, pages=proof, bytes=size, starts=sorted(starts),
                records={r[1]: r for r in rows}, **SAFETY)


def acquire(base, *, authorization):
    require(authorization == (CODE, START, END, *SCOPE), "Original scope required")
    folder = base / ROOT / "complete"
    with _command_lock(folder, "tail") as owned:
        require(owned, "Concurrent historical request")
        request = scope(base)
        exact(folder, {p.stem for p in (folder / "attempts").glob("*.json")})
        hook = limiter(folder, [request])
        with httpx.Client(trust_env=False, follow_redirects=False, event_hooks={"request": [hook]}) as client:
            result = collect(base, client)
        require(result == collect(base), "Different offline directory observations")
    return result


def report(base=DEFAULT.parent, *, save=False):
    packet = collect(base)
    require(pin(packet) == PROOF, "Changed historical interval")
    if save:
        persist(base / ROOT / "directories", packet)
    return dict(proof=PROOF, pages=len(packet["pages"]), size=packet["bytes"], entries=len(packet["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
