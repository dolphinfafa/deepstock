"""Compare the fixed mainland volume controls to earlier timing evidence. Local evidence only."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import time
from decimal import Decimal
import gzip
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_activity import STAMPS, collect, read_one, request, selected
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.report_cn_activity_plan import ACTIVITY, CONTROL, read_plan
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_halt_notices import HALTS, OBSERVATIONS
from scripts.report_cn_interim_comparisons import pinned
from scripts.report_cn_statement_evidence import require
from scripts.report_cn_status_evidence import CONTROL_HASH, HALT_KEYS, TARGET, calendars, describe
from scripts.report_cn_vintage_bridge import EVIDENCE

DISPUTES = {"halt_quote_conflict", "unknown_halt_timing"}
HOUR = STAMPS[:12]
COVERED = "6ce5dbc18ac213b6603808566f8edc8926cf212459071138645bbb8dde9b23fb"
REVISION = "8d612d12b11798c7438d3630f218fccc6a0dc5c2"


def first_bucket(t):
    if not t:
        return "none"
    if t in ("0935", "1030", "1035"):
        return t
    if t < "1030":
        return "0940_to_1025"
    if t <= "1130":
        return "1040_to_1130"
    return "afternoon"


def volume_checks(values, daily):
    """Treat absence as unknown. A partial sum may agree, but cannot validate the full grid."""
    require(set(values).issubset(STAMPS) and all(v is None or type(v) is int and v >= 0 for v in values.values()),
            "Invalid five-minute observations")
    shares = Decimal(daily)
    require(shares.is_finite() and shares > 0, "Invalid daily shares")
    positive = [k for k in STAMPS if values.get(k)]
    zeros = sum(v == 0 for v in values.values())
    positives = len(positive)
    blanks = len(values) - positives - zeros
    missing = len(STAMPS) - len(values)
    early_positive = [k for k in HOUR if values.get(k)]
    early_zeros = sum(values.get(k) == 0 for k in HOUR)
    label = ("before_1030" if early_positive and early_positive[0] < "1030"
             else "at_1030_only" if early_positive
             else "explicit_zero_then_positive" if early_zeros == 12 and positives
             else "explicit_zero_no_later_positive" if early_zeros == 12
             else "incomplete_then_positive" if positives else "incomplete_no_positive")
    complete = not missing and not blanks
    observed = sum(values[k] for k in positive)
    agreement = ("no_observations" if not positives + zeros else
                 ("complete_" if complete else "partial_") + ("equal" if shares == observed else "different"))
    first = positive[0] if positive else None
    return dict(first=first, bucket=first_bucket(first), opening=label, zeros=zeros, positives=positives,
                missing=missing, blanks=blanks, early_zeros=early_zeros,
                early_missing=sum(k not in values for k in HOUR),
                early_blanks=sum(k in values and values[k] is None for k in HOUR),
                shares_observed=str(observed) if positives + zeros else None, comparison=agreement)


def window_shape(values, expected):
    """Retain exact observations around the first gap. No extrapolation from the first bin."""
    if set(values) != set(STAMPS) or any(v is None for v in values.values()):
        return None
    positives = [k for k in STAMPS if values[k] > 0]
    boundaries = positives if len(positives) <= 3 else [positives[0], positives[1], positives[-1]]
    return dict(positive_count=len(positives), endpoints=boundaries,
                zeros_after_first=(STAMPS.index(positives[1]) - STAMPS.index(positives[0]) - 1
                                   if len(positives) >= 2 else None),
                discrepancy_shares=str((Decimal(sum(values.values())) - Decimal(str(expected))).normalize()))


def profiles(rows):
    totals = Counter()
    groups = defaultdict(Counter)
    for r in rows:
        shape = r["shape"]
        if not shape:
            continue
        key = r["kind"]
        suffix = "_all" if shape["positive_count"] <= 3 else "_selected"
        groups[key]["_".join(shape["endpoints"]) + suffix] += 1
        totals[shape["discrepancy_shares"]] += 1
        require(r["activity"]["positives"] == shape["positive_count"]
                and (r["activity"]["comparison"] == "complete_equal") == (Decimal(shape["discrepancy_shares"]) == 0),
                "Inconsistent full-grid volume")
    return dict(windows=groups, discrepancies=totals)


def minute(t):
    require(t.second == 0 and t.microsecond == 0, "Expected minute precision")
    return t.hour * 60 + t.minute


def boundaries(values, intervals):
    """Classify the whole interval conservatively, preserving observations at either edge."""
    out = []
    for start, end in intervals or ():
        a, b = minute(start), minute(end)
        require(a < b, "Invalid halt interval")
        bins = defaultdict(list)
        for k in STAMPS:
            hi = int(k[:2]) * 60 + int(k[2:])
            lo = hi - 5
            if hi <= a or lo >= b:
                continue
            if lo < a or hi > b:
                group = "straddling"
            elif lo == a or hi == b:
                group = "boundary"
            else:
                group = "interior"
            bins[group].append(k)
        groups = {}
        for tag in ("interior", "boundary", "straddling"):
            keys = bins[tag]
            groups[tag] = dict(bins=len(keys), positive=sum(bool(values.get(k)) for k in keys),
                               zeros=sum(values.get(k) == 0 for k in keys))
        out.append(dict(start=start.isoformat(), end=end.isoformat(), **groups))
    return out


def timing(periods):
    if not periods:
        return None
    return [[a.isoformat(), b.isoformat()] for a, b in periods]


def review_bounds(rows):
    result = Counter()
    for r in rows:
        checks = r["boundaries"]
        if not checks:
            result["no_intervals"] += 1
            continue
        result["timed"] += 1
        for k in ("interior", "boundary", "straddling"):
            measured = [c[k] for c in checks if c[k]["bins"]]
            if not measured:
                result[k + "_no_bins"] += 1
            elif any(c["positive"] for c in measured):
                result[k + "_positive"] += 1
            elif all(c["zeros"] == c["bins"] for c in measured):
                result[k + "_all_zero"] += 1
            else:
                result[k + "_incomplete"] += 1
    return result


def assess(rows):
    checked = [r for r in rows if r["activity"] is not None]
    measures = [r["activity"] for r in checked]
    return dict(days=len(rows), requested=len(measures), unrequested=len(rows) - len(measures),
                complete=sum(not x["missing"] and not x["blanks"] for x in measures),
                empty=sum(x["missing"] == 48 for x in measures),
                first=Counter(x["bucket"] for x in measures),
                opening=Counter(x["opening"] for x in measures), comparison=Counter(x["comparison"] for x in measures),
                corroborated_1035=sum(x["first"] == "1035" and x["early_zeros"] == 12 and
                                      x["comparison"] == "complete_equal" for x in measures),
                intervals=review_bounds(checked))


def group_checks(rows):
    disputes = [r for r in rows if r["kind"] in DISPUTES]
    delayed = [r for r in rows if r["kind"] == "delayed_open"]
    controls = [r for r in rows if r["kind"] == "control"]
    by_key = {(r["symbol"], r["day"]): r for r in rows}
    require(len(by_key) == len(rows), "Duplicate activity observation")
    pairs = defaultdict(Counter)
    for r in controls:
        target = by_key[r["symbol"], r["paired"]]
        require(target["prior"] == r["day"] and target["session"] == r["session"] + 1, "Invalid adjacent pair")
        pair = ((r["activity"] or {}).get("bucket", "unrequested") + "_then_" +
                (target["activity"] or {}).get("bucket", "unrequested"))
        pairs["disputed" if target["kind"] in DISPUTES else target["kind"]][pair] += 1
    groups = dict(all=rows, disputed=disputes, control=controls, delayed=delayed,
                  band=[r for r in rows if r.get("band")], first_listing=[r for r in rows if r.get("first")],
                  monthly=[r for r in disputes if r["slot"] != "other"],
                  first_and_last=[r for r in disputes if r["slot"] in TARGET],
                  issuer_hour=[r for r in disputes if r["issuer_hour"]],
                  calendar_and_issuer=[r for r in disputes if r["issuer_hour"] and r["calendar"] == "0930_to_1030"],
                  no_calendar_or_memo=[r for r in disputes if r["new_memo"] == "no_halt_row"])
    require([len(v) for v in list(groups.values())[:8]] == [5416, 2112, 2126, 878, 395, 894, 307, 66],
            "Wrong activity population")
    for slot in sorted(TARGET):
        groups[slot] = [r for r in disputes if r["slot"] == slot]
    for stop in sorted({r["known"][0][1] for r in delayed}):
        groups["delayed_to_" + stop] = [r for r in delayed if r["known"][0][1] == stop]
    for tag in ("calendar", "previous", "new_memo", "issuer", "control", "kind"):
        for value in sorted({r[tag] for r in disputes if r[tag]}):
            groups[tag + "_" + value] = [r for r in disputes if r[tag] == value]
    return dict(groups={k: assess(v) for k, v in groups.items()}, paired=pairs,
                years={year: assess([x for x in rows if x["day"][:4] == year])
                       for year in sorted({x["day"][:4] for x in rows})})


def checks(base, activity, plan, hashes):
    original = base / EVIDENCE.name
    gaps = pinned(original / "halt-untimed.json", HALT_KEYS)
    controls = pinned(original / "halt-controls.json", CONTROL_HASH)
    earlier = {(c, d): tuple((time.fromisoformat(a), time.fromisoformat(b)) for a, b in items)
               for c, d, items in controls}
    require(len(earlier) == 878, "Unexpected known delays")
    periods, _, _ = calendars(original, gaps, earlier)
    path = base / HALTS / "observation" / (OBSERVATIONS + ".json.gz")
    notices = json.loads(gzip.decompress(path.read_bytes()))
    require(pin(notices) == OBSERVATIONS and notices["source"] == HALT_KEYS, "Wrong issuer evidence")
    historic = {(r["orig"], r["day"]): r for r in notices["observations"]}
    require(len(historic) == len(gaps) and set(historic) == set(periods), "Changed disputed coverage")
    matched = {}
    for symbol, dates in selected(plan, "available"):
        data, _ = read_one(activity, symbol, dates, hashes[pin(request(symbol, dates))])
        for day, bins in data.items():
            day = day.replace("-", "")
            require((symbol, day) not in matched, "Repeated activity result")
            matched[symbol, day] = bins
    results = []
    for meta in plan["rows"]:
        key = meta["symbol"], meta["day"]
        values = matched.pop(key, None)
        prior = historic.get(key)
        known = earlier.get(key)
        require(bool(prior) == (meta["kind"] in DISPUTES) and bool(known) == (meta["kind"] == "delayed_open"),
                "Misaligned activity observation")
        interval = periods.get(key) or known
        row = dict(meta, shape=None if values is None else window_shape(values, meta["daily_shares"]),
                   activity=None if values is None else volume_checks(values, meta["daily_shares"]),
                   boundaries=None if values is None else boundaries(values, interval), known=timing(known))
        if prior:
            require(prior["slot"] == meta["slot"] and prior["kind"] == meta["kind"]
                    and prior["calendar"] == describe(periods[key]), "Inconsistent primary claim")
            notice = prior.get("notice") or {}
            row.update(calendar=prior["calendar"], previous=prior["previous"], control=prior["control"],
                       new_memo=(prior.get("memo") or {}).get("label"), issuer=notice.get("wording"),
                       issuer_hour=notice.get("dated_hour", False))
        results.append(row)
    require(not matched, "Unassigned activity responses")
    return results


def report(base, *, save=False):
    activity = base / ACTIVITY.name
    plan = read_plan(activity)
    capture = collect(activity, plan, "available", None, None)
    manifest = json.loads((activity / "manifests" / "available.json").read_bytes())
    require(pin(manifest["responses"]) == capture["sha256"] == COVERED and
            manifest["commit"] == REVISION, "Wrong activity manifest")
    rows = checks(base, activity, plan, manifest["responses"])
    stats = group_checks(rows)
    stats.update(profiles(rows))
    require(stats["groups"]["all"]["requested"] == capture["counts"]["days"] == 140
            and stats["years"]["2020"]["requested"] == 124
            and stats["groups"]["all"]["empty"] == capture["counts"]["empty"],
            "Inconsistent observed or unrequested days")
    packet = dict(plan=CONTROL, capture=capture["sha256"], observations=OBSERVATIONS, controls=CONTROL_HASH,
                  records=rows, strategy_input_approved=False, outcomes_examined=False, holdout_locked=True)
    if save:
        persist(activity / "review", packet)
    return dict(stats, counts=capture["counts"], capture=capture["sha256"], checks=pin(packet),
                outcomes_examined=False, strategy_input_approved=False, holdout_locked=True, input_changes=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save), sort_keys=True))
