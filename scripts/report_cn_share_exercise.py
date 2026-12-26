"""Reconcile a share exercise and all 15 inconsistent mainland daily indicators. Never modify a panel."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
import re

from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_historical_disclosures import ADDITIONS, page
from scripts.report_cn_listing_gaps import SESSION_SHA, pinned_sessions
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_statement_evidence import URL, require, verify_pdf

CODE = "603882.SH"
ORIGINAL = 457884577
ADDED = 1603000
FINAL = ORIGINAL + ADDED
EXECUTIVES = 205000
NOTICE = "20200917"
LISTING = "20200922"
REFRESH = "20201021"
QUARTERLY = "20201028"
FILES = {
    "2020-09-17/1208449730": "d402347cc26e327d6bb18e4eea30e85d2fc20a4c0f8d44d3405fa546f9f7b5b2",
    "2020-10-28/1208625952": "c2faa692cfabf9fd3778e074a02fc9a2f14987b66124da5a55cd70497d15d395",
}


def verified_documents(root):
    pages = []
    for key, sha in FILES.items():
        verify_pdf(dict(source=URL + "finalpage/" + key + ".PDF", document_sha256=sha), root)
        pages.append(root / "pdf" / (key.split("/")[1] + ".pdf"))
    notice, later = pages
    def normalize(p, n):
        return "".join("".join(page(p, n)).split())

    text = normalize(notice, 5)
    require("2020\u5e749\u670822\u65e5" in text and "1,603,000\u80a1" in text
            and "20.50\u4e07\u80a1" in text and "\u9501\u5b9a6\u4e2a\u6708" in text,
            "Listing date, new shares or delayed transfers changed")
    rows = [r for r in page(notice, 6) if any(k in r for k in ("\u65e0\u9650\u552e\u6761\u4ef6", "\u603b\u8ba1"))]
    amounts = [[int(s.replace(",", "")) for s in re.findall(r"[1-9][\d,]+", line)] for line in rows]
    require(amounts == [[ORIGINAL, ADDED, FINAL]] * 2
            and "\u5df2\u5b8c\u6210\u672c\u6b21" in normalize(notice, 6), "Wrong capital table or registration")
    require("2020\u5e749\u670815\u65e5" in normalize(later, 10) and "160.30\u4e07\u80a1" in normalize(later, 11)
            and "2020\u5e749\u670830\u65e5" in normalize(later, 12)
            and all("459,487,577.00457,884,577.00" in normalize(later, n) for n in (14, 16)),
            "Subsequent quarterly check changed")
    return pin(FILES)


def turnover(lots, shares):
    """Daily volume is in lots of 100. The vendor rate is measured in percent."""
    require(lots > 0 and lots * 100 == int(lots * 100) and shares > 0, "Nonpositive or fractional share count")
    return (lots * 10000 / shares).quantize(Decimal(".0001"), rounding=ROUND_HALF_UP)


def measure(bar, indicator):
    day = bar["trade_date"]
    require("20200911" <= day <= "20201026" and day == indicator["trade_date"] < QUARTERLY
            and bar["ts_code"] == indicator["ts_code"] == CODE, "Wrong identity, disclosure or date")
    price = Decimal(str(bar["close"]))
    lots = Decimal(str(bar["vol"]))
    data = {k: Decimal(str(indicator[k])) for k in
            ("float_share", "total_share", "circ_mv", "total_mv", "turnover_rate")}
    old = data["total_share"] * 10000
    floating = data["float_share"] * 10000
    require(price > 0 and old == (ORIGINAL if day < REFRESH else FINAL)
            and floating == (ORIGINAL if day < LISTING else FINAL), "Unexpected original levels")
    # Daily indicators round market values in units of ten thousand yuan to four decimal places.
    residuals = (abs(data["total_mv"] * 10000 - price * old), abs(data["circ_mv"] * 10000 - price * floating))
    require(max(residuals) <= Decimal("0.50"), "More than half a yuan of rounding error")
    require(turnover(lots, floating) == data["turnover_rate"], "Turnover inconsistent with unrestricted shares")
    issue = old < floating
    if issue:
        require(NOTICE < LISTING <= day < REFRESH and floating - old == ADDED, "Unsupported substitution date")
    # No independent earlier day for the exact September registration date in this evidence set.
    label = ("exception" if issue else "refreshed" if day >= REFRESH else
             "notice_before_trading" if day > NOTICE else "pre_or_notice_day")
    result = {"label": label, "max_error_fen": int(max(residuals) * 100)}
    if issue:
        result.update(old_denominator_fits=turnover(lots, old) == data["turnover_rate"],
                      subtract_lock_fits=turnover(lots, FINAL - EXECUTIVES) == data["turnover_rate"])
    return result


def report(source=DEFAULT, evidence=ADDITIONS):
    docs = verified_documents(evidence)
    _, days, _, read = pinned_sessions(source)
    slots = calendar_slots(days)
    phases, affected, checks = Counter(), Counter(), Counter()
    trace, worst = [], 0
    for i, day in enumerate(days):
        if not "20200911" <= day <= "20201026":
            continue
        matched = []
        for api in ("daily", "daily_basic"):
            rows = [r for r in read(day, api) if r["ts_code"] == CODE]
            require(len(rows) == 1 and rows[0]["trade_date"] == day, "Incomplete share controls")
            matched.append(rows[0])
        result = measure(*matched)
        phases[result["label"]] += 1
        worst = max(worst, result["max_error_fen"])
        if result["label"] == "exception":
            affected[slots.get(i, "other")] += 1
            checks.update(reported_float=1, old_denominator=int(result["old_denominator_fits"]),
                          subtract_lock=int(result["subtract_lock_fits"]))
        trace.append((day, pin(matched), result))
    require(len(trace) == 26 and phases["exception"] == 15 and
            affected == {"other": 9, "month_end": 1, "first_session": 1, "sessions_2_to_5": 4},
            "Changed issuer event window")
    return dict(window=phases, sessions=affected, turnover_matches=checks, max_rounding_fen=worst,
                inputs_sha256=pin(trace), sessions_sha256=SESSION_SHA, document_set=docs,
                original_changes=0, trials_run=0, strategy_input_approved=False, holdout_locked=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT)
    parser.add_argument("--evidence", type=Path, default=ADDITIONS)
    args = parser.parse_args()
    print(json.dumps(report(args.source, args.evidence), sort_keys=True))
