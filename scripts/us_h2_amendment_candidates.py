"""Enumerate every possible original 8-K in the issuer archive before each verified amendment."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json
import re
from urllib.parse import urldefrag, urljoin

from scripts.us_h2_amendment_links import (
    AREA, BASE, GUARDS, MENTIONS, PRIOR_WORDS, PROOF as LINKS, RECEIPTS, REPORT, SOURCE, captured, edges,
    inspect as previous, load, page, parse, parse_items, persist, pin, require, rules, tagged,
)
from scripts.us_h2_development_references import ACCESSION, ARCHIVE_CHECKS, digest, document_url, history


PROOF = "2c3c1eb4c22354bb3ee018b455d20c28ad5b34d55cc2c132b62cdf9d793192d8"
LOW, HIGH = "2015-01-01", "2024-12-31"
FILED = re.compile(
    r"\bfiled(?:\s+(?:by|with|the|company|registrant|securities|and|exchange|commission|sec|on|dated)"
    r"[\s,\"'()\u201c\u201d]*){0,16}[\s,:]*$", re.I)
BEFORE = re.compile(r"\bon\s*$", re.I)
AFTER = re.compile(r"^\s*,?\s*(?:(?:the\s+)?(?:company|registrant)|we)\s+(?:originally\s+)?filed\b", re.I)
DESTINATION = re.compile(
    r"\bfiled(?:\s+by\s+[^;:!?]{1,110}?)?\s+with\s+(?:the\s+)?(?:sec|securities\s+(?:and\s+)?"
    r"exchange\s+commission)(?:\s*\(\s*(?:the\s+)?[\"'\u201c\u201d]*sec[\"'\u201c\u201d]*\s*\))?\s+on\s*$", re.I)
SUBJECT = re.compile(
    r"^\s*,?\s*([^;:!?]{1,128}?)\s+filed\s+(?:(?:a|an|the|its|original)\s+){0,3}"
    r"(?:current\s+report|form\s+8[- ]?k)\b", re.I)
OTHER = re.compile(r"\b(?:filed|appointed|resigned|announced|issued|effective|reported|entered|terminated)\b"
                   r"|(?<!\bInc)(?<!\bLtd)(?<!\bCorp)\.\s+[A-Z]", re.I)


def expanded(before, after):
    left = DESTINATION.search(before)
    right = SUBJECT.match(after) if BEFORE.search(before) else None
    pieces = ([left.group()[5:]] if left else []) + ([right[1]] if right else [])
    return any(not OTHER.search(s) and not MENTIONS.search(s) for s in pieces)


RULES = ("day", "period", "clause", "explicit", "original", "section", "direct",
         "period_clause", "period_explicit", "extended", "period_extended")


def dates(text):
    result = {}
    for a, b in edges(text):
        clause = text[a:b]
        if not REPORT.search(clause):
            continue
        for match in MENTIONS.finditer(clause):
            _, when = parse(match)
            if when is None:
                continue
            day = when.isoformat()
            before, after = clause[:match.start()], clause[match.end():]
            direct = bool(FILED.search(before) or (BEFORE.search(before) and AFTER.search(after)))
            result.setdefault(day, []).append(dict(explicit=direct, extended=direct or expanded(before, after),
                                                    prior=bool(PRIOR_WORDS.search(clause))))
    return result


def evidence(html, request):
    body = rules.html_to_text(html)
    urls = {urldefrag(urljoin(request["url"], str(v).strip()))[0] for v in page(html).xpath("//a[@href]/@href")}
    return dates(body), dates(rules.item_section(body, "5.02")), urls


def flags(row, origin, request, check, html):
    key, day = row["accession"], row["filing_date"]
    body, section, urls = check
    candidates = body.get(day, [])
    path = document_url(int(row["cik"]), key, row["primary_document"])
    directory = path.rsplit("/", 1)[0]+"/"
    exact = key in html or key.replace("-", "") in html or any(u.startswith(directory) for u in urls)
    period = row["report_date"] == request["reported"]
    explicit = any(v["explicit"] for v in candidates)
    extended = any(v["extended"] for v in candidates)
    result = dict(day=day == origin[2], period=period, clause=bool(candidates), explicit=explicit,
                  original=any(v["explicit"] and v["prior"] for v in candidates),
                  section=day in section, direct=exact, period_clause=period and bool(candidates),
                  period_explicit=period and explicit, extended=extended,
                  period_extended=period and extended)
    return dict(source=pin(row), origin=key == origin[1], item="5.02" in parse_items(row["items_raw"])[0],
                tests=result)


def candidates(archive, origin, request, mode, proof, html):
    cik = int(origin[0])
    require(cik == int(archive["cik"]) == request["cik"] and request["form"] == "8-K/A"
            and LOW <= origin[2] <= request["filed"] <= HIGH, "Wrong SEC issuer, form or period")
    args = evidence(html, request)
    eligible, seen = [], set()
    clock = datetime.fromisoformat(request["accepted"])
    orders = Counter()
    for row in archive["rows"]:
        day = row["filing_date"]
        if row["form"] != "8-K" or not LOW <= day <= request["filed"]:
            continue
        key = row["accession"]
        require(int(row["cik"]) == cik and key not in seen and ACCESSION.fullmatch(key)
                and key != request["accession"] and row["primary_document"], "Duplicate or invalid original")
        seen.add(key)
        stamp = history.bulk_acceptance_to_utc(row["acceptance_bulk"], mode)
        order = "before" if stamp < clock else "same" if stamp == clock else "later"
        orders[order] += 1
        if order != "before":
            continue
        result = flags(row, origin, request, args, html)
        if result["origin"]:
            require(result["item"] and result["tests"]["day"] and result["tests"]["period"] == proof["same_report"],
                    "Changed origin or period")
        eligible.append(result)
    require(sum(v["origin"] for v in eligible) == 1 and tagged(html, request) == proof["cover"]
            and (origin[2] == request["filed"]) == proof["same_day"], "Missing origin or wrong 8-K/A primary")
    unique = [v for v in eligible if v["origin"] or any(v["tests"].values())]
    return dict(order=dict(orders), total=len(eligible), with_item=sum(r["item"] for r in eligible),
                pool=pin(eligible), candidates=unique, same_day=proof["same_day"], flag=proof["cover"]["flag"])


def inspect():
    config = SOURCE / "calibration.json"
    require(digest(config) == ARCHIVE_CHECKS[config.name], "Changed SEC acceptance convention")
    mode = json.loads(config.read_bytes())["mode"]
    links = load(BASE / AREA / "amendment-links", LINKS)
    packet, files = captured()
    require(pin(packet) == RECEIPTS and previous() == links, "Changed original amendment comparison")
    index = {pin(r): (doc, r["request"]) for doc, r in files}
    seen, rows = set(), []
    for series in links["records"]:
        origin = series["filing"]
        amended = []
        for entry in series["links"]:
            marker = entry["amendment"]
            require(marker not in seen, "Repeated primary")
            seen.add(marker)
            html, request = index[marker]
            data = json.loads((SOURCE / "submissions" / f"{int(origin[0])}.json").read_bytes())
            result = candidates(data, origin, request, mode, entry["flags"], html)
            amended.append(dict(input=pin(entry), **result))
        rows.append(dict(source=pin(origin), amendments=amended))
    require(len(rows) == 117 and seen == index.keys() and len(seen) == 7, "Changed development cohort")
    return dict(host="quantitative", inputs=[LINKS, RECEIPTS, digest(config)], records=rows, **GUARDS)


def decision(rows, criterion, *, with_item=False):
    require(criterion in RULES, "Unknown date test")
    selected = [r for r in rows if r["tests"][criterion] and (not with_item or r["item"])]
    if not selected:
        return "none"
    original = any(r["origin"] for r in selected)
    if len(selected) == 1:
        return "origin" if original else "different"
    return "multiple_with" if original else "multiple_without"


def summary(rows):
    return dict(links=len(rows), originals=sum(r["total"] for r in rows), items=sum(r["with_item"] for r in rows),
                excluded=sum(r["order"].get("later", 0)+r["order"].get("same", 0) for r in rows),
                flagged=sum(r["flag"] for r in rows),
                checks={k: Counter(decision(r["candidates"], k) for r in rows) for k in RULES},
                restricted={k: Counter(decision(r["candidates"], k, with_item=True) for r in rows) for k in RULES})


def counts(data):
    rows = [r for v in data["records"] for r in v["amendments"]]
    return {k: summary([r for r in rows if r["same_day"] == same]) for k, same in (("later", False), ("same", True))}


def report(*, save=False):
    data = inspect()
    require(pin(data) == PROOF, "Changed cross-reference inventory")
    if save:
        persist(BASE / AREA / "amendment-candidates", data)
    return dict(proof=PROOF, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
