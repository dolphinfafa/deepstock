"""Verify printed periods and hidden years for both additional annual SEC conflicts."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
import re

from scripts.report_sec_periodic_fiscal_check import (
    CHANGE, FIELDS, IX, NAMESPACES, PROOF as QUARTERLY, classify_context, expanded, normalize, packet, parse,
)
from scripts.report_sec_periodic_reused_pairs import (
    BASE, FOLDERS, GUARDS, PROOF as PRIOR, ROOT, SOURCE, DataStore, facts, inventories, pin, previous, projection,
    receipt, require, submissions, write_json,
)


PROOF = "e49861aa6f23b77a046127c98bbb86602125c049389e6777c68619cffc4ce6ac"
FIELDS_NEEDED = set(FIELDS) | {"DocumentPeriodEndDate", "DocumentType", "AmendmentFlag"}
COVER = re.compile(r"\bfor the fiscal year ended december 31, (20[0-9]{2})\b")
YEARS = re.compile(r"\byears? ended december 31,? (20[0-9]{2})\b")


def visible(plain, year):
    text = normalize(plain).lower()
    cover = text[:1200]
    words = COVER.findall(cover)
    annual = re.findall(r"\[?\u2612\]? annual report pursuant to", cover)
    transition = re.findall(r"\[?\u2610\]? transition report pursuant to", cover)
    require(words == [str(year)] and len(annual) == len(transition) == 1 and
            "\u2612 transition report" not in cover.replace("]", ""), "Unverified annual cover choice")
    references = Counter(YEARS.findall(text))
    require(references[str(year)] > 0 and references[str(year-1)] > 0, "No consecutive reporting years")
    return dict(cover=year, current=references[str(year)], previous=references[str(year-1)],
                other=sum(n for k, n in references.items() if int(k) not in (year, year-1)),
                annual_checked=True, transition_checked=False, body_change_markers=len(CHANGE.findall(text[1200:])),
                normalized=pin(text))


def declared(body, row):
    root, contexts = parse(body)
    year = int(row["period"][:4])
    period = str(year)+"-01-01", str(year)+"-12-31"
    require(row["form"] == "10-K" and period[1] == row["period"], "Different annual period")
    fields = {}
    for position, fact in enumerate(root.iter(IX+"nonNumeric")):
        namespace, key = expanded(fact, fact.get("name"))
        if key not in FIELDS_NEEDED:
            continue
        context = fact.get("contextRef")
        state, dates = classify_context(contexts.get(context), row["cik"])
        require(key not in fields and namespace in NAMESPACES and not fact.get("continuedAt") and
                state == "duration" and dates == period, "Wrong duration or annual issuer")
        fields[key] = dict(position=position, context=context, value=normalize("".join(fact.itertext())),
                           hidden=any(n.tag == IX+"hidden" for n in fact.iterancestors()), format=fact.get("format"))
    require(fields.keys() == FIELDS_NEEDED and len({v["context"] for v in fields.values()}) == 1 and
            fields["DocumentType"]["value"] == "10-K" and fields["AmendmentFlag"]["value"].lower() == "false" and
            fields["DocumentFiscalPeriodFocus"]["value"] == "FY" and
            fields["CurrentFiscalYearEndDate"]["value"] in ("12/31", "--12-31") and
            fields["DocumentPeriodEndDate"]["value"] == f"December 31, {year}" and
            re.fullmatch(r"20[0-9]{2}", fields["DocumentFiscalYearFocus"]["value"]) and
            fields["DocumentFiscalYearFocus"]["hidden"] and not fields["DocumentFiscalYearFocus"]["format"],
            "Unverified visible date, year or annual designation")
    return dict(fields=fields, period=list(period), hidden_year=int(fields["DocumentFiscalYearFocus"]["value"]),
                days=(date.fromisoformat(period[1])-date.fromisoformat(period[0])).days+1)


def measure(row, source, saved, stores):
    folder = BASE / source["source"]
    require(folder in FOLDERS and not source["local_by_cutoff"] and saved["input"] == pin(row) and
            saved["identity"] == "single" and saved["status"] == "common", "Wrong retained annual")
    if folder not in stores:
        stores[folder] = DataStore(folder)
    body, ref = receipt(folder, stores[folder], row)
    require(pin(ref) == source["receipt"] == saved["receipt"], "Changed annual original")
    native = projection(body, ref)
    fiscal = facts(body, row)
    terms = declared(body, row)
    printed = visible(native["text"], int(row["period"][:4]))
    require(fiscal["status"] == "common" and fiscal["year"] == terms["hidden_year"] and
            fiscal["quarter"] == "FY" and fiscal["days"] == terms["days"] and
            printed["cover"] + fiscal["calendar_difference"] == terms["hidden_year"],
            "Different hidden or printed year")
    return dict(input=pin(row), original=pin(ref), inline=pin(fiscal), declared=terms, visible=printed,
                filed=row["filed"], url=row["url"], difference=fiscal["calendar_difference"])


def sequence(rows, a, b):
    ordered = sorted(rows, key=lambda r: r["filed"])
    annual = [r["period"] for r in ordered if r["form"] == "10-K"]
    prior = [r for r in ordered if r["filed"] < a["filed"]]
    later = [r for r in ordered if r["filed"] > a["filed"]]
    between = [r for r in prior if b["filed"] < r["filed"]]
    require(len(ordered) == len({r["period"] for r in ordered}) == 12 and b in prior and a in ordered and
            all(r["cik"] == a["cik"] for r in ordered) and len(prior) == 8 and len(later) == 3 and
            annual == ["2021-12-31", b["period"], a["period"]] and
            [(r["period"], r["form"]) for r in between] ==
            [(d, "10-Q") for d in ("2023-03-31", "2023-06-30", "2023-09-30")],
            "Unverified reporting calendar")
    return dict(annual=annual, earlier=pin(prior), intervening=pin(between), subsequent=pin(later),
                available_before_current=len(prior), later_only=len(later))


def inspect():
    history = previous(ROOT / "reused-pairs", PRIOR)
    rows, entries = inventories()
    chosen = {pin(r): (item, r) for item, r in entries}
    problems = [r for r in history["records"] if r.get("pair", {}).get("details", {}).get("status") == "conflict"]
    by_issuer = submissions(SOURCE, {e["cik"] for e in problems})
    require(len(problems) == len(by_issuer) == 2 and all(e["form"] == "10-K" for e in problems),
            "Different annual conflicts")
    stores, out = {}, []
    for e in problems:
        item, info = chosen[e["source"]]
        prior, = item["older"]
        a, b = rows[item["report"]], rows[prior]
        require(info["status"] == "complete" and a["cik"] == b["cik"] == e["cik"] and
                e["pair"]["details"]["source"] == pin(dict(current=a, candidates=[b])),
                "Different annual comparison")
        periods = sequence(by_issuer[e["cik"]].values(), a, b)
        current = measure(a, info["current"], e["current"], stores)
        earlier = measure(b, info["earlier"], e["earlier"], stores)
        delta = current["declared"]["hidden_year"] - earlier["declared"]["hidden_year"]
        require(delta == e["pair"]["details"]["year_step"] and delta != 1 and
                current["visible"]["cover"] == earlier["visible"]["cover"]+1 and
                (date.fromisoformat(a["period"])-date.fromisoformat(b["period"])).days == 365,
                "Unexpected fiscal comparison")
        out.append(dict(cik=e["cik"], source=pin(e), year_step=delta, calendar=periods, current=current,
                        earlier=earlier, original_retained=True))
    quarterly = packet()
    require(pin(quarterly) == QUARTERLY, "Changed original quarterly exception")
    return dict(host="quantitative", inputs=[PRIOR, QUARTERLY], records=out, outcomes_examined=False, **GUARDS)


def counts(rows):
    documents = [r[side] for r in rows for side in ("earlier", "current")]
    return dict(annuals=len(documents), gaps=Counter(r["year_step"] for r in rows),
                offsets=Counter(d["difference"] for d in documents),
                body_markers=sum(d["visible"]["body_change_markers"] for d in documents))


def report(*, save=False):
    data = inspect()
    require(pin(data) == PROOF, "Changed annual conflict evidence")
    if save:
        path = ROOT / "annual-conflicts" / (PROOF+".json")
        if not path.exists():
            write_json(path, data)
        require(previous(path.parent, PROOF) == data, "Changed annual review")
    return dict(proof=PROOF, counts=counts(data["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
