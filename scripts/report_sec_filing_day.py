"""Recheck the previous SEC filing-day bounds on the fixed 200-event sample. Offline and research only."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
import json

from deepstock.data.store import write_json
from deepstock.strategies.us.sec_events import sessions
from scripts.report_sec_cutoff_margins import (
    LAG, OUTPUT, RESULT, check_existing, measure, packet, pin, read_tables, require, span,
)

PROOF = "3b46f9ebd1ef5603fa51b0a214c6b8cd80f292552c46766dab4ef53ee592d4c0"


def clock(accepted, filed):
    """The actual filing day bounds access. Acceptance does not timestamp the start of transmission."""
    require(accepted.utcoffset() == timedelta(0) and not accepted.microsecond and LAG == timedelta(minutes=30),
            "Wrong acceptance precision, zone or lag")
    local = accepted.astimezone(sessions.NEW_YORK)
    require(sessions.is_edgar_business_day(local.date()) and sessions.is_edgar_business_day(filed)
            and local.date() <= filed and time(6) <= local.time() <= time(22), "Invalid EDGAR filing day")
    opening = datetime.combine(filed, time(6), sessions.NEW_YORK).astimezone(timezone.utc)
    late = local.time() > time(17, 30)
    if filed == local.date():
        label = "late_same" if late else "same"
    elif sessions.next_edgar_business_day(local.date()) == filed:
        label = "late_next" if late else "other_next"
    else:
        label = "other_later"
    return label, max(accepted + LAG, opening)


def last_window(sec, periodic, public):
    """Take the minimum of the three remaining spans. A minute's lower endpoint is open."""
    require(len(public) == 2 and 0 <= public[0] < public[1] and sec > 0 and periodic > 0, "Invalid source bounds")
    fixed = min(sec, periodic)
    if fixed <= public[0]:
        label = "joint_fixed" if sec == periodic else "sec" if sec < periodic else "periodic"
    else:
        label = "distribution" if public[1] < fixed else "overlap"
    return [min(fixed, v) for v in public], label


def compare(event, baseline):
    require(int(event["index"]) == baseline["i"] and event["session"] == baseline["day"]
            and event["accession"] == baseline["accession"] and (event["filed"] or None) == baseline["filed"],
            "Changed original result or filing")
    row = dict(i=baseline["i"], initial=pin(baseline), state="unmatched", possible=False,
               eps=baseline["eps"], bound=None, periodic=None, joint=None, latest=None,
               reduced=False, reduced_joint=False)
    if not event["form"]:
        require(not baseline["possible"] and not event["accepted_utc"], "Unexpected timing on absent filing")
        return row
    require(event["form"] in ("10-K", "10-Q"), "Unsupported EDGAR form")
    day = date.fromisoformat(baseline["day"])
    accepted = datetime.fromisoformat(event["accepted_utc"])
    filed = date.fromisoformat(event["filed"])
    label, bound = clock(accepted, filed)
    cutoff = sessions.decision_cutoff(day)
    possible = bound < cutoff
    row.update(state=label, bound=bound.isoformat(), possible=possible, report=event["report_accession"])
    if possible:
        require(baseline["possible"] and baseline["periodic"] == span(cutoff, accepted + LAG),
                "Unexpected gain or changed baseline margin")
        row["periodic"] = span(cutoff, bound)
        row["reduced"] = row["periodic"] < baseline["periodic"]
        if baseline["timed"]:
            new, latest = last_window(baseline["sec"][0], row["periodic"][0], baseline["release"])
            require(all(a <= b for a, b in zip(new, baseline["joint"], strict=True)), "Increased public window")
            row.update(joint=new, latest=latest, reduced_joint=new != baseline["joint"])
    return row


def evidence(output=None):
    earlier = packet()
    require(pin(earlier) == RESULT, "Different original timing checks")
    if output is not None:
        check_existing(output, earlier["records"])
        saved = json.loads((output / "cutoff-margins" / (RESULT + ".json")).read_bytes())
        require(saved == earlier, "Changed accepted cutoff evidence")
    _, rows = read_tables()
    records = [compare(event, old) for event, old in zip(rows, earlier["records"], strict=True)]
    return dict(original=RESULT, records=records, historical_delivery_verified=False, strategy_input_approved=False,
                trials_run=0, holdout_locked=True, timing_adjustments=0)


def summary(data):
    rows = data["records"]
    return dict(proof=pin(data), status=Counter(r["state"] for r in rows),
                possible=measure(rows, "periodic"), joint=measure(rows, "joint"),
                latest=Counter(r["latest"] for r in rows if r["joint"]),
                reduced=[r["i"] for r in rows if r["reduced"]],
                shorter=[r["i"] for r in rows if r["reduced_joint"]],
                eps=[[r["i"], r["joint"]] for r in rows if r["eps"]],
                holdout_locked=True, trials_run=0, strategy_input_approved=False,
                historical_delivery_verified=False, timing_adjustments=0)


def report(output=None, *, save=False):
    data = evidence(output)
    results = summary(data)
    require(results["proof"] == PROOF, "Changed filing-day audit")
    if save:
        require(output is not None, "Verify private evidence before saving")
        path = output / "filing-day" / (PROOF + ".json")
        if not path.exists():
            write_json(path, data)
        require(json.loads(path.read_bytes()) == data, "Changed filing-day register")
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archived", action="store_true")
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(OUTPUT if args.archived else None, save=args.save), sort_keys=True))
