"""Measure how far the original SEC amendment references precede startup or their own amendments."""
from __future__ import annotations

import argparse
from datetime import date
from functools import lru_cache
import json

from scripts.report_us_amendment_references import (
    BOUNDARY, FOLDER, GUARDS, START, STOP, TARGET, locked, parse_utc, pin, preserve, report as annotations,
    require, sessions,
)
from scripts.report_us_live_groups import elapsed
from scripts.report_us_pilot_originals import REFERENCES, SELECTION, selection

PROOF = "104b7988851ce8d1f59c58970f21113bbe170d8ead8d2f3753e20fdaf4814880"
DAYS = (0, 3, 5, 10, 20, 40, 60, 120, 252)
FIRST = date.fromisoformat(START)


@lru_cache(maxsize=None)
def span(stamp, end):
    """Distance zero includes the endpoint. A quoted closed date stays unresolved."""
    require(stamp <= end and sessions.is_edgar_business_day(end), "Outside the observed EDGAR clock")
    if not sessions.is_edgar_business_day(stamp):
        return None
    distance = elapsed(stamp, end)
    test = sessions.edgar_business_days_between(stamp, end)
    require(test == distance and (distance == 0) == (stamp == end), "Inconsistent filing-day count")
    return distance


def claim(ref, filed, first=FIRST):
    day = date.fromisoformat(ref["day"])
    require(first <= filed and day <= filed and ref["explicit"] and ref["verb"] == "filed"
            and ref["business"] == sessions.is_edgar_business_day(day)
            and ref["in_window"] == (day >= first), "Unverified original citation")
    rolling = span(day, filed)
    startup = span(day, first) if day < first else 0 if rolling is not None else None
    if rolling is not None:
        expected = startup + span(first, filed) if day < first else span(day, filed)
        require(rolling == expected, "Inconsistent rolling coverage")
    return dict(day=ref["day"], earlier=day < first, calendar_before=max(0, (first-day).days),
                calendar_elapsed=(filed-day).days, startup=startup, rolling=rolling,
                cited_day_matches=len(ref["matches"]), evidence=pin(ref))


def explain(row, header, event):
    filed = date.fromisoformat(row["filed"])
    require(START <= row["filed"] == header["filed"] <= STOP and header["form"] == "8-K/A"
            and sessions.is_edgar_business_day(filed) and row["cik"] in header["filers"]
            and row["period"] == header["period"] and row["link"] == pin(event)
            and event["at_link"] == row["choices"] and event["cik"] == row["cik"]
            and parse_utc(header["accepted"]) <= parse_utc(header["parsed"]) <= parse_utc(event["linked"]),
            "Changed amendment, link or filing clock")
    dates = [claim(r, filed) for r in row["references"] if r["explicit"]]
    inside = sum(not d["earlier"] for d in dates)
    require(all(d["cited_day_matches"] == int(not d["earlier"]) for d in dates),
            "Different in-window candidates")
    return dict(cik=row["cik"], key=row["key"], linked=bool(row["choices"]), cited=dates,
                inside=inside, earlier=len(dates)-inside, observed=pin(header), proof=pin(row),
                hrefs=len(row["hrefs"]), known_href=bool(row["confirmed_id"]),
                period_before=row["period"] < START, link=pin(event))


def coverage(rows, clock, bound):
    require(clock in ("startup", "rolling") and type(bound) is int and bound >= 0, "Invalid lookback")
    sizes, reached, single = [], [], []
    for row in rows:
        dates = row["cited"]
        if not dates:
            continue
        passed = [d[clock] is not None and d[clock] <= bound for d in dates]
        sizes.append(len(passed))
        reached.append(sum(passed))
        single.append(len(dates) == 1 and passed[0])
    return dict(days=bound, dates=sum(reached), any=sum(v > 0 for v in reached),
                all=sum(s == v for s, v in zip(sizes, reached, strict=True)),
                partial=sum(0 < v < s for s, v in zip(sizes, reached, strict=True)),
                single=sum(single))


def curve(rows, clock):
    checks = [coverage(rows, clock, width) for width in DAYS]
    for previous, new in zip(checks, checks[1:]):
        require(all(new[k] >= previous[k] for k in ("any", "all", "dates", "single"))
                and new["any"] == new["all"] + new["partial"], "Nonmonotonic date coverage")
    return checks


def limits(rows):
    dates = [d for r in rows for d in r["cited"]]
    older = [d for d in dates if d["earlier"]]
    known = [d for d in older if d["startup"] is not None]
    pairs = [(r["cik"], d["day"]) for r in rows for d in r["cited"] if d["earlier"]]
    caps = {k: max((d[k] for d in dates if d[k] is not None), default=None)
            for k in ("startup", "rolling", "calendar_before", "calendar_elapsed")}
    return dict(documents=len(rows), linked=sum(r["linked"] for r in rows), issuers=len({r["cik"] for r in rows}),
                no_date=sum(not r["cited"] for r in rows), multiple=sum(len(r["cited"]) > 1 for r in rows),
                with_paths=sum(bool(r["hrefs"]) for r in rows), matched_paths=sum(r["known_href"] for r in rows),
                references=len(dates), prior=len(older), closed=len(older)-len(known),
                prior_dates=len({d["day"] for d in older}), valid_prior_dates=len({d["day"] for d in known}),
                prior_issuer_dates=len(set(pairs)), earlier_amendments=sum(r["earlier"] > 0 for r in rows),
                mixed=sum(bool(r["earlier"] and r["inside"]) for r in rows),
                earlier_period=sum(r["period_before"] for r in rows), maximum=caps,
                startup=curve(rows, "startup"), rolling=curve(rows, "rolling"))


def review():
    require(annotations()["proof"] == REFERENCES, "Different reviewed references")
    facts = locked(FOLDER / "references", REFERENCES)
    group = locked(TARGET / "amendments", BOUNDARY)
    selected = selection(facts, group)
    require(pin(selected) == SELECTION, "Changed in-window candidates")
    events = {r["key"]: r for r in group["links"]}
    rows = [explain(r, group["records"][r["key"]], events[r["key"]]) for r in facts["records"]]
    found = [r for r in rows if r["linked"]]
    unlinked = [r for r in rows if not r["linked"]]
    remaining = [r for r in unlinked if not r["inside"]]
    require(len(rows) == len(events) == len({r["key"] for r in rows}) == 45 and len(found) == 7
            and len(remaining) == 36 and sum(r["inside"] for r in rows) == 9
            and sum(r["earlier"] for r in rows) == 34, "Changed date or link population")
    groups = dict(linked=limits(found), unlinked=limits(unlinked), outside=limits(remaining), all=limits(rows))
    return dict(sources=[BOUNDARY, REFERENCES, SELECTION], rows=rows, groups=groups, **GUARDS)


def report(*, save=False):
    packet = review()
    # The archive includes the canonical final newline. The embedded event hashes do not.
    key = preserve(FOLDER, "lookback", packet, save=False)
    require(key == PROOF, "Changed lookback or observed references")
    if save:
        require(preserve(FOLDER, "lookback", packet, save=True) == key, "Different archived record")
    return dict(proof=key, **packet["groups"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
