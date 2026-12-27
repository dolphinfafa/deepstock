"""Reconcile the eleven SEC pilot candidates using separate observed clocks, citations and subject checks."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import re

from scripts.capture_us_live_amendments import (
    BOUNDARY, DEST, DOCUMENTS, FOLDER, GUARDS, ORIGINALS, TARGET, locked, pin, preserve, queue, require, stored,
)
from scripts.report_us_amendment_references import RECEIPTS, normalized
from scripts.report_us_pilot_originals import REFERENCES, REQUESTS, SELECTION, approved, selection


ORIGINAL_RECEIPTS = "a1b50d5aa4e690a5e72ea1a289610ddc4fe6c3d03145d13c64ff79fe35d877c4"
# Named spans in reviewed Item 5.02 paragraphs only. Offsets use the ordered
# candidate file and normalized Unicode. Text and names stay on the collection host.
PEOPLE = {
    3: [(2194, 3766, 12)],
    4: [(2194, 2475, 15), (2211, 2492, 11), (2224, 2505, 14), (2243, 2524, 15)],
    6: [(2236, 2273, 15)],
}
TOPICS = {
    0: ("results", "quarter"),
    1: ("agreement", "appointment"),
    3: ("resigned",),
    4: ("resigned", "board"),
    5: ("audit", "financial", "statements"),
    6: ("executive", "president", "chief", "officer"),
    8: ("agreement", "closing"),
    9: ("merger", "agreement"),
    10: ("agreement", "closing"),
}


def reviewed_span(left, right, x, y, length, *, person=True):
    require(x >= 0 and y >= 0 and length > 0 and x+length <= len(left) and y+length <= len(right),
            "Missing span")
    a = left[x:x+length]
    b = right[y:y+length]
    require(a == b and (not person or re.fullmatch(r"[A-Z][a-zA-Z'-]+(?: (?:[A-Z][a-zA-Z'-]+|[A-Z]\.)){1,3}", a)),
            "Different reviewed subject")
    return dict(source=x, target=y, characters=length, proof=pin(a))


def topic_spans(text, topic):
    """Witness topic terms in the reviewed body. Exclude signatures and the cover."""
    closing = re.search(r"\bSIGNATURES?\b", text[1900:], re.I)
    end = 1900 + closing.start() if closing else len(text)
    result = {}
    for word in topic:
        found = [1900+m.start() for m in re.finditer(r"\b" + re.escape(word) + r"\b", text[1900:end], re.I)]
        require(found, "Missing reviewed subject term")
        result[word] = found
    return result


def corroborate(index, original, newer, current, amendment, same_item):
    if index == 7:
        require(not same_item and current["items"] == ["2.03"] and amendment["items"] == ["5.02"]
                and current["period"] == amendment["period"], "Changed competing item")
        return dict(subject="different_item", people=[], office=None,
                    original=topic_spans(original, ("debt", "capital")),
                    amendment=topic_spans(newer, TOPICS[6]))
    require(index in TOPICS and same_item, "Missing or unexpected common item")
    names = [reviewed_span(original, newer, *pos) for pos in PEOPLE.get(index, [])]
    office = reviewed_span(original, newer, 2253, 2290, 49, person=False) if index == 6 else None
    if names:
        require(same_item == ["5.02"], "Unexpected personnel item")
    return dict(subject="same_named_subject" if names else "shared_topic", people=names, office=office,
                original=topic_spans(original, TOPICS[index]), amendment=topic_spans(newer, TOPICS[index]))


def comparison(i, pair, cited, first, change, receipts):
    code, key, target = pair["cik"], pair["original"], pair["amendment"]
    require(key == first["accession"] and code == first["cik"] == change["cik"] and target == change["accession"]
            and pair["source"] == first["header"] and cited["key"] == target, "Wrong form or issuer")
    records, primary, intake = receipts
    orig, later = records[key], records[target]
    current = key in cited["choices"]
    date = key in cited["matches"]
    direct = key in cited["hrefs"]
    shared = sorted(set(orig["items"]) & set(later["items"]) - {"7.01", "9.01"})
    same_period = orig["period"] == later["period"]
    require(key in cited["candidates"] and (current or date or same_period), "Outside fixed union")
    body, receipt = stored(DEST, change)
    right = normalized(body)
    require(primary[target] == receipt and pin(right) == cited["text"] and receipt["accession"] == target,
            "Different amendment or reference text")
    result = dict(pair=pin(pair), cik=code, amendment=target, original=key, linked=current, same_period=same_period,
                  cited=date, direct=direct, items=shared, multiple=len(cited["references"]) > 1,
                  header=pair["source"], form=pin(first), changed=pin(change), evidence=pin(receipt))
    if key in intake["sealed"]:
        require(current and date and same_period and shared, "Different excluded case")
        return dict(**result, observed=None, body=None, review=None)
    source, meta = stored(DOCUMENTS, first, original=True)
    require(meta == intake["verified"][key], "Changed receipt")
    left = normalized(source)
    review = corroborate(i, left, right, orig, later, shared)
    return dict(**result, observed=meta["observed"], body=pin(left), review=review)


def count(rows):
    return dict(candidates=len(rows), issuers=len({r["cik"] for r in rows}),
                amendments=len({r["amendment"] for r in rows}), dates=sum(r["cited"] for r in rows),
                same_period=sum(r["same_period"] for r in rows), item=sum(bool(r["items"]) for r in rows),
                directory=sum(r["direct"] for r in rows), sealed=sum(not r["review"] for r in rows),
                topics=Counter(r["review"]["subject"] for r in rows if r["review"]),
                people=sum(len(r["review"]["people"]) for r in rows if r["review"]),
                plural=sum(r["multiple"] for r in rows))


def report(*, save=False):
    case = locked(FOLDER / "original_receipts", ORIGINAL_RECEIPTS)
    require(case["sources"] == [BOUNDARY, REFERENCES, SELECTION, REQUESTS, ORIGINALS],
            "Wrong pilot response archive")
    available = approved(case["candidates"], case["sealed"])
    require([q["accession"] for q in available] == [q["accession"] for q in case["records"]],
            "Missing original or unexpected text")
    intake = dict(verified={x["accession"]: x for x in case["records"]}, sealed=case["sealed"])
    primary = {x["accession"]: x for x in locked(FOLDER / "receipts", RECEIPTS)["records"]}
    archive = locked(FOLDER / "references", REFERENCES)
    links = {v["key"]: v for v in archive["records"]}
    amendments = {x["accession"]: x for x in queue()}
    group = locked(TARGET / "amendments", BOUNDARY)
    selected = selection(archive, group)
    require(pin(selected) == SELECTION and set(TOPICS) | {7} == set(range(len(selected))) - {2},
            "Different review order")
    observed = group["records"], primary, intake
    pairs = [comparison(i, v, links[v["amendment"]], req, amendments[v["amendment"]], observed)
             for i, (v, req) in enumerate(zip(selected, case["candidates"], strict=True))]
    results = dict(all=count(pairs), linked=count([r for r in pairs if r["linked"]]),
                   missing=count([r for r in pairs if not r["linked"]]))
    output = dict(sources=[ORIGINAL_RECEIPTS, REFERENCES, RECEIPTS, BOUNDARY], records=pairs, summary=results, **GUARDS)
    return dict(proof=preserve(FOLDER, "original_pairs", output, save=save), **results, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
