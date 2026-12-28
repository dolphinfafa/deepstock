"""Classify historical C1 opening exceptions independently of the original normalization."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.report_cn_first_listings import (
    EXCEPTIONS, ISSUES, SESSION_SHA, SOURCE, cents, comparison, issues, labels, residual,
)
from scripts.report_cn_monthly_listing_edges import (
    ACTIVITY, CONTROL, DEFAULT, GUARDS, PROOF as EDGES, ROOT, calendar_slots, exchange_symbol,
    load, persist, pin, pinned_sessions, read_plan, require,
)
from scripts.report_cn_issue_tranches import INITIAL, LITERAL, classify, unmatched
from scripts.report_cn_opening_checks import NOTICES_SHA, reviewed_notices


FIRST = "2b146c94fe0df2ac719f20f54b0834abcea7876d5756e7edf1462eaff95beea1"
TRANCHES = "b387998060fb994f58fba9014635f3c265ee30fc48eda63bdeee855c909f20ce"
PROOF = "087c695c995b1e878d8120882fa40889a63d7aa022988918ac42d46544d03964"
SOURCES = [FIRST, SESSION_SHA, EXCEPTIONS, SOURCE, CONTROL, NOTICES_SHA, EDGES, LITERAL, TRANCHES]


def auction_range(day, exchange, value):
    """Historical reference only. Never use a full-session range as the opening auction."""
    require(exchange in ("SZ", "SH") and type(value) is int and value > 0, "Unknown issue basis")
    if "20100104" <= day <= "20121231":
        return "early_"+exchange, (value+1)//2 if exchange == "SH" else None, 9*value
    if "20140117" <= day <= "20140219":
        return "jan_feb_2014_"+exchange, (4*value+2)//5, (6*value+2)//5
    require(False, "Unreviewed rule date")


def diagnose(row, first, upper, lower):
    require(first > 0 and upper > lower > 0 and (first > upper or first < lower)
            and row["direction"] == ("above" if first > upper else "below"), "Not a registered band exception")
    if row["state"] == "missing":
        require(row["issue_fen"] is None and row["reference"] == "unknown", "Unexpected guessed issue price")
        return dict(group="missing_issue", relation=None, endpoints=None, limit=None)
    value = row["issue_fen"]
    require(row["state"] == "exact" and row["reference"] == "same" and row["subscription"] < row["day"]
            and labels(upper, lower, value) == row["from_issue"], "Different issued reference")
    group, bottom, top = auction_range(row["day"], row["symbol"][-2:], value)
    position = ("above" if first > top else "below" if bottom and first < bottom else
                "upper" if first == top else "lower" if first == bottom else "inside")
    cause = row["from_issue"] if row["from_issue"] != "different" else residual(upper, lower, value)
    return dict(group=group, relation=position, endpoints=cause, limit=[bottom, top])


def issuer_links(base, first):
    source = load(base / ISSUES / "review", LITERAL)
    later = load(base / ISSUES / "tranches", TRANCHES)
    indexed = {(k[0][:6], k[1]): v for k, v in first.items()}
    require(later["listings"] == LITERAL and later["unmatched"] == INITIAL
            and later["sessions"] == SESSION_SHA and len(indexed) == len(first), "Different issuer evidence")
    matched = {(c, d): v for c, d, v in unmatched(source)}
    results = []
    by_issue = {}
    for row in source["rows"]:
        key = row["code"], row["day"]
        item = indexed[key]
        papers = [source["files"][p] for p in row["versions"]]
        views = [v for p in papers for v in p.get("raster", p["native"])]
        evidence = classify(row["kind"], views, item)
        dates = [r["publication"] for r in papers]
        require(len(views) == 2*len(papers) and max(dates) <= item["day"] and row["earlier"] == (min(dates) < key[1])
                and row["same_day"] == (key[1] in dates) and row["supplied"] == item["state"]
                and row["outside"] == (item["direction"] != "inside") and key not in by_issue
                and all(row[k] == v for k, v in evidence.items()), "Different issuer interpretation")
        by_issue[key] = row
    for key in matched:
        row = by_issue[key]
        results.append(dict(symbol=indexed[key]["symbol"], day=key[1], outside=row["outside"], state="equal"))
    require(len(by_issue) == 362 and results == later["checks"] and len(results) == 20,
            "Replaced or missing issuer-only checks")
    return by_issue, matched


def issuer_status(record, printed, value):
    if record["kind"] in ("merger", "separation"):
        require(record["full"] and record["earlier"] and printed is None and value is None
                and record["amount"] == "special", "Inappropriate offering")
        return record["kind"]
    require(record["kind"] in ("ipo", "cancelled") and
            ((printed is not None and value is None and record["amount"] == "issuer_only")
             or (printed is None and value is not None)), "Unexpected source or transaction")
    if record["kind"] == "cancelled":
        return "cancelled"
    if not record["full"]:
        return "literal_exception"
    if not record["earlier"]:
        return "same_day"
    return "earlier_issuer_only" if printed is not None else "earlier_two_sources"


def cross_reference(row, doc, printed, bar, opening, up, down):
    state = issuer_status(doc, printed, row["issue_fen"])
    result = diagnose(row, opening, up, down)
    if printed is not None:
        require(row["state"] == "missing" and state == "earlier_issuer_only" and cents(bar["pre_close"]) == printed,
                "Unexpected printed IPO amount")
        tag, floor, ceiling = auction_range(row["day"], row["symbol"][-2:], printed)
        require(tag == "early_SZ" and floor is None and opening < ceiling and labels(up, down, printed) == "ordinary",
                "Changed original offer or opening comparison")
        result["issuer_range"] = dict(group=tag, relation="inside", upper=ceiling)
    result.update(issuer=state, reading=pin(doc))
    return result


def classify_restoration(edges):
    returns = {}
    for item in edges["records"]:
        if item["kind"] != "resumption":
            continue
        obs = item["observations"]
        quote = obs["quoted"]
        key = item["symbol"], quote["day"]
        require(key not in returns and obs["ending"]["day"] == item["end"] and quote["quote"]
                and (item["end"] == quote["day"] and not item["delay"]
                     or item["end"] < quote["day"] and item["delay"] > 0 and obs["ending"]["halt"]),
                "Changed post-restoration quote")
        returns[key] = (item["end"], quote)
    return returns


def older(key, recurring, publication, withheld):
    sym, day = key
    require(publication <= day, "Notice outside its registered date")
    event = recurring.pop(key, None)
    reason = "other_notice"
    if event:
        end, quote = event
        require(quote["band"] and quote["withheld"] == withheld, "Different quote after resumption")
        reason = "restoration" if end == day else "later_quote"
    return dict(group=reason, relation=None, endpoints=None, limit=None, earlier=publication < day)


def inspect(base, *, edges=None, progress=False):
    edges = load(base / ROOT / "listing-edges", EDGES) if edges is None else edges
    packet = load(base / ISSUES / "evidence", FIRST)
    plan = read_plan(base / ACTIVITY.name)
    require(pin(edges) == EDGES and [packet[k] for k in ("sessions", "exceptions", "issues", "plan")] ==
            [SESSION_SHA, EXCEPTIONS, SOURCE, CONTROL], "Changed first-day or listing support")
    restorations = classify_restoration(edges)
    notices = reviewed_notices()
    available, skipped = issues(base / ISSUES)
    _, days, names, read = pinned_sessions(base / DEFAULT.name)
    slots = calendar_slots(days)
    registered = defaultdict(dict)
    first = {(r["symbol"], r["day"]): r for r in packet["records"]}
    master = {(exchange_symbol(r["ts_code"], r["list_date"]), r["list_date"]) for r in names
              if days[0] <= r["list_date"] <= days[-1]}
    require(len(first) == len(packet["records"]) == 1426 and first.keys() == master, "Incomplete first dates")
    issuers, offers = issuer_links(base, first)
    for row in plan["rows"]:
        if row.get("band"):
            i, sym, d = row["session"], row["symbol"], row["day"]
            require(d == days[i] and sym not in registered[i] and row["slot"] == slots.get(i, "other")
                    and row["first"] == ((sym, d) in first), "Different exception or calendar")
            registered[i][sym] = row
    seen = set()
    for sym, day in first:
        registered[days.index(day)].setdefault(sym, None)
    output = []
    for n, (i, entries) in enumerate(sorted(registered.items()), 1):
        day = days[i]
        data = []
        for source in ("daily", "stk_limit"):
            found = [r for r in read(day, source) if r["ts_code"] in entries]
            selected = {r["ts_code"]: r for r in found}
            require(len(found) == len(entries) and selected.keys() == entries.keys(), "Unknown bar or limits")
            data.append(selected)
        daily, limits = data
        for sym, item in sorted(entries.items()):
            key = sym, day
            bar, limit = daily[sym], limits[sym]
            opening, up, down = cents(bar["open"]), cents(limit["up_limit"]), cents(limit["down_limit"])
            require(down < up and (not down <= opening <= up) == bool(item)
                    and bar["trade_date"] == limit["trade_date"] == day, "Different daily band")
            if key in first:
                before = comparison(sym, day, bar, limit, available.get(key, []), slots.get(i, "other"))
                require(before == first[key] and key not in notices, "Different issue evidence")
                seen.add(key)
            if item is None:
                continue
            timing = item["kind"] != "quoted_regular"
            if item["first"]:
                company = sym[:6], day
                result = cross_reference(first[key], issuers[company], offers.get(company), bar, opening, up, down)
            else:
                require(key in notices, "Missing historical exception notice")
                result = older(key, restorations, notices.pop(key), timing)
            output.append(dict(symbol=sym, day=day, slot=item["slot"], timing=timing, kind=item["kind"],
                               source=pin(item), **result))
        if progress and n % 250 == 0:
            print("Inspected", n, flush=True)
    require(len(output) == 395 and seen == first.keys() and not notices and len(restorations) == 3
            and all(not v[1]["band"] for v in restorations.values()) and sum(x["timing"] for x in output) == 95,
            "Unreconciled opening groups")
    return dict(host="server", inputs=SOURCES, records=output, controls=len(first)-337, omitted=skipped,
                checked=len(registered), **GUARDS)


def counts(data):
    rows = data["records"]
    return dict(issuer=Counter(r["issuer"] for r in rows if "issuer" in r),
                groups=Counter(r["group"] for r in rows), endpoints=Counter(r["endpoints"] for r in rows
                                                                           if r["endpoints"]),
                auction=Counter(r["group"]+"/"+r["relation"] for r in rows if r["relation"]),
                same_day=sum(r.get("earlier") is False for r in rows),
                slots=Counter(r["slot"] for r in rows),
                timing=Counter(r["slot"] for r in rows if r["timing"]))


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed opening evidence")
    if save:
        require(persist(base / ROOT / "opening-classes", data) == PROOF, "Different saved classification")
    return dict(proof=PROOF, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
