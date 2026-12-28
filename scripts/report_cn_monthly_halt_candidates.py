"""Build a retrospective C1 timing review from verified sources, never an executable opening."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.report_cn_halt_notices import HALTS, OBSERVATIONS
from scripts.report_cn_monthly_halt_corroboration import (
    BASE, ISSUE, PROOF as NOTICE_SET, ROOT, SAFETY, TIMING, VALIDATED, WIDTHS, keyed, load, persist, pin, require,
    rounded, selected,
)
from scripts.report_cn_monthly_halt_validation import ACTIVITY, BOOK, OLD, OPEN, REGISTER
from scripts.report_cn_monthly_minute_seconds import NOTICES, ONE, ROOT as ARCHIVE, SOURCE, earlier


PROOF = "5bd5a290bec02726b63c51b7f3b57f582c65837a77dfdcb96b7f397e1461e129"
FIRST = [[OPEN, 37800]]
DISAGREE = {ISSUE, ("600455.SH", "20120703")}
AMBIGUOUS = {("600860.SH", "20120711"), ("002619.SZ", "20120726")}


def periods(raw):
    require(raw and all(type(a) is type(b) is int and OPEN <= a < b <= 54000 and a % 60 == b % 60 == 0
                        for a, b in raw) and all(u[1] <= v[0] for u, v in zip(raw, raw[1:])),
            "Incomplete or overlapping printed interval set")
    return [[a, b] for a, b in raw]


def candidate(kind, raw, calendar, issuer, notice, signed, heading):
    """Keep literal and complete time evidence separate from a duration or heading."""
    require(kind in ("open_end", "multiple", "blank_single", "blank_pair"), "Unknown source class")
    if kind == "open_end":
        return "open_end", None
    if heading == "ambiguous":
        return "memo_conflict", None
    sources = []
    if raw:
        require(kind == "multiple", "Unexpected raw time on blank flags")
        sources.append(periods(raw))
    if calendar:
        sources.append(periods(calendar))
    if issuer:
        sources.append(FIRST)
    if notice:
        sources.append(periods(notice))
    if any(v != sources[0] for v in sources[1:]):
        return "period_conflict", None
    if kind == "multiple":
        require(raw and len(raw) > 1 and len(sources) >= 2, "No distinct corroboration for multiple intervals")
    if issuer:
        return "issuer_hour", FIRST
    if notice and signed:
        return "exchange_reproduction", notice
    if raw and calendar:
        return "daily_calendar", raw
    if raw and notice:
        return "unsigned_copy", raw
    if calendar:
        return "calendar_only", calendar
    if heading in ("opening_hour", "first_hour"):
        return "heading_only", None
    if heading in ("one_hour", "duration"):
        return "duration_only", None
    return "no_complete_time", None


def corroboration(key, further, stated):
    require(all((v["symbol"], v["day"]) == key for v in (further, stated) if v), "Different notice identity")
    if further and further["checked"]["periods"]:
        clocks = further["checked"]
        if stated:
            require(clocks["periods"] == stated["periods"] and clocks["signed"] == stated["signed"],
                    "Different precise reading")
    else:
        clocks = stated
    if not clocks or not clocks["periods"]:
        return [], False
    require(not clocks.get("conflict") and (not further or further["checked"]["status"] != "overlap"),
            "Overlapping notices need a separate review")
    values = clocks["periods"]
    require(all(t["start"] < t["end"] for t in values) and
            all(a["end"] <= b["start"] for a, b in zip(values, values[1:])), "Conflicting notice order")
    return values, clocks["signed"]


def combine(row, raw, evidence, original, direct, stated, registered):
    s, d = k = row["symbol"], row["day"]
    require(pin(raw) == row["source"] and (evidence["orig"], evidence["day"]) == k and
            raw["issuer"] == evidence["code"] and raw["opening_withheld"] and
            all(raw[k] == evidence[k] == original[k] for k in ("slot", "kind")) and
            original["calendar"] == evidence["calendar"] and original["previous"] == evidence["previous"] and
            original["new_memo"] == (evidence["memo"] or {}).get("label") and
            original["control"] == evidence["control"] and row["group"] == raw["group"] and
            (direct is not None) == selected(row) and (not direct or direct["input"] == pin(row)),
            "Different interruption sources")
    notice = evidence.get("notice") or {}
    issued = notice.get("dated_hour", False)
    require(issued == original["issuer_hour"] and (not issued or (notice["identity"] == "verified" and
            notice["tail"] and notice["wording"] in ("opening_duration", "both_times"))),
            "Insufficient issuer evidence")
    heading = original["previous"] or original["new_memo"]
    timed, signed = corroboration(k, direct, stated)
    interval = rounded(timed)
    state, possible = candidate(row["group"], row["raw"], row["calendar"], issued, interval, signed, heading)
    require((state == "period_conflict") == (k in DISAGREE) and (state == "memo_conflict") == (k in AMBIGUOUS),
            "Unreviewed timing disagreement")
    monthly = row["slot"] in WIDTHS
    require(bool(registered) == monthly and (not monthly or registered["issuer"] == raw["issuer"] and
            registered["grid"] == row["evidence"]["grid"] and registered["issuer_hour"] == issued),
            "Different monthly role or quantity check")
    original_fields = dict(raw=raw["recorded"], parsed=row["raw"], calendar=row["calendar"], notice=timed,
                           signed=signed, date_only=bool(stated and stated["date_only"]), issuer=notice.get("wording"),
                           issuer_hour=issued, heading=heading, direct=original["control"])
    proof = [pin(v) if v is not None else None for v in (row, evidence, original, direct, stated, registered)]
    return dict(symbol=s, issuer=raw["issuer"], day=d, kind=raw["kind"], form=row["group"], slot=row["slot"],
                evidence=original_fields, references=proof, category=state, candidate_seconds=possible,
                grid=registered["grid"] if monthly else None, age=registered["age"] if monthly else None,
                band=bool(original["band"]), first_minute=possible[0][0] == OPEN if possible else None,
                subsequent=direct["subsequent"] if direct else None, opening_withheld=True,
                historical_delivery_verified=False)


def inspect(base, extra=None):
    original = load(base / HALTS / "observation", OBSERVATIONS)["observations"]
    evidence = {(v["orig"], v["day"]): v for v in original}
    observed = keyed(load(base / ACTIVITY.name / "review", OLD)["records"])
    raw = keyed(load(base / ROOT / "intervals", TIMING)["records"])
    validations = load(base / ROOT / "validation", VALIDATED)["records"]
    verified = extra if extra is not None else load(base / ROOT / "corroboration", NOTICE_SET)
    require(pin(verified) == NOTICE_SET, "Wrong notice table")
    additional = keyed(verified["records"])
    dated = keyed(load(base / ARCHIVE.name / "checks", NOTICES)["records"]+[earlier(load(base / ONE.name /
                  "page", SOURCE))])
    registered = keyed(load(base / BOOK / "dates", REGISTER)["records"])
    require(len(evidence) == len(original) == 2112 and len(raw) == len(keyed(validations)) == 2990 and
            len(registered) == 307 and len(additional) == 121 and len(dated) == 24, "Different comparison panel")
    rows = []
    controls = []
    for r in validations:
        k = (r["symbol"], r["day"])
        if r["group"] == "single":
            require(raw[k]["kind"] == "delayed_open" and raw[k]["parsed"]["covers"] and
                    (not r["difference"] or r["difference"]["opening_agrees"] and
                     r["difference"]["category"] in ("midday", "separate")) and not r["released"] and
                    bool(additional.pop(k, None)) == selected(r), "Control no longer reproduces the delay")
            controls.append(pin(r))
            continue
        rows.append(combine(r, raw[k], evidence.pop(k), observed[k], additional.pop(k, None),
                            dated.pop(k, None), registered.pop(k, None)))
    require(not evidence and not additional and not registered and not dated and len(controls) == 878 and
            len(keyed(rows)) == 2112, "Omitted or repeated interruption")
    return dict(host="server", unit="seconds_since_midnight", candidate_precision="minute", inputs=[OBSERVATIONS, OLD, TIMING, VALIDATED, NOTICE_SET, NOTICES, SOURCE, REGISTER],
                scope="retrospective", controls=pin(controls), records=rows, **SAFETY)


def profile(rows):
    bounded = [r for r in rows if r["candidate_seconds"]]
    return dict(dates=len(rows), bounded=len(bounded), unresolved=len(rows)-len(bounded),
                category=Counter(r["category"] for r in rows), starts=sum(r["first_minute"] for r in bounded),
                calendar_only=sum(r["category"] == "calendar_only" for r in rows),
                withheld=sum(r["opening_withheld"] for r in rows),
                grid=Counter(r["grid"] for r in bounded if r["grid"]))


def counts(rows):
    monthly = [r for r in rows if r["slot"] in WIDTHS]
    result = dict(all=profile(rows), monthly=profile(monthly),
                  edges=profile([r for r in monthly if r["slot"] in WIDTHS[:2]]))
    for k in ("kind", "age", "slot", "form"):
        for v in sorted({r[k] for r in rows if r[k]}):
            result[v] = profile([r for r in rows if r[k] == v])
    return result


def lookup(doc, symbol, day):
    require(doc["scope"] == "retrospective" and pin(doc) == PROOF, "Unverified diagnostic table")
    rows = [r for r in doc["records"] if (r["symbol"], r["day"]) == (symbol, day)]
    require(len(rows) <= 1 and all(r["opening_withheld"] for r in rows), "Invalid observation")
    return dict(scope=doc["scope"], unit=doc["unit"], candidate_precision=doc["candidate_precision"],
                record=rows[0] if rows else None, **SAFETY)


def report(base=BASE, *, save=False, symbol=None, day=None):
    if symbol is not None or day is not None:
        require(symbol and day and not save, "Use a symbol and day without saving")
        return lookup(load(base / ROOT / "candidates", PROOF), symbol, day)
    doc = inspect(base)
    require(pin(doc) == PROOF, "Changed retrospective evidence")
    if save:
        persist(base / ROOT / "candidates", doc)
    return dict(proof=PROOF, counts=counts(doc["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--symbol")
    cli.add_argument("--day")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
