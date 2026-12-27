"""Identify dated pairs from every original 8-K attachment without reading any periodic report or prior selection."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal
import json

from deepstock.data.store import write_json
from deepstock.strategies.us.sec_events import sessions
from scripts.capture_sec_periodic_pairs import OUTPUT, SOURCE, pin
from scripts.report_sec_exhibit_eps import PILOT, scan
from scripts.report_sec_exhibit_pairs import exhibit
from scripts.report_sec_other_exhibits import body, files, href_names
from scripts.report_sec_source_pilot import EVENTS, SAMPLE, require, select

FORMS = ("10-Q", "10-K")
KINDS = ("basic", "diluted")


def token(raw):
    value = Decimal(raw)
    require(value.is_finite(), "Non-finite EPS")
    return pin(format(value.normalize(), "f") if value else "0")


def positions(all_cells, end):
    cells = [c for c in all_cells if c["end"] == end]
    by_kind = {k: [c for c in cells if c["kind"] == k] for k in KINDS}
    if any(len({token(c["signed"]) for c in group}) > 1 for group in by_kind.values()):
        return "conflict", []
    if any(len(group) > 1 for group in by_kind.values()):
        return "repeated", []
    if any(not group for group in by_kind.values()):
        return "incomplete", []
    left, right = pair = [by_kind[k][0] for k in KINDS]
    if left["version"] != right["version"]:
        return "multiple_documents", []
    if (left["table"] != right["table"] or left["column"] != right["column"]
            or left["row"] == right["row"]):
        return "positions", []
    return "located", pair


def previous(cells, now, main):
    day = date.fromisoformat(now)
    earlier = {r["end"] for r in cells if 350 <= (day - date.fromisoformat(r["end"])).days <= 380}
    if len(earlier) != 1:
        return "multiple_dates" if earlier else "no_date", []
    reason, prior = positions(cells, next(iter(earlier)))
    if not prior:
        return reason, []
    if any(any(a[k] != b[k] for k in ("version", "kind", "table", "row", "label_sha"))
           for a, b in zip(main, prior, strict=True)):
        return "different_rows", []
    a, b = main[0]["column"]
    c, d = prior[0]["column"]
    if not (0 <= a < b and 0 <= c < d and (a >= d or b <= c)):
        return "overlap", []
    return "located", prior


def redacted(cells):
    return [{**{k: v for k, v in row.items() if k != "signed"}, "amount": token(row["signed"])} for row in cells]


def verify(raw, pair):
    return [exhibit(raw, pair), exhibit(raw, pair, empty_controls=True)]


def horizon(candidates, bodies, form, accepted):
    cells = [c for c in candidates if c["form"] == form]
    result = dict(cells=len(cells), current="absent", earlier="unavailable", main=[], prior=[],
                  current_check=[], prior_check=[], strict=False, paired=False)
    if not cells:
        return result
    latest = max(r["end"] for r in cells)
    result["end"] = latest
    lag = (accepted - date.fromisoformat(latest)).days
    result["lag_days"] = lag
    if lag <= 0:
        result["current"] = "future_or_equal"
        return result
    reason, main = positions(cells, latest)
    result["current"] = reason
    if not main:
        return result
    raw = bodies[main[0]["version"]]
    strict, empty = verify(raw, main)
    result.update(current_check=[strict, empty], main=redacted(main))
    if "verified" not in (strict, empty):
        result["current"] = "reader"
        return result
    result["current"] = "verified"
    result["earlier"], prior = previous(cells, latest, main)
    if not prior:
        return result
    before, second = verify(raw, prior)
    direct = strict == before == "verified"
    together = direct or empty == second == "verified"
    result.update(earlier="verified" if together else "reader", prior=redacted(prior),
                  prior_check=[before, second], strict=direct, paired=together)
    return result


def read_event(i, event):
    acc, accepted = event["accession"], datetime.fromisoformat(event["acceptance_at"])
    require(event["form"] == "8-K" and accepted.utcoffset() == timedelta(0), "Unknown form or time")
    day = accepted.astimezone(sessions.NEW_YORK).date()
    primary, names = files(PILOT, acc)
    raw, _, header = body(PILOT, event, event["primary_document"], primary)
    links = href_names(raw)
    docs, bodies, cells = {}, {}, []
    for name, version in sorted(names.items()):
        require(version not in bodies and version != primary, "Repeated document")
        html, _, receipt = body(PILOT, event, name, version)
        observations = scan(html)
        group = [dict(c, version=version) for c in observations["cells"]]
        require(all(c["form"] in FORMS and c["kind"] in KINDS for c in group), "Unknown reported concept")
        docs[version] = dict(source=pin(receipt), linked=name in links, locations=pin(group),
                             cells=len(group), tables=observations["counts"].get("tables", 0))
        bodies[version] = html
        cells.extend(group)
    checks = {k: horizon(cells, bodies, k, day) for k in FORMS}
    return dict(i=i, accession=acc, cik=event["cik"], acceptance=accepted.isoformat(), primary=pin(header),
                documents=docs, checks=checks)


def isolate(*, progress=False):
    rows = []
    for i, event in enumerate(select(SOURCE / EVENTS)):
        rows.append(read_event(i, event))
        if progress and i % 50 == 49:
            print(json.dumps(dict(checked=i + 1)), flush=True)
    papers = [v for r in rows for v in r["documents"]]
    require(len(rows) == len({r["accession"] for r in rows}) == 200 and len(papers) == len(set(papers)) == 263
            and sum(not r["documents"] for r in rows) == 2, "Different attachment inventory")
    return dict(events=rows, original=SAMPLE, periodic_inputs=False, historical_delivery_verified=False,
                strategy_input_approved=False, trials_run=0, holdout_locked=True)


def summarize(packet):
    rows = packet["events"]
    sample = {}
    for form in FORMS:
        views = [r["checks"][form] for r in rows]
        sample[form] = dict(current=Counter(v["current"] for v in views), prior=Counter(v["earlier"] for v in views),
                            cells=sum(v["cells"] for v in views), paired=sum(v["paired"] for v in views),
                            strict=sum(v["strict"] for v in views))
    coverage = {}
    for field in ("cells", "current", "paired", "strict"):
        def has(r):
            return r[field] == "verified" if field == "current" else bool(r[field])
        coverage[field] = Counter("+".join(k for k in FORMS if has(r["checks"][k])) or "none" for r in rows)
    return dict(proof=pin(packet), durations=sample, coverage=coverage, events=len(rows),
                linked=sum(s["linked"] for r in rows for s in r["documents"].values()),
                historical_delivery_verified=False, strategy_input_approved=False, trials_run=0, holdout_locked=True)


PROOF = "13223c492caa68aae4b52156f04bd184c938d4148cf5291a81d239396fd5c911"


def report(output=OUTPUT, *, save=False, progress=False):
    packet = isolate(progress=progress)
    result = summarize(packet)
    require(result["proof"] == PROOF and result["linked"] == 263, "Unverified attachment-only extraction")
    if save:
        path = output / "exhibit-only" / (PROOF + ".json")
        if not path.exists():
            write_json(path, packet)
        require(json.loads(path.read_bytes()) == packet, "Changed private extraction")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
