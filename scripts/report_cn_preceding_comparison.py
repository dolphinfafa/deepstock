"""Compare both signed development histories with original documents under the same earlier identity rule."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_identity import COVERS
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_preceding_covers import NAMES
from scripts.cn_preceding_fields import (
    EARLIER, IDENTITY, apply, controls, load, pin, replay, require, sources,
)
from scripts.report_cn_advanced_evidence import LOCKS, signature
from scripts.report_cn_preceding_evidence import PAIRED, change, profiles
from scripts.report_cn_preceding_names import DECISIONS


STRICT = "f2d28ca4b9a0a54f9732a77bd4be507120b59b6c20517c6300944fcd5a5fddba"


def adjusted(direct, readings, frozen, names):
    require(readings.keys() <= direct.keys() and not readings.keys() & frozen.keys()
            and direct.keys() - readings.keys() <= frozen.keys()
            and all(direct[p] == frozen[p] for p in direct.keys() - readings.keys()),
            "Unknown or inconsistent shared original")
    subset = {p: direct[p] for p in readings}
    chosen = apply(subset, names, "strict")
    for path, paper in chosen.items():
        require(dict(paper, status=direct[path]["status"], anchors=direct[path]["anchors"]) == direct[path],
                "An issuer link changed the amount or the date")
    return {**direct, **chosen}


def dependence(pairs, before, after, papers, frozen):
    counts = Counter()
    for pair, a, b in zip(pairs, before, after, strict=True):
        require(all(r["issuer"] == pair["issuer"] and r["cutoff"] == pair["cutoff"]
                    and r["version"] == pair["version"] for r in (a, b)), "Mismatched fiscal transition")
        if not all(pair["unmarked"]):
            continue
        left, right = [{p for v in row["roles"].values() for p in v["exact"]["paths"]} for row in (a, b)]
        require(left & right == set(pair["paths"]) and len(left) == len(a["roles"])
                and len(right) == len(b["roles"]), "Different shared fiscal references")
        prev = {k for p in left for k in papers[p]["anchors"]}
        nxt = {k for p in right for k in frozen[p]["anchors"]}
        shared = left & right
        same_anchor = prev & nxt
        bypass = prev & right | nxt & left
        counts["both"] += 1
        counts["common_original"] += bool(shared)
        counts["common_identity"] += bool(same_anchor)
        counts["cross_role"] += bool(bypass)
        counts["both_direct"] += not (prev | nxt)
        counts["no_common_path"] += not (shared | same_anchor | bypass)
    return counts


def inspect(base):
    held = load(base / EARLIER / "paired", PAIRED)
    decision = load(base / NAMES / "links", DECISIONS)
    batch, readings, original = sources(base)
    after, frozen, methods = controls(base, batch, readings, original)
    require(held["papers"] == methods and len(frozen.keys() & methods["direct"].keys()) == 448,
            "Wrong earlier controls")
    papers = adjusted(methods["direct"], readings, frozen, decision["records"])
    both = replay(base, batch, after, frozen, original, papers)
    changes = {k: change(v["paired"], both["paired"]) for k, v in held["records"].items()}
    require(not any(r["loss"] for r in changes["direct"].values()), "Printed identity lost on expansion")
    links = dependence(both["paired"], both["before"], after, papers, frozen)
    strict = [r for r in both["paired"] if all(r["unmarked"])]
    unique = [r for r in strict if not r["paths"]]
    return dict(records=both, papers=papers, summary=profiles(both), changes=changes, dependence=links,
                distinct=signature(unique), identities=Counter(r["status"] for r in papers.values()),
                controls=[PAIRED, DECISIONS, IDENTITY], **LOCKS)


def trace(month, papers, names, fallback, old):
    result = {}
    for term in month["roles"].values():
        for day, path, _ in term["visible"]:
            paper = papers[path]
            require(paper["stamp"] == day < month["cutoff"], "Non-historical filing")
            links = names if path in old else fallback
            source = {k: paper[k] for k in ("code", "period", "stamp", "label", "status", "pages",
                                             "layouts", "digest", "warnings")}
            covers = {}
            for p in paper["anchors"]:
                require(p in links["records"][path]["supports"] and p[10:20].replace("-", "") < day,
                        "Unverified identity anchor")
                covers[p] = links["covers"][p]
            result[path] = dict(source=source, identity=covers)
    return result


def lookup(base, packet, symbol, cutoff):
    names = load(base / NAMES / "links", DECISIONS)
    current = load(base / COVERS / "links", IDENTITY)
    batch, readings, original = sources(base)
    after, frozen, _ = controls(base, batch, readings, original)
    records = packet["records"]
    found = [i for i, r in enumerate(records["paired"]) if (r["issuer"], r["cutoff"]) == (symbol, cutoff)]
    require(len(found) == 1, "No unique preceding case")
    i = found[0]
    a, b = records["before"][i], after[i]
    require((b["issuer"], b["cutoff"]) == (symbol, cutoff), "Different current report key")
    return dict(comparison=records["paired"][i], earlier=a, later=b,
                earlier_sources=trace(a, packet["papers"], names, current, readings),
                later_sources=trace(b, frozen, current, current, {}))


def report(base, *, save=False, symbol=None, cutoff=None):
    require((symbol is None) == (cutoff is None), "Select both symbol and cutoff")
    packet = inspect(base)
    key = pin(packet)
    require(key == STRICT, "Different two-sided fiscal conclusions")
    if save:
        require(persist(base / EARLIER / "strict", packet) == key, "Changed paired fiscal review")
    if symbol is not None:
        return dict(proof=key, **lookup(base, packet, symbol, cutoff), **LOCKS)
    return dict(proof=key, **{k: v for k, v in packet.items() if k not in ("records", "papers")})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--symbol")
    cli.add_argument("--cutoff")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
