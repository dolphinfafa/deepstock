"""Reconcile the 228 attachment scans to every original C1 gap. No provider values or changed dates."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_leads import (
    ALL, AREAS, DEFAULT, FOLDER_NAME, REGISTER, ROOT, check,
)
from scripts.cn_comparative_gaps import LOCKS, load, pin, require
from scripts.cn_comparative_titles import directory_symbol
from scripts.cn_prior_text import VERSIONS
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_lead_locations import EVIDENCE, REFERENCES, totals
from scripts.report_cn_lead_long import LONG


REGISTRY = "lead-inventory"
LEVELS = ("versions", "scoped_date", "changed", "within_file", "nearby", "label",
          "uncertain", "period_alone", "no_locator", "no_attachment")


def label(file, part):
    flags = set(part["flags"])
    if "aligned" in flags and "period" in flags:
        return "versions"
    if {"dated", "scope"} <= flags:
        return "scoped_date"
    if {"signed", "strong", "period"} <= flags:
        return "changed"
    if {"signed", "period"} <= flags:
        return "within_file"
    if "signed" in flags:
        return "nearby"
    if "owner" in flags:
        return "label"
    if file["unequal"] or any(file["issues"]) or any(file["blank"]) or part["different"] or part["unequal"]:
        return "uncertain"
    return "period_alone" if "period" in flags else "no_locator"


def fold(files, links, claims):
    result = []
    for i, r in enumerate(claims):
        tags = defaultdict(list)
        partial, separate, extended = [], [], []
        for p in sorted(links.get(i, [])):
            file = files[p]
            value = file["evidence"][r["period"]]
            tags[label(file, value)].append(p)
            if file["unequal"] or any(file["issues"]) or any(file["blank"]):
                partial.append(p)
            if value["different"] or value["unequal"]:
                separate.append(p)
            if file["extended"]:
                extended.append(p)
        which = next((k for k in LEVELS if k in tags), "no_attachment")
        result.append(dict(index=i, symbol=r["symbol"], period=r["period"], role=r["role"], cutoff=r["cutoff"],
                           day=r["reported"], paths=dict(tags), first=which, partial=partial, extended=extended,
                           disagreement=separate))
    return result


def cohort(records):
    dates = {(r["symbol"], r["day"]) for r in records}
    return dict(uses=len(records), months=len({(r["symbol"], r["cutoff"]) for r in records}),
                periods=len({(r["symbol"], r["day"], r["period"]) for r in records}),
                dates=len(dates), symbols=len({s for s, d in dates}), roles=Counter(r["role"] for r in records))


def summary(records):
    hits = [r for r in records if r["paths"]]
    return dict(all=cohort(records), represented=cohort(hits), absent=cohort([r for r in records if not r["paths"]]),
                levels={k: cohort([r for r in records if r["first"] == k]) for k in LEVELS},
                memberships={k: cohort([r for r in hits if r[k]]) for k in ("partial", "disagreement", "extended")})


def combine(root, proofs, claims):
    links = defaultdict(set)
    files, manifest = {}, {}
    require(set(proofs) == AREAS.keys(), "Missing host")
    for group, key in sorted(proofs.items()):
        require(DIGEST.fullmatch(key), "Invalid locations key")
        local = load(root / EVIDENCE, key)
        rows = check(group, json.loads((root / (group + ".json")).read_bytes()))
        require(local["group"] == group and local["receipt"] == REFERENCES[group]
                and local["manifest"] == AREAS[group][2] and local["versions"] == VERSIONS
                and DIGEST.fullmatch(local["locations"]) and local["records"].keys() == rows.keys()
                and not files.keys() & rows.keys() and not local["provider_values_used"]
                and not local["input_changes"], "Unverified attachment set")
        for path, (code, day, size, kind, digest, uses) in rows.items():
            file = local["records"][path]
            require(all(DIGEST.fullmatch(file[k]) for k in ("source", "native", "text", "locations"))
                    and file["extended"] == (path in LONG) == (file["text"] != file["native"])
                    and file["pages"] > 0 and (path not in LONG or
                    (file["source"] == LONG[path][0] and file["pages"] == LONG[path][1]))
                    and file["evidence"].keys() == {p for i, p, r in uses}, "Different file or periods")
            for i, period, role in uses:
                claim = claims[i]
                require((directory_symbol(claim["symbol"], day), claim["reported"], claim["period"], claim["role"])
                        == (code, day, period, role) and day < claim["cutoff"] and path not in links[i],
                        "Different date or use")
                links[i].add(path)
        files.update(local["records"])
        manifest.update(rows)
    require(pin(manifest) == ALL and len(files) == 228 and len(links) == 360, "Changed union")
    return files, links, manifest


def report(base, server, previous, additional, *, save=False):
    keys = dict(server=server, previous=previous, additional=additional)
    root = base / ROOT
    claims = load(root / "missing", REGISTER)["records"]
    require(len(claims) == 427, "Different uses")
    files, links, manifest = combine(root / FOLDER_NAME, keys, claims)
    records = fold(files, links, claims)
    counts = summary(records)
    focus = counts["represented"]
    require(counts["all"]["months"] == 402 and [focus[k] for k in ("uses", "months", "periods", "dates", "symbols")]
            == [360, 343, 109, 101, 98], "Lost repeated or overlapping uses")
    separate = {k: totals({p: r for p, r in files.items() if manifest[p][3] == k})
                for k in sorted({r[3] for r in manifest.values()})}
    packet = dict(keys=keys, manifest=ALL, claims=REGISTER, records=records, counts=counts, categories=separate,
                  files=totals(files), provider_values_used=False, **LOCKS)
    proof = pin(packet)
    if save:
        require(persist(root / REGISTRY, packet) == proof, "Changed locator register")
    return dict(proof=proof, counts=counts, categories=separate, files=packet["files"],
                provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    for name in AREAS:
        cli.add_argument("--" + name, required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
