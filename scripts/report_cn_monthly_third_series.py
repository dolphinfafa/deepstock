"""Check every published third-display rate against the 1,454-session register, offline."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.cn_monthly_third_series import PROOFS, ROOT, YEARS, jobs
from scripts.report_cn_monthly_document_dates import PROOF as CALENDAR, stage
from scripts.report_cn_monthly_third_feed import (
    DATES, DEFAULT, PAPER, PRIOR, PROOF as EARLIER, REGISTER, ROOT as FIRST, SAFETY, SYMBOL, check, inputs, load,
    observations, persist, pin, pinned_sessions, rates, require, units,
)


PUBLIC = PROOFS[3]
PROOF = "b3cf0b84e644ed36cf8c3c08090abd02b794cdf506100f5ed5fe817679fcee3c"


def merge(rows, seen, piece, expected, meta):
    code, start, end, label, _ = expected
    key = code, start, end
    require(key == (piece["code"], piece["start"], piece["end"]) == (meta["code"], meta["start"], meta["end"])
            and label == "daily" and piece["host"] == "quantitative" and pin(piece) == meta["proof"],
            "Wrong half-year or code")
    block = piece["records"]
    require(key not in seen and not rows[code].keys() & block.keys()
            and all(start <= d <= end for d in block) and len(block) == meta["positive"]
            and sum(r["rate"] is not None for r in block.values()) == meta["measured"]
            and sum(r["printed_zero"] for r in block.values()) == meta["zero"], "Mismatched half-year")
    rows[code].update(block)
    seen.add(key)


def series(base):
    public = load(base / ROOT / "checks", PUBLIC)
    old = load(base / FIRST / "checks", PAPER)
    require(public["original"] == PAPER and public["stage"] == 3 and public["host"] == old["host"] == "quantitative",
            "Different original or wrong source host")
    rows = {k: {} for k in YEARS}
    rows[SYMBOL[:6]].update(old["records"][SYMBOL[:6]])
    completed = set()
    headers = {SYMBOL[:6]: old["sources"]["002564/label"]}
    metas = iter(public["records"])
    for task, source in zip(jobs(3), public["sources"], strict=True):
        symbol = task[0]
        if task[3] == "label":
            require(symbol not in headers, "Repeated heading")
            headers[symbol] = source
            continue
        meta = next(metas)
        piece = load(base / ROOT / "halves", meta["proof"])
        require(piece["source"] == source and piece["heading"] == headers[symbol], "Wrong source heading")
        merge(rows, completed, piece, task, meta)
    require(next(metas, None) is None and len(completed) == 11 and sum(map(len, rows.values())) == 1347,
            "Changed series count")
    return rows


def label(values):
    if not values:
        return "absent"
    if not values["measured"]:
        return "no_rate"
    return values["inclusive"]


def audit(symbol, row, reported, notice, read, secondary):
    d = row["day"]
    require(("different" in row and row["different"]) == bool(notice), "Mismatch with additional dates")
    meta = dict(issuer=symbol, day=d, input=pin(row), quote="different" in row, public=reported is not None,
                clock=notice["clock"] if notice else "same" if "different" in row else "gap")
    if "different" not in row:
        return dict(meta, status=row["status"], comparison="extra" if reported else "gap")
    a, b, current = inputs(d, read, secondary, symbol=symbol)
    require(rates(a, b, current) == row["readings"]["current"] and row["different"] == (abs(a[1]*100-b[1]) > 50)
            and row["close"] and row["quantity"], "Different original prices, volumes or rates")
    if not reported:
        return dict(meta, comparison="absent")
    price = units(secondary[d, symbol][0], 10000)
    require(price%100 == 0, "Unexpected price precision")
    result = check(symbol[:6], d, reported, price//100, a, b)
    return dict(meta, comparison=label(result), check=result)


def use(month, dates, indexed):
    links = []
    for i, age, tag in month["dated"]:
        require(0 <= i < len(dates) and 0 <= age < 250, "Unknown date or window")
        v = dates[i]
        row = indexed[v["issuer"], v["day"]]
        require(month["issuer"] == row["issuer"] and row["clock"] == v["clock"]
                and tag == stage(row["day"], month["cutoff"], v["earliest"]), "Misaligned source timing")
        test = row.get("check", {})
        links.append(dict(age=age, stage=tag, support=row["comparison"], distinct=test.get("separated", False),
                          confirmed=test.get("close", False) and test.get("lots") in ("nearest", "exact"),
                          row=pin(row), index=i))
    return dict(normal=month["normal"], single=month["single"], source=pin(month), links=links)


def inspect(base):
    public = series(base)
    earlier = load(base / FIRST / "comparisons", EARLIER)["records"][8:]
    calendar = load(base / REGISTER / "by-cutoff", CALENDAR)
    prior = load(base / PRIOR / "full-comparison", DATES)["records"]
    old = {(r["code"], r["day"]): r for r in earlier}
    dated = {(r["issuer"], r["day"]): r for r in calendar["records"]}
    held, extra = observations(base)
    other = held | extra
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    records = {}
    for code, series_rows in prior.items():
        days = public[code[:6]]
        for row in series_rows:
            d = row["day"]
            key = code, d
            require(key not in records, "Repeated source row")
            result = audit(code, row, days.pop(d, None), dated.pop(key, None), read, other)
            previous = old.pop(key, None)
            if previous:
                require(previous["source"] == result["input"] and
                        all(previous[k] == v for k, v in result.get("check", {}).items()) and
                        (result["clock"] == previous["group"] or (result["clock"], previous["group"]) ==
                         ("gap", "other_day")), "Changed first comparison")
            records[key] = result
        require(not days, "Third record off the fixed calendar")
    months = [use(m, calendar["records"], records) for m in calendar["months"]]
    require(len(records) == 1454 and sum(r["quote"] for r in records.values()) == 1351 and not old and not dated
            and len(months) == 85 and sum(m["normal"] for m in months) == 79
            and sum(len(m["links"]) for m in months if m["normal"]) == 4046, "Incomplete rate review")
    return dict(host="server", inputs=[PUBLIC, PAPER, EARLIER, CALENDAR, DATES], records=list(records.values()),
                months=months, **SAFETY)


def describe(rows):
    items = [r["check"] for r in rows if "check" in r]
    return dict(days=len(rows), quoted=sum(r["quote"] for r in rows), public=sum(r["public"] for r in rows),
                aligned=len(items), price=sum(r["close"] for r in items), lots=Counter(r["lots"] for r in items),
                label=Counter(r["comparison"] for r in rows), distinct=sum(r.get("separated", False) for r in items),
                comparable=Counter(r["inclusive"] for r in items if r.get("separated") and r["close"]
                                   and r["lots"] in ("nearest", "exact")),
                ties=sum(r.get("first_tie", False) or r.get("second_tie", False) for r in items),
                disagreement=sum(r.get("rounding") != r.get("inclusive") for r in items))


def windows(months, width):
    require(width in (1, 20, 250), "Wrong window")
    uses, tally, distinct = Counter(), Counter(), Counter()
    months_used = 0
    for m in months:
        rows = [r for r in m["links"] if r["age"] < width]
        if rows:
            months_used += 1
            uses.update(r["support"] for r in rows)
            tally.update({r["support"] for r in rows})
            distinct.update(r["support"] for r in rows if r["distinct"] and r["confirmed"])
    return dict(months=months_used, uses=sum(uses.values()), categories=uses, associated=tally, distinct=distinct)


def counts(data):
    records = data["records"]
    groups = defaultdict(list)
    for row in records:
        for k in ("all", row["issuer"], row["clock"]):
            groups[k].append(row)
        if row["clock"] not in ("same", "gap"):
            groups["additional"].append(row)
    return dict(days={k: describe(v) for k, v in groups.items()},
                windows={tag: {width: windows([r for r in data["months"] if tag == "all" or r[tag]], width)
                                for width in (1, 20, 250)} for tag in ("all", "normal", "single")})


def precision(value, quantity):
    require(type(quantity) is int and quantity > 0 and value["half"] == (quantity%100 == 50),
            "Changed original quantity")
    lo, residual = divmod(quantity, 100)
    low, high = value["lower"], value["upper"]
    nearest = high if residual >= 50 else low
    require(nearest == (value["lots"] in ("exact", "nearest")), "Changed half-up result")
    even = low if lo%2 == 0 else high
    return dict(half=residual == 50, lower=low, upper=high, half_up=nearest, half_down=low if residual == 50 else nearest,
                even=even if residual == 50 else nearest, outside=not (low or high))


def sensitivity(data, secondary):
    all_dates, ties, disputed = Counter(), Counter(), Counter()
    for row in data["records"]:
        test = row.get("check")
        if not test:
            continue
        quantity = units(secondary[row["day"], row["issuer"]][1], 1)
        result = precision(test, quantity)
        all_dates.update(result)
        if result["half"]:
            ties.update(result)
        if row["clock"] not in ("same", "gap"):
            disputed.update(result)
    return dict(all_dates=all_dates, ties=ties, disputed=disputed)


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Different source comparisons")
    if save:
        persist(base / ROOT / "third-comparison", data)
    old, new = observations(base)
    return dict(proof=PROOF, counts=counts(data), rounding=sensitivity(data, old | new), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
