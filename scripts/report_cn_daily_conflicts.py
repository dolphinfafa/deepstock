"""Inspect the four development daily disagreements and two code-change boundaries. Offline only."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

from deepstock.data.store import digest
from deepstock.research.portfolio.adapters.cn import CODE_CHANGES, exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_status_history import HOME, manifest, population
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_listing_gaps import SESSION_SHA, pinned_sessions
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_statement_evidence import require
from scripts.report_cn_status_crosscheck import CAPTURES, PINS, history

REGISTER = "799054171c2e0bf818021917ce673e60ef324a788e2aa69e6a1db442bdcba58e"
WINDOWS = {
    "600898": ("20100212", "20100301", "9d68c3cb48045b67190ab62a959142305ce89eaa748ffeb79e96dd5e7f78b700",
               "28bb7d2c9d6694b62f52d52beb4f1e8a86b724ccc19ce6ea39cce2dfa1db1315"),
    "600656": ("20160510", "20160516", "9242fc942d9ea8598b51156e79f0b3ab4a574ef7f385c1736a53a75ff6729ebb",
               "73cbf3472d2cddf745d40daf0152750244d6a92b4233521387a992a3db5ad7e1"),
}


def read_body(folder, name, url, expected):
    path = folder / (name + ".gz")
    meta = json.loads(path.with_suffix(".json").read_bytes())
    require(meta["http"] == 200 and meta["url"] == url and digest(path) == meta["sha256"]
            and datetime.fromisoformat(meta["received_at"]).utcoffset() is not None, "Wrong public receipt")
    raw = gzip.decompress(path.read_bytes())
    require(sha256(raw).hexdigest() == meta["body"] == expected, "Different public history")
    return raw.decode("gb18030")


def headings(text, symbol):
    from lxml import html

    doc = html.fromstring(text)
    titles = doc.xpath("//title")
    require(len(titles) == 1 and "(" + symbol + ")" in titles[0].text_content(), "Unverified share code")
    labels = ["\u65e5\u671f", "\u5f00\u76d8", "\u6536\u76d8", "\u6da8\u8dcc\u989d", "\u6da8\u8dcc\u5e45", "\u6700\u4f4e", "\u6700\u9ad8", "\u6210\u4ea4\u91cf(\u624b)"]
    require(any(["".join(c.text_content().split()) for c in r.xpath("./th|./td")][:8] == labels
                for r in doc.xpath("//tr")), "Expected a daily volume column in lots")


def volume_only(data, security, days):
    require(len(data) == 1 and data[0]["code"] == "cn_" + security and data[0]["status"] == 0,
            "Different public daily series")
    amounts = {}
    for row in data[0]["hq"]:
        require(len(row) == 10 and re.fullmatch(r"\d{4}-\d\d-\d\d", row[0]), "Wrong public history format")
        day = date.fromisoformat(row[0]).strftime("%Y%m%d")
        require(day in days and day not in amounts and re.fullmatch(r"\d+", row[7]) and int(row[7]) > 0,
                "Unverified observation or volume unit")
        amounts[day] = int(row[7])
    require(list(amounts) == sorted(amounts), "Unordered history")
    return amounts


def compare(volume, lots):
    if volume is None or lots is None:
        return ("both_absent" if volume is None and lots is None else
                "primary_missing" if volume is None else "additional_missing")
    exact = Decimal(str(volume))
    require(exact.is_finite() and exact > 0, "Missing primary volume")
    if exact == lots:
        return "exact"
    return "same_rounded_lots" if exact.to_integral_value(rounding=ROUND_HALF_UP) == lots else "different"


def examine(root, days, master, read, item, flags):
    code = item["code"]
    symbol = code[:6]
    a, b, header, data = WINDOWS[symbol]
    sessions = days[days.index(a):days.index(b) + 1]
    slot = calendar_slots(days)
    require(code == symbol + ".SH" == item["symbol"] and sessions[2] == item["first"] and
            sessions[-3] == item["last"] and len(sessions) == item["length"] + 4, "Wrong conflict window")
    page = f"https://q.stock.sohu.com/cn/{symbol}/lshq.shtml"
    url = f"https://q.stock.sohu.com/hisHq?code=cn_{symbol}&start={a}&end={b}&stat=0&order=A&period=d&rt=json"
    headings(read_body(root, symbol + "-label", page, header), symbol)
    amounts = volume_only(json.loads(read_body(root, symbol + "-daily", url, data)), symbol, sessions)
    result = []
    for d in sessions:
        inside = master[code]["list_date"] <= d < (master[code]["delist_date"] or "99991231")
        rows = [x for x in read(d, "daily") if x["ts_code"] == code]
        halt = [x for x in read(d, "suspend_d") if x["ts_code"] == code]
        require(len(rows) <= 1 and all(x["trade_date"] == d for x in rows + halt), "Unverified quote identity")
        primary = rows[0]["vol"] if rows else None
        tag = compare(primary, amounts.get(d))
        trade = flags[d][0] if inside else None
        disputed = item["first"] <= d <= item["last"]
        require(not inside or ((trade == "1") != bool(rows)) == disputed, "Different daily disagreement")
        if not rows and inside:
            require(len(halt) == 1 and halt[0]["suspend_type"] == "S" and not halt[0]["suspend_timing"],
                    "Changed suspension evidence")
        result.append(dict(code=code, day=d, active=inside, dispute=disputed, slot=slot.get(days.index(d), "other"),
                           supplied=bool(rows), halt=bool(halt), extra=d in amounts, comparison=tag, control=trade))
    return result


def aliases(saved, folder):
    output = {}
    for old, (new, switch) in CODE_CHANGES.items():
        earlier, later = (history(folder, c, saved["responses"], Counter()) for c in (old, new))
        overlap = earlier.keys() & later.keys()
        changed = [d for d in sorted(overlap) if earlier[d] != later[d]]
        sole = sorted(earlier.keys() - later.keys())
        require(changed == [switch] and sole == ["20120910"] and earlier[switch] == ("0", "0")
                and later[switch] == ("1", "0") and exchange_symbol(new, switch) == new
                and exchange_symbol(new, sole[0]) == old, "Code transition disagreement")
        output[old] = dict(switch=switch, current=new, overlap=len(overlap), old_only=sole, different=changed)
    return output


def report(base, *, save=False):
    folder, source = base / HOME.name, base / DEFAULT.name
    register = json.loads(gzip.decompress((folder / "review" / (REGISTER + ".json.gz")).read_bytes()))
    require(pin(register) == REGISTER and register["sessions"] == SESSION_SHA, "Changed daily register")
    selected = [x for x in register["spans"] if x["issues"] != ["unknown"]]
    require(len(selected) == 2 and {x["code"][:6] for x in selected} == WINDOWS.keys(), "Wrong exception set")
    saved = manifest(folder, population(source)[0], "development")
    require(saved["sha256"] == register["supplement"] == PINS["development"]
            and saved["commit"] == CAPTURES["development"], "Changed daily reference")
    _, days, names, read = pinned_sessions(source)
    master = {n["ts_code"]: n for n in names}
    rows = []
    for item in selected:
        flags = history(folder, item["code"], saved["responses"], Counter())
        rows.extend(examine(folder / "trade-check", days, master, read, item, flags))
    conflicts = [r for r in rows if r["dispute"]]
    require(len(rows) == 12 and len(conflicts) == 4, "Wrong trading comparison")
    packet = dict(register=REGISTER, inputs={c: list(x) for c, x in WINDOWS.items()}, records=rows,
                  aliases=aliases(saved, folder),
                  holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)
    if save:
        persist(folder / "daily-check", packet)
    return dict(checks=pin(packet), all_days=Counter(r["comparison"] for r in rows),
                disputes=Counter(r["comparison"] for r in conflicts), slots=Counter(r["slot"] for r in conflicts),
                aliases=packet["aliases"], holdout_locked=True, strategy_input_approved=False,
                input_changes=0, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save), sort_keys=True))
