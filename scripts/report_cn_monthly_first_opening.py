"""Check historical opening restrictions on the first session after each development cutoff."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.report_cn_monthly_dated_flags import PROOF as FLAGS, ROOT as DATED
from scripts.report_cn_monthly_halt_overlay import location, validate
from scripts.report_cn_monthly_halt_returns import PROOF as LATER, ROOT as CONTINUATIONS, sequence
from scripts.report_cn_monthly_notice_timing import PROOF as ASSUMPTION
from scripts.report_cn_monthly_opening_eligibility import (
    DEFAULT, GUARDS, HALT_ARCHIVE, HALT_TIMES, PROOF as USES, ROOT, calendar, identity, keyed, load, persist,
    pin, pinned_sessions, require,
)


PROOF = "7c9360899414627b2298916728b04411b841534b7c4aa9e0324fe19e39219ab1"
SOURCES = [USES, FLAGS, HALT_TIMES, ASSUMPTION, LATER]
DELAYS = {"09:30-10:30", "09:30-13:00"}


def previous(day, cut, window, master, bar):
    issuer = identity(bar["ts_code"], cut)
    age = (date.fromisoformat(cut)-date.fromisoformat(master["list_date"])).days
    state = window["prior"]
    require(cut < day and master["ts_code"] == issuer and age >= 365
            and window["reason"] == "mature_quoted" and window["cutoff"] == cut == window["previous_session"]
            and state == window["at_cutoff"] and state["open"] and state["volume"] and state["limit"]
            and state["quote"] and not state["halt"] and bar["trade_date"] == cut
            and bar["vol"] > 0 and bar["close"] > 0, "Different earlier date, age or activity")
    return dict(issuer=issuer, listing_age=age, earlier_quote=pin(bar))


def check_day(item, tag, events, now):
    s, d = item["symbol"], item["day"]
    w = item["window"]
    kind = item["kind"]
    require(kind in ("delayed_open", "halt_quote_conflict") and item["timing"] and not item["band"]
            and bool(item["time"]) == (kind == "halt_quote_conflict")
            and tag["issuer"] == identity(s, d) and (s, d) == (tag["symbol"], tag["day"])
            and w["cutoff"] == tag["cutoff"] and w["offset"] == tag["offset"] == 1
            and ("delay" if kind == "delayed_open" else "dispute") in tag["flags"]
            and now["ts_code"] == s and now["trade_date"] == d and now["vol"] > 0 and now["open"] > 0
            and w["date"]["quote"] and not w["date"]["open"], "Wrong opening observation")
    require(len(events) == 1 and events[0]["ts_code"] == s and events[0]["suspend_type"] == "S",
            "Missing or repeated suspension")
    text = events[0]["suspend_timing"]
    require(text in DELAYS if kind == "delayed_open" else text is None, "Wrong suspension type")
    return dict(ordinary=tag["ordinary_at_cut"], flags=tag["flags"], observed=pin([now, events]),
                original_time=text, kind=kind)


def activity(view):
    if view is None:
        return None
    return dict(first=view["first"], positive=view["positive"], conflict=view["robust"],
                inside=len(view["interior"]), receipt=view["receipt"])


def clocks(old, row, rule, later):
    key = row["symbol"], row["day"]
    info = old["observations"]
    periods = old["periods"]
    require(row["time"]["source"] == pin(old) and key == (old["symbol"], old["day"])
            and row["time"]["bounded"] == bool(periods) and old["location"] == location(periods)
            and old["opening_withheld"] and not old["historical_delivery_verified"]
            and info["cutoff"] == row["window"]["cutoff"] and info["offset"] == 1
            and info["age"] == "mature" and info["grid"] == row["time"]["grid"],
            "Changed interval or historical support")
    result = dict(basis=old["basis"], location=old["location"], bounded=bool(periods), grid=info["grid"],
                  daily=info["daily_equal"], alternate_daily=info["alternate_primary"] and info["alternate_secondary"],
                  primary=activity(info["primary"]), alternate=activity(info["alternate"]),
                  periods=periods, scenario=None, later=None)
    if periods:
        require(validate(periods) and rule is None and later is None, "Duplicate timing assessment")
        return result
    require(rule and rule["parent"] == pin(old) and rule["opening_withheld"] and not rule["input_approved"]
            and bool(rule["scenario"]) != bool(later), "Incomplete separate explanation")
    if rule["scenario"]:
        require(key == ("002070.SZ", "20120801") and rule["primary"]["receipt"] == info["primary"]["receipt"],
                "Changed one-hour comparison")
        result["scenario"] = pin(rule)
    else:
        require(later["earlier"] == old["supplement"] and later["opening_withheld"]
                and later["activity"]["receipt"] == info["primary"]["receipt"]
                and later["activity"]["first"] == info["primary"]["first"]
                and later["day"] == key[1] < later["stop"] and later["symbol"] == key[0]
                and not later["clock"]["precise"], "Unmatched later history")
        result["later"] = dict(evidence=pin(later), last=later["activity"]["last"],
                               start=later["clock"]["start"], stop=later["stop"], intervening=len(later["sequence"])-2)
    return result


def inspect(base, *, uses=None, conditional=None):
    plan = load(base / ROOT / "opening-uses", USES) if uses is None else uses
    extra = load(base / HALT_ARCHIVE / "conditional-times", ASSUMPTION) if conditional is None else conditional
    require(pin(plan) == USES and pin(extra) == ASSUMPTION and extra["conditional_only"], "Different reviews")
    rules = keyed(extra["records"])
    later = keyed(load(base / CONTINUATIONS / "returns", LATER)["records"])
    old = keyed(load(base / HALT_ARCHIVE / "overlay", HALT_TIMES)["records"])
    dated = keyed(load(base / DATED / "later", FLAGS)["records"])
    _, days, master, read = pinned_sessions(base / DEFAULT.name)
    members = {m["ts_code"]: m for m in master}
    fixed = calendar(days)
    rows = []
    for item in plan["records"]:
        if item["slot"] != "first_session":
            continue
        s, d = key = item["symbol"], item["day"]
        cut, offset, i = fixed[d]
        window = item["window"]
        require(offset == window["offset"] == 1 and days[i] == d and days[i-1] == cut == window["cutoff"]
                and window["reason"] in ("mature_quoted", "future_listing", "halted") and item["timing"]
                and not item["band"], "Wrong preceding month-end")
        row = dict(symbol=s, day=d, cutoff=cut, reason=window["reason"], source=pin(item), detail=None,
                   opening_withheld=True, approved=False)
        if window["reason"] == "mature_quoted":
            issuer = identity(s, d)
            before, = [v for v in read(cut, "daily") if v["ts_code"] == exchange_symbol(issuer, cut)]
            now, = [v for v in read(d, "daily") if v["ts_code"] == s]
            events = [v for v in read(d, "suspend_d") if v["ts_code"] == s]
            prior = previous(d, cut, window, members[issuer], before)
            notes = check_day(item, dated[key], events, now)
            timing = None
            if item["time"]:
                timing = clocks(old[key], item, rules.get(key), later.get(key))
                if timing["later"]:
                    record = later[key]
                    require(sequence(s, d, record["stop"], days, read) == record["sequence"],
                            "Different subsequent suspension or return")
            row["detail"] = dict(**prior, **notes, clock=timing)
        rows.append(row)
    require(len(keyed(rows)) == 65 and sum(bool(v["detail"]) for v in rows) == 39, "Changed first-session coverage")
    return dict(host="server", inputs=SOURCES, records=rows, scope="retrospective", **GUARDS)


def counts(doc):
    def describe(group):
        checks = [v["clock"] for v in group if v["clock"]]
        known = [v for v in checks if v["bounded"]]
        return dict(total=len(group), delays=Counter(v["original_time"] for v in group if not v["clock"]),
                    positions=Counter(v["location"] for v in checks), known=len(known),
                    exact=sum(v["grid"] == "exact" for v in known),
                    scenario=sum(bool(v["scenario"]) for v in checks), later=sum(bool(v["later"]) for v in checks))
    data = [p["detail"] for p in doc["records"] if p["detail"]]
    return dict(reasons=Counter(v["reason"] for v in doc["records"]), mature=describe(data),
                ordinary=describe([v for v in data if v["ordinary"]]))


def report(base=DEFAULT.parent, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Changed first-session conditions")
    if save:
        require(persist(base / ROOT / "first-opening", doc) == PROOF, "Unverified first-session coverage")
    return dict(proof=PROOF, counts=counts(doc), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
