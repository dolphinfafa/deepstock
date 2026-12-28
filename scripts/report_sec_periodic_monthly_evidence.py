"""Audit the original periodic section evidence at the 2024 month-end clocks. Offline only."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from scripts.report_sec_navigation import DataStore, NAVIGATION, RECEIPTS, SECTIONS, assess, manifest, receipt
from scripts.report_sec_periodic_annual_navigation import PROOF as ANNUALS
from scripts.report_sec_periodic_fiscal import pairs_table
from scripts.report_sec_periodic_monthly_calendar import (
    FISCAL, GUARDS, OUTPUT, PROOF as MONTHS, ROOT, SELECTION, documents, frozen, pin, previous, require, write_json,
)
from scripts.report_sec_periodic_sections import measure, pair_flags, projection


PROOF = "533c7459c4ae74923060db909c4df18e9f21265333df50094f4c2d2228257010"


def reopen(sample, sections, links, records, *, rebuild=False, progress=False):
    forms = documents(sample)
    facts = dict(zip(forms, records, strict=True))
    require(len(forms) == 364 and forms.keys() == sections.keys() == links.keys(), "Different original files")
    store, refs = DataStore(OUTPUT), {}
    for i, (url, doc) in enumerate(forms.items(), 1):
        body, ref = receipt(OUTPUT, store, doc)
        require(facts[url]["source"] == pin(ref), "Different SEC receipt")
        refs[url] = ref
        if rebuild:
            native = projection(body, ref)
            measured = measure(doc, native)
            require(measured == sections[url] and assess(body, native["text"], measured) == links[url],
                    "Changed primary text or boundary")
        if progress and i % 40 == 0:
            print("verified", i, flush=True)
    verified = manifest(refs)
    require(verified == json.loads((OUTPUT / "verified.json").read_bytes())
            and verified["receipts_sha256"] == RECEIPTS, "Different original versions")
    return pairs_table(sample, facts, sections, links)


def structure(a, b, nav, old):
    raw = pair_flags(a, b)
    for key in ("mdna", "risk"):
        raw[key+"_linked"] = bool(raw[key+"_long"] and all(v[key]["status"] == "both" for v in nav))
    raw["both_linked"] = raw["mdna_linked"] and raw["risk_linked"]
    require(len(nav) == 2 and raw == old, "Different section thresholds or linked boundaries")
    return {k: bool(v) for k, v in raw.items()}


def combine(event, month, fiscal, cited, sections, nav):
    require(month["index"] == event["index"] and pin(event) == fiscal["source"]
            and month["fiscal"] == fiscal["status"] and (cited is not None) == month["both"]
            and (not cited or cited["index"] == month["index"] and cited["combined"] == month["combined"]),
            "Different filing or reference")
    base = dict(index=month["index"], source=pin([event, month, fiscal, cited]), cik=month["cik"],
                month=month["month"], status=month["status"], fiscal=month["fiscal"], reports=month["reports"])
    if month["reports"] != 2:
        require(not cited and "flags" not in fiscal, "Unexpected documentary comparison")
        return base
    current = event["current"]
    prior, = event["candidates"]
    urls = [current["url"], prior["url"]]
    flags = structure(*(sections[k] for k in urls), [nav[k] for k in urls], fiscal["flags"])
    time = month["available"]
    require(flags["sole_registrant"] != month["multiple"] and time["first"] == time["anchored"]
            and time["by_end"] == (time["first"] == month["month"]) and time["first"] <= 12
            and month["historical"]["first"] is None, "Different original eligibility or calendar")
    return dict(base, current=month["current"], first=time["first"], same=time["by_end"], flags=flags,
                single_match=flags["sole_registrant"] and fiscal["status"] == "matched", original=month["original"],
                cited=bool(cited), combined=month["combined"], printed=bool(cited and cited["printed"]),
                mapped=bool(cited and cited["mapped"]))


def inspect(*, rebuild=False, progress=False):
    sample = frozen()
    calendar = previous(ROOT / "monthly-calendar", MONTHS)
    annual = previous(ROOT / "navigation", ANNUALS)
    facts = previous(OUTPUT / "fiscal-periods", FISCAL)
    sections = previous(OUTPUT / "section-index", SECTIONS)
    nav = previous(OUTPUT / "navigation", NAVIGATION)
    require(pin(sample) == SELECTION and len(sample) == 200 and len(annual["pairs"]) == 56, "Changed sample")
    old = reopen(sample, sections, nav, facts["records"], rebuild=rebuild, progress=progress)
    require(old == facts["pairs"], "Different fiscal comparison")
    links = {v["index"]: v for v in annual["pairs"]}
    rows = [combine(a, b, c, links.pop(a["index"], None), sections, nav)
            for a, b, c in zip(sample, calendar["records"], old, strict=True)]
    paired = [v for v in rows if v["reports"] == 2]
    require(not links and len(paired) == 181 and sum(v["single_match"] for v in paired) == 165 and
            sum(v["single_match"] and v["same"] for v in paired) == 118, "Different monthly eligibility flags")
    return dict(host="quantitative", inputs=[MONTHS, FISCAL, SECTIONS, NAVIGATION, RECEIPTS, ANNUALS],
                records=rows, outcomes_examined=False, timing_adjustments=0, **GUARDS)


def profile(rows):
    by_issuer = Counter(r["cik"] for r in rows)
    by_key = Counter((r["cik"], r["first"]) for r in rows)
    flags = ("mdna_bounded", "mdna_long", "mdna_linked", "risk_bounded", "risk_long", "risk_linked",
             "both_long", "both_linked", "risk_unchanged_either")
    return dict(pairs=len(rows), issuers=len(by_issuer), months=len(by_key), repeated=sum(v > 1 for v in by_issuer.values()),
                collisions=sum(v > 1 for v in by_key.values()), first=Counter(r["first"] for r in rows),
                support={k: sum(r["flags"][k] for r in rows) for k in flags},
                references={k: sum(r[k] for r in rows) for k in ("cited", "printed", "mapped", "combined")},
                combined_long=sum(r["combined"] and r["flags"]["risk_long"] for r in rows),
                combined_linked=sum(r["combined"] and r["flags"]["risk_linked"] for r in rows),
                combined_mdna=sum(r["combined"] and r["flags"]["mdna_linked"] for r in rows))


def counts(rows):
    paired = [r for r in rows if r["reports"] == 2]
    same = [r for r in paired if r["same"]]
    matched = [r for r in paired if r["single_match"]]
    groups = dict(original=paired, early=same, matched=matched)
    for label, flag in (("current", True), ("later", False)):
        group = [r for r in matched if r["same"] == flag]
        groups[label] = group
        for kind in ("quarterly", "annual"):
            groups[label+"_"+kind] = [r for r in group if r["status"] == kind]
        for k in ("mdna_linked", "risk_linked", "both_linked"):
            groups[label+"_"+k] = [r for r in group if r["flags"][k]]
    return {k: profile(v) for k, v in groups.items()}


def report(*, save=False, rebuild=False):
    doc = inspect(rebuild=rebuild)
    require(pin(doc) == PROOF, "Changed monthly text availability")
    if save:
        path = ROOT / "monthly-sections" / (PROOF+".json")
        if not path.exists():
            write_json(path, doc)
        require(previous(path.parent, PROOF) == doc, "Changed monthly text verification")
    return dict(proof=PROOF, counts=counts(doc["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--rebuild", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
