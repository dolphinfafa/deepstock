"""Reopen original and alternate Item 5.02 primaries. No individual names or excerpts in receipts."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
from difflib import SequenceMatcher
import json
import re

from scripts.us_h2_amendment_candidates import (
    AREA, BASE, GUARDS, LINKS, MENTIONS, PROOF as TARGETS, RECEIPTS, SOURCE, captured, history, inspect as earlier,
    load, parse, persist, pin, require, rules,
)
from scripts.us_h2_amendment_links import ROLES, office, scope
from scripts.us_h2_development_references import DataStore, ROOT, raw_filing


PROOF = "e10a113261c63a46780f9385207237cc43ea4cf9c863ec3d6fee3c6592d261e6"
LENGTH = 12
TITLE = ("departure of directors or certain officers election of directors appointment of certain officers "
         "compensatory arrangements of certain officers").split()
COMMON = set(TITLE + ("the a an is are on with and to its of for as in by at or from this that has will "
                      "current report form k company registrant section item sec amendment board executive chief "
                      "financial officer ceo cfo").split())


def tokens(text):
    raw = re.findall(r"[^\W_]+", text.casefold())
    heading = raw[:len(TITLE)] == TITLE
    return (raw[len(TITLE):] if heading else raw), heading


def windows(words):
    output = set()
    for i in range(len(words)-LENGTH+1):
        group = tuple(words[i:i+LENGTH])
        content = {s for s in group if s.isalpha() and s not in COMMON}
        if len(content) >= 3:
            output.add(group)
    return output


def dates(text):
    return {d for m in MENTIONS.finditer(text) if (d := parse(m)[1]) is not None}


def compare(original, amendment, old_date, new_date):
    require(original.strip() and amendment.strip() and old_date <= new_date <= "2024-12-31", "Missing primary or date")
    a, h1 = tokens(original)
    b, h2 = tokens(amendment)
    require(a and b, "No body beyond heading")
    first, second = dates(original), dates(amendment)
    overlap = first & second
    roles = {}
    for role in ROLES:
        previous = office(original, first, role, date.fromisoformat(old_date))
        current = office(amendment, first, role, date.fromisoformat(new_date))
        roles[role] = {k: [v, current[k]] for k, v in previous.items() if type(v) is bool}
    return dict(heading=[h1, h2], exact=a == b,
                longest=SequenceMatcher(None, a, b, autojunk=False).find_longest_match().size,
                repeated=len(windows(a) & windows(b)), common_dates=len(overlap),
                nonfiling_dates=sum(d.isoformat() not in (old_date, new_date) for d in overlap),
                statements=[scope(original), scope(amendment)], roles=roles)


def selection(candidates):
    origin = [r for r in candidates if r["origin"] and r["item"]]
    period = [r for r in candidates if r["tests"]["period"] and r["item"]]
    require(len(origin) == len(period) == 1, "Ambiguous original or period")
    return dict(origin=origin[0]["source"], period=period[0]["source"])


def pair(origin, detail, record, html, request, store, mode):
    require(record["input"] == pin(detail) and detail["flags"]["same_day"] == record["same_day"]
            and request["cik"] == int(origin[0]), "Wrong document or origin")
    archive = json.loads((SOURCE / "submissions" / f"{int(origin[0])}.json").read_bytes())
    lookup = {pin(r): r for r in archive["rows"] if r["form"] == "8-K"
              and "2015-01-01" <= r["filing_date"] <= request["filed"]}
    amendments = rules.item_section(rules.html_to_text(html), "5.02")
    selected = selection(record["candidates"])
    saved = {}
    for key in sorted(set(selected.values())):
        row = lookup[key]
        require(int(row["cik"]) == request["cik"] and (row["accession"] == origin[1]) == (key == selected["origin"])
                and history.bulk_acceptance_to_utc(row["acceptance_bulk"], mode) < datetime.fromisoformat(request["accepted"]),
                "CIK, accession or chronological mismatch")
        _, _, section, stamp, shared = raw_filing(row, store)
        require(not shared and section, "Wrong original document")
        combined = compare(section, amendments, row["filing_date"], request["filed"])
        require(combined["statements"][1] == detail["flags"]["section"], "Changed amendment language")
        saved[key] = dict(primary=stamp, **combined)
    return dict(source=pin(record), same_day=record["same_day"], distinct=len(saved),
                initial=saved[selected["origin"]], candidate=saved[selected["period"]])


def inspect():
    data = load(BASE / AREA / "amendment-candidates", TARGETS)
    links = load(BASE / AREA / "amendment-links", LINKS)
    packet, files = captured()
    require(earlier() == data and pin(packet) == RECEIPTS, "Changed issuer comparison or primaries")
    mode = json.loads((SOURCE / "calibration.json").read_bytes())["mode"]
    index = {pin(entry): (body, entry["request"]) for body, entry in files}
    store = DataStore(ROOT)
    rows = []
    for start, evidence in zip(links["records"], data["records"], strict=True):
        origin = start["filing"]
        require(pin(origin) == evidence["source"], "Different development question")
        records = [pair(origin, record, info, *index[record["amendment"]], store, mode)
                   for record, info in zip(start["links"], evidence["amendments"], strict=True)]
        rows.append(dict(input=pin(evidence), links=records))
    require(len(rows) == 117 and sum(len(r["links"]) for r in rows) == 7, "Different set of development amendments")
    return dict(host="quantitative", inputs=[TARGETS, LINKS, RECEIPTS], records=rows, **GUARDS)


def summarize(pairs):
    totals = Counter(uses=len(pairs), unique=len({v["primary"] for v in pairs}))
    for v in pairs:
        totals.update(k for k in ("exact", "repeated", "common_dates", "nonfiling_dates") if v[k])
        totals["header_removed"] += sum(v["heading"])
        for key in ("compensation", "agreement"):
            a, b = [s[key] for s in v["statements"]]
            totals[key+"_both"] += a and b
            totals[key+"_new"] += b and not a
        for role, fields in v["roles"].items():
            totals.update(role+"_"+k+"_both" for k, values in fields.items() if all(values))
            totals.update(role+"_"+k+"_new" for k, values in fields.items() if values == [False, True])
    return totals


def counts(data):
    rows = [r for v in data["records"] for r in v["links"]]
    return dict(distinct=len({v[k]["primary"] for v in rows for k in ("initial", "candidate")}),
                same=sum(r["same_day"] for r in rows), later=summarize([r["candidate"] for r in rows if not r["same_day"]]),
                different={k: summarize([r[k] for r in rows if r["distinct"] > 1]) for k in ("initial", "candidate")})


def report(*, save=False):
    data = inspect()
    require(pin(data) == PROOF, "Changed Item 5.02 evidence")
    if save:
        persist(BASE / AREA / "amendment-sections", data)
    return dict(proof=PROOF, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
