"""Rebuild the prior C1 issuer inventory before reconciling the two independent cover archives."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from scripts.cn_primary_covers import (
    ADVANCED, IDS, ORIGINS, anchors, covered, earlier, evidence, read, schedule, verify_link,
)
from scripts.cn_public_reports import resolve
from scripts.report_cn_anchor_covers import (
    CHOICES, COVERS, FOLDER, PRIOR, REQUESTS, REVIEW, SCOPE, SERVER, verified_size, verify_scope,
)
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_dated_repairs import load
from scripts.report_cn_primary_evidence import EXTRA, keyed
from scripts.report_cn_primary_links import AUDIT as LINKS, block, decide, eligible
from scripts.report_cn_primary_positions import AUDIT as POSITIONS, DESTINATION, require, stores
from scripts.report_cn_prior_links import validate

CANDIDATES = "4c269d0051115f26183467673eb606bd16bf1f902cd9a998b8f58ee3ebf91910"
OPEN = "9ae9d796a3706f36a889062b33e30df3938f452c69f79a77f7a83ecd6faf5b4a"
EXTRA_REPORTS = "dc0ded100b3465c22fcfe141f4f1e56ec8d07eebe15963aaf5927470490b419b"
COVER_TEXT = "4a7c572646728aeb6efdce6fe2bb16b48340ef17f916ce31c048a9e2f0ebf6d9"
WIDER = "707762f16e78cc825dd0c57f7c2610fdf9a94baf0654aeef7a3ab8a19b13c92a"
ORIGINS2 = ("cn-advanced-preceding-20261227", "cn-comparative-periods-20261227", "cn-preceding-identity-20261227")
ADDED = "d216fe2cc07b3a6c88a39a91d55b11327b19b618e0a5dc373dc634307c26185c"


def unsupported(row, docs, old):
    return {p for term in row["fields"].values() for p in term["paths"]["exact"]
            if docs[p]["identity"] not in IDS and (p not in old or not old[p]["routes"]["combined"])}


def prospects(roles, decisions, entries):
    """A newly usable form cannot repair a different role's rejected version or ambiguous name."""
    eligible_forms = {}
    for p in set().union(*roles):
        if p not in decisions or decisions[p]["result"] != "none":
            continue
        omitted = decisions[p]["excluded"]
        possible = sorted(q for q in decisions[p]["absent"] if entries[q]["period"] not in omitted)
        if possible:
            eligible_forms[p] = possible
    full = [j for j, paths in enumerate(roles) if paths and paths <= eligible_forms.keys()]
    return eligible_forms, full


def verified(base):
    locations = load(base / DESTINATION / "positions", POSITIONS)["records"]
    old = load(base / DESTINATION / "links", LINKS)
    mapping = keyed(old["records"], "code", "cutoff")
    cases, _, weak, source, ids, extended, _, extra, group = evidence(base)
    original = {p: decide(p, source, ids, extended, extra, group) for p in sorted(weak)}
    require(len(original) == 99 and len(cases) == len(mapping) == 341 and original == old["decisions"]
            and group[0] == old["assignments"] and group[1] == old["gaps"], "Earlier register changed")
    positions = [r for r in locations if r["category"] == "identity"]
    fresh = [r for r in positions if (r["code"], r["cutoff"]) not in mapping]
    require(len(positions) == 367 and len(fresh) == 26 and pin(fresh) == EXTRA, "Different additional cases")
    roles = {k: paths for k, r in keyed(positions, "code", "cutoff").items()
             if (paths := unsupported(r, source["docs"], original))}
    active = set().union(*roles.values())
    unseen = {p for p, refs in old["anchors"].items() if not any(refs)}
    entries = {v["path"]: v for g in old["assignments"].values() for v in g["chosen"]}
    choices, possible = prospects(list(roles.values()), original, entries)
    first = sorted({v for paths in choices.values() for v in paths})
    require(len(roles) == 315 and len(active) == 87 and pin(sorted(active)) == OPEN
            and len(unseen) == 66 and len(entries) == 226 and len(choices) == 3
            and len(possible) == 14 and pin(first) == CANDIDATES, "Changed effective inventory")
    additional = sorted(active - original.keys())
    require(len(additional) == 12 and pin(additional) == EXTRA_REPORTS, "Missing extra subjects")
    roots = stores(base)
    new = {p: read(p, roots, ids[p], source["docs"][p]["source"], 10) for p in additional}
    require(pin(new) == COVER_TEXT, "New cover evidence changed")
    case_keys = list(roles)
    inventory = dict(unseen={p: entries[p] for p in sorted(unseen)}, forms=choices,
                     possible=[list(case_keys[i]) for i in possible], active=sorted(active))
    return locations, source, ids, extended, extra, group, original, mapping, new, inventory


def collect_links(people, rows):
    chosen = {}
    for p, assignment in rows.items():
        for row in assignment["chosen"]:
            require(eligible(people[p], row) and row["path"][10:20].replace("-", "") == row["day"]
                    and chosen.setdefault(row["path"], row) == row, "Non-prior or conflicting public metadata")
    return chosen


def supplemental(base, ids, original, new, source, names, letter):
    candidates = {p: ids[p] for p, r in original.items() if r["result"] == "incomplete"}
    candidates.update({p: ids[p] for p, r in new.items() if not block(ids[p], r, source["general"][p]["name"], names)})
    origins = tuple(dict.fromkeys((*ORIGINS, ADVANCED, *ORIGINS2)))
    found, proofs, spans, gaps = schedule(base, candidates, origins=origins)
    expanded = {p: earlier(v, list(found[v["code"]].values())) for p, v in candidates.items() if covered(v, gaps)}
    require(len(candidates) == 5 and len(gaps) == 3 and len(expanded) == 2 and pin(expanded) == WIDER,
            "Changed directory geometry")
    a = [p for p, r in candidates.items() if r["code"] == "002347"]
    require(len(a) == 1 and ["002347", "20100101", "20100930"] in gaps
            and candidates[a[0]]["day"] == "20101026" and candidates[a[0]]["organization"] == "9900010349"
            and earlier(candidates[a[0]], list(found["002347"].values())) == {"chosen": [], "warnings": []}
            and pin(letter) == CHOICES, "Unverified supplementary day or competing report")
    expanded[a[0]] = letter
    return expanded, collect_links(candidates, expanded), dict(spans=spans, proof=pin(proofs), earlier_gaps=gaps)


def joint_scope(base, inventory, added, packet):
    items = inventory["unseen"] | added
    require(pin(items) == SCOPE == packet["scope"] and pin(packet["directory"]) == CHOICES
            and packet["host"] == "quantitative" and packet["server"] == SERVER and packet["prior"] == PRIOR,
            "Unbound host receipt")
    roots = stores(base)
    available = {p: r[1] for p in items if (r := resolve(p, roots))}
    initials = set().union(*inventory["forms"].values())
    ledger = packet["ledger"]
    covers = packet["records"]
    require(ledger.keys() == covers.keys() and pin({p: items[p] for p in covers}) == REVIEW == packet["public"]
            and len(covers) == 31 and not available.keys() & covers.keys(), "Overlapping source archives")
    selected = {p: items[p] for p in sorted(initials | added.keys())
                if p in covers and p not in available}
    # The same organization can appear under several releases. Use the exact fixed paths from the prior inventory.
    opened = {p: v for p, v in selected.items() if Path(p).stem in {
        "63710387", "63815265", "63815278", "1200131714", "1203897157", "60651247",
        "57752985", "57752986", "58291925", "58291938"}}
    verify_scope(dict(scope=items, server=available, requests=opened), packet["directory"])
    received = {p: ledger[p] for p in opened}
    require(pin(opened) == REQUESTS and pin(received) == ADDED == packet["additional"]
            and verified_size(received) == packet["size"]
            and pin({p: v[0] for p, v in ledger.items() if p not in opened}) == PRIOR, "Wrong supplemental inputs")
    require(pin({p: r["proof"] for p, r in covers.items()}) == packet["texts"], "Different cover texts")
    for path, doc in covers.items():
        sha, received_at, size = ledger[path]
        require(doc["valid"] == validate(doc, items[path]) and sha == doc["sha"] and size > 0
                and datetime.fromisoformat(received_at).utcoffset() is not None, "Unverified quantitative reading")
    local = anchors(base, {p: items[p] for p in available}, roots)
    require(all(r["digest"] == available[p] for p, r in local.items()), "Different local cover")
    return local, covers, items


def recheck(base):
    original_rows, source, ids, extended, extra, group, prior, prior_cases, new, inventory = verified(base)
    choices, gaps, local, remote, aliases, _, older = group
    for path, doc in new.items():
        for order in ("layout", "raw"):
            if word := doc[order]["legal"]:
                aliases[word].add((ids[path]["code"], ids[path]["organization"]))
    packet = load(base / FOLDER / "covers", COVERS)
    more, added, metadata = supplemental(base, ids, prior, new, source, aliases, packet["directory"])
    held, covers, entries = joint_scope(base, inventory, added, packet)
    require(not choices.keys() & more.keys() and not remote.keys() & covers.keys(),
            "Repeated subject or quantitative receipt")
    for p in held.keys() & local.keys():
        require(held[p] == local[p], "Reused local anchor differs from the existing reading")
    choices = choices | more
    extended = extended | new
    remote = remote | covers
    local = local | held
    for entries_set, tags in ((held, ("layout", "raw")), (covers, ("pdfium", "pypdf"))):
        for path, item in entries_set.items():
            for order in tags:
                if word := item[order].get("legal"):
                    aliases[word].add((item["code"], entries[path]["organization"]))
    # Recompute all previous links as well, so a new same-period conflict can revoke one.
    verified_links = {p: verify_link(ids[p], extended[p], series, local, aliases) for p, series in choices.items()}
    merged = choices, gaps, local, remote, aliases, verified_links, older
    decisions = {p: decide(p, source, ids, extended, extra, merged) for p in sorted(prior.keys() | new.keys())}
    return original_rows, source["docs"], prior_cases, prior, decisions, inventory, metadata, more, held
