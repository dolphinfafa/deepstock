"""Distinguish exact minute labels from activity inside both possible one-minute bins."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.report_cn_monthly_minute_volume import (
    BASE, OLD, PROOF as GRID, SAFETY, STORE, TRANSFER, boundaries, load, persist, pin, received, require, selected,
    ticks, timing,
)


PROOF = "2e7a536783330768ffa029aa7dafe58b26c185a6252fd3b2fab8a12326a0c6cf"


def inside(start, end, labels):
    require(0 <= start < end < 86400 and labels == sorted(set(labels)) and
            all(type(t) is int and 0 <= t < 1440 for t in labels), "Unexpected calendar or minute order")
    seconds = [t*60 for t in labels]
    stamps = [t for t in seconds if start < t < end]
    left = [t for t in stamps if t-60 > start]
    right = [t for t in stamps if t+60 < end]
    both = sorted(set(left) & set(right))
    return dict(start=start, end=end, interior=stamps, one_after=[t for t in stamps if t-start == 60],
                one_before=[t for t in stamps if end-t == 60], as_end=left, as_start=right, both=both,
                literal_start=start in seconds, literal_end=end in seconds,
                before=any(t < start for t in seconds), after=any(t > end for t in seconds),
                auction=34200 in stamps)


def trace(intervals, labels):
    cases = [inside(r["start"], r["end"], labels) for r in intervals]
    for r, saved in zip(cases, intervals, strict=True):
        require((r["literal_start"], r["literal_end"], bool(r["interior"]), r["before"], r["after"]) ==
                (saved["on_start"], saved["on_end"], saved["interior"], saved["before"], saved["after"]),
                "Changed interval decision")
    return dict(intervals=cases, touches=sum(a["end"] == b["start"] for a, b in zip(cases, cases[1:])),
                multi=len(cases) > 1, timed=bool(cases),
                literal=any(r["interior"] for r in cases), robust=any(r["both"] for r in cases))


def inspect(base):
    original = load(base / STORE.name / "comparison", GRID)
    prior, cases, paired = selected(base)
    calendar = timing(base)
    observed = {(r["symbol"], d["day"]): d for r in received(base)["records"] for d in r["observations"]}
    result = []
    for row in original["records"]:
        key = row["symbol"], row["day"]
        old, volume = prior[key], observed[key]
        require(row["earlier"] == pin(old) and row["evidence"] == pin(volume)
                and row["main"] == (key in cases) and row["control"] == (key in paired),
                "Different clock comparison")
        labels = ticks(volume.get("positive", "0x0"))
        periods = boundaries(calendar.get(key), labels)
        require(not row["observed"] or row["interval"] == periods, "Changed interval labels")
        kept = {k: row[k] for k in ("symbol", "day", "main", "control", "focus", "slot", "known", "grid", "kind")}
        result.append(dict(kept, verified=bool(row.get("verified")), observed=row["observed"], source=pin(row),
                           issuer=old.get("issuer"), issuer_hour=row["issuer"], first=row.get("first"),
                           memo=old.get("new_memo"), status=old.get("previous"), **trace(periods, labels)))
    require(len(result) == len(observed) == len(prior) == 1852 and sum(
        r["main"] and r["literal"] and r["verified"] for r in result) == 11, "Changed conflict set")
    return dict(host="server", inputs=[GRID, OLD, TRANSFER], records=result, **SAFETY)


def profile(group):
    valid = [r for r in group if r["verified"]]
    conflicts = [r for r in valid if r["literal"]]
    spans = [i for r in valid for i in r["intervals"]]
    hit = [i for i in spans if i["interior"]]
    fields = ("interior", "one_after", "one_before", "as_end", "as_start", "both")
    return dict(total=len(group), observed=sum(r["observed"] for r in group), verified=len(valid),
                timed=sum(r["timed"] for r in valid), spans=len(spans), multi=sum(r["multi"] for r in valid),
                touches=sum(r["touches"] for r in valid), conflicts=len(conflicts), affected=len(hit),
                robust=sum(r["robust"] for r in conflicts), literal_start=sum(i["literal_start"] for i in spans),
                literal_end=sum(i["literal_end"] for i in spans), after=sum(i["after"] for i in spans),
                auction=sum(i["auction"] for i in spans), memo=Counter(str(r["memo"]) for r in conflicts),
                issuer=Counter(str(r["issuer"]) for r in conflicts), unconfirmed=sum(
                    not r["verified"] and r["literal"] for r in group),
                stamps={k: sum(len(i[k]) for i in hit) for k in fields})


def counts(packet):
    all_rows = packet["records"]
    monthly = [r for r in all_rows if r["main"]]
    groups = dict(all=all_rows, monthly=monthly, focused=[r for r in monthly if r["focus"]],
                  ordinary=[r for r in all_rows if r["control"]], delays=[r for r in all_rows if r["kind"] == "delayed_open"],
                  other=[r for r in all_rows if not (r["main"] or r["control"])])
    for k in ("0930_to_1030", "after_0930", "0930_other", "no_interval"):
        groups[k] = [r for r in monthly if r["known"] == k]
    return {k: profile(group) for k, group in groups.items()}


def report(base=BASE, *, save=False):
    packet = inspect(base)
    require(pin(packet) == PROOF, "Different interval review")
    if save:
        persist(base / STORE.name / "boundaries", packet)
    return dict(proof=PROOF, counts=counts(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
