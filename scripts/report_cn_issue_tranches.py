"""Keep the literal listing diagnostics while separating tranches, units and changed papers."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
import gzip
import json
from pathlib import Path
import re

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_first_listings import ISSUES, cents
from scripts.report_cn_interim_comparisons import extract, norm
from scripts.report_cn_issue_directory import report as inventory, reuse, selection
from scripts.report_cn_issue_prices import REPLACED, calendar, classify
from scripts.report_cn_native_amounts import body
from scripts.report_cn_listing_gaps import SESSION_SHA, pinned_sessions
from scripts.report_cn_statement_evidence import require

LITERAL = "1b5dc0270001bb8accb836c3cac45ea29c7fadf0462eee633db0bf603994aa10"
INITIAL = "4cf76d1a43dd050c06276536d8002265e184e6ed2951e4619d4f1fa46da2e826"
TRANCHE = r"([0-9,]+)\u4e07\u80a1\u80a1\u7968\u5c06\u4e8e(20\d{2})\u5e74(\d{1,2})\u6708(\d{1,2})\u65e5\u8d77\u4e0a\u5e02\u4ea4\u6613"
SEPARATE = re.compile("\u7f51\u4e0b\u914d\u552e\u7684" + TRANCHE + ",\u7f51\u4e0a\u5b9a\u4ef7\u53d1\u884c\u7684" + TRANCHE)
OFFER = re.compile(r"\u53d1\u884c\u6570\u91cf:([0-9,]+)\u80a1\u4e8c\u3001\u53d1\u884c\u4ef7\u683c:([0-9]+\.\d\d)/\u80a1\u4e09\u3001\u53d1\u884c\u65b9\u5f0f")
GROSS = re.compile(r"\u672c\u6b21\u53d1\u884c\u52df\u96c6\u8d44\u91d1\u603b\u989d\u4e3a([0-9,]+\.\d\d)\u5143")


def load(base):
    path = base / ISSUES / "review" / (LITERAL + ".json.gz")
    data = json.loads(gzip.decompress(path.read_bytes()))
    require(pin(data) == LITERAL and data["originals"] == inventory(base)["inventory"]
            and data["holdout_locked"] and not data["strategy_input_approved"], "Different literal IPO reading")
    return data


def unmatched(data):
    rows = []
    for r in data["rows"]:
        if r["supplied"] == "exact" or r["amount"] != "issuer_only":
            continue
        require(r["supplied"] == "missing" and r["full"] and r["kind"] == "ipo" and r["origin"] == "native",
                "Unexpected issuer-only price")
        readings = [x for p in r["versions"] for x in data["files"][p]["native"]]
        values = {int(v[2]) for item in readings for v in item["prices"]}
        require(len(values) == 1 and all(any(price[3] for price in x["prices"]) for x in readings),
                "No unambiguous issuer-only amount")
        rows.append([r["code"], r["day"], values.pop()])
    require(len(rows) == 20 and pin(rows) == INITIAL, "Different issuer, date or offer amount")
    return rows


def compare(rows, companies, days, read):
    results = []
    for c, day, price in rows:
        issue = companies[c]
        require(issue["state"] == "missing" and issue["day"] == day and day in days, "Unexpected listing day")
        bars = [bar for bar in read(day, "daily") if bar["ts_code"] == issue["symbol"]]
        require(len(bars) == 1 and bars[0]["trade_date"] == day, "Missing daily reference or duplicate symbol")
        ref = bars[0].get("pre_close")
        state = "absent" if ref is None else "equal" if cents(ref) == price else "different"
        results.append(dict(symbol=issue["symbol"], day=day, state=state, outside=issue["direction"] != "inside"))
    return results


def placed(page, dates):
    """Each tranche needs its own explicit role, number of shares and date."""
    matches = SEPARATE.findall(norm(page))
    require(len(matches) == 1, "Unclear first and delayed releases")
    a, y1, m1, d1, b, y2, m2, d2 = matches[0]
    first, later = calendar(y2, m2, d2), calendar(y1, m1, d1)
    require({first, later} == dates and first < later, "Unexplained trading dates")
    quantities = [int(n.replace(",", "")) * 10000 for n in (b, a)]
    require(min(quantities) > 0, "Missing shares")
    return dict(online=first, offline=later, shares=quantities)


def unmarked(page, given):
    text = norm(page)
    qty, total = OFFER.findall(text), GROSS.findall(text)
    require(len(qty) == len(total) == 1, "Unclear missing currency or gross proceeds")
    count = int(qty[0][0].replace(",", ""))
    printed = cents(Decimal(qty[0][1]))
    gross = cents(Decimal(total[0].replace(",", "")))
    return dict(missing_currency=True, gross_agrees=count * printed == gross,
                amount_agrees=given == printed, shares=count)


def replacements(data, companies, main):
    result = []
    for c in sorted(REPLACED):
        pairs = {}
        for r in main["issuers"][c]:
            tag = norm(r[2])
            kind = "withdrawn" if "\u5df2\u53d6\u6d88" in tag else "current" if "\u66f4\u65b0\u540e" in tag else "correction" if "\u66f4\u6b63" in tag else None
            require(kind and kind not in pairs, "Ambiguous issuer version")
            pairs[kind] = r[1]
        records = [data["files"][pairs[k]] for k in ("withdrawn", "current")]
        older, newer = [doc["publication"] for doc in records]
        require(older <= newer <= companies[c]["day"] and records[0]["digest"] != records[1]["digest"],
                "Unexpected order or duplicated version")
        result.append(dict(code=c, ordered_paths=pairs, prior=older, updated=newer,
                           on_listing=newer == companies[c]["day"],
                           **{k: v for k, v in classify("ipo", [view for doc in records for view in doc["native"]],
                                                       companies[c]).items() if k in ("date", "amount", "role")}))
    return result


def document_checks(base, data, companies):
    records = {r["code"]: r for r in data["rows"]}
    outputs = {}
    for c, pg in [("002642", 4), ("601369", 9)]:
        path, = records[c]["versions"]
        doc = data["files"][path]
        file, sha = resolve(path, reuse(base) + [base / ISSUES / "listings"])
        require(doc["digest"] == sha, "Different original issue document")
        results = []
        for reader, view in zip((extract, body), doc["native"], strict=True):
            page = reader(file)[pg-1]
            if c == "002642":
                direct = {r[2] for r in view["dates"]}
                require(direct == {companies[c]["day"]}, "Ambiguous main listing day")
                result = placed(page, {r[2] for r in view["trading"]})
                require(result["online"] in direct, "First tranche does not match general listing")
            else:
                result = unmarked(page, companies[c]["issue_fen"])
                result["companion"] = any(x["native"] == "agree" for x in data["offers"][c])
            results.append(result)
        require(results[0] == results[1], "Conflicting issuer checks")
        outputs[c] = dict(page=pg, path=path, **results[0])
    return outputs


def report(base, *, save=False):
    initial = load(base)
    fixed = unmatched(initial)
    companies, main = selection(base)[:2]
    updates = replacements(initial, companies, main)
    details = document_checks(base, initial, companies)
    _, days, _, read = pinned_sessions(base / DEFAULT.name)
    controls = compare(fixed, companies, days, read)
    packet = dict(listings=LITERAL, unmatched=INITIAL, sessions=SESSION_SHA, updates=updates, details=details,
                  checks=controls, holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)
    if save:
        persist(base / ISSUES / "tranches", packet)
    return dict(digest=pin(packet), comparisons=Counter(r["state"] for r in controls),
                outside=Counter(r["state"] for r in controls if r["outside"]), updates=updates, details=details,
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save), sort_keys=True))
