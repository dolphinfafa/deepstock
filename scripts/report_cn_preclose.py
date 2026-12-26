"""Reconcile external previous-close observations against both references without substituting either."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
from functools import lru_cache
import gzip
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_preclose import AREA, DEFAULT, SCOPE, compare_archive, pin, pinned_sessions, require, subjects
from scripts.report_cn_band_pairs import (
    AREA as ORIGINAL, RESULT as PRIMARY, ORDINARY, as_fen, compare, exchange_symbol, rounded,
)

RECEIPTS = "6df3dfc551f8b450c4ff29e1557d82675c7992fbc115d9eb214695da8414efe4"
RESULT = "82eb3644a78cc76a19e4e115b7f6ee5aa7f9a688a10fab376372f28c52de49d6"


def position(ref, alternate, state, hi, lo, previous):
    """Only compare independent observations. Do not infer an exchange status from a match."""
    require(ref > 0 and state in ("empty", "missing", "nonpositive", "fractional", "integer"),
            "Wrong reference or external state")
    out = dict(state=state, same=alternate == ref, prior_agrees=None if previous is None else alternate == previous,
               pair=None, prior=None, mixed={}, neighbours=[], symmetric44=None)
    if hi <= 0 or lo <= 0:
        return out
    if state == "integer":
        require(alternate is not None and alternate == int(alternate) and alternate > 0, "Bad daily value")
        out["pair"] = compare(int(alternate), hi, lo)[0]
    out["symmetric44"] = (hi, lo) == (rounded(ref, 144), rounded(ref, 56))
    for w in (5, 10):
        for k in (-1, 0, 1):
            if ref + k > 0 and (rounded(ref + k, 100 + w), rounded(ref + k, 100 - w)) == (hi, lo):
                out["neighbours"].append([w, k])
    if previous is not None:
        require(previous > 0, "Invalid prior close")
        out["prior"] = compare(previous, hi, lo)[0]
        if previous != ref:
            for w in (5, 10):
                left, right = 100 + w, 100 - w
                out["mixed"][str(w)] = dict(
                    today_upper=(hi, lo) == (rounded(ref, left), rounded(previous, right)),
                    today_lower=(hi, lo) == (rounded(previous, left), rounded(ref, right)))
    return out


def earlier(day, symbol, days, listed, table):
    """Use one prior exchange date only. An old or new identity cannot supply a missing close."""
    ix = days.index(day)
    if not ix or symbol not in listed or days[ix - 1] < listed[symbol]:
        return None
    row = table(days[ix - 1], "daily").get(symbol)
    if row is None:
        return None
    require(row["trade_date"] == days[ix - 1] and row["ts_code"] == symbol, "Wrong prior identity or date")
    return as_fen(row["close"])


def identities(names, day, previous):
    """Keep the name effective on this date without changing the source row or bridging a code change."""
    active = [n for n in names if n["list_date"] <= day and (not n["delist_date"] or day < n["delist_date"])]
    result = {}
    for n in active:
        code = exchange_symbol(n["ts_code"], day)
        require(code not in result, "Ambiguous active exchange identity")
        continuity = previous and exchange_symbol(n["ts_code"], previous) == code
        result[code] = n["list_date"] if continuity else day
    return result


def read_primary(base):
    packet = json.loads(gzip.decompress((base / ORIGINAL / "review" / (PRIMARY + ".json.gz")).read_bytes()))
    require(pin(packet) == PRIMARY and packet["holdout_locked"] and not packet["outcomes_examined"]
            and not packet["strategy_input_approved"], "Changed paired comparison")
    records = {(r["day"], r["symbol"]): r for r in packet["records"]}
    require(len(records) == 349, "Changed primary coverage")
    return records


def inspect(base):
    probe, later, controls = subjects(base)
    values, meta = compare_archive(base, [("probe", probe), ("full", later)])
    require(len(values) == meta["documents"] == 698 and meta["receipts"] == RECEIPTS, "Changed daily evidence")
    cases = read_primary(base)
    _, days, names, read = pinned_sessions(base / DEFAULT.name)

    @lru_cache(maxsize=2)
    def on_date(day):
        i = days.index(day)
        return identities(names, day, days[i - 1] if i else None)

    @lru_cache(maxsize=4)
    def table(day, method):
        rows = read(day, method)
        indexed = {v["ts_code"]: v for v in rows}
        require(len(indexed) == len(rows), "Repeated endpoint")
        return indexed

    records = []
    for day, case, control in controls:
        orig = cases.pop((day, case))
        listed = on_date(day)
        for code in (case, control):
            bar, limit = table(day, "daily")[code], table(day, "stk_limit")[code]
            require(day == bar["trade_date"] == limit["trade_date"] and case[-2:] == code[-2:]
                    and code in listed, "Changed daily symbol or date")
            ref = as_fen(bar["pre_close"])
            previous = earlier(day, code, days, listed, table)
            hi, lo = (as_fen(limit[k]) for k in ("up_limit", "down_limit"))
            method = compare(ref, hi, lo)[0] if min(hi, lo) > 0 else "sub_fen_observation"
            alt, status, flags = values.pop((day, code))
            check = position(ref, alt, status, hi, lo, previous)
            if code == case:
                require(method == orig["method"] and ((previous is None) == (orig["earlier"] in
                        ("unavailable", "listing"))) and ((ref == previous) == (orig["earlier"] == "same")),
                        "Earlier comparison changed")
            else:
                require(method in ORDINARY, "Non-ordinary control")
            records.append(dict(day=day, symbol=code, target=case, method=method,
                                weekday=date.fromisoformat(day).weekday(), risk=flags[1],
                                factor=orig["factor"] if code == case else None,
                                prior_state="absent" if previous is None else "same" if ref == previous else "different",
                                **check))
    require(not cases and not values, "Missing paired daily observations")
    return dict(scope=SCOPE, original=PRIMARY, receipts=RECEIPTS, rows=records,
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)


def counts(rows):
    return dict(count=len(rows), names=len({v["symbol"] for v in rows}), dates=len({v["day"] for v in rows}),
                same=sum(v["same"] for v in rows), status=Counter(v["state"] for v in rows),
                location=Counter(v["symbol"][-2:] for v in rows), st=Counter(v["risk"] for v in rows),
                ordinary=sum(v["pair"] in ORDINARY for v in rows), fridays=sum(v["weekday"] == 4 for v in rows),
                actual=Counter(v["prior_state"] for v in rows), prior_equal=sum(v["prior_agrees"] is True for v in rows),
                symmetric44=sum(v["symmetric44"] is True for v in rows),
                mixed=Counter(w + "_" + side for v in rows for w, parts in v["mixed"].items()
                              for side, yes in parts.items() if yes),
                neighbours=Counter(str(w) + "_" + str(k) for v in rows for w, k in v["neighbours"]))


def summary(data):
    groups = defaultdict(list)
    for r in data["rows"]:
        if r["symbol"] == r["target"]:
            groups["exception"].append(r)
            if r["method"] == "unexplained":
                groups["missing_formula"].append(r)
                groups[r["factor"] or "unknown"].append(r)
        else:
            groups["control"].append(r)
    return dict(proof=pin(data), scope=SCOPE, groups={k: counts(v) for k, v in groups.items()},
                receipts=RECEIPTS, holdout_locked=True, strategy_input_approved=False,
                outcomes_examined=False, input_changes=0)


def report(base, *, save=False):
    data = inspect(base)
    out = summary(data)
    require(out["proof"] == RESULT, "Changed reference reconciliation")
    if save:
        persist(base / AREA / "review", data)
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
