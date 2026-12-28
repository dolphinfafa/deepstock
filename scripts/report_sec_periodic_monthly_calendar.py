"""Review 2024 XNYS boundaries on retained periodic originals, independent of same-session 8-K use."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, time
import json

from scripts.report_sec_filing_day import clock
from scripts.report_sec_periodic_fiscal import PROOF as FISCAL, SELECTION, documents, frozen
from scripts.report_sec_periodic_joint_clocks import (
    GUARDS, OUTPUT, PROOF as PRIOR, ROOT, pin, previous, read_tables, require, sessions, write_json,
)


ENDS = (31, 29, 28, 30, 31, 28, 31, 30, 30, 31, 29, 31)
PROOF = "69ff9a462196c3380749a60420ec93037cb07f2d38e425e19999e626708840a3"


def calendar():
    days = sessions.sessions_between(date(2024, 1, 1), date(2024, 12, 31))
    require(len(days) == len(set(days)) == 252 and days == sorted(days), "Unexpected trading calendar")
    result = []
    for m, d in enumerate(ENDS, 1):
        group = [v for v in days if v.month == m]
        last = date(2024, m, d)
        require(group[-1] == last, "Wrong final session")
        cutoff = sessions.decision_cutoff(last)
        close = sessions.session_close(last)
        require(cutoff.astimezone(sessions.NEW_YORK).time() == time(9)
                and close.astimezone(sessions.NEW_YORK).time() == time(13 if m == 11 else 16)
                and cutoff < close, "Different hours")
        following = None
        if m < 12:
            nxt = days[days.index(last)+1]
            require(nxt == sessions.next_session(last) and nxt.month == m+1, "Wrong next session")
            following = sessions.decision_cutoff(nxt)
        result.append(dict(day=last.isoformat(), sessions=len(group), cutoff=cutoff.isoformat(),
                           close=close.isoformat(), following=following.isoformat() if following else None))
    return result


def classify(cal, stamp, month):
    require(stamp.tzinfo and 1 <= month <= 12 and len(cal) == 12, "Missing calendar or timezone")
    def first(field):
        return next((n for n, row in enumerate(cal, 1) if row[field] and stamp < datetime.fromisoformat(row[field])), None)
    start, end, later = (first(k) for k in ("cutoff", "close", "following"))
    current = cal[month-1]
    earlier = stamp < datetime.fromisoformat(current["cutoff"])
    at_close = stamp < datetime.fromisoformat(current["close"])
    next_day = stamp < datetime.fromisoformat(current["following"]) if current["following"] else None
    relative = ("outside" if start is None else "before" if start < month else "same" if start == month else "after")
    return dict(first=start, close=end, following=later, relative=relative, by_end=earlier, by_close=at_close,
                by_next=next_day, anchored=max(month, start) if start else None)


def stamp(doc, entry, facts):
    when = datetime.fromisoformat(doc["accepted"])
    state, bound = clock(when, date.fromisoformat(doc["filed"]))
    require(entry["identity"] == pin(doc) and entry["accepted"] == doc["accepted"]
            and entry["filing"] == doc["filed"] and entry["earliest"] == bound.isoformat()
            and entry["state"] == state and facts["form"] == doc["form"]
            and datetime.fromisoformat(entry["observed"]) > when, "Changed original reporting date")
    return bound


def review(cal, event, source, fiscal, history, facts):
    i = event["index"]
    day = date.fromisoformat(event["session"])
    require(0 <= i < 200 and i == history["index"] == int(source["index"]) and day.year == 2024
            and source["session"] == event["session"] and sessions.decision_cutoff(day).isoformat() == history["cutoff"]
            and fiscal["source"] == pin(event) and history["accepted"] == source["results_accepted_utc"],
            "Wrong filing or decision day")
    row = dict(index=i, source=pin([event, source, fiscal, history]), cik=source["cik"], month=day.month,
               status=history["status"], fiscal=fiscal["status"], combined=history["combined"],
               both=history["both"], original=history["possible"], reports=len(history["periodic"]))
    if not event["current"]:
        require(not row["reports"] and row["status"] == fiscal["status"] == "no_current",
                "Unexpected current report")
        return row
    docs = [event["current"]] + event["candidates"]
    require(len(docs) == row["reports"] <= 2 and event["current"]["accession"] == source["report_accession"]
            and all(doc["cik"] == int(source["cik"]) for doc in docs), "Wrong periodic identity")
    bounds = [stamp(doc, old, facts[doc["url"]])
              for doc, old in zip(docs, history["periodic"], strict=True)]
    latest = max(bounds)
    refs = [r for r in history["annuals"] if r]
    for r in refs:
        state, when = clock(datetime.fromisoformat(r["accepted"]), date.fromisoformat(r["filing"]))
        require(state == r["state"] and when.isoformat() == r["earliest"] and when < latest,
                "Unexpected cited annual availability")
    receipt = max(datetime.fromisoformat(r["observed"]) for r in history["periodic"] + refs)
    require((latest < sessions.decision_cutoff(day)) == row["original"] and bounds[0] == latest
            and row["both"] == (len(refs) == 2) and len(docs) == (1 if row["status"] == "no_pair" else 2),
            "Changed periodic ordering")
    row.update(current=pin(docs[0]), filed=docs[0]["filed"], multiple=any(not facts[d["url"]]["sole"] for d in docs),
               lower=latest.isoformat(), historical=classify(cal, receipt, day.month),
               available=classify(cal, latest, day.month), arrival=receipt.isoformat())
    return row


def inspect():
    old = previous(ROOT / "joint-clocks", PRIOR)
    periods = previous(OUTPUT / "fiscal-periods", FISCAL)
    sample = frozen()
    require(pin(sample) == SELECTION and len(sample) == 200, "Different 8-K selection")
    facts = dict(zip(documents(sample), periods["records"], strict=True))
    _, sources = read_tables()
    slots = calendar()
    rows = [review(slots, a, b, c, d, facts)
            for a, b, c, d in zip(sample, sources, periods["pairs"], old["records"], strict=True)]
    require(len(facts) == 364 and len({r["current"] for r in rows if r["reports"]}) == 183 and
            Counter(r["reports"] for r in rows) == {0: 17, 1: 2, 2: 181} and sum(r["original"] for r in rows) == 40
            and sum(r["combined"] for r in rows) == 20, "Changed historical calendar population")
    return dict(host="quantitative", inputs=[PRIOR, FISCAL, SELECTION], calendar=slots, records=rows,
                timing_adjustments=0, outcomes_examined=False, **GUARDS)


def profile(rows):
    seen = [r for r in rows if r["reports"]]
    values = [r["available"] for r in seen]
    return dict(events=len(rows), issuers=len({r["cik"] for r in rows}), current=len(seen),
                filing_days=len({r["filed"] for r in seen}), forms=len({r["current"] for r in seen}),
                fiscal=Counter(r["fiscal"] for r in rows), multiple=sum(r["multiple"] for r in seen),
                original=sum(r["original"] for r in seen), relative=Counter(r["relative"] for r in values),
                by_end=sum(r["by_end"] for r in values), by_close=sum(r["by_close"] for r in values),
                by_next=Counter(str(r["by_next"]) for r in values),
                newly_possible=sum(r["available"]["by_end"] and not r["original"] for r in seen),
                local=sum(r["historical"]["first"] is not None for r in seen),
                first=Counter(str(r["first"]) for r in values), anchored=Counter(str(r["anchored"]) for r in values))


def counts(data):
    pairs = [r for r in data if r["reports"] == 2]
    groups = dict(all=data, pairs=pairs, quarterly=[r for r in pairs if r["status"] == "quarterly"],
                  annual=[r for r in pairs if r["status"] == "annual"], both=[r for r in pairs if r["both"]],
                  combined=[r for r in pairs if r["combined"]])
    return {k: profile(v) for k, v in groups.items()}


def report(*, save=False):
    doc = inspect()
    require(pin(doc) == PROOF, "Different monthly clock comparison")
    if save:
        path = ROOT / "monthly-calendar" / (PROOF+".json")
        if not path.exists():
            write_json(path, doc)
        require(previous(path.parent, PROOF) == doc, "Changed first calendar")
    return dict(proof=PROOF, counts=counts(doc["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
