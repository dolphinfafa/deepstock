"""Compare annual fiscal tags, literal covers and actual quarterly references. Offline only."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
from hashlib import sha256
import json
import re

from scripts.report_sec_periodic_annual_risk_text import (
    ANNUALS, FISCAL, GUARDS, OUTPUT, PROOF as SECTIONS_CHECK, QUEUE, ROOT, DataStore, designation, documents,
    frozen, pin, previous, receipt, require, source_list, structural, write_json,
)
from scripts.report_sec_periodic_fiscal import SECTIONS
from scripts.report_sec_periodic_risk_references import tokens
from scripts.report_sec_periodic_sections import check_facts, normalize, parse_period


PROOF = "ee487366b12b6e4ab8d6ba9c69ed864d3fc97210fdfb364987b225c57df53293"
COVER = {"10-K": "fiscal year", "10-Q": "quarterly period"}
STAMP = r" ended\s+([A-Za-z]+ [0-9]{1,2}, 20[0-9]{2})\b"


def cover(text, row):
    values = re.findall(r"\b"+COVER[row["form"]]+STAMP, normalize(text)[:3500], re.I)
    dates = [parse_period(s) for s in values]
    require(dates == [row["period"]], "Missing, repeated or conflicting original cover")
    return dates[0]


def classify(row, facts):
    require(facts["status"] == "common" and facts["quarter"] == "FY" and facts["hidden"].get("year") == 1
            and row["form"] == "10-K", "Unknown annual context or year field")
    end = date.fromisoformat(row["period"])
    delta = end.year-facts["year"]
    require(delta == -facts["calendar_difference"], "Changed fiscal comparison")
    if not delta:
        return "same"
    if end.month == 12 and end.day == 31:
        return "december_conflict"
    if delta == 1 and end.month in (1, 2) and facts["days"] in (364, 371):
        return "weekly_calendar"
    return "other"


def referral(excerpt, annual):
    literal = tokens(excerpt, [])
    require(literal["form"] or literal["title"], "Quarterly reference missing")
    ends, filed = literal["end"], literal["filed"]
    require((ends or filed) and not literal["amended"] and (not ends or ends == [annual["period"]])
            and (not filed or filed == [annual["filed"]]), "Changed annual period or filing day")
    return "both" if ends and filed else "end" if ends else "filed"


def open_row(row, base):
    body, ref = receipt(base, DataStore(base), row)
    data = structural(body)
    require(check_facts(data["facts"], row) == "single", "Changed registrant or period")
    observed = cover(data["text"], row)
    facts = designation(body, row)
    require(facts["status"] == "common", "Unexpected fiscal fact")
    item = dict(source=pin(row), receipt=pin(ref), cover=observed, facts=pin(facts),
                hidden=facts["hidden"].get("year", 0), year=facts["year"], period=facts["quarter"])
    return data["text"], facts, item


def inspect():
    prior = previous(ROOT / "section-audit", SECTIONS_CHECK)
    old = previous(ROOT / "verified", ANNUALS)
    queue = source_list()
    sections = previous(OUTPUT / "section-index", SECTIONS)
    labels = previous(OUTPUT / "fiscal-periods", FISCAL)
    pairs = frozen()
    docs = documents(pairs)
    facts = dict(zip(docs, labels["records"], strict=True))
    originals = queue["annuals"]
    affected = {originals[k]["cik"] for k, r in prior["records"].items() if r["fiscal"]["calendar_difference"]}
    require(pin(queue) == QUEUE and len(affected) == 5, "Changed calendar group")
    annuals, quarters, events = {}, {}, []
    for url, row in sorted(originals.items()):
        if row["cik"] not in affected:
            continue
        known = prior["records"][url]
        text, values, item = open_row(row, OUTPUT if url in queue["found"] else ROOT)
        require(values == known["fiscal"] and known["source"] == pin(old["records"][url])
                and item["receipt"] == pin(old["records"][url]["receipt"])
                and sha256(text.encode()).hexdigest() == known["normalized"], "Changed annual version")
        annuals[url] = dict(item, kind=classify(row, values), length=values["days"])
    for url, link in sorted(prior["links"].items()):
        row = docs[url]
        if row["cik"] not in affected:
            continue
        key = link["annual"]
        annual = originals[key]
        text, values, item = open_row(row, OUTPUT)
        section = sections[url]["risk"]
        fragment = text[section["start"]:section["stop"]]
        relation = item["year"] == annuals[key]["year"]+1
        require(row["cik"] == annual["cik"] and pin(row) == link["quarter"] and facts[url]["source"] == item["receipt"]
                and link["designation"] == pin(facts[url]) and all(facts[url][k] == v for k, v in values.items())
                and sha256(text.encode()).hexdigest() == sections[url]["normalized_sha256"]
                and sha256(fragment.encode()).hexdigest() == section["digest"] and link["matching"] == relation,
                "Changed quarterly source, clock or excerpt")
        quarters[url] = dict(item, target=key, matching=relation, reference=referral(fragment, annual))
    for pair, result in zip(pairs, prior["events"], strict=True):
        if not result.get("both"):
            continue
        a, b = pair["current"]["url"], pair["candidates"][0]["url"]
        if a not in quarters and b not in quarters:
            continue
        require(a in quarters and b in quarters and pair["index"] == result["index"], "Lost annual control")
        signed = [quarters[k]["matching"] for k in (a, b)]
        events.append(dict(index=result["index"], matching=signed, recorded=result["dates"], source=pin(result)))
    require(len(quarters) == 12 and len(annuals) == 10 and len(events) == 6 and sum(not r["matching"] for r in
            quarters.values()) == 5 and sum(not r["recorded"] for r in events) == 3, "Different fiscal issue count")
    return dict(host="quantitative", inputs=[QUEUE, SECTIONS_CHECK, ANNUALS, SECTIONS, FISCAL],
                annuals=annuals, quarters=quarters, events=events, **GUARDS)


def counts(data):
    quarter = list(data["quarters"].values())
    return dict(annuals=Counter(r["kind"] for r in data["annuals"].values()),
                cited=Counter(r["reference"] for r in quarter),
                hidden=sum(bool(r["hidden"]) for r in quarter),
                conflicts=Counter(data["annuals"][r["target"]]["kind"] for r in quarter if not r["matching"]),
                cases=[[r["index"], r["matching"], r["recorded"]] for r in data["events"]])


def report(*, save=False):
    data = inspect()
    require(pin(data) == PROOF, "Different earlier label evidence")
    if save:
        folder = ROOT / "label-audit"
        dest = folder / (PROOF+".json")
        if not dest.exists():
            write_json(dest, data)
        require(previous(folder, PROOF) == data, "Different label verification")
    return dict(proof=PROOF, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
