"""Reconcile only the 33 previously unresolved C1 corporate names with conservative prior-period evidence."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_anchor_inventory import LINKS, ORIGINS2, collect_links, verified
from scripts.cn_primary_covers import ADVANCED, ORIGINS, anchors, covered, earlier, schedule
from scripts.cn_primary_introductions import (
    DEFAULT, EVIDENCE, FOLDER, MISSING, ORDERS, PROOF, READERS, SAFETY, load, persist, pin, require,
)
from scripts.cn_public_reports import resolve
from scripts.report_cn_anchor_covers import COVERS
from scripts.report_cn_anchor_effects import assemble, metrics
from scripts.report_cn_existing_anchor import EXISTING, ITEM, OLD, SOURCE, UNREAD
from scripts.report_cn_primary_evidence import AUDIT, keyed, summary
from scripts.report_cn_primary_links import dated, printed
from scripts.report_cn_primary_positions import DESTINATION, stores
from scripts.report_cn_prior_links import validate

OUTPUT = "88a012eb89d719ae1547f261f2e35865b6c9b3eea8fdfbd5dbd38e5204d96558"
PRIOR_LINKS = "db23833b67631340d53de464a466f4ff6ad0df99711fb66adcde2b6bd73ea109"
CANDIDATES = "5751263e49853f5191e88b55a0a9302e1889db25a9ca2b3a3459357263995982"
AVAILABLE = "181db31c00b2ed083f3837cd5ab2012da79b1f6cb2fee3e60f4f767c2bfe3285"


def earlier_register(base, names):
    origins = tuple(dict.fromkeys((*ORIGINS, ADVANCED, *ORIGINS2)))
    found, receipts, spans, gaps = schedule(base, names, origins=origins)
    selected = {p: earlier(v, list(found[v["code"]].values())) for p, v in names.items() if covered(v, gaps)}
    entries = collect_links(names, selected)
    require(not gaps and len(names) == len(selected) == 19 and len(entries) == 58
            and pin(selected) == PRIOR_LINKS and pin(entries) == CANDIDATES, "Changed earlier publications")
    return selected, entries, dict(directory=pin(receipts), spans=spans)


def establish(subject, decision, aliases, group, local, remote):
    """Neither an inferred name nor an unlabelled current cover suffices for its own direct link."""
    kind = decision["result"]
    record = dict(initial=kind, result=kind, references=[], warnings=[], missing=[], resolved=False)
    if kind not in {"direct", "name_only"}:
        return record
    require(decision["compatible"] and subject["status"] == "unmarked", "Unverified name or title")
    word = decision["word"]
    if not word or aliases.get(word) != {(subject["code"], subject["organization"])}:
        return dict(record, result="ambiguous_name")
    if kind == "direct":
        require(set(decision["matching"]).intersection(ORDERS) and set(decision["matching"]).intersection(READERS),
                "No independent direct readings")
        return dict(record, resolved=True)
    require(group is not None, "Prior identity interval incomplete")
    earlier_names = []
    for entry in group["chosen"]:
        path = entry["path"]
        if path in remote:
            require(validate(remote[path], entry) == remote[path]["valid"], "Inconsistent earlier identification")
        if path in local:
            row = local[path]
            if row["anchor"] and printed(row) and row["layout"]["legal"] == word == row["raw"]["legal"]:
                earlier_names.append(path)
    valid, warnings, missing = dated(subject, word, group, {"prior": earlier_names}, local, remote)
    return dict(record, references=valid, warnings=warnings, missing=missing, resolved=bool(valid),
                result="earlier" if valid else "no_direct_earlier")


def supplement(base):
    first = load(base / FOLDER / "effects", EVIDENCE)
    latest = load(base / FOLDER / "introductions", PROOF)
    quantitative = load(base / FOLDER / "covers", COVERS)
    positions, source, ids, _, _, group, _, mapping, _, _ = verified(base)
    origin, _, local, peer, aliases, _, _ = group
    identities = first["documents"]
    reviewed = latest["decisions"]
    paths = sorted(p for p, v in identities.items() if v["result"] == "missing_name")
    require(pin(paths) == MISSING and identities.keys() == reviewed.keys() == latest["readings"].keys(),
            "Wrong earlier selection")
    focused = {p: ids[p] for p in paths if reviewed[p]["result"] == "name_only"}
    earlier_forms, entries, directory = earlier_register(base, focused)
    require(all(v == origin[p] for p, v in earlier_forms.items() if p in origin), "Previous directory changed")
    remote = peer | quantitative["records"]
    require(not (peer.keys() & quantitative["records"].keys()), "Repeated source")
    extra = first["held"]
    for p in extra.keys() & local.keys():
        require(local[p] == extra[p], "Prior file differs")
    local = local | extra
    roots = stores(base)
    archived = {p: v for p, v in entries.items() if resolve(p, roots)}
    require(len(archived) == 46 and pin(archived) == AVAILABLE, "Different stored earlier cover set")
    # Two older full reports occur as subjects elsewhere but had no prior anchor reading here.
    outside = {p: v for p, v in archived.items() if p not in local}
    require({Path(p).stem for p in outside} == {"59019319", "59747575"}, "Unexplained extra coverage")
    restored = anchors(base, outside, roots)
    for p, item in restored.items():
        for tag in ORDERS:
            if word := item[tag]["legal"]:
                aliases[word].add((item["code"], item["organization"]))
    local = local | restored
    directory.update(recovered=restored)
    for p, reading in latest["readings"].items():
        require(reading["source"] == identities[p]["document"] and identities[p]["result"] == reading["previous"],
                "Subject revision changed")
        issuer = ids[p]["code"], ids[p]["organization"]
        for view in reading["views"].values():
            for item in view["claims"]:
                aliases[item["name"]].add(issuer)
    # A new cover can expose an alias conflict. Check all previously collected quantitative names.
    old = load(base / DESTINATION / "links", LINKS)
    metadata = {r["path"]: r for g in [*old["assignments"].values(), *first["added"].values()]
                for r in g["chosen"]}
    for p, doc in quantitative["records"].items():
        for mode in READERS:
            if word := doc[mode].get("legal"):
                aliases[word].add((doc["code"], metadata[p]["organization"]))
    unseen = {p: v for p, v in entries.items() if p not in local and p not in remote}
    require(pin(unseen) == UNREAD, "Additional originals require separate review")
    held = load(base / FOLDER / "existing", EXISTING)
    prior = held["record"]
    require(held["host"] == "quantitative" and held["expected"] == UNREAD
            and held["subject"] == unseen[OLD] == ITEM
            and prior["sha"] == held["ledger"][OLD][0] == SOURCE
            and prior["valid"] == validate(prior, ITEM), "Unverified prior report")
    for mode in READERS:
        if word := prior[mode].get("legal"):
            aliases[word].add((ITEM["code"], ITEM["organization"]))
    remote[OLD] = prior
    del unseen[OLD]
    directory.update(previous=EXISTING)
    decisions = {p: establish(ids[p], reviewed[p], aliases, earlier_forms.get(p), local, remote) for p in paths}
    updated = dict(identities)
    for p, item in decisions.items():
        original = identities[p]
        require(not original["routes"]["combined"], "Original already linked")
        if item["resolved"]:
            updated[p] = dict(original, result=item["result"], routes=dict(original["routes"], combined=True))
    return positions, source["docs"], mapping, first, updated, decisions, directory, unseen


def compare_layers(current, old):
    prior = keyed(old, "code", "cutoff")
    rows = []
    for record in current:
        prev = prior.pop((record["code"], record["cutoff"]))
        require(record["normal"] == prev["normal"] and record["paths"] == prev["paths"]
                and (not prev["now"] or record["now"]), "Lost prior evidence or changed selection")
        rows.append(dict(record, prior=prev["now"]))
    require(not prior, "Missing case")
    return rows


def inspect(base):
    positions, docs, decisions, previous, updates, subjects, history, missing = supplement(base)
    baseline = load(base / DESTINATION / "reconciliation", AUDIT)
    details, combined = assemble(positions, docs, decisions, updates, baseline["records"],
                                 previous["inventory"]["possible"])
    cases = compare_layers(details, previous["records"])
    totals = {}
    for label, broad in (("all", 5262), ("normal", 4313)):
        sample = [v for v in cases if label == "all" or v["normal"]]
        counts = summary([r for r in combined if label == "all" or r["normal"]], broad)
        require(counts["sources"] == baseline["totals"][label]["sources"], "Numerical checks changed")
        changes = metrics(sample)
        totals[label] = dict(changes, primary=counts["primary"])
    return dict(inputs=[EVIDENCE, PROOF, AUDIT, COVERS, EXISTING], documents=subjects,
                directory=history, missing=missing, cases=cases, totals=totals,
                counts=Counter(v["result"] for v in subjects.values()), **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = inspect(base)
    require(pin(packet) == OUTPUT, "Historical issuer evidence changed")
    if save:
        persist(base / FOLDER / "introduced", packet)
    return dict(proof=pin(packet), counts=packet["counts"], totals=packet["totals"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
