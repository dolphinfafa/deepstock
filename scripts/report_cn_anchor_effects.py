"""Reconcile the fixed 367 primary identity cases against the two checked cover archives."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_anchor_inventory import COVERS, FOLDER, LINKS, POSITIONS, recheck
from scripts.report_cn_other_readings import DEFAULT, SAFETY, persist, pin, require
from scripts.report_cn_primary_evidence import AUDIT as EARLIER, PRIMARY, keyed, load, summary
from scripts.report_cn_primary_links import review
from scripts.report_cn_primary_positions import DESTINATION


EVIDENCE = "6f3c43b827f00ec824c1a769d73e99fc4a90d0eeed2e0e0e7619bae3e43f44b8"


def comparison(prior, result):
    """Neither a name nor a clean-looking cover can resolve an amount, date, or version warning."""
    require(prior["finding"] == "primary_amounts" and prior["numerical"], "Unverified original amount")
    after = result["resolved"]["combined"]
    clear = after and result["fields"]
    sole = clear and result["single"]
    require(not (clear and prior["dispute"]), "An earlier financial conflict cannot be repaired here")
    return dict(prior, additional=after, linked=after, checked=clear, sole=sole)


def metrics(records):
    outcomes = Counter()
    for entry in records:
        if entry["prior"] == entry["now"]:
            outcomes["retained" if entry["now"] else "still_open"] += 1
        elif entry["prior"]:
            outcomes["withdrawn"] += 1
        else:
            outcomes["newly_linked"] += 1
    improved = [r for r in records if not r["prior"] and r["now"]]
    open_cases = [r for r in records if not r["now"]]
    return dict(cases=len(records), transitions=outcomes, extra=sum(r["outside"] for r in records),
                improved=Counter(r["code"] for r in improved),
                affected_cutoffs=len({r["cutoff"] for r in improved}),
                fields=sum(r["checked"] for r in improved), sole=sum(r["sole"] for r in improved),
                unresolved=len(open_cases), remaining=Counter("+".join(r["reasons"]) for r in open_cases),
                issuers=len({r["code"] for r in open_cases}), cutoffs=len({r["cutoff"] for r in open_cases}))


def assemble(positions, docs, former, decisions, reference, potential):
    cases = keyed([r for r in positions if r["category"] == "identity"], "code", "cutoff")
    prior = keyed(reference, "code", "cutoff")
    require(cases.keys() <= prior.keys() and former.keys() <= cases.keys(), "Mismatched issuer or fiscal cutoff")
    details, results = [], []
    for base in reference:
        key = (base["code"], base["cutoff"])
        if key not in cases:
            results.append(base)
            continue
        current = cases[key]
        newer = review(current, docs, decisions)
        old = former.get(key)
        facts = base["facts"]
        linked = bool(old and old["resolved"]["combined"])
        require(base["layer"] in PRIMARY and base["normal"] == current["normal"]
                and facts["linked"] == linked == facts["additional"] and
                (not old or all(old[k] == newer[k] for k in ("code", "cutoff", "normal", "paths", "fields", "single"))),
                "Original identity or independent field check changed")
        revised = comparison(facts, newer)
        results.append(dict(base, facts=revised))
        details.append(dict(code=key[0], cutoff=key[1], normal=base["normal"], outside=not old,
                            prior=linked, now=revised["linked"], reasons=newer["reasons"], paths=newer["paths"],
                            checked=revised["checked"], sole=revised["sole"], prospect=list(key) in potential,
                            source=pin(base)))
    require(len(details) == 367 and len(results) == 810 and sum(r["prospect"] for r in details) == 14,
            "Missing primary monthly observation")
    return details, results


def inspect(base):
    rows, docs, former, old, decisions, inventory, evidence, extra, held = recheck(base)
    initial = load(base / DESTINATION / "reconciliation", EARLIER)
    details, merged = assemble(rows, docs, former, decisions, initial["records"], inventory["possible"])
    counts = {}
    for label, broad in [("all", 5262), ("normal", 4313)]:
        sample = [r for r in details if label == "all" or r["normal"]]
        combined = summary([r for r in merged if label == "all" or r["normal"]], broad)
        prior = initial["totals"][label]
        for k in ("total", "outside", "sources", "additional_numerical", "uncovered", "issuers", "cutoffs"):
            require(combined[k] == prior[k], "Identity cannot change numerical coverage")
        counts[label] = dict(**metrics(sample), upper=sum(r["prospect"] for r in sample),
                             upper_resolved=sum(r["prospect"] and r["now"] for r in sample),
                             primary=combined["primary"])
    changes = {p: [old.get(p, {}).get("result"), decision["result"]] for p, decision in decisions.items()
               if old.get(p, {}).get("result") != decision["result"]}
    return dict(inputs=[LINKS, POSITIONS, EARLIER, COVERS], inventory=inventory, directory=evidence,
                added=extra, held=held, changes=changes, documents=decisions, records=details,
                totals=counts, combined=pin(merged), **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = inspect(base)
    require(pin(packet) == EVIDENCE, "Unexpected identity transitions")
    if save:
        persist(base / FOLDER / "effects", packet)
    return dict(proof=pin(packet), totals=packet["totals"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
