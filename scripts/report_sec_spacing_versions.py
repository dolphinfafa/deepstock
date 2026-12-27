"""Read the separate original and amended current 10-Q after freezing the earlier-only comparison."""
from __future__ import annotations

import argparse
from datetime import datetime
import json

from scripts.capture_sec_spacing_supplement import (
    CIK, EPS, LOCKS, NEXT, ORIGINAL, OUTPUT, REQUEST, SPACING, SUPPLEMENT, acquire, earlier, inspect_folder, later,
    locked, pin, preserve, require,
)
from scripts.report_sec_eps_comparisons import statement
from scripts.report_sec_exhibit_history import within_year
from scripts.report_sec_exhibit_only import KINDS, token
from scripts.report_sec_periodic_eps import scan, select
from scripts.report_sec_periodic_sections import check_facts, structural


LATER = "a76c8b648b0db97a51e29a34462c5bdc5191795ca21e4a53ae6b84fca34bc8e9"


def documents():
    frozen = locked(SUPPLEMENT / "earlier", ORIGINAL)
    event, item, source = earlier()
    require(frozen["request"] == source and frozen["event"] == pin(event) and not frozen["current_periodic_inputs"],
            "Unverified earlier review")
    _, ref = acquire(SUPPLEMENT, source, {REQUEST}, fetch=False)
    require(frozen["receipt"] == ref, "Wrong earlier receipt")
    rows = later(event, source)
    require(pin(rows) == LATER, "Unexpected subsequent request")
    allowed = {REQUEST} | {pin(row) for row in rows}
    require(inspect_folder(SUPPLEMENT, allowed) == allowed, "Incomplete receipt set")
    output = []
    for row in rows:
        body, receipt = acquire(SUPPLEMENT, row, allowed, fetch=False)
        require(receipt["url"] == row["url"] and datetime.fromisoformat(receipt["observed_at"])
                > datetime.fromisoformat(row["accepted"]), "Different observation")
        output.append((row, body, receipt))
    return event, item, frozen, output


RECEIPTS = {
    "10-Q": "5da6d98cb28634165f13d9f053c6aad52af5d726f22c42a14b1d063b6affee6f",
    "10-Q/A": "7207e3d024a900d26e04a825c9a108b08833b494778f427eaab435529b2dc184",
}


def comparison(expect, values):
    require(set(expect) == set(values) == set(KINDS), "Missing EPS kind")
    return {k: "unknown" if None in (values[k], expect[k]) else "same" if values[k] == expect[k] else "different"
            for k in KINDS}


def inspect(row, body, ref):
    from lxml import etree

    require(row["cik"] == CIK and row["form"] in RECEIPTS and pin(ref) == RECEIPTS[row["form"]]
            and row["period"] == NEXT, "Different subsequent statement")
    metadata = structural(body)["facts"]
    identity = check_facts(metadata, row)
    facts = scan(body, row)
    doc = etree.HTML(body.encode("utf-8"), parser=etree.HTMLParser(no_network=True, encoding="utf-8"))
    result = {}
    for role, end in (("current", NEXT), ("copy", EPS)):
        # Duration follows the quarter. The actual filing type remains part of the identity check.
        terms = {k: {role: select(facts, k, "10-Q", end)} for k in KINDS}
        start = within_year("10-Q", terms, role, end)
        layout = statement(doc, row, facts, terms, role) if start else dict(common=[], positions={})
        result[role] = dict(end=end, start=start, layout=layout, terms=pin(terms),
                            states={k: terms[k][role]["state"] for k in KINDS},
                            values={k: token(terms[k][role]["signed"]) if terms[k][role]["state"] == "unique" else None
                                    for k in KINDS})
    common = sorted(set(result["current"]["layout"]["common"]) & set(result["copy"]["layout"]["common"]))
    return dict(issuer=identity, form=row["form"], receipt=ref, facts=pin(facts), header=pin(metadata),
                request=row, columns=result, tables=common)


def aligned():
    event, item, early, files = documents()
    opening = locked(OUTPUT / "exhibit-spacing", SPACING)["records"][event["i"]]
    pair = opening["checks"][item["form"]]
    main = {c["kind"]: c["amount"] for c in pair["main"]}
    prior = {c["kind"]: c["amount"] for c in pair["prior"]}
    require(prior == item["values"] and event["i"] == opening["index"] and pair["paired"] and
            all(c["version"] == item["version"] and c["end"] == end
                for which, end in (("main", NEXT), ("prior", EPS)) for c in pair[which]), "Wrong event columns")
    original = early["file"]["amounts"]
    require(early["comparison"]["values"] == comparison(prior, original), "Changed earlier comparison")
    views = []
    for row, body, ref in files:
        result = inspect(row, body, ref)
        current, repeated = [result["columns"][k]["values"] for k in ("current", "copy")]
        result.update(main=comparison(main, current), prior=comparison(prior, repeated),
                      original=comparison(original, repeated))
        views.append(result)
    delta = {k: comparison(views[0]["columns"][k]["values"], views[1]["columns"][k]["values"])
             for k in ("current", "copy")}
    return dict(index=event["i"], earlier=ORIGINAL, opening=SPACING, metadata=LATER, versions=views,
                amendment=delta, earlier_match=early["comparison"], original_extraction_changed=False,
                outcomes_examined=False, **dict(LOCKS, current_periodic_inputs=True))


def report(*, save=False):
    data = aligned()
    require(pin(data) == "127bc606f7e8d508069264bfded9442c19f00ea0b8d77d8ade695c83010a71cc",
            "Unexpected supplemental versions or comparisons")
    versions = []
    for v in data["versions"]:
        versions.append({k: v[k] for k in ("issuer", "form", "main", "prior", "original", "tables")} |
                        dict(states={name: x["states"] for name, x in v["columns"].items()}))
    return dict(proof=preserve(SUPPLEMENT, "versions", data, save=save), later=versions,
                delta=data["amendment"], earlier=data["earlier_match"]["status"], outcomes_examined=False,
                **dict(LOCKS, current_periodic_inputs=True))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
