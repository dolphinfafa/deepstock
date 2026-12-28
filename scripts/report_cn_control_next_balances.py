"""Test the adjacent printed classes on each control calendar and retain all disclosure clocks."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_control_next_balances import (
    FIELDS, INDEX, PROOF as PRINTED, PUBLICATIONS, QUANT, RELEASES, ROOT, SAFETY, TARGETS, load, persist, pin, require,
)
from scripts.report_cn_control_daily import CANDIDATES
from scripts.report_cn_control_fixed_balances import (
    CODE, DATES, DEFAULT, ROOT as PRIOR, SYMBOL, comparisons, inputs, intervals, observations, pinned_sessions, rates,
)
from scripts.report_cn_control_publication_balance import PROOF as NOTICES


PROOF = "2e8deacd8ac0fed4809dbf32877df313f4c4ab1dc416c48d6f409d31e595413b"
SIDES = ("opening", "closing")
RATES = ("first", "wide", "second")


def clock(day, fact):
    released = fact["day"]
    time = "later" if day < released else "same_day" if day == released else "earlier"
    effective = fact["effective"]
    if not effective:
        period = fact["period"]
        return [time, "pre_period_end" if day < period else "at_period_end" if day == period else "post_period_end"]
    require(released < effective, "Event must follow the publication")
    return [time, "pre_event" if day < effective else "on_event" if day == effective else "post_event"]


def candidates(records, code):
    require(code+".SZ" in CANDIDATES, "Unexpected issuer")
    targets = {}
    for n, value in sorted(records.items()):
        if value["code"] != code:
            continue
        details = FIELDS[n] if n in FIELDS else TARGETS[n]
        require((value["code"], value["day"], value["effective"]) == (details[0], details[1], details[3]),
                "Changed printed date or issuer")
        for side, row in zip(SIDES, value["tests"], strict=True):
            targets[n+"/"+side] = row
    require(targets, "Missing issuer evidence")
    return targets


def positive(date, code, amounts, facts, first, second, current, previous):
    day = date["day"]
    markers = intervals(current, code=code)
    check = comparisons(first, second, dict(amounts, current=markers), code=code)
    require(date["quantity"] and date["close"] and first[0] == second[0]
            and date["readings"]["current"] == rates(first, second, current) == check.pop("current"),
            "Changed price, volume or current turnover comparison")
    when = {k: clock(day, facts[k.split("/")[0]]) for k in amounts}
    matches = {kind: {k: when[k] for k, v in check.items() if v[kind] != "out"} for kind in RATES}
    exact = sorted(k for k, value in amounts.items() if value == markers)
    old = dict.fromkeys(RATES, False)
    if code == CODE:
        require(previous["day"] == day and previous["different"] == date["different"], "Changed prior timeline")
        old = {k: any(previous["flags"][k].values()) for k in RATES}
    else:
        require(previous is None, "Wrong prior issuer")
    return dict(day=day, source=pin(date), different=date["different"], exact=exact, matches=matches, previous=old,
                edges={k: [name for name, v in check.items() if v[k] == "edge"] for k in RATES})


def inspect(base, *, progress=False):
    printed = load(base / ROOT / "printed", PRINTED)
    records = printed["records"]
    require(printed["host"] == QUANT and printed["inputs"] == [PUBLICATIONS, INDEX[QUANT], RELEASES]
            and set(records) == set(FIELDS) | {"62115627", "62121114"}, "Changed source packet")
    dates = load(base / PRIOR / "full-comparison", DATES)["records"]
    prior = load(base / PRIOR / "publication-checks", NOTICES)["records"]
    require(dates.keys() == CANDIDATES.keys() and len(prior) == len(dates[SYMBOL]), "Wrong issuer calendar")
    held, extra = observations(base)
    secondary = held | extra
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    result = {}
    for symbol, rows in sorted(dates.items()):
        if progress:
            print("reopen", symbol, flush=True)
        code = symbol[:6]
        values = candidates(records, code)
        answer = []
        require([r["day"] for r in rows] == sorted({r["day"] for r in rows}), "Changed day order")
        for i, row in enumerate(rows):
            day = row["day"]
            earlier = prior[i] if symbol == SYMBOL else None
            if "different" not in row:
                require((day, symbol) not in secondary and (earlier is None or row == earlier), "Changed gap")
                answer.append(row)
                continue
            first, second, live = inputs(day, read, secondary, symbol=symbol)
            answer.append(positive(row, code, values, records, first, second, live, earlier))
        result[symbol] = answer
    joined = [v for rows in result.values() for v in rows]
    require(len(joined) == 1454 and sum("different" in r for r in joined) == 1351
            and sum(bool(r.get("different")) for r in joined) == 357, "Different control population")
    return dict(host="server", inputs=[PRINTED, DATES, NOTICES], records=result, **SAFETY)


def stats(rows):
    counts = Counter()
    for day in rows:
        if "matches" not in day:
            counts["other"] += 1
            continue
        counts["days"] += 1
        counts["exact"] += bool(day["exact"])
        for k, matches in day["matches"].items():
            counts[k] += bool(matches)
            counts[k+"_combined"] += bool(matches or day["previous"][k])
            counts[k+"_added"] += bool(matches and not day["previous"][k])
            counts[k+"_edges"] += bool(day["edges"][k])
            if matches:
                best = next(label for label in ("earlier", "same_day", "later")
                            if any(v[0] == label for v in matches.values()))
                counts[k+"_"+best] += 1
    return counts


def counts(data):
    return {s: dict(all=stats(rows), disputed=stats([d for d in rows if d.get("different")]))
            for s, rows in data["records"].items()}


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed control balance checks")
    if save:
        persist(base / ROOT / "printed-checks", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
