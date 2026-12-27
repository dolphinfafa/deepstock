"""Parse declared 2024 cover securities and same-accession SEC exhibit references independently."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import gzip
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit

from scripts.build_sec_event_history import DOCUMENT_NAME, document_url
from scripts.capture_sec_intervening import shown
from scripts.report_us_departure_sample import (
    AREA, GUARDS, KEYS, LEDGER, NATIVE, PINS, RESULTS, ROOT, DataStore, cohort, descriptors, digest, original_text,
    persist, pin, public_key, require,
)

EVIDENCE = "c28c3f22b71e3f87be9c238dde02bf987529afcb265ccb066a249bb4fd3f5748"
PUBLIC = "58c42268c76d2c0be9bd5e2b45ffc3a366d089ef5912f59c39cd9a323df183ab"
COVER = {"tradingsymbol", "securityexchangename", "security12btitle", "notradingsymbolflag",
         "entitycentralindexkey"}
COMMON = re.compile(r"\b(?:common|ordinary|capital stock|depositary)\b", re.I)
OTHER = re.compile(r"\b(?:preferred|preference|warrants?|debt|notes?|units?|rights?|debentures?|bonds?)\b", re.I)
SYMBOL = re.compile(r"[A-Z]{1,6}(?:[.-][A-Z])?")
EXCHANGE = re.compile(r"(?:the )?(?:new york stock exchange(?: llc)?|nyse|nyse american llc"
                      r"|nasdaq(?: (?:global select market|global market|stock market,?(?: llc)?))?)", re.I)


def words(tag):
    return " ".join("".join(tag.itertext()).split())


def parse(html):
    from lxml import etree

    page = etree.HTML(html.encode("utf-8"), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
    require(page is not None, "Empty primary")
    return page


def row_of(node):
    return next(node.iterancestors("tr"), None)


def security(values, info, cik):
    labels = ("tradingsymbol", "securityexchangename", "security12btitle")
    if not all(len(values[k]) == 1 for k in labels) or values["notradingsymbolflag"]:
        return dict(status="mixed_context")
    fields = [values[k][0] for k in labels]
    symbol, exchange, title = map(words, fields)
    result = dict(labels=pin([symbol, exchange, title]), tagged=bool(COMMON.search(title)),
                  common=bool(COMMON.search(title) and not OTHER.search(title)))
    if info != [str(cik).zfill(10)]:
        issue = "issuer"
    elif not all(shown(x) for x in fields):
        issue = "hidden"
    elif row_of(fields[0]) is None or any(row_of(f) is not row_of(fields[0]) for f in fields[1:]):
        issue = "separate_rows"
    elif not result["common"]:
        issue = "other_security"
    elif not SYMBOL.fullmatch(symbol):
        issue = "symbol"
    elif not EXCHANGE.fullmatch(exchange):
        issue = "exchange"
    else:
        issue = "common"
        result["symbol"] = symbol
    return dict(result, status=issue)


def securities(doc, cik):
    contexts = {}
    for node in doc.iter("xbrli:context"):
        issuers = ["".join(x.itertext()).strip() for x in node.iter("xbrli:identifier")]
        key = node.get("id")
        require(key and key not in contexts, "Missing or repeated XBRL context")
        contexts[key] = issuers
    groups = defaultdict(lambda: defaultdict(list))
    declared = set()
    for field in doc.iter("ix:nonnumeric"):
        namespace, _, key = field.get("name", "").lower().partition(":")
        if namespace == "dei" and key in COVER:
            tag = field.get("contextref")
            if key == "entitycentralindexkey":
                if words(field).isdigit():
                    declared.add(int(words(field)))
                continue
            groups[tag][key].append(field)
    rows = [security(group, contexts.get(key, []), cik) for key, group in groups.items() if group["tradingsymbol"]]
    symbols = [r["symbol"] for r in rows if r["status"] == "common"]
    reasons = [r["status"] for r in rows if r["status"] not in {"other_security", "common"}]
    receive = [int(d) for group in contexts.values() for d in group if d.isdigit()]
    safe = (declared == {int(cik)} and set(receive) == {int(cik)} and len(symbols) == len(set(symbols))
            and not reasons)
    return dict(contexts=len(contexts), issuer=pin(sorted(declared)), rows=rows, ambiguous=not safe,
                fields=sum(len(group["tradingsymbol"]) for group in groups.values()),
                symbols=sorted(symbols) if safe else [])


EXHIBIT = re.compile(r"^(?:ex(?:hibit)?\.?\s*[-:]?\s*)?99(?:[.\-]?(\d{1,2}))?(?![.\-]?\d)", re.I)
DOCUMENT = re.compile(r"(?:^|[^0-9])(?:ex(?:hibit)?[_.-]?)?99[_.-]?\d?(?!\d)", re.I)
RELEASE = re.compile(r"\b(?:press|news|media)\s+release\b", re.I)
CONTRACT = re.compile(r"\b(?:agreement|contract|compensation plan)\b", re.I)


def classify_link(base, href):
    """A link is a candidate only within the verified primary directory. Never request a derived filename."""
    source = urlsplit(base)
    try:
        ref = urlsplit(href)
        dest = urlsplit(urljoin(base, href))
    except ValueError:
        return "malformed", None
    if (not href or href.startswith("#") or "\\" in href or any(ord(c) < 32 for c in href)
            or ref.query or any(s in (".", "..") for s in ref.path.split("/"))):
        return "outside", None
    if (dest.netloc != source.netloc or dest.scheme != "https"
            or dest.path.rpartition("/")[0] != source.path.rpartition("/")[0]):
        return "external", None
    name = dest.path.rsplit("/", 1)[-1]
    if source.path == dest.path:
        return "self", None
    if not DOCUMENT_NAME.fullmatch(name):
        return "other_format", None
    return "same", name


def exhibit_number(text):
    mark = EXHIBIT.search(text)
    return None if not mark else mark[1] or "any"


def attachments(doc, base):
    items, flags = defaultdict(list), Counter()
    for tag in doc.iter("a"):
        href = tag.get("href", "").strip()
        if not href or href.startswith("#") or not shown(tag):
            continue
        kind, name = classify_link(base, href)
        tr = row_of(tag)
        label = words(tag)
        context = words(tr) if tr is not None else ""
        text = label + " " + context
        tags = sorted({t for t in (exhibit_number(label), exhibit_number(context)) if t})
        flags[kind] += 1
        if name is None:
            flags["outside_with_99"] += int(bool(tags))
            continue
        targets = {v for a in tr.iter("a") if shown(a) and (v := classify_link(
            base, a.get("href", "").strip())[1])} if tr is not None else {name}
        require(name in targets, "Unbound primary link")
        items[name].append(dict(multiple=len(targets) > 1, source=pin([href, label, context]), tags=tags, release=bool(RELEASE.search(text)),
                                contract=bool(CONTRACT.search(text))))
    matched = {}
    for name, uses in sorted(items.items()):
        numbers = sorted({n for item in uses for n in item["tags"] if n != "any"})
        label = any(item["tags"] for item in uses)
        release = any(item["release"] for item in uses)
        contract = any(item["contract"] for item in uses)
        filename = bool(DOCUMENT.search(name))
        if len(numbers) > 1 or any(v["multiple"] and v["tags"] for v in uses):
            status = "competing"
        elif label:
            status = "label"
        elif filename or release:
            status = "unverified"
        elif contract:
            status = "agreement"
        else:
            status = "other"
        matched[name] = dict(uses=uses, numbers=numbers, release=release, contract=contract,
                             filename=filename, status=status)
    visible = [" ".join(words(tag).split()) for tag in doc.iter("tr") if shown(tag)]
    headings = [pin(x) for x in visible if exhibit_number(x)]
    return dict(flags=flags, documents=matched, printed=headings)


def inventory(root):
    base = root / "artifacts/research/us_sec_event_history"
    selected, keys = cohort(base)
    store = DataStore(root)
    evidence, records, public = [], [], []
    for row in selected:
        acc = row["accession"]
        text, receipt = original_text(base, store, row)
        descriptor = descriptors(row, text, receipt)
        evidence.append(descriptor)
        raw = json.loads(store.verified_path(store.get(receipt[2]), "raw").read_bytes())
        saved = json.loads(gzip.decompress((base / "documents" / acc[:10] / (acc + ".json.gz")).read_bytes()))
        cik, archived, name = receipt[1][:3]
        require(raw["url"] == document_url(archived, acc, name) == saved["url"]
                and datetime.fromisoformat(raw["observed_at"]) == datetime.fromisoformat(saved["observed_at"])
                and datetime.fromisoformat(raw["observed_at"]).utcoffset() is not None and "5.02" in saved["items"], "Different primary")
        doc = parse(raw["body"])
        links = attachments(doc, raw["url"])
        cover = securities(doc, cik)
        prior = public_key(row)
        records.append(dict(filing=prior, version=receipt[2], archive=archived, observed=raw["observed_at"],
                            multiple=descriptor["shared"], items=sorted(saved["items"]), cover=cover, links=links))
        public.append(dict(filing=prior, symbols=cover["symbols"] if not descriptor["shared"] else []))
    require(pin(dict(source=PINS[RESULTS], ledger=PINS[LEDGER], records=evidence, **GUARDS)) == NATIVE
            and pin(dict(host="quantitative", filings=keys, **GUARDS)) == KEYS
            and digest(base / LEDGER) == PINS[LEDGER], "Different retained primary sample")
    return dict(host="quantitative", source=NATIVE, records=records, **GUARDS), dict(
        host="quantitative", source=KEYS, records=public, **GUARDS)


def summarize(rows, public):
    covers = [r["cover"] for r in rows]
    flags = Counter(s["status"] for c in covers for s in c["rows"])
    results = [r["links"]["documents"] for r in rows]
    matches = [v for r in results for v in r.values()]
    supported = [v for v in matches if v["status"] == "label"]
    return dict(filings=len(rows), shared=sum(r["multiple"] for r in rows), fields=sum(c["fields"] for c in covers),
                contexts=flags, classes=Counter(str(len(r["symbols"])) for r in public),
                visible_references=sum(len(v["uses"]) for v in matches), files=len(matches),
                with_links=sum(bool(g) for g in results), groups=Counter(v["status"] for v in matches),
                labelled_files=len(supported), labelled_release=sum(v["release"] for v in supported),
                labelled_events=sum(any(v["status"] == "label" for v in d.values()) for d in results),
                release_events=sum(any(v["status"] == "label" and v["release"] for v in d.values()) for d in results),
                outside=sum(r["links"]["flags"].get("outside_with_99", 0) for r in rows),
                exhibits=sum("9.01" in r["items"] for r in rows),
                no_link_with_99=sum(bool(r["links"]["printed"]) and not r["links"]["documents"] for r in rows))


def report(root=ROOT, *, save=False):
    packet, public = inventory(root)
    require(pin(packet) == EVIDENCE and pin(public) == PUBLIC, "Different SEC attachments or cover symbols")
    if save:
        persist(root / "artifacts/research" / AREA / "exhibit-inventory", packet)
        persist(root / "artifacts/research" / AREA / "public-symbols", public)
    return dict(proof=pin(packet), transfer=pin(public), summary=summarize(packet["records"], public["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=ROOT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
