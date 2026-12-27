"""Check whole metadata fields against archival SEC documents on the collection host."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json

from scripts.report_us_departure_passages import contained, validate
from scripts.report_us_departure_sample import NATIVE, source
from scripts.report_us_h2_exhibit_language import BASE, RECEIPTS, STUDY, all_files, displayed, read
from scripts.us_h2_news_fields import AREA, GUARDS, KEYS, MINIMUM, REQUEST, ROOT, load, normalize, persist, pin, require


ANSWERS = "c5233c97deb348c41c0875baf8e1c38a7cd3b5c19dbbe8fff69a39a86f27a60a"


def found(accession, queries, section, full, documents):
    """Keep each match document-specific, even when documents have the same label."""
    for pair in queries:
        validate(pair)
    require(queries == sorted(queries) and len(queries) == len({tuple(x) for x in queries}),
            "Changed request order or duplicate query")
    hits = defaultdict(list)
    require(section and full and all(documents), "Missing primary or exhibit")
    for tag, text in [("section", section), ("primary", full), *enumerate(documents)]:
        for match in contained(accession, text, queries):
            hits[match].append(tag)
    return [[list(k), hits[k]] for k in sorted(hits)]


def replay(*, progress=False):
    request = load(BASE / AREA / "news" / "questions", REQUEST)
    native, public, texts = source(ROOT, include_text=True)
    originals = read()
    require(pin(native) == NATIVE and pin(public) == KEYS and pin(originals) == STUDY
            and request["host"] == "server" and request["keys"] == KEYS and request["minimum"] == MINIMUM
            and {**request, **GUARDS} == request and set(request) == {"host", "keys", "minimum", "records", *GUARDS}
            and len(request["records"]) == 117 and [v[0] for v in request["records"]] == public["filings"],
            "Changed source accession or query type")
    ledger, files = all_files()
    require(pin(ledger) == RECEIPTS and len(files) == 67, "Different attached documents")
    exhibits = defaultdict(dict)
    for html, entry in files:
        i = entry["request"]["i"]
        exhibits[i][entry["evidence"]] = normalize(displayed(html))
    rows = []
    for i, ((key, refs), study, original) in enumerate(zip(request["records"], originals["records"],
                                                           native["records"], strict=True)):
        accession = key[1]
        section, full = texts[accession]
        docs = study["attachments"]
        require(original["filing"] == key == study["filing"] and pin(section) == original["section"]
                and pin(full) == original["body"] and exhibits[i].keys() == docs.keys(), "Different filing or text")
        ids = sorted(docs)
        matches = found(accession, refs, section, full, [exhibits[i][tag] for tag in ids])
        rows.append(dict(filing=key, hits=matches, direct=study["primary"]["explicit"],
                         exhibits=[dict(office=docs[tag]["visible"]["explicit"], release=docs[tag]["release"],
                                        common=docs[tag]["office"]) for tag in ids]))
        if progress and (i + 1) % 20 == 0:
            print("verified", i + 1, flush=True)
    return dict(host="quantitative", questions=REQUEST, filings=KEYS, exhibits=RECEIPTS, wording=STUDY,
                native=NATIVE, records=rows, **GUARDS)


def count(rows):
    channels = Counter()
    for r in rows:
        for _, tags in r["hits"]:
            channels.update("attachment" if type(x) is int else x for x in tags)
    return dict(filings=len(rows), documents=sum(len(r["exhibits"]) for r in rows),
                with_match=sum(bool(r["hits"]) for r in rows), hits=sum(len(r["hits"]) for r in rows),
                channels=channels)


def report(*, save=False, progress=False):
    packet = replay(progress=progress)
    require(pin(packet) == ANSWERS, "Different archived wording")
    if save:
        persist(BASE / AREA / "news" / "answers", packet)
    return dict(proof=ANSWERS, counts=count(packet["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
