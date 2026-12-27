"""Build per-accession whole-field comparison requests using only the existing local news archive."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from scripts.report_us_departure_extracts import MINIMUM, fingerprint, normalize
from scripts.report_us_departure_sample import KEYS
from scripts.report_us_h2_news_coverage import (
    AREA, GUARDS, PROOF, ROOT, expand, inspect, load, persist, pin, read_all, require,
)

REQUEST = "fc1ef7b6168ea925a76e6675da9ecb4bd6745f181b0ad95f78cf51c6aa42d166"
LABELS = ("title", "description")


def projection(data, raw):
    """Separate per-article references from the deduplicated, public-key-only request."""
    requests, local = [], []
    for row in data:
        key = row["filing"]
        lookup = {}
        references = set()
        for item in row["articles"]:
            code = item["key"]
            article = raw[code]
            require(code == pin(article["id"]) and item["original"] == pin(article) and code not in lookup,
                    "Changed original field source")
            fields = {}
            for label in LABELS:
                clean = normalize(article.get(label) or "")
                ref = fingerprint(key[1], "support", clean)
                if ref:
                    references.add(tuple(ref))
                fields[label] = dict(ref=ref, state="available" if ref else "short" if clean else "empty")
            lookup[code] = fields
        local.append(lookup)
        requests.append([key, [list(q) for q in sorted(references)]])
    return requests, local


def held(root):
    base = root / "artifacts/research" / AREA
    packet = load(base / "news" / "coverage", PROOF)
    require(packet == inspect(root), "Different verified coverage")
    symbols, queue, received, _ = read_all(root)
    _, articles, _ = expand(symbols, queue, received)
    keyed = {pin(k): v for k, v in articles.items()}
    requests, local = projection(packet["records"], keyed)
    keys = load(base / "public", KEYS)["filings"]
    require(len(keyed) == len(articles) == 530 and {k for r in local for k in r} == keyed.keys()
            and len(requests) == 117 and [r[0] for r in requests] == keys, "Changed input or filing coverage")
    return dict(host="server", keys=KEYS, minimum=MINIMUM, records=requests, **GUARDS), local, packet["records"]


def count(request, local):
    totals = {k: Counter(pair[k]["state"] for r in local for pair in r.values()) for k in LABELS}
    return dict(pairs=sum(map(len, local)), queries=sum(len(r[1]) for r in request["records"]),
                filings=sum(bool(r[1]) for r in request["records"]), by_field=totals)


def report(root=ROOT, *, save=False):
    request, local, _ = held(root)
    require(pin(request) == REQUEST, "Different set of whole-field checks")
    if save:
        persist(root / "artifacts/research" / AREA / "news" / "questions", request)
    return dict(proof=REQUEST, counts=count(request, local), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
