"""Link literal 10-Q risk references to the retained filing calendar, without following links."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
import re
from urllib.parse import urlsplit

from scripts.capture_sec_periodic_pairs import SOURCE, SUBMISSIONS, submissions
from scripts.report_sec_navigation import HIDDEN, IGNORE, compact, position_map
from scripts.report_sec_periodic_fiscal import (
    DataStore, GUARDS, NAVIGATION, OUTPUT, PROOF as FISCAL, SECTIONS, documents, frozen, pin, receipt,
    require, write_json,
)
from scripts.report_sec_periodic_sections import PROJECTION, classify, normalize, parse_period, projection


PROOF = "be85e56827595012fd3112d715454d2720ae7004d9942ee7c692367418e2d031"
FORM = re.compile(r"\b10\s*[-\u2010\u2011\u2012\u2013\u2014]?\s*k\b", re.I)
TITLE = re.compile(r"\bannual report\b", re.I)
AMEND = re.compile(r"\b10\s*[-\u2010\u2011\u2012\u2013\u2014]?\s*k\s*/\s*a\b|\b(?:amendment|amended)\b", re.I)
CUTOFF = re.compile(r'[.;!?]|\b10\s*[-\u2010\u2011\u2012\u2013\u2014]?\s*q\b', re.I)
TOKEN = (r"(?P<token>(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|"
         r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.? [0-9]{1,2},? 20[0-9]{2})\b")
END = re.compile(r"\b(?:year|period) end(?:ed|ing) "+TOKEN, re.I)
FILED = re.compile(r"\bfiled(?: with (?:the )?(?:SEC|Securities and Exchange Commission|Commission))?(?: on)? "
                   + TOKEN, re.I)
ROUTE = re.compile(r"/archives/edgar/data/([0-9]{1,10})/([0-9]{18})/[^/]+", re.I)


def paths(body, text, start, stop):
    """Compare visible characters and return only the hrefs wholly inside the retained risk text."""
    from lxml import etree

    root = etree.HTML(body.encode("utf-8"), parser=etree.HTMLParser(no_network=True, encoding="utf-8"))
    positions = position_map(text, (start, stop))
    links, parts, n = [], [], 0

    def emit(value):
        nonlocal n
        if value:
            term = compact(value)
            parts.append(term)
            n += len(term)

    def walk(node):
        mark = n
        if (not isinstance(node.tag, str) or node.tag in IGNORE or "hidden" in node.attrib
                or HIDDEN.search(node.get("style", ""))):
            return
        emit(node.text)
        for child in node:
            walk(child)
            emit(child.tail)
        target = node.get("href", "").strip()
        if node.tag == "a" and target and not target.startswith("#") and positions[start] <= mark < n <= positions[stop]:
            links.append(target)
    walk(root)
    require("".join(parts) == "".join(text.split()), "Different visible document")
    return links


def tokens(text, hrefs):
    cleaned = normalize(text)
    anchors = sorted([*FORM.finditer(cleaned), *TITLE.finditer(cleaned)], key=lambda m: m.start())
    result = {}
    for label, pattern in (("end", END), ("filed", FILED)):
        seen = set()
        for hit in pattern.finditer(cleaned):
            if any(0 <= hit.start()-p.end() <= 180 and not CUTOFF.search(cleaned[p.end():hit.start()]) for p in anchors):
                try:
                    token = parse_period(hit["token"])
                except (ValueError, OverflowError):
                    token = "invalid"
                seen.add(token)
        result[label] = sorted(seen)
    routes = set()
    for href in hrefs:
        route = urlsplit(href)
        key = ROUTE.fullmatch(route.path)
        if (key and route.netloc.lower() in ("www.sec.gov", "sec.gov")
                and route.scheme.lower() in ("https", "http")):
            routes.add((int(key[1]), key[2]))
    return dict(form=bool(FORM.search(cleaned)), title=bool(TITLE.search(cleaned)),
                amended=bool(AMEND.search(cleaned)), outside=len(hrefs),
                links=[list(x) for x in sorted(routes)], **result)


def earlier(src, calendar):
    return sorted([r for r in calendar.values() if r["form"] == "10-K" and src["cik"] == r["cik"]
                   and r["period"] < src["period"] and r["filed"] < src["filed"]
                   and datetime.fromisoformat(r["accepted"]) < datetime.fromisoformat(src["accepted"])],
                  key=lambda r: (r["filed"], r["accepted"], r["accession"]))


def locate(reading, annuals, held):
    hints = []
    dates = {"end": "period", "filed": "filed"}
    for role, column in dates.items():
        for day in reading[role]:
            hints.append({r["accession"] for r in annuals if r[column] == day})
    references = {r["accession"] for r in annuals
                  if [r["cik"], r["accession"].replace("-", "")] in reading["links"]}
    if references:
        hints.append(references)
    label = "unnamed"
    linked = None
    if reading["title"] or reading["form"]:
        if not hints:
            label = "undated"
        elif any(len(v) == 0 for v in hints):
            label = "unmatched"
        elif any(len(v) > 1 for v in hints) or len(set.union(*hints)) != 1:
            label = "competing"
        elif reading["amended"]:
            label = "amendment_wording"
        else:
            match, = set.union(*hints)
            linked, = [r for r in annuals if r["accession"] == match]
            label = "unique"
    return dict(label=label, evidence=pin(reading), form=reading["form"], title=reading["title"],
                end=len(reading["end"]), filed=len(reading["filed"]), paths=reading["outside"],
                direct=len(references), amended=reading["amended"], in_calendar=len(annuals),
                latest=bool(linked and annuals[-1] == linked), annual=linked,
                retained=bool(linked and held.get(linked["url"]) == linked),
                latest_retained=bool(annuals and held.get(annuals[-1]["url"]) == annuals[-1]))


def reference(src, body, ref, details, linked, calendar, held, output):
    require(src["form"] == details["form"] == "10-Q" and linked["same_projection"],
            "Ambiguous quarterly document")
    saved = details["risk"]
    meta = dict(source=pin(ref), selection=pin(src), status=saved["status"], linked=linked["risk"]["status"] == "both",
                sole=details["identity"] == "single", qualified=bool(saved.get("qualified")))
    if saved["words"] is None:
        return dict(meta, label="unbounded")
    text = projection(body, ref, output / PROJECTION)["text"]
    start, stop = saved["start"], saved["stop"]
    excerpt = text[start:stop]
    require(sha256(text.encode()).hexdigest() == details["normalized_sha256"]
            and sha256(excerpt.encode()).hexdigest() == saved["digest"]
            and all(saved[k] == v for k, v in classify(excerpt, "risk").items()), "Changed visible text or status")
    urls = paths(body, text, start, stop)
    annuals = earlier(src, calendar)
    return dict(meta, **locate(tokens(excerpt, urls), annuals, held))


def pair_view(pair, previous, refs):
    require(pin(pair) == previous["source"], "Changed prior event")
    current = pair["current"]
    if not current or not pair["candidates"]:
        return dict(status=previous["status"], source=pin(pair))
    first, = pair["candidates"]
    if current["form"] == "10-K":
        return dict(status="annual", source=pin(pair))
    a, b = refs[current["url"]], refs[first["url"]]
    both = a["label"] == b["label"] == "unique"
    concerns = dict(unchanged=any(x["status"] == "unchanged_wording" for x in (a, b)),
                    qualified=any(x["qualified"] for x in (a, b)),
                    both_linked=all(x["linked"] for x in (a, b)),
                    both_sole=all(x["sole"] for x in (a, b)))
    cases = [a["label"], b["label"]]
    require(concerns["unchanged"] == bool(previous["flags"]["risk_unchanged_either"]), "Changed wording")
    return dict(status="quarterly", source=pin(pair), matched=previous["status"] == "matched", labels=cases,
                one=cases.count("unique") == 1, both=both, none="unique" not in cases,
                both_latest=both and a["latest"] and b["latest"],
                both_held=both and a["retained"] and b["retained"],
                different_annual=both and a["annual"]["accession"] != b["annual"]["accession"],
                risk_long=bool(previous["flags"]["risk_long"]), **concerns)


def packet(output=OUTPUT, *, progress=False):
    pairs = frozen()
    reports = documents(pairs)
    facts = json.loads((output / "fiscal-periods" / (FISCAL+".json")).read_bytes())
    sections = json.loads((output / "section-index" / (SECTIONS+".json")).read_bytes())
    nav = json.loads((output / "navigation" / (NAVIGATION+".json")).read_bytes())
    require(pin(facts) == FISCAL and pin(sections) == SECTIONS and pin(nav) == NAVIGATION
            and nav.keys() == sections.keys() == reports.keys(), "Different primary register")
    history = submissions(SOURCE, {r["cik"] for r in reports.values()})
    require(pin(history) == SUBMISSIONS, "Changed periodic calendar")
    store = DataStore(output)
    refs = {}
    for (url, src), label in zip(reports.items(), facts["records"], strict=True):
        if src["form"] != "10-Q":
            continue
        body, ref = receipt(output, store, src)
        require(pin(ref) == label["source"] and label["status"] == "common"
                and datetime.fromisoformat(ref["observed_at"]) > datetime.fromisoformat(src["accepted"]),
                "Changed quarterly receipt or fiscal designation")
        refs[url] = reference(src, body, ref, sections[url], nav[url], history[src["cik"]], reports, output)
        if progress and len(refs) % 50 == 0:
            print("verified", len(refs), flush=True)
    rows = [pair_view(pair, old, refs) for pair, old in zip(pairs, facts["pairs"], strict=True)]
    require(len(refs) == 263 and sum(r["status"] == "unchanged_wording" for r in refs.values()) == 165
            and sum(r["qualified"] for r in refs.values()) == 31 and sum(r["label"] == "unbounded" for r in
            refs.values()) == 20 and Counter(r["status"] for r in rows) ==
            {"no_current": 17, "no_pair": 2, "annual": 50, "quarterly": 131}, "Missing original observations")
    return dict(host="quantitative", inputs=[SUBMISSIONS, FISCAL, SECTIONS, NAVIGATION],
                records=list(refs.values()), pairs=rows, **GUARDS)


def counts(data):
    records = data["records"]
    rows = [r for r in data["pairs"] if r["status"] == "quarterly"]
    docs = {}
    for group in ("all", "unchanged_wording", "qualified", "short_reference", "short", "long"):
        group_rows = [r for r in records if group in ("all", r["status"]) or (group == "qualified" and r["qualified"])]
        stats = Counter()
        for r in group_rows:
            stats.update(k for k in ("form", "title", "end", "filed", "paths", "direct", "amended", "latest",
                         "retained", "linked", "sole", "in_calendar", "latest_retained") if r.get(k))
        docs[group] = dict(docs=len(group_rows), labels=Counter(r["label"] for r in group_rows), observed=stats)
    matches = [r["annual"] for r in records if r["label"] == "unique"]
    pair_counts = {}
    for group in ("all", "unchanged", "qualified", "both_linked", "both_sole", "risk_long", "matched"):
        subset = [r for r in rows if group == "all" or r[group]]
        pair_counts[group] = dict(total=len(subset), **{k: sum(r[k] for r in subset) for k in (
            "none", "one", "both", "both_held", "both_latest", "different_annual")})
    return dict(docs=docs, pairs=pair_counts, distinct=len({m["accession"] for m in matches}),
                distinct_missing=len({r["annual"]["accession"] for r in records if r["label"] == "unique"
                                      and not r["retained"]}))


def report(output=OUTPUT, *, save=False):
    data = packet(output)
    require(pin(data) == PROOF, "Changed quarterly references")
    if save:
        path = output / "risk-references" / (PROOF+".json")
        if not path.exists():
            write_json(path, data)
        require(json.loads(path.read_bytes()) == data, "Different reference receipt")
    return dict(proof=PROOF, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
