"""Measure alert availability inside the 14 operational sessions. Never infer an execution."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, time, timedelta
import json

from scripts.report_us_halt_coverage import (
    DT, GUARDS, HOME, NEW_YORK, REPLAY, SECOND, delay, locked, micros, preserve, require, session_close,
)

SOURCE = "7691174510e2ab88a5fce2b7205128673d8d5b8dbef5e75493d92b4387c7a7e7"
BAND = 2 * SECOND
HOLD = ("strict", "diagnostic")


def position(seen, start, end):
    require(start < end and all(t.tzinfo is not None for t in (seen, start, end)), "Invalid halt comparison")
    if seen < start:
        return "before"
    if seen < end:
        return "during"
    return "resume_second" if seen < end + SECOND else "after"


def relation(lead):
    if lead is None:
        return "missing"
    if lead > micros(BAND):
        return "earlier"
    return "later" if lead < -micros(BAND) else "within_two"


def check(versions, item, publications):
    require(item["kind"] == "given" and versions, "Explicit NYSE trade time required")
    start, end = DT(item["stamp"]), DT(item["end"])
    quotes, trades = [], []
    require(start.utcoffset() is not None and end.utcoffset() is not None and start < end,
            "Invalid source interval")
    previous = None
    for poll, stamp, _, d, q, t, quote_at, trade_at, _ in versions:
        seen = DT(stamp)
        require(seen.utcoffset() is not None and poll in publications and publications[poll].utcoffset() is not None
                and (previous is None or previous <= seen), "Missing or reversed receipt")
        previous = seen
        for clock, field, events in ((q, quote_at, quotes), (t, trade_at, trades)):
            require(bool(clock) == bool(field), "Unparseable source field")
            if field:
                advertised = DT(field)
                require(advertised.utcoffset() is not None and advertised.astimezone(NEW_YORK).strftime("%m/%d/%Y") == d and
                        advertised.strftime("%H:%M:%S") == clock[:8], "Bad scheduled date or time")
                events.append(dict(poll=poll, seen=stamp, lead_us=micros(end - seen),
                                   schedule_lead_us=micros(advertised - seen),
                                   publication_lead_us=micros(end - publications[poll]),
                                   relative_us=micros(advertised - end)))
    require(trades and trades[-1]["relative_us"] == 0, "Original resumption result changed")
    first = DT(versions[0][1])
    exact = next(v for v in trades if v["relative_us"] == 0)
    return dict(warning=position(first, start, end), warning_lead=micros(end - first),
                release_lead=micros(end - publications[versions[0][0]]), duration=micros(end - start),
                first_quote=quotes[0]["lead_us"] if quotes else None,
                first_trade=trades[0]["lead_us"], exact=exact["lead_us"],
                published=exact["publication_lead_us"], quotes=quotes, trades=trades,
                quote_revisions=max(0, len({v["relative_us"] for v in quotes}) - 1),
                trade_revisions=max(0, len({v["relative_us"] for v in trades}) - 1))


def summary(items):
    def spans(k):
        p = [r[k] for r in items]
        return dict(seconds=delay([v for v in p if v is not None]), bands=Counter(relation(v) for v in p))
    return dict(n=len(items), warning=Counter(r["warning"] for r in items),
                quote_changes=sum(bool(v["quote_revisions"]) for v in items),
                trade_changes=sum(bool(v["trade_revisions"]) for v in items),
                first_quote_scheduled_earlier=sum(bool(r["quotes"]) and r["quotes"][0]["relative_us"] < 0 for r in items),
                **{k: spans(k) for k in ("warning_lead", "release_lead", "first_quote", "first_trade", "exact", "published")})


def open_records(group, rows, payload, market, polls):
    r, = (rows[i] for i in group["rows"])
    t = DT(r["stamp"])
    other = []
    for key, (s, venue, _, _, first, *_) in payload["states"].items():
        if s == r["symbol"] and venue != market and timedelta(0) <= DT(first) - t < SECOND:
            other.append([key, venue])
    alternatives = []
    for key, labels in sorted(group["alternatives"].items()):
        changes = payload["changes"][key]
        alternatives.append(dict(key=key, schemes=labels, reasons=[v[2] for v in changes], initial=changes[0][1],
                                 last_trade=changes[-1][7]))
    earlier = []
    for v in group["other_alerts"]:
        if v["prior"]:
            prior = [x for x in payload["changes"][v["key"]] if DT(x[1]) < t]
            status = "no_schedule" if not prior[-1][7] else "future_schedule" if DT(prior[-1][7]) > t else "elapsed"
            require(status == v["status"], "Earlier state changed")
            earlier.append(dict(key=v["key"], reason=prior[-1][2], receipt=prior[-1][1], status=status,
                                source=payload["states"][v["key"]][4]))
    before = max((p for p in polls if p <= t), default=None)
    after = min((p for p in polls if p >= t), default=None)
    limits = group["coverage"]
    require(bool(limits["before"]) == bool(before and t - before <= timedelta(minutes=2))
            and bool(limits["after"]) == bool(after and after - t <= timedelta(minutes=2)), "Poll bracket changed")
    return dict(row=r, other=other, alternatives=alternatives, earlier=earlier,
                before_us=micros(t - before) if before else None, after_us=micros(after - t) if after else None,
                nearby=bool(limits["before"] and limits["after"]), market=market)


def audit():
    source = locked(HOME / "crosscheck", SOURCE)
    feed = locked(HOME / "replay", REPLAY)
    require(source["replay"] == REPLAY and source["control"] == feed["pilot"]
            and all(source[k] == feed[k] == v for k, v in GUARDS.items()), "Changed pilot sources")
    early = session_close(date(2026, 12, 24)).astimezone(NEW_YORK)
    require(early.time() == time(13), "Changed early close")
    success = [row for row in feed["attempts"] if row[3] == "ok"]
    times = [DT(row[2]) for row in success]
    published = {r[0]: DT(r[4]) for r in success}
    negative = [r[0] for r in success if published[r[0]] > DT(r[2])]
    require(times == sorted(times) and len(negative) == 89
            and max(published[r[0]] - DT(r[2]) for r in success) < BAND, "Different receipt sequence")
    rows, pending, sections = [], [], defaultdict(list)
    for market, area in source["data"].items():
        label = source["files"][market]["label"]
        for group in area["groups"]:
            part = group["kind"]
            if part not in HOLD:
                pending.append(open_records(group, area["originals"], feed, label, times))
                continue
            versions = feed["changes"][group["candidate"]]
            for i in group["rows"]:
                item = area["originals"][i]
                if item["kind"] != "given":
                    continue
                result = check(versions, item, published)
                result.update(key=group["candidate"], group=part, market=market, position=i, reason=item["reason"])
                rows.append(result)
                for key in (part, part + "/" + market, part + "/" + item["reason"]):
                    sections[key].append(result)
    require(len(sections["strict"]) == 89 and len(sections["diagnostic"]) == 29 and len(pending) == 14,
            "Changed public keys")
    open_review = dict(keys=len(pending), paired_polls=sum(r["nearby"] for r in pending),
                       other_labels=Counter(v[1] for r in pending for v in r["other"]),
                       ambiguous=sum(len(r["alternatives"]) > 1 for r in pending),
                       earlier_no_time=sum(any(v["status"] == "no_schedule" for v in r["earlier"]) for r in pending),
                       earlier_same_day=sum(any(v["status"] == "no_schedule" and
                                                v["source"][:10] == r["row"]["stamp"][:10] for v in r["earlier"])
                                            for r in pending))
    profiles = {k: summary(v) for k, v in sections.items()}
    return dict(source=SOURCE, replay=REPLAY, negative=negative, early_close=early.isoformat(), records=rows,
                unpaired=pending, summary=profiles, residual=open_review, **GUARDS)


def report(*, save=False):
    data = audit()
    proof = preserve(HOME, "timing", data, save=save)
    return dict(proof=proof, residual=data["residual"], **{
        k: {v: stat if v == "warning" else stat["bands"] for v, stat in data["summary"][k].items()
            if v in {"warning", "warning_lead", "first_quote", "exact", "published"}} for k in HOLD}, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
