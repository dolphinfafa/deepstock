"""Reconcile the preselected issuer notices independently of financial fields or strategy eligibility."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.cn_issuer_notice_readings import (
    CONFIRMED, DEFAULT, READINGS, ROOT, SAFETY, SELECTION, load, persist, pin, reconcile, require,
)
from scripts.cn_issuer_notice_scope import REQUESTS, check
from scripts.cn_issuer_notice_windows import PLAN, plan
from scripts.report_cn_interval_links import (
    AUDIT, DESTINATION, FOLDER, RESULT, assemble, compare_layers, metrics, summary, supplement,
)

PROOF = "b07edd1981486360743c26f4063f939c956a5fa223c9e445905c42755510a88c"
# Only the specific dated statements in the registration review qualify.
# The date printed in the original 000611 statement needs a same-day correction.
DATED = {"1200288768": "20141013", "1200324485": "20141029", "1202315380": "20160511",
         "1202571497": "20160817", "1202704710": "20160919", "1205487028": "20181009",
         "1208616225": "20201027"}
ORIGINAL = "1200317814"
CORRECTION = "1200319162"


def known(meta, current, windows):
    return (meta["code"], meta["organization"]) == (current["code"], current["organization"]) and (
        meta["day"] < current["day"] and any(a <= meta["day"] <= b < current["day"] for a, b in windows))


def effective(path, reading, subset):
    """Keep the old and replacement dates. Only the explicit correction can supersede this original."""
    key = Path(path).stem
    agreed = reading["agreed"]
    if key in DATED:
        require(agreed.get("dates") == [DATED[key]] and not agreed.get("after"), "Unexpected effective date")
        return DATED[key]
    if key == ORIGINAL:
        pair = [v for p, v in subset.items() if Path(p).stem == CORRECTION]
        require(len(pair) == 1 and pair[0]["printed"] and pair[0]["name"] == reading["declared"]
                and agreed["before"] == ["20141027"] and pair[0]["agreed"]["after"] == ["20141022"]
                and pair[0]["agreed"]["before"] == ["20141022", "20141027"],
                "Absent or mismatched correction")
        return "20141022"
    return None


def examine(current, windows, day, ordinary, files, readings, aliases):
    """No heading by majority and no effective date inferred from publication."""
    code, org, word = current["code"], current["organization"], current["company"]
    require(word and current["status"] == "unmarked" and current["period"] < current["day"]
            and aliases[word] == {(code, org)}, "Changed or ambiguous original issuer")
    subset = {p: readings[p] for p, item in files.items() if known(item, current, windows)}
    require(all(p in subset and not files[p]["name_change"] and files[p]["day"] == day for p in ordinary)
            and ((not ordinary and day is None) or (day and ordinary)), "Unbound ordinary notice")
    related = sorted(p for p in subset if files[p]["name_change"])
    chosen = [p for p in ordinary if subset[p]["printed"] and subset[p]["name"] == word]
    earlier = bool(chosen and len(chosen) == len(ordinary))
    registered, conflicting, notes = {}, {}, []
    for p in related:
        record, published = subset[p], files[p]["day"]
        if not (record["printed"] and record["licence"] and record["registration"] and record["declared"]):
            continue
        changed = effective(p, record, subset)
        if changed is None:
            notes.append(p)
            continue
        require(changed < current["day"] and published <= changed, "Change not contemporaneously established")
        if Path(p).stem == ORIGINAL:
            require([files[k]["day"] for k in related if Path(k).stem == CORRECTION] == [published] == ["20141022"],
                    "Wrong original or correction publication date")
        target = registered if record["declared"] == word else conflicting
        target[p] = changed
    # A dated old heading can precede the change only when the change
    # statement identifies that same old issuer. Preserve every equal-date conflict.
    old = sorted(p for p in ordinary if p not in chosen)
    single = len(set(registered.values())) == 1
    bridge = single and (not old or all(subset[p]["printed"] and subset[p]["name"]
                         and all(day < change and day < files[k]["day"]
                                 and subset[k]["name"] == subset[p]["name"] for k, change in registered.items())
                         for p in old))
    support = [day] if earlier else []
    if bridge:
        support.extend(registered.values())
    veto = bool(support and any(d >= max(support) for d in conflicting.values()))
    verdict = ("registration_conflict" if veto else "notice_heading" if earlier else
               "registered_change" if bridge else "unresolved")
    return dict(code=code, subject=current["day"], latest=day, ordinary=ordinary, matches=chosen, different=old,
                related=related, registration=registered, historical_other=conflicting, undated=notes,
                heading=earlier, change=bool(bridge), blocked=veto, verdict=verdict,
                accepted=verdict in {"notice_heading", "registered_change"})


def bind(base):
    stored = load(base / ROOT / "plan", PLAN)
    scope = load(base / ROOT / "scope", SELECTION)
    packet = load(base / ROOT / "readings", READINGS)
    files = check(base, scope)
    require(pin(files) == REQUESTS and stored == plan(base) and packet["source"] == CONFIRMED
            and packet["selection"] == SELECTION and packet["host"] == "quantitative"
            and files.keys() == packet["results"].keys(), "Unverified earlier notice or assigned report")
    aliases, readings = defaultdict(set), {}
    for p, item in sorted(files.items()):
        review = packet["results"][p]
        r = review["complete"]
        require(r["complete"] and not r["conflicting"] and r == reconcile(review["fields"], item["code"], {}),
                "Unverified reader comparison")
        readings[p] = r
        for view in review["fields"].values():
            for value in [view["legal"], *view["changes"]]:
                if value:
                    aliases[value].add((item["code"], item["organization"]))
    results = {}
    for path, current in sorted(stored["subjects"].items()):
        rows = [v for v in scope["subjects"] if v[:2] == [current["code"], current["day"]]]
        require(len(rows) == 1, "Conflicting earlier dates")
        results[path] = examine(current, stored["individual"][path], *rows[0][2:], files, readings, aliases)
    require(set(files) == {p for v in results.values() for p in v["ordinary"] + v["related"]},
            "Dropped earlier evidence")
    return results


def detail(base):
    evidence = bind(base)
    prior = load(base / FOLDER / "interval-links", RESULT)
    positions, docs, former, history, outcomes, _, _, _ = supplement(base)
    baseline = load(base / DESTINATION / "reconciliation", AUDIT)
    require(not set(prior["confirmed"]).intersection(evidence), "Repeated issuer support")
    accepted = {p: v["verdict"] for p, v in evidence.items() if v["accepted"]}
    for p, label in ({p: "previous_interval" for p in prior["confirmed"]} | accepted).items():
        old = outcomes[p]
        require(not old["routes"]["combined"] and (p not in accepted or old["result"] == "none"),
                "Unexpected prior identity evidence")
        outcomes[p] = dict(old, result=label, routes=dict(old["routes"], combined=True))
    rows, combined = assemble(positions, docs, former, outcomes, baseline["records"], history["inventory"]["possible"])
    cases = compare_layers(rows, prior["records"])
    totals = {}
    for label, n in (("all", 5262), ("normal", 4313)):
        cohort = [r for r in cases if label == "all" or r["normal"]]
        audit = summary([r for r in combined if label == "all" or r["normal"]], n)
        improved = [r for r in cohort if not r["prior"] and r["now"]]
        require(audit["sources"] == baseline["totals"][label]["sources"] and all(
                set(r["paths"]).intersection(accepted) for r in improved), "Changed numerical or issuer scope")
        routes = Counter("change" if any(accepted.get(p) == "registered_change" for p in r["paths"])
                         else "heading" for r in improved)
        totals[label] = dict(metrics(cohort), routes=routes, primary=audit["primary"])
    return dict(source=RESULT, inputs=[PLAN, SELECTION, READINGS], findings=evidence, confirmed=accepted,
                methods=Counter(v["verdict"] for v in evidence.values()), records=cases, totals=totals, **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = detail(base)
    require(pin(packet) == PROOF, "Different announcement evidence")
    if save:
        persist(base / ROOT / "links", packet)
    return dict(proof=pin(packet), decisions=packet["methods"], totals=packet["totals"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
