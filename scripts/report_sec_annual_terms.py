"""Resolve EPS facts only inside each verified same-accession pair. Preserve the original primary screen."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
from decimal import Decimal
import json
import re

from deepstock.data.store import DataStore, write_json
from scripts.capture_sec_annual_links import document, queue, run
from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin, receipt
from scripts.report_sec_annual_links import INVENTORY, reference
from scripts.report_sec_eps_comparisons import ancestor, body, printed, shown, statement
from scripts.report_sec_periodic_eps import (
    CHECKS, CONCEPTS, GAAP, IX, KINDS, classify_context, expanded, number, per_share, select, unique,
)
from scripts.report_sec_source_pilot import require

RECEIPTS = "7b96962a9f86acb5551e981b07df6253add6bd2f78185de6651c1961f6d915ce"


def secure_tree(content):
    from lxml import etree
    parser = etree.XMLParser(no_network=True, resolve_entities=False, load_dtd=False, recover=False,
                             remove_comments=True)
    root = etree.fromstring(content.encode(), parser)
    require(not root.getroottree().docinfo.doctype, "Unexpected annual document type declaration")
    return root


def pair_facts(primary, attachment, source):
    """Preserve exhibit positions and resolve the references in this primary filing only."""
    contexts = unique(primary, "context")
    units = unique(primary, "unit")
    require(not unique(attachment, "context") and not unique(attachment, "unit"),
            "Competing definition set in the linked annual report")
    facts = []
    for i, node in enumerate(attachment.iter(IX + "nonFraction"), 1):
        ns, name = expanded(node, node.get("name"))
        if name not in CONCEPTS:
            continue
        cid = node.get("contextRef")
        unit = node.get("unitRef")
        require(cid in contexts and unit in units, "Unresolved annual context or unit")
        state, period = classify_context(contexts[cid], source["cik"])
        value = None
        if ns not in GAAP:
            state = "taxonomy"
        elif state == "duration":
            if not per_share(units[unit]):
                state = "wrong_unit"
            else:
                state, value = number(node)
        facts.append(dict(i=i, concept=CONCEPTS[name], id=node.get("id"), context=cid, unit=unit,
                          namespace=ns, state=state, start=period[0] if period else None,
                          end=period[1] if period else None, hidden=any(q.tag == IX + "hidden" for q in node.iterancestors()),
                          decimals=node.get("decimals"), signed=value))
    return facts


def visible(doc, facts):
    """Retain positions and labels separately from agreement of tags. No concept inference from adjacency."""
    tags = list(doc.iter("ix:nonfraction"))
    tables = list(doc.iter("table"))
    positions = []
    for fact in facts:
        if fact["state"] != "parsed":
            continue
        node = tags[fact["i"] - 1]
        kind = fact["concept"]
        require(node.get("id") == fact["id"] and node.get("unitref") == fact["unit"]
                and node.get("contextref") == fact["context"]
                and node.get("name").split(":")[-1].lower() == "earningspershare" + kind,
                "Changed fact position")
        cell, row, table = (ancestor(node, tag) for tag in ("td", "tr", "table"))
        if cell is None or row is None or table is None or not shown(node):
            continue
        label = body(row).lower()
        matches = printed(body(cell)) == Decimal(fact["signed"])
        positions.append(dict(kind=kind, position=fact["i"], start=fact["start"], end=fact["end"],
                              same=matches, table=tables.index(table), row=list(table.iter("tr")).index(row),
                              label=bool(re.search(r"\b" + kind + r"\b", label)), text=pin(label),
                              other_label=any(re.search(r"\b" + k + r"\b", label) for k in KINDS if k != kind)))
    return positions


def detail(url, source, primary, attachment, ends):
    from lxml import etree
    require(reference(source, url) == url and source["form"] == "10-K" and ends[0] == source["period"],
            "Different accession or year")
    doc = etree.HTML(attachment.encode(), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
    tags, images = len(list(doc.iter("ix:nonfraction"))), len(list(doc.iter("img")))
    chunks, length = [], 0
    for value in doc.xpath("//body//text()"):
        if length >= 16000:
            break
        owner = value.getparent()
        if value.is_tail:
            owner = owner.getparent()
        if owner is not None and shown(owner):
            chunks.append(str(value))
            length += len(value)
    title = " ".join(" ".join(chunks).split())[:16000]
    exhibit = bool(re.search(r"\b(?:exhibit|ex[- ]?)\s*13(?:\.1)?\b", title[:500], re.I))
    years = source["period"][:4] in title
    info = dict(tags=tags, images=images, heading=exhibit, printed_year=bool(years))
    if not tags:
        return dict(info, facts=[], visible=[], terms=[])
    require(exhibit and years, "Missing exhibit designation or reporting year")
    facts = pair_facts(secure_tree(primary), secure_tree(attachment), source)
    positions = visible(doc, facts)
    terms = []
    for end in ends:
        table = {k: select(facts, k, "10-K", end) for k in KINDS}
        joint = all(r["state"] == "unique" for r in table.values()) and len({r["start"] for r in table.values()}) == 1
        support = statement(doc, source, facts, {k: {"term": table[k]} for k in KINDS}, "term") if joint else {}
        seen = {}
        for kind, term in table.items():
            seen[kind] = sorted({p["table"] for p in positions if p["same"] and p["kind"] == kind
                                 and p["start"] == term["start"] and p["end"] == end and not p["other_label"]})
        common = sorted(set.intersection(*(set(s) for s in seen.values()))) if joint else []
        terms.append(dict(end=end, selected=table, single_duration=joint, strict=support, joint_positions=common))
    return dict(info, facts=facts, visible=positions, terms=terms)


def read(output=OUTPUT):
    require(run(output)["receipts"] == RECEIPTS, "Unverified supplemental archive")
    sources = queue(output)
    packet = json.loads((output / "periodic-eps" / (CHECKS + ".json")).read_bytes())
    require(pin(packet) == CHECKS, "Changed primary EPS results")
    pairs = frozen()
    group = {s["url"]: k for k, s in sources.items()}
    indices = [p for p in pairs if p["current"] and p["current"]["url"] in group]
    require(len(indices) == 4 and all(len(p["candidates"]) == 1 for p in indices), "Unexpected annual pairs")
    records = []
    store = DataStore(output)
    for pair in indices:
        i, current, previous = pair["index"], pair["current"], pair["candidates"][0]
        event = packet["events"][i]
        require(i == event["index"] and event["form"] == "10-K" and previous["url"] in group
                and current["cik"] == previous["cik"] and previous["accepted"] < current["accepted"],
                "Inconsistent annual issuer pair")
        readings = []
        for row in (previous, current):
            url = group[row["url"]]
            require(sources[url] == row, "Different issuer or accession in register")
            primary, original = receipt(output, store, row)
            attachment, ref = document(output / "linked-annual" / "supplement", url, row)
            ends = [row["period"]]
            if row is current:
                ends.append(previous["period"])
            report = detail(url, row, primary, attachment, ends)
            readings.append(dict(report, document=ref, original=original))
        records.append(dict(index=i, cik=current["cik"], single=event["single"], possible=event["possible"],
                            previous=readings[0], current=readings[1]))
    return dict(records=records, originals=CHECKS, inventory=INVENTORY, receipts=RECEIPTS, trials_run=0,
                historical_delivery_verified=False, strategy_input_approved=False, holdout_locked=True)


BASE_PROOF = "08a4cac860c162146794e4925c0ca41b057e9f2abf890907640d105507002b1b"


def compare_years(original, latest, period):
    if original["state"] != "unique" or latest["state"] != "unique":
        return "unresolved"
    if (original["start"], original["end"]) != (latest["start"], latest["end"]) or original["end"] != period:
        return "different_period"
    return "agree" if Decimal(original["signed"]) == Decimal(latest["signed"]) else "changed"


def transition(doc, end):
    """Read two adjacent year groups and signed adoption columns without inferring a missing basic amount."""
    if not end.endswith("-12-31"):
        return []
    y = int(end[:4])
    desired = [f"year ended december 31, {year}" for year in (y, y - 1)]
    columns = ["as reported", "effect of adoption", "as revised"] * 2
    hits = []
    for t, tab in enumerate(doc.iter("table")):
        text = body(tab).lower()
        if "effect of adoption" not in text or "as revised" not in text or "$" not in text:
            continue
        rows = list(tab.iter("tr"))
        cells = []
        for r in rows:
            printed_cells = [td for td in r.xpath("./th|./td") if body(td)]
            cells.append([body(td).lower() for td in printed_cells] if all(shown(c) for c in printed_cells) else [])
        pairs = [i for i, values in enumerate(cells[:-1])
                 if values == desired and cells[i + 1][1:] == columns and "per share" in cells[i + 1][0]
                 and shown(rows[i]) and shown(rows[i + 1])]
        if len(pairs) != 1:
            continue
        for j, values in enumerate(cells):
            if len(values) != 7 or j < pairs[0] + 2 or not shown(rows[j]):
                continue
            hit = re.fullmatch(r"(basic|diluted) earnings per (?:common )?share", values[0])
            if not hit:
                continue
            amounts = [printed(v) for v in values[1:4]]
            if any(v is None for v in amounts):
                continue
            old, adjustment, new = amounts
            hits.append(dict(table=t, heading=pairs[0], row=j, kind=hit[1], old=str(old),
                             adjustment=str(adjustment), new=str(new), balances=old + adjustment == new))
    return hits


def adoption_note(text):
    return bool(re.search(r"\b(?:Accounting Standards Update\s+\(ASU\)|ASU)\s+2018-12[.]\s+"
                          r"We adopted this ASU with retrospective application, which required revision of\b",
                          " ".join(text.split()), re.I))


def reconciling(row, source, output):
    from lxml import etree
    from scripts.report_sec_exhibit_eps import PILOT
    from scripts.report_sec_other_exhibits import INVENTORY as OTHER, body as attachment
    from scripts.report_sec_source_pilot import EVENTS, select as select_events
    from scripts.capture_sec_periodic_pairs import SOURCE

    index = row["index"]
    end = row["previous"]["terms"][0]["end"]
    supplement = row["current"]["document"]
    raw, proof = document(output / "linked-annual" / "supplement", supplement["url"], source)
    require(proof == supplement, "Changed transition disclosure")
    doc = etree.HTML(raw.encode(), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
    table = transition(doc, end)
    old = row["previous"]["terms"][0]["selected"]
    changed = row["current"]["terms"][1]["selected"]
    events = select_events(SOURCE / EVENTS)
    prior = json.loads((output / "other-exhibits" / (OTHER + ".json")).read_bytes())
    require(pin(prior) == OTHER and prior["events"][index]["cik"] == row["cik"], "Changed linked results event")
    readings = []
    for info in prior["events"][index]["reports"]:
        ref = info["source"]
        _, text, confirmation = attachment(PILOT, events[index], ref["exhibit"], ref["version"])
        require(ref == confirmation, "Different attached 8-K observation")
        for k in KINDS:
            cells = [c for c in info["cells"] if c["end"] == end and c["kind"] == k and c["form"] == "10-K"]
            if not cells:
                continue
            revised = changed[k]["signed"]
            readings.append(dict(kind=k, count=len(cells), version=ref["version"], original=info["original"],
                                 accepted=info["accepted"],
                                 earlier=datetime.fromisoformat(info["accepted"]) < datetime.fromisoformat(source["accepted"]),
                                 agreement=all(Decimal(c["signed"]) == Decimal(revised) for c in cells),
                                 adoption=adoption_note(text)))
    for check in table:
        k = check["kind"]
        check["matches"] = (check["balances"] and Decimal(check["old"]) == Decimal(old[k]["signed"])
                            and Decimal(check["new"]) == Decimal(changed[k]["signed"]))
    return dict(transition=table, results=readings)


def verify(output=OUTPUT):
    original = read(output)
    require(pin(original) == BASE_PROOF, "Different linked terms")
    current = {p["index"]: p["current"] for p in frozen()}
    for row in original["records"]:
        year = row["current"]["terms"]
        earlier = row["previous"]["terms"]
        if not year or not earlier:
            continue
        require(len(year) == 2 and len(earlier) == 1 and year[1]["end"] == earlier[0]["end"],
                "Mismatched fiscal horizons")
        row["prior"] = {k: compare_years(earlier[0]["selected"][k], year[1]["selected"][k], year[1]["end"])
                        for k in KINDS}
        if "changed" in row["prior"].values():
            row["check"] = reconciling(row, current[row["index"]], output)
    return original


def summary(packet):
    rows = packet["records"]
    attachments = [r[key] for r in rows for key in ("current", "previous")]
    with_terms = [r for r in rows if "prior" in r]
    spans = [t for f in attachments for t in f["terms"]]
    facts = [x for f in attachments for x in f["facts"]]
    positions = [x for f in attachments for x in f["visible"]]
    return dict(issuers=len({r["cik"] for r in rows}), attachments=len(attachments),
                reports_with_eps=sum(bool(f["facts"]) for f in attachments),
                no_tags=sum(not f["tags"] for f in attachments), states=Counter(f["state"] for f in facts),
                visible=len(positions), signed_agreement=sum(t["same"] for t in positions),
                years=len(spans), two_terms=sum(t["single_duration"] for t in spans),
                printed_both=sum(bool(t["joint_positions"]) for t in spans),
                labels_both=sum(bool(t["strict"].get("common")) for t in spans),
                pairs=len(with_terms), timing=sum(r["possible"] for r in with_terms),
                single=sum(r["single"] for r in with_terms),
                prior={k: Counter(r["prior"][k] for r in with_terms) for k in KINDS},
                adjustments=sum(t["matches"] for r in rows for t in r.get("check", {}).get("transition", [])),
                earlier_8k=sum(t["earlier"] and t["agreement"] and t["adoption"]
                               for r in rows for t in r.get("check", {}).get("results", [])),
                history_verified=False, holdout_locked=True, strategy_input_approved=False, trials_run=0,
                proof=pin(packet))

VERIFIED = "469e3d32887e9a9c6be55055908b47edf313d2f0f9189dad818113d537f2c88e"


def report(output=OUTPUT, save=False):
    packet = verify(output)
    require(pin(packet) == VERIFIED, "Different verified annual readings")
    if save:
        path = output / "linked-annual" / (VERIFIED + ".json")
        if not path.exists():
            write_json(path, packet)
        require(pin(json.loads(path.read_bytes())) == VERIFIED, "Inconsistent saved annual evidence")
    return summary(packet)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(save=cli.parse_args().save), sort_keys=True))
