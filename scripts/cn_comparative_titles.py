"""Require each dated public annual or interim title to use its original exchange code and period."""
from __future__ import annotations

from collections import Counter, defaultdict

from deepstock.research.portfolio.adapters.cn import CODE_CHANGES, exchange_symbol
from scripts.cn_comparative_directory import TRANS_DAY
from scripts.cn_release_stream import DIGEST, day
from scripts.report_cn_advanced_evidence import LOCKS, pin, require
from scripts.report_cn_advanced_periods import relative, releases
from scripts.report_cn_interim_comparisons import check_entry, norm


def directory_symbol(master, stamp):
    if master == "601360.SH":
        require("20170401" <= stamp <= "20190329" and not "20180222" <= stamp < TRANS_DAY,
                "Outside the dated reorganization check")
        return "601313" if stamp < TRANS_DAY else "601360"
    return exchange_symbol(master, stamp)[:6]


def historical(roll, papers, overrides=None):
    """Keep the dated exchange symbol in the title, map to permanent code for the time series only."""
    ids = {r[2] for uses in roll.values() for r in uses}
    require(len(ids) == len({k[:6] for k in ids}) and {k[:6] for k in ids} == {x[0] for x in roll},
            "Conflicting permanent stock")
    names = {k[:6]: k for k in ids}
    for old, (new, _) in CODE_CHANGES.items():
        if new in ids and old[:6] in papers:
            require(old not in ids, "Historical symbol reused")
            names[old[:6]] = new
    if "601360.SH" in ids:
        require("601313" in papers and "601313" not in names, "Different predecessor history")
        names["601313"] = "601360.SH"
    require(papers.keys() <= names.keys() and {names[k] for k in papers} == ids,
            "Unaccounted historical publisher")
    periods = defaultdict(set)
    for code, period, *_ in roll:
        periods[code].add(period)
    searches = {(c, p) for c in papers for p in periods[names[c][:6]]}
    ordinary = papers
    if overrides:
        ordinary = {code: {p: t for p, t in items.items() if (code, p) not in overrides}
                    for code, items in papers.items()}
    found, metadata = releases(searches, ordinary)
    if overrides:
        from scripts.report_cn_advanced_periods import CAUTION
        from scripts.report_cn_interim_comparisons import naming

        assigned = {v[1] for group in found.values() for v in group}
        for (code, path), (title, period) in sorted(overrides.items()):
            row = papers[code][path]
            require((code, period) in searches and path not in assigned and norm(row[2]) == title,
                    "Unexpected exceptional title")
            d = check_entry(row[:4], code)
            label = naming(row)
            if label == "unmarked" and CAUTION.search(title):
                label = "qualified"
            require(period < d, "Misdated exceptional period")
            found.setdefault((code, period), []).append([d, path, label, row[4]])
            assigned.add(path)
    permanent, origin = defaultdict(list), {}
    for (code, period), group in sorted(found.items()):
        master = names[code]
        for d, path, status, size in group:
            require(directory_symbol(master, d) == code and path not in origin, "Wrong original exchange code")
            origin[path] = [code, period, d, status, size]
            permanent[master[:6], period].append([d, path, status, size])
    return {k: sorted(v) for k, v in permanent.items()}, origin, metadata


def group_state(active):
    flags = {v[3] for v in active.values()}
    return ("absent" if "absent" in flags else "no_exact" if flags & {"before", "after", "between"} else
            "all_sole" if flags == {"sole"} else "versions")


def chronology(rows, terms, papers, overrides=None):
    series, origin, ignored = historical(terms, papers, overrides)
    assigned, titles, states = defaultdict(dict), {}, Counter()
    same_day, grouped, pairs = Counter(), Counter(), defaultdict(set)
    for (code, period, stamp, token), uses in sorted(terms.items()):
        versions = series.get((code, period), [])
        for cutoff, role, symbol in uses:
            require(symbol[:6] == code and role not in assigned[symbol, cutoff] and DIGEST.fullmatch(token)
                    and day(period) < day(stamp) < day(cutoff) <= "20201130", "Different comparison component")
            state, visible = relative(versions, stamp, cutoff)
            same_day[role] += int(any(r[0] == cutoff for r in versions))
            states[state] += 1
            refs = [r[1] for r in visible]
            for path in refs:
                ref = origin[path]
                require(ref[1] == period and ref[2] < cutoff, "Later report attached")
                titles[path] = ref
            assigned[symbol, cutoff][role] = [period, stamp, token, state, refs]
    cases = []
    for r in rows:
        symbol, prior, then, old, date, changed, cut, role, current, stamp, _ = r["item"]
        active = assigned.pop((symbol, cut))
        require(role == "interim" and set(active) == {"current", "annual", "interim", "comparison"}
                and active["current"][:2] == [current, stamp] and active["annual"][0] == prior[:4] + "1231"
                and active["interim"][:3] == [prior, then, old] and active["comparison"][:3] == [current, date, changed]
                and int(current) == int(prior) + 10000 and active["comparison"][4] == active["current"][4],
                "Different report date, comparison period or attached sequence")
        tag = group_state(active)
        grouped[tag] += 1
        pair = pin(r["item"][:6])
        pairs[pair].add(tag)
        cases.append([symbol, cut, pair, tag, active])
    require(not assigned and sum(states.values()) == 4 * len(cases), "Missing or repeated use")
    reorganized = [[r[0], r[1]] for r in cases if r[0] == "601360.SH"]
    return dict(records=cases, titles=titles, states=states, groups=grouped, reorganized=reorganized,
                pairs=Counter("+".join(sorted(v)) for v in pairs.values()), same_day=same_day, metadata=ignored,
                labels=Counter(v[3] for v in titles.values()), **LOCKS)
