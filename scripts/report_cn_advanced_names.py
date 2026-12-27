"""Bind fiscal name-only subjects to independent, strictly earlier printed identities before any amount comparison."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_identity import COVERS, HELD, INVENTORY
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_advanced_directory import IDENTITIES, discover, population
from scripts.cn_advanced_identity import CANDIDATES, ELIGIBLE, PAGES, SELECTION, SUBJECTS, fixed
from scripts.cn_prior_fields import company
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_advanced_evidence import DOCS, LOCKS, PROOFS, pin, require
from scripts.report_cn_prior_links import check, validate

IDENTITY = "838828cb3eb962d2fe77bf63c1d96aaf856df40009bd2a08e0ac385852131888"
RECEIPTS = {
    "server": ["c12bb0d9ff13d99c84a8bf0cb9f5ba54b3af432f402704d44e2fa437512aa5f6", HELD["server"]],
    "previous": ["d8deaf3ae8ffc62acc902f8e2604b0f9aa7fb4bf556bb25f48146ebcca997d2c", HELD["previous"]],
    "additional": ["265bf83499c90e671c00fce5849e74563561591e2d6e77b46982986b7b23571c", "8b4c47086c8b9e041117376c05577d5fb2082e5ccecda9c4eebb81402794553d"],
}


def read_covers(base, selected, *, folder=COVERS, receipts=RECEIPTS, inventory=INVENTORY, shared=None):
    covers = dict(shared or {})
    require(covers.keys() <= selected.keys(), "Unselected shared cover")
    for scope, (key, proof) in receipts.items():
        packet = open_register(base / folder / "readings", key)
        records, ledger = packet["records"], packet["ledger"]
        require(packet["host"] == ("server" if scope == "server" else "quantitative")
                and packet["versions"] == VERSIONS and not packet["secondary"]
                and packet["source"] == inventory[scope][-1] and pin(ledger) == proof
                and records.keys() == ledger.keys() and records.keys() <= selected.keys()
                and not records.keys() & covers.keys()
                and pin({p: v["proof"] for p, v in records.items()}) == packet["texts"],
                "Changed earlier identity readings")
        manifest = {}
        for path, reading in sorted(records.items()):
            sha, received, size = ledger[path]
            item = selected[path]
            require(DIGEST.fullmatch(sha) and datetime.fromisoformat(received).utcoffset() is not None and size > 0
                    and item["day"] == path[10:20].replace("-", "") and item["path"] == path
                    and (scope != "additional" or item["role"] == "summary"), "Wrong issuer cover record")
            manifest[path] = [item["period"], item["code"], item["kb"]]
            covers[path] = dict(reading, valid=validate(reading, item), sha=sha)
        require(pin(manifest) == inventory[scope][-1], "Changed physical cover assignment")
    missing = {p: [v["period"], v["code"], v["kb"]] for p, v in selected.items() if p not in covers}
    require(pin(missing) == inventory["unheld"][-1] and all(selected[p]["role"] == "full" for p in missing),
            "Unexpected unheld prior filing")
    return covers


def bind(base, selected, covers, people):
    """Build a conservative ambiguity veto. Only the dated directory supplies positive evidence."""
    _, roll = population(base)
    known, _ = discover(base, roll)
    require(pin(known) == IDENTITIES, "Different issuer map")
    aliases = defaultdict(set)
    named = {}
    seen = set()
    for key, ledger in PROOFS.values():
        packet = open_register(base / DOCS / "readings", key)
        require(pin(packet["ledger"]) == ledger and not packet["secondary"], "Changed subject readings")
        for path, item in packet["records"].items():
            if item["status"] == "notice":
                continue
            code = item["code"]
            require(code in known and path not in seen, "Unknown or repeated fiscal report")
            seen.add(path)
            pair = [item[k]["identity"] for k in ("pdfium", "pypdf")]
            require(company(*pair) == (item["status"], item["name"]), "Inconsistent original name or code")
            for r in pair:
                if r and r["legal"]:
                    aliases[r["legal"]].add((code, known[code]))
            if item["status"] == "name_only":
                require(people[path]["organization"] == known[code] and people[path]["name"] == item["name"]
                        and people[path]["code"] == code and people[path]["period"] == item["period"],
                        "Changed selected legal identity")
                named[path] = {k: item[k] for k in ("name", "complete", "status")}
    require(len(seen) == 2207 and named.keys() == people.keys(), "Incomplete original alias inventory")
    for p, item in covers.items():
        code = item["code"]
        require(known[code] == selected[p]["organization"], "Different earlier issuer")
        for key in ("pdfium", "pypdf"):
            if item[key] and item[key]["legal"]:
                aliases[item[key]["legal"]].add((code, known[code]))
    return named, aliases


def decisions(people, mapped, covers, named, aliases):
    result = {}
    for path, item in sorted(people.items()):
        active = item["title"] == "unmarked"
        require((path in mapped) == active, "Unexpected earlier lookup for a marked subject")
        context = dict(item, org=item["organization"], status="name_only", supports=[])
        choices = mapped[path] if active else dict(chosen=[], warnings=[])
        review = check(context, named[path], choices, covers, aliases)
        require(not review["supports"] or active, "Marked subject used as new evidence")
        result[path] = dict(review, title=item["title"], code=item["code"], fiscal=item["period"],
                            day=item["day"], alias_count=len(aliases[item["name"]]))
    return result


def investigate(base):
    people, mapped, selected = fixed(base)
    covers = read_covers(base, selected)
    named, aliases = bind(base, selected, covers, people)
    result = decisions(people, mapped, covers, named, aliases)
    details = {p: {key: r[key] for key in ("status", "form", "sha", "valid", "proof", "complete", "printed")}
               for p, r in covers.items()}
    return dict(records=result, choices=mapped, covers=details,
                names=pin({k: sorted(v) for k, v in aliases.items()}), receipts=RECEIPTS,
                inputs=[SUBJECTS, ELIGIBLE, PAGES, SELECTION, CANDIDATES], **LOCKS)


def summarize(packet):
    paths = list(packet["records"].values())
    covers = list(packet["covers"].values())
    chosen = {p for row in paths for p in row["supports"]}
    return dict(total=len(paths), used=len(chosen), subjects=sum(bool(r["supports"]) for r in paths),
                issuers=len({r["code"] for r in paths if r["supports"]}), sources=Counter(r["source"] for r in paths),
                aliases=Counter(str(r["alias_count"]) for r in paths),
                obstacles={k: sum(bool(r[k]) for r in paths) for k in ("missing", "warnings", "conflicts")},
                versions=sum(bool(c["warnings"]) for c in packet["choices"].values()),
                files=len(covers), statuses=Counter(r["status"] for r in covers),
                printed=sum(r["printed"] and r["complete"] for r in covers),
                eligible=Counter(r["form"] for r in covers if r["valid"]))


def report(base, *, save=False):
    packet = investigate(base)
    require(pin(packet) == IDENTITY, "Different earlier issuer decisions")
    if save:
        persist(base / COVERS / "links", packet)
    return dict(proof=pin(packet), **summarize(packet), **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
