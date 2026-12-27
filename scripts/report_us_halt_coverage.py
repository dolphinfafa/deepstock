"""Compare the fixed public NYSE history with read-only Nasdaq pilot receipts. No trading data joins."""
from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import csv
from datetime import datetime, time, timedelta
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import zlib

from deepstock.data.nasdaq_halts import COVERAGE_WINDOW, NEW_YORK, VERIFIED_RADIUS
from deepstock.strategies.us.sec_events.sessions import session_close
from scripts.report_sec_pilot_delivery import PILOT, describe, pin, require
from scripts.report_sec_primary_windows import locked
from scripts.report_us_halt_replay import GUARDS, HOME, preserve

REPLAY = "a77550b51fe457a5fea5e096a5c5e9318899248057ca9e78ea3e7ef35ccef588"
DEFAULT = Path("artifacts/takeover-20261224/venue-halts50")
HEADER = ["Halt Date", "Halt Time", "Symbol", "Name", "Exchange", "Reason", "Resume Date", "NYSE Resume Time"]
SOURCES = {
    "NYSE": ("NYSE", "1.csv", "2026-12-27T13:57:10.915265+00:00", 77, 4747, 187433541,
                  "92fccc7b5a80ef4e087ec0cc69acb45cb74b10b0fe9fdf82819dc3e34e65ac09"),
    "NYSE American": ("AMEX", "2.csv", "2026-12-27T13:56:59.844653+00:00", 33, 2365, 155295177,
                  "b8e2c9cc135aaea19a6a40fbd0abc5124dea6be692a0f530e8c1a9c7e91e3cad"),
    "NYSE Arca": ("NYSE Arca", "3.csv", "2026-12-27T13:55:35.543061+00:00", 30, 1976, 922815234,
                  "dc30ec978504ffce7f98b6681c352ba9e6f900e4f8f97a0bef856e81642a24fc"),
}
ENDPOINT = "https://www.nyse.com/api/trade-halts/historical/download?symbol=&reason=&sourceExchange="
MATCH = {"LULD Pause": "M", "News Pending": "T1", "News Dissemination": "T2", "Regulatory Concern": "H11"}
FOLLOW = "See Subsequent Halt"
SECOND = timedelta(seconds=1)
DT = datetime.fromisoformat


def micros(delta):
    return delta // timedelta(microseconds=1)


def window(stamp):
    local = stamp.astimezone(NEW_YORK)
    if not COVERAGE_WINDOW[0] <= local.time() < COVERAGE_WINDOW[1]:
        return "outside"
    if local.time() < time(9, 30):
        return "pre"
    return "regular" if local < session_close(local.date()) else "post"


def read_row(row, market, dates):
    d, clock, symbol, _, venue, reason, res_day, res_clock = row
    require(venue == market and symbol == symbol.strip() and symbol and reason and d in dates,
            "Wrong source market, symbol, reason or session")
    stamp = DT(d + "T" + clock).replace(tzinfo=NEW_YORK)
    require(stamp.strftime("%Y-%m-%d %H:%M:%S") == d + " " + clock, "Wrong NYSE timestamp precision")
    kind, end = "given", None
    if res_day == res_clock and res_clock in {"", FOLLOW}:
        kind = "empty" if not res_clock else "subsequent"
    else:
        require(res_day and res_clock and FOLLOW not in (res_day, res_clock), "Partial NYSE schedule")
        later = DT(res_day + "T" + res_clock).replace(tzinfo=NEW_YORK)
        require(later.strftime("%Y-%m-%d %H:%M:%S") == res_day + " " + res_clock, "Wrong resumption precision")
        end = later.isoformat()
    return dict(symbol=symbol, stamp=stamp.isoformat(), reason=reason, kind=kind, end=end)


def read_history(root, market, dates):
    venue, filename, observed, n, size, control, digest = SOURCES[market]
    raw = (root / filename).read_bytes()
    require(sha256(raw).hexdigest() == digest, "Public halt history changed")
    header, *rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True))
    require(header == HEADER and len(rows) == n and all(len(r) == 8 for r in rows), "Unexpected NYSE export")
    check = "\n".join(sorted("|".join(r[:3] + r[4:]) for r in rows)).encode("ascii")
    require((len(check), zlib.adler32(check)) == (size, control), "Different public table control")
    source = ENDPOINT + market.replace(" ", "%20") + "&haltDateFrom=2026-12-07&haltDateTo=2026-12-24"
    info = dict(exchange=market, label=venue, file=filename, sha256=digest, saved_at_utc=observed,
                table_bytes=size, table_checksum=control, url=source, rows=len(rows))
    return info, [read_row(r, market, dates) for r in rows]


def coverage(stamp, polls):
    require(stamp.tzinfo is not None and polls, "Missing poll receipts")
    lo, hi = bisect_left(polls, stamp - VERIFIED_RADIUS), bisect_right(polls, stamp + VERIFIED_RADIUS)
    before = bisect_right(polls, stamp) - lo
    after = hi - bisect_left(polls, stamp)
    return dict(before=before, after=after, nearby=hi - lo, hours=window(stamp))


def spellings(symbol):
    """Independent suffix comparisons only. Never used for a strict match."""
    result = {}
    match = re.fullmatch(r"([A-Z]+) (U|PR[A-Z]|WS)", symbol)
    if match:
        root, suffix = match.groups()
        aliases = {"U": [".U", "=", ".U"], "WS": [".WS", "+", ".W"]}
        values = aliases.get(suffix, ["p" + suffix[-1], "-" + suffix[-1], "$" + suffix[-1]])
        result = {k: root + v for k, v in zip(("cqs", "integrated", "act"), values, strict=True)}
    return result


def feed_rows(packet, market):
    out = {}
    for key, (symbol, venue, day, clock, iso, latest, last_id) in packet["states"].items():
        if venue != market:
            continue
        stamp = DT(iso)
        require(stamp.strftime("%m/%d/%Y") == day and stamp.strftime("%H:%M:%S.%f")[:12] == clock
                and stamp.astimezone(NEW_YORK).isoformat() == iso and key == "|".join((symbol, day, clock, venue)),
                "Unexpected exchange, key or clock resolution")
        versions = packet["changes"][key]
        out[key] = dict(symbol=symbol, stamp=iso, versions=versions, first=versions[0][1],
                        last=latest, last_id=last_id)
    return out


def associate(rows, feeds):
    """Return strict keys and a separate one-to-one suffix diagnostic, retaining every print."""
    by_key, candidates, incoming = defaultdict(list), {}, defaultdict(set)
    for n, r in enumerate(rows):
        by_key[r["symbol"], r["stamp"]].append(n)
    for key in by_key:
        sym, stamp = key
        names = spellings(sym)
        group = dict(strict=[], same=[], alternatives={})
        for k, r in feeds.items():
            if not timedelta(0) <= DT(r["stamp"]) - DT(stamp) < SECOND:
                continue
            if r["symbol"] == sym:
                group["strict"].append(k)
                incoming[k].add(key)
            else:
                group["same"].append(k)
                choices = [scheme for scheme, candidate in names.items() if candidate == r["symbol"]]
                if choices:
                    group["alternatives"][k] = choices
                    incoming[k].add(key)
        candidates[key] = group
    assigned, result = set(), []
    for key, positions in by_key.items():
        group = candidates[key]
        exact, variants = group["strict"], group["alternatives"]
        require(len(exact) <= 1, "Multiple strict feed keys in the same displayed second")
        choice, kind = None, "unpaired"
        if exact:
            choice, kind = exact[0], "strict"
        elif len(variants) == 1 and len(incoming[next(iter(variants))]) == 1:
            choice, kind = next(iter(variants)), "diagnostic"
        if choice is not None:
            require(choice not in assigned, "Reused halt key")
            assigned.add(choice)
        result.append(dict(symbol=key[0], stamp=key[1], rows=positions, candidate=choice, kind=kind,
                           **group))
    return result, sorted(set(feeds) - assigned)


def schedule(r, versions):
    """Check all versions. No use of a scheduled time as an observation."""
    comparisons = []
    for poll, seen, reason, _, _, _, _, trade, _ in versions:
        value = DT(trade) if trade else None
        end = DT(r["end"]) if r["end"] else None
        delta = value - end if value and end else None
        comparisons.append(dict(poll=poll, code=reason, reason_same=r["reason"] in MATCH and MATCH[r["reason"]] == reason,
                                populated=value is not None, exact=delta == timedelta(0),
                                same_second=delta is not None and timedelta(0) <= delta < SECOND,
                                lead_us=micros(value - DT(seen)) if value else None))
    return dict(kind=r["kind"], reason=r["reason"], versions=comparisons)


def compare_earlier(printed, feeds):
    """Keep different dates separate. Evaluate earlier alerts from received versions only."""
    now = DT(printed["stamp"])
    results = []
    for key, item in feeds.items():
        if item["symbol"] != printed["symbol"]:
            continue
        stamp = DT(item["stamp"])
        seen = [v for v in item["versions"] if DT(v[1]) < now]
        within_day = stamp.date() == now.date()
        prior = stamp < now and bool(seen)
        end = seen[-1][7] if prior else None
        status = ("no_schedule" if not end else "future_schedule" if DT(end) > now else "elapsed") if prior else None
        results.append(dict(key=key, same_day=within_day, prior=prior, status=status,
                            interval_us=micros(now - stamp)))
    return results


def delay(values):
    scaled = [x / 1000000 for x in values]
    data = describe(scaled)
    return dict(data, minimum=min(scaled, default=None), negative=sum(d < 0 for d in values),
                over_120=sum(d > 120000000 for d in values))


def arrival(feeds, published):
    event, publication, schedule_first, schedule_last, dates = [], [], [], [], Counter()
    for item in feeds.values():
        seen, source = DT(item["first"]), DT(item["stamp"])
        versions = item["versions"]
        event.append(micros(seen - source))
        publication.append(micros(published[versions[0][0]] - source))
        dates[window(source)] += 1
        schedules = [(DT(v[7]), DT(v[1])) for v in versions if v[7]]
        if schedules:
            schedule_first.append(micros(schedules[0][0] - schedules[0][1]))
            schedule_last.append(micros(schedules[-1][0] - schedules[-1][1]))
    return dict(observed_delay=delay(event), publication_delay=delay(publication), hours=dates,
                first_schedule_lead=delay(schedule_first), last_schedule_lead=delay(schedule_last))


def checked_schedules(rows):
    given = [r["versions"] for r in rows if r["kind"] == "given"]
    return dict(rows=len(rows), kind=Counter(r["kind"] for r in rows), given=len(given),
                initial_reason=sum(r["versions"][0]["reason_same"] for r in rows),
                any_reason=sum(any(v["reason_same"] for v in r["versions"]) for r in rows),
                final_reason=sum(r["versions"][-1]["reason_same"] for r in rows),
                initial=sum(v[0]["same_second"] for v in given),
                any_exact=sum(any(t["exact"] for t in v) for v in given),
                any_second=sum(any(t["same_second"] for t in v) for v in given),
                final_exact=sum(v[-1]["exact"] for v in given), final_second=sum(v[-1]["same_second"] for v in given),
                final_missing=sum(not v[-1]["populated"] for v in given),
                forecast_first=sum(next((t["lead_us"] > 0 for t in v if t["same_second"]), False) for v in given),
                other_with_time=sum(r["kind"] != "given" and r["versions"][-1]["populated"] for r in rows))


def study(rows, feeds, polls):
    joined, unused = associate(rows, feeds)
    for group in joined:
        group["coverage"] = coverage(DT(group["stamp"]), polls)
        group["reasons"] = [rows[i]["reason"] for i in group["rows"]]
        group["schedules"] = []
        if group["candidate"]:
            entry = feeds[group["candidate"]]
            group["same_instant"] = DT(group["stamp"]) == DT(entry["stamp"])
            group["schedules"] = [schedule(rows[i], entry["versions"]) for i in group["rows"]]
        else:
            group["other_alerts"] = compare_earlier(group, feeds)
    return joined, unused


def subset(items, kind, feeds):
    chosen = [r for r in items if r["kind"] == kind]
    reasons = []
    for r in chosen:
        require(len(set(r["reasons"])) == 1, "Duplicate key with conflicting reasons")
        reasons.append(r["reasons"][0])
    label = Counter(reason for reason in reasons)
    data = dict(keys=len(chosen), rows=sum(len(r["rows"]) for r in chosen), reasons=label,
                same_other=sum(bool(r["same"]) for r in chosen), several=sum(len(r["same"]) > 1 for r in chosen),
                hours=Counter(r["coverage"]["hours"] for r in chosen),
                before=sum(r["coverage"]["before"] > 0 for r in chosen),
                after=sum(r["coverage"]["after"] > 0 for r in chosen),
                bracketed=sum(min(r["coverage"]["before"], r["coverage"]["after"]) > 0 for r in chosen))
    if kind == "unpaired":
        same = [r["other_alerts"] for r in chosen]
        data.update(other_dates=sum(any(not t["same_day"] for t in v) for v in same),
                    same_day=sum(any(t["same_day"] for t in v) for v in same),
                    earlier_pending=sum(any(t["prior"] and t["status"] != "elapsed" for t in v) for v in same))
    else:
        schedules = [s for r in chosen for s in r["schedules"]]
        data.update(schedules=checked_schedules(schedules), same_instant=sum(r["same_instant"] for r in chosen),
                    first=Counter(str(feeds[r["candidate"]]["versions"][0][2]) for r in chosen),
                    schemes=Counter("+".join(r["alternatives"].get(r["candidate"], [])) for r in chosen)
                    if kind == "diagnostic" else {})
    return data


def compare_market(rows, feeds, polls):
    joined, unused = study(rows, feeds, polls)
    counts = {k: subset(joined, k, feeds) for k in ("strict", "diagnostic", "unpaired")}
    raw = {r["candidate"] for r in joined if r["kind"] == "strict"}
    require(len(rows) == sum(v["rows"] for v in counts.values()) and len(feeds) ==
            len(raw) + len(unused) + counts["diagnostic"]["keys"], "Unreconciled source groups")
    summary = dict(public=len(joined), feed=len(feeds), unmatched_feed=len(feeds) - len(raw), remaining=len(unused),
                   raw_unmatched_reasons=Counter(str(v["versions"][0][2]) for k, v in feeds.items() if k not in raw),
                   other_feed_reasons=Counter(str(feeds[k]["versions"][0][2]) for k in unused), **counts)
    return dict(originals=rows, groups=joined, unused=unused), summary


def inspect(root):
    payload = locked(HOME / "replay", REPLAY)
    require(payload["pilot"] == PILOT and all(payload[k] == v for k, v in GUARDS.items()), "Different operational pilot")
    dates = {datetime.strptime(v, "%m/%d/%Y").date().isoformat() for v in payload["dates"]}
    success = [r for r in payload["attempts"] if r[3] == "ok"]
    polls = sorted(DT(r[2]) for r in success)
    publications = {r[0]: DT(r[4]) for r in success}
    require(len(dates) == 14 and len(publications) == len(polls) == 13146, "Incomplete operational sample")
    raw, reports, receipts, delays = {}, {}, {}, {}
    for market in SOURCES:
        meta, records = read_history(root, market, dates)
        feeds = feed_rows(payload, meta["label"])
        raw[market], reports[market] = compare_market(records, feeds, polls)
        receipts[market] = meta
        delays[market] = arrival(feeds, publications)
    for other in ("NASDAQ", "Non NASDAQ"):
        delays[other] = arrival(feed_rows(payload, other), publications)
    require(sum(v["observed_delay"]["n"] for v in delays.values()) == len(payload["states"]),
            "Unclassified exchange")
    observations = [micros(DT(r[2]) - DT(r[4])) for r in success]
    numbers = dict(venues=reports, delay=delays, receipt_after_publication=delay(observations))
    return dict(replay=REPLAY, control=PILOT, files=receipts, data=raw, checks=pin(numbers), summary=numbers, **GUARDS)


def report(root, *, save=False):
    packet = inspect(root)
    proof = preserve(HOME, "crosscheck", packet, save=save)
    return dict(proof=proof, summaries=packet["checks"], venues=packet["summary"]["venues"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
