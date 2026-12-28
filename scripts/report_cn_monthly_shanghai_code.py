"""Retain the Shanghai master key while checking the printed security code at each quoted session."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from deepstock.research.portfolio.fundamentals import local_date
from scripts.cn_comparative_directory import TRANS_DAY
from scripts.report_cn_listing_gaps import SESSION_SHA
from scripts.report_cn_monthly_listing_names import (
    DEFAULT, GUARDS, ISSUER_SHA, PROOF as NAMES, ROOT, calendar_slots, exchange_symbol, load, norm, persist, pin,
    pinned_sessions, reference, requests_for, require, verified_manifests,
)
from scripts.report_cn_monthly_name_exceptions import ALIAS, OLDER, PROOF as DIRECTORY
from scripts.report_cn_status_evidence import DAILY


INITIAL = "20120116"
OLD, NEW = "601313.SH", "601360.SH"
ORG = "9900021962"
BREAK = ("20180222", "20180223", "20180226", "20180227")
SOURCES = [NAMES, SESSION_SHA, ISSUER_SHA, ALIAS, OLDER, DIRECTORY]
PROOF = "0aa378265cc55a45a8b301dc8cebe5678904f7746705ef96e3d712b9f316b471"


def disclosure(code, day, org):
    local_date(day)
    require(code == NEW and org == ORG and "20120104" <= day <= "20201231"
            and TRANS_DAY == "20180228", "Unverified disclosure identity")
    return OLD if day < TRANS_DAY else NEW


def quoted(code, day, has_quote):
    """Day must be an observed exchange session. A halt does not supply a trading code."""
    original = exchange_symbol(code, day)
    require(type(has_quote) is bool and code != OLD and "20100101" <= day <= "20201231",
            "Unexpected development identity")
    if not has_quote:
        return None
    if code != NEW:
        return original
    require(INITIAL <= day and not BREAK[0] <= day < TRANS_DAY, "Unsupported quotation")
    return disclosure(code, day, ORG)


def notices(base):
    folder = base / ROOT / "focused-issuers"
    old = load(folder, OLDER)
    entry, = [v for v in old["records"] if v["source"] == ALIAS]
    pages = load(folder, DIRECTORY)
    batch, = [r for r in pages["records"] if r["code"] == NEW[:6]]
    keys = {"1204428590", "1204419026", "1204419027"}
    selected = [v for v in batch["entries"] if Path(v["path"]).stem in keys]
    require(len(selected) == 3 and sorted(t["day"] for t in selected) == ["20180213", "20180213", "20180223"]
            and entry["day"] == "20120113" and "\u4e0a\u5e02\u516c\u544a\u4e66" in entry["label"] and
            all(t["code"]+".SH" == disclosure(NEW, t["day"], t["org"]) == OLD
                and not t["cancelled"] for t in [entry, *batch["entries"]]), "Changed public directory")
    return [v["source"] for v in [entry, *selected]]


def name_record(records, earlier):
    expected = {(INITIAL, "20180227", INITIAL, "\u6c5f\u5357\u5609\u6377"), (TRANS_DAY, None, "20180202", "\u4e09\u516d\u96f6")}
    actual = {(r["start_date"], r["end_date"], r["ann_date"], norm(r["name"])) for r in records}
    require(len(records) == 2 and actual == expected and all(r["ts_code"] == NEW for r in records)
            and earlier["history"] == pin(records) and earlier["name"] == pin("\u6c5f\u5357\u5609\u6377")
            and earlier["original"] == "unknown" and earlier["stated"] == INITIAL and not earlier["titles"],
            "Different issuer names or original title check")
    return pin(records)


def session(day, slot, feeds):
    require(tuple(feeds) == tuple(DAILY) and len(feeds) == 5, "Incomplete session")
    active = day >= INITIAL
    counts, keys = {}, {}
    for feed, rows in feeds.items():
        require(len(rows) <= 1 and all(t["ts_code"] == NEW and t["trade_date"] == day for t in rows),
                "Unexpected exchange code in market feeds")
        counts[feed] = len(rows)
        keys[feed] = pin(rows)
    value = counts["daily"] == 1
    notice = feeds["suspend_d"][0]["suspend_type"] if counts["suspend_d"] else None
    require(counts["daily"] == counts["daily_basic"] and counts["adj_factor"] == counts["stk_limit"] == int(active)
            and (not value or active) and (notice in (None, "R") if value else notice == ("S" if active else None))
            and counts["suspend_d"] == int(notice is not None), "Different evidence for quoted or suspended day")
    return dict(day=day, slot=slot, status=notice, present=counts, receipts=keys, listed=active,
                symbol=quoted(NEW, day, value), changed_values=False)


def inspect(base, *, progress=False):
    leads = notices(base)
    rows = load(base / ROOT / "listing-names", NAMES)
    earlier, = [r for r in rows["records"] if r["symbol"] == NEW]
    source = base / DEFAULT.name
    archive, days, master, read = pinned_sessions(source)
    issuer, = [r for r in master if r["ts_code"] in (OLD, NEW)]
    require(issuer["ts_code"] == NEW and issuer["exchange"] == "SSE" and issuer["list_date"] == INITIAL
            and not issuer["delist_date"] and [d for d in days if BREAK[0] <= d < TRANS_DAY] == list(BREAK)
            and days[days.index(TRANS_DAY)-5] == "20180214", "Different master or exchange calendar")
    _, _, refs = reference(archive, "development")
    ids, checked = verified_manifests(source, "development", ["issuers"], days, master, refs)
    req, = [req for req in requests_for("issuers", "development", days, master)
            if req.api == "namechange" and req.params["ts_code"] == NEW]
    names, version = archive.read(req)
    require(version == ids[req.key] == earlier["version"] and checked["issuers"]["versions_sha256"] == ISSUER_SHA,
            "Unexpected issuer receipt")
    title = name_record(names, earlier)
    labels = calendar_slots(days)
    result = []
    for i, d in enumerate(days):
        batch = {f: [t for t in read(d, f) if t["ts_code"] in (OLD, NEW)] for f in DAILY}
        result.append(session(d, labels.get(i, "other"), batch))
        if progress and i % 500 == 0:
            print(i, d, flush=True)
    require(len(result) == 2674 and result[days.index(INITIAL)]["symbol"] == OLD
            and result[days.index(TRANS_DAY)]["symbol"] == NEW and result[days.index(TRANS_DAY)]["status"] == "R",
            "Unexpected first quotation or resumption")
    return dict(inputs=SOURCES, host="server", master=pin(issuer), names=title, disclosures=leads, records=result,
                **GUARDS)


def counts(doc):
    rows = doc["records"]
    periods = {}
    for label, group in [("prior", [r for r in rows if r["day"] < INITIAL]),
                         ("old", [r for r in rows if INITIAL <= r["day"] < TRANS_DAY]),
                         ("new", [r for r in rows if r["day"] >= TRANS_DAY])]:
        periods[label] = dict(days=len(group), quoted=sum(bool(r["symbol"]) for r in group),
                              halted=sum(r["status"] == "S" for r in group),
                              resumed=sum(r["status"] == "R" for r in group),
                              month_end=sum(r["slot"] == "month_end" for r in group),
                              quoted_end=sum(r["slot"] == "month_end" and bool(r["symbol"]) for r in group))
    return dict(periods=periods, feeds={f: sum(r["present"][f] for r in rows) for f in DAILY})


def report(base=DEFAULT.parent, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Changed development market and issuer code reconciliation")
    if save:
        require(persist(base / ROOT / "shanghai-code", doc) == PROOF, "Unverified code history")
    return dict(proof=PROOF, counts=counts(doc), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
