"""Compare risk and MD&A boundaries on matched original quarters, segregating amendments."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json

from scripts.capture_sec_periodic_pairs import ARCHIVE_CHECKS, SOURCE, digest, history
from scripts.report_sec_periodic_issuer_inventory import PROOF as ISSUERS, ROOT as HISTORY
from scripts.report_sec_periodic_quarterly_boundaries import (
    COVERAGE, DESTINATION, FORM, GUARDS, PARTIAL, PROOF as BOUNDARIES, PROOFS, REVISED, ROOT,
    DataStore, all_receipts, assess, facts, find, inventories, manifest, measure, pin,
    previous, projection, receipt, require, validate, write_json,
)
from scripts.report_sec_periodic_reused_pairs import review


PROOF = "f4f16520f29be5af11432ddcd66887a3477799eb1ab296ff4181845e9ab396ab"
SOURCES = [ISSUERS, PROOFS[4], COVERAGE, BOUNDARIES]


def amendment_index(issuers, inputs):
    calibration = SOURCE / "calibration.json"
    require(digest(calibration) == ARCHIVE_CHECKS[calibration.name], "Acceptance calibration changed")
    mode = json.loads(calibration.read_bytes())["mode"]
    pairs = {(r["cik"], r["period"]): k for k, r in inputs.items() if r["form"] == FORM}
    require(len(pairs) == sum(r["form"] == FORM for r in inputs.values()), "Ambiguous original quarter")
    items, seen = [], set()
    for cik in sorted(issuers):
        rows = json.loads((SOURCE / "submissions" / f"{cik}.json").read_bytes())
        require(int(rows["cik"]) == cik, "Different amended issuer")
        for row in rows["rows"]:
            if row["form"] != "10-Q/A" or not "2022-01-01" <= row["filing_date"] <= "2024-12-31":
                continue
            acc = row["accession"]
            stamp = history.bulk_acceptance_to_utc(row["acceptance_bulk"], mode)
            require(int(row["cik"]) == cik and history.ACCESSION.fullmatch(acc)
                    and (cik, acc) not in seen, "Duplicate amendment")
            seen.add((cik, acc))
            key = pairs.get((cik, row["report_date"]))
            if key is not None:
                require(stamp > datetime.fromisoformat(inputs[key]["accepted"])
                        and inputs[key]["accession"] != acc, "Amendment date precedes primary")
            items.append(dict(cik=cik, original=key, source=pin(row), accepted=stamp.isoformat()))
    require(len(items) == 11 and sum(bool(r["original"]) for r in items) == 10, "New amendment evidence")
    return items


def clocks(keys, amendments, accepted):
    cutoff = datetime.fromisoformat(accepted)
    result = []
    for r in amendments:
        if r["original"] in keys:
            position = keys.index(r["original"])
            result.append(dict(source=pin(r), position=position,
                               before_current=datetime.fromisoformat(r["accepted"]) < cutoff))
    return result


def reading(store, folder, row, record):
    raw, ref = receipt(folder, store, row)
    native = projection(raw, ref)
    sections = measure(row, native)
    navigation = assess(raw, native["text"], sections)
    fiscal = facts(raw, row, include_dei_2021=True)
    require(record["input"] == pin(row) and record["receipt"] == pin(ref) and row["form"] == FORM
            and record["original_section"] == pin(sections) and record["original_navigation"] == pin(navigation)
            and record["fragment"] == pin(sections["risk"]) and record["original"] == navigation["risk"]
            and record["accepted"] == row["accepted"] and record["period"] == row["period"]
            and record["cik"] == row["cik"], "Changed quarterly text, clock or identity")
    return dict(input=pin(row)), sections, navigation, fiscal


def revised(report, pair, kind):
    flags = report["details"]["flags"]
    a, b = [r[kind]["status"] == "both" for r in pair]
    linked = bool(flags["risk_long"] and a and b)
    both = linked and flags["mdna_linked"]
    return dict(links=[a, b], qualified=linked, risk=bool(linked and report["same"]),
                both=bool(both and report["same"]))


def comparison(a, b, values, pair, expected):
    evidence = review(a, b, *values)
    require(expected is None or expected == evidence, "Different original fiscal or section reading")
    old = revised(evidence, pair, "original")
    new = revised(evidence, pair, "revised")
    require(old["risk"] == evidence["risk"] and old["both"] == evidence["both"]
            and old["qualified"] == evidence["details"]["flags"]["risk_linked"]
            and all(not x or y for x, y in zip(old["links"], new["links"], strict=True)),
            "Changed original flags or lost a boundary")
    return dict(before=evidence, old=old, new=new, sections=[pin(r) for r in pair],
                lengths=[r["status"] for r in pair])


def inventory():
    data = previous(HISTORY / "issuer-inventory", ISSUERS)
    entries, _ = inventories()
    amendments = amendment_index(data["issuers"], entries)
    return data, entries, amendments


def examine(records, *, progress=False):
    prior, fresh = records
    require(pin(validate(prior, fresh)) == BOUNDARIES, "Changed navigation records")
    data, entries, amendments = inventory()
    raw, rechecked = previous(ROOT / "verified", PROOFS[4]), previous(ROOT / "coverage", COVERAGE)
    expected = {}
    for event, audit in zip(raw["records"], rechecked["records"], strict=True):
        require(audit["source"] == pin(event) and audit["first"] == event["first"], "Different supplement clocks")
        if event["form"] == FORM:
            expected[tuple(event["keys"])] = audit["after"]
    original, different = find(entries)
    refs = all_receipts(entries)
    require(len(expected) == 44 and not different and len(refs) == 482, "Unverified existing sample")
    indexed = {x["input"]: x for x in prior+fresh}
    recent = {x["input"] for x in fresh}
    seen, stores, rows = set(), {}, []
    for event in data["records"]:
        if event["form"] != FORM:
            continue
        keys = [event["report"], *event["older"]]
        sample = [k for k in keys if k in indexed]
        require(len(sample) in (0, len(keys)) and 1 <= len(keys) <= 2 and not seen.intersection(keys),
                "Partial or repeated quarterly comparison")
        seen.update(keys)
        added = tuple(keys) in expected
        evidence = []
        for key in sample:
            row = entries[key]
            require(added == (key in recent) and (added or refs.get(key) == indexed[key]["receipt"])
                    and event["cik"] == row["cik"], "Misplaced or changed receipt")
            folder = ROOT if added else original[key][0] if key in original else PARTIAL
            if folder not in stores:
                stores[folder] = DataStore(folder)
            evidence.append(reading(stores[folder], folder, row, indexed[key]))
        result = None
        if len(evidence) == 2:
            a, b = (entries[k] for k in keys)
            result = comparison(a, b, evidence, [indexed[k] for k in keys], expected.get(tuple(keys)))
            if event["linked"]:
                require(event["linked_text"] == result["before"]["details"]["flags"]["both_linked"],
                        "Changed original linked sample")
        group = "additional" if added else "linked" if event["linked"] else "earlier" if sample else "missing"
        require(not added or not event["linked_issuer"], "Additional issuer in prior linked sample")
        rows.append(dict(cik=event["cik"], source=pin(event), group=group, first=event["first"], keys=keys,
                         observed=sample, comparison=result, amendments=clocks(keys, amendments, entries[keys[0]]["accepted"])))
        if progress and (len(rows) <= 2 or len(rows) % 75 == 0):
            print("Inventory", len(rows), flush=True)
    require(len(rows) == 514 and indexed.keys() <= seen and len(seen) == 1025
            and sum(bool(r["comparison"]) for r in rows) == 179, "Unexpected periodic coverage")
    return dict(host="quantitative", inputs=SOURCES, amendments=amendments, records=rows,
                outcomes_examined=False, **GUARDS)


def counts(data):
    def report_group(group):
        pairs = [v["comparison"] for v in group if v["comparison"]]
        notes = [n for v in group for n in v["amendments"]]
        return dict(filings=len(group), issuers=len({r["cik"] for r in group}), pairs=len(pairs),
                    missing=sum(not v["observed"] for v in group), no_comparator=sum(len(v["keys"]) == 1 for v in group),
                    amendments=len(notes), earlier_changes=sum(n["before_current"] for n in notes),
                    fiscal=Counter(r["before"]["details"]["status"] for r in pairs),
                    same=sum(r["before"]["same"] for r in pairs), mdna=sum(r["before"]["mdna"] for r in pairs),
                    long=sum(r["before"]["details"]["flags"]["risk_long"] for r in pairs),
                    both_long=sum(r["before"]["details"]["flags"]["both_long"] for r in pairs),
                    risk_before=sum(r["old"]["risk"] for r in pairs), risk=sum(r["new"]["risk"] for r in pairs),
                    both_before=sum(r["old"]["both"] for r in pairs), both=sum(r["new"]["both"] for r in pairs),
                    risk_issuers=len({v["cik"] for v in group if v["comparison"] and v["comparison"]["new"]["risk"]}),
                    both_issuers=len({v["cik"] for v in group if v["comparison"] and v["comparison"]["new"]["both"]}))
    rows = data["records"]
    return {g: report_group([r for r in rows if g == "all" or g == r["group"]])
            for g in ("all", "linked", "earlier", "additional", "missing")}


def report(*, save=False):
    require(previous(DESTINATION, BOUNDARIES) == manifest(), "Quarterly inventory hash changed")
    data = examine([previous(DESTINATION, digest) for digest in REVISED])
    require(pin(data) == PROOF, "Changed reporting comparisons")
    if save:
        path = ROOT / "quarterly-pairs" / (PROOF+".json")
        if not path.exists():
            write_json(path, data)
        require(previous(path.parent, PROOF) == data, "Altered reporting comparisons")
    return dict(proof=PROOF, counts=counts(data), outcomes_examined=False, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
