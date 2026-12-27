"""Compare previously blinded excerpt readings with dated historical component tokens on the server."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_primary_excerpt_audit import COMPARED, LEFT, cases, inventory, residual
from scripts.cn_primary_excerpt_files import REQUESTS, resolve, size, stores
from scripts.report_cn_component_alternatives import amount, comparative, extract, location
from scripts.cn_primary_excerpt_rows import (
    BOUND, CONFIRMED, DEFAULT, INVENTORY, LEDGER, MANIFEST, READINGS, ROOT, SAFETY, SELECTION, SERVER,
    agreement, load, persist, pin, require,
)
from scripts.report_cn_primary_evidence import AUDIT, DESTINATION

EVIDENCE = "847de825806dfcf88db5b6e20e62eca0116b668a38d1a3ac26cca9900dc37432"


def sibling(base, entry):
    """The comparative year-to-date columns must agree across both documents before comparison."""
    file, version = resolve("finalpage/2011-10-29/60133792.PDF", stores(base))
    require(version == "c5a01ace275611b5ba6a7397d2d9ab4101240e98d0bdc10dd46a3b9bdb879018",
            "Different associated full report")
    pages = extract(file)
    tokens = [amount(x) for x in location(pages, 1, 40)[0]]
    fields = [x for x in entry["views"]["pdfium"]["second"]["tokens"] if x]
    require(len(tokens) == 6 and tokens == fields and fields[4] != fields[5] and fields[5] == entry["fields"]["value"],
            "Changed adjustment or competing column")
    return dict(full=version, row=pin(tokens), separate=True, checks=comparative(pages, tokens[5]))


def merged(base, plan):
    root = base / ROOT
    files = load(root / "files", CONFIRMED)
    ledger = files["ledger"]
    require(files["host"] == "quantitative" and files["source"] == INVENTORY and files["items"] == REQUESTS
            and files["server"] == SERVER and pin(ledger) == LEDGER and size(ledger) == 1317149
            and plan["selected"] == MANIFEST and set(plan["held"]) == {SERVER}
            and ledger.keys() == MANIFEST.keys() - {SERVER}, "Unverified companion reports")
    combined = {}
    for host, digest in READINGS.items():
        proof = load(root / "readings", digest)
        held = plan["held"] if host == "server" else {p: v[0] for p, v in ledger.items()}
        require(proof["host"] == host and proof["inventory"] == INVENTORY and proof["selection"] == SELECTION
                and held.keys() == proof["records"].keys(), "Changed source host or selection")
        for p, entry in proof["records"].items():
            meta = MANIFEST[p]
            code, period, day = meta["key"].split("/")
            report = agreement(entry["views"])
            target = COMPARED.get((code, period), period)
            require(entry["fields"] == report and entry["source"] == held[p] and report["period"] == target
                    and code == meta["code"] and day == meta["day"] == p[10:20].replace("-", "")
                    and target < day and meta["key"] not in combined, "Different public disclosure")
            _, page, _, layout, column, kind, name = BOUND[Path(p).stem]
            require((page, layout, column, kind, name, 1) ==
                    tuple(report[k] for k in ("page", "layout", "column", "kind", "issuer", "unit")),
                    "Wrong amount column")
            reading = dict(path=p, evidence=pin(entry), fields=report)
            if kind == "adjusted_comparative":
                reading["columns"] = sibling(base, entry)
            combined[meta["key"]] = reading
    require(len(combined) == 5, "Dropped companion report")
    return combined


def compare(item, reading):
    """Do not count a prior column even when it matches a current supplier token."""
    if not reading:
        return dict(status="no_excerpt", additional=False)
    r = reading["fields"]
    matched = r["value"] == item["token"]
    require(r["kind"] in {"current", "adjusted_comparative", "comparative"}, "Unexpected excerpt role")
    current = r["kind"] == "current"
    require(item["period"] <= r["period"] < item["stamp"]
            and current == (item["period"] == r["period"]) == bool(item["paths"]),
            "Wrong temporal role or missing corresponding original")
    status = r["kind"] + ("_agreement" if matched else "_different")
    out = dict(status=status, additional=current and matched, evidence=reading["evidence"])
    if r["kind"] == "adjusted_comparative":
        require(reading["columns"]["separate"], "Undifferentiated prior amount")
        out["columns"] = reading["columns"]
    return out


def detail(base):
    plan = load(base / ROOT / "inventory", INVENTORY)
    require(plan == inventory(base) and plan["source"] == LEFT, "Different primary questions")
    supplied = merged(base, plan)
    focus, terms = cases(base)
    require(plan["cases"] == focus and pin(terms) == plan["key_digest"]
            and supplied.keys() <= terms.keys(), "Changed original fields")
    decisions = {k: compare(r, supplied.get(k)) for k, r in sorted(terms.items())}
    rows = []
    original = residual(base)
    by_month = {(r["code"], r["cutoff"]): r for r in focus}
    require(len(by_month) == len(focus) and len({(r["code"], r["cutoff"]) for r in original}) == len(original),
            "Repeated monthly comparison")
    for r in original:
        key = r["code"], r["cutoff"]
        use = by_month.pop(key, None)
        if use:
            require(pin(r) == use["source"] and terms[use["key"]]["stamp"] < r["cutoff"],
                    "Later evidence or different observation")
            change = decisions[use["key"]]
            rows.append(dict(use, **change))
        else:
            rows.append(dict(code=r["code"], cutoff=r["cutoff"], source=pin(r), normal=r["normal"],
                             additional=False, status=r["facts"]["finding"]))
    require(not by_month and len(rows) == 73, "Missing original observations")
    baseline = load(base / DESTINATION / "reconciliation", AUDIT)
    totals = {}
    for tag in ("all", "normal"):
        group = [v for v in rows if tag == "all" or v["normal"]]
        first = baseline["totals"][tag]
        more = sum(r["additional"] for r in group)
        left = [r for r in group if not r["additional"]]
        require(len(group) == first["uncovered"] and first["outside"] == first["additional_numerical"] + more + len(left),
                "Different baseline coverage")
        totals[tag] = dict(total=first["outside"], before=first["additional_numerical"], supporting=more,
                           with_excerpts=first["additional_numerical"] + more, remaining=len(left),
                           by_status=Counter(r["status"] for r in group), issuers=len({r["code"] for r in left}),
                           dates=len({r["cutoff"] for r in left}))
    return dict(previous=LEFT, inventory=INVENTORY, acquisition=CONFIRMED, checks=READINGS, records=rows,
                decisions=decisions, totals=totals, **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = detail(base)
    require(pin(packet) == EVIDENCE, "Different supplemental comparison")
    if save:
        persist(base / ROOT / "comparison", packet)
    return dict(proof=pin(packet), totals=packet["totals"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
