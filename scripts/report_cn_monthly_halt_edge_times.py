"""Measure intervals supported by dated notices without filling missing openings."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.report_cn_monthly_halt_candidates import DISAGREE
from scripts.report_cn_monthly_halt_edge_notices import (
    BASE, HALT, HALT_SHA, PROOF as NOTICES, PRIOR, ROOT, SAFETY, WIDTHS, keyed, load, persist, pin, require, table,
)
from scripts.report_cn_monthly_halt_validation import BOOK, REGISTER
from scripts.report_cn_monthly_minute_seconds import ALT, OTHER, examine, inside, received, ticks


PROOF = "7b4c8bf9c59a10b3e97f9b56c873f3159c46604ceb348b7913dca587e49c8e8a"
REVIEW = {
    ("000043.SZ", "20120131"): "https://jingji.cntv.cn/20120130/123379.shtml",
    ("600421.SH", "20120330"): "https://jingji.cntv.cn/20120330/106787.shtml",
}


def choose(k, record, news):
    if k in DISAGREE:
        require(record is None, "Existing conflict replaced")
        return "conflict", []
    v = record["notice"]
    if v["periods"]:
        require(not v["conflict"] and v["signed"] and not (v["headline"] or v["body"]) and k not in REVIEW,
                "Unsigned or overlapping sources")
        return "signed_copy", v["periods"]
    if k in REVIEW:
        require(record["news"] == "opening_hour" and news["public_source"] == REVIEW[k], "Unexpected manual reference")
        state = "public_review"
    elif v["body"]:
        state = "dated_body"
    elif v["headline"]:
        return "headline", []
    elif record["issuer"] and record["issuer"]["evidence"] != "title_only":
        return record["issuer"]["evidence"], []
    else:
        return "duration" if v["hour_mentions"] else "incomplete", []
    return state, [dict(start=34200, end=37800, start_seconds=False, end_seconds=False)]


def clock(periods, receipt, first):
    if receipt is None:
        require(first is None, "Missing activity receipt")
        return None
    labels = ticks(receipt.get("positive", "0x0"))
    require((labels[0] if labels else None) == first, "Different first positive volume")
    points = [inside(p["start"], p["end"], labels) for p in periods]
    gaps = [dict(start=p["end"], end=q["start"], positive=[t*60 for t in labels if p["end"] < t*60 < q["start"]])
            for p, q in zip(periods, periods[1:])]
    casts = examine(periods, labels) if periods and labels else []
    return dict(receipt=pin(receipt), first=first, positive=len(labels), points=points, gaps=gaps, interior=casts,
                robust=any(t["both"] for t in casts), before=sum(t < 630 for t in labels))


def observations(doc):
    days = [(r["symbol"], q["day"], q) for r in doc["records"] for q in r["observations"]]
    by_key = {(s, day): q for s, day, q in days}
    require(len(by_key) == len(days), "Repeated activity")
    return by_key


def inspect(base, extra=None):
    doc = extra if extra is not None else load(base / ROOT / "edge-notices", NOTICES)
    require(pin(doc) == NOTICES, "Different notices")
    notes = keyed(doc["records"])
    prior = load(base / ROOT / "candidates", PRIOR)
    rows = keyed([r for r in prior["records"] if r["slot"] in WIDTHS and not r["candidate_seconds"]])
    book = keyed(load(base / BOOK / "dates", REGISTER)["records"])
    saved = table(HALT, HALT_SHA)
    initial = received(base)
    first = observations(initial)
    second = observations(load(base / ALT.name / "checks", OTHER[3]))
    require(len(rows) == 65 and rows.keys() - DISAGREE == notes.keys() and DISAGREE <= rows.keys(),
            "Wrong unresolved panel")
    records = []
    for k, row in rows.items():
        note, detail = notes.get(k), book[k]
        require(row["opening_withheld"] and (not note or note["old"] == pin(row)) and
                detail["grid"] == row["grid"] and detail["slot"] == row["slot"] and
                k in first, "Changed prior assessment")
        kind, periods = choose(k, note, saved.get(k))
        records.append(dict(symbol=k[0], day=k[1], slot=row["slot"], focus=row["slot"] in WIDTHS[:2], prior=pin(row),
                            assessment=kind, review=REVIEW.get(k), evidence=pin(note), old=pin(detail), periods=periods,
                            grid=detail["grid"], verified=detail["verified"], daily=detail["daily_equal"],
                            minute_daily=detail["minute_daily"], second_daily=detail["second_daily"],
                            alternate_primary=detail["alternate_primary"], alternate_secondary=detail["alternate_secondary"],
                            primary=clock(periods, first[k], detail["first"]),
                            alternate=clock(periods, second.get(k), detail["second"]), opening_withheld=True))
    return dict(host="server", inputs=[PRIOR, NOTICES, REGISTER, pin(initial), OTHER[3], HALT_SHA], records=records,
                **SAFETY)


def distribution(rows, field):
    available = [r[field] for r in rows if r[field] and r[field]["positive"]]
    labels = [t for v in available for t in v["interior"]]
    return dict(active=len(available), before_1030=sum(v["before"] > 0 for v in available),
                hits=sum(bool(v["interior"]) for v in available), robust=sum(v["robust"] for v in available),
                labels=len(labels), kind=Counter(v["kind"] for v in labels), prior=sum(v["before_full"] for v in labels),
                next=sum(v["after_full"] for v in labels), gap=sum(len(g["positive"]) for v in available for g in v["gaps"]))


def profile(rows):
    eligible = [r for r in rows if r["periods"]]
    return dict(dates=len(rows), evidence=Counter(r["assessment"] for r in rows), bounded=len(eligible),
                periods=sum(len(v["periods"]) for v in eligible), grid=Counter(r["grid"] for r in eligible),
                daily=sum(r["daily"] for r in eligible), exact=sum(r["verified"] for r in eligible),
                primary=distribution(eligible, "primary"), alternate=distribution(eligible, "alternate"))


def counts(rows):
    return dict(all=profile(rows), edges=profile([r for r in rows if r["focus"]]),
                morning=profile([r for r in rows if r["assessment"] in ("dated_body", "public_review")]),
                signed=profile([r for r in rows if r["assessment"] == "signed_copy"]))


def report(base=BASE, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Different interpretation of incomplete interruptions")
    if save:
        persist(base / ROOT / "edge-times", doc)
    return dict(proof=PROOF, counts=counts(doc["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
