"""Audit strictly earlier SEC and Nasdaq poll receipts. Do not infer a missing filing or price response."""
from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
from contextlib import closing
from datetime import date, datetime, time, timedelta, timezone
import json
from pathlib import Path

from deepstock.data.nasdaq_halts import COVERAGE_WINDOW, VERIFIED_RADIUS
from scripts.report_sec_pilot_delivery import (
    AS_OF, DEFAULT_ROOT, END_UTC, LAST, PILOT, START, _read_only, build_report, clocks as assign,
    first_cut, parse_utc, pin, require, sessions, verified,
)
from scripts.report_us_event_logs import SEC_COVERAGE_WINDOW
from scripts.report_us_feed_polls import GUARDS, HOME, POLL_ROWS, TARGET, preserve
from scripts.report_us_halt_coverage import DT, NEW_YORK, REPLAY, delay, locked, micros, session_close
from scripts.report_us_halt_warning import clocks

FEED = "d2381467ec2d1b71e659c574652332923cc13c9ab5f111b2393afd14ee8d96ce"
MINUTE = timedelta(minutes=1)
WINDOWS = {"sec": SEC_COVERAGE_WINDOW, "nasdaq": COVERAGE_WINDOW}


def stream(rows, source):
    require(source in WINDOWS, "Unknown poll source")
    seen, good = [], []
    offset = 1 if source == "sec" else 2
    for row in rows:
        stamp = parse_utc(row[offset])
        require(stamp and stamp.utcoffset() == timedelta(0) and (not seen or seen[-1] < stamp),
                "Changed receipt sequence")
        if source == "nasdaq":
            begin = parse_utc(row[1])
            require(begin and begin.utcoffset() == timedelta(0) and begin <= stamp, "Inverted Nasdaq clocks")
        seen.append(stamp)
        if row[offset + 1] == "ok":
            good.append(stamp)
    require(good, "No successful receipt")
    return seen, good


def prior(now, attempts, good):
    """Exclude equality for earlier-only comparisons. Keep equality for the original operational measure."""
    i = bisect_left(good, now)
    j = bisect_left(good, now - VERIFIED_RADIUS)
    if j < i:
        return "earlier"
    count = bisect_left(attempts, now) - bisect_left(attempts, now - VERIFIED_RADIUS)
    result = "failed" if count else "no_receipt"
    if i < len(good) and good[i] <= now + VERIFIED_RADIUS:
        result += "_later_or_equal"
    return result


def intervals(times):
    result = []
    for now in sorted(times):
        if result and result[-1][1] == now:
            result[-1][1] += MINUTE
        else:
            result.append([now, now + MINUTE])
    return [dict(start_et=a.isoformat(), end_et=b.isoformat(), minutes=(b - a) // MINUTE) for a, b in result]


def period(t):
    if t.time() < time(9, 30):
        return "before_open"
    return "regular" if t < session_close(t.date()) else "after_close"


def at_clock(t, rows):
    attempts, good = rows
    pos = bisect_left(good, t)
    return dict(status=prior(t, attempts, good), age_us=micros(t - good[pos-1]) if pos else None,
                next_us=micros(good[pos] - t) if pos < len(good) else None)


def inspect_day(day, source, rows, reference):
    bounds = [datetime.combine(day, t, NEW_YORK) for t in WINDOWS[source]]
    start, end = bounds
    total = (end - start) // MINUTE
    require(total == 960 and VERIFIED_RADIUS == MINUTE * 2, "Changed scheduled interval")
    audited = source == "nasdaq" or sessions.is_edgar_business_day(day)
    times = [start + k * MINUTE for k in range(total)]
    missed = {t: v for t in times if (v := prior(t, *rows)) != "earlier"}
    symmetric = [t for t, value in missed.items() if not value.endswith("_later_or_equal")]
    gaps = intervals(symmetric)
    if audited:
        prefix = "feed_" if source == "sec" else ""
        require(reference[prefix+"coverage"] == round(1 - len(symmetric)/total, 4)
                and reference[prefix+"gap_count"] == len(gaps)
                and reference[prefix+"gaps"] == gaps[:len(reference[prefix+"gaps"])], "Different pilot coverage")
    else:
        require(source == "sec" and reference["feed_coverage"] is None, "Unscheduled stream")
    checks = {key: at_clock(t, rows) for key, t in clocks(day).items()}
    return dict(scheduled=audited, minutes=total, gaps=gaps, both_sides=len(symmetric),
                earlier_gaps=intervals(missed), misses={t.isoformat(): v for t, v in missed.items()},
                reasons=Counter(missed.values()), periods=Counter(period(t) for t in missed), checks=checks)


def bracket(rows, interval):
    """Locate actual successes on either side. The minute buckets need not align with those instants."""
    attempts, good = rows
    a, b = (DT(interval[k]) for k in ("start_et", "end_et"))
    i, j = bisect_left(good, a), bisect_left(good, b)
    require(i and i < len(good) and good[i-1] < a and good[i] >= b - MINUTE,
            "Unexplained earlier gap")
    left, right = good[i-1], good[i]
    failures = bisect_left(attempts, right) - bisect_right(attempts, left)
    return dict(previous=left.astimezone(NEW_YORK).isoformat(), following=right.astimezone(NEW_YORK).isoformat(),
                gap_us=micros(right-left), failed=failures, during=j-i)


def day_review(pilot, times, dates):
    sessions_by_date = {r["session"]: r for r in pilot["sessions"] if r["status"] == "complete"}
    require(sorted(sessions_by_date) == dates, "Changed original complete operating days")
    calendar, common = {}, Counter()
    for label in dates:
        day = date.fromisoformat(label)
        original = sessions_by_date[label]
        sec = inspect_day(day, "sec", times["sec"], original["sec"])
        nasdaq = inspect_day(day, "nasdaq", times["nasdaq"], original["halts"])
        calendar[label] = record = dict(sec=sec, nasdaq=nasdaq)
        if not sec["scheduled"]:
            continue
        start = datetime.combine(day, max(a for a, _ in WINDOWS.values()), NEW_YORK)
        end = datetime.combine(day, min(b for _, b in WINDOWS.values()), NEW_YORK)
        together, missed = Counter(), []
        for i in range((end - start) // MINUTE):
            t = start + i * MINUTE
            key = t.isoformat()
            absent = [name for name in WINDOWS if key in record[name]["misses"]]
            together["+".join(absent) or "neither"] += 1
            if len(absent) == 2:
                missed.append(t)
        record["missing_in_common"] = together
        record["joint_gaps"] = [dict(gap, receipts={k: bracket(v, gap) for k, v in times.items()})
                                for gap in intervals(missed)]
        common.update(together)
    both = {}
    for name in WINDOWS:
        group = [v[name] for v in calendar.values() if v[name]["scheduled"]]
        stats = dict(days=len(group), minutes=sum(v["minutes"] for v in group),
                     symmetric=sum(v["both_sides"] for v in group), earlier=sum(len(v["misses"]) for v in group),
                     reasons=sum((v["reasons"] for v in group), Counter()),
                     periods=sum((v["periods"] for v in group), Counter()))
        for label in ("decision", "open"):
            rows = [v["checks"][label] for v in group]
            stats[label] = dict(status=Counter(x["status"] for x in rows),
                                age_seconds=delay([x["age_us"] for x in rows if x["age_us"] is not None]))
        both[name] = stats
    require(sum(common.values()) == 13 * 840 and both["nasdaq"]["symmetric"] == 31
            and both["nasdaq"]["earlier"] == 36, "Unexpected overlap or original alert baseline")
    return calendar, dict(missing_in_common=common, **both)


def when(t, calendar):
    local = t.astimezone(NEW_YORK)
    daily = calendar.get(local.date().isoformat())
    if not daily or not daily["sec"]["scheduled"] or not SEC_COVERAGE_WINDOW[0] <= local.time() < SEC_COVERAGE_WINDOW[1]:
        return "outside"
    minute = local.replace(second=0, microsecond=0)
    holes = daily["sec"]["misses"]
    if minute.isoformat() in holes:
        return "during"
    early = minute - MINUTE
    if early.isoformat() in holes:
        return "first_minute_after"
    if (minute + MINUTE).isoformat() in holes:
        return "last_minute_before"
    return "elsewhere"


def delivery(accepted, public, first, header, times):
    """Count intervening receipts. Observation time does not imply the time of the HTTP request."""
    attempts, good = times
    timing = assign(public, accepted, first, header)
    deadline = sessions.decision_cutoff(first_cut(public))
    boundary = min(deadline, first)
    hits = bisect_left(good, boundary) - bisect_right(good, public) if public < boundary else 0
    calls = bisect_left(attempts, boundary) - bisect_right(attempts, public) if public < boundary else 0
    misses = "discovery" if first >= deadline else "details" if header >= deadline else "none"
    require(calls >= hits >= 0 and (misses == "none") == (timing["session"] == timing["public_day"]),
            "Inconsistent filing assignment")
    return timing, dict(missed=misses, successes=hits, failures=calls-hits,
                        available_us=micros(deadline - public), observed_us=micros(first - deadline),
                        details_us=micros(header - first), within=prior(deadline, attempts, good))


def study(feed, times, calendar, cases, headers, stored):
    receipts = feed["discoveries"]
    attempts, good = times
    start = good[0]
    require(receipts.keys() == headers.keys() == stored.keys() and cases.keys() <= receipts.keys(),
            "Unlinked filing, header or retained case")
    results = {}
    for key, row in sorted(receipts.items()):
        original = headers[key]
        channel = row["first"]
        first = parse_utc(row["observed"][channel])
        seen = parse_utc(original["captured_at_utc"])
        require(seen >= first and stored[key] in ("complete", "unparsed"), "Inverted header clock")
        status = ("stored" if stored[key] == "complete" else "replay" if original["replay_status"] == "complete"
                  else "unparsed")
        form = row["form"]
        route = "daily_only" if "feed" not in row["observed"] else "daily_first" if channel == "daily_index" else "feed"
        item = results[key] = dict(origin=route, header=status, form=form,
                                   stages=dict(discovered=when(first, calendar), header=when(seen, calendar)))
        if status == "unparsed":
            require(key not in cases, "Unparsed filing admitted")
            continue
        accepted = sessions.parse_acceptance(original["acceptance_raw"])
        public = sessions.sec_public_at(accepted, form)
        timing, diagnostic = delivery(accepted, public, first, seen, times)
        reason = "startup" if accepted < start else "deferred" if accepted < public else "active"
        item.update(observation=diagnostic, segment=reason, before_pilot=accepted < start,
                    deferred=accepted < public, evidence=pin(timing), session=timing["session"])
        item["stages"].update(public=when(public, calendar))
        item["at_public"] = prior(public, attempts, good) if item["stages"]["public"] != "outside" else "outside"
        if route == "feed":
            index = row["runs"][0][0]
            require(good[index] == first and len(row["runs"]) == 1, "First live receipt was not the start of the run")
            item["previous"] = good[index-1].isoformat() if index else None
        if key in cases:
            case = cases[key]
            expected = "deferred" if accepted < public else "startup" if accepted < start else "included"
            require(case["reason"] == expected and case["channel"] == channel
                    and all(case[k] == v for k, v in timing.items())
                    and case["source"] == ("stored" if status == "stored" else "replayed")
                    and case["session"] in calendar, "Different A4 receipt reconstruction")
            item["sample"] = case["reason"]
    return results


def breakdown(results):
    active = [r for r in results.values() if r.get("segment") == "active"]
    included = [r for r in active if r.get("sample") == "included"]
    totals = {}
    for name, rows in (("all", list(results.values())), ("active", active), ("included", included)):
        measured = [r for r in rows if r["header"] != "unparsed"]
        missed = [r for r in measured if r["observation"]["missed"] != "none"]
        totals[name] = dict(files=len(rows), sources=Counter(r["origin"] for r in rows),
                            headers=Counter(r["header"] for r in rows),
                            comparable=len(measured), segment=Counter(r["segment"] for r in measured),
                            public=Counter(r["at_public"] for r in measured),
                            cutoffs=Counter(r["observation"]["missed"] for r in measured),
                            delayed=Counter(r["segment"] + "_" + r["origin"] for r in missed),
                            intervening=sum(bool(r["observation"]["successes"]) for r in measured),
                            failures=sum(bool(r["observation"]["failures"]) for r in measured),
                            stages={k: Counter(r["stages"][k] for r in rows if k in r["stages"])
                                    for k in ("public", "discovered", "header")})
    late = [dict(assigned_session=r["session"], prior=r["previous"], header=r["header"], **r["observation"])
            for r in included if r["observation"]["missed"] != "none"]
    require(len(included) == 1274 and len(late) == 2, "Different calibrated sample")
    exceptional = [dict(segment=r["segment"], stages=r["stages"], sample=r.get("sample"), **r["observation"])
                   for r in active if r["observation"]["failures"] or "during" in r["stages"].values()]
    for r in exceptional:
        r["elapsed_us"] = r["observed_us"] + r["available_us"]
    return dict(**totals, alerts=late, exceptions=exceptional)


def switches(root, gaps):
    """Use retained run metadata to check the two successes around each common gap."""
    result = {}
    sources = (("sec", "events", "sec_feed_poll"), ("nasdaq", "halts", "halt_poll"))
    for name, path, table in sources:
        events = []
        with closing(_read_only(root / (path + ".sqlite3"))) as db:
            for gap in gaps:
                edge = gap["receipts"][name]
                span = []
                for label in ("previous", "following"):
                    stamp = DT(edge[label])
                    key = stamp.astimezone(timezone.utc).isoformat(timespec="microseconds")
                    rows = list(db.execute(
                        "SELECT p.run_id,c.started_at_utc,c.finished_at_utc,c.status,c.collector "
                        f"FROM {table} p JOIN collector_run c USING(run_id) "
                        "WHERE p.observed_at_utc=? AND p.status='ok'", (key,)))
                    require(len(rows) == 1, "Ambiguous collector association")
                    identity, begin, finish, status, collector = rows[0]
                    require(collector == ("sec" if name == "sec" else "nasdaq_halts")
                            and parse_utc(begin) <= stamp and (not finish or stamp <= parse_utc(finish)),
                            "Receipt outside recorded collector run")
                    span.append(dict(run=pin(identity), start=begin, finish=finish, status=status))
                events.append(dict(start=gap["start_et"], changed=span[0]["run"] != span[1]["run"], records=span))
        result[name] = events
    return result


def audit(root, *, progress=False):
    sec = locked(TARGET / "polls", FEED)
    nasdaq = locked(HOME / "replay", REPLAY)
    require(sec["source"] == POLL_ROWS and sec["pilot"] == PILOT and len(sec["attempts"]) == 13562
            and len(nasdaq["attempts"]) == 13154, "Wrong raw receipt scope")
    pilot = build_report(root, START, LAST, AS_OF)
    require(pin(pilot) == PILOT, "Changed pilot")
    times = {source: stream(data["attempts"], source) for source, data in (("sec", sec), ("nasdaq", nasdaq))}
    dates = [r["session"] for r in pilot["sessions"] if r["status"] == "complete"]
    calendar, summary = day_review(pilot, times, dates)
    if progress:
        print("sessions", len(dates), flush=True)
    summary["joint"] = [gap for day in calendar.values() for gap in day.get("joint_gaps", [])]
    summary["switches"] = switches(root, summary["joint"])
    findings, days, cases, headers, _ = verified(root, progress=progress)
    require(findings["pilot"] == PILOT and days == dates, "Different filing sessions")
    with closing(_read_only(root / "events.sqlite3")) as db:
        stored = dict(db.execute("SELECT accession,status FROM sec_filing WHERE created_at_utc<?", (END_UTC,)))
    results = study(sec, times["sec"], calendar, cases, headers, stored)
    summary["filings"] = breakdown(results)
    return dict(sources=[PILOT, FEED, REPLAY, findings["evidence"]], summary=summary, days=calendar,
                observations=results, **GUARDS)


def report(root=DEFAULT_ROOT, *, save=False, progress=False):
    packet = audit(root, progress=progress)
    proof = preserve(TARGET, "earlier", packet, save=save)
    return dict(proof=proof, **packet["summary"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
