"""Compare the public endpoints with the original records without replacing a daily input."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_paired_endpoint_receipts import BUCKET, CATEGORIES, OUT, ROOT, SAFETY, imprint, persist
from scripts.report_cn_paired_distributions import (
    AREA, DEFAULT, FULL, INDICATORS, INVENTORY, MAX_BINS, PAIRED, PAIR, WINDOWS, batches, collect, interval, load,
    measure, pair_check, pairing, pin, primary, require, selection, units,
)


OUTCOME = "b1c44d237e8f3f7205483ecb70dc7d4a33474a11b1e8602d921fce7732050f9e"


def bound(stamp, ref, limits):
    if limits is None:
        return "unbounded"
    lo, hi = limits
    if lo > hi:
        return "empty"
    low, high = lo // BUCKET, hi // BUCKET
    if high-low >= MAX_BINS:
        return "wide"
    # At most one comparison per coarse band, never search for an individual share number.
    matches = [g for g in range(low, high+1) if stamp(BUCKET*g)[1] == ref[1]]
    require(len(matches) <= 1, "Ambiguous public band")
    if not matches:
        return "outside"
    g, = matches
    return "inside" if lo <= g*BUCKET and (g+1)*BUCKET-1 <= hi else "boundary"


def cross(stamp, ref, amounts, ranges):
    exact = sorted(k for k, v in amounts.items() if stamp(v) == ref)
    checks = {}
    for field, limits in ranges.items():
        band = bound(stamp, ref, limits)
        verified = None
        if exact and limits is not None:
            answers = {limits[0] <= amounts[k] <= limits[1] for k in exact}
            require(len(answers) == 1, "Different exact counts")
            verified = answers.pop()
            require((not verified or band not in {"outside", "empty"}) and (verified or band != "inside"),
                    "Inconsistent interval reference")
        checks[field] = dict(band=band, exact=verified)
    return dict(equal=exact, positions=checks)


def record(key, source, second, daily, scope):
    day, symbol = key
    code = symbol[:6]
    d, label, instrument, side, _, vol, floating, issued, _, rate, *_ = source
    require((d, instrument) == key == (daily["trade_date"], daily["ts_code"]) and scope["end"] == day,
            "Different market observation")
    alt, alt_rate = units(second[1], 1), units(second[2], 10**6)
    free = units(daily["free_share"], 10000)
    amounts = dict(issued=issued, unrestricted=floating, free=free)
    require(all(type(v) is int and v > 0 for v in amounts.values()), "Invalid archived shares")
    ranges = dict(first=interval(vol, rate, 4, 4), second=interval(alt, alt_rate, 6, 4),
                  fine=interval(alt, alt_rate, 6, 6))
    matches = {}
    for number, info in sorted(scope["publications"].items()):
        require(info["publication"] < day and set(info["claims"]) == {"before", "after"}, "Invalid publication day")
        states = {}
        for state, row in info["claims"].items():
            require(set(row) == set(CATEGORIES), "Missing printed value")
            states[state] = {}
            for field, ref in row.items():
                def stamp(v):
                    return imprint(code, day, number, state, field, v)
                states[state][field] = cross(stamp, ref, amounts, ranges)
        matches[number] = dict(dates=info["dates"], kind=info["kind"], publication=info["publication"], states=states)
    return dict(code=symbol, day=day, label=label, side=side, observations=pin([source, second, free]),
                volumes_equal=vol == alt, other_notices=len(scope["unresolved"]), publications=matches)


def inspect(base):
    received = load(base / ROOT / "public-ends", OUT)
    public = received["records"]
    scope = load(base / ROOT / "inventory", INVENTORY)["records"]
    pairs, days = pairing(base)
    second, metadata = batches(base, pairs, days)
    daily, sessions = primary(base, pairs)
    combined = pair_check(daily, second, days, metadata)
    picked = selection(combined["records"])
    require(days == sessions and pin(combined) == PAIRED and pin(picked) == PAIR, "Different dated pairs")
    require(received["host"] == "quantitative" and scope.keys() == public.keys() ==
            {e["code"][:6] for pair in picked for e in pair} and len(public) == 56, "Changed paired issuers")
    others, stamp = collect(base)
    original = load(base / AREA / "review", WINDOWS)
    require(stamp["proof"] == FULL and pin(measure(daily, others, days, original["records"])) == INDICATORS,
            "Changed original counts")
    results = {}
    for row in daily:
        day, _, symbol, side = row[:4]
        code = symbol[:6]
        if code not in scope or scope[code]["end"] != day:
            continue
        key = day, symbol
        require(scope[code]["side"] == side and code not in results, "Unexpected pair member")
        results[code] = record(key, row, second[key], others[key], public[code])
    require(results.keys() == public.keys(), "Missing case or peer")
    return dict(host="server", sources=[OUT, INVENTORY, PAIR, PAIRED, FULL, WINDOWS, INDICATORS],
                records=results, width=BUCKET, **SAFETY)


def counts(packet):
    rows = list(packet["records"].values())
    selected = [r for r in rows if r["publications"]]
    notices = [pub for line in rows for pub in line["publications"].values()]
    closing = [pub["states"]["after"] for pub in notices]
    return dict(issuers=len(rows), with_values=Counter(r["side"] for r in selected),
                missing=sum(not r["publications"] for r in rows),
                notices=len(notices), dated=sum(bool(r["dates"]) for r in notices),
                equal_issued=sum("issued" in r["issued"]["equal"] for r in closing),
                equal_unrestricted=sum("unrestricted" in r["open"]["equal"] for r in closing),
                equal_both=sum("issued" in r["issued"]["equal"] and "unrestricted" in r["open"]["equal"] for r in closing),
                unrestricted={k: Counter(str(r["open"]["positions"][k]["exact"]) for r in closing)
                              for k in ("first", "second", "fine")})


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == OUTCOME, "Changed market or document comparison")
    if save:
        persist(base / ROOT / "paired-ends", data)
    return dict(proof=OUTCOME, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
