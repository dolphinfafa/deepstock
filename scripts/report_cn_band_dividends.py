"""Check gross cash per ten against historical preclose in fen. Keep the supplied limit rows untouched."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.cn_band_announcements import EVENTS, FOLDER, history
from scripts.report_cn_band_cash import DEFAULT, DETAILS, READINGS, TABLE, URL, load_table, pin, require
from scripts.report_cn_band_pairs import PREVIOUS, as_fen, pinned_sessions, prior_rows, rounded

RESULT = "97a659d98098c5f27c436f93386a0b05cfcd6bf3858aee7c769995517789b9f7"


def cash(prior, value, reference, upper, lower):
    require(all(type(v) is int and v > 0 for v in (prior, reference, upper, lower)) and upper > lower,
            "Expected positive whole-fen evidence")
    amount = Decimal(value)
    require(amount.is_finite() and amount > 0 and amount.as_tuple().exponent >= -6, "Invalid gross cash")
    # One yuan per ten shares equals ten fen per share.
    delta = amount * 10
    net = Decimal(prior) - delta
    require(net > 0, "Overlarge payment")
    adjusted = int(net.to_integral_value(rounding=ROUND_HALF_UP))
    rounded_first = prior - int(delta.to_integral_value(rounding=ROUND_HALF_UP))
    return dict(raw_equal=net == reference, rounded_equal=adjusted == reference,
                cash_first=rounded_first == reference, tie=delta % 1 == Decimal("0.5"),
                distance="same" if adjusted == reference else "one_fen" if abs(adjusted-reference) == 1 else "larger",
                today_upper=upper == rounded(reference, 110), prior_lower=lower == rounded(prior, 90),
                today_lower=lower == rounded(reference, 90), prior_upper=upper == rounded(prior, 110),
                delta_positive=prior > reference)


def inspect(base):
    table = load_table()
    report, hits, _, _ = history(base)
    earlier = prior_rows(base)
    expected = {k for k, item in earlier.items() if item["factor"] == "changed" and item["method"] == "unexplained"}
    require(pin(report) == "3d7e18dfb3e10fb0b53a0681b81431fd0c4a93e5bbfa7d0eb232c63ae4629153"
            and len(expected) == len(table) == 70, "Changed disclosure inventory")
    _, days, _, read = pinned_sessions(base / DEFAULT.name)

    @lru_cache(maxsize=5)
    def table_at(day, api):
        daily = read(day, api)
        rows = {v["ts_code"]: v for v in daily}
        require(len(rows) == len(daily), "Repeated price")
        return rows

    records = []
    for code, day, release, record, ex, pay, value, *details in table:
        original = earlier[day, code]
        previous = original["prior_day"]
        matched = [v for v in hits[day + "-" + code[:6]] if URL + v[1] == details[-1]]
        require((day, code) in expected and code.endswith(".SZ") and day in days and days.index(day) > 0
                and previous == record == days[days.index(day)-1] and len(matched) == 1
                and matched[0][6] == release < record < day and matched[0][0] == code[:6]
                and matched[0][7] == "dated", "Different date, key or title")
        prior = table_at(previous, "daily")[code]
        current = table_at(day, "daily")[code]
        pair = table_at(day, "stk_limit")[code]
        require(prior["trade_date"] == record and current["trade_date"] == day == pair["trade_date"],
                "Unexpected day in the original feed")
        fields = cash(as_fen(prior["close"]), value, as_fen(current["pre_close"]), as_fen(pair["up_limit"]),
                      as_fen(pair["down_limit"]))
        records.append(dict(symbol=code, day=day, released=release, announced_first=release < record,
                            advance=(date.fromisoformat(day) - date.fromisoformat(release)).days,
                            ex_matches=ex == day, payment_matches=pay == day, **fields))
        expected.remove((day, code))
    require(not expected, "Missing cases")
    return dict(scope=EVENTS, previous=PREVIOUS, terms=DETAILS, copies=READINGS, table=TABLE, records=records,
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)


def summary(data):
    checks = ("announced_first", "ex_matches", "payment_matches", "raw_equal", "rounded_equal", "cash_first",
              "tie", "today_upper", "today_lower", "prior_lower", "prior_upper", "delta_positive")
    rows = data["records"]
    return dict(proof=pin(data), cases=len(rows), securities=len({r["symbol"] for r in rows}),
                dates=len({r["day"] for r in rows}), ahead=Counter(r["advance"] for r in rows),
                year=Counter(r["day"][:4] for r in rows), checks={k: sum(r[k] for r in rows) for k in checks},
                distances=Counter(r["distance"] for r in rows),
                joint=Counter("".join("Y" if r[k] else "N" for k in ("ex_matches", "payment_matches", "rounded_equal"))
                              for r in rows), strategy_input_approved=False, outcomes_examined=False,
                holdout_locked=True, input_changes=0)


def report(base, *, save=False):
    data = inspect(base)
    result = summary(data)
    require(result["proof"] == RESULT, "Changed distribution comparison")
    if save:
        persist(base / FOLDER / "review", data)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
