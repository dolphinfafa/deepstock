"""Offline US ETF field and distribution reconciliation. Never selects or trades."""
from collections import Counter
import csv
from datetime import date, datetime
from decimal import Decimal
import gzip
from hashlib import sha256
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pandas as pd

from deepstock.research.portfolio.book import month_end_rows
from deepstock.research.portfolio.panel import Panel
from deepstock.research.portfolio.etf_entitlements import Distribution, Entitlements
from scripts.report_us_inventory_fields import BENCHMARKS, ETF_MANIFEST, calendar, positive

ISSUER = Path("artifacts/research/us_sector_inputs/20261228/distributions.xlsx")
ISSUER_SHA = "c6308a961a06d19d166cec19fdbfda308591cc43542e9a7ed01baf4117e0855b"
FUNDS = ("XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "SPY")
IN_KIND = ("XLF", "2016-09-19")
# Absolute USD per prior share. Keep the sub-cent sensitivity count separate.
TOLERANCE = Decimal("0.001")


def checked(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Source digest mismatch")
    return path


def issuer_rows(path):
    """Read the pinned State Street sheet. Do not evaluate formulas or follow links."""
    with ZipFile(path) as book:
        strings = ["".join(c.itertext()) for c in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        with book.open("xl/worksheets/sheet1.xml") as stream:
            for _, row in ET.iterparse(stream):
                if not row.tag.endswith("}row"):
                    continue
                cells = {}
                for c in row:
                    v = c.findtext("{*}v")
                    if v:
                        cells[c.get("r")[0]] = strings[int(v)] if c.get("t") == "s" else v
                yield cells
                row.clear()


def distributions(rows, allowed):
    actions = {}
    for r in rows:
        if r.get("B") not in FUNDS:
            continue
        ex = datetime.strptime(r["D"], "%m/%d/%Y").date().isoformat()
        if not "2014-01-02" <= ex <= "2024-12-31":
            continue
        pay = datetime.strptime(r["F"], "%m/%d/%Y").date().isoformat()
        key = (r["B"], ex)
        if key in actions or ex not in allowed or pay < ex:
            raise ValueError("Invalid or duplicate distribution")
        amounts = [Decimal(r["G"]), Decimal(r.get("H") or 0), Decimal(r.get("I") or 0)]
        if any(not x.is_finite() or x < 0 for x in amounts) or not sum(amounts):
            raise ValueError("Invalid amount")
        if key == IN_KIND and amounts != [Decimal("0.139146"), 0, 0]:
            raise ValueError("Unverified XLRE entitlement")
        actions[key] = (pay, sum(amounts))
    return actions


def read_bars(symbol, path, allowed):
    bars = {}
    with gzip.open(path, "rt", encoding="utf8") as f:
        for row in csv.DictReader(f):
            day = row["date"]
            if day not in allowed:
                continue
            if row["symbol"] != symbol or day in bars:
                raise ValueError("Wrong security or duplicate session")
            if not all(positive(row[k]) for k in ("open", "close", "adjusted_close",
                                                 "adjusted_open", "volume", "turnover")):
                raise ValueError("Missing daily field")
            bars[day] = {k: Decimal(row[k]) for k in (
                "close", "adjusted_close", "open", "adjusted_open", "volume", "turnover"
            )}
    if bars.keys() != allowed:
        raise ValueError("Incomplete daily history")
    return bars


def check_panel(days, ends, bars):
    """Exercise the real matrix and calendar contracts without exporting any panel."""
    dates, symbols = pd.to_datetime(days), pd.Index(FUNDS)

    def matrix(field):
        return np.array([[float(bars[s][d][field]) for s in FUNDS] for d in days])

    values = {k: matrix(k) for k in ("open", "close", "volume")}
    values["amount"] = matrix("turnover")
    values["adj"] = matrix("adjusted_close") / values["close"]
    unknown = pd.Series(pd.NaT, index=symbols)
    panel = Panel(dates, symbols, values, unknown, unknown, pd.Series("ETF", index=symbols),
                  {"admitted": False, "source": ETF_MANIFEST})
    rows = month_end_rows(panel.dates, start="2015-01-01")
    if rows != ends[:-1] or panel.shape != (2768, 10):
        raise ValueError("Portfolio session mismatch")
    for i in rows:
        # Extending through a partial month must never manufacture another signal.
        if month_end_rows(panel.dates[:i + 2], start="2015-01-01") != [j for j in rows if j <= i]:
            raise ValueError("False month-end")
    return len(rows)


def reconcile(days, ends, bars, actions, child):
    counts = Counter(open_scale_breaks=0, unexplained=0, sectors_unpaid=0, spy_unpaid=0,
                     same_day_payment=0, sector_cash=0, spy_cash=0)
    execution = [days[i + 1] for i in ends if i + 1 < len(days)]
    for symbol, series in bars.items():
        prev = None
        for i, day in enumerate(days):
            row = series[day]
            factor = row["adjusted_close"] / row["close"]
            counts["rows"] += 1
            if abs(row["adjusted_open"] / factor - row["open"]) > TOLERANCE:
                counts["open_scale_breaks"] += 1
            key = (symbol, day)
            if prev is None:
                if key in actions:
                    raise ValueError("No prior close for initial action")
                prev = factor
                continue
            # Norgate proportional adjustment. No daily or portfolio return is computed.
            implied = series[days[i - 1]]["close"] * (1 - prev / factor)
            prev = factor
            if key not in actions:
                if abs(implied) > TOLERANCE:
                    counts["unexplained"] += 1
                continue
            pay, amount = actions[key]
            if key == IN_KIND:
                amount *= child[days[i - 1]]["close"]
                kind = "in_kind"
            else:
                kind = "cash"
            counts[kind] += 1
            group = "spy" if symbol == "SPY" else "sector"
            if kind == "cash":
                counts[group + "_cash"] += 1
            unpaid = any(day <= d < pay for d in execution)
            if unpaid:
                counts["spy_unpaid" if symbol == "SPY" else "sectors_unpaid"] += 1
            counts["same_day_payment"] += int(pay in execution)
            counts["pay_after_end"] += int(pay > days[-1])
            counts["unpaid_at_next_open"] += int(unpaid)
            delta = abs(implied - amount)
            counts[kind + "_within_mill"] += int(delta <= TOLERANCE)
            counts[kind + "_over_cent"] += int(delta > Decimal("0.01"))
    if counts["cash"] + counts["in_kind"] != len(actions):
        raise ValueError("Unmatched distribution")
    return dict(counts)


def check_settlements(days, actions):
    """Use constant synthetic units to exercise the full action clock without a strategy."""
    dates = tuple(map(date.fromisoformat, days))
    events = tuple(Distribution(symbol, date.fromisoformat(ex), date.fromisoformat(pay), amount,
                                "XLRE" if (symbol, ex) == IN_KIND else None)
                   for (symbol, ex), (pay, amount) in actions.items())
    ledger = Entitlements(dates, events)
    prior = {s: 100 for s in FUNDS}
    posted, child = Decimal(0), 0
    for session in dates:
        settlement = ledger.before_open(session, prior)
        posted += settlement.cash
        child += settlement.shares.get("XLRE", 0)
        if posted != sum(e.per_share * 100 for e in events if e.child is None and e.payable < session):
            raise ValueError("Premature or missing cash settlement")
    cash = [c for c in settlement.unresolved if c.action.child is None]
    fractions = [c for c in settlement.unresolved if c.action.child is not None]
    if child != 13 or [c.units for c in fractions] != [Decimal("0.9146")]:
        raise ValueError("Unexpected child balance")
    if len(cash) != 1 or cash[0].action.symbol != "SPY":
        raise ValueError("Unexpected cash receivable at cutoff")
    return dict(sessions_checked=len(dates), pending_cash_claims=len(cash),
                unresolved_child_fractions=len(fractions))


def report():
    days, ends = calendar()
    manifest = json.loads(checked(BENCHMARKS / "manifest.json", ETF_MANIFEST).read_bytes())
    hashes = {r["symbol"]: r["sha256"] for r in manifest["records"]}

    def load(symbol, dates):
        path = BENCHMARKS / "prices" / f"{symbol}.csv.gz"
        return read_bars(symbol, checked(path, hashes[symbol]), set(dates))

    actions = distributions(issuer_rows(checked(ISSUER, ISSUER_SHA)), set(days))
    if IN_KIND not in actions:
        raise ValueError("Missing XLRE event")
    child = load("XLRE", [d for d in days if d >= "2016-09-16"])
    bars = {s: load(s, days) for s in FUNDS}
    result = reconcile(days, ends, bars, actions, child)
    executions = check_panel(days, ends, bars)
    return dict(observed=result, synthetic_units=check_settlements(days, actions),
                execution_dates=executions, full_open_intervals=executions - 1,
                admitted=False)


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))
