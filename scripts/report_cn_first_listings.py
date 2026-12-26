"""Compare first quotes to dated issue records and both supplied band endpoints. No market trial."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
import gzip
import json
from pathlib import Path
import re

from deepstock.data.cn_panel import MAINLAND
from deepstock.data.store import digest
from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.report_cn_activity_plan import ACTIVITY, CONTROL, read_plan
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_listing_gaps import SESSION_SHA, pinned_sessions
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_statement_evidence import require

ISSUES = "cn-issue-evidence-20261226"
SOURCE = "857928846a9b9979db40f0c5b77fa3b44f4dab5033d2f1c4d443bbdae63a65ce"
EXCEPTIONS = "90d81766fe1ba3daeb6ffa0cce8f1645d7cb177ca37ca0e7b34445b8a3ad5f94"
COLUMNS = "ts_code,ipo_date,issue_date,price"


def cents(x):
    require(type(x) in (float, int, Decimal), "Expected numeric amount")
    n = Decimal(str(x)) * 100
    require(n.is_finite() and n > 0 and n == int(n), "Expected positive amount in whole fen")
    return int(n)


def labels(upper, lower, ref):
    require(type(upper) is int and type(lower) is int and upper > lower > 0, "Invalid quote band")
    if ref is None:
        return "missing_reference"
    require(type(ref) is int and ref > 0, "Invalid reference")

    def calc(factor):
        return int((Decimal(ref) * Decimal(factor) / 100).to_integral_value(rounding=ROUND_HALF_UP))

    matched = [tag for tag, hi, lo in (("ordinary", 110, 90), ("call", 120, 80), ("full_day", 144, 64))
               if (upper, lower) == (calc(hi), calc(lo))]
    return "ambiguous" if len(matched) > 1 else matched[0] if matched else "different"


def residual(upper, lower, reference):
    """Keep the initial mismatch even where a second arithmetic convention might explain it."""
    if not reference or labels(upper, lower, reference) != "different":
        return "other_or_matched"
    if upper == 10000000 and lower == 1:
        return "wide_pair"
    if (100 * upper - 110 * reference, 100 * lower - 90 * reference) == (50, -50):
        return "lower_half_fen"
    return "unexplained"


def request(year):
    require(2010 <= year <= 2020, "Outside the fixed issue lookup")
    params = dict(start_date=str(year) + "0101", end_date=str(year) + ("1231" if year < 2020 else "1130"))
    return dict(api_name="new_share", params=params, fields=COLUMNS)


def contents(raw, req):
    data = json.loads(raw, parse_float=Decimal)
    require(data["code"] == 0 and data["data"]["fields"] == COLUMNS.split(",")
            and not data["data"].get("has_more") and len(data["data"]["items"]) < 2000, "Incomplete issuance data")
    for row in data["data"]["items"]:
        require(type(row) is list and len(row) == 4, "Unexpected issue fields")
        symbol, subscription, listed, price = row
        require(re.fullmatch(r"[0-9]{6}\.(?:SZ|SH|BJ)", symbol)
                and req["params"]["start_date"] <= subscription <= req["params"]["end_date"]
                and date.fromisoformat(subscription).strftime("%Y%m%d") == subscription, "Incorrect issue identity")
        if not listed or listed > "20201231" or not MAINLAND.fullmatch(symbol):
            yield None
            continue
        require(subscription < listed and date.fromisoformat(listed).strftime("%Y%m%d") == listed,
                "Inconsistent subscription and listing dates")
        yield symbol, subscription, listed, cents(price)


def issues(root):
    evidence, receipts, omitted = defaultdict(list), {}, 0
    for year in range(2010, 2021):
        req = request(year)
        key = pin(req)
        path = root / (key + ".json.gz")
        info = json.loads(path.with_suffix("").read_bytes())
        require(info["request"] == req and info["sha256"] == digest(path)
                and datetime.fromisoformat(info["received_at"]).utcoffset() is not None, "Issue evidence changed")
        receipts[key] = info["sha256"]
        for v in contents(gzip.decompress(path.read_bytes()), req):
            if v is None:
                omitted += 1
                continue
            code, subscription, day, value = v
            evidence[code, day].append((subscription, value))
    require(pin(receipts) == SOURCE, "Unreviewed issuance evidence")
    return evidence, omitted


def comparison(ticker, day, bar, limits, matches, slot):
    require(bar["ts_code"] == limits["ts_code"] == ticker and bar["trade_date"] == limits["trade_date"] == day,
            "Inconsistent trading identity")
    first, upper, lower = cents(bar["open"]), cents(limits["up_limit"]), cents(limits["down_limit"])
    reference = cents(bar["pre_close"]) if bar.get("pre_close") else None
    subscription, issue = matches[0] if len(matches) == 1 else (None, None)
    state = "missing" if not matches else "exact" if len(matches) == 1 else "multiple"
    relation = ("unknown" if None in (reference, issue) else "same" if reference == issue else "different")
    return dict(symbol=ticker, day=day, slot=slot, state=state, subscription=subscription,
                issue_fen=issue, direction="above" if first > upper else "below" if first < lower else "inside",
                reference=relation, from_issue=labels(upper, lower, issue), from_quote=labels(upper, lower, reference),
                supplement=residual(upper, lower, reference))


def first_listings(source, evidence):
    _, days, names, read = pinned_sessions(source)
    slots = calendar_slots(days)
    by_date = defaultdict(list)
    for r in names:
        day = r["list_date"]
        if days[0] <= day <= days[-1]:
            require(day in days, "Listing outside common sessions")
            by_date[day].append(exchange_symbol(r["ts_code"], day))
    results = []
    for d, syms in sorted(by_date.items()):
        selected = set(syms)
        require(len(selected) == len(syms), "Duplicate listing on date")
        feeds = []
        for api in ("daily", "stk_limit"):
            packet = [r for r in read(d, api) if r["ts_code"] in selected]
            mapped = {r["ts_code"]: r for r in packet}
            require(set(mapped) == selected and len(mapped) == len(packet), "Missing or duplicated listing data")
            feeds.append(mapped)
        daily, limits = feeds
        for c in sorted(syms):
            row = comparison(c, d, daily[c], limits[c], evidence.get((c, d), []), slots.get(days.index(d), "other"))
            results.append(row)
    return results


def profile(rows):
    return dict(count=len(rows), **{k: Counter(r[k] for r in rows) for k in
                                   ("state", "slot", "reference", "from_issue", "from_quote", "direction", "supplement")})


def report(base, *, save=False):
    folder = base / ISSUES
    evidence, omitted = issues(folder)
    rows = first_listings(base / DEFAULT.name, evidence)
    cohort = [r for r in rows if r["direction"] != "inside"]
    pairs = sorted((r["symbol"], r["day"]) for r in cohort)
    plan = read_plan(base / ACTIVITY.name)
    registered = [(r["symbol"], r["day"]) for r in plan["rows"] if r.get("first") and r["band"]]
    require(pin(registered) == EXCEPTIONS and sorted(registered) == pairs and len(rows) == 1426
            and len(cohort) == 337, "Inconsistent listing dates or band exceptions")
    groups = defaultdict(list)
    for r in cohort:
        groups[r["day"][:4] + "_" + r["symbol"][-2:]].append(r)
    packet = dict(sessions=SESSION_SHA, plan=CONTROL, issues=SOURCE, exceptions=EXCEPTIONS, records=rows,
                  strategy_input_approved=False, outcomes_examined=False, holdout_locked=True)
    if save:
        persist(folder / "evidence", packet)
    return dict(checks=pin(packet), issues=SOURCE, count=sum(map(len, evidence.values())), skipped=omitted,
                first=profile(rows), exceptions=profile(cohort),
                by_period={k: profile(v) for k, v in sorted(groups.items())},
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False, input_changes=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save), sort_keys=True))
