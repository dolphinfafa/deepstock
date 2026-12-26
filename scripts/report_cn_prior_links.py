"""Recheck uncovered names with separately collected earlier covers. Preserve the first comparison."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_documents import A_ADDITIONAL, A_EXISTING, A_REUSE, ANCHORS, PAPERS
from scripts.cn_contemporary_directory import start
from scripts.cn_prior_fields import company
from scripts.cn_prior_receipts import flags, identities, merge
from scripts.cn_prior_sample import groups, open_register, sample
from scripts.cn_prior_text import VERSIONS
from scripts.report_cn_contemporary_identity import PRINTED
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_prior_allocations import MATCHES
from scripts.report_cn_prior_inventory import EXCEPTIONS, directory
from scripts.report_cn_prior_matches import FIELDS, PROOFS, observation
from scripts.report_cn_prior_names import CHOICES, ORIGINALS, fixed_set
from scripts.report_cn_statement_evidence import require

EARLY = {
    "server": ("edc20df10b38c16d2f671825744c87917376760e3e4cb0bdd7710bfefb5fe7e9", A_EXISTING,
               "ded1ddd86d8e5aa29a49c3d5f7815b08fb4ef474c6d7ffb1743ae963d247d3a3"),
    "quantitative": ("390163a7c5f75048d1acee28636fde9a28728e574e2be20e023379398e68f526", A_REUSE,
                     "6dd28ec1db496b1081c585718eb91a63555949fd8071fbbbe0bb3452d22c3d83"),
}


def validate(r, item):
    a, b = r["pdfium"], r["pypdf"]
    who, legal = company(a, b)
    printed = who == "direct" and all(not v["doubled"] and v["printed"] in PRINTED for v in (a, b))
    complete = 0 < r["pages"][0] == r["pages"][1] <= 10 and not any(r["issues"].values())
    require(r["code"] == item["code"] and r["period"] == item["period"] and who == r["status"]
            and legal == r["name"] and printed == r["printed"] and complete == r["complete"],
            "Changed cover or issuer date")
    return complete and printed and r["form"] == item["role"]


def originals(base, selected, inventories):
    verified = {}
    for host, (proof, key, receipts) in EARLY.items():
        data = open_register(base / ANCHORS / "readings", proof)
        records, ledger = data["records"], data["ledger"]
        chosen = dict(inventories[key])
        if host == "quantitative":
            chosen.update(inventories[A_ADDITIONAL])
        require(records.keys() == ledger.keys() == chosen.keys() and not verified.keys() & records.keys()
                and data["source"] == key and data["host"] == host and pin(ledger) == receipts
                and data["versions"] == VERSIONS and not data["secondary"]
                and pin({p: r["proof"] for p, r in records.items()}) == data["texts"],
                "Different earlier archive or collection")
        if host == "server":
            require(pin({p: v[0] for p, v in ledger.items()}) == ORIGINALS, "Different retained originals")
        for path, row in records.items():
            sha, stamp, size = ledger[path]
            item = selected[path]
            require(size > 0 and datetime.fromisoformat(stamp).tzinfo and len(sha) == 64
                    and [item["period"], item["code"], item["kb"]] == chosen[path], "Wrong cover receipt")
            verified[path] = dict(row, valid=validate(row, item), sha=sha)
    return verified


def issuers(identity, selected, proof):
    names = defaultdict(set)
    for r in identity.values():
        if r["name"]:
            names[r["name"]].add((r["code"], r["org"]))
    for p, r in proof.items():
        for key in ("pdfium", "pypdf"):
            legal = r[key]["legal"]
            if legal:
                names[legal].add((selected[p]["code"], selected[p]["organization"]))
    return names


def check(subject, reading, choices, covers, names):
    """Use the bound directory and direct, unmarked earlier papers only. No chain of inferred names."""
    issuer = subject["code"], subject["org"]
    legal = subject["name"]
    require(subject["status"] == reading["status"] == "name_only" and legal and reading["name"] == legal
            and not subject["supports"], "Identity already linked or uncertain")
    blocked = {d for d, _, _ in choices["warnings"]}
    candidates, missing, conflicts = {}, [], []
    for entry in choices["chosen"]:
        period, day, path = entry["period"], entry["day"], entry["path"]
        require((entry["code"], entry["organization"]) == issuer and period < subject["period"]
                and period < day < subject["day"] and start(subject["day"]) <= day, "Bad earlier report")
        if path not in covers:
            missing.append(path)
            continue
        anchor = covers[path]
        require(anchor["code"] == subject["code"] and anchor["period"] == period, "Different earlier cover")
        if (anchor["status"] == "conflict" or anchor["form"] != entry["role"]
                or (anchor["name"] and anchor["name"] != legal)):
            blocked.add(period)
            conflicts.append(path)
        if anchor["valid"] and anchor["status"] == "direct" and anchor["name"] == legal:
            candidates[path] = (period, entry["role"])
    marks = sorted(p for p, (period, _) in candidates.items() if period in blocked)
    passed = sorted(set(candidates) - set(marks))
    denial = ""
    if not reading["complete"] or subject["title"] != "unmarked":
        denial = "subject"
    elif names[legal] != {issuer}:
        denial = "ambiguous_name"
    if denial:
        passed = []
    roles = {candidates[p][1] for p in passed}
    source = "both" if len(roles) == 2 else next(iter(roles), denial or "none")
    return dict(source=source, supports=passed, warnings=marks, conflicts=sorted(conflicts), missing=sorted(missing))


def enhanced(original, choices, selected, covers, readings):
    identity, result = dict(original), {}
    names = issuers(original, selected, covers)
    for p, offers in sorted(choices.items()):
        check_result = check(original[p], readings[p], offers, covers, names)
        result[p] = check_result
        if check_result["supports"]:
            identity[p] = dict(original[p], status="earlier", supports=check_result["supports"])
    return identity, result


def compare(rows, old, publications, readings, identity, links):
    records = []
    for row, prior in zip(rows, old, strict=True):
        item = observation(row, publications, readings, identity)
        require(item["item"] == prior["item"] and item["amounts"]["different"] == prior["loose_support"]
                and (item["supported"] or not prior["supported"]), "Changed sign sample or lost earlier support")
        paths = [p for k in ("prior", "current") for p in item["version"][k]["own"]]
        new = [p for p in paths if p in links and links[p]["supports"]]
        summary = any(links[p]["source"] == "summary" for p in new)
        records.append(dict(item, added=item["supported"] and not prior["supported"],
                            needs_summary=item["supported"] and summary,
                            added_same=item["same_legal"] and not prior["same_legal"],
                            added_explicit=item["explicit"] and not prior["explicit"]))
    return records


def report(base=DEFAULT.parent, save=False):
    original, choices, selected, inventories = fixed_set(base)
    covers = originals(base, selected, inventories)
    entries, storage, _ = directory(base)
    versions = {p: r[-1] for p, r in storage.items() if r[-1]}
    readings = merge(base / PAPERS, PROOFS, entries, versions, True)
    prior, publications = identities(entries, readings, EXCEPTIONS)
    require(prior == original["identity"], "Prior identity register changed")
    identity, links = enhanced(prior, choices, selected, covers, readings)
    records = compare(sample(base), original["records"], publications, readings, identity, links)
    packet = dict(identity=identity, links=links, records=records, earlier=CHOICES, original=MATCHES,
                  proofs={k: v[0] for k, v in EARLY.items()}, holdout_locked=True,
                  strategy_input_approved=False, returns_examined=False)
    if save:
        persist(base / ANCHORS / "linked", packet)
    return dict(proof=pin(packet), before=flags(prior), after=flags(identity), covers=len(covers),
                valid=sum(r["valid"] for r in covers.values()), types=Counter(r["source"] for r in links.values()),
                affected={key: sum(bool(r[key]) for r in links.values()) for key in ("warnings", "conflicts", "missing")},
                coverage=groups(records, FIELDS + ("added", "needs_summary", "added_same", "added_explicit")),
                holdout_locked=True, strategy_input_approved=False, returns_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.save), sort_keys=True))
