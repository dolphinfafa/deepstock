"""Compare literal office and departure vocabulary per field without combining separate sources."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from scripts.report_us_h2_news_coverage import flags as news_flags
from scripts.report_us_h2_news_reuse import LABELS, RESULT, inspect as prior
from scripts.us_h2_literal_context import AREA, GUARDS, LITERAL, ROOT, STUDY, examine, flags, load, persist, pin, require
from scripts.us_h2_news_fields import expand, held, read_all


JOINED = "1c70a3b7abb3272b24723e0d2174da953e77999c6a125417c6745a9bb618dd9e"


def agree(a, b):
    result = set()
    if set(a["roles"]) & set(b["roles"]):
        result.add("role")
    if set(a["words"]) & set(b["words"]):
        result.add("family")
    if len(result) == 2:
        result.add("both")
    for view in ("split", "joined"):
        if set(a[view]["pairs"]) & set(b[view]["pairs"]):
            result.add(view)
            require("both" in result, "Pair not present in source material")
    return sorted(result)


def compare(field, records):
    # Union only after agreement is measured for each individual source document.
    return sorted({label for r in records for label in agree(field, r)})


def match(public, news, usage, originals):
    key = public["filing"]
    other = public["supplemental"]
    orig = public["primary"]
    require(key == news["filing"] == usage["key"] and len(other) == usage["exhibits"]
            and bool(orig["explicit"]) == usage["primary"]
            and any(d["explicit"] for d in other) == usage["secondary"], "Different public attribution")
    entries = []
    for event, check in zip(news["articles"], usage["articles"], strict=True):
        ident = event["key"]
        article = originals[ident]
        require(pin(article) == event["original"] and pin(article["id"]) == check["source"] == ident
                and event["at"] == check["clock"] and event["wire"] == check["wire"]
                and event["unrelated"] == check["multiple"], "Changed article or issuer assignment")
        fields = {}
        for label, old in zip(LABELS, event["fields"], strict=True):
            field = article.get(label) or ""
            require(news_flags(field) == old, "Field classification changed")
            info = examine(field)
            require(bool(info["roles"] and info["words"]) == old["together"]
                    and bool(info["explicit"]) == old["explicit"], "Unverified field")
            fields[label] = dict(words=info, primary=agree(info, orig), supplemental=compare(info, other),
                                 reused=label in check["evidence"])
        entries.append(dict(local=ident, clock=check["clock"], wire=check["wire"], extra=check["multiple"],
                            fields=fields))
    return dict(key=key, classes=usage["classes"], articles=entries, exhibits=len(other),
                issuer=compare(orig, other), primary=bool(orig["explicit"]),
                secondary=any(d["explicit"] for d in other))


def inspect(root):
    base = root / "artifacts/research" / AREA
    public = load(base / "literal", LITERAL)
    require(public["host"] == "quantitative" and public["prior"] == STUDY and
            {**public, **GUARDS} == public, "Changed public inputs")
    usage = load(base / "news" / "reuse", RESULT)
    require(usage == prior(root), "Different prior whole-field matches")
    _, _, records = held(root)
    symbols, queue, received, _ = read_all(root)
    _, original, _ = expand(symbols, queue, received)
    articles = {pin(k): v for k, v in original.items()}
    rows = [match(*source, articles) for source in zip(public["records"], records, usage["records"], strict=True)]
    require(len(rows) == 117 and sum(r["exhibits"] for r in rows) == 67
            and sum(len(r["articles"]) for r in rows) == 537 and len(articles) == 530
            and {v["local"] for r in rows for v in r["articles"]} == articles.keys(), "Changed filing coverage")
    return dict(host="server", prior=RESULT, literal=LITERAL, records=rows, **GUARDS)


def counts(rows):
    details = {k: Counter() for k in LABELS}
    matrix, monitor = Counter(), Counter()
    for r in rows:
        matrix.update(["filings"] + r["issuer"])
        if r["exhibits"]:
            matrix.update(["attached"])
        if r["primary"] and r["secondary"]:
            matrix.update(["both_direct"] + ["direct_" + k for k in r["issuer"]])
        filing = set()
        for entry in r["articles"]:
            for label, item in entry["fields"].items():
                flag = flags(item["words"])
                if item["reused"]:
                    flag.add("reused")
                if "both" in flag:
                    flag.add(entry["clock"])
                    flag.add("wire" if entry["wire"] else "other")
                    flag.add("extra" if entry["extra"] else "same_ticker")
                    flag.update("word_" + w for w in item["words"]["words"])
                    flag.update("role_" + k for k in item["words"]["roles"])
                    for k in ("primary", "supplemental"):
                        flag.update(k + "_" + v for v in item[k])
                    filing.update(flag)
                details[label].update(flag)
        monitor.update(filing)
    return dict(issuer=matrix, articles=details, filings_with_both=monitor)


def report(root=ROOT, *, save=False):
    packet = inspect(root)
    require(pin(packet) == JOINED, "Different field and source comparison")
    if save:
        persist(root / "artifacts/research" / AREA / "news" / "literal", packet)
    return dict(proof=JOINED, counts=counts(packet["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
