"""Compare original C1 announcement dates and suspension clocks. No change to a recorded opening."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, time
import json
from pathlib import Path
import re

from deepstock.research.portfolio.adapters.cn import _opening_issue
from scripts.report_cn_monthly_dated_flags import (
    BASE, BOOK, CUT, HALTS, NOTICES_SHA, PROOF as LATER, ROOT as DATES, SAFETY, indexed, load, persist, pin,
    require, reviewed_notices,
)
from scripts.report_cn_monthly_halt_register import DEFAULT, axis, pinned_sessions
from scripts.report_cn_monthly_resumption_rules import NOTICES, PROOF as TERMS, REQUESTS, ROOT


PROOF = "fcae606905e1842d872013e6c05b80c3c7e7d0306562444ff2542e190f9864b2"
PRINTED = {
    "000672.SZ": ("https://www.cs.com.cn/ssgs/gsxw/201304/t20130426_3964863.html", ["09:33:23"]),
    "000688.SZ": ("https://q.stock.sohu.com/cn/000688/bw_16.shtml", ["09:30:02"]),
    "000820.SZ": ("https://q.stock.sohu.com/cn/000820/bw_17.shtml", ["09:30:03", "11:18:10"]),
}


def relation(stamp, day):
    published, boundary = map(date.fromisoformat, (stamp, day))
    return "earlier" if published < boundary else "same" if published == boundary else "later"


def clocks(s, recorded):
    if s not in PRINTED:
        return None
    url, starts = PRINTED[s]
    require(len(recorded) == 1 and recorded[0] and len(recorded[0].split(",")) == len(starts),
            "Unverified interruption count")
    result = []
    for interval, precise in zip(recorded[0].split(","), starts, strict=True):
        require(re.fullmatch(r"[0-9]{2}:[0-9]{2}-[0-9]{2}:[0-9]{2}", interval), "Changed reported precision")
        a, b = map(time.fromisoformat, interval.split("-"))
        exact = time.fromisoformat(precise)
        require(a < exact < b and a == exact.replace(second=0), "Different first affected minute")
        result.append(dict(rounded=interval, reported=precise, seconds=exact.second, at_open=a == time(9, 30)))
    return dict(source=url, periods=result, archived_tick_verified=False)


def interpret(r, calendar, gap, notices):
    s, d, cut = r["symbol"], r["day"], r["cutoff"]
    require(all(r[k] == calendar[k] for k in ("symbol", "day", "cutoff", "offset")) and
            "band" in calendar["flags"] and r["before_cut"] == (r["publication"] < cut) and
            r["on_cut"] == (r["publication"] == cut) and r["publication"] < d,
            "Changed publication or session identity")
    require(notices and all(n["ts_code"] == s and n["trade_date"] == d and
                            n["suspend_type"] in ("S", "R") for n in notices), "Different reported suspension")
    suspensions = [n["suspend_timing"] for n in notices if n["suspend_type"] == "S"]
    resumed = any(n["suspend_type"] == "R" for n in notices)
    require(len(suspensions) == 1 and (not resumed or s == "600751.SH"), "Unexpected suspension mix")
    state = _opening_issue(notices, not all(suspensions), resumed)
    held = "delay" if state == "delayed_open" else "dispute" if state else None
    require((held == "delay") == ("delay" in calendar["flags"]) and
            (held == "dispute") == ("dispute" in calendar["flags"]) == bool(gap), "Different previous flags")
    if gap:
        require(gap["band"] and all(gap[k] == calendar[k] for k in ("symbol", "day", "cutoff", "offset")),
                "Different earlier interruption")
    published = r["publication"]
    later = r["later"]
    revision = None
    if later:
        require(published < later["publication"] <= d, "Unverified amendment order")
        revision = dict(cutoff=relation(later["publication"], cut), day=relation(later["publication"], d),
                        terms=later["terms"], subsequent_change=bool(later["next_percent"] and
                        later["next_percent"] != r["primary"]["next_percent"]))
    quantity = gap["grid"] if gap else None
    return dict(symbol=s, day=d, cutoff=cut, offset=r["offset"], sources=[pin(v) for v in (r, calendar, gap, notices)],
                at_cut=relation(published, cut), at_day=relation(published, d), revision=revision,
                ordinary=calendar["ordinary_at_cut"], issue=state, recorded=suspensions, resumption_marker=resumed,
                times=clocks(s, suspensions), quantity=quantity, executable_change=False)


def inspect(base):
    now = load(base / DATES / "cutoff", CUT)
    retro = load(base / DATES / "later", LATER)
    require(retro["cutoff"] == pin(now) and now["scope"] == "cutoff" and retro["scope"] == "retrospective",
            "Different calendar phases")
    selected = indexed([r for r in now["records"]+retro["records"] if "band" in r["flags"]], ("symbol", "day"))
    episodes = indexed(load(base / BOOK / "dates", HALTS)["records"], ("symbol", "day"))
    evidence = load(base / ROOT / "clauses", TERMS)
    require(evidence["host"] == "quantitative" and evidence["inputs"][0] == NOTICES_SHA and
            len(selected) == len(evidence["records"]) == 9, "Different issuer evidence or calendar")
    publications = reviewed_notices()
    with NOTICES.open(encoding="ascii", newline="") as stream:
        notices = indexed(list(csv.DictReader(stream)), ("symbol", "session"))
    _, days, _, read = pinned_sessions(base / DEFAULT.name)
    positions = axis(days)
    results = []
    for r in evidence["records"]:
        s, d = key = r["symbol"], r["day"]
        require(r["notice"] == pin(notices[key]) and r["publication"] == publications[key] and
                (d, r["cutoff"], r["offset"]) == REQUESTS[s][:3] and positions[d][:2] == (r["cutoff"], r["offset"]),
                "Changed physical notice or relative day")
        records = [row for row in read(d, "suspend_d") if row["ts_code"] == s]
        results.append(interpret(r, selected.pop(key), episodes.get(key), records))
    require(not selected, "Omitted price-band issue")
    return dict(host="server", inputs=[TERMS, CUT, LATER, HALTS, pin(PRINTED)], records=results, **SAFETY)


def counts(rows):
    return dict(total=len(rows), published=Counter(r["at_cut"] for r in rows),
                prior_session=sum(r["at_day"] == "earlier" for r in rows),
                issue=Counter(r["issue"] or "none" for r in rows),
                extra=Counter(r["revision"]["day"] for r in rows if r["revision"]),
                quantity=Counter(r["quantity"] for r in rows if r["quantity"]),
                first=Counter("outside" if not t["at_open"] else "opening_minute"
                              for r in rows if r["times"] for t in r["times"]["periods"]),
                missing=sum(not r["recorded"][0] for r in rows),
                multiple=sum("," in (r["recorded"][0] or "") for r in rows))


def report(base=BASE, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Different halt or later amendment")
    if save:
        persist(base / ROOT / "boundaries", doc)
    return dict(proof=PROOF, counts=counts(doc["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
