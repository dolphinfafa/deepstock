"""All other original Item 2.02 attachments. Keep selection, timing and the previous EPS screens fixed."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
import gzip
from hashlib import sha256
import json
import re
from urllib.parse import unquote, urlsplit

from deepstock.data.store import DataStore, write_json
from deepstock.strategies.us.sec_events.rules import html_to_text
from scripts.build_sec_event_history import document_url
from scripts.capture_sec_periodic_pairs import OUTPUT, SOURCE, frozen, pin, receipt
from scripts.report_sec_eps_comparisons import statement
from scripts.report_sec_exhibit_eps import FIRST, PILOT, interpret, scan
from scripts.report_sec_exhibit_pairs import exhibit
from scripts.report_sec_periodic_eps import CHECKS, KINDS, valid_term
from scripts.report_sec_source_pilot import EVENTS, TEXT, phrase_hits, require, select


INVENTORY = "cdad1ecbb21815f9f0a9b82c795af8cfd24886c31c2e364a184f275006b45f20"


def files(root, acc):
    registered = json.loads((root / "receipts" / (acc + ".json")).read_bytes())
    extra = root / "extra" / (acc + ".json")
    supplements = json.loads(extra.read_bytes()) if extra.is_file() else {}
    named = registered["exhibits"]
    require(not (named.keys() & supplements.keys()), "Repeated exhibit name")
    return registered["primary"], {**named, **supplements}


def body(root, event, name, version):
    require(re.fullmatch("[0-9a-f]{64}", version), "Missing attachment version")
    raw = gzip.decompress((root / "raw" / (version + ".json.gz")).read_bytes())
    packet = json.loads(raw)
    require(sha256(raw).hexdigest() == version and packet["http_status"] == 200
            and packet["url"] == document_url(event["cik"], event["accession"], name),
            "Attachment identity changed")
    require(datetime.fromisoformat(packet["observed_at"]) > datetime.fromisoformat(event["acceptance_at"]),
            "Inconsistent capture clock")
    html = packet["body"]
    visible = " ".join(html_to_text(html).split())
    return html, visible, dict(version=version, observed=packet["observed_at"], exhibit=name)


def href_names(raw):
    from lxml import etree

    doc = etree.HTML(raw.encode(), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
    require(doc is not None, "Primary filing unreadable")
    return {unquote(urlsplit(link).path).split("/")[-1] for link in doc.xpath("//a/@href")}


def at_period(cells, kind, form, end):
    return [r for r in cells if (r["kind"], r["form"], r["end"]) == (kind, form, end)]


def disagreement(original, others, kind, form, period):
    """Use the assigned fiscal horizon alone. Consider every candidate, even with no filing fact."""
    start = at_period(original, kind, form, period)
    extra = [c for group in others for c in at_period(group, kind, form, period)]
    if not extra:
        return "selected_only" if start else "neither"
    if len({Decimal(c["signed"]) for c in start + extra}) > 1:
        return "conflict" if start else "other_conflict"
    if not start:
        return "other_single" if len(extra) == 1 else "other_repeated"
    return "both_same"


def recheck(output, row, raw, pair, eps, terms):
    from lxml import etree

    ref = pair["current"]
    require(eps["single"] and ref["form"] == row["form"] and ref["period"] == row["period"]
            and int(ref["cik"]) == int(row["cik"]), "Wrong periodic match")
    chosen = [x for x in row["cells"] if x["form"] == row["form"] and x["end"] == row["period"]]
    durations = {(eps[k]["current"]["start"], eps[k]["current"]["end"]) for k in KINDS}
    spans = [(date.fromisoformat(b) - date.fromisoformat(a)).days + 1 for a, b in sorted(durations)]
    duration = (len(durations) == 1 and all(b == ref["period"] and valid_term(ref["form"], a, b)
                                           for a, b in durations)
                and spans[0] in (range(89, 93) if row["form"] == "10-Q" else (364, 365, 366, 371)))
    content, saved = receipt(output, DataStore(output), ref)
    doc = etree.HTML(content.encode(), parser=etree.HTMLParser(no_network=True, encoding="utf-8"))
    evidence = statement(doc, ref, terms[ref["url"]], eps, "current")
    strict = exhibit(raw, chosen)
    expanded = exhibit(raw, chosen, empty_controls=True)
    return dict(strict=strict, expanded=expanded, duration=duration, spans=spans, positions=pin(chosen),
                periodic=saved["body_sha256"], common=evidence["common"],
                confirmed=bool(duration and evidence["common"] and expanded == "verified"))


def check_event(output, event, pair, eps, selection, before, terms):
    i, acc = selection["n"], event["accession"]
    require(i == pair["index"] == eps["index"] == before["index"]
            and acc == selection["accession"] == before["accession"]
            and event["cik"] == selection["cik"] == before["cik"], "Changed accession")
    version, names = files(PILOT, acc)
    primary, _, primary_ref = body(PILOT, event, event["primary_document"], version)
    links = href_names(primary)
    require(len(names) == selection["exhibits"] and bool(names) == bool(selection["text"])
            and (not names or selection["exhibit"] in names), "Unverified exhibit set")
    papers = []
    for name, identity in sorted(names.items()):
        raw, text, source = body(PILOT, event, name, identity)
        original = name == selection["exhibit"]
        if original:
            require(text == selection["text"] and source == before["source"], "Original selection changed")
        data = scan(raw)
        row = interpret(i, event, pair, eps, data, source)
        if original:
            require(row == before, "Selected table interpretation changed")
        row.update(original=original, html_sha256=sha256(raw.encode()).hexdigest(),
                   words_sha256=sha256(text.encode()).hexdigest(), named_link=name in links,
                   phrases=phrase_hits(text))
        if not original and row["form"] and all(row[x] == "same" for x in KINDS):
            row["check"] = recheck(output, row, raw, pair, eps, terms)
        papers.append(row)
    other = [d for d in papers if not d["original"]]
    require(len(papers) - len(other) == int(bool(names)), "Changed original attachment count")
    combined = {}
    if before["form"]:
        for kind in KINDS:
            combined[kind] = disagreement(before["cells"], [r["cells"] for r in other], kind,
                                           before["form"], before["period"])
    return dict(index=i, cik=event["cik"], accession=acc, primary=primary_ref, reports=papers,
                possible=before["possible"], form=before["form"], joint=combined)


def read(output=OUTPUT):
    events = select(SOURCE / EVENTS)
    prior = json.loads((output / "exhibit-eps" / (FIRST + ".json")).read_bytes())
    packet = json.loads((output / "periodic-eps" / (CHECKS + ".json")).read_bytes())
    inputs = json.loads(gzip.decompress((PILOT / "text-01.json.gz").read_bytes()))
    require(pin(prior) == FIRST and pin(packet) == CHECKS and pin(inputs) == TEXT and prior["terms"] == CHECKS,
            "Changed frozen comparisons")
    records = []
    for event, pair, eps, selected, before in zip(events, frozen(), packet["events"],
                                                   inputs, prior["releases"], strict=True):
        records.append(check_event(output, event, pair, eps, selected, before, packet["terms"]))
    numbers = [len(r["reports"]) for r in records]
    require(len(records) == 200 and sum(numbers) == 263 and numbers.count(0) == 2
            and sum(bool(r["form"]) for r in records) == 183 and sum(bool(r["possible"]) for r in records) == 40,
            "Different results sample")
    return dict(events=records, choice=FIRST, periodic=CHECKS, selection_changed=False, trials_run=0,
                strategy_input_approved=False, historical_delivery_verified=False, holdout_locked=True)


def population(records):
    reports = [r for e in records for r in e["reports"]]
    other = [r for r in reports if not r["original"]]
    matched = [r for r in records if r["form"]]
    previous_words = {r["index"] for r in reports if r["original"] and r["phrases"]}
    other_words = {r["index"] for r in other if r["phrases"]}
    previous_eps = {r["index"] for r in reports if r["original"] and r["form"] and all(r[k] == "same" for k in KINDS)}
    checked = {r["index"] for r in other if "check" in r}
    supported = {r["index"] for r in other if r.get("check", {}).get("confirmed")}
    return dict(events=len(records), issuers=len({r["cik"] for r in records}), papers=len(reports),
                total_other=len(other), others_with_table=sum(bool(r["counted"].get("tables")) for r in other),
                others_with_eps=sum(bool(r["counted"].get("eps_rows")) for r in other),
                others_named=sum(r["named_link"] for r in other), others_dated=sum(bool(r["cells"]) for r in other),
                other_wording=len(other_words), original_wording=len(previous_words),
                wording_only_in_other=len(other_words - previous_words),
                selected_agree=len(previous_eps), other_agree=len(checked), other_confirmed=len(supported),
                other_only=len(checked - previous_eps), confirmed_only_in_other=len(supported - previous_eps),
                disputed={k: Counter(r["joint"][k] for r in matched) for k in KINDS},
                comparisons={k: Counter(r[k] for r in other if r["form"]) for k in KINDS},
                checks=Counter(r["check"]["expanded"] for r in other if "check" in r),
                repeated_html=sum(len(r["reports"]) - len({z["html_sha256"] for z in r["reports"]}) for r in records),
                repeated_text=sum(len(r["reports"]) - len({z["words_sha256"] for z in r["reports"]}) for r in records))


def summarize(packet):
    rows = packet["events"]
    several = [r for r in rows if len(r["reports"]) > 1]
    grouped = {"multiple": several, "single": [r for r in rows if len(r["reports"]) == 1],
               "all": rows, "timely": [r for r in several if r["possible"]],
               "late": [r for r in several if r["form"] and not r["possible"]],
               "unmatched": [r for r in several if not r["form"]]}
    return dict(summary={k: population(v) for k, v in grouped.items()},
                distribution=Counter(len(r["reports"]) for r in rows), proof=pin(packet),
                holdout_locked=True, trials_run=0, selection_changed=False, historical_delivery_verified=False,
                strategy_input_approved=False)


def report(output=OUTPUT, save=False):
    packet = read(output)
    result = summarize(packet)
    require(result["proof"] == INVENTORY, "Other attachments, clocks or table evidence changed")
    if save:
        location = output / "other-exhibits" / (INVENTORY + ".json")
        if not location.exists():
            write_json(location, packet)
        require(pin(json.loads(location.read_bytes())) == INVENTORY, "Different original attachments")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(save=cli.parse_args().save), sort_keys=True))
