"""Verify fiscal identity and retained section boundaries in the 97 additional periodic originals."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json

from scripts.report_sec_navigation import assess
from scripts.report_sec_periodic_fiscal import compare, inspect as facts, pairs_table
from scripts.report_sec_periodic_receipt_inventory import (
    ALL, BASE, FOLDERS, GUARDS, INVENTORY, PROOF as HELD, ROOT, SOURCE, DataStore, entries, pin, previous,
    receipt, require, submissions, write_json,
)
from scripts.report_sec_periodic_sections import measure, projection


PROOF = "14e333bd5e67cea04c9c0cfc0b8da2aa13fdc6431efe799336a9f8bf4340731e"


def inventories():
    original = previous(ROOT / "issuer-inventory", INVENTORY)
    held = previous(ROOT / "held-inventory", HELD)
    history = submissions(SOURCE, set(original["issuers"]))
    require(pin(history) == ALL and held["checked"] == 461 and not held["other_references"],
            "Different local or issuer inventory")
    rows = entries(original, history)
    extra = []
    for item, evidence in zip(original["records"], held["records"], strict=True):
        require(pin(item) == evidence["history"] and all(item[k] == evidence[k] for k in
                ("cik", "form", "first", "linked")), "Different supplemental source or clock")
        if not evidence["linked"]:
            extra.append((item, evidence))
    require(len(rows) == 1370 and len(extra) == 504, "Different document coverage")
    return rows, extra


def original(row, reference, stores):
    path = BASE / reference["source"]
    require(path in FOLDERS and reference["local_by_cutoff"] is False, "Reference outside prior receipt folders")
    if path not in stores:
        stores[path] = DataStore(path)
    body, raw = receipt(path, stores[path], row)
    observed = datetime.fromisoformat(raw["observed_at"])
    require(pin(raw) == reference["receipt"] and observed.year > 2024 and
            observed > datetime.fromisoformat(row["accepted"]), "Different receipt or historical timing")
    native = projection(body, raw)
    section = measure(row, native)
    links = assess(body, native["text"], section)
    fiscal = facts(body, row)
    summary = dict(input=pin(row), receipt=pin(raw), terms=pin([section, links, fiscal]),
                   identity=section["identity"], status=fiscal["status"])
    return summary, section, links, fiscal


def review(a, b, x, y):
    fact_a, section_a, nav_a, fiscal_a = x
    fact_b, section_b, nav_b, fiscal_b = y
    require(fact_a["input"] == pin(a) and fact_b["input"] == pin(b) and a["url"] != b["url"],
            "Different supplemental document order")
    event = dict(current=a, candidates=[b])
    aa, bb = a["url"], b["url"]
    measured, = pairs_table([event], {aa: fiscal_a, bb: fiscal_b}, {aa: section_a, bb: section_b},
                            {aa: nav_a, bb: nav_b})
    expected = compare(a, b, fiscal_a, fiscal_b)
    require(all(measured[k] == v for k, v in expected.items()) and measured["source"] == pin(event),
            "Different fiscal alignment")
    flag = measured["flags"]
    common = bool(flag["sole_registrant"] and measured["status"] == "matched")
    return dict(details=measured, same=common, mdna=bool(common and flag["mdna_linked"]),
                risk=bool(common and flag["risk_linked"]), both=bool(common and flag["both_linked"]))


def inspect(*, progress=False):
    rows, extra = inventories()
    stores, results, seen = {}, [], set()
    for item, evidence in extra:
        if not evidence["current"] and not evidence["earlier"]:
            require(evidence["status"] in ("neither", "no_comparator"), "Unaccounted retained input")
            continue
        chosen = [item["report"], *item["older"]]
        event = dict(source=pin(evidence), cik=item["cik"], first=item["first"], form=item["form"],
                     held=evidence["status"], missing=evidence["need"])
        readings = {}
        for key, name in zip(chosen, ("current", "earlier"), strict=True):
            require((key in evidence["need"]) == (evidence[name] is None) and key not in seen,
                    "Missing or repeated additional filing")
            if evidence[name]:
                readings[key] = original(rows[key], evidence[name], stores)
                event[name] = readings[key][0]
                seen.add(key)
                if progress and not len(seen) % 20:
                    print("verified", len(seen), flush=True)
        if len(readings) == 2:
            require(evidence["status"] == "complete", "Unexpected complete pair")
            a, b = chosen
            event["pair"] = review(rows[a], rows[b], readings[a], readings[b])
        else:
            require(evidence["status"] in ("only_current", "only_earlier") and len(event["missing"]) == 1,
                    "Unverified partial filing")
        results.append(event)
    require(len(seen) == 97 and len(results) == 59 and sum("pair" in v for v in results) == 38 and
            sum(len(v["missing"]) for v in results) == 21, "Different supplemental sample")
    return dict(host="quantitative", inputs=[INVENTORY, HELD, ALL], records=results,
                outcomes_examined=False, **GUARDS)


def profile(rows):
    measured = [v for r in rows for v in (r.get("current"), r.get("earlier")) if v]
    pairs = [v for v in rows if "pair" in v]
    return dict(sets=len(rows), held=Counter(v["held"] for v in rows), documents=len(measured),
                identity=Counter(v["identity"] for v in measured), fact=Counter(v["status"] for v in measured),
                paired=len(pairs), issuers=len({v["cik"] for v in pairs}), months=len({v["first"] for v in pairs}),
                alignment=Counter(v["pair"]["details"]["status"] for v in pairs),
                support={k: sum(v["pair"][k] for v in pairs) for k in ("same", "mdna", "risk", "both")},
                both_long=sum(v["pair"]["details"]["flags"]["both_long"] for v in pairs),
                partial=sum("pair" not in v for v in rows))


def counts(rows):
    return dict(all=profile(rows), annual=profile([r for r in rows if r["form"] == "10-K"]),
                quarterly=profile([r for r in rows if r["form"] == "10-Q"]),
                complete=profile([r for r in rows if "pair" in r]), partial=profile([r for r in rows if "pair" not in r]))


def report(*, save=False):
    doc = inspect()
    require(pin(doc) == PROOF, "Different supplemental fiscal or section evidence")
    if save:
        path = ROOT / "reused-pairs" / (PROOF+".json")
        if not path.exists():
            write_json(path, doc)
        require(previous(path.parent, PROOF) == doc, "Different saved supplemental original assessment")
    return dict(proof=PROOF, counts=counts(doc["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
