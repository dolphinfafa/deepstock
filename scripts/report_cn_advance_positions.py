"""Reconcile all incomplete new-period additions without electing an authority within a tied day."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.capture_cn_tied_quarter import A, D, FOLDER as LETTER, PREVIOUS
from scripts.cn_advanced_fields import dated_role
from scripts.cn_prior_text import VERSIONS
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_advance_remainder import AREA, PINS, VERIFIED
from scripts.report_cn_advanced_physical import COVERS, FOLDER, IDENTITY, LOCKS, PHYSICAL, apply, load, persist, pin, require
from scripts.report_cn_development_evidence import DEFAULT as PANEL, INCOME, RESULT, TARGET, grid, keyed
from scripts.report_cn_tied_correction import CHECKED, RECEIPT

DEFAULT = PANEL.parent
CASESET = "05e534bca2c273945990b91afa490c18f4f07942460a5d88b3852c482a445caa"
ALL = "7f4bc77db4ee98189b3675382b6123e345ab2beac70d656a1b513d95f2a6b2cd"
SUBSET = "3bbc4f2a6190359b0261e9facb9477aa6153d049c9ca82fcdf033c5a4de8f38e"
READINGS = VERIFIED
CORRECTION = CHECKED
AUDIT = "879d96c275204e09eeedcc075d1dab14a3b51067af676302d7f3758e3b364883"
HISTORY = "new_period_addition"
STATUS = dict(same=153, identity=88, no_shared_column=30, quarter_warning=11, tie=6, missing=1)


def requests(base, packet):
    earlier = load(base / TARGET / "review", RESULT)["retrospective"]
    entries = grid(base)["entries"]
    scope = [[*entries[i][:2], group, st, lv, flags] for i, group, st, lv, flags in earlier
             if lv == "advanced_incomplete" and group == HISTORY]
    require(pin(scope) == CASESET and len(scope) == 103, "Changed remaining months")
    cases = {}
    summaries = {}
    for method, rows in packet["records"].items():
        subset = [r for r in rows if r["history"] == HISTORY]
        require(len(subset) == 351, "Missing advanced additions")
        cases[method] = keyed(subset, "issuer", "cutoff")
        summaries[method] = Counter("clear" if r["unmarked"] else "other" if r["exact"] else "remaining"
                                    for r in subset)
    require(summaries["strict"] == dict(clear=179, other=69, remaining=103)
            and set(cases) == {"original", "strict", "supplement"}, "Changed primary check or alternatives")
    selected = [cases["strict"][tuple(s[:2])] for s in scope]
    require(all(not r["exact"] for r in selected) and len({r["issuer"] for r in selected}) == 24
            and len({tuple(s[:2]) for s in scope}) == 103
            and Counter(len(r["roles"]) for r in selected) == {3: 93, 1: 10}, "Wrong incomplete subset")
    return selected, summaries


def reopened(base, rows, papers):
    terms = [t["exact"] for r in rows for t in r["roles"].values()]
    all_paths = {p for t in terms for p in t["paths"]}
    paths = {p for t in terms if t["status"] != "same" for p in t["paths"]}
    require(Counter(t["status"] for t in terms) == STATUS and len(all_paths) == 85
            and pin(sorted(all_paths)) == ALL and len(paths) == 42 and pin(sorted(paths)) == SUBSET,
            "Different exact-day evidence")
    evidence = {}
    for host, proof in READINGS.items():
        receipt = load(base / AREA / "original", proof)
        require(receipt["host"] == host and receipt["assignment"] == PINS[host]
                and receipt["versions"] == VERSIONS and not (evidence.keys() & receipt["records"].keys()),
                "Invalid report owner or duplicate report")
        evidence.update(receipt["records"])
    require(evidence.keys() == paths, "Unverified original reports")
    for path, obs in evidence.items():
        paper = papers[path]
        require([obs[k] for k in ("code", "period", "day", "source")] ==
                [paper[k] for k in ("code", "period", "stamp", "digest")]
                and bool(obs["supplemental"]) == ("no_shared_column" in paper["warnings"]),
                "Unexpected filing or supplemental reading")
    return evidence


def tied(paths, papers, proof, expected):
    require(sorted(paths) == [A, D] and proof["before"] != proof["after"] and proof["same_shift"]
            and proof["same_adjusted_shift"], "Unexpected versions or notice")
    for path, name, title in ((A, "before", "cancelled"), (D, "after", "revised")):
        item = papers[path]
        require(item["digest"] == PREVIOUS[path] and item["value"] == proof[name]
                and item["label"] == title, "Notice and dated release differ")
    return [proof[k] == expected for k in ("before", "after")]


def compare(paths, papers, observations, expected):
    require(DIGEST.fullmatch(expected) and len(set(paths)) == len(paths), "Repeated path or invalid reference")
    values = []
    for path in paths:
        prior = papers[path]["value"]
        added = observations.get(path, {}).get("supplemental")
        if added:
            require(prior is None and added["routes"] and DIGEST.fullmatch(added["value"]),
                    "Unsupported additional reading or overwrite")
        values.append(added["value"] if added else prior)
    if len(set(values) - {None}) > 1:
        return "conflict"
    if not values:
        return "absent"
    if None in values:
        return "unknown"
    return "equal" if values[0] == expected else "different"


def examine(row, state, papers, observations, proof):
    issuer, cut = row["issuer"], row["cutoff"]
    actual = state[1]["joined"]
    require(len(actual) == len(row["roles"]) and {v[0] for v in actual} == set(row["roles"]),
            "Different signed components")
    items = {}
    for key, period, stamp, token, *_ in actual:
        term = row["roles"][key]
        info = [period, stamp, token, term["tag"], [p for _, p, _ in term["visible"]]]
        require(dated_role(issuer, cut, key, info, papers) == term, "Earlier dated evidence changed")
        positions = {k: compare(term[k]["paths"], papers, observations, token) for k in ("first", "latest", "exact")}
        group = term["exact"]["status"]
        revisions = None
        if group == "tie":
            revisions = tied(term["exact"]["paths"], papers, proof, token)
            require(issuer == "002181.SZ" and [key, period, stamp] == ["current", "20160930", "20161027"]
                    and positions["exact"] == "conflict", "Disputed versions lost")
        items[key] = dict(**positions, status=group, tag=term["tag"], revisions=revisions,
                          source=pin(term), documents=term["exact"]["paths"])
    full = {k: all(s[k] == "equal" for s in items.values()) for k in ("first", "latest", "exact")}
    return dict(issuer=issuer, cutoff=cut, roles=items, agreement=full, warning=row["warning"],
                degree=row["degree"], notice=row["notice"], source=pin(row))


def inspect(base):
    advanced = load(base / FOLDER / "physical", PHYSICAL)
    names = load(base / COVERS / "links", IDENTITY)["records"]
    papers = apply(advanced["papers"], names, "strict")
    selected, summary = requests(base, advanced)
    evidence = reopened(base, selected, papers)
    inputs = load(base / TARGET / "income", INCOME)
    states = {s[0]: s[1] for s in inputs["states"]}
    pair = load(base / LETTER / "checked", CORRECTION)
    require(pair["source"] == RECEIPT and pair["host"] == "quantitative"
            and all(evidence[p]["text"] == pair["texts"][p] for p in PREVIOUS), "Different text or notice")
    records = [examine(r, states[r["version"]], papers, evidence, pair["compared"]) for r in selected]
    terms = [t for r in records for t in r["roles"].values()]
    points = ("first", "latest", "exact")
    totals = dict(months={k: sum(r["agreement"][k] for r in records) for k in points},
                  positions={k: Counter(t[k] for t in terms) for k in points},
                  strict=Counter(t["status"] for t in terms),
                  only_revised=sum(t["revisions"] == [False, True] for t in terms),
                  identity=Counter(papers[p]["status"] for p in evidence),
                  titles=Counter(papers[p]["label"] for p in evidence),
                  original_groups=Counter(r["degree"] for r in records),
                  additional=sum(bool(x["supplemental"]) for x in evidence.values()),
                  multiple_months=sum(r["agreement"]["exact"] and r["degree"] != "all_sole" for r in records),
                  methods=summary)
    return dict(inputs=[RESULT, PHYSICAL, IDENTITY, INCOME, CASESET, READINGS, CORRECTION],
                records=records, totals=totals, **LOCKS)


def report(base=DEFAULT, *, save=False):
    packet = inspect(base)
    require(pin(packet) == AUDIT, "Changed remaining positions")
    if save:
        persist(base / AREA / "positions", packet)
    return dict(proof=pin(packet), results=packet["totals"], **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
