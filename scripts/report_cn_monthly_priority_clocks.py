"""Compare literal minute labels with the original calendar on 80 normal quoted observations."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.report_cn_monthly_minute_volume import received, second, ticks, timing
from scripts.report_cn_monthly_priority_checks import (
    BASE, BOOK, HALTS, MONTHS, PROOF as AMOUNTS, ROOT, SAFETY, alternate, load, persist, pin, require, scope,
)


SOURCE = "d3f6496f355ab28ada0b6aa7a3d53dfac778d870e6c4d337a8af0ff2066a9413"
UNTIMED = "450cdfdd343451f846cc0ba3c9b39a695ad0640bcc5fd94154b5c387417d1540"
PROOF = "f0495d409837374fcd0e2199c93f3f78a9f3f43cd184e4576c35c3590e6a267b"


def activity(reading, first, *, other=False):
    if reading is None or reading["grid"] == "absent_symbol":
        require(first is None, "Expected missing minute label")
        return None
    labels = ticks(reading["positive"])
    require(labels and labels[0] == first == reading["first"] and labels[-1] == reading["last"]
            and len(labels) == reading["activity"] and (not other or first >= 571),
            "Different minute labels or grid")
    morning = [v for v in labels if v <= 690]
    afternoon = [v for v in labels if v >= 780]
    return dict(source=pin(reading), first=first, last=labels[-1], opening=None if other else first == 570,
                through_0931=first <= 571, before_1030=first < 630, morning_last=morning[-1] if morning else None,
                afternoon_first=afternoon[0] if afternoon else None)


def compare(row, calendar, original, other, quantity):
    require(row["intervals"] == [[second(a), second(b)] for a, b in calendar]
            and bool(calendar) == (row["known"] != "no_interval") and row["focus"] == (row["offset"] <= 1)
            and original["day"] == row["day"] and (not other or other["day"] == row["day"]),
            "Wrong decision date or calendar")
    primary = activity(original, row["first"])
    secondary = activity(other, row["second"], other=True)
    require((primary or secondary) and bool(primary) == (row["grid"] != "absent")
            and bool(quantity) == (row["focus"] and not row["verified"]),
            "No supporting source or different priority observation")
    if quantity:
        require(quantity["disputed"] and quantity["source"] == pin(row)
                and all((item is None and q is None) or (item and q and item["first"] == q["first"]
                        and item["last"] == q["last"]) for item, q in (
                        (primary, quantity["primary"]), (secondary, quantity["alternate"]))),
                "Different quantity evidence")
    fields = ("symbol", "day", "offset", "known", "issuer_hour", "grid", "first", "second",
              "prior_memo", "additional_memo", "issuer_wording", "literal")
    return dict(input=pin(row), fields=[row[k] for k in fields], symbol=row["symbol"], day=row["day"],
                cutoff=row["cutoff"], offset=row["offset"], intervals=row["intervals"], memo=row["prior_memo"],
                exact=row["verified"], early=row["focus"], exception=bool(quantity), primary=primary,
                secondary=secondary, amount=pin(quantity) if quantity else None)


def inspect(base):
    rows = load(base / BOOK / "dates", HALTS)["records"]
    episodes = load(base / BOOK / "months", MONTHS)["episodes"]
    keys = scope(rows, episodes)
    packets = load(base / ROOT.name / "tested", AMOUNTS)["records"]
    checks = {(v["symbol"], v["day"]): v for v in packets if v["disputed"]}
    require(len(checks) == 6 and checks.keys() <= keys.keys(), "Different earlier comparison")
    months = {(v["issuer"], v["cutoff"]) for v in episodes if v["group"] == "normal_quoted"}
    calendars = timing(base)
    first, other = [{(r["symbol"], v["day"]): v for r in doc["records"] for v in r["observations"]}
                    for doc in (received(base), load(base / alternate.ROOT.name / "checks", alternate.PROOFS[3]))]
    records = []
    for r in rows:
        if (r["issuer"], r["cutoff"]) in months:
            k = r["symbol"], r["day"]
            records.append(compare(r, calendars[k], first[k], other.get(k), checks.pop(k, None)))
    fields = [r["fields"] for r in records]
    require(len(records) == 80 and len(months) == 77 and not checks and pin(fields) == SOURCE
            and pin([r for r in fields if r[3] == "no_interval"]) == UNTIMED, "Mature observation set changed")
    return dict(host="server", inputs=[HALTS, MONTHS, AMOUNTS, SOURCE, UNTIMED], records=records, **SAFETY)


def stats(data):
    return dict(seen=len(data), first=Counter(r["first"] for r in data),
                through_0931=sum(r["through_0931"] for r in data), before_1030=sum(r["before_1030"] for r in data),
                morning_only=sum(r["afternoon_first"] is None for r in data),
                afternoon_only=sum(r["morning_last"] is None for r in data))


def profile(rows):
    both = [r for r in rows if r["primary"] and r["secondary"]]
    return dict(days=len(rows), exact=sum(r["exact"] for r in rows), both=len(both),
                primary=stats([r["primary"] for r in rows if r["primary"]]),
                secondary=stats([r["secondary"] for r in rows if r["secondary"]]),
                through_0931=sum(any(v and v["through_0931"] for v in (r["primary"], r["secondary"])) for r in rows),
                before_1030=sum(any(v and v["before_1030"] for v in (r["primary"], r["secondary"])) for r in rows),
                first_delta=Counter(r["secondary"]["first"] - r["primary"]["first"] for r in both))


def counts(rows):
    groups = dict(all=rows, early=[r for r in rows if r["early"]], end=[r for r in rows if not r["offset"]],
                  first=[r for r in rows if r["offset"] == 1], exceptions=[r for r in rows if r["exception"]],
                  missing_interval=[r for r in rows if not r["intervals"]],
                  hour=[r for r in rows if r["intervals"] == [[34200, 37800]]])
    return {label: profile(group) for label, group in groups.items()}


def report(base=BASE, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Different mature clock evidence")
    if save:
        persist(base / ROOT.name / "clocks", doc)
    return dict(proof=PROOF, counts=counts(doc["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
