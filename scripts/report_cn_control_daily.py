"""Full development history for two pairs, retaining interruptions and all independent class matches."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.capture_cn_control_daily import FINAL, INITIAL, INVENTORY, collect as supplement
from scripts.report_cn_control_histories import (
    CANDIDATES, DEFAULT, LABELS, PAIRED, POSITIVE, PROOF as HISTORY, ROOT, SAFETY, SOURCE, adjacent, batches,
    fields, load, pair_check, pairing, persist, pin, pinned_sessions, primary, rates, require, runs, timeseries, units,
)


PROOF = "589aa31e2d05adc7533972469db8efc88b2632d2eac6907e4198670da35cc61a"


def observations(base):
    pairs, days = pairing(base)
    original, stamp = batches(base, pairs, days)
    first, calendar = primary(base, pairs)
    require(pin(pair_check(first, original, calendar, stamp)) == PAIRED and calendar == days,
            "Original comparison changed")
    earlier = {k: v for k, v in original.items() if k[1] in CANDIDATES}
    new, proof = supplement(base)
    require(pin(proof) == FINAL and len(new) == 997 and len(earlier) == 354 and not new.keys() & earlier.keys()
            and not proof["missing"] and not proof["blank"], "Duplicate or missing control day")
    return earlier, new


def assess(series, i, code, bar, basic, second, retained):
    current = series[i]
    day = current["day"]
    row = current["row"]
    price, qty = units(bar["close"], 100), units(bar["vol"], 100)
    alt_price, volume, alt = [units(x, n) for x, n in zip(second, (10000, 1, 10**6), strict=True)]
    rate = units(basic["turnover_rate"], 10000)
    require(current["status"] == LABELS[POSITIVE] and len(second[2].partition(".")[2]) == 6
            and (day, code) == (basic["trade_date"], basic["ts_code"]) == (bar["trade_date"], bar["ts_code"])
            and all(type(x) is int and x > 0 for x in (price, qty, alt_price, volume, rate))
            and type(alt) is int and alt >= 0 and fields(row)["issued"] == units(basic["total_share"], 10000)
            and fields(row)["open"] == units(basic["float_share"], 10000), "Changed raw day or precision")
    readings = {name: rates((qty, rate), (volume, alt), value)
                for name, value in (("current", fields(row)["open"]), ("total", fields(row)["issued"]))}
    windows = {}
    for tag, (when, distance, missing, quantity) in adjacent(series, i).items():
        windows[tag] = [when, distance, missing]
        readings[tag] = rates((qty, rate), (volume, alt), quantity)
    agreement = abs(rate*100 - alt) <= 50
    if retained is not None:
        require(retained["dispute"] == (not agreement) and
                all(retained["readings"][k] == v for k, v in readings.items()), "Original rate check changed")
    return dict(day=day, source=pin([current["observed"], second]), held=retained is not None,
                close=price*100 == alt_price, quantity=qty == volume, different=not agreement, same=rate*100 == alt,
                zero=alt == 0, trailing=alt % 100 == 0, greater=alt > rate*100,
                windows=windows, readings=readings)


def basis_check(record, field, test):
    return record["readings"].get(field, {}).get(test) in ("in", "edge")


def intervals(rows):
    """Represent missing dates explicitly. Adjacent equal flags alone extend an interval."""
    groups = []
    for row in rows:
        if "different" in row:
            status = ["different" if row["different"] else "close"]
            status.extend(k for k in ("current", "before", "after", "total") if basis_check(row, k, "second"))
        else:
            status = [row["status"]]
        if not groups or groups[-1]["state"] != status:
            groups.append(dict(first=row["day"], last=row["day"], dates=0, state=status, retained=0))
        groups[-1]["last"] = row["day"]
        groups[-1]["dates"] += 1
        groups[-1]["retained"] += int(row.get("held", False))
    return groups


def inspect(base, *, progress=False):
    data = timeseries(base, progress=progress)
    require(pin(data) == SOURCE, "Changed primary history")
    history = load(base / ROOT / "daily", HISTORY)["records"]
    held, extra = observations(base)
    earlier = {(r["day"], c): r for c, item in history.items() for r in item["comparisons"]}
    require(earlier.keys() == held.keys(), "Different held days")
    second = held | extra
    _, calendar, _, read = pinned_sessions(base / DEFAULT.name)
    result = {c: [] for c in data}
    for day in calendar:
        needed = {c for c, (a, b) in CANDIDATES.items() if a <= day <= b}
        if not needed:
            continue
        prices, basics = ({v["ts_code"]: v for v in read(day, table) if v["ts_code"] in needed}
                          for table in ("daily", "daily_basic"))
        for c in sorted(needed):
            key = day, c
            i = len(result[c])
            row = data[c][i]
            require(row["day"] == day, "Shifted original calendar")
            if row["status"] != LABELS[POSITIVE]:
                require(key not in second, "Unplanned comparison of a halt or zero")
                result[c].append(dict(day=day, status=row["status"]))
                continue
            item = assess(data[c], i, c, prices[c], basics[c], second.pop(key), earlier.get(key))
            result[c].append(item)
    require(not second and all(runs(data[c]) == history[c]["states"] and len(data[c]) == len(rows)
                               for c, rows in result.items()), "Incomplete comparison")
    return dict(host="server", inputs=[SOURCE, HISTORY, INVENTORY, INITIAL, FINAL, PAIRED], records=result,
                segments={c: intervals(v) for c, v in result.items()}, **SAFETY)


def totals(rows):
    selected = [v for v in rows if "different" in v]
    counts = Counter({k: sum(v[k] for v in selected) for k in
                      ("held", "close", "quantity", "different", "same", "zero", "trailing", "greater")})
    for v in selected:
        for name, tests in v["readings"].items():
            for k, comparison in tests.items():
                counts[name+"_"+k] += comparison != "out"
                counts["edges"] += comparison == "edge"
    counts["observed"] = len(selected)
    return dict(counts)


def counts(packet):
    return {key: dict(all=totals(rows), disputed=totals([v for v in rows if v.get("different")]))
            for key, rows in packet["records"].items()}


def report(base=DEFAULT.parent, *, save=False, progress=False):
    data = inspect(base, progress=progress)
    require(pin(data) == PROOF, "Different daily control results")
    if save:
        persist(base / ROOT / "full-comparison", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
