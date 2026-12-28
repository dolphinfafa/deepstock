"""Check every C1 halt clock against the archived calendar. Preserve conflicting raw readings."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import time
import json
from pathlib import Path

from scripts.report_cn_monthly_halt_register import PROOF as REGISTER, ROOT as BOOK
from scripts.report_cn_monthly_minute_boundaries import inside, received, ticks
from scripts.report_cn_monthly_minute_volume import (
    CONTROL_HASH, EVIDENCE, HALT_KEYS, OLD, TRANSFER, calendars, pinned, second,
)
from scripts.report_cn_monthly_multiple_halts import (
    ACTIVITY, BASE, OPEN, PROOF as TIMING, ROOT, SAFETY, WIDTHS, inspect as printed, keyed, load, persist, pin, require,
)
from scripts.report_cn_monthly_rule_boundaries import PROOF as EXACT, ROOT as BANDS
from scripts.report_cn_status_evidence import CALENDAR_HASH, calendar_page


PROOF = "56f594a2b76a0987310dd7c26e922ebf809a6d40ae5eed8f920aaaa6ca560023"
ISSUE = ("002703.SZ", "20121102")
REPORTS = ["https://q.stock.sohu.com/cn/002703/bw_1.shtml", "https://business.sohu.com/20121102/n356483388.shtml"]
REPORTED = [["09:30:04", "10:31"], ["10:31:50", "13:02"], ["13:13:42", "14:57"]]


def normalized(row):
    parsed = row["parsed"]
    if not parsed:
        return []
    return [[parsed["literal"][i][k] for k in ("start", "end")] for i in parsed["order"]]


def canonical(pairs):
    return [[second(start), second(end)] for start, end in pairs or ()]


def result(raw, other, covered, reason):
    if not covered:
        require(not other and not reason, "Undocumented calendar coverage")
        return "not_covered"
    if other is None:
        return "unresolved"
    if not other:
        require(reason in ("no_identity", "no_page", "no_date"), "Missing calendar provenance")
        return reason
    require(not reason, "Ambiguous missing calendar")
    if not raw:
        return "no_complete_input"
    return "match" if raw == other else "conflict"


def tradable_minutes(intervals):
    """Compare support on continuous-session minutes only, never sub-minute execution."""
    minutes = set()
    for a, b in intervals:
        require(0 <= a < b < 86400 and a % 60 == b % 60 == 0, "Expected minute resolution")
        for lo, hi in ((OPEN, 41400), (46800, 54000)):
            minutes.update(range(max(a, lo), min(b, hi), 60))
    return minutes


def discrepancy(key, raw, other):
    require(raw and other and raw != other, "Expected two different schedules")
    left, right = map(tradable_minutes, (raw, other))
    category = "different"
    if key[0].endswith(".SZ") and raw == [[OPEN, 46800]] and other == [[OPEN, 41400]]:
        category = "midday"
    if key == ("600732.SH", "20170606"):
        require(raw == [[OPEN, 53700]] and other == [[OPEN, 36000], [36000, 53700]], "Different separate notices")
        category = "separate"
    require((category != "different") == (left == right), "Unexpected difference in minute coverage")
    return dict(category=category, opening_agrees=(OPEN in left) == (OPEN in right),
                raw_extra=len(left - right), calendar_extra=len(right - left))


def correction(raw, alternate):
    precise = [[second(time.fromisoformat(v)) for v in pair] for pair in REPORTED]
    rounded = [[a-a % 60, b] for a, b in precise]
    require(alternate == rounded and raw == [*rounded[:2], [49320, 53820]] and
            precise[-1] == [47622, 53820], "Different dated three-halt discrepancy")
    return dict(references=REPORTS, reported=REPORTED, exact_starts=precise,
                end_precision="minute", minute_difference=(raw[-1][0]-rounded[-1][0])//60,
                last_difference_seconds=raw[-1][0]-precise[-1][0], raw_preserved=True, opening_released=False)


def agreements(r, earlier, clock, calendar):
    raw = normalized(r)
    k = (r["symbol"], r["day"])
    detail = None
    if clock:
        require(k == (clock["symbol"], clock["day"]) and clock["issue"] == r["kind"] and
                clock["recorded"] == [r["recorded"]], "Wrong suspension or rule")
        source = clock["times"]
        if source:
            rows = source["periods"]
            require(len(raw) == len(rows) and all(a == second(time.fromisoformat(v["reported"]))-v["seconds"]
                    and a == second(time.fromisoformat(v["rounded"].split("-")[0]))
                    and b == second(time.fromisoformat(v["rounded"].split("-")[1])) and
                    0 < v["seconds"] < 60 and v["at_open"] == (a == OPEN)
                    for (a, b), v in zip(raw, rows, strict=True)), "Wrong second-level opening evidence")
            detail = [v["reported"] for v in rows]
    if earlier:
        require(earlier["issuer"] == r["issuer"] and earlier["kind"] == r["kind"] and
                earlier["intervals"] == (calendar or []) and
                bool(clock) == (earlier["band"] and earlier["age"] == "mature") and
                (not earlier["band"] or bool(clock) or earlier["first_listing"]),
                "Different original interruption or intraday periods")
    return detail


def evidence(r, gap, minute, activity):
    require(all(r[k] == activity[k] for k in ("kind", "symbol", "day", "slot")), "Different prior activity")
    observation = activity["activity"]
    result = dict(five=observation["comparison"] if observation else None,
                  first_five=observation["first"] if observation else None)
    if not gap:
        return result
    grid = gap["grid"]
    require(r["group"] != "single" and minute["day"] == gap["day"] == r["day"], "Different minute day")
    labels = ticks(minute.get("positive", "0x0"))
    require(gap["first"] == (labels[0] if labels else None), "Different first positive minute")
    raw = [inside(a, b, labels) for a, b in normalized(r)]
    return dict(result, grid=grid, first=gap["first"], alternate=gap["second"], band=gap["band"],
                age=gap["age"], raw_inside=[v["both"] for v in raw], source=pin(minute))


def inspect(base, doc=None):
    doc = printed(base) if doc is None else doc
    require(pin(doc) == TIMING, "Different baseline timings")
    original = base / EVIDENCE.name
    gaps = pinned(original / "halt-untimed.json", HALT_KEYS)
    known = pinned(original / "halt-controls.json", CONTROL_HASH)
    controls = {(s, d): [[second(time.fromisoformat(t)) for t in pair] for pair in periods]
                for s, d, periods in known}
    a, b, info = calendars(original, gaps, controls)
    require(len(a) == 2112 and len(b) == 201 and len(controls) == 878 and not a.keys() & controls.keys() and
            b.keys() <= controls.keys() and a.keys() | controls.keys() == keyed(doc["records"]).keys(),
            "Incomplete original calendar controls")
    independent = a | b
    activity = keyed(load(base / ACTIVITY.name / "review", OLD)["records"])
    book = keyed(load(base / BOOK / "dates", REGISTER)["records"])
    clocks = keyed([r for r in load(base / BANDS / "boundaries", EXACT)["records"] if r["issue"]])
    observed = {(r["symbol"], m["day"]): m for r in received(base)["records"] for m in r["observations"]}
    require(len(book) == 307 and len(clocks) == 8 and len(observed) == 1852, "Unexpected archived clocks")
    missing, out = {}, []
    for r in doc["records"]:
        s, d = k = r["symbol"], r["day"]
        raw = normalized(r)
        require((k in controls) == (r["group"] == "single") and (k not in controls or controls[k] == raw),
                "Different single-period control")
        covered = k in independent
        other = canonical(independent[k]) if covered and independent[k] is not None else None
        reason = None
        if covered and other == []:
            if s not in missing:
                meta, identified, _ = calendar_page(original / "supplement", s)
                missing[s] = "no_date" if identified else "no_page" if meta["status"] == 404 else "no_identity"
            reason = missing[s]
        state = result(raw, other, covered, reason)
        late = r["slot"] in WIDTHS
        h = book.pop(k, None)
        c = clocks.pop(k, None)
        require(bool(h) == (late and k not in controls), "Mismatched monthly interruption")
        exact = agreements(r, h, c, other)
        special = correction(raw, other) if k == ISSUE else None
        movement = evidence(r, h, observed[k] if h else None, activity[k])
        out.append(dict(symbol=s, day=d, group=r["group"], slot=r["slot"], source=pin(r),
                        raw=raw, calendar=other, agreement=state, precise=exact, supplemental=special,
                        difference=discrepancy(k, raw, other) if state == "conflict" else None,
                        previous=[pin(v) for v in (h, c, activity[k]) if v], evidence=movement, released=False))
    require(not book and not clocks and sum(bool(v["supplemental"]) for v in out) == 1, "Missing retained record")
    return dict(host="server", inputs=[TIMING, REGISTER, CONTROL_HASH, HALT_KEYS, CALENDAR_HASH, OLD, TRANSFER, EXACT,
                pin(REPORTED), pin(REPORTS)], calendar=info, records=out, **SAFETY)


def profile(rows):
    return dict(dates=len(rows), calendar=Counter(v["agreement"] for v in rows),
                disputes=Counter(r["difference"]["category"] for r in rows if r["difference"]),
                five=Counter(v["evidence"]["five"] or "absent" for v in rows),
                grid=Counter(v["evidence"]["grid"] for v in rows if "grid" in v["evidence"]),
                raw_inner=sum(any(r["evidence"].get("raw_inside", [])) for r in rows),
                second_starts=sum(len(v["precise"] or []) for v in rows))


def counts(rows):
    return {(kind or "all")+scope: profile([r for r in rows if (not kind or r["group"] == kind) and
            (not scope or r["slot"] in WIDTHS)]) for kind in ("single", "multiple", "blank_pair", "blank_single",
            "open_end", "") for scope in ("", "_monthly")}


def report(base=BASE, *, save=False):
    data = load(base / ROOT / "intervals", TIMING)
    doc = inspect(base, data)
    require(pin(doc) == PROOF, "Different clock comparison")
    if save:
        persist(base / ROOT / "validation", doc)
    return dict(proof=PROOF, counts=counts(doc["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
