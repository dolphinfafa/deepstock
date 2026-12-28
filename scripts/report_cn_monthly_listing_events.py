"""Verify strictly dated listing-event views on the full C1 development calendar."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path

import numpy as np

from deepstock.research.portfolio.adapters.cn_listing_events import (
    ListingEvent, missing_states, suspended_listings,
)
from scripts.report_cn_activity_masks import masks
from scripts.report_cn_listing_dates import CHECKS, FOLDER, TABLE_SHA, choices, clocks, intervals, open_register, related
from scripts.report_cn_monthly_indicator_development import (
    DEFAULT, GUARDS, PROOF as WIDE, ROOT, calendar_slots, load, persist, pin, require, summary,
)
from scripts.report_cn_monthly_warmup_issuers import (
    CALENDAR, PROOF as WARMUP, PUBLIC, ROOT as NOTES, SCHEDULE, verify_plan,
)
from scripts.report_cn_turnover_suspensions import intervals as verified_absences
from scripts.report_cn_turnover_windows import ABSENT, BASIC, DAILY_PIN, HALT, HALT_CONFLICT, POSITIVE, QUOTE_CONFLICT, ZERO


PROOF = "15680bb6b1a5551f808797b0aaab17e4c00e7bb2117874162d3d2e31466acb09"
SOURCES = [DAILY_PIN, WIDE, CALENDAR, PUBLIC, WARMUP, CHECKS, TABLE_SHA]


def supplement(records):
    verify_plan()
    require(len(records) == 4, "Missing corroboration")
    output = []
    for row, definition in zip(records, SCHEDULE, strict=True):
        symbol, start, dated, pages, url = definition
        require((row["code"], row["effective"], row["published"], row["link"], row["location"]) ==
                (symbol, start, dated, url, pages) and start < dated < "20100101", "Changed supporting statement")
        output.append(ListingEvent(symbol, start, dated, "start", row["original"]))
    return output


def notices(base, calendar):
    reviewed = open_register(base / FOLDER / "clauses", CHECKS)
    starting, fixed = intervals(), choices()
    extra = related(starting)
    dates = clocks(starting, fixed, extra)
    require(len(starting) == 74 and calendar["dates"] == [dates[i] for i in range(len(dates))]
            and calendar["receipts"] == CHECKS and calendar["table"] == TABLE_SHA, "Different listing clocks")
    output = []
    for name, row in sorted(fixed.items()):
        i, kind = row["index"], row["event"]
        sym, since, end, actual = starting[i]
        opening = kind == "start"
        stamp = dates[i]["strict" if opening else "stop"]
        proof = reviewed["records"][name]
        if stamp != row["publication"]:
            require(sym == "000732.SZ" and opening and row["publication"] < stamp == "20100105",
                    "Unknown date conflict")
            matches = [(key, r) for key, r in extra.items() if r["index"] == i and r["event"] == kind
                       and r["publication"] == stamp]
            require(len(matches) == 1, "Missing subsequent confirmation")
            key, row = matches[0]
            proof = reviewed["controls"][key]
        require(row["symbol"] == sym and (opening or kind == actual) and
                row["effective"] == (since if opening else end) and proof["page"] == int(row["page"])
                and proof["code"] and proof["wording"], "Unknown listing evidence")
        output.append(ListingEvent(sym, row["effective"], stamp, kind, proof["digest"]))
    require(len(output) == 139 and sum(r.kind == "start" for r in output) == 74, "Different issuer events")
    return output


def active(events, day):
    current = suspended_listings(events, day, as_of=day)
    prefix = [r for r in reversed(events) if r.published < day]
    require(current == suspended_listings(prefix, day, as_of=day)
            and all(e.published < day and e.effective <= day for e in current.values()),
            "Dependence on ordering or unpublished event")
    return current


def session(day, symbols, status, original, newer, checks, total):
    def group(types):
        return {symbols[j] for j in np.flatnonzero(np.isin(status, types))}
    absence = group([ABSENT])
    quotes = group([POSITIVE, ZERO, BASIC, QUOTE_CONFLICT])
    halted = group([HALT, HALT_CONFLICT])
    earlier = missing_states(original, absence, quotes, halted)
    updated = missing_states(newer, absence, quotes, halted)
    require(earlier.keys() == updated.keys() == checks.keys() and original.keys() <= newer.keys(),
            "Unknown or lost gap evidence")
    for name in absence:
        _, pub, note, _ = checks[name]
        require((name in original) == (pub < day) and (name in newer) == (pub < day or note is not None),
                "Changed disclosure clock")
    old, new = total["old"], total["new"]
    require(total["day"] == day and old["quoted"] == new["quoted"] == len(quotes)
            and old.get("confirmed_halt", 0) == new.get("confirmed_halt", 0) == len(halted)
            and old.get("unexplained_absence", 0) == new.get("unexplained_absence", 0) == len(absence)
            and old["expected"] == new["expected"] == len(absence)+len(quotes)+len(halted)
            and old.get("withheld_opens", 0) == new.get("withheld_opens", 0), "Different original security grid")
    return dict(day=day, slot=total["slot"], strict=len(original), supplemented=len(newer), gaps=len(absence),
                prior=pin({s: asdict(r) for s, r in sorted(original.items())}),
                dated={s: asdict(r) if r else None for s, r in updated.items()}, coverage=pin(total))


def coverage(base, packet, extra, *, progress=False):
    days, axis, states, _, _ = masks(base)
    cited = open_register(base / FOLDER / "review", CALENDAR)
    press = open_register(base / FOLDER / "review", PUBLIC)
    checks = verified_absences(days, axis, states, cited, press)
    require(pin(packet) == WIDE and pin(extra) == WARMUP and not extra["historical_delivery_verified"],
            "Changed indicator or earlier evidence")
    summary(packet["records"])
    initial = notices(base, cited)
    complete = initial + supplement(extra["records"])
    expected = [{} for _ in days]
    symbols = [r[0] for r in axis]
    for (i, j), case in checks.items():
        expected[i][symbols[j]] = case
    slots = calendar_slots(days)
    records = []
    for i, (day, total) in enumerate(zip(days, packet["records"], strict=True)):
        primary, extended = active(initial, day), active(complete, day)
        require(total["slot"] == slots.get(i), "Changed monthly session")
        records.append(session(day, symbols, states[i], primary, extended, expected[i], total))
        if progress and (i < 2 or (i+1) % 750 == 0):
            print("Listing dates", i+1, flush=True)
    unknown = sorted([r["day"], sym] for r in records for sym, v in r["dated"].items() if v is None)
    require(unknown == sorted([r["day"], r["symbol"]] for r in press["exceptions"] if not r["issuer_note"])
            and len(unknown) == 5 and len(extended) == 9, "Unexpected same-day gap or open interval")
    return dict(host="server", inputs=SOURCES, events=[asdict(x) for x in complete],
                records=records, unresolved=unknown, prices_inserted=0, turnover_inserted=0, **GUARDS)


def counts(data):
    result = {}
    for role in ("month_end", "first_session", "sessions_2_to_5", "other"):
        cluster = [r for r in data["records"] if (r["slot"] or "other") == role]
        result[role] = {key: sum(r[key] for r in cluster) for key in ("strict", "supplemented", "gaps")}
    return result


def report(base=DEFAULT.parent, *, save=False):
    data = coverage(base, load(base / ROOT / "indicator-all", WIDE), load(base / NOTES / "review", WARMUP))
    require(pin(data) == PROOF, "Listing-event replay changed")
    if save:
        require(persist(base / ROOT / "listing-events", data) == PROOF, "Unverified saved events")
    return dict(proof=PROOF, counts=counts(data), unresolved=data["unresolved"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
