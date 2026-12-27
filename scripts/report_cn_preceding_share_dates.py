"""Test only the dated share fields around the preceding public notices in development."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_preceding_share_inventory import DEFAULT, ROOT, SAFETY, SCOPE, load, persist, pin, require
from scripts.cn_preceding_share_releases import ISSUERS, PIN, TARGETS, stamp
from scripts.report_cn_paired_endpoints import cross, interval
from scripts.report_cn_turnover_controls import pinned_sessions, units
from scripts.report_cn_turnover_intraday import PAIRED, batches, pair_check, pairing, primary


SYMBOLS = {"002357.SZ": "case", "002358.SZ": "peer", "601126.SH": "case", "601127.SH": "peer"}
RESULT = "8397a807a0ca5fd06ae1f34d985792726b60032c5093c135463c31af2336fc77"
SOURCE = "aaa9ec882c95205ad00c4e2ef87eba30efb5c869c6d8220e0ce88ada3aa56135"


def raw_row(day, code, entry):
    if not entry:
        return [day, None, None, "missing"]
    require(entry["trade_date"] == day and entry["ts_code"] == code, "Changed historical issuer or date")
    opening, whole = [units(entry[key], 10000) for key in ("float_share", "total_share")]
    status = "valid" if opening and whole and 0 < opening <= whole else "invalid"
    return [day, opening, whole, status]


def days(base, *, progress=False):
    _, calendar, _, read = pinned_sessions(base / DEFAULT.name)
    result = {c: [] for c in SYMBOLS}
    for i, day in enumerate(calendar):
        targets = [c for c in SYMBOLS if SCOPE[c[:6]][0] <= day <= SCOPE[c[:6]][2]]
        if not targets:
            continue
        values = [v for v in read(day, "daily_basic") if v["ts_code"] in targets]
        matched = {v["ts_code"]: v for v in values}
        require(len(values) == len(matched), "Ambiguous development issuer")
        for code in targets:
            result[code].append(raw_row(day, code, matched.get(code)))
        if progress and i % 100 == 0:
            print("historical sessions since January 2010", i, flush=True)
    for c, series in result.items():
        require(series and series[-1][0] == SCOPE[c[:6]][2] and series[-1][-1] == "valid"
                and [v[0] for v in series] == sorted({v[0] for v in series}), "Missing source date")
    return result


def fields(row):
    _, opening, issued, status = row
    require(status == "valid" and 0 < opening <= issued, "Unverified basic fields")
    return dict(open=opening, issued=issued, limited=issued-opening)


def transitions(series):
    answer = []
    last = None
    for j, row in enumerate(series):
        if row[3] != "valid":
            continue
        if last is not None:
            prior = series[last]
            if prior[1:3] != row[1:3]:
                answer.append(dict(previous=prior[0], next=row[0], gap=j-last-1,
                                   changes=[k for k in ISSUERS if fields(prior)[k] != fields(row)[k]]))
        last = j
    return answer


def state_counts(series, number, side, claims):
    require(side in ("before", "after", "previous"), "Unknown status")
    hits = []
    for row in series:
        if row[3] != "valid":
            continue
        vals = fields(row)
        equal = []
        for k in ISSUERS:
            key = side + "_" + k
            if stamp(number, key, vals[k]) == claims[key]:
                equal.append(k)
        hits.append((row[0], equal))
    full = [d for d, equal in hits if len(equal) == len(ISSUERS)]
    return dict(first=full[0] if full else None, last=full[-1] if full else None, complete=len(full),
                target=hits[-1][1], fields=Counter(k for _, group in hits for k in group),
                register=pin(hits))


def legs(series, number, claims):
    changes = []
    for before, after in zip(series, series[1:]):
        if before[3] != "valid" or after[3] != "valid" or before[1:3] == after[1:3]:
            continue
        x, y = fields(before), fields(after)
        any_transfer = []
        for k in ISSUERS:
            diff = y[k]-x[k]
            if diff and stamp(number, "transfer", abs(diff)) == claims["transfer"]:
                any_transfer.append(k + ("+" if diff > 0 else "-"))
        detail = dict(day=after[0], prior=before[0], quantity=any_transfer)
        for side, values in (("before", x), ("after", y)):
            detail[side] = [k for k in ISSUERS if stamp(number, side+"_"+k, values[k]) == claims[side+"_"+k]]
        changes.append(detail)
    return changes


def rate_control(number, claims, row, daily, alternate):
    require(row[0] == daily[0] and row[1:3] == daily[6:8], "Target share quantities changed")
    quantity, rate = daily[5], daily[9]
    vol, other = units(alternate[1], 1), units(alternate[2], 10**6)
    spans = dict(first=interval(quantity, rate, 4, 4), second=interval(vol, other, 6, 4),
                 fine=interval(vol, other, 6, 6))
    return {k: cross(lambda n: stamp(number, k, n), claims[k], fields(row), spans)
            for k in ("before_open", "after_open", "before_issued", "after_issued")}


def compare(data, public, market, alternates):
    results = {}
    for code, earlier in data.items():
        issuer = code[:6]
        day = SCOPE[issuer][2]
        cases = {}
        for number, (c, published, role, announced, _) in TARGETS.items():
            if c != issuer:
                continue
            entry = public["records"][number]
            require((entry["code"], entry["day"], entry["role"], entry["announced"]) ==
                    (c, published, role, announced) and published < day and
                    (not announced or published < announced < day), "Unbound earlier notice or date")
            if number not in public["claims"]:
                require(role == "holder_list", "Missing public summary")
                cases[number] = dict(role=role, quantities=False)
                continue
            claims = public["claims"][number]
            states = {k: state_counts(earlier, number, k, claims) for k in ("before", "after")}
            if issuer in ("002357", "002358"):
                historic = public["comparisons"][issuer]["observed"]
                states["previous"] = state_counts(earlier, number, "previous",
                                                   {"previous_"+k: v for k, v in historic.items()})
            activity = legs(earlier, number, claims)
            checks = rate_control(number, claims, earlier[-1], market[day, code], alternates[day, code])
            cases[number] = dict(role=role, quantities=True, publication=published, announced=announced,
                                 states=states, changes=activity, rates=checks)
        results[code] = dict(session=day, side=SYMBOLS[code], status=Counter(r[-1] for r in earlier),
                             missing=[r[0] for r in earlier if r[-1] != "valid"],
                             changes=transitions(earlier), cases=cases)
    return results


def inspect(base):
    history = days(base)
    public = load(base / ROOT / "releases", PIN)
    pairs, calendar = pairing(base)
    second, metadata = batches(base, pairs, calendar)
    primary_rows, sessions = primary(base, pairs)
    original = pair_check(primary_rows, second, calendar, metadata)
    require(pin(original) == PAIRED and sessions == calendar and pin(history) == SOURCE
            and public["host"] == "quantitative", "Changed paired day or statement history")
    selected = {(r[0], r[2]): r for r in primary_rows if r[2] in SYMBOLS and r[0] == SCOPE[r[2][:6]][2]}
    require(len(selected) == 4, "Changed pair membership")
    return dict(host="server", inputs=[PIN, SOURCE, PAIRED], records=compare(history, public, selected, second),
                **SAFETY)


def counts(data):
    rows = data["records"].values()
    return dict(issuer_sessions=sum(sum(r["status"].values()) for r in rows),
                valid=sum(r["status"]["valid"] for r in rows),
                changes=sum(len(r["changes"]) for r in rows),
                bracketed=sum(bool(v["gap"]) for r in rows for v in r["changes"]),
                notices=sum(len(r["cases"]) for r in rows))


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == RESULT, "Different historical share calendar")
    if save:
        persist(base / ROOT / "dated-classes", data)
    return dict(proof=RESULT, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
