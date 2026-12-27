"""Audit the complete earlier issuer windows and all original cover receipts with no arithmetic association."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_issuer_covers import GROUPS, HELD, LIMIT, MANIFESTS
from scripts.capture_cn_issuer_remainder import FAILED, FIRST, REJECTED, budget, selection as accepted_paths
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_comparative_fields import READERS, ROOT, open_register
from scripts.cn_comparative_gaps import LOCKS, load, pin, require
from scripts.cn_comparative_issuer import AREA, FIELDS, RETAINED, directory
from scripts.cn_comparative_retained import audited_links, describe, evaluate, record_names
from scripts.cn_prior_text import VERSIONS
from scripts.cn_release_stream import DIGEST
from scripts.prepare_cn_issuer_covers import SELECTION, inventory
from scripts.report_cn_prior_links import validate
from scripts.report_cn_retained_identity import support


SOURCES = {
    "server": "0ab8785de99b3748a4017a119f9c3e784cede5338c0d866e2676b85a5b8ba39c",
    "previous": "a0c1aef53a82b0ce28e2a7bb0caef82fc7a2816446ad9f8ba75fef963eb4002f",
}
RESULTS = "expanded-names"


def verify_receipt(row, item, path, receipt):
    sha, received, size = receipt
    require(DIGEST.fullmatch(sha) and DIGEST.fullmatch(row["proof"]) and type(size) is int and size > 0
            and datetime.fromisoformat(received).utcoffset() is not None and item["path"] == path
            and item["day"] == path[10:20].replace("-", "") and item["period"] < item["day"]
            and item["role"] in ("full", "summary") and set(row["issues"]) == set(READERS)
            and len(row["pages"]) == 2 and all(type(n) is int and 0 <= n <= 10 for n in row["pages"]),
            "Invalid source, position or collection clock")
    return dict(row, valid=validate(row, item), sha=sha)


def verify_group(packet, group, ledger, selection, held):
    records, receipts = packet["records"], packet["ledger"]
    require(group in GROUPS and group == packet["group"]
            and packet["host"] == ("server" if group == "server" else "quantitative")
            and not packet["secondary"] and packet["versions"] == VERSIONS and packet["returns_examined"] is False
            and packet["provider_values_used"] is False and all(packet[k] == v for k, v in LOCKS.items())
            and pin(receipts) == ledger and records.keys() == receipts.keys() <= selection.keys()
            and not held.keys() & records.keys()
            and packet["texts"] == pin({p: v["proof"] for p, v in records.items()}),
            "Wrong host, changed reading or document outside the selected paths")
    if group == "additional":
        require(packet["rejected"] == {REJECTED: pin(FAILED)} and packet["requested"] == MANIFESTS[group][2]
                and REJECTED not in records and all(0 < v[2] <= LIMIT for v in receipts.values())
                and sum(v[2] for v in receipts.values()) <= budget(records, receipts), "Cover budget or exception")
    subset = {}
    for path, reading in sorted(records.items()):
        item = selection[path]
        subset[path] = [item["period"], item["code"], item["kb"]]
        held[path] = verify_receipt(reading, item, path, receipts[path])
    require(pin(subset) == packet["source"], "Changed reading manifest")
    if group == "additional":
        failed = selection[REJECTED]
        requested = subset | {REJECTED: [failed["period"], failed["code"], failed["kb"]]}
        require(inventory(requested) == MANIFESTS[group] and accepted_paths(requested) == subset,
                "Unexpected missing file or changed rejection")
    else:
        require(inventory(subset) == MANIFESTS[group], "Different cover assignment")


def all_covers(base, selection, catalog, shared, keys, ledgers):
    require(set(keys) == set(ledgers) == set(GROUPS) and all(DIGEST.fullmatch(v) for v in [*keys.values(),
            *ledgers.values()]) and all(keys[k] == SOURCES[k] and ledgers[k] == HELD[k] for k in SOURCES),
            "Unverified earlier holdings")
    overlap = {p: [r["period"], r["code"], r["kb"]] for p, r in selection.items() if p in shared}
    require(inventory(overlap) == MANIFESTS["shared"]
            and all(catalog[p] == selection[p] and validate(shared[p], catalog[p]) == shared[p]["valid"]
                    for p in overlap), "Earlier covers changed")
    combined = dict(shared)
    for k in GROUPS:
        packet = open_register(base / AREA / "readings", keys[k])
        verify_group(packet, k, ledgers[k], selection, combined)
    require(selection.keys() - combined.keys() == {REJECTED}
            and len(combined) == len(shared) + len(selection) - len(overlap) - 1, "Other earlier cover missing")
    return combined


def preserve(previous, current):
    """A new candidate must clear old title and spelling conflicts even after a directory is extended."""
    require(all(previous[k] == current[k] for k in ("code", "period", "day", "title", "special", "days"))
            and current["aliases"] >= previous["aliases"], "Issuer, decision clock or alias history changed")
    if "choices" not in previous:
        require(current["result"] == previous["result"] in ("marked", "transition") and not current["supports"],
                "Reversed retained exclusion")
        return current
    review = current["evidence"]
    require(not current["absent"] and not current["gaps"] and set(review["missing"]) <= {REJECTED}
            and not (current["supports"] and (current["choices"]["warnings"] or review["conflicts"]
                                             or review["warnings"] or current["aliases"] != 1)),
            "Unresolved identity or cover history")
    if review["missing"]:
        require(review["missing"] == [REJECTED] and any(e["path"] == REJECTED for e in current["choices"]["chosen"]),
                "Unexpected missing issuer cover")
        return dict(current, result="rejected_cover", supports=[], expanded=current["result"])
    earlier = previous["evidence"]
    veto = bool(previous["choices"]["warnings"] or earlier["conflicts"] or earlier["warnings"]
                or previous["aliases"] != 1 or previous["result"] in ("ambiguous_name", "conflict"))
    if veto and current["supports"]:
        return dict(current, result="earlier_conflict", supports=[], expanded=current["result"])
    return current


def reconcile(base, selected, resources, keys, ledgers):
    known, days, listings, catalog, retained = resources
    covers = all_covers(base, selected["selected"], catalog, retained, keys, ledgers)
    catalog = catalog | selected["selected"]
    fields = load(base / ROOT / "fields", FIELDS)
    original = load(base / ROOT / "retained-identity", RETAINED)
    papers = fields["records"]
    require(len(papers) == 12141 and not fields["provider_values_used"] and not fields["input_changes"]
            and not original["provider_values_used"] and original["fields"] == FIELDS
            and {k for k, v in papers.items() if v["publisher"] == "name_only"} == original["subjects"].keys(),
            "Different pre-extension register")
    before, aliases = record_names(base, fields, known, catalog, covers)
    existing = audited_links(papers, aliases)
    require(pin(before) == original["original"] and existing.keys() == original["existing"].keys(),
            "Different initial decision")
    for path, item in existing.items():
        old = original["existing"][path]
        require(item["issuers"] >= old["issuers"] and dict(item, issuers=old["issuers"]) == old,
                "Earlier link or alias removed")
    subjects, changes = {}, Counter()
    for path, old in sorted(original["subjects"].items()):
        row = evaluate(papers[path], known, days, listings, catalog, covers, aliases)
        require(row.get("choices") == selected["choices"].get(path), "Selections differ from initial search")
        decision = preserve(old, row)
        subjects[path] = decision
        changes[old["result"] + "/" + decision["result"]] += 1
    names = {k: [list(p) for p in sorted(v)] for k, v in aliases.items()}
    active = {k: v for k, v in subjects.items() if v["supports"]}
    require(len(subjects) == 695 and len(selected["choices"]) == 650
            and all(not v["evidence"]["missing"] for v in active.values()), "Incomplete issuer review")
    blocked = [p for p, r in subjects.items() if r["result"] == "rejected_cover"]
    require(blocked and all(subjects[p]["code"] == "000528" for p in blocked), "Missing failure or wrong issuer")
    stats = Counter(r["status"] for k, r in covers.items() if k in selected["selected"])
    both = {k: v for k, v in active.items() if v["evidence"]["source"] == "both"}
    same_period = {k: v for k, v in both.items() if any(
        {catalog[p]["role"] for p in v["supports"] if catalog[p]["period"] == when} == {"full", "summary"}
        for when in {catalog[p]["period"] for p in v["supports"]})}
    return dict(selection=SELECTION, previous=RETAINED, fields=FIELDS, original=pin(before), names=pin(names),
                rejected={REJECTED: pin(FAILED)}, unavailable=blocked, prefix=FIRST,
                keys=keys, ledgers=ledgers, combined=pin(covers), status=stats, existing=existing, subjects=subjects,
                examined=len(papers), movements=dict(changes), supported=len(active), complete_covers=len(active),
                signed=support(papers, subjects), both=len(both), paired_covers=sorted(same_period),
                paired_signed=support(papers, same_period), provider_values_used=False, **LOCKS)


def conflicts(result):
    subjects = result["subjects"]
    counts = Counter()
    for item in subjects.values():
        if item["result"] == "conflict":
            warning, clash = bool(item["choices"]["warnings"]), bool(item["evidence"]["conflicts"])
            require(warning or clash, "Missing conflict evidence")
            counts["both" if warning and clash else "issuer" if clash else "warning"] += 1
    missing, = result["unavailable"]
    item = subjects[missing]
    return dict(reasons=counts, blocked=[item[k] for k in ("code", "period", "day", "expanded")],
                warning=bool(item["choices"]["warnings"]), conflict=bool(item["evidence"]["conflicts"]),
                distinct=len({i["code"] for i in subjects.values() if i["supports"]}),
                distinct_pair=len({subjects[k]["code"] for k in result["paired_covers"]}))


def report(base, reading, receipt, *, save=False):
    selected, _, resources = directory(base)
    require(pin(selected) == SELECTION and selected == load(base / AREA / "selected", SELECTION)
            and not selected["provider_values_used"] and not selected["input_changes"], "Wrong issuer directory")
    result = reconcile(base, selected, resources, dict(SOURCES, additional=reading), dict(HELD, additional=receipt))
    proof = pin(result)
    if save:
        require(persist(base / AREA / RESULTS, result) == proof and load(base / AREA / RESULTS, proof) == result,
                "Changed issuer result")
    return dict(proof=proof, **describe(result), movements=result["movements"], complete_covers=result["complete_covers"],
                signed=result["signed"], paired=len(result["paired_covers"]), paired_signed=result["paired_signed"],
                cases=result["status"], breakdown=conflicts(result), provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--reading", required=True)
    cli.add_argument("--receipt", required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
