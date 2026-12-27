"""Reconcile dated source exceptions across the original C1 development archives. Private and offline."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts import report_cn_monthly_overlap as calendar
from scripts import report_cn_release_stream as filings
from scripts import report_cn_turnover_windows as daily
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.report_cn_advanced_evidence import LOCKS
from scripts.report_cn_dated_repairs import AREA, REGISTER as REPAIRS, load, pin, require
from scripts.report_cn_turnover_alignment import REGISTER as DISPUTES

EARLIER = "3062b0887f8b8878e7919a319e84a792c755f416a69c765e9fd41d1c36ba7952"
SCOPE = "cn-development-exceptions-20261227"
EVIDENCE = "ff00992946ec6a701a412125a29df3ccb67ec5faad67aa6589ed9185ea145f11"
CUTOFF = "fad921e0ae25edd23481555f0964e9b72a7d92ed1dc0b3e52b4e31c229988890"
FOLLOWING = "88e0a55b8e19e80a5f9350e67ff700e2453be37a76f32f0da1c073addb1a1869"
BAD = ("outside", "listing_gap", "invalid_basic", "unsupported_halt", "disputed_quote")
WINDOWS = (20, 250)


def keyed(records):
    result = {(r[0], r[1]): r[2:] for r in records}
    require(len(result) == len(records), "Duplicate issuer and date")
    return result


def accounting(base):
    funds = calendar.finance(base)
    data = filings.measure(base)
    require(pin(data) == filings.REGISTER, "Different dated statement histories")
    indexed = keyed(data["records"])
    repairs = load(base / AREA / "repairs", REPAIRS)
    extra = {(r["code"], r["cutoff"]): r for r in repairs["records"]}
    require(len(extra) == len(repairs["records"]) == 8411, "Changed dated exception population")
    observations = {}
    for key, (group, label, pending) in sorted(funds.items()):
        code, cut = key
        item = indexed.pop(key, None)
        require(bool(item) == (group != "original_complete" or label != "none"), "Missing release flags")
        row = extra.pop(key, None)
        require(bool(row) == (group != "original_complete"), "Missing repair evidence")
        ref = None
        if item:
            kind, marked, ref = item
            entry = data["versions"][ref]
            issuer, dates, _, warning = entry
            require((code, group, pending) == (issuer, kind, marked) and pin(entry) == ref
                    and label == {None: "none", "different": "difference", "ambiguous": "ambiguous"}[warning]
                    and all(v[2] is None or v[2] < cut for r in dates.values() for v in r),
                    "A date, comparative or release history changed")
            if row:
                registered, _ = repairs["references"][row["evidence"]]
                require(registered == ref and row["history"] == group and row["exchange_code"] == exchange_symbol(code, cut),
                        "Different issuer or reference in the repair review")
        observations[key] = [group, label, pending, ref, row["evidence"] if row else None]
    require(not indexed and not extra, "Unexpected additional statement histories")
    return funds, observations


def status(base, funds):
    held = load(base / calendar.EXTRA.name / "overlap", EARLIER)
    fields = calendar.calendar(base)
    result = calendar.summarize(base, funds, *fields, False)
    require(result["evidence"] == EARLIER and len(held["rows"]) == result["diagnostic_rows"] == 39003,
            "Different calendar exceptions")
    initial, following = {}, {}
    for key, (group, warning, layer, labels) in keyed(held["rows"]).items():
        require(key in funds and funds[key] == (group, warning, bool(layer)), "Mismatched calendar history")
        require(labels == sorted(set(labels)) and all(k == "off" or k.startswith(("cut_", "later_")) for k in labels),
                "Unrecognized calendar flag")
        cut = [k[4:] for k in labels if k.startswith("cut_")]
        future = ["off" if k == "off" else k[6:] for k in labels if not k.startswith("cut_")]
        if cut:
            initial[key] = cut
        if future:
            following[key] = sorted(future)
    return initial, following


def window(counts, flags, width):
    require(width in WINDOWS and set(counts) <= set(daily.LABELS) and set(flags) <= daily.FLAGS.keys()
            and all(type(k) is int and 0 < k <= width for k in (*counts.values(), *flags.values()))
            and sum(counts.values()) == width, "Incorrect horizon evidence")
    missing = sorted(set(counts) & set(BAD))
    zero = not missing and not counts.get("quoted_positive")
    require(not zero or counts.get("confirmed_zero") == width, "An unexplained zero history")
    return dict(missing=missing, zero=zero, rate=bool(flags.get("rate")),
                unmeasured=bool(flags.get("unmeasured")),
                alias=any(flags.get(k) for k in ("bar_under_master", "basic_under_master")))


def rolling(base, members, progress):
    days, axis, states, flags = daily.scan(base, progress)
    evidence = daily.evidence(days, axis, states, flags)
    require(pin(evidence) == daily.REGISTER, "Window archive changed")
    cuts, _, groups = daily.calendar(days, axis, states)
    dates = {(axis[j][0], days[cuts[i]]) for i, j in zip(*np.where(groups["mature"]), strict=True)}
    require(dates == members, "Different rolling calendar or permanent codes")
    matching = load(base / daily.AREA / "neighbors", DISPUTES)
    anchors = {(w["issuer"], w["stop"], w["width"]) for w in matching["windows"]}
    require(len(anchors) == 185, "Repeated rate exception")
    observed = {width: {} for width in WINDOWS}
    for width, stamp, code, _, counts, original in evidence["records"]:
        entry = window(counts, original, width)
        key = code, stamp
        require(key in members and key not in observed[width] and any(entry.values()),
                "Unexpected exception or duplicated month")
        if entry["rate"]:
            require((code, stamp, width) in anchors, "Unverified rate issue")
            anchors.remove((code, stamp, width))
        observed[width][key] = entry
    require(not anchors and [len(observed[k]) for k in WINDOWS] == [9096, 1952], "Unresolved rate exceptions")
    return observed


def inspect(base, *, progress=False):
    funds, histories = accounting(base)
    if progress:
        print(json.dumps(dict(statements=len(histories))), flush=True)
    current, future = status(base, funds)
    if progress:
        print(json.dumps(dict(current=len(current), later=len(future))), flush=True)
    schedules = rolling(base, histories.keys(), progress)
    records, comparisons = [], []
    for (code, cut), facts in histories.items():
        key = (code, cut)
        early, long = [schedules[w].get(key) for w in WINDOWS]
        require((not early or not early["missing"] or (long and long["missing"]))
                and (not long or not long["zero"] or (early and early["zero"])), "Invalid horizon nesting")
        records.append([code, cut, *facts, current.get(key, []), early, long])
        if key in future:
            comparisons.append([code, cut, future[key]])
    require(len(records) == 253720 and len({r[1] for r in records}) == 108, "Changed development cutoffs")
    return dict(records=records, following=comparisons,
                inputs=[filings.REGISTER, REPAIRS, EARLIER, daily.REGISTER, DISPUTES], **LOCKS)


def report(base, *, progress=False, save=False):
    data = inspect(base, progress=progress)
    key = pin(data)
    require(key == EVIDENCE and pin(data["records"]) == CUTOFF and pin(data["following"]) == FOLLOWING,
            "Changed issuer histories or status windows")
    if save:
        require(persist(base / SCOPE / "sources", data) == key, "Changed development source evidence")
    return dict(proof=key, observations=len(data["records"]), follow_up=len(data["following"]),
                cutoff_only=CUTOFF, following=FOLLOWING, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
