"""Reconcile the twelve date exceptions without changing the original listing clock."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_listing_directory import FOLDER
from scripts.cn_prior_sample import open_register
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_listing_clock import CALENDAR, CHINA, PUBLISHERS, references, server
from scripts.report_cn_listing_dates import NOTES, SLOTS, report as original
from scripts.report_cn_statement_evidence import require

CLOCK = "d6a4492c0e91d33cf823b02b1a577239438d4d894df651a3328e5c34fae7dcac"
# Manual page review. Neither article is a historical receipt of the displayed version.
EXTRA = {
    "yicai": dict(symbol="000693.SZ", effective="20180713", event="suspend_listing",
                  published="2018-07-12T18:35:15+08:00", precision="seconds", updated=None,
                  url="https://www.yicai.com/news/5438691.html", contemporaneous_copy=False),
    "nbd": dict(symbol="000693.SZ", effective="20180713", event="suspend_listing",
                published="2018-07-12T21:07+08:00", precision="minutes", updated="2019-01-23T01:17+08:00",
                url="https://www.mrjjxw.com/articles/2018-07-12/1234551.html", contemporaneous_copy=False),
}
CASES = {
    "issuer_only": frozenset(),
    "original_press": {"original"},
    "plus_yicai": {"original", "yicai"},
    "plus_nbd": {"original", "nbd"},
    "both": {"original", "yicai", "nbd"},
    "supplement_only": {"yicai", "nbd"},
}


def local_time(value, precision):
    """Require the named timezone and preserve the original resolution."""
    ts = datetime.fromisoformat(value)
    require(precision in ("minutes", "seconds") and ts.tzinfo == CHINA and
            ts.isoformat(timespec=precision) == value, "Invalid publication clock")
    return ts


def press_by_start(registered, supplemental):
    grouped = {}
    for row in registered:
        key = (row["symbol"], row["effective"])
        require(key not in grouped, "Duplicate original start")
        ts = local_time(row["press_minute"], "minutes")
        grouped[key] = {"original": ts.strftime("%Y%m%d")}
    for name, row in supplemental.items():
        key = (row["symbol"], row["effective"])
        require(name in EXTRA and key in grouped and key == ("000693.SZ", "20180713") and
                row["event"] == "suspend_listing" and row["contemporaneous_copy"] is False,
                "Different press event or evidence")
        ts = local_time(row["published"], row["precision"])
        if row["updated"] is not None:
            require(local_time(row["updated"], "minutes") > ts, "Invalid update")
        grouped[key][name] = ts.strftime("%Y%m%d")
    return grouped


def resolve(detail, dates, prior, evidence, clocks):
    """Join to the unique start for each original exception. Never infer an exit."""
    counts, details = Counter(), []
    starts = {(r["symbol"], r["effective"]): r for r in clocks}
    require(len(starts) == len(clocks) and starts.keys() == evidence.keys(), "Changed clock join")
    for day, symbol, slot, status, earlier in detail["gaps"]:
        matches = [i for i, code, first, end, *_ in detail["intervals"]
                   if code == symbol and first <= day < end]
        require(len(matches) == 1 and detail["calendar"][day][0] == slot, "Missing or ambiguous interval")
        index = matches[0]
        when = dates[index]
        effective = detail["intervals"][index][2]
        require(when["strict"] >= day and status == ("same_day" if when["strict"] == day else "unpublished")
                and earlier == (when["supplemented"] < day), "Mismatch with original issue")
        counts[day, status] += 1
        position = None
        media = set()
        if earlier:
            require(prior[symbol][:2] == [effective, when["supplemented"]] and symbol not in
                    {code for code, _ in evidence}, "Unexpected other issuer evidence")
        else:
            require(day == effective and (symbol, day) in starts, "Different press day")
            record = starts[symbol, day]
            require(record["day_state"] == "missing", "Changed quote state")
            position = record["position"]
            if slot == "sessions_2_to_5":
                require(position in range(2, 6) and record["calendar"][position] == [day, "missing"],
                        "Different position after month end")
            media = {k for k, stamp in evidence[symbol, day].items() if stamp < day}
            require(("original" in media) == (record["press"] == "prior_day"), "Changed press date")
        details.append(dict(day=day, symbol=symbol, slot=slot, position=position, effective=effective,
                            original=when["published"], strict=when["strict"], status=status,
                            issuer_note=when["supplemented"] if earlier else None,
                            prior_media=sorted(media)))
    require(len(details) == len({(d["day"], d["symbol"]) for d in details}), "Duplicate issuer-day")
    require({(d["symbol"], d["day"]) for d in details if not d["issuer_note"]} == starts.keys(),
            "Unmatched press case")
    expected = {(day, key): n for day, (_, _, same, later) in detail["calendar"].items()
                for key, n in (("same_day", same), ("unpublished", later)) if n}
    require(counts == expected, "Missing original exceptions")
    return details


def sensitivity(timing, rows):
    result = {}
    for name in (*SLOTS, "all"):
        t = timing[name]
        group = [r for r in rows if name == "all" or r["slot"] == name]
        require(t["prior"] + len(group) == t["total"], "Different missing-day denominator")
        checks = dict(total=t["total"], strict=t["prior"], sessions=t["sessions"])
        for variant, sources in CASES.items():
            checks[variant] = t["prior"] + sum(r["issuer_note"] is not None or
                                               not sources.isdisjoint(r["prior_media"]) for r in group)
        require(checks["issuer_only"] == t["with_notes"], "Changed prior issuer notes")
        result[name] = checks
    return result


def report(base, cache, save=False):
    registered = references()
    root = base / FOLDER / "review"
    require(original(base, cache)["proof"] == CALENDAR and server(base, registered)["proof"] == CLOCK,
            "Changed session or version review")
    review = open_register(root, CALENDAR)
    clocks = open_register(root, CLOCK)
    detail = review["coverage"]
    require(review["public_notes"] == NOTES and clocks["primary"] == CALENDAR and
            clocks["references"] == PUBLISHERS, "Different source version")
    evidence = press_by_start(registered, EXTRA)
    rows = resolve(detail, review["dates"], NOTES, evidence, clocks["records"])
    require(len(rows) == 12 and len({r["day"] for r in rows}) == 8, "Changed fixed sample")
    summary = sensitivity(detail["timing"], rows)
    packet = dict(calendar=CALENDAR, decision_clock=CLOCK, references=PUBLISHERS, supplemental=EXTRA,
                  exceptions=rows, counts=summary, exact_public_delivery=False, retrospective_only=True,
                  holdout_locked=True, returns_examined=False, strategy_input_approved=False)
    if save:
        persist(root, packet)
    return dict(proof=pin(packet), exceptions=pin(rows), counts=summary, sources=pin(EXTRA),
                holdout_locked=True, returns_examined=False, strategy_input_approved=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.cache, args.save), sort_keys=True))
