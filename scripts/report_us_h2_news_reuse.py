"""Relate whole-field wording to publisher and SEC evidence on the licensed host."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from scripts.us_h2_news_fields import AREA, GUARDS, LABELS, PROOF, REQUEST, ROOT, held, load, persist, pin, require
from scripts.us_h2_public_reuse import ANSWERS, KEYS, NATIVE, RECEIPTS, STUDY


RESULT = "6e57af854fb57cdf01af2ec18806591680bc6e76f8ef5bd14c8d4d7368eaac01"


def field_tags(tags, attachments):
    """An attachment at position zero is a document, not a missing match."""
    require(tags and len(tags) == len(set(tags)) and all(
        x in ("section", "primary") or type(x) is int and 0 <= x < len(attachments) for x in tags),
        "Unknown repeated passage location")
    docs = [attachments[i] for i in tags if type(i) is int]
    out = {x for x in tags if type(x) is str}
    if docs:
        out.add("attachment")
    for d in docs:
        out.update(k for k in ("release", "office", "common") if d[k])
    return sorted(out)


def join(keys, mapping, provider, public):
    require(provider["filing"] == keys[0] == public["filing"], "Different filing")
    records = {tuple(k): field_tags(tags, public["exhibits"]) for k, tags in public["hits"]}
    require(len(records) == len(public["hits"]) and set(records) <= {tuple(r) for r in keys[1]},
            "Added or repeated match outside of accession")
    uses = []
    assigned = set()
    for entry in provider["articles"]:
        key = entry["key"]
        match = {}
        for name, row in mapping[key].items():
            require(name in LABELS, "Different field")
            ref = tuple(row["ref"] or [])
            if ref in records:
                assigned.add(ref)
                match[name] = records[ref]
        uses.append(dict(source=key, evidence=match, wire=entry["wire"], clock=entry["at"],
                         multiple=entry["unrelated"], together=entry["status"]["together"],
                         explicit=entry["status"]["explicit"]))
    require(assigned == set(records) and len(uses) == len(mapping), "Unmapped response")
    return dict(key=keys[0], classes=provider["classes"], articles=uses, exhibits=len(public["exhibits"]),
                primary=bool(public["direct"]), secondary=any(d["office"] for d in public["exhibits"]),
                common=any(d["common"] for d in public["exhibits"]))


def summary(rows):
    counts, filings, matches, table = (Counter() for _ in range(4))
    channels = {name: Counter() for name in ("all", "primary", "secondary", "common", "neither")}
    for r in rows:
        public = {k for k in ("primary", "secondary", "common") if r[k]} or {"neither"}
        labels = {"exhibit" if r["exhibits"] else "unattached"}
        tags = set()
        for pair in r["articles"]:
            group = "wire" if pair["wire"] else "other"
            current = {"news", group, pair["clock"]}
            current.update(k for k in ("together", "explicit", "multiple") if pair[k])
            if pair["clock"] == "before":
                current.add("earlier_" + group)
            if pair["together"]:
                current.add("together_" + group)
            repeated = pair["evidence"]
            if repeated:
                current.add("repeat")
                matches.update(repeated.keys())
                matches.update({k for v in repeated.values() for k in v})
                matches.update([group, pair["clock"], "other_ticker" if pair["multiple"] else "same_tickers"])
                matches.update(k for k in ("together", "explicit") if pair[k])
            counts.update(current)
            tags.update(current)
        labels.update(tags)
        table[("exhibit" if r["exhibits"] else "unattached") + "_" +
              ("news" if r["articles"] else "no_article" if r["classes"] else "no_symbol")] += 1
        filings.update(labels)
        for c in public | {"all"}:
            channels[c].update(labels | {"total"})
    return dict(pairs=counts, filings=filings, by_grammar=channels, matches=matches, availability=table)


def inspect(root):
    base = root / "artifacts/research" / AREA / "news"
    questions, mapping, originals = held(root)
    answers = load(base / "answers", ANSWERS)
    require(load(base / "questions", REQUEST) == questions and answers["host"] == "quantitative"
            and answers["questions"] == REQUEST and answers["filings"] == KEYS and answers["exhibits"] == RECEIPTS
            and answers["wording"] == STUDY and answers["native"] == NATIVE, "Unverified public control")
    rows = [join(*args) for args in zip(questions["records"], mapping, originals, answers["records"], strict=True)]
    require(len(rows) == 117 and sum(len(r["articles"]) for r in rows) == 537
            and sum(r["exhibits"] for r in rows) == 67, "Dropped event, article or exhibit")
    return dict(host="server", questions=REQUEST, answers=ANSWERS, source=PROOF, records=rows, **GUARDS)


def report(root=ROOT, *, save=False):
    packet = inspect(root)
    require(pin(packet) == RESULT, "Different whole-field join")
    if save:
        persist(root / "artifacts/research" / AREA / "news" / "reuse", packet)
    return dict(proof=RESULT, counts=summary(packet["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
