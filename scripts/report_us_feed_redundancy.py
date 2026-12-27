"""Stress the original SEC receipt schedule using only retained, time-ordered successful broadcasts."""
from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter
from datetime import date
import json
from pathlib import Path

from scripts.report_sec_index_recovery import EVENT_TIMES, distance
from scripts.report_sec_pilot_delivery import (
    DEFAULT_ROOT, PILOT, clocks, first_cut, parse_utc, pin, require, sessions, verified,
)
from scripts.report_us_feed_clocks import stream
from scripts.report_us_feed_registrants import CLOCKS, FEED, GUARDS, TARGET, locked, preserve

PARTIES = "3151113b70acad9ef696c8f38941f1343b5a236e6e729b52906e912e8f7a7677"


def count_before(times, span, decision):
    """Each successful response is one opportunity, regardless of the number of associated CIKs."""
    if span is None:
        return 0
    start, end = span
    require(0 <= start <= end < len(times), "Invalid appearance interval")
    return max(0, min(bisect_left(times, decision), end + 1) - start)


def missing(times, span, index, skipped):
    """No extrapolation past the final captured appearance or past the observation window."""
    require(skipped in (0, 1, 2), "Unexpected omitted count")
    options = []
    if span is not None:
        start, end = span
        require(0 <= start <= end < len(times), "Bad receipt indices")
        if start + skipped <= end:
            options.append((times[start + skipped], "feed"))
    if index is not None:
        options.append((index, "daily_index"))
    return min(options) if options else (None, "unknown")


def optimistic(times, span, index, skipped, public, assigned, historical):
    """A lower time bound only. Give neither the actual nor a replayed header an earlier observation."""
    found, origin = missing(times, span, index, skipped)
    if found is None:
        return dict(origin=origin, observed=None, bound=None, day=None, actual=None, historical=None)
    ready = max(public, found)
    day = first_cut(ready)
    return dict(origin=origin, observed=found.isoformat(), bound=ready.isoformat(), day=day.isoformat(),
                actual=distance(assigned, day), historical=distance(historical, day))


def example(case, header, discovery, note, edge, times):
    observed = {c: parse_utc(t) for c, t in discovery["observed"].items()}
    span = edge["indices"] if edge else None
    require((span is not None) == ("feed" in observed) and discovery["form"] == header["form"] == note["form"]
            and (not span or (discovery["runs"] == [span] and times[span[0]] == observed["feed"])),
            "Wrong broadcast, form or source")
    index = observed.get("daily_index")
    first = observed[discovery["first"]]
    require(first == min(observed.values()) == missing(times, span, index, 0)[0], "Different discovery")
    result = dict(header=note["header"], source=note["origin"], span=span, sample=note.get("sample"),
                  censored=bool(edge and edge["right_censored"]), parties=len(edge["ciks"]) if edge else None,
                  first=first.isoformat(), header_at=parse_utc(header["captured_at_utc"]).isoformat(),
                  possible=span[1] + 1 - span[0] if span else 0)
    accepted = sessions.parse_acceptance(header["acceptance_raw"])
    public = sessions.sec_public_at(accepted, header["form"])
    values = clocks(public, accepted, first, parse_utc(result["header_at"]))
    if note["header"] == "unparsed":
        require(not case and header["replay_status"] == "unparsed" and not result["sample"], "Unknown admitted")
        # The response and its acceptance time are observed. Its item and actual parse readiness are unknown.
        result["technical"] = {k: count_before(times, span, sessions.decision_cutoff(date.fromisoformat(values[k])))
                               for k in ("public_day", "session", "historical")}
        return result
    require(header["replay_status"] == "complete" and pin(values) == note["evidence"]
            and bool(case) == bool(result["sample"]) and (not case or (
                case["reason"] == result["sample"] and all(case[k] == v for k, v in values.items()))),
            "Wrong event clock")
    dates = {k: date.fromisoformat(values[k]) for k in ("public_day", "session", "historical")}
    counts = {k: count_before(times, span, sessions.decision_cutoff(d)) for k, d in dates.items()}
    trials = {}
    for n in (1, 2):
        r = optimistic(times, span, index, n, public, dates["session"], dates["historical"])
        if r["observed"]:
            require(parse_utc(r["observed"]) >= first, "Moved a receipt before discovery")
        for name, clock in (("actual", "session"), ("historical", "historical")):
            decision = sessions.decision_cutoff(dates[clock])
            can_recover = counts[clock] > n or (index is not None and index < decision)
            require((r[name] is not None and r[name] <= 0) == can_recover, "Optimistic cutoff mismatch")
        trials[str(n)] = r
    require(not trials["2"]["day"] or (trials["1"]["day"] and trials["1"]["day"] <= trials["2"]["day"]),
            "A second omission improved rediscovery")
    result.update(segment=note["segment"], session=values["session"], public=values["public"],
                  public_day=values["public_day"], historical=values["historical"], ready=values["ready"],
                  counts=counts, losses=trials, tags=[i for i in ("2.02", "5.02") if i in header["items"]])
    return result


def failures(values):
    return Counter("unknown" if x is None else "earlier" if x < 0 else "same" if x == 0 else "later" for x in values)


def group(rows):
    data = [r for r in rows if "counts" in r]
    seen = [r for r in data if r["span"]]
    sessions_seen = sorted({r["session"] for r in data})
    bins = {}
    for k in ("public_day", "session", "historical"):
        counts = [r["counts"][k] for r in seen]
        bins[k] = Counter(str(i) if i < 3 else "3+" for i in counts)
    losses = {}
    for key in ("1", "2"):
        details = [r["losses"][key] for r in data]
        delays = [r for r in data if (r["losses"][key]["actual"] or 0) > 0]
        losses[key] = dict(routes=Counter(v["origin"] for v in details), actual=failures(v["actual"] for v in details),
                           historical=failures(v["historical"] for v in details),
                           affected_starts=len({r["span"][0] for r in delays if r["span"]}),
                           affected_days=Counter(r["session"] for r in delays),
                           tags=Counter("+".join(r["tags"]) or "other" for r in delays))
    return dict(filings=len(rows), measured=len(data), appearances=sum(r["possible"] for r in rows),
                first_broadcasts=len({r["span"][0] for r in rows if r["span"]}),
                with_feed=len(seen), right_censored=sum(r["censored"] for r in rows),
                sessions=len(sessions_seen), bins=bins, losses=losses)


def review(results):
    rows = list(results.values())
    live = [r for r in rows if r.get("segment") == "active"]
    sample = [r for r in rows if r["sample"] == "included"]
    require(len(rows) == 3155 and len(live) == 2776 and len(sample) == 1274 and all(r["segment"] == "active" for r in sample),
            "Changed pilot membership")
    totals = dict(all=group(rows), active=group(live), sample=group(sample))
    for name, part in (("all", rows), ("sample", sample)):
        for label in ("stored", "replay", "unparsed"):
            totals[name + "_" + label] = group([r for r in part if r["header"] == label])
    for tag in ("2.02", "5.02", "both", "other"):
        subset = [r for r in sample if tag in r["tags"] or (tag == "both" and len(r["tags"]) == 2)
                  or (tag == "other" and not r["tags"])]
        totals[tag] = group(subset)
    return totals


def report(root=DEFAULT_ROOT, *, save=False, progress=False):
    feed = locked(TARGET / "polls", FEED)
    earlier = locked(TARGET / "earlier", CLOCKS)
    parties = locked(TARGET / "parties", PARTIES)
    findings, days, cases, headers, _ = verified(root, progress=progress)
    notes = earlier["observations"]
    require(findings["pilot"] == PILOT and findings["evidence"] == EVENT_TIMES and len(days) == 14
            and parties["sources"] == [PILOT, FEED, CLOCKS] and notes.keys() == headers.keys()
            and parties["edges"].keys() <= notes.keys() and feed["discoveries"].keys() == notes.keys(),
            "Inconsistent pilot sources")
    _, times = stream(feed["attempts"], "sec")
    require(times == [parse_utc(feed["attempts"][i][1]) for i in feed["success"]], "Wrong feed order")
    rows = {k: example(cases.get(k), header, feed["discoveries"][k], notes[k], parties["edges"].get(k), times)
            for k, header in sorted(headers.items())}
    summary = review(rows)
    require(summary["all"]["appearances"] == parties["summary"]["entries"] - feed["summary"]["repeated_in_poll"]
            and summary["all"]["right_censored"] == 100 and summary["all"]["measured"] == 3153,
            "Wrong appearance allocation")
    unknown = [r["technical"] for r in rows.values() if "technical" in r]
    require(len(unknown) == 2, "Changed unresolved item count")
    payload = dict(sources=[PILOT, FEED, CLOCKS, PARTIES, EVENT_TIMES], observations=rows,
                   summary=summary, technical=unknown, successful=len(times), sessions=days, **GUARDS)
    proof = preserve(TARGET, "losses", payload, save=save)
    return dict(proof=proof, summary=summary, technical=unknown, successful=len(times), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
