"""Compare earlier publications on the four disambiguated but unlabelled originals."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.cn_issuer_printed_fields import scope
from scripts.cn_printed_earlier_reports import (
    CHECKS, DEFAULT, KNOWN, LOCATION, PAGES, PRINTED, REMAINDER, REVIEW, SAFETY, history, load, persist, pin,
    require, validate,
)
from scripts.cn_primary_intervals import issues
from scripts.report_cn_interval_links import compare

PRECHECK = "a48e5507bf99cb536fc17dd8498723b1e0b3d8e8a132c80ec9d7c3d02430a60e"


def combine(base, plan):
    covers = {}
    for host, key in CHECKS.items():
        data = load(base / LOCATION / "earlier-reads", key)
        files = data["files"]
        require(data["host"] == host and data["source"] == PRINTED and data["residual"] == REMAINDER
                and data["ledger"].keys() == data["covers"].keys() == files.keys()
                and not files.keys() & covers.keys(), "Unverified or overlapping earlier review")
        digests = {p: v[0] for p, v in data["ledger"].items()}
        require((plan["held"] == digests if host == "server" else pin(digests) == KNOWN),
                "Different earlier source")
        for path, cover in data["covers"].items():
            item = plan["files"][path]
            require(item == files[path] and validate(cover, item) == cover["valid"],
                    "Prior report not bound to its subject")
            covers[path] = cover
    return covers


def checks(base, plan, covers):
    _, _, aliases, first, _ = scope(base)
    _, latest, _, _, _, _ = issues(base)
    for p, r in covers.items():
        entry = plan["files"][p]
        for tag in ("pdfium", "pypdf"):
            if name := r[tag]["legal"]:
                aliases[name].add((entry["code"], entry["organization"]))
    decisions = {}
    for p, item in plan["subjects"].items():
        rejected = set(first[p]["excluded"]) | set(latest["documents"].get(p, {}).get("warnings", []))
        decisions[p] = {end: compare(item, end, group, covers, aliases, rejected)
                        for end, group in plan["groups"][p].items()}
    return decisions


def estimate(plan, decisions):
    supported = {p: sorted(t for t, g in group.items() if g["accepted"])
                 for p, group in decisions.items() if any(r["accepted"] for r in group.values())}
    possible = {p for p, group in decisions.items() if any(r["possible"] for r in group.values())}
    certain, requiring = [], []
    for row in plan["cases"]:
        needs = set(row["pending"]) - supported.keys()
        if not needs:
            certain.append(row)
        elif needs <= possible:
            requiring.append(row)
    further = {p for row in requiring for p in row["pending"] if p not in supported}
    paths = {f for p in further for group in decisions[p].values() if group["possible"] for f in group["missing"]}
    return dict(confirmed=supported, earlier=certain, potential=requiring,
                requests={p: plan["files"][p] for p in sorted(paths)})


def detail(base):
    plan = load(base / LOCATION / "earlier-plan", PAGES)
    require(plan == history(base) and plan["source"] == REVIEW, "Changed preceding calendar")
    covers = combine(base, plan)
    decisions = checks(base, plan, covers)
    return dict(plan=PAGES, proofs=CHECKS, covers=pin(covers), decisions=decisions,
                **estimate(plan, decisions), **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = detail(base)
    require(pin(packet) == PRECHECK, "Different historical comparison")
    if save:
        persist(base / LOCATION / "preflight", packet)
    return dict(proof=pin(packet), current=len(packet["earlier"]), prospective=len(packet["potential"]),
                requests=len(packet["requests"]), files=pin(packet["requests"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
