"""Label direct digit hits and fixed published share intervals without exporting balances or text."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from scripts.cn_control_issuer_balances import (
    AREAS, CODE, DEFAULT, ENGINES, INDEX, PROOF as TABLES, ROOT, SAFETY, assignments, load, local, norm,
    persist, pin, reference, require, review, stores, verify,
)
from scripts.cn_control_disclosure_readings import PUBLICATIONS


BITS = 42
PROOF = "89e7f426c3b42a3e73a0f86e7aa3962bf03d787a8d4d2482412ecde96a90d330"


def label(level, block, *, code=CODE):
    require(isinstance(code, str) and re.fullmatch(r"[0-9]{6}", code), "Invalid comparison issuer")
    require(type(level) is int and 0 <= level <= BITS and type(block) is int and 0 <= block < 1 << (BITS-level),
            "Invalid comparison interval")
    return pin([TABLES, code, "open", level, block])


def intervals(n, *, code=CODE):
    require(type(n) is int and 0 < n < (1 << BITS), "Printed balance out of scope")
    return [label(i, n >> i, code=code) for i in range(BITS+1)]


def signatures(earlier, states):
    result = {}
    require(states.keys() == earlier.keys() == AREAS.keys(), "Changed selection of printed comparison balances")
    for n, pair in sorted(states.items()):
        for side, row in zip(("opening", "closing"), pair, strict=True):
            require(all(reference(n, side, k, row[k]) == digest for k, digest in earlier[n]["claims"][side].items()),
                    "Mismatched original digest")
            result[n+"/"+side] = intervals(row["open"])
    return result


def occurrences(normalized, plain, digits):
    # Retain digit collisions, including adjacent columns, only as leads.
    joined = digits in normalized
    separate = bool(re.search(r"(?<![0-9.])"+r"[\s,]*".join(digits)+r"(?![0-9])", plain))
    return 2*int(separate) + int(joined)


def locate(data, targets):
    pages = {key: [] for key in targets}
    for i, pair in enumerate(zip(*(data["pages"][e] for e in ENGINES), strict=True), 1):
        clean = [norm(t).replace(",", "") for t in pair]
        for key, digits in targets.items():
            hits = [occurrences(s, t, digits) for s, t in zip(clean, pair, strict=True)]
            if any(hits):
                pages[key].append([i, *hits])
    return {k: v for k, v in pages.items() if v}


def inspect(base, *, progress=False):
    packet, states = verify(base)
    require(pin(packet) == TABLES, "Changed printed comparison")
    checks = signatures(packet["records"], states)
    lookup = {}
    for n, pair in sorted(states.items()):
        for side, record in zip(("opening", "closing"), pair, strict=True):
            for field in ("open", "limited"):
                if record[field]:
                    lookup[n+"/"+side+"/"+field] = str(record[field])
    targets = {v: k for k, v in sorted(lookup.items(), reverse=True)}
    labels = {k: targets[v] for k, v in lookup.items()}
    docs = assignments(base, False)
    saved = load(base / ROOT / "readings-index", INDEX["complete"])
    titles = load(base / ROOT / "titles", PUBLICATIONS)["documents"]
    roots, evidence = stores(base), []
    for i, (path, doc) in enumerate(sorted(docs.items()), 1):
        data, proof = local(base, path, doc, roots)
        require(saved["records"][path] == dict(text=proof, source=doc[0], **review(data)), "Changed source")
        hits = locate(data, {k: lookup[k] for k in sorted(set(labels.values()))})
        evidence.append(dict(version=doc[0], number=Path(path).stem, day=titles[path]["day"], hits=hits))
        if progress and i % 25 == 0:
            print("verified", i, flush=True)
    require(len(evidence) == 101 and {r["number"] for r in evidence} >= AREAS.keys(), "Missing support")
    return dict(host="quantitative", inputs=[TABLES, INDEX["complete"]], labels=labels, intervals=checks,
                observations=evidence, **SAFETY)


def counts(data):
    outputs = {}
    for field in sorted(set(data["labels"].values())):
        totals = Counter()
        for record in data["observations"]:
            if hits := record["hits"].get(field):
                totals["documents"] += 1
                for _, a, b in hits:
                    totals["pages"] += 1
                    totals["both"] += bool(a and b)
                    totals["bounded_both"] += a >= 2 and b >= 2
        outputs[field] = totals
    return dict(documents=len(data["observations"]), tables=len(AREAS), endpoints=len(data["intervals"]),
                amounts=len(outputs), matches=outputs)


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Different interval or page evidence")
    if save:
        persist(base / ROOT / "fixed-amounts", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
