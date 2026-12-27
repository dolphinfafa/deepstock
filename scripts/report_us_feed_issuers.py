"""Reconcile original SEC header filers, feed windows, index rows and event parties without inferring tickers."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from scripts.report_sec_pilot_delivery import (
    DEFAULT_ROOT, PILOT, DataStore, parse_utc, pin, require, sec_edgar, snapshot, unpack, verified,
)
from scripts.report_sec_results_delivery import classify
from scripts.report_us_feed_polls import closed, parse, read
from scripts.report_us_feed_redundancy import EVENT_TIMES, FEED, GUARDS, PARTIES, TARGET, locked, preserve

LOSSES = "0d786afa06fa855ebac4f19337312d98294728bbe3bd1b7d567f95ada074ee6d"


def authorities(root):
    with closing(sqlite3.connect(":memory:")) as db:
        snapshot(root, db)
        original = defaultdict(list)
        for code, cik, role, source in db.execute(
                "SELECT accession,cik,role,source FROM sec_filing_party ORDER BY accession,cik"):
            require(role == "filer" and source in ("daily_index", "feed", "header"), "Unexpected party role")
            original[code].append([cik, source])
        events = defaultdict(list)
        for row in db.execute("SELECT accession,cik,event_type,items FROM sec_event ORDER BY accession,cik"):
            events[row[0]].append(list(row[1:]))
    return original, events


def daily_index(channels, forms, store):
    """Check the actual first index version per accession, keeping additional feed arrivals distinct."""
    batches = defaultdict(dict)
    for (code, channel), (stamp, version) in channels.items():
        if channel == "daily_index":
            batches[version][code] = stamp
    require(len(batches) == 14, "Different daily index coverage")
    found, proofs = {}, {}
    for version, group in sorted(batches.items()):
        meta = store.get(version)
        data = json.loads(store.verified_path(meta, "raw").read_bytes())
        require(meta["provider"] == meta["contract"]["provider"] == "SEC"
                and meta["origin"] == "provider_response", "Different index origin")
        checks = unpack(data, meta["contract"]["endpoint"], "daily_index")
        index = defaultdict(list)
        for r in sec_edgar.parse_daily_form_index(data["body"])["rows"]:
            if r["accession"] in group:
                require(r["form"] == forms[r["accession"]][0] and r["cik"] > 0, "Wrong index entry")
                index[r["accession"]].append(r["cik"])
        for code, stamp in group.items():
            require((code, forms[code][0]) in checks and index[code] and code not in found
                    and parse_utc(stamp) == parse_utc(data["observed_at"]), "Unlinked index or clock")
            found[code] = sorted(index[code])
        proofs[version] = [meta["raw_sha256"], pin(index)]
    return found, proofs


def overlap(before, after):
    """A literal ordered match. A shifted suffix alone cannot prove that any issuer withdrew."""
    require(len(before) == len(after) == 100 and len(set(before)) == len(set(after)) == 100,
            "Unexpected size or repeated feed tuple")
    matches = [k for k in range(1, 100) if before[:k] == after[-k:]]
    if len(matches) != 1:
        return None
    keep = matches[0]
    if set(before[keep:]).intersection(after) or set(after[:-keep]).intersection(before):
        return None
    return keep


def boundary(before, after, code):
    older = [[n, row[2]] for n, row in enumerate(before) if row[0] == code]
    newer = [[n, row[2]] for n, row in enumerate(after) if row[0] == code]
    require(older and newer and {v for _, v in older} != {v for _, v in newer}, "No membership change")
    keep = overlap(before, after)
    explained = keep is not None and [[i + 100 - keep, v] for i, v in older if i < keep] == newer
    return dict(before=older, after=newer, retained=keep, edge=explained)


def shifts(rows, feed, edges, store):
    polls = {feed["attempts"][i][0]: n for n, i in enumerate(feed["success"])}
    cache = {}

    def sequence(n):
        require(0 <= n < len(polls), "Missing adjoining successful receipt")
        if n not in cache:
            i = feed["success"][n]
            attempt = feed["attempts"][i]
            body, sha = read(rows[i], store)
            require(sha == attempt[5] and rows[i]["poll_id"] == attempt[0]
                    and rows[i]["capture_version"] == attempt[6], "Wrong response proof")
            entries = parse(rows[i], body)
            cache[n] = [(x["accession"], x["form"], x["cik"], x["link"]) for x in entries]
        return cache[n]

    results = {}
    for code, record in sorted(edges.items()):
        history = record["parties"]
        if len(history) == 1:
            continue
        group = []
        for left, right in zip(history, history[1:]):
            n = polls[right[0]]
            require(polls[left[1]] + 1 == n, "Not adjacent successful feed rows")
            facts = boundary(sequence(n-1), sequence(n), code)
            for key, values in (("before", left[2]), ("after", right[2])):
                require(sorted([c, 1] for _, c in facts[key]) == values, "Feed membership differs from query")
            proofs = [feed["attempts"][feed["success"][k]][5] for k in (n-1, n)]
            group.append(dict(change=facts, at=n, versions=proofs,
                              between=feed["success"][n] - feed["success"][n-1] - 1))
        results[code] = group
    return results


def compare(header, observed):
    require(len(header) == len(set(header)) and header and all(type(k) is int and k > 0 for k in header),
            "Invalid header registrants")
    if observed is None:
        return "absent"
    if len(set(observed)) != len(observed):
        return "duplicate"
    left, right = set(header), set(observed)
    if left == right:
        return "exact"
    if left > right:
        return "missing"
    return "extra" if left < right else "different"


def review_one(header, note, record, index, edge, parties, case, events):
    filers = header["filer_ciks"]
    saved = [c for c, _ in parties]
    linked = [c for c, _, _ in events]
    first = [c for c, total in edge["parties"][0][2]] if edge else None
    last = [c for c, total in edge["parties"][-1][2]] if edge else None
    require(note["source"] == ("daily_only" if edge is None else "daily_first" if record["first"] == "daily_index"
                               else "feed") and bool(index) == ("daily_index" in record["observed"]),
            "Channel mismatch")
    output = dict(filers=filers, saved=saved, sources=sorted({s for _, s in parties}), index=index,
                  header=note["header"], channel=note["source"], sample=note["sample"], linked=linked,
                  evidence=header["capture_raw_sha256"], first=first, last=last,
                  checks=dict(first=compare(filers, first), last=compare(filers, last),
                              any_feed=compare(filers, edge["ciks"] if edge else None),
                              index=compare(filers, index), database=compare(filers, saved)))
    if case:
        require(case["reason"] == note["sample"] and bool(events) == (note["header"] == "stored"),
                "Unlinked case or replay entered live data")
        prior = classify(case, header, [(k, items) for _, k, items in events])
        tags = [i for i in ("2.02", "5.02") if i in header["items"]]
        require(tags == note["tags"] and prior["links"] == len(linked), "Original item attribution changed")
        output.update(kind=prior["kind"], tags=tags, event=compare(filers, linked or None))
    else:
        require(note["sample"] is None and not events, "Stored case outside pilot")
    return output


def group(rows):
    return dict(filings=len(rows), joint=sum(len(r["filers"]) > 1 for r in rows),
                header_links=sum(len(r["filers"]) for r in rows), events=sum(len(r["linked"]) for r in rows),
                sources=Counter("+".join(r["sources"]) for r in rows),
                links=Counter(r.get("event", "out") for r in rows),
                checks={k: Counter(r["checks"][k] for r in rows)
                        for k in ("first", "last", "any_feed", "index", "database")})


def totals(observations, updates):
    rows = list(observations.values())
    sample = [r for r in rows if r["sample"] == "included"]
    require(len(rows) == 3155 and len(sample) == 1274, "Different filing census")
    result = dict(all=group(rows), sample=group(sample),
                  joint=group([r for r in sample if len(r["filers"]) > 1]),
                  daily=group([r for r in rows if r["channel"] == "daily_only"]))
    for k in ("replay", "stored", "unparsed"):
        result[k] = group([r for r in rows if r["header"] == k])
    for k in ("2.02", "5.02"):
        result[k] = group([r for r in sample if k in r["tags"]])
    result["both"] = group([r for r in sample if len(r["tags"]) == 2])
    events = [x for group_ in updates.values() for x in group_]
    result["changes"] = dict(filings=len(updates), transitions=len(events), failed_between=sum(x["between"] for x in events),
                             unaccounted=sum(not x["change"]["edge"] for x in events),
                             lengths=Counter(str(x["change"]["retained"]) for x in events),
                             affected_sample=sum(observations[k]["sample"] == "included" for k in updates))
    return result


def report(root=DEFAULT_ROOT, *, save=False, progress=False):
    feed = locked(TARGET / "polls", FEED)
    evidence = locked(TARGET / "parties", PARTIES)
    losses = locked(TARGET / "losses", LOSSES)
    rows, sources, forms = closed(root)
    findings, days, cases, headers, _ = verified(root, progress=progress)
    require(findings["evidence"] == EVENT_TIMES and findings["pilot"] == PILOT and days == losses["sessions"]
            and forms.keys() == headers.keys() == losses["observations"].keys()
            and losses["sources"][-2:] == [PARTIES, EVENT_TIMES], "Changed pilot or timing evidence")
    store = DataStore()
    parties, events = authorities(root)
    index, proofs = daily_index(sources, forms, store)
    updates = shifts(rows, feed, evidence["edges"], store)
    require(forms.keys() == parties.keys() and cases.keys() <= forms.keys() and events.keys() <= cases.keys(),
            "Changed party or event link")
    records = {c: review_one(headers[c], losses["observations"][c], feed["discoveries"][c], index.get(c),
                             evidence["edges"].get(c), parties[c], cases.get(c), events.get(c, []))
               for c in sorted(forms)}
    counts = totals(records, updates)
    data = dict(sources=[PILOT, FEED, PARTIES, LOSSES], index=proofs, transitions=updates,
                observations=records, summary=counts, **GUARDS)
    proof = preserve(TARGET, "issuers", data, save=save)
    return dict(proof=proof, **counts, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
