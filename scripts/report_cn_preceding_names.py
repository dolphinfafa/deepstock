"""Check strictly earlier printed identities for the original-period control. Never infer an identity twice."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import validate_manifest
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_preceding_covers import HELD, INVENTORY, NAMES
from scripts.cn_advanced_directory import IDENTITIES, discover, population
from scripts.cn_advanced_identity import fixed as prior
from scripts.cn_preceding_fields import READINGS, sources
from scripts.cn_preceding_identity import DIRECTORY, SOURCES, request_directory
from scripts.cn_prior_fields import company
from scripts.report_cn_advanced_evidence import LOCKS, pin, require
from scripts.report_cn_advanced_names import IDENTITY, bind, decisions, read_covers, summarize

DECISIONS = "1a931ab0cf7fd2e5e36ab241d6de4e78193ed8e87e6315a92e646a4b29c9c729"
RECEIPTS = {
    "server": ["d6b8d44f182b42b2cf29bd6825743a18ba978e7a345c866ecdedefaacc272fef", HELD["server"]],
    "previous": ["039a437d7b3457d719848f5906c60f11b49408f1fc2efdb77143e80b735ad4f7", HELD["previous"]],
    "additional": ["a628f736ba1fa0eb59733a2c51e8b35c52ba510516f1dfd7100b7ec02843fc8f", "6e359f32b6db9b78f482726b8fcef95c8ac416562f30520037667cfcba8f55ab"],
}


def overlap(earlier, existing, selected):
    shared = {}
    for p in existing.keys() & selected.keys():
        require(earlier[p] == selected[p], "Different identity on a shared document")
        shared[p] = existing[p]
    rows = {p: [selected[p][k] for k in ("period", "code", "kb")] for p in shared}
    validate_manifest(rows, INVENTORY["shared"], earliest="20091231")
    return shared


def extend(aliases, known, people, records, selected, covers):
    """A prior alias can veto a decision but cannot serve as supporting evidence."""
    names = defaultdict(set, {k: set(v) for k, v in aliases.items()})
    named = {}
    for path, item in records.items():
        code = item["code"]
        pair = [item[k]["identity"] for k in ("pdfium", "pypdf")]
        require(company(*pair) == (item["status"], item["name"]), "Changed earlier report identity")
        for row in pair:
            if row and row["legal"]:
                names[row["legal"]].add((code, known[code]))
        if item["status"] == "name_only":
            require(people[path]["organization"] == known[code] and
                    all(people[path][k] == item[k] for k in ("code", "period", "name")),
                    "Changed original name-only subject")
            named[path] = {k: item[k] for k in ("name", "complete", "status")}
    require(named.keys() == people.keys(), "Unmatched name-only subject")
    for p, item in covers.items():
        code = item["code"]
        require(known[code] == selected[p]["organization"] and selected[p]["code"] == code,
                "Different issuer on an earlier cover")
        for key in ("pdfium", "pypdf"):
            if item[key] and item[key]["legal"]:
                names[item[key]["legal"]].add((code, known[code]))
    return named, names


def investigate(base):
    people, mapped, selected, _, _ = request_directory(base)
    original, _, earlier = prior(base)
    existing = read_covers(base, earlier)
    shared = overlap(earlier, existing, selected)
    covers = read_covers(base, selected, folder=NAMES, receipts=RECEIPTS, inventory=INVENTORY, shared=shared)
    _, aliases = bind(base, earlier, existing, original)
    _, roll = population(base)
    known, _ = discover(base, roll)
    require(pin(known) == IDENTITIES, "Changed issuer map")
    _, records, _ = sources(base)
    named, names = extend(aliases, known, people, records, selected, covers)
    result = decisions(people, mapped, covers, named, names)
    details = {p: {key: r[key] for key in ("status", "form", "sha", "valid", "proof", "complete", "printed")}
               for p, r in covers.items()}
    return dict(records=result, choices=mapped, covers=details,
                names=pin({k: sorted(v) for k, v in names.items()}), receipts=RECEIPTS,
                inputs=[IDENTITY, READINGS, SOURCES, DIRECTORY], **LOCKS)


def report(base, *, save=False):
    packet = investigate(base)
    key = pin(packet)
    require(key == DECISIONS, "Different earlier identity decisions")
    if save:
        require(persist(base / NAMES / "links", packet) == key, "Different proof of printed identity")
    return dict(proof=key, **summarize(packet), **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
