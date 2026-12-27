"""Check every new physical reading against the original cover, versions, units and all earlier positions."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import DEFAULT, DATES, ROOT
from scripts.cn_comparative_fields import READERS, register
from scripts.cn_comparative_gaps import LOCKS, load, pin, require
from scripts.cn_comparative_issuer import FIELDS
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_supplement_sources import ALL
from scripts.report_cn_unshared_income import EXTRA, FIRST, POSITIONS, totals
from scripts.report_cn_unshared_pages import MATRIX, PERIODS, missing


SEPTEMBER = "5e42bb9e25de1b4a5bbc315277ded2c7aa4ec6cb4b04afe9717219f4dcab80bb"
REGISTRY = "income-controls"


def annual(row, current):
    if not row["period"].endswith("1231"):
        return "interim"
    observed = [{tuple(v[2:]) for v in row[k]["quarters"]} for k in READERS]
    union = set.union(*observed)
    if not union:
        return "no_quarters"
    if any(r[-1] != current for r in union):
        return "different_sum"
    if row["competing"] or len(union) != 1:
        return "different_quarters"
    return "equal" if row["quarters"] and all(observed) else "partial_quarters"


def independent(row, pair):
    unsupported = set()
    for engine in READERS:
        for group, hits in (("native", row[engine]["cells"]), ("layout", row["physical"]["readers"][engine])):
            for hit in hits:
                if hit[3] != pair[0] or len(hit) > 4 and hit[4] and hit[4] != pair[1]:
                    unsupported.add(group)
                if len(hit) > 5 and hit[5]:
                    unsupported.add("adjustment")
    return sorted(unsupported)


def exclusions(row, paper, finding, older):
    pair = finding["pair"]
    year = row["period"].endswith("1231")
    quarter = annual(row, pair[0])
    earlier = independent(row, pair)
    printed = finding["issuer"]
    reasons = []
    if row["status"] != "direct" or paper["publisher"] != "direct" or not paper["legal"]:
        reasons.append("issuer")
    if printed and printed != paper["legal"]:
        reasons.append("preparer")
    if paper["label"] != "unmarked":
        reasons.append("version")
    if paper["combined"]["conflicting"] or paper["combined"]["current"] or paper["locations"]:
        reasons.append("prior_column")
    if ((set(paper["warnings"]) | set(paper["native_warnings"])) - {"no_shared_column"}
            or "no_shared_column" not in paper["warnings"]):
        reasons.append("warning")
    if paper["scope_blocked"] or paper["signed_blocked"]:
        reasons.append("prior_position")
    if earlier:
        reasons.append("other_reading")
    if quarter not in ("no_quarters", "equal", "interim"):
        reasons.append("quarters")
    overlap = False
    if older:
        if older["pair"]:
            overlap = True
            if older["pair"] != pair or older["status"] != "clear":
                reasons.append("september_conflict")
        elif older["result"] not in ("different", "split", "label", "header"):
            reasons.append("september_veto")
    return dict(reasons=reasons, quarter=quarter, competing=earlier, preparer=bool(printed),
                september=older["result"] if older else None, overlap=overlap,
                status=reasons[0] if reasons else "clear", page=finding["page"],
                pair=None if reasons else [pair[0], None if year else pair[1]])


def check(native, row, paper, finding, older):
    require(row["source"] == paper["source"] and pin(row) == paper["source_record"]
            and row["period"] == paper["period"] and row["status"] in {paper["publisher"], "name_only"}
            and row["complete"] == paper["complete"] and bool(older) == row["period"].endswith("0930"),
            "Different supplemental filing, period or publisher")
    if not finding:
        return dict(status="no_interval" if row["complete"] else "incomplete", pair=None)
    require(finding["original"] == pin(row) and finding["period"] == row["period"] and row["complete"]
            and finding["source"] == row["source"] and 0 < finding["pages"] <= row["pages"]
            and len(finding["readings"]) == len(finding["evidence"]) == 2
            and all(DIGEST.fullmatch(v) for v in [*finding["evidence"], finding["positions"]]),
            "Reading outside the original position set")
    if finding["status"] != "matched":
        require("pair" not in finding and "issuer" not in finding, "Unverified amount")
        return dict(status="unavailable", pair=None)
    require(finding["readings"] == ["located", "located"] and len(finding["pair"]) == 2
            and finding["columns"] == (4 if row["period"].endswith("0930") else 2)
            and 1 <= finding["title"] <= finding["page"] <= min(row["pages"], finding["title"] + 3)
            and (not finding["issuer"] or DIGEST.fullmatch(finding["issuer"]))
            and all(DIGEST.fullmatch(x) for x in [finding["seal"], *finding["pair"]]),
            "Missing signed or physical evidence")
    entry = exclusions(row, paper, finding, older)
    if native != row:
        return dict(entry, status="legacy", reasons=["legacy", *entry["reasons"]], pair=None)
    return entry


def summary(records):
    rows = list(records.values())
    verified = [r for r in rows if r["pair"]]
    physical = [r for r in rows if "reasons" in r]
    return dict(subjects=len(rows), incomplete=sum(r["status"] == "incomplete" for r in rows),
                addresses=Counter(r["result"] for r in rows), matched=len(physical),
                reasons=Counter(r["status"] for r in rows), warnings=Counter(v for r in physical for v in r["reasons"]),
                quarterly=Counter(r["quarter"] for r in physical), september=Counter(r["september"] for r in physical
                if r["september"]), issued=sum(r["preparer"] for r in physical), clear=len(verified),
                periods=Counter(r["period"][4:] for r in verified),
                direct_name=sum(r["preparer"] for r in verified), overlap=sum(r["overlap"] for r in verified),
                exclusive=sum(not r["overlap"] for r in verified))


def inspect(base, keys):
    require(keys.keys() == POSITIONS.keys() and all(DIGEST.fullmatch(v) for v in keys.values()),
            "Supply exactly four physical receipts")
    titles = load(base / ROOT / "dates", DATES)["titles"]
    fields = load(base / ROOT / "fields", FIELDS)
    supplement = load(base / ROOT / ALL, SEPTEMBER)
    require(fields["titles"] == DATES and supplement["fields"] == FIELDS and all(
            not item["input_changes"] and not item["provider_values_used"] for item in (fields, supplement)),
            "Unrelated original or September source")
    inventory = {}
    for scope, key in sorted(keys.items()):
        selection, geometry, n, pages = POSITIONS[scope]
        packet = load(base / ROOT / EXTRA, key)
        entries, rows, _ = register(base, scope, fields["sources"], titles)
        records = packet["records"]
        first = {p: {k: x for k, x in v.items() if k != "issuer"} for p, v in records.items()}
        require(pin(dict(packet, records=first)) == FIRST[scope] and packet["scope"] == scope
                and packet["positions"] == geometry and packet["selection"] == selection
                and not packet["provider_values_used"] and all(packet[k] == v for k, v in LOCKS.items())
                and len(records) == n and totals(records)["pages"] == pages, "Different position inventory")
        subjects = {path: row for path, row in rows.items() if missing(row)}
        history = Counter(r["period"][4:] for r in subjects.values())
        require(records.keys() <= subjects.keys() and not subjects.keys() & inventory.keys()
                and [history[k] for k in PERIODS] == MATRIX[scope], "Changed missing column population")
        for path, row in sorted(subjects.items()):
            raw = entries[path]
            earlier = supplement["records"].get(path)
            additional = records.get(path)
            verdict = check(raw, row, fields["records"][path], additional, earlier)
            inventory[path] = dict(scope=scope, period=row["period"], original=pin(row), check=pin(additional),
                                   result=additional["status"] if additional else "no_interval", **verdict)
    require(len(inventory) == 2061 and sum(r["result"] == "matched" for r in inventory.values()) == 325,
            "Wrong physical evidence set")
    return dict(fields=FIELDS, september=SEPTEMBER, positions=keys, records=inventory,
                combined_supplements=False, provider_values_used=False, **LOCKS)


def report(base, *, save=False, **keys):
    packet = inspect(base, keys)
    proof = pin(packet)
    if save:
        require(persist(base / ROOT / REGISTRY, packet) == proof and load(base / ROOT / REGISTRY, proof) == packet,
                "Changed income statement restrictions")
    return dict(proof=proof, **summary(packet["records"]), provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    for key in POSITIONS:
        cli.add_argument("--" + key, required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
