"""Check the original 576 comparisons at distinct share and lot resolutions. No tolerance or overrides."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

from deepstock.data.store import ROOT as PROJECT
from scripts.cn_monthly_isolated_close import PROOF as LATE, SAMPLE
from scripts.cn_monthly_minute_daily import PLAN
from scripts.cn_monthly_volume_resolution import KEYS, ORIGINAL, PROOF as RESOLUTION, ROOT, bucket
from scripts.report_cn_monthly_priority_checks import (
    BASE, BOOK, DAILY, HALTS, SAFETY, STORE, alternate, bounds, display, load, persist, pin, plan, read_one, received,
    require,
)


RULE = "d8a742a4d235eeada40a65a46e6b3e070242f241958f1d16e19b9a6ef452b81f"
PROOF = "2dad0db9a34e790008c1f4ab42f7b56e769ff0b379f4edaf78b2cc9b8fad577c"


def policy():
    raw = (PROJECT / "config/cn_monthly_c1_v1.json").read_bytes().replace(b"\r\n", b"\n")
    book = json.loads(raw, parse_float=Decimal)["book"]
    require(sha256(raw).hexdigest() == RULE and book["lot_shares"] == 100
            and book["capacity_fraction_prior_volume"] == Decimal("0.01"), "Different registered unit convention")


def compare(s, d, amount, profile):
    ref = display(s, d, amount)
    identical = ref["shares"] == profile["shares"]
    nearest = ref["nearest"] == profile["nearest"]
    floored = ref["floor"] == profile["floor"]
    large = bucket(s, d, amount) == profile["bucket"]
    tied = ref["tie"] or profile["tie"]
    interval = bounds(ref, profile)
    require((not identical or nearest and floored and large and ref["tie"] == profile["tie"])
            and (not floored or large), "Inconsistent nested share totals")
    return dict(equal=identical, nearest=nearest, floor=floored, bucket=large, tie=tied,
                range=interval, limited=not identical and interval is not None)


def trace(earlier, row, first, second, primary, extra):
    s, d = earlier["symbol"], earlier["day"]
    require(d == row["day"] and earlier["main"] == row["main"] and (first == second) == earlier["daily_equal"],
            "Different original or control day")
    result = dict(symbol=s, day=d, main=row["main"], grid=earlier["grid"], slot=earlier["slot"],
                  focus=earlier["focus"], source=pin(earlier), evidence=pin(row), daily_same=first == second)
    for k, orig, a, b in (("primary", primary, "minute_daily", "second_daily"),
                          ("alternate", extra, "alternate_primary", "alternate_secondary")):
        item = row[k]
        if item is None:
            require(earlier[a] is None and earlier[b] is None and (orig is None or orig["grid"] == "absent_symbol"),
                    "Missing minute totals")
            result[k] = None
            continue
        require(orig and orig["day"] == d and pin(orig) == item["source"] and item["grid"] == orig["grid"]
                and orig["total"] == item["shares"], "Wrong grid or date")
        daily, other = [compare(s, d, v, item) for v in (first, second)]
        require(daily["equal"] == earlier[a] and other["equal"] == earlier[b], "Different native comparison")
        result[k] = dict(first=daily, second=other, odd_labels=item["odd_labels"], odd_total=item["odd_total"],
                         isolated=item["only_close"], closing_odd=item["close_odd"])
    return result


def read_quantities(base):
    schedule, claims, _, _ = plan(base)
    verified = load(base / STORE.name / "daily-audit", DAILY[False])
    require(pin(schedule) == PLAN and len(verified["records"]) == 576, "Different earlier daily source")
    daily = {(r["symbol"], r["day"]): r for r in verified["records"]}
    result = {}
    for block, original in zip(schedule["calls"], verified["receipts"], strict=True):
        group, version = read_one(base / STORE.name / "daily", block)
        require(version == original, "Changed receipt")
        s = block["symbol"]
        for d, (state, amount) in group.items():
            old = daily[s, d]
            v = Decimal(claims[s, d]["daily_shares"])
            require(state == old["status"] == "observed" and old["evidence"] == pin([s, d, amount])
                    and v.is_finite() and v == int(v) > 0 and (s, d) not in result, "Invalid daily shares")
            result[s, d] = (int(v), amount)
    require(result.keys() == daily.keys() == claims.keys(), "Omitted daily observation")
    return result


def inspect(base):
    policy()
    folder = base / ROOT.name
    windows = load(folder / "checks", RESOLUTION)
    end = load(folder / "late", LATE)
    require(windows["host"] == end["host"] == "quantitative" and end["inputs"] == [RESOLUTION, pin(SAMPLE)]
            and windows["inputs"] == [KEYS, ORIGINAL[4], alternate.PROOFS[3]], "Different sources or scope")
    dates = load(base / BOOK / "dates", HALTS)["records"]
    original = {(r["symbol"], r["day"]): r for v in dates for r in (v, v["prior"]) if r}
    require(pin(sorted([s, d, int(v["main"])] for (s, d), v in original.items())) == KEYS,
            "Unexpected registered selection")
    totals = read_quantities(base)
    first, second = [{(r["symbol"], v["day"]): v for r in obj["records"] for v in r["observations"]}
                     for obj in (received(base), load(base / alternate.ROOT.name / "checks", alternate.PROOFS[3]))]
    late = {(r["symbol"], r["day"]): r for r in end["records"]}
    rows = []
    for group in windows["records"]:
        for r in group["dates"]:
            k = group["symbol"], r["day"]
            item = trace(original[k], r, *totals.pop(k), first[k], second.get(k))
            more = late.pop(k, None)
            if more:
                require(more["first"]["identity"] == pin(r["primary"]) and more["main"] == item["main"]
                        and item["primary"]["isolated"] == item["main"] and item["alternate"] is None,
                        "Different isolated observations")
                item["late"] = dict(observation=pin(more), same=more["same"], first=more["first"]["afternoon"],
                                    second=more["second"]["afternoon"], last=more["second"]["last"])
            rows.append(item)
    require(len(rows) == 576 and not totals and not late and sum("late" in r for r in rows) == 4,
            "Incomplete comparison")
    return dict(host="server", inputs=[RULE, RESOLUTION, LATE, HALTS, DAILY[False]], records=rows, **SAFETY)


def profile(rows, *, source="primary", daily="first"):
    items = [r[source] for r in rows if r[source]]
    tests = [r[daily] for r in items]
    return dict(days=len(rows), seen=len(items), counts=Counter({k: sum(t[k] for t in tests)
                for k in ("equal", "nearest", "floor", "tie", "limited", "bucket")}),
                limits=Counter(str(t["range"]) for t in tests if t["limited"]),
                odd=sum(r["odd_total"] for r in items), isolated=sum(r["isolated"] for r in items),
                all_round=sum(not r["odd_labels"] for r in items))


def counts(rows):
    main = [r for r in rows if r["main"]]
    prior = [r for r in rows if not r["main"]]
    groups = dict(all=rows, disputed=main, ordinary=prior, verified=[r for r in main if r["grid"] == "exact"],
                  full_difference=[r for r in main if r["grid"] == "different"],
                  partial=[r for r in main if r["grid"] == "partial"],
                  other_difference=[r for r in prior if r["grid"] == "different"],
                  exceptions=[r for r in main if r["focus"] and r["grid"] != "exact"])
    return {name: {key: {d: profile(group, source=key, daily=d) for d in ("first", "second")}
                   for key in ("primary", "alternate")} for name, group in groups.items()}


def report(base=BASE, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Different share comparisons")
    if save:
        persist(base / ROOT.name / "verified", doc)
    return dict(proof=PROOF, counts=counts(doc["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
