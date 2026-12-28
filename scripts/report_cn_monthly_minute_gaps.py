"""Match frozen omitted-minute and single-stamp tests to the original daily quantities."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path

from scripts.cn_monthly_minute_gaps import PROOF as DIAGNOSTIC, TRANSFER, split
from scripts.report_cn_monthly_minute_volume import (
    BASE, CLOCK, PROOF as COMPARISON, SAFETY, STORE, load, persist, pin, received, require, selected, ticks,
)


PROOF = "4d5b09ebfd648ad87d2fd636aa42e1abf6c32d43e2c1325ee43a52a534d5e817"


def packet(base):
    root = base / STORE.name / "diagnostics"
    head = load(root, TRANSFER)
    data = {k: v for k, v in head.items() if k not in ("ordered", "proof")}
    data["records"] = [r for key in head["ordered"] for r in load(root, key)["records"]]
    require(pin(data) == DIAGNOSTIC and split(data) == head, "Different diagnostic blocks")
    return data


def match(detail, volume, symbol, daily):
    require(detail["source"] == pin(volume) and volume["day"] == detail["day"], "Changed source volume")
    if volume["grid"] == "absent_symbol":
        require(set(detail) == {"day", "source"}, "Unexpected missing identifier")
        return dict(category="absent")
    labels = ticks(volume["positive"])
    gaps = detail["omitted"]
    require(gaps == sorted(set(gaps)) and len(gaps) == volume["missing"] and set(gaps) <= set(CLOCK)
            and not set(gaps).intersection(labels) and labels and volume["first"] == labels[0]
            and volume["last"] == labels[-1] and volume["grid"] == ("partial" if gaps else "complete")
            and set(detail["variants"]) == {"auction", "first", "last"}, "Changed minute clock")
    amount = Decimal(daily)
    require(amount.is_finite() and amount == int(amount) > 0, "Non-integral original quantity")
    wanted = pin([symbol, volume["day"], int(amount)])
    exact = volume["total"] == wanted
    tests = []
    for k, t in (("auction", 570), ("first", labels[0]), ("last", labels[-1])):
        pair = detail["variants"][k]
        if t in gaps:
            require(pair is None, "Unobserved clock variant")
        elif t not in labels:
            require(pair == [], "Unexpected effect of zero-volume label")
        else:
            require(type(pair) is list and len(pair) == 2 and len(set(pair+[volume["total"]])) == 3
                    and all(type(h) is str and len(h) == 64 for h in pair), "Missing nonzero quantity test")
            if wanted in pair:
                tests.append(k+("_subtract" if pair[0] == wanted else "_add"))
    return dict(category="partial" if gaps else "exact" if exact else "different", gaps=gaps,
                before=sum(t < labels[0] for t in gaps), adjacent=labels[0]-1 in gaps,
                later=sum(t > labels[0] for t in gaps), first=labels[0], auction=570 in labels,
                equal=exact, matches=tests)


def inspect(base):
    earlier = load(base / STORE.name / "comparison", COMPARISON)
    selected_rows, _, _ = selected(base)
    volumes, details = [{(s["symbol"], v["day"]): v for s in p["records"] for v in s["observations"]}
                        for p in (received(base), packet(base))]
    require(volumes.keys() == details.keys() == selected_rows.keys() and len(volumes) == 1852,
            "Different development dates")
    results = []
    for row in earlier["records"]:
        k = row["symbol"], row["day"]
        previous, current, detail = selected_rows[k], volumes[k], details[k]
        require(pin(previous) == row["earlier"] and pin(current) == row["evidence"], "Changed volume source")
        tests = match(detail, current, k[0], previous["daily_shares"])
        require(tests.get("equal") == row.get("exact") and (tests["category"] == "exact") == bool(row.get("verified")),
                "Conflicting original sums")
        kept = {f: row[f] for f in ("symbol", "day", "slot", "main", "control", "focus", "known", "issuer")}
        results.append(dict(kept, venue=k[0][-2:], source=pin(row), checks=pin(detail), **tests))
    return dict(host="server", inputs=[COMPARISON, DIAGNOSTIC, TRANSFER], records=results, **SAFETY)


def summarize(group):
    partial = [r for r in group if r["category"] == "partial"]
    tested = [r for r in group if "matches" in r]
    return dict(total=len(group), states=Counter(r["category"] for r in group),
                omitted=Counter(t for r in partial for t in r["gaps"]), first=Counter(r["first"] for r in partial),
                later=sum(r["later"] for r in partial), adjacent=sum(r["adjacent"] for r in partial),
                before=sum(r["before"] for r in partial), literal=Counter(r["known"] for r in partial),
                partial_issuer=sum(r["issuer"] for r in partial),
                auction=sum(r["auction"] for r in tested), alternatives=sum(bool(r["matches"]) for r in tested),
                hypotheses=Counter(key for r in tested for key in r["matches"]),
                aligned=Counter(r["category"] for r in tested if r["matches"]))


def counts(packet):
    rows = packet["records"]
    groups = dict(all=rows, focus=[r for r in rows if r["focus"]], monthly=[r for r in rows if r["main"]],
                  later=[r for r in rows if r["main"] and not r["focus"]], ordinary=[r for r in rows if r["control"]],
                  other=[r for r in rows if not r["main"] and not r["control"]])
    for venue in ("SH", "SZ"):
        subset = [r for r in rows if r["venue"] == venue]
        for main in (False, True):
            groups[venue+("_monthly" if main else "_outside")] = [r for r in subset if r["main"] == main]
    return {k: summarize(v) for k, v in groups.items()}


def report(base=BASE, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Different single-minute test")
    if save:
        persist(base / STORE.name / "gap-review", doc)
    return dict(proof=PROOF, counts=counts(doc), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
