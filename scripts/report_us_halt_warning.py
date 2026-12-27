"""Separate warning versions received by a clock from later schedule and reason changes."""
from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import datetime, time, timedelta
import json

from deepstock.data.nasdaq_halts import COVERAGE_WINDOW, VERIFIED_RADIUS
from deepstock.strategies.us.sec_events.sessions import decision_cutoff
from scripts.report_us_halt_coverage import (
    DT, GUARDS, HOME, NEW_YORK, REPLAY, delay, locked, micros, preserve, require, session_close,
)
from scripts.report_us_halt_timing import SOURCE

PRESENCE = "01b880958a441bccecae14dc7d8b4f0e3fec010329dc5221e284f34ad71fe504"
LABELS = ("decision", "open")
STEPS = (*LABELS, "start", "midpoint", "end", "two_minutes_later")


def clocks(day):
    cutoff = decision_cutoff(day)
    local = cutoff.astimezone(NEW_YORK)
    opened = datetime.combine(day, time(9, 30), NEW_YORK)
    require(local.time() == time(9) and local.date() == day and local < opened < session_close(day),
            "Different session clocks")
    return dict(decision=local, open=opened)


def poll_review(attempts, spans, dates):
    ids, observed = [], []
    by_date = defaultdict(list)
    for poll, started, seen, status, *_ in attempts:
        t = DT(seen)
        require(t.utcoffset() is not None and DT(started) <= t and (not ids or poll > ids[-1])
                and (not observed or t > observed[-1]), "Missing poll time or reversed order")
        ids.append(poll)
        observed.append(t)
        by_date[t.astimezone(NEW_YORK).date()].append((status, t))
    good = [[r[0], r[2]] for r in attempts if r[3] == "ok"]
    require(good == spans["clocks"] and set(by_date) == set(dates), "Different original successful polls")
    findings = {}
    for day in dates:
        calls = by_date[day]
        times = [t for status, t in calls if status == "ok"]
        begin, end = [datetime.combine(day, v, NEW_YORK) for v in COVERAGE_WINDOW]
        timeline = [t for t in times if begin - VERIFIED_RADIUS <= t < end]
        require(timeline, "No successful polls in session")
        gaps = [micros(b - a) for a, b in zip(timeline, timeline[1:])]
        # A later receipt cannot supply a missing earlier poll at a decision instant.
        missing, symmetric = [], []
        for minute in range((end - begin) // timedelta(minutes=1)):
            now = begin + timedelta(minutes=minute)
            i = bisect_left(timeline, now)
            if not i or now - timeline[i - 1] > VERIFIED_RADIUS:
                missing.append(now.isoformat())
                j = bisect_left(times, now)
                if j == len(times) or times[j] - now > VERIFIED_RADIUS:
                    symmetric.append(now.isoformat())
        findings[day.isoformat()] = dict(attempts=len(calls), successful=len(times), gaps=delay(gaps),
                                          no_recent_earlier=missing, symmetric=symmetric)
    return [DT(r[1]) for r in good], findings


def first_announcement(versions, field):
    require(field in (6, 7), "Choose a schedule field")
    former, added, changes, removed = None, [], [], []
    for row in versions:
        scheduled = row[field]
        if scheduled:
            stamp, seen = DT(scheduled), DT(row[1])
            require(stamp.utcoffset() is not None and seen.utcoffset() is not None
                    and stamp.astimezone(NEW_YORK).strftime("%m/%d/%Y") == row[3]
                    and stamp.astimezone(NEW_YORK).strftime("%H:%M:%S") == row[field - 2][:8],
                    "Schedule clock conflicts with raw source")
            if not former:
                added.append([row[0], micros(stamp - seen)])
            elif former != scheduled:
                changes.append([row[0], micros(stamp - DT(former)), micros(DT(former) - seen), micros(stamp - seen)])
        elif former:
            removed.append(row[0])
        former = scheduled
    return dict(first=added[0] if added else None, restored=added[1:], revisions=changes, removed=removed)


def version_check(history, success):
    reasons, last = [], None
    for row in history:
        poll, seen, reason, day, quote, trade, quote_at, trade_at, _ = row
        require(poll in success and success[poll] == seen and (last is None or last < poll)
                and bool(quote) == bool(quote_at) and bool(trade) == bool(trade_at)
                and (day or not (quote or trade)), "Unverified warning or schedule")
        if not reasons or reasons[-1][2] != reason:
            reasons.append([poll, seen, reason])
        last = poll
    require(reasons, "Empty key history")
    return dict(reasons=reasons, quote=first_announcement(history, 6), trade=first_announcement(history, 7),
                first_shape=shape(history[0]), last_shape=shape(history[-1]))


def shape(row):
    if not row[3]:
        return "blank"
    if row[7]:
        return "both" if row[6] else "trade"
    return "quote" if row[6] else "date"


def available(history, when):
    """Information on hand strictly before the clock. No later or final version is returned."""
    require(when.utcoffset() is not None, "An explicit time zone is required")
    found = None
    for row in history:
        if DT(row[1]) >= when:
            break
        found = row
    if found is None:
        return dict(state="unseen", reason=None, receipt=None, version=None)
    if found[7]:
        state = "future" if DT(found[7]) > when else "elapsed"
    elif found[6]:
        state = "quote_only"
    else:
        state = "date_only" if found[3] else "no_schedule"
    return dict(state=state, reason=found[2], receipt=found[1], version=found[0])


def observed(history, when, spans, polls):
    record = available(history, when)
    latest = bisect_left(polls, when) - 1
    present = latest >= 0 and any(a <= latest <= b for a, b in spans)
    require(not present or record["version"] is not None, "Present with no warning version")
    age = micros(when - polls[latest]) if latest >= 0 else None
    return dict(record, recent=age is not None and age <= micros(VERIFIED_RADIUS), present=present,
                prior_poll=latest if latest >= 0 else None, age_us=age)


def positions(item, times):
    start, end = DT(item["stamp"]), DT(item["end"])
    require(item["kind"] == "given" and start.utcoffset() is not None and end.utcoffset() is not None
            and start < end, "Two explicit exchange times required")
    stamps = dict(times, start=start, midpoint=start + (end - start) / 2, end=end,
                  two_minutes_later=end + VERIFIED_RADIUS)
    return {label: (when, "before" if when < start else "inside" if when < end else "after")
            for label, when in stamps.items()}


def fixed_cases(source, feed, ranges, polls, sessions):
    examples, residual, absent = [], [], []
    for market, panel in source["data"].items():
        for group in panel["groups"]:
            match, key, t = group["kind"], group["candidate"], DT(group["stamp"])
            if match == "unpaired":
                alternatives, earlier = [], []
                for alt in sorted(group["alternatives"]):
                    alternatives.append(dict(key=alt, at_start=observed(feed["changes"][alt], t, ranges[alt], polls)))
                for other in group["other_alerts"]:
                    if not (other["prior"] and other["same_day"]):
                        continue
                    previous = other["key"]
                    versions = feed["changes"][previous]
                    view = observed(versions, t, ranges[previous], polls)
                    require(view["state"] != "unseen" and (view["state"] in ("no_schedule", "quote_only", "date_only"))
                            == (other["status"] == "no_schedule"), "Inconsistent preceding warning")
                    later = [v for v in versions if DT(v[1]) >= t]
                    earlier.append(dict(key=previous, at_start=view, later_reasons=[v[2] for v in later],
                                        later_trade=[v[7] for v in later if v[7]]))
                residual.append(dict(market=market, rows=group["rows"], earlier=earlier, alternatives=alternatives))
                continue
            require(match in ("strict", "diagnostic") and key, "Unexpected pairing")
            for i in group["rows"]:
                item = panel["originals"][i]
                record = dict(market=market, row=i, key=key, kind=match, reason=item["reason"])
                if item["kind"] != "given":
                    require(not item["end"], "Unexpected end for a missing schedule")
                    absent.append(dict(record, label=item["kind"]))
                    continue
                instants = positions(item, sessions[t.date()])
                points = {label: dict(observed(feed["changes"][key], when, ranges[key], polls),
                                      at=when.isoformat(), position=phase)
                          for label, (when, phase) in instants.items()}
                examples.append(dict(record, points=points))
    require(Counter(v["kind"] for v in examples) == {"strict": 89, "diagnostic": 29}
            and len(residual) == 14 and len(absent) == 8, "Different explicit end population")
    return examples, residual, absent


def changes(rows, field):
    first = [item[field]["first"][1] for item in rows if item[field]["first"]]
    revised = [v for item in rows for v in item[field]["revisions"]]
    return dict(missing=len(rows) - len(first), announced=len(first), ahead=sum(x > 0 for x in first),
                at=sum(x == 0 for x in first), late=sum(x < 0 for x in first), lead=delay(first),
                revised=len(revised), extended=sum(r[1] > 0 for r in revised),
                beyond_former=sum(r[2] < 0 for r in revised), before_new=sum(r[3] > 0 for r in revised),
                restored=sum(len(item[field]["restored"]) for item in rows),
                removed=sum(len(item[field]["removed"]) for item in rows))


def describe(checks, examples, other, gaps):
    versions = list(checks.values())
    controls = {}
    for mark in LABELS:
        seen = [x for x in versions if x[mark]["state"] != "unseen"]
        controls[mark] = dict(n=len(seen), status=Counter(x[mark]["state"] for x in seen),
                              absent=sum(not x[mark]["present"] for x in seen),
                              initial_differs=sum(x[mark]["reason"] != x["reasons"][0][2] for x in seen),
                              final_differs=sum(x[mark]["reason"] != x["reasons"][-1][2] for x in seen),
                              no_recent=sum(not x[mark]["recent"] for x in versions))
    public = {}
    for kind in ("strict", "diagnostic"):
        group = [v["points"] for v in examples if v["kind"] == kind]
        public[kind] = {}
        for label in STEPS:
            points = [v[label] for v in group]
            prior = [v for v in points if v["state"] != "unseen"]
            public[kind][label] = dict(n=len(points), no_recent=sum(not x["recent"] for x in points),
                                       observed=len(prior), absent=sum(not v["present"] for v in prior),
                                       by_phase=Counter(v["position"] + "/" + v["state"] for v in points))
    earlier = [w for v in other for w in v["earlier"]]
    unresolved = dict(keys=len(other), multi=sum(len(v["alternatives"]) > 1 for v in other),
                      warnings=len(earlier), statuses=Counter(v["at_start"]["state"] for v in earlier),
                      later=sum(bool(e["later_reasons"]) for e in earlier),
                      trade_later=sum(bool(e["later_trade"]) for e in earlier))
    return dict(keys=len(checks), reason_series=Counter(">".join(str(x[2]) for x in v["reasons"]) for v in versions),
                first_final_different=sum(v["reasons"][0][2] != v["reasons"][-1][2] for v in versions),
                switches=sum(len(v["reasons"]) - 1 for v in versions), clocks=controls,
                shapes=Counter(v["first_shape"] + "/" + v["last_shape"] for v in versions),
                quote=changes(versions, "quote"), trade=changes(versions, "trade"),
                public=public, earlier=unresolved, missing_earlier=sum(len(v["no_recent_earlier"]) for v in gaps.values()),
                max_interval=max(v["gaps"]["max"] for v in gaps.values()))


def prior_days(feed, polls, spans, sessions):
    """Count unresolved prior-date alerts and their presence in each last good snapshot."""
    remaining, summary = [], {}
    for day, clocks_by_label in sessions.items():
        for label, when in clocks_by_label.items():
            prior = []
            for key, history in feed["changes"].items():
                if DT(history[0][1]) >= when or DT(feed["states"][key][4]).astimezone(NEW_YORK).date() >= day:
                    continue
                point = observed(history, when, spans[key], polls)
                if point["state"] != "elapsed":
                    prior.append(dict(point, key=key, session=day.isoformat(), label=label))
            remaining.extend(prior)
            summary[day.isoformat() + "/" + label] = dict(
                active=len(prior), absent=sum(not p["present"] for p in prior), reasons=Counter(p["reason"] for p in prior))
    return remaining, summary


def overnights(examples, feed, polls, spans, sessions):
    """Follow explicit spans through the other pilot sessions they cover. Never fill non-session clocks."""
    result = []
    for item in examples:
        start = DT(item["points"]["start"]["at"])
        end = DT(item["points"]["end"]["at"])
        key = item["key"]
        for day, targets in sessions.items():
            if not start.date() < day <= end.date():
                continue
            for label, when in targets.items():
                result.append(dict(key=key, kind=item["kind"], row=item["row"], day=day.isoformat(),
                                   label=label, inside=when < end,
                                   **observed(feed["changes"][key], when, spans[key], polls)))
    return result


def revisions(checks):
    series = Counter()
    for record in checks.values():
        announcement = record["trade"]["first"]
        mode = "none" if not announcement else "ahead" if announcement[1] > 0 else "not_early"
        series[record["reasons"][0][2] + "/" + record["reasons"][-1][2] + "/" + mode] += 1
    return series


def review_followup(carry, more):
    return dict(prior_dates={mark: dict(count=sum(v["label"] == mark for v in carry),
                                        unique=len({v["key"] for v in carry if v["label"] == mark}),
                                        absent=sum(not v["present"] and v["label"] == mark for v in carry))
                              for mark in LABELS},
                later_sessions=Counter("/".join((r["kind"], r["label"], "inside" if r["inside"] else "after",
                                                 "present" if r["present"] else "absent", r["state"]))
                                       for r in more))


def audit():
    source = locked(HOME / "crosscheck", SOURCE)
    feed = locked(HOME / "replay", REPLAY)
    spans = locked(HOME / "presence", PRESENCE)
    require(all(source[k] == feed[k] == spans[k] == v for k, v in GUARDS.items())
            and source["replay"] == spans["replay"] == REPLAY and source["control"] == feed["pilot"]
            and spans["ranges"].keys() == feed["states"].keys() == feed["changes"].keys(), "Changed pilot sources")
    sessions = {datetime.strptime(s, "%m/%d/%Y").date(): None for s in feed["dates"]}
    polls, gaps = poll_review(feed["attempts"], spans, sessions)
    sessions = {d: clocks(d) for d in sessions}
    success, checks = dict(spans["clocks"]), {}
    for key, versions in feed["changes"].items():
        start = DT(feed["states"][key][4]).astimezone(NEW_YORK)
        state = version_check(versions, success)
        inputs = {k: observed(versions, t, spans["ranges"][key], polls) for k, t in sessions[start.date()].items()}
        checks[key] = dict(state, **inputs)
    require(len(checks) == 1172 and len(sessions) == 14 and len(polls) == 13146
            and sum(len(v["reasons"]) > 1 for v in checks.values()) == 45, "Different pilot population")
    examples, residual, unscheduled = fixed_cases(source, feed, spans["ranges"], polls, sessions)
    summary = describe(checks, examples, residual, gaps)
    carry, calendar = prior_days(feed, polls, spans["ranges"], sessions)
    other = overnights(examples, feed, polls, spans["ranges"], sessions)
    summary.update(review_followup(carry, other), first_trade_by_reason=revisions(checks),
                   symmetric_gap=sum(len(r["symmetric"]) for r in gaps.values()))
    return dict(carry=carry, calendar=calendar, other_sessions=other, receipts=[REPLAY, PRESENCE, SOURCE], checks=checks, public=examples, gaps=gaps,
                unpaired=residual, no_exchange_end=unscheduled, summary=summary, **GUARDS)


def report(*, save=False):
    packet = audit()
    key = preserve(HOME, "warning", packet, save=save)
    return dict(proof=key, **packet["summary"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
