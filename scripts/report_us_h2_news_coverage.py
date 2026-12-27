"""Read the stored ordinary news on the licensed host at each original filing's exact boundaries."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
from urllib.parse import urlsplit

from scripts.capture_us_h2_exhibits import CLOCKS
from scripts.capture_us_h2_news import (
    AREA, END, GUARDS, ORDER, PUBLIC, ROOT, START, load, news_params, persist, pin, read_all, receipt, require,
)
from scripts.report_sec_partner_coverage import WIRE
from scripts.report_us_h2_exhibit_language import phrases


NATIVE = "4e4e6a69c6a763cb8fe0d30fd86be4d710488af35aac25aff0142d39c7075b82"
PROOF = "05287fc0c14bbd1d4251b64ff975761074889e42e06d7fd17be202da3acee572"


def expand(records, queue, received):
    """A window merged for transport never extends an original interval."""
    assignments, all_rows, urls = {}, {}, defaultdict(set)
    for job in queue:
        ticker = job["params"]["ticker"]
        batch = received[pin(job)]
        require(batch["params"] == job["params"], "Different symbol or interval")
        keys = []
        for index in job["uses"]:
            row = records[index]
            require(ticker in row["symbols"] and (index, ticker) not in assignments,
                    "Duplicate or changed ticker assignment")
            original = news_params(ticker, row["filing"][2])
            require(job["params"][START] <= original[START] < original[END] <= job["params"][END],
                    "Incomplete union of original intervals")
            assignments[index, ticker] = []
            keys.append((index, original))
        unique = set()
        for article in batch["results"]:
            key = article["id"]
            require(key not in unique, "Repeated article ID in one response")
            unique.add(key)
            require(article == all_rows.setdefault(key, article) and ticker in article["tickers"],
                    "Conflicting article with the same ID")
            urls[article["article_url"]].add(key)
            hits = [i for i, p in keys if p[START] <= article["published_utc"] < p[END]]
            require(hits, "Article outside original search windows")
            for i in hits:
                assignments[i, ticker].append(key)
    require(set(assignments) == {(i, sym) for i, r in enumerate(records) for sym in r["symbols"]},
            "Lost original ticker")
    return assignments, all_rows, urls


def flags(text):
    """Do not join fields across a title boundary or between articles."""
    words = phrases(text)
    return dict(office=bool(words["roles"]), departure=words["departure"],
                together=bool(words["roles"] and words["departure"]), explicit=bool(words["explicit"]),
                appointment=words["appointment"], planned=words["planned"], board=words["board"],
                linked_name=words["named"])


def lag(published, accepted):
    publication = datetime.fromisoformat(published.replace("Z", "+00:00"))
    received = datetime.fromisoformat(accepted)
    require(publication.utcoffset() is not None and received.utcoffset() is not None, "Missing time zone")
    seconds = (publication - received).total_seconds()
    return ("before" if seconds < 0 else "after" if seconds > 0 else "equal"), seconds


def review(article, tickers, accepted):
    require(tickers and tickers <= set(article["tickers"]), "Article missing the original ticker")
    url = urlsplit(article["article_url"])
    require(url.hostname and url.scheme in ("http", "https"), "Missing publisher domain")
    publisher = article["publisher"]["name"]
    wire = publisher == WIRE and url.hostname == "www.globenewswire.com"
    require((publisher == WIRE) == (url.hostname == "www.globenewswire.com"), "Ambiguous wire category")
    title = article["title"]
    description = article.get("description") or ""
    require(bool(title) and type(title) is type(description) is str, "Missing article title")
    fields = [flags(title), flags(description)]
    same = {k: any(f[k] for f in fields) for k in fields[0]}
    same["split"] = same["office"] and same["departure"] and not same["together"]
    relation, seconds = lag(article["published_utc"], accepted)
    return dict(key=pin(article["id"]), original=pin(article), address=pin(article["article_url"]),
                publisher=publisher, host=url.hostname, wire=wire, no_description=not description,
                at=relation, delta=seconds, used=sorted(tickers), all_tickers=len(set(article["tickers"])),
                unrelated=bool(set(article["tickers"]) - tickers), fields=fields, status=same)


def per_filing(records, stamps, mapping, originals):
    results = []
    for i, (r, clock) in enumerate(zip(records, stamps, strict=True)):
        require(r["filing"] == clock["filing"], "Different original filing")
        linked = defaultdict(set)
        for symbol in r["symbols"]:
            for key in mapping[i, symbol]:
                linked[key].add(symbol)
        articles = [review(originals[k], value, clock["accepted"]) for k, value in sorted(linked.items())]
        results.append(dict(filing=r["filing"], classes=len(r["symbols"]), articles=articles,
                            uses=sum(len(mapping[i, t]) for t in r["symbols"])))
    return results


def inspect(root):
    base = root / "artifacts/research" / AREA
    registered = load(base / "news" / "receipts", NATIVE)
    symbols, queue, received, size = read_all(root)
    require(receipt(queue, received, size) == registered and registered["order"] == ORDER,
            "Different ordinary news receipts")
    times = load(base / "public-acceptance", CLOCKS)
    require(times["public"] == PUBLIC and times["host"] == "quantitative", "Unbound acceptance clocks")
    links, articles, urls = expand(symbols, queue, received)
    results = per_filing(symbols, times["records"], links, articles)
    totals = dict(queries=len(queue), uses=len(links), entries=sum(len(b["results"]) for b in received.values()),
                  use_entries=sum(len(v) for v in links.values()), nonempty=sum(bool(v) for v in links.values()),
                  distinct=len(articles), urls=len(urls), repeated_urls=sum(len(v) > 1 for v in urls.values()),
                  ids=sum(len(r["articles"]) for r in results))
    return dict(host="server", source=NATIVE, symbols=PUBLIC, clocks=CLOCKS, counts=totals, records=results, **GUARDS)


def counts(results):
    articles = [entry for r in results for entry in r["articles"]]
    flags = Counter()
    linked_files = Counter()
    windows = Counter()
    split = Counter()
    per_field = {"title": Counter(), "description": Counter()}
    subjects = Counter()
    for r in results:
        keys = set()
        evidence = r["articles"]
        windows["no_symbol" if not r["classes"] else "no_article" if not evidence else "article"] += 1
        for entry in evidence:
            state = entry["status"]
            marked = {k for k, v in state.items() if v} | {"any", entry["at"]}
            for label, field in zip(per_field, entry["fields"], strict=True):
                per_field[label].update(k for k, v in field.items() if v)
            if state["together"]:
                subjects.update(["multi_ticker" if entry["unrelated"] else "no_other_ticker",
                                 "wire" if entry["wire"] else "other", entry["at"]])
            if entry["wire"]:
                marked.add("wire")
            if not entry["unrelated"]:
                marked.add("no_other_symbol")
            if entry["no_description"]:
                marked.add("no_description")
            if entry["at"] == "before":
                marked.update("earlier_" + k for k in list(marked))
            flags.update(marked)
            keys.update(marked)
            for k, v in state.items():
                if v:
                    split[("wire_" if entry["wire"] else "other_") + k] += 1
        linked_files.update(keys)
    return dict(events=len(results), type=windows, hits=flags, filings=linked_files, word_sources=split,
                by_field=per_field, together=subjects,
                publishers=Counter(v["publisher"] for v in articles), classes=Counter(str(v["classes"]) for v in results))


def report(root=ROOT, *, save=False):
    packet = inspect(root)
    require(pin(packet) == PROOF, "Different ordinary news coverage")
    if save:
        persist(root / "artifacts/research" / AREA / "news" / "coverage", packet)
    return dict(proof=pin(packet), transport=packet["counts"], observations=counts(packet["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
