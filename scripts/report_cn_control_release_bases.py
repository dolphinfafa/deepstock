"""Compare release terms, conditional starting balances and the frozen C1 monthly observation grid."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_control_release_bases import FISCAL, ISSUERS, PROOF as FEBRUARY, RELEASES
from scripts.report_cn_control_fixed_balances import PROOF as FIXED
from scripts.report_cn_control_months import PROOF as WINDOWS
from scripts.report_cn_control_next_balances import (
    CANDIDATES, CODE, DATES, DEFAULT, PRINTED, PRIOR, PROOF as NEXT, RATES, ROOT, SAFETY, SYMBOL, comparisons,
    inputs, intervals, load, observations, persist, pin, pinned_sessions, rates, require,
)
from scripts.report_cn_turnover_notices import sources


DOCUMENTS = "5147f31c43b2596676efb3a110962dabe13d3b88a41e3c60cbca10c758e9718f"
PROOF = "e5889fc0a8a94bab59abf9230a0c8eaf74ce81c7c27ad570f6ebe2e4826f89aa"
CATEGORIES = ("later", "earlier", "same_day", "unresolved")
REGISTRATION = "002563"
POSITIONS = {"registered": 70000000, "issued": 670000000, "interim": 596492022}


def bases(code, february, printed):
    if code == REGISTRATION:
        return {key: intervals(n, code=code) for key, n in POSITIONS.items()}, {
            "registered": "20140416", "issued": "20140416", "interim": "20140416"}
    if code == CODE:
        return {}, {}
    n, half, year = ISSUERS[code]
    record = february["records"][code]
    require(record["source"] == [n, half, year] and record["feasible"]
            and record["conditional"] == (code == "002357"), "Different release comparison")
    first = printed[half]["day"]
    targets = dict(transfer=record["markers"])
    dates = dict(transfer=max(printed[n]["day"], first))
    if "earlier_open" in record:
        require(record["earlier_open"] == printed[year]["tests"][0] == printed[half]["tests"][0]
                and len(record["earlier"]) == 3 and record["earlier_day"] < first, "Changed original balance")
        targets["opening"] = record["earlier_open"]
        dates.update(opening=record["earlier_day"], transfer=max(printed[n]["day"], record["earlier_day"]))
    return targets, dates


def relative(day, date):
    return "earlier" if date < day else "later" if date > day else "same_day"


def group(clocks):
    require(set(clocks) <= {"earlier", "later", "same_day"}, "Unexpected disclosure time")
    return next((v for v in ("earlier", "same_day", "later") if v in clocks), "unresolved")


def evidence(code, row, earlier, fiscal, extra, dates):
    day = row["day"]
    require(earlier["day"] == day and pin(row) == earlier["source"] and row["different"] == earlier["different"],
            "Changed comparison source")
    details = {}
    for key in RATES:
        prior = earlier["matches"][key]
        timing = [v[0] for v in prior.values()]
        supplemental = {k: relative(day, dates[k]) for k, v in extra.items() if v[key] != "out"}
        timing.extend(supplemental.values())
        if code == CODE:
            require(fiscal["day"] == day and fiscal["different"] == row["different"], "Changed fiscal date")
            original = [v["timing"] for v in fiscal["observations"].values() if v["rates"][key] != "out"]
            if row["different"] and key != "first":
                require(earlier["previous"][key] == bool(original), "Unexpected earlier release match")
            timing.extend(t.removeprefix("published_").replace("before", "earlier") for t in original)
        full = bool(prior or supplemental or earlier["previous"][key])
        details[key] = dict(hits=supplemental, combined=full, added=bool(full and not prior and not earlier["previous"][key]),
                            edges=[k for k, v in extra.items() if v[key] == "edge"])
        if row["different"] and key != "first":
            details[key]["clock"] = group(timing)
            require(full == bool(timing), "Missing dispute chronology")
    return dict(day=day, source=pin(row), different=row["different"], details=details,
                registered=code == REGISTRATION and "registered" in details["first"]["hits"]
                and "registered" in details["second"]["hits"] and row["readings"]["current"]["first"] == "out")


def original_documents(base):
    packet = sources(base)
    require(pin(packet) == DOCUMENTS, "Different registered disclosure evidence")
    expected = {"63650795": "20140310", "63763175": "20140401", "63850640": "20140416",
                "1200172906": "20140827", "1200706614": "20150317", "1200687041": "20150311"}
    require(all(packet["notices"][k]["published"] == d and packet["notices"][k]["code"] == REGISTRATION
                for k, d in expected.items()) and POSITIONS["issued"] - POSITIONS["registered"] == 600000000
            and POSITIONS["interim"] - POSITIONS["registered"] == 526492022,
            "Registration dates, amounts or class changes differ")
    return packet


def inspect(base, *, progress=False):
    original_documents(base)
    february = load(base / ROOT / "february", FEBRUARY)
    require(february["inputs"] == [PRINTED, RELEASES, FISCAL], "Unverified February sources")
    printed = load(base / ROOT / "printed", PRINTED)["records"]
    previous = load(base / ROOT / "printed-checks", NEXT)["records"]
    fiscal = load(base / PRIOR / "fixed-checks", FIXED)["records"]
    dated = load(base / PRIOR / "full-comparison", DATES)["records"]
    windows = load(base / PRIOR / "disputed-months", WINDOWS)
    held, extra = observations(base)
    secondary = held | extra
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    result, differences = {}, {}
    for sym in sorted(CANDIDATES):
        if progress:
            print("verify", sym, flush=True)
        code = sym[:6]
        targets, dates = bases(code, february, printed)
        timeline = []
        for i, (r, p) in enumerate(zip(dated[sym], previous[sym], strict=True)):
            if "different" not in r:
                require(r == p, "Changed calendar gap")
                timeline.append(r)
                continue
            day = r["day"]
            first, second, current = inputs(day, read, secondary, symbol=sym)
            require(rates(first, second, current) == r["readings"]["current"], "Current observation changed")
            answer = comparisons(first, second, targets, code=code)
            if code == REGISTRATION:
                require(all(answer[k] == rates(first, second, n) for k, n in POSITIONS.items()),
                        "Exact rate inequality changed")
            detail = evidence(code, r, p, fiscal[i] if sym == SYMBOL else None, answer, dates)
            if r["different"]:
                differences[sym, day] = detail
            timeline.append(detail)
        result[sym] = timeline
    links = []
    for item in windows["records"]:
        row = differences[item["code"], item["day"]]
        require(row["source"] == item["evidence"], "Different disputed day")
        links.append(row["details"]["second"]["clock"])
    require(len(links) == len(differences) == 357 and len(windows["months"]) == 85
            and sum(r.get("registered", False) for records in result.values() for r in records) == 219,
            "Changed original overlaps")
    touches = [month(r, links) for r in windows["months"]]
    return dict(host="server", inputs=[DOCUMENTS, FEBRUARY, PRINTED, NEXT, FIXED, DATES, WINDOWS],
                records=result, months=touches, **SAFETY)


def month(original, links):
    ages = {k: [] for k in CATEGORIES}
    for index, age in original["window"]:
        require(0 <= index < len(links) and 0 <= age < 250, "Unverified disposition or calendar age")
        ages[links[index]].append(age)
    clocks = {key: [len(values), sum(v < 20 for v in values), values.count(0)] for key, values in ages.items()}
    return dict(source=pin(original), issuer=original["issuer"], cutoff=original["cutoff"], normal=original["normal"],
                old=original["original"]["cutoff_issuer"], paired=original["paired"], clocks=clocks)


def counts(data):
    summary = {}
    for sym, rows in data["records"].items():
        total = Counter()
        for r in rows:
            if "details" not in r:
                total["other"] += 1
                continue
            total["days"] += 1
            total["registered"] += r["registered"]
            for key, stats in r["details"].items():
                total[key] += stats["combined"]
                total[key+"_added"] += stats["added"]
                total[key+"_edges"] += bool(stats["edges"])
                if r["different"] and key != "first":
                    total[key+"_"+stats["clock"]] += 1
        summary[sym] = total
    for label in ("all", "normal"):
        total = Counter()
        for r in data["months"]:
            if label == "normal" and not r["normal"]:
                continue
            total["months"] += 1
            for key, uses in r["clocks"].items():
                for age, n in zip(("long", "short", "today"), uses, strict=True):
                    name = key+"_"+age
                    total[name] += n > 0
                    total[name+"_uses"] += n
                    total[name+"_new"] += n > 0 and not r["old"] and not r["paired"]
        summary[label] = total
    return summary


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed release comparisons or C1 window mapping")
    if save:
        persist(base / ROOT / "chronology", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
