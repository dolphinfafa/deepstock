"""Test the fixed peer dates against original C1 fields and windows, preserving prior counts."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.report_cn_component_profiles import MODES as CLOCKS
from scripts.report_cn_monthly_field_uses import (
    AREA, DEFAULT, GRID, INDICATORS, MATRIX,
    PAIRED, PROFILE, PROOF as PREVIOUS, SAFETY, SCOPE, WINDOWS, counters, exchange_symbol, grid,
    load, measure, persist, pin, profiles, require,
)
from scripts.report_cn_paired_rate_scale import RESULT as SCALE, ROOT, inspect as scales
from scripts.report_cn_turnover_alignment import (
    FULL, batches, collect, measure as indicators, pairing, primary,
)


PROOF = "973469835f70f8bd301720c5b89b6fa6c5f537cd10388b0f89e4adbf02208fd4"


def dated(pair, quote, item, peer):
    day, label, case, other = pair
    require((day, other) == (peer["day"], peer["code"]) == (quote["day"], quote["code"])
            == (item["day"], item["code"]) and item["group"] == quote["group"] == peer["side"] == "peer"
            and item["kind"] == label == peer["label"] == quote["label"] and case != other
            and peer["close"] == quote["within_rate"] and peer["source"] == quote["proof"]
            and peer["floating"]["wide"] == quote["second_fits4"], "Wrong control on date")
    checks = {k: item[k] for k in ("daily_market", "price_same", "own_float", "own_total", "rate", "free_rate")}
    checks.update(price=quote["price"], quantity=quote["shares"], other_fits=quote["second_fits4"],
                  other_fine=quote["second_fits6"], different=not quote["within_rate"])
    require(checks["daily_market"] and checks["rate"] and quote["first_fits4"] and not peer["invalid"],
            "Original control is no longer clear")
    return dict(day=day, code=other, case=case, observed=pin([quote, item, peer]), **checks)


def controls(base):
    pairs, days = pairing(base)
    other, meta = batches(base, pairs, days)
    raw, calendar = primary(base, pairs)
    paired = measure(raw, other, days, meta)
    info, stamp = collect(base)
    original = load(base / AREA / "review", WINDOWS)
    results = indicators(raw, info, days, original["records"])
    check = scales(base)
    require(days == calendar and stamp["proof"] == FULL and pin(paired) == PAIRED
            and pin(results) == INDICATORS and pin(check) == SCALE, "Control source changed")
    joined = {(q["day"], q["code"]): (q, m) for q, m in zip(paired["records"], results["records"], strict=True)}
    rows = []
    for pair, (case, peer) in zip(pairs, check["records"], strict=True):
        key = pair[0], pair[2]
        require(key == (case["day"], case["code"]) and joined[key][0]["group"] == "case", "Reassigned pair")
        rows.append(dated(pair, *joined[pair[0], pair[3]], peer))
    require(len(rows) == len({(r["day"], r["code"]) for r in rows}) == 367 and
            len(joined) == 2*len(rows) and len(set(days)) == len(days) and days == sorted(days),
            "Unexpected pairing or calendar")
    return rows, {d: i for i, d in enumerate(days)}


def uses(observed, issuer, cutoff, positions):
    hits = []
    for index, row in observed:
        distance = positions[cutoff] - positions[row["day"]]
        if 0 <= distance < 250:
            require(row["code"] == exchange_symbol(issuer, row["day"]), "Historical code changed")
            hits.append([index, distance])
    return hits


def inspect(base):
    records, positions = controls(base)
    old = load(base / AREA / "field_uses", PREVIOUS)
    excluded = {(r["day"], r["historical"]) for r in old["daily"]}
    require(all((r["day"], r["code"]) not in excluded for r in records), "A control was also flagged")
    select = defaultdict(list)
    for i, r in enumerate(records):
        if r["different"]:
            select[r["code"]].append((i, r))
    entries = grid(base)["entries"]
    matrix, _ = profiles(base, entries)
    prior = {(r["code"], r["cutoff"]): r for r in old["records"]}
    clocks = {k: counters(matrix, k)["with_objections"] for k in CLOCKS}
    quoted = matrix["cutoff/normal_quoted"]
    require(len(entries) == 253720 and quoted.sum() == 231696 and
            (clocks["cutoff_issuer"] & quoted).sum() == 581, "Different activity profile")
    months = []
    for i, row in enumerate(entries):
        issuer, cutoff = row[:2]
        if issuer not in select:
            continue
        window = uses(select[issuer], issuer, cutoff, positions)
        if not window:
            continue
        original = prior.get((issuer, cutoff))
        flags = {k: bool(v[i]) for k, v in clocks.items()}
        require(flags == (original["clock"] if original else dict.fromkeys(CLOCKS, False)),
                "Changed prior issue set")
        months.append(dict(issuer=issuer, cutoff=cutoff, normal=bool(quoted[i]), quoted=bool(matrix["cutoff/quoted"][i]),
                           complete=bool(matrix["250/cutoff_issuer/with_positive"][i]), original=flags,
                           earlier=bool(original and original["trace"]), window=window))
    require({i for r in months for i, _ in r["window"]} == {i for i, r in enumerate(records) if r["different"]}
            and len(months) == len({(r["issuer"], r["cutoff"]) for r in months}), "Dropped date or repeated control")
    return dict(host="server", sources=[SCOPE, FULL, INDICATORS, WINDOWS, PAIRED, SCALE, GRID, MATRIX, PROFILE, PREVIOUS],
                controls=records, months=months, **SAFETY)


def population(rows):
    total = Counter()
    for r in rows:
        ages = [k for _, k in r["window"]]
        total["months"] += 1
        total["long_uses"] += len(ages)
        total["short"] += min(ages) < 20
        total["short_uses"] += sum(k < 20 for k in ages)
        total["today"] += 0 in ages
        total["prior_trace"] += r["earlier"]
        total["complete"] += r["complete"]
        for key in CLOCKS:
            total[key+"_new"] += not r["original"][key]
    return dict(total)


def counts(packet):
    dates = packet["controls"]
    failed = [r for r in dates if r["different"]]
    months = packet["months"]
    return dict(controls=len(dates), differences=len(failed), issuers=len({r["code"] for r in failed}),
                checks=dict(Counter(k for r in failed for k, v in r.items() if v is True)), all=population(months),
                quoted=population([r for r in months if r["quoted"]]), normal=population([r for r in months if r["normal"]]))


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Different control dates or months")
    if save:
        persist(base / ROOT / "control-dates", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
