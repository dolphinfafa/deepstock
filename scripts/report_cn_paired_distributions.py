"""Test public distribution references against the fixed C1 case and control rows. Offline archive only."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_paired_distributions import BUCKET, CASES, OBSERVED, ROOT, SAFETY, SELECTED, persist, reference
from scripts.cn_paired_share_inventory import INVENTORY, PAIR, selection
from scripts.report_cn_turnover_intraday import (
    AREA, DEFAULT, FULL, INDICATORS, PAIRED, WINDOWS, batches, collect, load, measure, pair_check, pairing, pin,
    primary, require, units,
)


OUTCOME = "a23bcf7023135c9eebadcadef77c364421b4c25bdf687ce8d08bcdf445f4bead"
MAX_BINS = 128
CLAIMS = {"002357": {"current_base"}, "002358": {"current_base"},
          "601126": {"prior_total", "excluded", "payable", "account"}, "601127": {"before_plan"}}


def interval(quantity, rate, precision, tolerance):
    """Keep the six-decimal center when the tolerated width is coarser than the reported rate."""
    require(all(type(x) is int for x in (quantity, rate, precision, tolerance))
            and quantity > 0 and rate >= 0 and (precision, tolerance) in ((4, 4), (6, 6), (6, 4)),
            "Invalid turnover measurement")
    width = 10**(precision-tolerance)
    numerator = 200 * quantity * 10**precision
    if 2 * rate <= width:
        return None
    return [(numerator + 2 * rate + width - 1) // (2 * rate + width), numerator // (2 * rate - width)]


def position(code, role, digest, limits):
    if limits is None:
        return "unbounded"
    lower, upper = limits
    if lower > upper:
        return "empty"
    start, end = lower // BUCKET, upper // BUCKET
    if end - start + 1 > MAX_BINS:
        return "wide"
    # Compare only interval buckets. Never look up or infer the underlying public number.
    def stamp(group):
        return reference(code, CASES[code][0], role, max(1, group * BUCKET))[1]
    matched = [g for g in range(start, end + 1) if stamp(g) == digest]
    require(len(matched) <= 1, "Ambiguous bucket receipt")
    if not matched:
        return "outside"
    group, = matched
    return "inside" if lower <= group * BUCKET and (group+1)*BUCKET-1 <= upper else "boundary"


def compare(code, role, ref, amounts, bands):
    exact = [k for k, v in amounts.items() if reference(code, CASES[code][0], role, v) == ref]
    status = {}
    for label, bounds in bands.items():
        group = position(code, role, ref[1], bounds)
        verified = None
        if exact and bounds is not None:
            check = {bounds[0] <= amounts[k] <= bounds[1] for k in exact}
            require(len(check) == 1, "Competing exact positions")
            verified = check.pop()
            require((not verified or group not in {"outside", "empty"}) and (verified or group != "inside"),
                    "Exact and coarse bounds disagree")
        status[label] = dict(bucket=group, exact=verified)
    return dict(equal=sorted(exact), positions=status)


def verify(key, source, second, daily, claims):
    day, code = key
    d, label, symbol, side, _, volume, floating, total, price, rate, *_ = source
    c = code[:6]
    require((d, symbol) == key == (daily["trade_date"], daily["ts_code"])
            and (day, side) == CASES[c] and set(claims) == CLAIMS[c], "Changed dated publication assignment")
    alt_volume, alt_rate = units(second[1], 1), units(second[2], 10**6)
    free = units(daily["free_share"], 10000)
    amounts = dict(issued=total, unrestricted=floating, free=free)
    require(all(type(t) is int and t > 0 for t in amounts.values()), "Unknown original share units")
    bands = dict(first=interval(volume, rate, 4, 4), second=interval(alt_volume, alt_rate, 6, 4),
                 fine=interval(alt_volume, alt_rate, 6, 6))
    details = {k: compare(c, k, v, amounts, bands) for k, v in claims.items()}
    return dict(code=code, day=day, side=side, label=label, equal_quantities=volume == alt_volume,
                observations=pin([source, second, free]), measurements=details)


def inspect(base):
    data = load(base / ROOT / "distribution", OBSERVED)
    index = load(base / ROOT / "inventory", INVENTORY)
    require(data["host"] == "quantitative" and data["evidence"].keys() == SELECTED.keys()
            and data["claims"].keys() == CLAIMS.keys(), "Different public reading")
    pairs, days = pairing(base)
    second, metadata = batches(base, pairs, days)
    daily, sessions = primary(base, pairs)
    combined = pair_check(daily, second, days, metadata)
    picked = selection(combined["records"])
    require(days == sessions and pin(combined) == PAIRED and pin(picked) == PAIR, "Different 28 daily pairs")
    sides = [(a["code"][:6], b["code"][:6]) for a, b in picked if a["code"][:6] in CASES]
    require(sides == [("002357", "002358"), ("601126", "601127")], "Unmatched dates or controls")
    others, stamp = collect(base)
    original = load(base / AREA / "review", WINDOWS)
    require(stamp["proof"] == FULL and pin(measure(daily, others, days, original["records"])) == INDICATORS,
            "Changed original counts")
    results = {}
    for row in daily:
        day, _, code = row[:3]
        c = code[:6]
        if c not in CASES or day != CASES[c][0]:
            continue
        target = index["records"][c]
        require(target["end"] == day and row[3] == target["side"] and code not in results, "Wrong daily observation")
        key = day, code
        results[code] = verify(key, row, second[key], others[key], data["claims"][c])
    require(len(results) == 4, "Missing case or control")
    return dict(host="server", inputs=[OBSERVED, INVENTORY, PAIR, PAIRED, FULL, WINDOWS, INDICATORS],
                records=results, width=BUCKET, **SAFETY)


def counts(rows):
    entries = [v for item in rows.values() for v in item["measurements"].values()]
    return dict(observations=len(rows), references=len(entries), matches=Counter(k for e in entries for k in e["equal"]),
                boundaries={k: Counter(e["positions"][k]["bucket"] for e in entries)
                            for k in ("first", "second", "fine")})


def report(base=DEFAULT.parent, *, save=False):
    packet = inspect(base)
    require(pin(packet) == OUTCOME, "Changed share distribution comparison")
    if save:
        persist(base / ROOT / "allocation-check", packet)
    return dict(proof=OUTCOME, summary=counts(packet["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
