"""Replay reviewed primary references from a closed SEC amendment set. Never assign or update a parent."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import html
import json
import re
from urllib.parse import urlsplit

from deepstock.strategies.us.sec_events.rules import html_to_text
from scripts.capture_us_live_amendments import (
    BOUNDARY, DEST, FOLDER, GUARDS, LIST, TARGET, locked, parse_utc, pin, preserve, queue, require, sessions, stored,
)

RECEIPTS = "2f2f71946368d683f0c928873c1d0842265e59073b7def5e396ef5ce0f8b0e76"
START = "2026-12-04"
STOP = "2026-12-23"
WHEN = re.compile(r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
                  r"\s+\d\d?(?:st|nd|rd|th)?\s*,\s*20\d\d\b", re.I)
FORM = re.compile(r"\b(?:Form\s*)?8\s*-\s*K\b(?!\s*/\s*A)", re.I)
VERB = re.compile(r"\b(?:filed|reported|reporting|dated)\b", re.I)
URL = re.compile(r"/archives/edgar/data/(\d+)/(\d{18})/([A-Za-z0-9_./-]+)", re.I)

# Reviewed zero-based character offsets for form, verb and date in the normalized
# primary. The receipt and queue determine the order. These are finite annotations,
# not a rule for automatic parent selection or for new arrivals.
CLAUSES = (
    (2426, 2400, 2346), (2340, 2314, 2284), (3084, 3093, 3102), (2487, 2461, 2433),
    (2253, 2262, 2315), (2806, 2815, 2880), (2125, 2117, 2137), (2178, 2187, 2285),
    (2081, 2147, 2156), (2053, 2101, 2159), (2318, 2292, 2230), (2594, 2568, 2508),
    (2829, 2838, 2847), (2978, 2987, 3048), (2246, 2279, 2332), (2165, 2174, 2227),
    (2160, 2203, 2212), (2261, 2235, 2162), (2222, 2265, 2274), (2267, 2276, 2285),
    (2576, 2585, 2609), (2538, 2547, 2605), (2638, 2647, 2756), (2322, 2331, 2394),
    (2186, 2195, 2248), (2185, 2194, 2254), (2158, 2132, 2065), (2926, 2935, 2944),
    (2403, 2390, 2327), (2326, 2335, 2344), (2290, 2264, 2190), (2930, 2966, 2995),
    (2582, 2556, 2497), (2178, 2236, 2266), (2291, 2300, 2397), (2215, 2224, 2289),
    (2280, 2272, 2215), (2177, 2151, 2189), (2834, 2858, 2916), (2593, 2602, 2655),
    (2455, 2464, 2470), (2325, 2334, 2340), (2700, 2709, 2807), (2326, 2300, 2233),
    (2243, 2264, 2322),
)
EXTRA = {
    15: (2165, 2174, 2253),  # one plural sentence, two original filings
    22: (2829, 2838, 2875),  # two enumerated forms with separate dates
}
RELATED = {
    19: (2428, 2434, 2456),  # prior amendment
    20: (2330, 2365, 2505),  # first amendment described as Form 8-K
    31: (2930, 2939, 2945),  # dated, with a separate explicit filing date
}


def normalized(body):
    return re.sub(r"\s+", " ", html_to_text(body)).translate(str.maketrans({
        "\u2011": "-", "\u2013": "-", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    }))


def stamp(raw):
    value = re.sub(r"(?<=\d)(st|nd|rd|th)\b", "", re.sub(r"\s*,\s*", ", ", raw), flags=re.I)
    return datetime.strptime(value, "%B %d, %Y").date()


def annotation(text, offsets, *, amendment=False):
    a, b, c = offsets
    require(min(offsets) >= 0 and max(offsets) - min(offsets) <= 218, "Outside reviewed clause")
    pattern = re.compile(r"\b8-K/A\b", re.I) if amendment else FORM
    form, verb, when = pattern.match(text, a), VERB.match(text, b), WHEN.match(text, c)
    require(form and verb and when, "Changed form, verb or date")
    start = min(offsets)
    end = max(form.end(), verb.end(), when.end())
    clause = text[start:end]
    order = "before" if c < b < a else "after" if c > max(a, b) else "other"
    word, day = verb[0].lower(), stamp(when[0])
    require(order in ("before", "after"), "Unreviewed order")
    if word == "filed" and order == "before":
        require(text[max(0, c-3):c].lower() == "on " and not list(WHEN.finditer(text[when.end():end])),
                "Unclear introductory date")
    elif word == "filed":
        require(text[max(0, c-3):c].lower() == "on ", "No filing preposition")
        if re.search(WHEN, text[verb.end():c]):
            require("two Current Reports on " in text[max(0, a-28):a] and ", and on " in clause,
                    "More than one date following filed")
    return dict(offsets=list(offsets), verb=word, day=day.isoformat(), business=sessions.is_edgar_business_day(day),
                order=order, clause=pin(clause), context=pin(text[max(0, start-120):end+185]))


def archive_links(body, filers, key):
    """Extract only SEC accession paths. No navigation. A link can point to an exhibit."""
    output = Counter()
    for target in re.findall(r'\bhref\s*=\s*["\x27]([^"\x27]+)["\x27]', html.unescape(body), re.I):
        url = urlsplit(target)
        if url.scheme not in ("http", "https") or url.netloc.lower() not in ("www.sec.gov", "sec.gov"):
            continue
        hit = URL.fullmatch(url.path)
        if not hit or int(hit[1]) not in filers or ".." in hit[3]:
            continue
        k = hit[2]
        accession = k[:10] + "-" + k[10:12] + "-" + k[12:]
        if accession != key:
            output[accession] += 1
    return dict(output)


def compare(ref, current, originals):
    """Return date and other evidence independently. Do not turn a match into a link."""
    day = ref["day"]
    eligible = ref["verb"] == "filed"
    matched = sorted(k for k, r in originals.items() if r["filed"] == day) if eligible else []
    return dict(**ref, explicit=eligible, at_period=day == current["period"], prior_to_period=day < current["period"],
                in_window=START <= day <= STOP, matches=matched, same_period=[k for k in matched
                                                                   if originals[k]["period"] == current["period"]])


def review(i, row, meta, header, link, records):
    body, receipt = stored(DEST, row)
    key, cik = row["accession"], row["cik"]
    require(receipt == meta and receipt["accession"] == key == link["key"] and cik == link["cik"]
            and header["form"] == "8-K/A" and header["filed"] == row["filed"] and cik in header["filers"],
            "Wrong primary, original header or CIK")
    originals = {k: r for k, r in records.items() if r["form"] == "8-K" and cik in r["filers"]
                 and parse_utc(r["accepted"]) <= parse_utc(header["accepted"])}
    require(sorted(originals) == link["candidates"] and set(link["at_link"]) <= originals.keys(),
            "Changed issuer history")
    text = normalized(body)
    refs = [annotation(text, CLAUSES[i])]
    if i in EXTRA:
        refs.append(annotation(text, EXTRA[i]))
    other = [annotation(text, RELATED[i], amendment=i == 19)] if i in RELATED else []
    detail = [compare(r, header, originals) for r in refs]
    require(all(r["day"] <= row["filed"] for r in detail), "Future original reference")
    identifiers = archive_links(body, set(header["filers"]), key)
    matches = sorted({k for r in detail for k in r["matches"]})
    return dict(key=key, cik=cik, header=row["header"], receipt=pin(meta), text=pin(text),
                link=pin(link), period=header["period"], filed=header["filed"], choices=link["at_link"],
                candidates=link["candidates"], references=detail, other=other, hrefs=identifiers, matches=matches,
                confirmed_id=sorted(set(link["at_link"]) & identifiers.keys()),
                confirmed_date=sorted(set(link["at_link"]) & set(matches)),
                overlap=sorted(set(link["overlap"]) & set(matches)),
                same_period=sorted(set(link["same_period"]) & set(matches)))


def count(rows):
    refs = [r for v in rows for r in v["references"]]
    explicit = [r for r in refs if r["explicit"]]
    observed = [r for r in explicit if r["in_window"]]
    return dict(documents=len(rows), issuers=len({v["cik"] for v in rows}), verbs=Counter(r["verb"] for r in refs),
                explicit=sum(any(r["explicit"] for r in v["references"]) for v in rows),
                plural=sum(len(v["references"]) > 1 for v in rows), filing_dates=len(explicit),
                same_period=sum(r["at_period"] for r in explicit), before_period=sum(r["prior_to_period"] for r in explicit),
                closed=sum(not r["business"] for r in explicit), inside=len(observed),
                in_documents=sum(any(r["in_window"] and r["explicit"] for r in v["references"]) for v in rows),
                same_day=Counter(str(len(r["matches"])) for r in observed), other_dates=sum(len(v["other"]) for v in rows),
                with_hrefs=sum(bool(v["hrefs"]) for v in rows), matched_id=sum(bool(v["confirmed_id"]) for v in rows),
                matched_day=sum(bool(v["confirmed_date"]) for v in rows),
                both=sum(bool(set(v["confirmed_id"]) & set(v["confirmed_date"])) for v in rows),
                either=sum(bool(v["confirmed_id"] or v["confirmed_date"]) for v in rows),
                overlap=sum(len(v["overlap"]) for v in rows), same_period_matches=sum(len(v["same_period"]) for v in rows))


def report(*, save=False):
    group = locked(TARGET / "amendments", BOUNDARY)
    archive = locked(FOLDER / "receipts", RECEIPTS)
    links = {r["key"]: r for r in group["links"]}
    rows = queue()
    require(archive["sources"] == [BOUNDARY, LIST] and len(links) == len(rows) == len(CLAUSES),
            "Changed queue or annotation set")
    headers = group["records"]
    records = [review(i, row, meta, headers[row["accession"]], links[row["accession"]], headers)
               for i, (row, meta) in enumerate(zip(rows, archive["records"], strict=True))]
    summary = dict(linked=count([r for r in records if r["choices"]]),
                   unresolved=count([r for r in records if not r["choices"]]), total=count(records))
    output = dict(sources=[BOUNDARY, LIST, RECEIPTS], records=records, summary=summary, **GUARDS)
    return dict(proof=preserve(FOLDER, "references", output, save=save), **summary, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
