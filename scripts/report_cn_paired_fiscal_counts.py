"""Compare printed fiscal classes with each original daily update. Never choose a replacement."""
from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
import json
from pathlib import Path

from scripts.cn_paired_fiscal_counts import REPURCHASE, reference
from scripts.cn_paired_fiscal_repurchase import DEFAULT, FISCAL, PROOF, ROOT, SAFETY, load, persist, pin, require
from scripts.report_cn_paired_endpoints import cross, interval
from scripts.report_cn_preceding_share_dates import (
    ISSUERS, PAIRED, RESULT as CALENDAR, SOURCE, SYMBOLS, batches, days, fields, pair_check,
    pairing, primary, transitions, units,
)


RESULT = "68fa936d75bab3ebc83635f28303807b0c135d8208b58c8c4ca0c13afd88790e"


def episodes(values):
    """Only consecutive true readings extend a run. A missing or invalid date also ends it."""
    runs = []
    last = False
    for day, state in values:
        if state is True:
            if not last:
                runs.append([day, day, 1])
            else:
                runs[-1][1] = day
                runs[-1][2] += 1
        last = state is True
    return runs


def marks(schedule, cutoff):
    p, q = bisect_left(schedule, cutoff), bisect_right(schedule, cutoff)
    if p == len(schedule) or cutoff < schedule[0]:
        return {}
    answer = {}
    if p:
        answer["previous"] = schedule[p-1]
    if p < q:
        answer["same"] = schedule[p]
    if q < len(schedule):
        answer["following"] = schedule[q]
    return answer


def bounds(source, other):
    volume, rate = source[5], source[9]
    alt, alt_rate = units(other[1], 1), units(other[2], 10**6)
    return dict(first=interval(volume, rate, 4, 4), second=interval(alt, alt_rate, 6, 4),
                fine=interval(alt, alt_rate, 6, 6))


def history(series, number, code, side, data, dates, spans):
    positions, occurrences = {}, []
    for row in series:
        day = row[0]
        if row[-1] != "valid":
            positions[day] = None
            occurrences.append((day, None))
            continue
        amounts = fields(row)
        matches = [k for k in ISSUERS if reference(number, code, side, k, amounts[k]) == data[k]]
        positions[day] = matches
        occurrences.append((day, len(matches) == len(ISSUERS)))
    schedule = list(positions)
    require(schedule == sorted(set(schedule)) and len(schedule) == len(series), "Non-chronological daily records")
    windows = {label: {clock: [day, positions[day]] for clock, day in marks(schedule, cut).items()}
               for label, cut in dates.items()}
    prices = {k: cross(lambda v: reference(number, code, side, k, v), data[k], fields(series[-1]), spans)
              for k in data}
    return dict(intervals=episodes(occurrences), landmarks=windows, target=positions[schedule[-1]],
                target_checks=prices, sources=pin(positions),
                missing=sum(v is None for v in positions.values()))


def inspect(base):
    calendar = load(base / ROOT / "dated-classes", CALENDAR)
    fiscal = load(base / ROOT / "fiscal-shares", FISCAL)
    treasury = load(base / ROOT / "treasury", PROOF)
    source = days(base)
    pairs, timeline = pairing(base)
    second, metadata = batches(base, pairs, timeline)
    daily, sessions = primary(base, pairs)
    require(calendar["host"] == "server" and {fiscal["host"], treasury["host"]} == {"quantitative"}
            and pin(source) == SOURCE and timeline == sessions and
            pin(pair_check(daily, second, timeline, metadata)) == PAIRED, "Different holdings or paired sample")
    issuers = {c[:6]: c for c in SYMBOLS}
    original = {(r[0], r[2]): r for r in daily}
    docs = fiscal["records"].copy()
    docs[REPURCHASE] = dict(code=treasury["issuer"], day=treasury["disclosed"], claims=treasury["claims"],
                            original=True, complete=True, period=treasury["completed"])
    facts = {}
    for n, item in sorted(docs.items()):
        c = item["code"]
        symbol = issuers[c]
        series = source[symbol]
        day = series[-1][0]
        key = day, symbol
        require(transitions(series) == calendar["records"][symbol]["changes"] and series[-1][1:3] == original[key][6:8]
                and item["period"] < item["day"] < day, "Different timeline or reporting period")
        clocks = dict(end=item["period"], publication=item["day"])
        if n == REPURCHASE:
            clocks.update(first=treasury["first"])
        spans = bounds(original[key], second[key])
        findings = {side: history(series, n, c, side, values, clocks, spans)
                    for side, values in item.get("claims", {}).items()}
        facts[n] = dict(issuer=c, target=day, clocks=clocks, ordinary=item["original"],
                        complete=item.get("complete", False), standalone=n == REPURCHASE, checks=findings)
    require(len(facts) == 13 and sum(bool(v["checks"]) for v in facts.values()) == 12, "Changed comparison scope")
    return dict(host="server", inputs=[FISCAL, PROOF, CALENDAR, SOURCE, PAIRED], records=facts, **SAFETY)


def stats(data):
    observed = Counter()
    for v in data["records"].values():
        if not v["checks"]:
            observed["unread"] += 1
            continue
        group = "treasury" if v["standalone"] else "full" if v["complete"] else "partial"
        ending = v["checks"]["closing"]
        interval = ending["intervals"]
        observed.update([group])
        if interval:
            observed.update([group + "_match"])
        if len(ending["target"]) == len(ISSUERS):
            observed.update([group + "_target"])
    return observed


def report(base=DEFAULT.parent, *, save=False):
    packet = inspect(base)
    require(pin(packet) == RESULT, "Different fiscal period comparison")
    if save:
        persist(base / ROOT / "report-dates", packet)
    return dict(proof=RESULT, counts=stats(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
