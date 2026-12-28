"""Compare known local daily balances to printed endpoints by exact equality only."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_control_issuer_balances import (
    AREAS, CLASSES, CODE, INDEX, PAYOUT, PROOF as TABLES, PUBLICATIONS, reference,
)
from scripts.report_cn_control_daily import (
    DEFAULT, PROOF as DATES, ROOT, SAFETY, SOURCE, fields, load, observations, persist, pin, pinned_sessions, rates,
    require, timeseries, units,
)


PROOF = "acff3b0f503da713a16265d47730fce13d33acd786cb6f9038ccfa09a37558f7"
SYMBOL = CODE+".SZ"


def eligible(record, day):
    if record["day"] < day:
        return "published_before"
    if record["day"] == day:
        return "same_day"
    return "published_later"


def identify(records, candidates):
    """Only a previously observed primary balance can resolve a digest here."""
    result = {}
    for number, report in sorted(records.items()):
        require(number == report["number"] and set(report["claims"]) == {"opening", "closing"},
                "Changed fiscal keys")
        for label, quantities in report["claims"].items():
            require(quantities.keys() == set(CLASSES), "Missing share class")
            for k in CLASSES:
                matches = [v for v in sorted(candidates[k]) if reference(number, label, k, v) == quantities[k]]
                require(len(matches) <= 1, "Ambiguous original value")
                if matches:
                    result[number, label, k] = matches[0]
    return result


def point(day, current, ref, first, second, claim, publication):
    time = eligible(publication, day)
    matches = [k for k in CLASSES if current[k] == ref.get((*claim, k))]
    answer = dict(exact=matches, timing=time)
    basis = ref.get((*claim, "open"))
    if basis:
        answer["rates"] = rates(first, second, basis)
    return answer


def inspect(base, *, progress=False):
    issuer = load(base / ROOT / "issuer-balances", TABLES)
    records = issuer["records"]
    require(issuer["inputs"] == [PUBLICATIONS, INDEX["complete"]] and records.keys() == AREAS.keys()
            and issuer["host"] == "quantitative", "Unverified issuer or evidence")
    evidence = load(base / ROOT / "full-comparison", DATES)["records"][SYMBOL]
    source = timeseries(base, progress=progress)
    require(pin(source) == SOURCE, "Changed daily observations")
    timeline = source[SYMBOL]
    earlier, extra = observations(base)
    second = earlier | extra
    candidates = {k: {fields(r["row"])[k] for r in timeline if r["row"][3] == "valid"} for k in CLASSES}
    reference_map = identify(records, candidates)
    claims = {n+"/"+side: (n, side) for n in records for side in ("opening", "closing")}
    known = {key: [k for k in CLASSES if (*claim, k) in reference_map] for key, claim in claims.items()}
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    output = []
    for row, test in zip(timeline, evidence, strict=True):
        day = row["day"]
        require(day == test["day"], "Calendar mismatch")
        if "different" not in test:
            require(test["status"] == row["status"] and (day, SYMBOL) not in second, "Missing observed day")
            output.append(dict(day=day, status=row["status"]))
            continue
        original = fields(row["row"])
        bar, basic = [next(r for r in read(day, table) if r["ts_code"] == SYMBOL)
                      for table in ("daily", "daily_basic")]
        alternative = second[day, SYMBOL]
        require(pin([row["observed"], alternative]) == test["source"] and test["quantity"] and test["close"]
                and original["open"] == units(basic["float_share"], 10000), "Changed issuer, volume or price")
        a = units(bar["vol"], 100), units(basic["turnover_rate"], 10000)
        b = units(alternative[1], 1), units(alternative[2], 10**6)
        require(a[0] == b[0] and rates(a, b, original["open"]) == test["readings"]["current"],
                "Original comparison changed")
        comparisons = {key: point(day, original, reference_map, a, b, claim, records[claim[0]])
                       for key, claim in claims.items()}
        output.append(dict(day=day, different=test["different"], original=pin(test), observations=comparisons))
    require(len(output) == 489 and sum("different" in r for r in output) == 402, "Incomplete two-year check")
    return dict(host="server", inputs=[TABLES, DATES, SOURCE], documents={k: dict(day=r["day"], period=r["period"],
                explicit=all(r["unit"])) for k, r in records.items()}, known=known, dates=output, **SAFETY)


def summaries(rows, key):
    result = Counter()
    for record in rows:
        if "observations" not in record:
            continue
        item = record["observations"][key]
        checks = item.get("rates", {})
        result["any"] += bool(item["exact"])
        result["complete"] += set(item["exact"]) == set(CLASSES)
        result["open"] += "open" in item["exact"]
        for name, status in checks.items():
            if status == "out":
                continue
            result[name] += 1
            result[name+"_"+item["timing"]] += 1
            result[name+"_edge"] += status == "edge"
    return dict(result)


def hits(row, kind):
    return [key for key, item in row["observations"].items() if item.get("rates", {}).get(kind) in ("in", "edge")]


def counts(packet):
    included = [r for r in packet["dates"] if "different" in r]
    disputed = [r for r in included if r["different"]]
    answer = {}
    for label, rows in (("all", included), ("different", disputed)):
        detail = {key: summaries(rows, key) for key in sorted(packet["known"])}
        totals = Counter()
        for r in rows:
            which = hits(r, "second")
            totals["second"] += bool(which)
            totals["multiple"] += len(which) > 1
            totals["before"] += any(r["observations"][k]["timing"] == "published_before" for k in which)
            totals["first"] += bool(hits(r, "first"))
        answer[label] = dict(detail=detail, unique=totals)
    return answer


def report(base=DEFAULT.parent, *, progress=False, save=False):
    data = inspect(base, progress=progress)
    require(pin(data) == PROOF, "Different issuer coverage or class fit")
    if save:
        persist(base / ROOT / "issuer-comparison", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
