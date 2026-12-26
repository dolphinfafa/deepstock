"""Reconcile retained band exceptions to the immediately preceding session, never to a later price."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
from functools import lru_cache
import gzip
import json
from pathlib import Path

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.report_cn_band_precision import (
    ISSUES, ORDINARY, SESSION_SHA, TIES, as_fen, compare, examination, location, pin, pinned_sessions, require,
)

FIXED = "354cba68adae319cec494de43319c41a97730631d0583775655ad55b6a4ac565"
TAGS = {"ambiguous", "sub_fen_observation", "wide_pair", "unexplained"} | TIES


def relation(current, prior):
    if not current or not prior:
        return "absent"
    require(type(current) in (float, int) and type(prior) in (float, int), "Invalid adjustment fields")
    a, b = Decimal(str(current)), Decimal(str(prior))
    require(a.is_finite() and b.is_finite() and min(a, b) > 0, "Invalid adjustment factors")
    return "same" if a == b else "changed"


def previous(row, daily, limit, before, factor, old_factor):
    day, symbol, kind, raw, compared, slot, listing, mature, held = row
    require(examination(daily, limit) == (kind, raw, compared), "Changed original reference comparison")
    x = dict(day=day, symbol=symbol, method=kind, observed=raw, slot=slot, mature=mature,
             held=held, prior_method=None, prior_location=None, factor=None)
    if listing or not before:
        return dict(x, reference="listing" if listing else "unavailable")
    require(before["ts_code"] == daily["ts_code"] == limit["ts_code"] == symbol
            and before["trade_date"] < day == daily["trade_date"] == limit["trade_date"], "Wrong day or code")
    x["factor"] = relation(factor, old_factor)
    past, ref = as_fen(before["close"]), as_fen(daily["pre_close"])
    if min(past, ref) <= 0:
        return dict(x, reference="unknown")
    x["reference"] = "same" if past == ref else "one_fen" if abs(past - ref) == 1 else "larger"
    up, down = as_fen(limit["up_limit"]), as_fen(limit["down_limit"])
    if min(up, down) > 0:
        method, endpoints = compare(past, up, down)
        x["prior_method"] = method
        x["prior_location"] = location(as_fen(daily["open"]), *endpoints) if endpoints else None
    return x


def review(folder, source):
    packet = json.loads(gzip.decompress((folder / "bands" / (FIXED + ".json.gz")).read_bytes()))
    require(pin(packet) == FIXED and packet["base"] == SESSION_SHA and packet["strategy_input_approved"] is False,
            "Wrong original arithmetic review")
    rows = [r for r in packet["records"] if r[2] in TAGS]
    require(len(rows) == len(set((r[0], r[1]) for r in rows)) == 349, "Wrong exceptional cohort")
    _, days, names, read = pinned_sessions(source)
    identities = {n["ts_code"]: n["list_date"] for n in names}
    selected = {r[1] for r in rows}

    @lru_cache(maxsize=6)
    def table(d, api):
        data = [v for v in read(d, api) if v["ts_code"] in selected]
        indexed = {v["ts_code"]: v for v in data}
        require(len(indexed) == len(data), "Repeated same-issuer observation")
        return indexed

    out = []
    for row in rows:
        day, code = row[:2]
        i = days.index(day)
        require(identities[code] <= day and exchange_symbol(code, day) == code
                and (day == identities[code]) == row[6], "Changed security mapping")
        b = table(day, "daily")[code]
        limits = table(day, "stk_limit")[code]
        prior = old = earlier = None
        if i and not row[6] and days[i-1] >= identities[code] and exchange_symbol(code, days[i-1]) == code:
            earlier = days[i-1]
            prior = table(earlier, "daily").get(code)
            old = table(earlier, "adj_factor").get(code, {}).get("adj_factor")
            require(not prior or prior["trade_date"] == earlier, "Skipped adjacent session")
        current = table(day, "adj_factor").get(code, {}).get("adj_factor")
        out.append(dict(previous(row, b, limits, prior, current, old), prior_day=earlier))
    return out


def totals(rows):
    return dict(count=len(rows), issuers=len({v["symbol"] for v in rows}), dates=len({v["day"] for v in rows}),
                reference=Counter(v["reference"] for v in rows),
                joint=Counter("_".join([v["reference"], v["factor"] or "none", v["prior_method"] or "none"])
                              for v in rows),
                change_in_equality=sum(v["prior_location"] is not None and v["observed"] != v["prior_location"]
                                       for v in rows),
                prior_ordinary=sum(v["prior_method"] in ORDINARY for v in rows),
                slots=Counter(v["slot"] or "other" for v in rows))


def report(base, *, save=False):
    folder = base / ISSUES
    rows = review(folder, base / DEFAULT.name)
    packet = dict(checks=FIXED, records=rows, strategy_input_approved=False, holdout_locked=True,
                  outcomes_examined=False)
    if save:
        persist(folder / "previous", packet)
    groups = {k: [v for v in rows if v["method"] == k] for k in sorted(TAGS)}
    groups["monthly_mature"] = [v for v in rows if v["mature"] and v["slot"]]
    groups["withheld"] = [v for v in rows if v["held"] and v["held"] != "quoted_regular"]
    return dict(total=totals(rows), groups={k: totals(v) for k, v in groups.items()}, checks=pin(packet),
                strategy_input_approved=False, holdout_locked=True, outcomes_examined=False, input_changes=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save), sort_keys=True))
