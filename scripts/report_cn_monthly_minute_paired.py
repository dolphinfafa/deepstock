"""Compare timestamps on the fixed 45 Shenzhen symbols without aligning amounts or shifting clocks."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path

from scripts.cn_monthly_minute_alternate import (
    CLOCK_240, LIST, NAMES, ORDER, PILOT, PILOT_PROOF, PROOFS, ROOT,
)
from scripts.cn_monthly_minute_daily import PROOFS as DAILY
from scripts.report_cn_monthly_minute_boundaries import PROOF as BOUNDARIES, trace
from scripts.report_cn_monthly_minute_volume import (
    BASE, PROOF as COMPARISON, SAFETY, STORE, boundaries, load, persist, pin, received, require, selected, ticks, timing,
)


PROOF = "171f5bbeba943850cca534b329729b0bdf2c4a677bd916acb049923c48ca5e06"


def clock(first, second):
    require(sorted(set(first)) == first and sorted(set(second)) == second and first and second
            and set(first) <= set(CLOCK_240) | {570} and set(second) <= set(CLOCK_240),
            "Unknown minute labels")
    common = set(first) - {570}
    combined = common | ({571} if 570 in first else set())
    a, b = common ^ set(second), combined ^ set(second)
    return dict(literal=not a, merged=not b, differences=sorted(a), with_union=sorted(b),
                identical_start=first[0] == second[0], joint_start=min(combined) == second[0],
                identical_last=first[-1] == second[-1], before_a=sum(t < 630 for t in first),
                before_b=sum(t < 630 for t in second), first_a=first[0], first_b=second[0],
                active_agrees=(first[0] < 630) == (second[0] < 630),
                ten_thirty=(630 in first) == (630 in second))


def cuts(periods, labels):
    details = trace(boundaries(periods, labels), labels)
    return dict(periods=len(details["intervals"]), literal=details["literal"], robust=details["robust"],
                inside=sum(len(s["interior"]) for s in details["intervals"]),
                begin=sum(s["literal_start"] for s in details["intervals"]),
                end=sum(s["literal_end"] for s in details["intervals"]),
                before=sum(s["before"] for s in details["intervals"]),
                after=sum(s["after"] for s in details["intervals"]))


def comparison(key, periods, prior, mark, reference, alternate, daily):
    symbol, day = key
    require((mark["symbol"], mark["day"]) == (prior["symbol"], prior["day"]) == key
            and alternate["day"] == reference["day"] == day and pin(reference) == mark["evidence"]
            and mark["earlier"] == pin(prior), "Changed selected observation")
    require(alternate["grid"] == "complete" and alternate["rows"] == 240
            and not any(alternate[k] for k in ("unexpected", "missing", "duplicate", "pause_missing", "fractional")),
            "Unexpected alternate grid")
    alt = ticks(alternate["positive"])
    require(alt and alt[0] == alternate["first"] and alt[-1] == alternate["last"]
            and alt[0] >= 571 and alternate["activity"] == len(alt) == 240-alternate["zero"]
            and sum(t < 630 for t in alt) == alternate["before_1030"], "Different alternate time mask")
    qty = Decimal(prior["daily_shares"])
    require(qty.is_finite() and int(qty) == qty > 0, "Wrong original quantity")
    result = {k: mark[k] for k in ("symbol", "day", "focus", "main", "control", "slot", "kind", "known", "issuer")}
    result.update(original=pin(mark), alternative=pin(alternate), available=mark["observed"],
                  verified=bool(mark.get("verified")), first=alt[0], last=alt[-1],
                  before=alternate["before_1030"], pause=alternate["paused"], positive_paused=alternate["paused_active"],
                  secondary_total=alternate["total"] == pin([symbol, day, int(qty)]), second_periods=cuts(periods, alt))
    require(bool(daily) == (mark["main"] or mark["control"]), "Different secondary daily coverage")
    if daily:
        require(key == (daily["symbol"], daily["day"]) and daily["status"] == "observed", "Changed daily key")
        result.update(daily=pin(daily), distributors_agree=daily["daily"], alternate_daily=alternate["total"] == daily["evidence"])
    if not mark["observed"]:
        require(symbol == PILOT and reference["grid"] == "absent_symbol", "Unknown missing identifier")
        return result
    old = ticks(reference["positive"])
    require(reference["grid"] == "complete" and old and old[0] == mark["first"], "Wrong original clock")
    result.update(old_periods=cuts(periods, old), clock=clock(old, alt),
                  equal_totals=alternate["total"] == reference["total"])
    return result


def inspect(base):
    original = base / STORE.name
    diagnostics = load(original / "boundaries", BOUNDARIES)
    days = load(original / "daily-audit", DAILY[False])
    old = load(original / "comparison", COMPARISON)
    extra = base / ROOT.name / "checks"
    pilot, current = load(extra, PILOT_PROOF), load(extra, PROOFS[3])
    require(current["host"] == "quantitative" and current["stage"] == 3 and
            current["inputs"] == [PILOT_PROOF, LIST, ORDER] and current["records"][0]["observations"] == pilot["records"],
            "Different alternate history")
    selected_names = sorted({r["symbol"] for r in diagnostics["records"] if r["main"]
                             and r["symbol"].endswith("SZ") and (r["focus"] or not r["verified"] or r["literal"])})
    require(pin(selected_names) == LIST and tuple(selected_names) == NAMES
            and sorted(r["symbol"] for r in current["records"]) == selected_names, "Changed exact security scope")
    primary = {(r["symbol"], v["day"]): v for r in received(base)["records"] for v in r["observations"]}
    secondary = {(r["symbol"], v["day"]): v for r in current["records"] for v in r["observations"]}
    distributor = {(r["symbol"], r["day"]): r for r in days["records"]}
    earlier = {(r["symbol"], r["day"]): r for r in old["records"]}
    prior, _, _ = selected(base)
    calendar = timing(base)
    require(sum(len(r["observations"]) for r in current["records"]) == len(secondary) == 227
            and set(secondary) == {k for k in prior if k[0] in NAMES}, "Unknown omitted or repeated session")
    observations = [comparison(k, calendar.get(k), prior[k], earlier[k], primary[k], secondary[k], distributor.get(k))
                    for k in sorted(secondary)]
    require(sum(r["main"] for r in observations) == 62 and sum(r["focus"] for r in observations) == 32
            and sum(r["control"] for r in observations) == 48, "Changed monthly comparisons")
    return dict(host="server", inputs=[BOUNDARIES, COMPARISON, DAILY[False], PILOT_PROOF, PROOFS[3]],
                records=observations, **SAFETY)


def profile(rows):
    available = [r for r in rows if r["available"]]
    measures = [r["clock"] for r in available]
    second = [v["second_periods"] for v in rows]
    first = [v["old_periods"] for v in available]
    return dict(total=len(rows), overlap=len(available), verified=sum(r["verified"] for r in available),
                first=Counter(r["first"] for r in rows), before=sum(bool(r["before"]) for r in rows),
                positive_paused=sum(r["positive_paused"] for r in rows),
                totals=sum(r["secondary_total"] for r in rows), cross=sum(r["equal_totals"] for r in available),
                daily=sum("daily" in r for r in rows), alt_daily=sum(r.get("alternate_daily", False) for r in rows),
                first_interior=sum(s["literal"] for s in first), first_robust=sum(s["robust"] for s in first),
                second_interior=sum(s["literal"] for s in second), second_robust=sum(s["robust"] for s in second),
                different_labels=sum(len(m["differences"]) for m in measures),
                different_union=sum(len(m["with_union"]) for m in measures),
                **{k: sum(m[k] for m in measures) for k in ("literal", "merged", "identical_start", "joint_start",
                                                              "identical_last", "active_agrees", "ten_thirty")})


def counts(data):
    rows = data["records"]
    monthly = [r for r in rows if r["main"]]
    groups = dict(all=rows, monthly=monthly, focus=[r for r in rows if r["focus"]],
                  pilot=[r for r in rows if r["symbol"] == PILOT],
                  ordinary=[r for r in rows if r["control"]], other=[r for r in rows if not (r["main"] or r["control"])],
                  exact=[r for r in monthly if r["verified"]], difference=[r for r in monthly if r["available"]
                  and not r["verified"]], interior=[r for r in monthly if r.get("old_periods", {}).get("literal")],
                  hour=[r for r in monthly if r["known"] == "0930_to_1030"])
    return {k: profile(s) for k, s in groups.items()}


def report(base=BASE, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Changed paired results")
    if save:
        persist(base / ROOT.name / "paired", doc)
    return dict(proof=PROOF, counts=counts(doc), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
