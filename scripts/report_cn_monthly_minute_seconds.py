"""Check recorded minute activity against dated interruption statements without changing any period."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import time
import json
from pathlib import Path

from scripts.cn_monthly_minute_alternate import PROOFS as OTHER, ROOT as ALT
from scripts.cn_monthly_minute_clocks import CODE, DAY, ROOT as ONE, SOURCE
from scripts.cn_monthly_minute_notices import PROOF as NOTICES, ROOT, SCOPE, SELECTION
from scripts.report_cn_monthly_minute_boundaries import (
    BASE, PROOF as BOUNDARIES, SAFETY, STORE, inside, load, persist, pin, received, require, ticks,
)


PROOF = "8ec94d676971ffb89e94c60e170c1294049ecd1952e3f2aa0be22d65569d0eac"
SESSION = ((34200, 41400), (46800, 54000))


def zero(t):
    stamp = time.fromisoformat(t)
    require(stamp.second == stamp.microsecond == 0, "Original stated only minutes")
    return stamp.hour*3600+stamp.minute*60


def earlier(packet):
    result = packet["result"]
    require(packet["host"] == "quantitative" and (packet["symbol"], packet["day"]) == (CODE, DAY)
            and result["intervals"] == 1 and sum(n["exchange"] for n in result["notices"]) == 1,
            "Changed earlier source")
    return dict(symbol=CODE, day=DAY, signed=True, conflict=False, date_only=0,
                periods=[dict(start=zero(result["first"]), end=zero(result["last"]),
                              start_seconds=False, end_seconds=False)], source=pin(packet))


def selection(rows):
    candidates = [r for r in rows if r["literal"]]
    scope = [[r["symbol"], r["day"], r["main"], r["focus"], r["verified"], r["known"],
              [[t["start"], t["end"]] for t in r["intervals"]]] for r in candidates]
    require(pin(scope) == SCOPE, "Different interior dates")
    return candidates


def available(start, stop, periods):
    """Seconds on the regular grid outside the stated intervals. Unspecified endpoints use printed minutes."""
    def overlap(a, b, c, d):
        return max(0, min(b, d)-max(a, c))

    total = sum(overlap(start, stop, a, b) for a, b in SESSION)
    blocked = sum(overlap(max(start, p["start"]), min(stop, p["end"]), a, b)
                  for a, b in SESSION for p in periods)
    require(0 <= total-blocked <= 60, "Clock overlap")
    return total-blocked


def examine(periods, labels):
    require(labels and type(labels) is list and periods and
            all(34200 <= r["start"] < r["end"] <= 54000 for r in periods) and
            all(u["end"] <= v["start"] for u, v in zip(periods, periods[1:])), "Empty or overlapping dated periods")
    result = []
    for i, r in enumerate(periods):
        a, b = r["start"], r["end"]
        check = inside(a, b, labels)
        for stamp in check["interior"]:
            prev = available(stamp-60, stamp, periods)
            following = available(stamp, stamp+60, periods)
            if stamp-60 > a:
                category = "deeper"
            elif not r["start_seconds"]:
                category = "minute_only"
            elif stamp-60 == a:
                category = "exact_edge"
            else:
                category = "split" if prev else "blocked"
            neighbor = i > 0 and periods[i-1]["end"] >= stamp-60
            exact = r["start_seconds"] and (not neighbor or periods[i-1]["end_seconds"])
            result.append(dict(period=i, stamp=stamp, kind=category, end_free=prev, start_free=following,
                               prior_touches=neighbor, seconds_supported=exact, both=stamp in check["both"],
                               before_full=stamp in check["as_end"], after_full=stamp in check["as_start"]))
    return result


def compare(row, saved, first, second=None):
    require((row["symbol"], row["day"]) == (saved["symbol"], saved["day"]) and not saved["conflict"]
            and first["day"] == row["day"] and (second is None or second["day"] == row["day"]),
            "Different dated clock or overlapping alternatives")
    prior = row["intervals"]
    labels = ticks(first["positive"])
    require([inside(r["start"], r["end"], labels) for r in prior] == prior, "Earlier interior activity changed")
    result = dict(symbol=row["symbol"], day=row["day"], main=row["main"], focus=row["focus"],
                  verified=row["verified"], old=pin(row), notices=pin(saved), first=pin(first),
                  second=None if second is None else pin(second), original=[t for r in prior for t in r["interior"]])
    timed = saved["periods"]
    if not timed:
        require(saved["date_only"] > 0 and not saved["signed"], "Missing evidence")
        return dict(result, timed=False)
    require(saved["signed"] and len(timed) == len(prior), "Missing exchange-signed interval")
    differences = [[y["start"]-x["start"], y["end"]-x["end"]] for x, y in zip(prior, timed, strict=True)]
    other = examine(timed, ticks(second["positive"])) if second is not None else None
    return dict(result, timed=True, differences=differences, primary=examine(timed, labels), alternate=other)


def inspect(base):
    archived = load(base / ROOT.name / "checks", NOTICES)
    require(archived["host"] == "quantitative" and archived["inputs"] == [SCOPE, SELECTION], "Different notice set")
    special = earlier(load(base / ONE.name / "page", SOURCE))
    sources = {(v["symbol"], v["day"]): v for v in archived["records"]+[special]}
    selected = selection(load(base / STORE.name / "boundaries", BOUNDARIES)["records"])
    require(len(sources) == 24 and sources.keys() == {(r["symbol"], r["day"]) for r in selected},
            "Dated copies incomplete")
    initial = received(base)
    alternate = load(base / ALT.name / "checks", OTHER[3])

    def observations(doc):
        return {(r["symbol"], q["day"]): q for r in doc["records"] for q in r["observations"]}

    first, second = observations(initial), observations(alternate)
    records = []
    for r in selected:
        k = r["symbol"], r["day"]
        records.append(compare(r, sources[k], first[k], second.get(k)))
    return dict(host="server", inputs=[BOUNDARIES, NOTICES, SOURCE, pin(initial), OTHER[3]], records=records, **SAFETY)


def profile(rows, field):
    values = [r for r in rows if r.get(field) is not None]
    labels = [t for r in values for t in r[field]]
    return dict(days=len(rows), prior=sum(len(r["original"]) for r in rows), notices=sum(r["timed"] for r in rows),
                compared=len(values), active=sum(bool(r[field]) for r in values), labels=len(labels),
                kinds=Counter(t["kind"] for t in labels), both=sum(t["both"] for t in labels),
                after=sum(t["after_full"] for t in labels), before=sum(t["before_full"] for t in labels),
                positive_seconds=sum(t["seconds_supported"] and t["end_free"] > 0 for t in labels),
                all_split=sum(bool(r[field]) and all(t["kind"] == "split" and t["seconds_supported"]
                              for t in r[field]) for r in values))


def counts(doc):
    rows = doc["records"]
    main = [r for r in rows if r["main"]]
    groups = dict(all=rows, main=main, focus=[r for r in rows if r["focus"]], other=[r for r in rows if not r["main"]],
                  sz=[r for r in rows if r["symbol"].endswith(".SZ")], sh=[r for r in rows if r["symbol"].endswith(".SH")])
    groups.update({k+"_verified": [r for r in v if r["verified"]] for k, v in groups.items()})
    return {k: {field: profile(v, field) for field in ("primary", "alternate")} for k, v in groups.items()}


def report(base=BASE, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Different interruption sensitivity")
    if save:
        persist(base / ROOT.name / "sensitivity", doc)
    return dict(proof=PROOF, counts=counts(doc), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
