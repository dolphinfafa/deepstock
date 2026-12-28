"""Review dated release minutes and original periodic availability. No signal or receipt inference."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta
import json

from scripts.report_sec_cutoff_margins import RESULT, packet as original, span
from scripts.report_sec_filing_day import PROOF as FILING, evidence
from scripts.report_sec_periodic_joint_clocks import (
    GUARDS, OUTPUT, PROOF as DOCUMENTS, ROOT, pin, previous, read_tables, require, sessions, write_json,
)
from scripts.report_sec_release_window import LAG, REGISTER, comparison, observations


PROOF = "b1a3202cc14d2e9552476201f3c64c3e828881e81cf929ce765d9a78e34a98a0"


def relation(begin, stop, stamp):
    require(all(x.utcoffset() == timedelta(0) for x in (begin, stop, stamp))
            and begin.second == begin.microsecond == 0 and stop-begin == timedelta(minutes=1),
            "Expected a single published UTC minute")
    return "public_first" if stop <= stamp else "periodic_first" if stamp < begin else "same_minute"


def compare(i, event, source, clock, filing, study):
    require(i == int(event["index"]) == int(source["index"]) == clock["i"] == filing["i"] == study["index"]
            and event["accession"] == source["accession"] == clock["accession"] and clock["source"] == pin(source)
            and clock["day"] == event["session"] and filing["initial"] == pin(clock)
            and study["possible"] == filing["possible"] == clock["possible"]
            and study["accepted"] == event["results_accepted_utc"], "Different source or event assignment")
    accepted = datetime.fromisoformat(study["accepted"])
    cutoff = datetime.fromisoformat(study["cutoff"])
    day = date.fromisoformat(clock["day"])
    checked = comparison(source, accepted, day)
    timed = bool(checked["bounds"])
    require(cutoff == sessions.decision_cutoff(day) and clock["timed"] == timed
            and clock["decision"] == checked["decision"], "Decision time changed")
    item = study["periodic"][0] if study["periodic"] else None
    require((item is not None) == bool(event["form"]) and (not item or (
        item["accepted"] == event["accepted_utc"] and item["earliest"] == filing["bound"]
        and item["possible"] == study["possible"] and event["report_accession"] == filing["report"])),
        "Different periodic clock")
    base = dict(index=i, source=pin([event, source, clock, filing, study]), kind=source["kind"],
                evidence="minute" if timed else "day" if source["publication_day"] else "undated",
                public_8k=checked["relation"], public_session=checked["decision"], possible=study["possible"],
                both=study["both"], combined=study["combined"], joint=study["all_possible"],
                h4=study["intersection"], current=item is not None, quarterly=study["status"] == "quarterly")
    if not timed:
        require(not source["clock_et"] and clock["joint"] is None and not filing["joint"],
                "Unexpected time on date-only release")
        return base
    first, stop = [datetime.fromisoformat(checked[k]) for k in ("begin", "stop_exclusive")]
    public_day = date.fromisoformat(checked["bounds"][0])
    require(checked["bounds"] == [public_day.isoformat()]*2 and public_day <= day
            and span(cutoff, first+LAG, stop+LAG) == clock["release"], "Different published minute")
    if item:
        stamp = datetime.fromisoformat(item["accepted"])
        when = datetime.fromisoformat(item["earliest"])
        relevant = [v for v in study["periodic"]+study["annuals"] if v]
        require(max(datetime.fromisoformat(v["earliest"]) for v in relevant) == when,
                "Comparator or cited annual later than current form")
        release_cut = sessions.decision_cutoff(public_day)
        first_filing_day = sessions.assign_session(when)[0]
        first_filing_cut = sessions.decision_cutoff(first_filing_day)
        require((when < cutoff) == study["possible"] and first_filing_cut > when and (not study["both"] or study["all_possible"] == study["possible"]),
                "Different filing or source boundary")
        base.update(relative=relation(first, stop, stamp), before_public_cut=when < release_cut,
                    public_before_filing=stop+LAG <= first_filing_cut, same_session=first_filing_day == public_day,
                    bound_at_release=relation(first+LAG, stop+LAG, when))
        if study["possible"]:
            window = span(cutoff, first+LAG, stop+LAG,
                          max(when, sessions.sec_public_at(accepted, "8-K"), accepted+LAG))
            require(window == filing["joint"], "Different original joint span")
            base.update(last=filing["latest"], window=window)
    return base


def inspect():
    verified = previous(ROOT / "joint-clocks", DOCUMENTS)
    old = original()
    filings = evidence(OUTPUT)
    require(old["source"] == REGISTER and pin(old) == RESULT and pin(filings) == FILING
            and verified["host"] == "quantitative", "Prior release evidence changed")
    _, records = read_tables()
    public, earlier = observations()
    rows = [compare(i, event, public[i], a, b, c) for i, (event, a, b, c) in enumerate(
            zip(records, old["records"], filings["records"], verified["records"], strict=True))]
    require(len(rows) == 200 and len(earlier) == 69 and sum(r["evidence"] == "minute" for r in rows) == 190
            and sum(r["both"] for r in rows) == 56 and sum(r["combined"] for r in rows) == 20
            and sum("window" in r for r in rows) == 38, "Changed earlier population")
    return dict(host="quantitative", inputs=[DOCUMENTS, REGISTER, RESULT, FILING], records=rows,
                timing_adjustments=0, outcomes_examined=False, **GUARDS)


def profile(rows):
    valid = [r for r in rows if "relative" in r]
    windows = [r["window"] for r in rows if "window" in r]
    return dict(events=len(rows), current=sum(r["current"] for r in rows), evidence=Counter(r["evidence"] for r in rows),
                kind=Counter(r["kind"] for r in rows), public_8k=Counter(r["public_8k"] for r in rows),
                public_session=Counter(r["public_session"] for r in rows), timed_current=len(valid),
                periodic=Counter(r["relative"] for r in valid), binding=Counter(r["bound_at_release"] for r in valid),
                by_public=sum(r["before_public_cut"] for r in valid), by_filing=sum(r["public_before_filing"] for r in valid),
                same_session=sum(r["same_session"] for r in valid), timed_8k=len(windows),
                latest=Counter(r["last"] for r in valid if "last" in r), h4=Counter(r["h4"] for r in rows if r["h4"]),
                shortest=min(windows) if windows else None, longest=max(windows) if windows else None)


def counts(doc):
    rows = doc["records"]
    groups = dict(all=rows, quarterly=[r for r in rows if r["quarterly"]], possible=[r for r in rows if r["possible"]],
                  both=[r for r in rows if r["both"]], combined=[r for r in rows if r["combined"]],
                  possible_both=[r for r in rows if r["joint"]],
                  possible_combined=[r for r in rows if r["joint"] and r["combined"]],
                  earlier=[r for r in rows if r["public_session"] == "earlier"],
                  accounting=[r for r in rows if r["h4"]])
    return {name: profile(group) for name, group in groups.items()}


def report(*, save=False):
    doc = inspect()
    require(pin(doc) == PROOF, "Different periodic and published minutes")
    if save:
        path = ROOT / "public-bounds" / (PROOF+".json")
        if not path.exists():
            write_json(path, doc)
        require(previous(path.parent, PROOF) == doc, "Changed public timing comparison")
    return dict(proof=PROOF, counts=counts(doc), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
