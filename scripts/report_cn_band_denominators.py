"""Cross-date C1 checks on the original quotes. No substitution or assessment of returns."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
from functools import lru_cache
import gzip
import json
from pathlib import Path

from deepstock.data.cn_panel import DAILY
from scripts.audit_cn_statement_timeline import persist
from scripts.report_cn_band_pairs import (
    AREA, DEFAULT, FIXED, ISSUES, PREVIOUS, _join, as_fen, calendar_slots, compare, exchange_symbol,
    pin, pinned_sessions, prior_rows, require, rounded,
)
from scripts.report_cn_band_references import relation

RESULT = "12c7976b10a2a58c015f2588dfc39f2bd3f330b82b72c17d772fff8e0b4f8f4d"


@lru_cache(maxsize=60000)
def factor(f, before):
    return relation(f, before)


def mixed(ref, old, hi, lo):
    """Return all possible matches. Rounding may make two formulae indistinguishable."""
    if ref == old or min(hi, lo) <= 0:
        return {}
    require(min(old, ref) > 0, "Invalid paired quote")
    out = {}
    for width in (5, 10):
        up, low = 100 + width, 100 - width
        current = (rounded(ref, up), rounded(ref, low))
        previous = (rounded(old, up), rounded(old, low))
        a = (hi, lo) == (current[0], previous[1])
        b = (hi, lo) == (previous[0], current[1])
        if a or b:
            direction = "both" if a and b else "current_upper" if a else "prior_upper"
            out[str(width)] = [direction, current != (hi, lo) and previous != (hi, lo)]
    return out


def compare_row(symbol, first, previous_day, today, prior, same_code):
    if first:
        return "listing", "none", None
    if not previous_day:
        return "start", "none", None
    if not same_code:
        return "identity", "none", None
    if symbol not in prior:
        return "missing", "none", None
    prev, old_factor = prior[symbol]
    value, f = today
    if min(prev, value) <= 0:
        return "nonpositive", "none", None
    return ("same" if prev == value else "lower" if value < prev else "higher"), factor(f, old_factor), prev


def labels(day, market, slot, mature, alerts, friday):
    groups = ["all", market, market + ("_clusters" if day in alerts[market] else "_other")]
    if day[:6] in {"201411", "201412"} and market == "SH":
        groups.append("SH_affected" if day in alerts[market] else "SH_friday" if friday else "SH_weekday")
    if slot and mature:
        groups.append("mature_" + slot)
    return groups


def scope(base):
    special = prior_rows(base)
    alerts = defaultdict(set)
    for (d, c), row in special.items():
        if row["method"] == "unexplained" and row["factor"]:
            alerts[c[-2:]].add(d)
    require(len(alerts["SZ"]) == 18 and len(alerts["SH"]) == 6
            and all(date.fromisoformat(d).weekday() == 4 for d in alerts["SH"]), "Different exchange clusters")
    data = json.loads(gzip.decompress((base / ISSUES / "bands" / (FIXED + ".json.gz")).read_bytes()))
    require(pin(data) == FIXED, "Changed categorical evidence")
    exceptions = {(r[0], r[1]): r[2] for r in data["records"]}
    return alerts, exceptions, special


def inspect(base, *, progress=False):
    alerts, exceptions, special = scope(base)
    _, days, names, read = pinned_sessions(base / DEFAULT.name)
    slots = calendar_slots(days)
    start = {n["ts_code"]: (n["list_date"], (date.fromisoformat(n["list_date"]) + timedelta(days=365))
             .strftime("%Y%m%d")) for n in names}
    known = set(start)
    totals, dates = defaultdict(Counter), []
    prior, previous_day = {}, None
    distinct = []
    for ix, day in enumerate(days):
        inputs = {k: read(day, k) if k in ("stk_limit", "adj_factor", "daily") else [] for k in DAILY}
        waste = Counter()
        joined = _join(day, inputs, known, waste)[0]
        require(not waste["obsolete_code"], "Obsolete exchange symbol")
        following, local = {}, defaultdict(Counter)
        friday = date.fromisoformat(day).weekday() == 4
        slot = slots.get(ix)
        groups = {(market, mature): labels(day, market, slot, mature, alerts, friday)
                  for market in ("SH", "SZ") for mature in (True, False)}
        for key, row in joined["daily"].items():
            if key not in known:
                continue
            code = exchange_symbol(key, day)
            market = code[-2:]
            first, anniversary = start[key]
            ref = as_fen(row["pre_close"])
            current = joined["adj_factor"].get(key, {}).get("adj_factor")
            require(ref > 0 and code not in following and day >= first, "Invalid original reference")
            following[code] = (as_fen(row["close"]), current)
            state, same, old = compare_row(code, day == first, previous_day, (ref, current), prior,
                                           not previous_day or exchange_symbol(key, previous_day) == code)
            limits = joined["stk_limit"][key]
            hi, lo = as_fen(limits["up_limit"]), as_fen(limits["down_limit"])
            method = compare(ref, hi, lo)[0] if min(hi, lo) > 0 else "sub_fen_observation"
            edge = as_fen(row["open"])
            out = (edge > hi or edge < lo) if min(hi, lo) > 0 else False
            registered = exceptions.pop((day, code), None)
            require((registered == method if registered else method in ("pct5", "pct10") and not out),
                    "Changed observation key or formula")
            fields = ["quoted", "state_" + state, "factor_" + same, "joint_" + same + "_" + state]
            if state in ("same", "lower", "higher"):
                fields.append("adjacent")
            if state in ("lower", "higher"):
                fields.append("different")
                matches = mixed(ref, old, hi, lo)
                if matches:
                    fields.append("mixed")
                for w, (how, unique) in matches.items():
                    fields.append(w + "_" + how)
                    if unique:
                        fields.append(w + "_" + how + "_distinct")
                if any(v[1] for v in matches.values()):
                    fields.append("distinct")
                    distinct.append([day, code, method, same, matches])
            if (day, code) in special:
                item = special.pop((day, code))
                require(method == item["method"] and (same if same != "none" else None) == item["factor"],
                        "Changed exceptional case")
                fields.append("special")
            if method == "unexplained":
                fields.append("unexplained")
            local[market, day >= anniversary].update(fields)
        by_group = defaultdict(Counter)
        for k, counts in local.items():
            for label in groups[k]:
                totals[label].update(counts)
                by_group[label].update(counts)
        dates.append([day, dict(by_group)])
        prior, previous_day = following, day
        if progress and (ix + 1) % 200 == 0:
            print(json.dumps(dict(dates=ix + 1, quotes=totals["all"]["quoted"])), flush=True)
    require(not exceptions and not special and len(days) == 2674 and len(start) == 3086
            and [totals["all"][k] for k in ("quoted", "special", "state_listing", "unexplained")]
            == [5977679, 349, 1426, 193], "Incomplete original coverage")
    return dict(sessions=dates, summary=dict(totals), distinct=sorted(distinct), previous=PREVIOUS,
                original=FIXED, holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)


def summary(data):
    groups = data["summary"]
    days = Counter(k for day, table in data["sessions"] for k in table)
    return dict(proof=pin(data), groups=groups, days=days, distinct=Counter(row[2] for row in data["distinct"]),
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False, input_changes=0)


def report(base, *, save=False, progress=False):
    data = inspect(base, progress=progress)
    result = summary(data)
    require(result["proof"] == RESULT, "Changed full-period evidence")
    if save:
        persist(base / AREA / "adjacent", data)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
