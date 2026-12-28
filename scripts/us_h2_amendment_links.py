"""Validate primary development amendments and match literal SEC references without inferring an exit."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
import json
import re

from scripts.capture_us_h2_amendments import INDEX, PLAN, PROOF as RECEIPTS, inspect as captured
from scripts.report_us_h2_exhibit_inventory import words as field_text
from scripts.us_h2_development_references import (
    AREA, BASE, GUARDS, MENTIONS, PRIOR, PRIOR_WORDS, REPORT, ROLES, SOURCE, edges, load, page, parse,
    parse_items, persist, pin, references, require, rules, submission,
)
from scripts.us_h2_later_evidence import office


PROOF = "9a7a160837ac6064e9e0e435d1b021e3bff5e06327707871070641973378b885"
PAY = re.compile(r"\b(?:compensation|salary|bonus|severance|benefits|grant|award|payment)s?\b", re.I)
CONTRACT = re.compile(r"\b(?:employment|separation|severance|transition|consulting)\s+agreement\b", re.I)
NOTE = re.compile(r"\bexplanatory\s+note\b", re.I)
NO_OTHER = re.compile(r"\bno\s+other(?:\s+\w+){0,4}\s+(?:change|amendment|modification)s?\b", re.I)
DATE_FIELDS = ("documenttype", "entitycentralindexkey", "documentperiodenddate", "amendmentflag")


def tagged(html, request):
    facts = defaultdict(list)
    ctx = defaultdict(list)
    tree = page(html)
    for group in tree.iter("xbrli:context"):
        ctx[group.get("id")].extend(field_text(x) for x in group.iter("xbrli:identifier"))
    for node in tree.iter("ix:nonnumeric"):
        prefix, _, key = node.get("name", "").lower().partition(":")
        if prefix == "dei" and key in DATE_FIELDS:
            link = node.get("contextref")
            require(link and ctx[link] and all(x.isdigit() and int(x) == request["cik"] for x in ctx[link]),
                    "Wrong filing context")
            facts[key].append(field_text(node))
    require(set(facts) == set(DATE_FIELDS) and all(len(v) == 1 for v in facts.values()), "Missing or repeated cover fact")
    form, company, period, flag = [facts[k][0] for k in DATE_FIELDS]
    anchor = MENTIONS.fullmatch(period)
    require(form == request["form"] == "8-K/A" and company.isdigit() and int(company) == request["cik"]
            and anchor and parse(anchor)[1] == date.fromisoformat(request["reported"])
            and flag.lower() in {"true", "1", "false", "0"}, "Different 8-K/A cover")
    return dict(tags=pin(dict(facts)), flag=flag.lower() in ("true", "1"))


def specified(body, filed, report, dates):
    references_found = []
    for left, right in edges(body):
        clause = body[left:right]
        if not REPORT.search(clause):
            continue
        for m in MENTIONS.finditer(clause):
            _, value = parse(m)
            if value is None:
                continue
            day = value.isoformat()
            references_found.append(dict(original_filing=day == filed, original_report=day == report,
                prior=bool(PRIOR_WORDS.search(clause)), roles=[r for r in ROLES if rules.ROLE[r].search(clause)],
                others=dates.get(day, 0), previous_date=day < filed))
    return references_found


def other_dates(archive, origin, filing):
    c, acc, _ = origin
    require(int(archive["cik"]) == int(c), "Changed CIK for original search")
    counts = Counter()
    for row in archive["rows"]:
        if row["form"] != "8-K" or not "2015-01-01" <= row["filing_date"] <= filing <= "2024-12-31":
            continue
        if row["accession"] == acc or "5.02" not in parse_items(row["items_raw"])[0]:
            continue
        require(int(row["cik"]) == int(c), "Different prior issuer")
        counts[row["filing_date"]] += 1
    return counts


def scope(body):
    return dict(compensation=bool(PAY.search(body)), agreement=bool(CONTRACT.search(body)),
                note=bool(NOTE.search(body)), unchanged=bool(NO_OTHER.search(body)))


def examine(html, request, origin, earlier, base=SOURCE):
    issuer, key, start = origin
    basis = submission(base, int(issuer), key)
    data = json.loads((base / "submissions" / f"{int(issuer)}.json").read_bytes())
    registered = other_dates(data, origin, request["filed"])
    text = rules.html_to_text(html)
    section = rules.item_section(text, "5.02")
    support = references(html, text, section, request["url"], origin, basis)
    dates = specified(text, start, basis[3], registered)
    require(earlier["request"] == pin(request) and earlier["same_report"] == (basis[3] == request["reported"])
            and int(issuer) == request["cik"] and earlier["order"] == "after", "Unverified amendment clock")
    return dict(same_report=earlier["same_report"], same_day=earlier["same_day"], cover=tagged(html, request),
                dates=dates, references=support, full=scope(text), section=scope(section), present=bool(section),
                office={k: office(section, [], k, date.fromisoformat(request["filed"])) for k in ROLES})


def inspect():
    previous = load(BASE / AREA / "later-evidence", PRIOR)
    cross = load(BASE / AREA / "references", INDEX)
    packet, files = captured()
    require(pin(packet) == RECEIPTS and packet["inputs"] == [INDEX, PLAN], "Changed SEC captures")
    attachments = {pin(r["request"]): (body, r) for body, r in files}
    results, seen = [], set()
    for r, ref in zip(previous["records"], cross["records"], strict=True):
        origin = r["filing"]
        require(pin(origin) == ref["filing"], "Different original source order")
        linked = []
        for entry in ref["related"]:
            if not entry["amendment"]:
                continue
            match = entry["request"]
            html, detail = attachments[match]
            result = examine(html, detail["request"], origin, entry)
            linked.append(dict(source=entry["source"], amendment=pin(detail), flags=result))
            seen.add(match)
        results.append(dict(filing=origin, links=linked))
    require(len(results) == 117 and seen == attachments.keys() and len(seen) == 7, "Incomplete amendment coverage")
    return dict(host="quantitative", inputs=[PRIOR, INDEX, RECEIPTS], records=results, **GUARDS)


def describe(flags):
    stats = Counter(records=len(flags))
    for r in flags:
        stats.update(k for k in ("same_day", "same_report", "present") if r[k])
        stats["amendment_flag"] += r["cover"]["flag"]
        for scope_name in ("full", "section"):
            stats.update(scope_name+"_"+k for k, v in r[scope_name].items() if v)
        stats["exact"] += any(r["references"][key] for key in ("primary", "folder", "accession_in_html"))
        for key in ("original_filing", "original_report"):
            rows = [t for t in r["dates"] if t[key]]
            stats[key] += bool(rows)
            stats[key+"_prior"] += any(t["prior"] for t in rows)
            stats[key+"_unique"] += any(not t["others"] for t in rows)
        stats["alternative"] += any(t["previous_date"] and t["others"] for t in r["dates"])
        for role, record in r["office"].items():
            stats.update(role+"_"+k for k, flag in record.items() if flag is True)
    return stats


def counts(data):
    rows = [v["flags"] for r in data["records"] for v in r["links"]]
    return dict(later=describe([r for r in rows if not r["same_day"]]), same=describe([r for r in rows if r["same_day"]]))


def report(*, save=False):
    data = inspect()
    require(pin(data) == PROOF, "Different amendment comparisons")
    if save:
        persist(BASE / AREA / "amendment-links", data)
    return dict(proof=PROOF, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
