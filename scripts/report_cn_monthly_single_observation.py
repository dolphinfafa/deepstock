"""Trace every C1 month with exactly one identified historical market question. No portfolio."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.report_cn_control_release_bases import (
    DATES as DAYS, NEXT, PRIOR as ARCHIVE, ROOT as DATED, inputs, observations, rates,
)
from scripts.report_cn_monthly_document_dates import PROOF as PUBLICATION, stage
from scripts.report_cn_monthly_volume_unit import (
    DATES, DEFAULT, PREVIOUS, PROOF as VOLUME, REGISTER, ROOT, SAFETY, TARGET, load, pairing,
    persist, pin, pinned_sessions, require,
)
from scripts.report_cn_turnover_auction import STORE
from scripts.report_cn_turnover_precision import SOURCE as AUCTION
from scripts.report_cn_turnover_controls import AREA, REGISTER as PAIRED, exchange_symbol


PROOF = "6bd92a0341b044117dbde4c9479282af51acb6f533e6a06131d590fc927917d8"
INPUTS = [REGISTER, VOLUME, PREVIOUS, PAIRED, AUCTION, PUBLICATION, DAYS, NEXT]


def links(rows, calendar):
    pos = {date: i for i, date in enumerate(calendar)}
    single, others = defaultdict(list), Counter()
    for row in rows:
        for link in row["days"]:
            day, issuer = link["day"], row["issuer"]
            key = issuer, day
            require(pos[row["cutoff"]]-pos[day] == link["age"] and 0 <= link["age"] < 250
                    and link["historical"] == exchange_symbol(issuer, day), "Different observation age or identity")
            if len(row["days"]) != 1:
                others[key] += 1
                continue
            require(row["group"] == "market" and (("secondary" in link) != ("original" in link)),
                    "Different unique-day population")
            note = link.get("original", link.get("secondary"))
            single[key].append(dict(cutoff=row["cutoff"], age=link["age"], issue=note, source=pin(row),
                               comparison=row["retrospective"]["comparison"]))
    for values in single.values():
        require(len({v["cutoff"] for v in values}) == len(values) and len({v["issue"] for v in values}) == 1,
                "Conflicting review tags or cutoff")
    return single, others


def ordinary(issue, unit, evidence, early, closing):
    day, code = unit["day"], unit["code"]
    require(unit["group"] == evidence["group"] == "case" and (day, code) == (evidence["day"], evidence["code"])
            and unit["price_equal"] == evidence["price"] and unit["amount_equal"] == evidence["shares"],
            "Contrary daily measurements")
    raw = unit["first"]["tests"]["original"]
    other = unit["second"]["tests"]["original"]
    flags = dict(source=pin(unit), price=unit["price_equal"], quantity=unit["amount_equal"],
                 different_close=unit["close_conflict"], rate=raw["first"], second=other["second"],
                 wide=other["wide"], agreement=evidence["within_rate"])
    if issue == "master_only":
        require((day, code) == ("20131114", "000022.SZ") and evidence["label"] == "renumbered"
                and flags["quantity"] and raw["first"] and flags["agreement"], "Unverified historical key")
        return dict(flags, category="historical_code")
    if issue == "zero_one":
        require(not unit["positive"] and unit["secondary_positive"] and flags["agreement"] and raw["first"]
                and flags["quantity"] and evidence["zero_original"], "Different zero")
        return dict(flags, category="printed_zero")
    require(issue == "rate_disagreement" and not raw["first"] and not flags["agreement"], "Different defect")
    if unit["study"]:
        require(DATES[day] == code and early["side"] == "case" and (early["day"], early["symbol"]) == (day, code)
                and early["other_fits6"] and other["second"] and flags["quantity"], "Earlier reference changed")
        nearest = unit["first"]["tests"]["nearest"]["both"]
        return dict(flags, category="older", nearest=nearest, earlier=pin(early))
    require(day.startswith("2020") and closing["side"] == "case" and (closing["day"], closing["code"]) == (day, code)
            and closing["same_price"] and closing["grid"] and closing["different"] == flags["different_close"]
            and not closing["primary"]["total"]["both"] and not closing["secondary"]["total"]["both"]
            and closing["secondary_same"] and not closing["zero"], "Changed closing comparison")
    return dict(flags, category="closing", closing=pin(closing),
                subtracted=closing["primary"]["remainder"]["both"],
                other_subtracted=closing["secondary"]["remainder"]["both"])


def historical(read):
    day = "20131114"
    history, master = "000022.SZ", "001872.SZ"
    case = [r for r in read(day, "daily") if r["ts_code"] in (history, master)]
    shares = [r for r in read(day, "daily_basic") if r["ts_code"] in (history, master)]
    require([r["ts_code"] for r in case] == [master] and history == exchange_symbol(master, day)
            and history in [r["ts_code"] for r in shares]
            and all(r["trade_date"] == day for r in case+shares)
            and len({r["ts_code"] for r in shares}) == len(shares)
            and all(dict(r, ts_code=master) == dict(shares[0], ts_code=master) for r in shares),
            "Different historic alias evidence")
    return dict(source=pin([case, shares]), primary=len(case), secondary=len(shares))


def extra(issuer, day, read, evidence, documents, references, history, uses):
    require((issuer, day) in (("002357.SZ", "20131231"), ("002564.SZ", "20151231")), "New comparison")
    record = documents[issuer, day]
    record_old, = [r for r in history[issuer] if r["day"] == day]
    prior, = [r for r in references[issuer] if r["day"] == day]
    a, b, current = inputs(day, read, evidence, symbol=issuer)
    outcomes = rates(a, b, current)
    tag = "63617078/closing" if issuer == "002357.SZ" else "1202033982/closing"
    require(record["original"] == prior["source"] == pin(record_old) and record_old["different"]
            and record_old["readings"]["current"] == outcomes and outcomes["first"] != "out"
            and prior["matches"]["second"][tag] == ["later", "at_period_end"]
            and record["evidence"] == {"printed/"+tag: record["earliest"]}
            and all(stage(day, row["cutoff"], record["earliest"]) == "between" for row in uses),
            "Changed year-end timing or amount")
    require(abs(a[1]*100-b[1]) > 50 and a[0] == b[0], "Changed original rates")
    return dict(category="year_end", source=pin(record), price=True, quantity=True, agreement=False,
                rate=True, second=outcomes["second"] != "out", wide=outcomes["wide"] != "out",
                following_publication=record["earliest"])


def inspect(base):
    register = load(base / ROOT / "register", REGISTER)
    volume = load(base / ROOT / "volume", VOLUME)
    calendar = load(base / ROOT / "by-cutoff", PUBLICATION)
    earlier = load(base / TARGET / "review", PREVIOUS)
    auction = load(base / STORE / "review", AUCTION)
    paired = load(base / AREA / "pairs", PAIRED)
    dates = load(base / ARCHIVE / "full-comparison", DAYS)
    printed = load(base / DATED / "printed-checks", NEXT)
    dailies = {(r["day"], r["code"]): (r, q) for r, q in zip(volume["records"], paired["records"], strict=True)}
    notices = {(r["issuer"], r["day"]): r for r in calendar["records"]}
    early = {(r["day"], r["symbol"]): r for r in earlier["records"]}
    closing = {(r["day"], r["code"]): r for r in auction["records"]}
    _, sessions = pairing(base)
    _, days, _, read = pinned_sessions(base / DEFAULT.name)
    require(sessions == days and len(dailies) == 734 and len(notices) == 357 and len(closing) == 46
            and len(early) == 10, "Conflicting earlier scope")
    first, rest = observations(base)
    single, other = links(register["records"], days)
    results = []
    for (issuer, day), uses in sorted(single.items()):
        code = exchange_symbol(issuer, day)
        issue = uses[0]["issue"]
        if issue == "later":
            checks = extra(issuer, day, read, first | rest, notices, printed["records"], dates["records"], uses)
        else:
            key = day, code
            checks = ordinary(issue, *dailies[key], early.get(key), closing.get(key))
        results.append(dict(day=day, code=code, issuer=issuer, links=uses, repeated_elsewhere=other[issuer, day],
                            checks=checks))
    require(len(results) == 27 and sum(len(r["links"]) for r in results) == 119
            and sum(r["repeated_elsewhere"] for r in results) == 13, "Dropped or combined historical questions")
    return dict(host="server", inputs=INPUTS, coding=historical(read), records=results, **SAFETY)


def totals(rows):
    use = [v for r in rows for v in r["links"]]
    columns = ("price", "quantity", "rate", "wide", "second", "agreement", "different_close",
               "nearest", "subtracted", "other_subtracted")
    return dict(days=len(rows), months=len(use), short=sum(v["age"] < 20 for v in use),
                cutoff=sum(v["age"] == 0 for v in use), comparison=sum(v["comparison"] != "none" for v in use),
                other_uses=sum(r["repeated_elsewhere"] for r in rows),
                tests={k: [sum(r["checks"][k] for r in rows if k in r["checks"]),
                           sum(len(r["links"]) for r in rows if r["checks"].get(k))]
                       for k in columns if all(k in r["checks"] for r in rows)})


def counts(data):
    rows = data["records"]
    groups = sorted({r["checks"]["category"] for r in rows})
    return {k: totals([r for r in rows if k in ("all", r["checks"]["category"])]) for k in ["all", *groups]}


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed comparison or evidence window")
    if save:
        persist(base / ROOT / "single-date", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
