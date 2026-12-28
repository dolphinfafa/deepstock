"""Trace the six early-use quantity exceptions and their paired controls to whole-lot displays."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path

from scripts.cn_monthly_minute_daily import PROOFS as DAILY, plan, read_one
from scripts.cn_monthly_priority_lots import (
    BASE, DATES, KEYS, PRIOR, PROOF as LOTS, REQUESTS, ROOT, SAFETY, STORE, alternate, display, load, matches, persist,
    pin, require,
)
from scripts.report_cn_monthly_halt_register import PROOF as HALTS, ROOT as BOOK
from scripts.report_cn_monthly_minute_volume import received
from scripts.report_cn_monthly_source_intersections import PROOF as MONTHS


PROOF = "c6501fba0e528180b7441719ca62b503bebea21c3ffcc1cd978fd1e395f1f248"


def scope(rows, episodes):
    months = {(r["issuer"], r["cutoff"]): r for r in episodes if r["group"] == "normal_quoted"}
    group = [r for r in rows if (r["issuer"], r["cutoff"]) in months and r["focus"]]
    failed = [r for r in group if not r["verified"]]
    keys = [[r["symbol"], r["day"], r["prior"]["day"] if r["prior"] else None] for r in failed]
    require(len(group) == 27 and len(failed) == 6 and keys == DATES and pin(keys) == KEYS and pin(failed) == PRIOR,
            "Different month-end or first-session comparison")
    original = [v for r in failed for v in (r, r["prior"]) if v is not None]
    return {(v["symbol"], v["day"]): v for v in original}


def bounds(daily, minute):
    """Possible minute minus daily shares using only lot categories, excluding exact matches separately."""
    if daily["shares"] == minute["shares"]:
        return [0, 0]
    if daily["nearest"] != minute["nearest"] or daily["tie"] or minute["tie"]:
        return None
    def offsets(reading):
        return (0, 49) if reading["floor"] == reading["nearest"] else (-49, -1)
    d, m = offsets(daily), offsets(minute)
    return [m[0] - d[1], m[1] - d[0]]


def check(item, source, first, other, amount, second):
    s, d = item["symbol"], item["day"]
    require((s, d) == (source["symbol"], source["day"]) and first["day"] == d and
            item["disputed"] == source["main"] and source["daily_equal"] and amount == second,
            "Changed reference day or daily quantity")
    one, two = display(s, d, amount), display(s, d, second)
    printed = item["printed"]
    result = dict(symbol=s, day=d, disputed=item["disputed"], source=pin(source), study=pin(item),
                  daily_primary=matches(one, printed), daily_secondary=matches(two, printed),
                  daily_tie=one["tie"], present=bool(printed), grid=source["grid"])
    for label, prior, total_key in (("primary", first, "minute_daily"), ("alternate", other, "alternate_primary")):
        record = item[label]
        if record is None:
            require((label == "primary" and source["grid"] == "absent" and prior["grid"] == "absent_symbol")
                    or (label == "alternate" and other is None), "A minute comparison is unexpectedly missing")
            result[label] = None
            continue
        require(prior is not None and pin(prior) == record["source"] and prior["grid"] == "complete"
                and prior["total"] == record["shares"] and prior["first"] == record["first"]
                and prior["last"] == record["last"] and prior.get("paused") == record["pause"],
                "Different time or underlying quantity")
        same = one["shares"] == record["shares"]
        require(same == source[total_key] and
                same == source["second_daily" if label == "primary" else "alternate_secondary"],
                "Changed historical comparison")
        coarsened = record["nearest"] == one["nearest"]
        floor = record["floor"] == one["floor"]
        result[label] = dict(exact=same, display=matches(record, printed), tie=record["tie"],
                             same_floor=floor, same_nearest=coarsened, first=record["first"], last=record["last"],
                             bounded=not same and coarsened and not record["tie"] and not one["tie"],
                             difference=bounds(one, record))
    return result


def inspect(base):
    selection = scope(load(base / BOOK / "dates", HALTS)["records"], load(base / BOOK / "months", MONTHS)["episodes"])
    packet = load(base / ROOT.name / "checks", LOTS)
    require(packet["inputs"] == [REQUESTS, KEYS, PRIOR, alternate.PROOFS[3]] and packet["host"] == "quantitative"
            and len(packet["records"]) == 11, "Different Windows observation set")
    schedule, claims, _, _ = plan(base)
    verified = load(base / STORE.name / "daily-audit", DAILY[False])
    reports = {(v["symbol"], v["day"]): v for v in verified["records"]}
    activity, comp = [{(r["symbol"], v["day"]): v for r in obj["records"] for v in r["observations"]}
                      for obj in (received(base), load(base / alternate.ROOT.name / "checks", alternate.PROOFS[3]))]
    records, receipt = [], {}
    for item in packet["records"]:
        s, d = k = item["symbol"], item["day"]
        require(k in selection and reports[k]["daily"] and reports[k]["status"] == "observed", "Different window")
        block, = [r for r in schedule["calls"] if r["symbol"] == s and d in r["dates"]]
        if pin(block) not in receipt:
            rows, version = read_one(base / STORE.name / "daily", block)
            require(version in verified["receipts"], "Changed distributor version")
            receipt[pin(block)] = rows
        status, second = receipt[pin(block)][d]
        amount = Decimal(claims[k]["daily_shares"])
        require(status == "observed" and pin([s, d, second]) == reports[k]["evidence"]
                and amount.is_finite() and amount == int(amount) > 0, "Missing or invalid original quantity")
        records.append(check(item, selection.pop(k), activity[k], comp.get(k), int(amount), second))
    require(not selection, "Unmatched priority date")
    return dict(host="server", inputs=[HALTS, MONTHS, LOTS, DAILY[False], alternate.PROOFS[3]], records=records, **SAFETY)


def profile(rows):
    result = dict(days=len(rows), given=sum(r["present"] for r in rows),
                  daily=Counter(r["daily_primary"] for r in rows), daily_ties=sum(r["daily_tie"] for r in rows))
    for k in ("primary", "alternate"):
        obs = [r[k] for r in rows if r[k] is not None]
        result[k] = dict(seen=len(obs), exact=sum(r["exact"] for r in obs), printed=Counter(r["display"] for r in obs),
                         ties=sum(r["tie"] for r in obs), nearest=sum(r["same_nearest"] for r in obs),
                         floor=sum(r["same_floor"] for r in obs), bounded=sum(r["bounded"] for r in obs),
                         narrower=Counter(str(r["difference"]) for r in obs if r["bounded"]))
    return result


def report(base=BASE, *, save=False):
    packet = inspect(base)
    require(pin(packet) == PROOF, "Changed comparison against printed lots")
    if save:
        persist(base / ROOT.name / "tested", packet)
    return dict(proof=PROOF, counts={k: profile([r for r in packet["records"] if r["disputed"] == flag])
                for k, flag in (("disputes", True), ("ordinary", False))}, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
