"""Local receipt times of the frozen results-event inputs, with independent archives kept separate."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import gzip
from hashlib import sha256
import json

from deepstock.data.store import DataStore
from deepstock.strategies.us.sec_events import sessions
from scripts.capture_sec_periodic_pairs import BASE, OUTPUT, SOURCE, documents, frozen, manifest, pin, receipt
from scripts.report_sec_filing_day import PROOF, evidence, read_tables
from scripts.report_sec_news_cutoff import (
    COVER, NEWS_HASH, REGISTER as NEWS, Native, check_news_row, hash_json, news_params, report, verified_file,
)
from scripts.report_sec_other_exhibits import EVENTS, INVENTORY, PILOT, body, files, require, select
from scripts.report_sec_periodic_sections import RECEIPTS


def utc(value):
    require(isinstance(value, str) and len(value) >= 19, "Incomplete UTC timestamp")
    stamp = datetime.fromisoformat(value)
    require(stamp.utcoffset() == timedelta(0), "A UTC receipt is required")
    return stamp.astimezone(timezone.utc)


def status(stamp, deadline, after=None):
    if stamp is None:
        return "missing"
    observed = utc(stamp)
    require(deadline.utcoffset() == timedelta(0) and (after is None or utc(after) < observed),
            "Missing UTC deadline or publication later than receipt")
    return "early" if observed < deadline else "equal" if observed == deadline else "later"


def flag(identity, stamp, cutoff, after=None):
    require((identity is None and stamp is None) or (identity and stamp), "Incomplete local observation")
    return [identity, stamp, status(stamp, cutoff, after)]


def summary(rows, fields):
    result = {}
    for label in fields:
        data, seen = [], {}
        for event in rows:
            for version, observed, state in event[label]:
                if version:
                    require(seen.setdefault(version, observed) == observed, "Changing observation for one receipt")
                data.append(state)
        result[label] = dict(uses=len(data), distinct=len(seen), status=Counter(data),
                             dates=sorted({utc(value).date().isoformat() for value in seen.values()}))
    return result


def checks(output=None):
    calendar = evidence(output)
    require(pin(calendar) == PROOF, "Different delivery bounds")
    _, events = read_tables()
    rows = []
    for i, (event, r) in enumerate(zip(events, calendar["records"], strict=True)):
        cut = sessions.decision_cutoff(date.fromisoformat(event["session"])).astimezone(timezone.utc)
        require(int(event["index"]) == r["i"] == i and sessions.is_xnys_session(date.fromisoformat(event["session"])),
                "Unverified original deadline")
        rows.append(dict(i=i, accession=event["accession"], cutoff=cut.isoformat(), joint=r["joint"] is not None,
                         paired=r["eps"], possible=r["possible"]))
    require(len(rows) == 200 and len({r["accession"] for r in rows}) == 200, "Different event sample")
    return rows


def markets(root):
    news = report(root)
    require(news["proof"] == NEWS, "Changed news sample")
    keys = verified_file(root / "public-search.json", COVER)
    reader = Native(root)
    rows = checks()
    path = "/v2/reference/news"
    for r, (i, day, symbols) in zip(rows, keys, strict=True):
        require(i == r["i"], "Reordered article receipts")
        queries, nonempty, uses = [], [], []
        for symbol in symbols:
            args = news_params(symbol, day)
            values = reader.read(path, args, "records")
            key = hash_json([path, args]) + ".json.gz"
            raw = gzip.decompress((reader.folder / key).read_bytes())
            packet = json.loads(raw)
            observed = packet.get("observed_at")
            require(reader.pins[key] == sha256(raw).hexdigest() and packet["records"] == values
                    and utc(packet["requested_at"]) <= utc(observed), "Changed receipt or clock")
            record = flag(reader.pins[key], observed, utc(r["cutoff"]))
            queries.append(record)
            if values:
                nonempty.append(record)
            for article in values:
                require(check_news_row(article, args) <= utc(observed), "News dated after observation")
                uses.append([article["id"], record])
        r["requests"] = queries
        r["nonempty"] = nonempty
        by_key = {}
        for identifier, reading in uses:
            if identifier not in by_key or utc(reading[1]) < utc(by_key[identifier][1]):
                by_key[identifier] = reading
        r["articles"] = [by_key[k] for k in sorted(by_key)]
    reader.check(NEWS_HASH)
    require(sum(len(r["requests"]) for r in rows) == 203 and sum(len(r["articles"]) for r in rows) == 2222,
            "Unverified response coverage")
    return rows


def reports(output):
    pairs = frozen()
    refs, store = {}, DataStore(output)
    for url, src in documents(pairs).items():
        _, refs[url] = receipt(output, store, src)
        require(utc(refs[url]["observed_at"]) > utc(src["accepted"]), "Premature periodic observation")
    proof = manifest(refs)
    require(proof == json.loads((output / "verified.json").read_bytes()) and proof["receipts_sha256"] == RECEIPTS,
            "Changed periodic data")
    return pairs, refs


def attested(event, entry, cutoff):
    require(event["form"] == "8-K", "Require an original 8-K")
    acc = event["accession"]
    accepted = event["acceptance_at"]
    primary, other = files(PILOT, acc)
    _, _, origin = body(PILOT, event, event["primary_document"], primary)
    require(origin == entry["primary"] and len(entry["reports"]) == len(other), "Different primary receipt")
    original = [flag(primary, origin["observed"], cutoff, accepted)]
    chosen, additional = [], []
    pending = dict(other)
    for row in entry["reports"]:
        name = row["source"]["exhibit"]
        require(name in pending, "Duplicate or missing attachment")
        html, text, saved = body(PILOT, event, name, pending.pop(name))
        require(row["source"] == saved and row["html_sha256"] == sha256(html.encode()).hexdigest()
                and row["words_sha256"] == sha256(text.encode()).hexdigest(), "Changed exhibit receipt or text")
        target = chosen if row["original"] else additional
        target.append(flag(saved["version"], saved["observed"], cutoff, accepted))
    require(not pending and len(chosen) == int(bool(other)), "Wrong original attachment count")
    alternate = SOURCE / "documents" / acc[:10] / (acc + ".json.gz")
    require(not alternate.exists(), "Review new independently captured primaries before timing")
    return original, chosen or [flag(None, None, cutoff)], additional


def sec(output):
    entries = json.loads((output / "other-exhibits" / (INVENTORY + ".json")).read_bytes())
    require(pin(entries) == INVENTORY, "Changed exhibit archive")
    rows = checks(output)
    pairs, refs = reports(output)
    events = select(SOURCE / EVENTS)
    versions = set()
    for event, entry, r, pair in zip(events, entries["events"], rows, pairs, strict=True):
        deadline = utc(r["cutoff"])
        require(event["session"] == pair["session"]
                and r["accession"] == event["accession"] == entry["accession"]
                and entry["cik"] == event["cik"] and r["i"] == entry["index"] == pair["index"]
                and deadline == utc(event["decision_cutoff"]), "Different event or cutoff")
        r["primary"], r["chosen"], r["additional"] = attested(event, entry, deadline)
        for key in ("primary", "chosen", "additional"):
            for version, _, _ in r[key]:
                if version:
                    require(version not in versions, "Repeated document version")
                    versions.add(version)
        current = pair["current"]
        prior = pair["candidates"][0] if len(pair["candidates"]) == 1 else None
        for label, item in (("current", current), ("prior", prior)):
            if item:
                require(current and item["cik"] == event["cik"] and item["form"] == current["form"] in ("10-Q", "10-K"),
                        "Different issuer or fiscal source")
                ref = refs[item["url"]]
                r[label] = [flag(ref["version"], ref["observed_at"], deadline, item["accepted"])]
            else:
                r[label] = [flag(None, None, deadline)]
    require(len(versions) == 463, "Unverified source versions")
    return rows


def count(rows, fields):
    sample = {}
    for group in ("all", "possible", "joint", "paired"):
        chosen = [r for r in rows if group == "all" or r[group]]
        sample[group] = dict(events=len(chosen), detail=summary(chosen, fields),
                             timely={key: sum(any(t[2] == "early" for t in r[key]) for r in chosen) for key in fields})
    return dict(bounds=PROOF, identity=pin(rows), sample=sample, strategy_input_approved=False,
                holdout_locked=True, historical_delivery_verified=False, trials_run=0, timing_adjustments=0)


PROOFS = {
    "sec": "55055e2988be721303562ba7b7e3ecf2c90ac6e7a09a989e842243737e592bd6",
    "news": "18e3160ae335f1db94875ad9faa5e838b57831887715c8f610f9747a9b7ac2d2",
}


def verify(archive):
    require(archive in PROOFS, "Select the local source")
    if archive == "news":
        data = count(markets(BASE / "resource-audit-20261225" / "news"), ("requests", "nonempty", "articles"))
    else:
        data = count(sec(OUTPUT), ("primary", "chosen", "additional", "current", "prior"))
    require(pin(data) == PROOFS[archive], "Different local observations")
    return dict(proof=PROOFS[archive], **data)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", choices=sorted(PROOFS))
    print(json.dumps(verify(cli.parse_args().archive), sort_keys=True))
