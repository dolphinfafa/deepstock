"""Verify subsequent Item 5.02 filings only through the development cutoff and preserve censoring."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta
import gzip
from hashlib import sha256
import json

from scripts.report_sec_departure_context import ACCESSION, check_identity, parse_items, rules
from scripts.us_h2_expression_dates import (
    APPOINT, APPOINTMENT, AREA, BASE, DataStore, GUARDS, MENTIONS, POSITIONS, PROOF as DATES, ROLES, ROOT, SOURCE,
    SUCCESSION, checked_section, cohort, edges, expressions, load, original_text, parse, persist, pin, relation, require,
    scope, submission,
)


END = date(2024, 12, 31)
DAYS = 90
PROOF = "ebd2636910c92346e159c247ef942de87c4a1814d9fddd8fbd71d9bb5c43093f"


def later(archive, issuer, reference, first):
    require(date(2023, 12, 1) <= first <= END and int(archive["cik"]) == issuer, "Invalid development reference")
    stop = min(END, first + timedelta(days=DAYS))
    eligible = {}
    for row in archive["rows"]:
        if row["form"] not in ("8-K", "8-K/A") or not first.isoformat() <= row["filing_date"] <= stop.isoformat():
            continue
        if row["accession"] == reference or "5.02" not in parse_items(row["items_raw"])[0]:
            continue
        accession = row["accession"]
        distance = (date.fromisoformat(row["filing_date"])-first).days
        require(int(row["cik"]) == issuer and ACCESSION.fullmatch(accession)
                and accession not in eligible and 0 <= distance <= DAYS, "Invalid or repeated follow-up")
        eligible[accession] = distance, row
    return (stop-first).days, sorted(eligible.values(), key=lambda v: (v[0], v[1]["accession"]))


def read_filing(base, store, row):
    key = row["accession"]
    require(ACCESSION.fullmatch(key) and row["form"] == "8-K" and
            "2023-12-01" <= row["filing_date"] <= END.isoformat(), "Invalid follow-up document")
    path = base / "documents" / key[:10] / (key+".json.gz")
    if not path.is_file():
        return None
    raw = gzip.decompress(path.read_bytes())
    saved = json.loads(raw)
    identity = check_identity(base, row, saved)
    version = saved["capture_version"]
    entry = store.get(version)
    require(entry["id"] == version and entry["provider"] == entry["contract"]["provider"] == "SEC"
            and entry["origin"] == "provider_response" and entry["contract"]["endpoint"] == "filing-primary-document",
            "Unverified original filing")
    wire = json.loads(store.verified_path(entry, "raw").read_bytes())
    require(wire["http_status"] == 200 and wire["url"] == saved["url"]
            and datetime.fromisoformat(wire["observed_at"]) == datetime.fromisoformat(saved["observed_at"])
            and rules.html_to_text(wire["body"]) == saved["text"], "Different original response")
    stamp = pin([key, identity, version, entry["raw_sha256"], sha256(raw).hexdigest()])
    return rules.item_section(saved["text"], "5.02"), stamp, identity[0] != identity[1]


def office(section, targets, role, filed):
    patterns = rules.ROLE[role]
    dates = set(targets)
    mentions = []
    for x, y in edges(section):
        clause = section[x:y]
        if not patterns.search(clause):
            continue
        matched = set()
        for m in MENTIONS.finditer(clause):
            _, v = parse(m)
            if v in dates:
                matched.add(v)
        direct = [e for e in expressions(clause) if e[0] == role]
        paired = any(patterns.search(m[0]) for m in APPOINTMENT.finditer(clause))
        mentions.append(dict(direct=bool(direct), past=any(e[5] == "past_or_perfect" for e in direct),
                             future=any(e[5] == "future" for e in direct),
                             appoint=bool(APPOINT.search(clause)), paired=paired,
                             succession=bool(SUCCESSION.search(clause)), same_date=bool(matched)))
    flags = {k: any(v[k] for v in mentions) for k in
             ("direct", "past", "future", "appoint", "paired", "succession", "same_date")}
    return dict(mentioned=bool(mentions), timing=sorted(relation(filed, v) for v in dates),
                **flags)


def reference_dates(anchors, section, prior):
    actual, positions = scope(section, anchors)
    result = {}
    for k in ROLES:
        previous = prior["scope"]["section"][k]
        require(len(actual[k]) == len(previous) and all(all(saved[f] == flag for f, flag in seen.items())
                for seen, saved in zip(actual[k], previous, strict=True)), "Original timing changed")
        result[k] = {v for dates in positions[k] for v in dates}
    return result


def inspect(*, progress=False):
    previous = load(BASE / AREA / "quote-dates", DATES)
    quotes = load(BASE / AREA / "quote-offsets", POSITIONS)
    sources, keys = cohort(SOURCE)
    store = DataStore(ROOT)
    output, cache = [], {}
    for i, (source, key, row, original) in enumerate(zip(sources, keys, previous["records"], quotes["records"],
                                                       strict=True), 1):
        issuer, acc, first = int(key[0]), key[1], date.fromisoformat(key[2])
        require(key == row["filing"] == original["filing"], "Wrong H2 index")
        main, _ = original_text(SOURCE, store, source)
        section = checked_section(main, source)
        sub = submission(SOURCE, issuer, acc)
        require(pin([section, main]) == original["original"] and row["source"] == pin(sub), "Changed prior event")
        targets = reference_dates((first, date.fromisoformat(sub[3])), section, row)
        archive = json.loads((SOURCE / "submissions" / f"{issuer}.json").read_bytes())
        days, records = later(archive, issuer, acc, first)
        followups = []
        for age, item in records:
            accession = item["accession"]
            filed = date.fromisoformat(item["filing_date"])
            event = dict(id=pin([issuer, accession]), accession=pin(accession), source=pin(item),
                         days=age, amendment=item["form"] == "8-K/A")
            if age == 0 or event["amendment"]:
                event["status"] = "metadata"
            else:
                if (issuer, accession) not in cache:
                    cache[issuer, accession] = read_filing(SOURCE, store, item)
                saved = cache[issuer, accession]
                if saved is None:
                    event["status"] = "missing"
                else:
                    text, stamp, shared = saved
                    event.update(status="read" if text else "no_section", source_document=stamp, shared=shared,
                                 explicit_reference=bool(acc in text or acc.replace("-", "") in text),
                                 role={k: office(text, targets[k], k, filed) for k in ROLES})
            followups.append(event)
        output.append(dict(filing=key, days=days, later=followups, dated={k: len(v) for k, v in targets.items()},
                           outside={k: sum(v > first + timedelta(days=days) for v in ordered)
                                    for k, ordered in targets.items()},
                           original={k: bool(row["scope"]["section"][k]) for k in ROLES}))
        if progress and i % 30 == 0:
            print("verified", i, flush=True)
    require(len(output) == 117 and len({k[0] for k in keys}) == 92, "Changed base population")
    return dict(host="quantitative", inputs=[DATES, POSITIONS], followup_days=DAYS, end=END.isoformat(),
                records=output, **GUARDS)


def matching(row):
    return [v for v in row["later"] if not v["amendment"] and v["days"] > 0]


def population(rows):
    events = [v for row in rows for v in matching(row)]
    counts = Counter(filings=len(rows), full=sum(row["days"] == DAYS for row in rows),
                     with_later=sum(bool(matching(r)) for r in rows), uses=len(events),
                     distinct=len({v["accession"] for v in events}), issuer_pairs=len({v["id"] for v in events}))
    for row in rows:
        for e in row["later"]:
            if e["days"] == 0:
                counts["same_day_amendment" if e["amendment"] else "same_day"] += 1
            elif e["amendment"]:
                counts["amendment"] += 1
            else:
                counts[e["status"]] += 1
                counts["shared"] += e.get("shared", False)
                counts["explicit_reference"] += e.get("explicit_reference", False)
    return counts


def roles(rows, key):
    total = Counter()
    for row in rows:
        seen = set()
        for event in matching(row):
            if event["status"] != "read":
                continue
            item = event["role"][key]
            seen.update(k for k, flag in item.items() if flag is True)
            seen.update("document_"+v for v in item["timing"])
            if item["mentioned"]:
                seen.update("office_"+v for v in item["timing"])
        total.update(seen)
    return total


def counts(data):
    rows = data["records"]
    answer = {"all": population(rows)}
    for role in ROLES:
        for label in ("original", "dated"):
            group = [row for row in rows if row[label][role]]
            answer[role+"_"+label] = dict(coverage=population(group), evidence=roles(group, role),
                                           outside=sum(r["outside"][role] for r in group))
    return answer


def report(*, save=False):
    data = inspect()
    require(pin(data) == PROOF, "Changed subsequent disclosure")
    if save:
        persist(BASE / AREA / "later-evidence", data)
    return dict(proof=PROOF, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
