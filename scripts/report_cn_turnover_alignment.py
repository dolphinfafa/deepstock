"""Same-issuer calendar and unit checks on dated turnover exceptions. No signal or price substitution."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from deepstock.research.portfolio.adapters.cn import CODE_CHANGES, exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_indicator_controls import FULL, collect
from scripts.report_cn_advanced_physical import FOLDER, LOCKS, PHYSICAL
from scripts.report_cn_dated_repairs import AREA as FINANCIAL, REGISTER as DATED, load
from scripts.report_cn_indicator_controls import (
    REGISTER as INDICATORS, WINDOWS, category, market_match, measure, rate_match, units,
)
from scripts.report_cn_panel_admission import listing_bounds
from scripts.report_cn_turnover_controls import (
    AREA, DEFAULT, REGISTER as PAIRED, batches, measure as pair_check, pairing, pin, pinned_sessions, primary, require,
)

REGISTER = "e07d4b1d5f14831775a0723025b18d789b030648630e70009cc66125fa9212f4"
OFFSETS = (-2, -1, 0, 1, 2)

DUPLICATES = {(d, "001872.SZ", "000022.SZ") for d in ("20131112", "20131113", "20131115", "20131118")}


def coalesce(values, key, repeats):
    if len(values) > 1:
        require(len(values) == 2 and key in DUPLICATES and values[0] == values[1],
                "Ambiguous old and new codes")
        repeats[key] = pin(values[0])
    return values[0] if values else None


def matches(candidate, fine, qty, floating, total, rate, cap, whole, free, other, factor=1):
    price, volume = candidate
    require(type(price) is int and type(volume) is int and price > 0 and volume > 0
            and factor in (1, 10) and min(floating, total, fine, free) > 0, "Invalid reference row")
    close = abs(price * 10000 - fine) <= 5000
    basic, free_rate = rate_match(volume, rate, floating, factor), rate_match(volume, other, free, factor)
    capital = market_match(price * 10000, floating, cap, factor) and market_match(price * 10000, total, whole, factor)
    return dict(close=close, exact_price=price * 10000 == fine, volume=volume == qty, basic=basic, free=free_rate,
                both=basic and free_rate, capital=capital, complete=close and basic and free_rate and capital)


def identify(code, day, names, limits):
    direct = [name for name in (code, CODE_CHANGES.get(code, ("",))[0])
              if name in names and limits[name][0] <= day < limits[name][1]]
    require(len(direct) == 1, "Missing or competing listing")
    return direct[0]


def neighbors(base, days, sample):
    _, timeline, universe, read = pinned_sessions(base / DEFAULT.name)
    require(days == timeline and days == sorted(set(days)), "Different chronological order")
    pos = {v: n for n, v in enumerate(days)}
    names = {r["ts_code"] for r in universe}
    starts, stops = listing_bounds(universe, days)
    limits = {r["ts_code"]: (int(a), int(b)) for r, a, b in zip(universe, starts, stops, strict=True)}
    wanted = defaultdict(set)
    requests = []
    for day, _, code, *_ in sample:
        i = pos[day]
        master = identify(code, i, names, limits)
        refs = []
        for offset in OFFSETS:
            j = i + offset
            if 0 <= j < len(days) and limits[master][0] <= j < limits[master][1]:
                at = days[j]
                listed = exchange_symbol(master, at)
                require(listed == code, "Different historical trading code")
                refs.append((offset, at, master, listed))
                wanted[at].update((master, listed))
        requests.append(refs)
    quotes = {}
    for d, codes in sorted(wanted.items()):
        for bar in read(d, "daily"):
            code = bar["ts_code"]
            if code not in codes:
                continue
            require(bar["trade_date"] == d and (d, code) not in quotes, "Ambiguous quote")
            quotes[d, code] = [units(bar["close"], 100), units(bar["vol"], 100)]
    results, repeated = [], {}
    for refs in requests:
        candidates = {}
        for offset, d, master, listed in refs:
            values = [quotes[d, k] for k in {master, listed} if (d, k) in quotes]
            quote = coalesce(values, (d, master, listed), repeated)
            if quote and all(type(k) is int and k > 0 for k in quote):
                candidates[offset] = quote
        require(0 in candidates, "Missing original quote")
        results.append(candidates)
    require(set(repeated) == DUPLICATES, "Different alias overlap")
    return results, [[*k, v] for k, v in sorted(repeated.items())]


def alignment(row, item, control, quotes):
    day, kind, code, group, flags, qty, floating, total, price, rate, cap, whole = row
    require(quotes[0] == [price, qty] and (control["day"], control["code"], control["group"]) == (day, code, group),
            "Unpaired neighboring observations")
    fine = units(item["close"], 1000000)
    free, other = (units(item[k], 10000) for k in ("free_share", "turnover_rate_f"))
    inputs = fine, qty, floating, total, rate, cap, whole, free, other
    tested = {k: matches(v, *inputs) for k, v in quotes.items()}
    central = tested[0]
    require((central["close"], central["basic"], central["free"], central["capital"]) ==
            tuple(control[k] for k in ("within_fen", "rate", "free_rate", "daily_market")),
            "Original arithmetic changed")
    factored = matches(quotes[0], *inputs, factor=10)
    require(factored["complete"] == control["factor_ten"], "Different isolated scale result")
    offsets = {key: sorted(k for k, v in tested.items() if v[key]) for key in central}
    hits = offsets["complete"]
    state = "tie" if len(hits) > 1 else "none" if not hits else "same" if hits == [0] else "shift"
    return dict(day=day, code=code, group=group, label=kind, category=category(control), scale=factored["complete"],
                missing=sorted(set(OFFSETS) - quotes.keys()), match=offsets, status=state,
                observations=pin([[k, v] for k, v in sorted(quotes.items())]))


def review(base):
    pairs, days = pairing(base)
    secondary, meta = batches(base, pairs, days)
    rows, calendar = primary(base, pairs)
    require(pin(pair_check(rows, secondary, days, meta)) == PAIRED and calendar == days,
            "Original paired observations changed")
    data, stamp = collect(base)
    source = load(base / AREA / "review", WINDOWS)
    controls = measure(rows, data, days, source["records"])
    require(stamp["proof"] == FULL and pin(controls) == INDICATORS, "Indicator register changed")
    series, repeated = neighbors(base, days, rows)
    checks = [alignment(r, data[r[0], r[2]], v, q) for r, v, q in
              zip(rows, controls["records"], series, strict=True)]
    return days, checks, controls["windows"], repeated


def disputed(row):
    return row["group"] == "case" and 0 not in row["match"]["basic"]


def appearances(day, code, label, width, stop, master, days, pos):
    """A quote enters at its close. It leaves before the close exactly width sessions later."""
    i = pos[day]
    age = pos[stop] - i
    if not (0 <= age < width and exchange_symbol(master, day) == code):
        return None
    return dict(day=day, code=code, label=label, age=age, remaining=width - age,
                expires=days[i + width] if i + width < len(days) else None)


def attribution(days, checks, windows, advances, repairs):
    by_month = {(v["issuer"], v["cutoff"]): v for v in advances}
    previous = {(v["code"], v["cutoff"]): v for v in repairs}
    require(len(by_month) == len(advances) == 2487 and len(previous) == len(repairs) == 8411,
            "Different fiscal sample")
    issues = [(r["day"], r["code"], r["category"]) for r in checks if disputed(r)]
    require(len({(d, c) for d, c, _ in issues}) == len(issues) == 284, "Different volume exceptions")
    pos = {d: i for i, d in enumerate(days)}
    out = []
    for width, stop, master, missing, labels in windows:
        events = [found for r in issues if (found := appearances(*r, width, stop, master, days, pos))]
        require(width in {20, 250} and not missing and events and Counter(e["label"] for e in events) == labels,
                "Unverified rolling exposure")
        row, older = by_month.get((master, stop)), previous.get((master, stop))
        out.append(dict(width=width, stop=stop, issuer=master, events=events,
                        advance=row["paired_history"] if row else None, clear=row["unmarked"] if row else None,
                        repair=older["history"] if older else None))
    require(len({(w["width"], w["stop"], w["issuer"]) for w in out}) == len(windows) == 185,
            "Different rolling window population")
    return out


def alternatives(rows, key):
    groups = [v["match"][key] for v in rows]
    return dict(any=sum(bool(g) for g in groups), same=sum(0 in g for g in groups),
                earlier=sum(any(k < 0 for k in g) for g in groups), later=sum(any(k > 0 for k in g) for g in groups),
                ties=sum(len(g) > 1 for g in groups), away_only=sum(bool(g) and 0 not in g for g in groups))


def profile(rows):
    return dict(n=len(rows), status=Counter(v["status"] for v in rows),
                issuers=len({v["code"] for v in rows}), dates=len({v["day"] for v in rows}),
                incomplete=sum(bool(v["missing"]) for v in rows), missing=sum(len(v["missing"]) for v in rows),
                factor=sum(v["scale"] for v in rows),
                offsets={k: alternatives(rows, k) for k in ("complete", "both", "basic", "free", "close",
                                                           "exact_price", "volume", "capital")})


def exposure(rows):
    links = [e for w in rows for e in w["events"]]
    def calendar(k):
        return sorted({e[k] for e in links if e[k] is not None})
    amounts = [e["age"] for e in links]
    return dict(windows=len(rows), issuer_months=len({(w["issuer"], w["stop"]) for w in rows}),
                issuers=len({w["issuer"] for w in rows}), cutoffs=len({w["stop"] for w in rows}),
                links=len(links), dated_issues=len({(e["day"], e["code"]) for e in links}),
                issue_dates=len(calendar("day")), expiries=len(calendar("expires")),
                first_affected=min(w["stop"] for w in rows), last_affected=max(w["stop"] for w in rows),
                pending=len({(e["day"], e["code"]) for e in links if e["expires"] is None}),
                multiple=sum(len(w["events"]) > 1 for w in rows), largest=max(len(w["events"]) for w in rows),
                minimum_age=min(amounts), maximum_age=max(amounts), entering=amounts.count(0),
                expiring=sum(e["remaining"] == 1 for e in links),
                advances=Counter(w["advance"] for w in rows if w["advance"]),
                clear=sum(bool(w["clear"]) for w in rows),
                repairs=Counter(w["repair"] for w in rows if w["repair"]))


def inspect(base):
    days, checks, windows, aliases = review(base)
    require(pin(aliases) == "f5de751a9284cdc3dfd532a191fc288bae1210caffe579c63d92aa1b0d396c1d" and
            pin(checks) == "9c4ac90531c3c2dfb392e50df5af747c12fe134cdf3cfc70d7b133be72afeeb8", "Changed adjacent quotes")
    advances = load(base / FOLDER / "physical", PHYSICAL)["records"]["strict"]
    repairs = load(base / FINANCIAL / "repairs", DATED)["records"]
    records = attribution(days, checks, windows, advances, repairs)
    return dict(records=checks, windows=records, aliases=aliases, **LOCKS,
                references=[FULL, INDICATORS, PAIRED, WINDOWS, DATED, PHYSICAL])


def summarize(packet):
    rows, records = packet["records"], packet["windows"]
    groups = {"rate": [r for r in rows if disputed(r)], "peer": [r for r in rows if r["group"] == "peer"],
              "remaining": [r for r in rows if r["group"] == "case" and not disputed(r)]}
    rolling = {str(k): exposure([w for w in records if w["width"] == k]) for k in (20, 250)}
    rolling["all"] = exposure(records)
    links = Counter((e["day"], e["code"]) for w in records for e in w["events"])
    both = {(r["issuer"], r["stop"]): r for r in records}
    simultaneous = [r for r in both.values() if r["advance"]]
    distinct = dict(issuer_months=len(both), advances=Counter(r["advance"] for r in simultaneous),
                    repairs=Counter(r["repair"] for r in both.values() if r["repair"]),
                    clear=sum(bool(r["clear"]) for r in simultaneous))
    return dict(proof=pin(packet), distinct=distinct, aliases=len(packet["aliases"]), offsets={k: profile(v) for k, v in groups.items()},
                overlap=rolling, uncovered=sum((x["day"], x["code"]) not in links for x in groups["rate"]),
                classes=Counter(r["category"] for r in groups["rate"]), **LOCKS)


def report(base, *, save=False):
    packet = inspect(base)
    require(pin(packet) == REGISTER, "Changed date displacement or attribution")
    if save:
        require(persist(base / AREA / "neighbors", packet) == REGISTER, "Different alignment register")
    return summarize(packet)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
