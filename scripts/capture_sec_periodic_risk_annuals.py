"""Verify only earlier annual originals named in the frozen quarterly risk register."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
import shutil

from scripts.capture_sec_periodic_pairs import (
    BASE, MAX_BODY_BYTES, OUTPUT, SOURCE, SUBMISSIONS, DataStore, _command_lock, documents, frozen, pin, receipt,
    submissions, write_json,
)
from scripts.capture_sec_spacing_supplement import SUPPLEMENT, acquire, inspect_folder
from scripts.report_sec_periodic_risk_references import GUARDS, PROOF as CITATIONS, earlier, require
from scripts.report_sec_periodic_sections import check_facts, structural


ROOT = BASE / "sec-risk-annuals-20261228"
PREVIOUS = "7ecc890fb87eac42ae5c7334b71ede172fdda3db08b60437b23fe1f000befa96"
QUEUE = "a8be0df1df42d8001100e715f5aed0f2e688b86aa2d51c07ef26af39f022cca6"
STEPS = {1: 1, 2: 2, 3: 101}
PROOFS = {
    1: "c15e9c9f76205a8158c8de4d38c48667f2d12324ccbdecc56c94010e2e4cefbc",
    2: "fe086a95d6261bfb1afbe364b6e5cb6edf7e2b6c27e311e5e1804a5b7e3ec850",
    3: "62fce6d29dedfc6ab86114aa48c01cb6b6d06841353b30bbae94b9d23e029c4e",
}
END = datetime(2026, 12, 28, 9, tzinfo=timezone.utc)


def retained(annuals, original):
    folders = [OUTPUT, OUTPUT / "prior-outlook/notices/periodics", OUTPUT / "prior-outlook/notices/primaries",
               OUTPUT / "prior-outlook/primary", OUTPUT / "linked-annual/supplement", SUPPLEMENT, SUPPLEMENT / "between",
               BASE / "sec-news-20261225", BASE / "us-live-amendments-20261228"]
    summary = []
    accessions = {r["accession"] for r in annuals.values()}
    found = {}
    for base in folders:
        paths = sorted((base / "receipts").glob("*.json"))
        receipts = []
        for path in paths:
            meta = json.loads(path.read_bytes())
            receipts.append([path.stem, pin(meta)])
            if any(value in str(meta) for value in accessions | set(annuals)):
                url = meta.get("url")
                require(base == OUTPUT and url in annuals and url not in found and annuals[url] == original.get(url)
                        and pin(annuals[url]) == path.stem, "Additional archives need separate verification")
                found[url] = pin(meta)
        summary.append([base.relative_to(BASE).as_posix(), receipts])
    require(pin(summary) == PREVIOUS and set(annuals).intersection(original) == set(found) and len(found) == 5
            and not any((SOURCE / "documents" / k[:10] / (k+".json.gz")).exists() for k in accessions),
            "Recheck the inventory for overlapping annual originals")
    return found


def candidate(quarter, ref, calendar, held):
    require(ref["selection"] == pin(quarter) and quarter["form"] == "10-Q", "Wrong quarterly reference")
    if ref["label"] != "unique":
        require(not ref.get("annual"), "Unresolved annual")
        return None
    row = ref["annual"]
    older = earlier(quarter, calendar[quarter["cik"]])
    require(older and row == older[-1] and ref["latest"] and ref["retained"] == (held.get(row["url"]) == row),
            "Wrong or late annual")
    return row


def source_list():
    saved = json.loads((OUTPUT / "risk-references" / (CITATIONS+".json")).read_bytes())
    require(pin(saved) == CITATIONS, "Changed cited annual register")
    pairs = frozen()
    held = documents(pairs)
    calendar = submissions(SOURCE, {r["cik"] for r in held.values()})
    require(pin(calendar) == SUBMISSIONS, "Different SEC calendar")
    quarterly = [q for q in held.values() if q["form"] == "10-Q"]
    linked, annuals = {}, {}
    for q, ref in zip(quarterly, saved["records"], strict=True):
        row = candidate(q, ref, calendar, held)
        if row:
            require(annuals.setdefault(row["url"], row) == row, "Conflicting linked annual")
            linked[q["url"]] = row["url"]
    found = retained(annuals, held)
    pending = set(annuals) - set(found)
    by_event = []
    first = None
    for pair, prior in zip(pairs, saved["pairs"], strict=True):
        require(pin(pair) == prior["source"], "Different event")
        current = pair["current"]
        is_pair = current and pair["candidates"] and current["form"] == "10-Q"
        require(bool(is_pair) == (prior["status"] == "quarterly"), "Quarterly group changed")
        urls = []
        if is_pair:
            comparison, = pair["candidates"]
            urls = [linked.get(q["url"]) for q in (current, comparison)]
            require(prior["both"] == all(urls) and prior["one"] == (urls.count(None) == 1)
                    and (not all(urls) or urls[0] != urls[1]), "Changed annual links")
            if first is None and all(urls):
                first = [u for u in urls if u in pending]
        by_event.append(dict(index=pair["index"], previous=pin(prior), status=prior["status"], annuals=urls))
    require(len(by_event) == 200 and len(linked) == 122 and len({r["accession"] for r in annuals.values()}) ==
            len(annuals) == 106 and len(pending) == STEPS[3] and len(first) == 2, "Different annual source counts")
    ordered = first+sorted(pending-set(first))
    return dict(found=found, annuals=annuals, order=ordered, events=by_event, linked=linked)


def stage_urls(queue, stage):
    require(type(stage) is int and stage in STEPS and pin(queue) == QUEUE, "Unknown stage or selection")
    allowed = queue["order"][:STEPS[stage]]
    require(len(set(allowed)) == STEPS[stage] and not set(allowed).intersection(queue["found"]), "Repeated request")
    return allowed


def files(base, queue, *, collecting=False):
    ordered = [pin(queue["annuals"][u]) for u in queue["order"]]
    present = inspect_folder(base, set(ordered))
    attempted = {p.stem for p in (base / "attempts").glob("*.json")}
    require(present == set(ordered[:len(present)]) and present <= attempted
            and (not collecting or attempted == present), "Unverified request or unordered original")
    return present


def verify(body, ref, row):
    received = datetime.fromisoformat(ref["observed_at"])
    require(row["url"] == ref["url"] and row["form"] == "10-K" and received.utcoffset() is not None
            and received > datetime.fromisoformat(row["accepted"]), "Unexpected receipt or time")
    data = structural(body)
    tag = check_facts(data["facts"], row)
    require(tag in ("single", "multiple_registrants") and data["text"], "Unverified issuer, date or form")
    return dict(identity=tag, facts=pin(data["facts"]), projection=pin(data["text"]), receipt=ref)


def reserve(root, remaining, stamp):
    require(type(remaining) is int and 1 <= remaining <= STEPS[3] and stamp.utcoffset() is not None
            and datetime(2026, 12, 28, 1, tzinfo=timezone.utc) <= stamp < END
            and shutil.disk_usage(root).free > 12*2**30 + remaining*4*MAX_BODY_BYTES,
            "Outside the research window or insufficient space")


def capture(stage, *, authorization, progress=False):
    queue = source_list()
    targets = stage_urls(queue, stage)
    require(os.name == "nt" and authorization == (QUEUE, stage, STEPS[stage]), "Wrong host or authorization")
    with _command_lock(ROOT, "citations") as active:
        require(active, "Earlier annual capture busy")
        present = files(ROOT, queue, collecting=True)
        require(len(present) == (STEPS[stage-1] if stage > 1 else 0), "Verify the preceding annual stage")
        if stage > 1:
            require(pin(inspect(queue, stage-1)) == PROOFS[stage-1], "Earlier proof changed")
        allowed = {pin(queue["annuals"][u]) for u in targets}
        for i, url in enumerate(targets, 1):
            row = queue["annuals"][url]
            key = pin(row)
            if key in present:
                continue
            stamp = datetime.now(timezone.utc)
            reserve(ROOT, len(targets)-i+1, stamp)
            attempt = ROOT / "attempts" / (key+".json")
            require(not attempt.exists(), "Earlier request present")
            write_json(attempt, dict(request=key, position=i, queue=QUEUE, started=stamp.isoformat()))
            body, ref = acquire(ROOT, row, allowed, fetch=True)
            item = verify(body, ref, row)
            require(datetime.fromisoformat(ref["observed_at"]) >= stamp, "Reused unexpected receipt")
            if progress and (i <= 3 or i % 10 == 0 or i == len(targets)):
                print("verified", i, item["identity"], flush=True)
        require(files(ROOT, queue, collecting=True) == allowed, "Incomplete capture")
    return inspect(queue, stage)


def inspect(queue, stage):
    targets = stage_urls(queue, stage)
    allowed = files(ROOT, queue)
    records = {}
    for i, url in enumerate([*targets, *sorted(queue["found"])], 1):
        old = url in queue["found"]
        row = queue["annuals"][url]
        key = pin(row)
        base = OUTPUT if old else ROOT
        require(old or key in allowed, "Missing earlier original")
        body, ref = receipt(base, DataStore(base), row)
        item = verify(body, ref, row)
        if old:
            require(pin(ref) == queue["found"][url], "Different earlier original")
        else:
            stamp = json.loads((base / "attempts" / (key+".json")).read_bytes())
            started = datetime.fromisoformat(stamp["started"])
            require(stamp["queue"] == QUEUE and stamp["position"] == i and stamp["request"] == key
                    and started <= datetime.fromisoformat(ref["observed_at"]) and started < END,
                    "Unverified capture order")
            item["attempt"] = pin(stamp)
        records[url] = dict(item, original=old, selection=key)
    require(len({r["receipt"]["version"] for r in records.values()}) == len(targets)+5,
            "Repeated filing evidence")
    return dict(host="quantitative", inputs=[CITATIONS, PREVIOUS, QUEUE], stage=stage, records=records,
                events=queue["events"], links=queue["linked"], **GUARDS)


def counts(data):
    records = data["records"]
    covered = Counter(sum(u in records for u in r["annuals"]) for r in data["events"] if r["status"] == "quarterly")
    original = [r for r in records.values() if r["original"]]
    received = [r["receipt"]["observed_at"] for r in records.values() if not r["original"]]
    return dict(annuals=len(records), existing=len(original), added=len(received), missing=106-len(records),
                links=sum(v in records for v in data["links"].values()), both=covered[2], one=covered[1],
                neither=covered[0], identity=Counter(r["identity"] for r in records.values()),
                first=min(received), last=max(received))


def report(*, stage, save=False):
    data = inspect(source_list(), stage)
    version = pin(data)
    require(version == PROOFS[stage], "Unexpected annual receipts")
    if save:
        dest = ROOT / "verified" / (version+".json")
        if not dest.exists():
            write_json(dest, data)
        require(json.loads(dest.read_bytes()) == data, "Different annual verification")
    return dict(proof=version, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--stage", type=int, required=True, choices=(1, 2, 3))
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
