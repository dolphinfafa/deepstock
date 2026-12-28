"""Verify repeated versus distinct C1 development questions on the frozen monthly calendar."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.report_cn_component_profiles import conditions
from scripts.report_cn_monthly_closing_intervals import PROOF as RATES, ROOT as CLOSE
from scripts.report_cn_monthly_halt_register import (
    BASE, DAYS, DEFAULT, PROOF as HALTS, ROOT as DATES, SAFETY, load, persist, pin, pinned_sessions, require,
)
from scripts.report_cn_monthly_source_register import (
    EXTRA, GRID, ORIGINAL, PROOF as QUESTIONS, ROOT, exchange_symbol, grid, indexed, reconcile,
)


PROOF = "8efdc6de0bddd6f12bf97b2a937a6bf6b3c648528f0f0100e82766e7fea160c2"
INPUTS = [DAYS, GRID, ORIGINAL, QUESTIONS, HALTS, RATES]


def calendar(base, register):
    packet = grid(base)
    entries = packet["entries"]
    earlier = load(base / EXTRA.name / "overlap", ORIGINAL)
    marked = indexed(earlier["rows"], (0, 1))
    later = {tuple(r[:2]): r[2] for r in packet["subsequent"]}
    require(len(marked) == 39003 and len(later) == len(packet["subsequent"]), "Changed calendar questions")
    normal = conditions(entries)["normal_quoted"]
    keys, disputes = {}, {}
    issuers = defaultdict(list)
    for entry, eligible in zip(entries, normal, strict=True):
        key = code, cut = tuple(entry[:2])
        review = register.get(key)
        require(key not in keys and (review is None or (eligible and review["source"] == pin(entry))),
                "Different normal quoted review")
        flagged = key in marked
        start, subsequent = reconcile(entry, marked, later)
        if review:
            require(review["cutoff_flags"] == start and review["retrospective"]["following"] == subsequent,
                    "Changed following evidence")
        if "cut_dispute" in start or "later_dispute" in subsequent:
            disputes[key] = (start, subsequent)
        keys[key] = (bool(eligible), flagged)
        issuers[code].append(cut)
    require(not later and not marked and len(keys) == 253720 and normal.sum() == 231696
            and register.keys() <= keys.keys(), "Different development grid")
    return keys, issuers, disputes


def episode(key, rows, calendar_state, checks, review):
    issuer, cut = key
    offsets = [r["offset"] for r in rows]
    require(rows and offsets == sorted(set(offsets)) and all(
        type(o) is int and 0 <= o <= 5 for o in offsets), "Duplicated or invalid offset")
    age = rows[0]["age"]
    require(all((r["issuer"], r["cutoff"], r["age"]) == (issuer, cut, age)
                and exchange_symbol(issuer, r["day"]) == r["symbol"]
                and ((r["day"] == cut) if not r["offset"] else (r["day"] > cut)) for r in rows),
            "Different issuer, session or listing age")
    mature = age == "mature"
    require(age in ("mature", "future_listing", "young") and mature == (calendar_state is not None)
            == (checks is not None) and (not review or mature), "Unexpected mature cohort")
    normal, marked = calendar_state if mature else (None, False)
    if mature:
        current, after = checks
        require(marked and ("cut_dispute" in current) == (0 in offsets)
                and ("later_dispute" in after) == any(offsets) and
                (not review or (normal and (issuer, cut) == (review["issuer"], review["cutoff"]))),
                "Different dated dispute mask")
        group = "normal_quoted" if normal else "other_mature"
    else:
        group = age
    def record(r):
        return dict(day=r["day"], offset=r["offset"], symbol=r["symbol"], source=pin(r), grid=r["grid"],
                    first=r["timing"], known=r["known"], verified=r["verified"], issuer_hour=r["issuer_hour"],
                    interior=r["literal"], band=r["band"], secondary=r["second_timing"], daily=r["daily_equal"])

    return dict(issuer=issuer, cutoff=cut, historical=exchange_symbol(issuer, cut), group=group, flagged=marked,
                review=review["group"] if review else None, reason=review["reason"] if review else None,
                cutoff_dates=[record(r) for r in rows if r["offset"] == 0],
                subsequent=[record(r) for r in rows if r["offset"] != 0])


def joins(rows, universe, disputes, register):
    months = defaultdict(list)
    for r in rows:
        months[r["issuer"], r["cutoff"]].append(r)
    observations = [episode(k, members, universe.get(k), disputes.get(k), register.get(k))
                    for k, members in sorted(months.items())]
    require(months.keys() & universe.keys() == disputes.keys(), "Unaccounted existing dispute")
    return observations


def closing(entries, by_issuer, universe, positions, register):
    output = []
    for row in entries:
        code, day = row["symbol"], row["day"]
        uses = []
        for cut in sorted(by_issuer[code]):
            age = positions[cut]-positions[day]
            if not 0 <= age < 250:
                continue
            k = code, cut
            normal, flagged = universe[k]
            question = register.get(k)
            linked = [] if question is None else [
                d for d in question["days"] if (d["historical"], d["day"]) == (code, day)]
            require(len(linked) == int(normal and row["side"] == "case")
                    and (not linked or (question["group"] == "market" and linked[0]["age"] == age)),
                    "Different closing window attribution")
            uses.append(dict(cutoff=cut, age=age, normal=normal, marked=flagged, in_review=bool(question),
                             linked=bool(linked), sole=bool(linked and len(question["days"]) == 1)))
        require(sum(v["sole"] for v in uses) == row["uses"], "Different single-date support")
        output.append(dict(symbol=code, day=day, source=pin(row), side=row["side"], first=row["first"],
                           skipped=row["skipped"], positive_1458=row["active_1458"], uses=uses))
    return output


def inspect(base):
    matters = load(base / ROOT / "register", QUESTIONS)["records"]
    register = indexed(matters, ("issuer", "cutoff"))
    universe, issuers, disputes = calendar(base, register)
    all_days = load(base / DATES / "dates", HALTS)["records"]
    months = joins(all_days, universe, disputes, register)
    historical = {(r["symbol"], r["day"]) for r in all_days}
    rates = load(base / CLOSE.name / "tested", RATES)["records"]
    _, days, _, _ = pinned_sessions(base / DEFAULT.name)
    require(pin(days) == DAYS and len(historical) == 307, "Conflicting source identities")
    positions = {d: i for i, d in enumerate(days)}
    distribution = closing(rates, issuers, universe, positions, register)
    existing = {}
    for r in months:
        existing[r["issuer"], r["cutoff"]] = r
    info = []
    for k, row in register.items():
        present, marked = universe[k]
        require(present and exchange_symbol(k[0], k[1]) == row["historical"], "Different reviewed combination")
        exact = [v for v in row["days"] if (v["historical"], v["day"]) in historical]
        info.append(dict(issuer=k[0], cutoff=k[1], group=row["group"], source=pin(row), marked=marked,
                         same_month=k in existing, exact_days=exact))
    require(len(info) == 625 and sum(len(e["uses"]) for e in distribution if e["side"] == "case") == 68
            and sum(len(r["days"]) for r in matters) == 7063, "Changed historical inputs")
    return dict(host="server", inputs=INPUTS, episodes=months, review=info, closing=distribution, **SAFETY)


def profile(rows):
    dates = [v for r in rows for v in r["cutoff_dates"]+r["subsequent"]]
    return dict(months=len(rows), dates=len(dates), issuers=len({r["issuer"] for r in rows}),
                current=sum(bool(r["cutoff_dates"]) for r in rows), later=sum(bool(r["subsequent"]) for r in rows),
                both=sum(bool(r["cutoff_dates"] and r["subsequent"]) for r in rows),
                repeated=sum(len(r["cutoff_dates"]+r["subsequent"]) > 1 for r in rows),
                reviewed=Counter(r["review"] for r in rows if r["review"]), grid=Counter(r["grid"] for r in dates),
                offsets=Counter(r["offset"] for r in dates), checked=Counter(r["first"] for r in dates if r["verified"]),
                missing=sum(r["known"] == "no_interval" for r in dates),
                neither=sum(r["known"] == "no_interval" and not r["issuer_hour"] for r in dates),
                band=sum(r["band"] for r in dates), interior=sum(r["interior"] for r in dates),
                secondary=sum(r["secondary"] != "unavailable" for r in dates))


def uses(rows):
    links = [(r, v) for r in rows for v in r["uses"]]
    return dict(sources=len(rows), uses=len(links), short=sum(v["age"] < 20 for r, v in links),
                cutoff=sum(v["age"] == 0 for r, v in links), normal=sum(v["normal"] for r, v in links),
                reviewed=sum(v["in_review"] for r, v in links), linked=sum(v["linked"] for r, v in links),
                sole=sum(v["sole"] for r, v in links),
                first=Counter(str(r["first"] or "none") for r, v in links),
                linked_first=Counter(str(r["first"] or "none") for r, v in links if v["linked"]))


def counts(doc):
    rows = doc["episodes"]
    groups = dict(all=rows, mature=[r for r in rows if r["flagged"]])
    groups.update({k: [r for r in rows if r["group"] == k] for k in sorted({r["group"] for r in rows})})
    normal = groups["normal_quoted"]
    review = doc["review"]
    sources = doc["closing"]
    return dict(groups={k: profile(v) for k, v in groups.items()},
                normal_by_offset={str(k): profile([dict(r, cutoff_dates=[v for v in r["cutoff_dates"] if v["offset"] == k],
                                  subsequent=[v for v in r["subsequent"] if v["offset"] == k])
                                  for r in normal if any(v["offset"] == k for v in r["cutoff_dates"]+r["subsequent"])])
                                  for k in range(6)},
                marked=Counter(r["group"] for r in review if r["marked"]), same=sum(r["same_month"] for r in review),
                exact=sum(len(r["exact_days"]) for r in review),
                closing={k: uses([r for r in sources if r["side"] == k]) for k in ("case", "peer")})


def report(base=BASE, *, symbol=None, cutoff=None, save=False):
    folder = base / DATES / "months"
    if symbol is not None or cutoff is not None:
        require(symbol and cutoff and not save, "Use an exact historical code and cutoff in offline mode")
        matches = [r for r in load(folder, PROOF)["episodes"] if (r["historical"], r["cutoff"]) == (symbol, cutoff)]
        require(len(matches) == 1, "No such month with a documented opening dispute")
        row, = matches
        return dict(symbol=symbol, cutoff=cutoff, dated=row["cutoff_dates"],
                    subsequent=row["subsequent"], retrospective=row, **SAFETY)
    packet = inspect(base)
    require(pin(packet) == PROOF, "Changed monthly intersections")
    if save:
        persist(folder, packet)
    return dict(proof=PROOF, counts=counts(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--symbol")
    cli.add_argument("--cutoff")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
