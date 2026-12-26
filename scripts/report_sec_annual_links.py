"""Locate the separately filed annual report on the same SEC accession as each retained primary."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import re
from urllib.parse import urlsplit

from deepstock.data.store import DataStore, write_json
from scripts.build_sec_event_history import DOCUMENT_NAME, document_url
from scripts.capture_sec_periodic_pairs import OUTPUT, documents, frozen, manifest, pin, receipt
from scripts.report_sec_periodic_eps import CHECKS, KINDS, select
from scripts.report_sec_periodic_sections import RECEIPTS
from scripts.report_sec_source_pilot import require

TITLE = re.compile(r"\bannual\s+report\b", re.I)
NUMBER = re.compile(r"^(?:exhibit\s*(?:no[.]?\s*)?)?13(?:[.]0?1|[.])?(?:\s|$|[*+])", re.I)
FILENAME = re.compile(r"(?:exh?(?:ibit)?[._-]?13(?:[^0-9]|$)|annual[._-]?report)", re.I)


def reference(base, raw):
    """Allow only an exact document path in this filing. No redirects, query strings or traversal."""
    path = raw.split("#", 1)[0]
    if not path:
        return
    name = path.rsplit("/", 1)[-1]
    if not DOCUMENT_NAME.fullmatch(name) or not name.endswith((".htm", ".html")) or ".." in name:
        return
    expected = document_url(base["cik"], base["accession"], name)
    if path in (name, "./" + name, expected, urlsplit(expected).path) and expected != base["url"]:
        return expected


def row_text(link):
    row = next(link.iterancestors("tr"), None)
    if row is None:
        return "", ""
    content = [" ".join("".join(cell.itertext()).split()) for cell in row if cell.tag in ("td", "th")]
    return next((c for c in content if c), ""), " ".join(v for v in content if v)


def evidence(raw, source):
    from lxml import etree

    doc = etree.HTML(raw.encode(), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
    require(doc is not None, "Unreadable filing")
    records = {}
    for tag in doc.iter("a"):
        href = tag.get("href", "")
        if not href or href.startswith("#"):
            continue
        target = reference(source, href)
        name = href.split("#", 1)[0].rsplit("/", 1)[-1]
        first, full = row_text(tag)
        words = " ".join("".join(tag.itertext()).split())
        explicit = bool(NUMBER.match(first))
        annual = bool(TITLE.search(full) or TITLE.search(words))
        hint = bool(FILENAME.search(name))
        if not (explicit or annual or hint):
            continue
        note = [pin(href), pin(words), pin(full), explicit, annual, hint]
        key = target or "other-" + pin(href)
        entry = records.setdefault(key, dict(same=bool(target), link=[], accepted=False))
        entry["link"].append(note)
        if explicit and annual and target and source["form"] == "10-K" and not re.search(
                r"incorporated\s+by\s+reference\s+to|previously\s+filed", full, re.I):
            entry["accepted"] = True
    return records


def inventory(output=OUTPUT):
    sources = documents(frozen())
    store = DataStore(output)
    packet = json.loads((output / "periodic-eps" / (CHECKS + ".json")).read_bytes())
    require(pin(packet) == CHECKS, "Wrong original EPS scope")
    refs, rows = {}, {}
    for url, source in sources.items():
        raw, refs[url] = receipt(output, store, source)
        links = evidence(raw, source)
        selected = sorted(path for path, data in links.items() if data["accepted"])
        current = {k: select(packet["terms"][url], k, source["form"], source["period"])["state"] for k in KINDS}
        rows[url] = dict(source=source, links=links, primary=current,
                         attachment=selected[0] if len(selected) == 1 else None, alternatives=len(selected))
    require(len(rows) == 364 and manifest(refs)["receipts_sha256"] == RECEIPTS,
            "Different discovery archive")
    return dict(register=rows, primary=RECEIPTS, original=CHECKS, selection_changed=False,
                holdout_locked=True, strategy_input_approved=False, trials_run=0)


def describe(packet):
    distribution = {}
    for form in ("10-K", "10-Q"):
        rows = [r for r in packet["register"].values() if r["source"]["form"] == form]
        matches = [r for r in rows if r["attachment"]]
        uncertain = [r for r in rows if not r["attachment"] and any(
            v["same"] and any(n[3] or n[5] for n in v["link"]) for v in r["links"].values())]
        distribution[form] = dict(total=len(rows), any_wording_or_hint=sum(bool(r["links"]) for r in rows),
                                  same_directory=sum(any(v["same"] for v in r["links"].values()) for r in rows),
                                  multiple=sum(r["alternatives"] > 1 for r in rows), matches=len(matches),
                                  outside=sum(any(not v["same"] for v in r["links"].values()) for r in rows),
                                  uncertain=len(uncertain), issuers=len({r["source"]["cik"] for r in matches}),
                                  dates=Counter(r["source"]["filed"][:4] for r in matches),
                                  primary={k: Counter(r["primary"][k] for r in matches) for k in KINDS})
    return dict(distribution, proof=pin(packet), strategy_input_approved=False, trials_run=0, holdout_locked=True)


INVENTORY = "6cdaa312a3262a3bd23f259f32dbc41dd0ba9713486af840ccccca52f97fb9a1"
URLS = "061304299eba2c72d18bfe962d7633d9dd0c5b1252897c5f78fa35b71b74ab9a"


def selected(packet):
    require(pin(packet) == INVENTORY, "Changed annual-link evidence")
    targets = {r["attachment"]: r["source"] for r in packet["register"].values() if r["attachment"]}
    require(len(targets) == 8 and pin(sorted(targets)) == URLS and all(
        s["form"] == "10-K" and "2023-01-01" <= s["filed"] <= "2024-12-31" and reference(s, t) == t
        for t, s in targets.items()), "Wrong annual attachment set")
    return targets


def report(output=OUTPUT, save=False):
    packet = inventory(output)
    selected(packet)
    path = output / "linked-annual" / (INVENTORY + ".json")
    if save:
        if not path.exists():
            write_json(path, packet)
        require(pin(json.loads(path.read_bytes())) == INVENTORY, "Changed link summary")
    return describe(packet)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(save=cli.parse_args().save), sort_keys=True))
