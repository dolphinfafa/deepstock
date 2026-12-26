"""Five unfiltered issuer searches for absent or contradictory secondary halt entries."""
from __future__ import annotations

import argparse
from datetime import datetime
import gzip
import json
from pathlib import Path
import re

from deepstock.data.store import digest
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_issuer_directory import catalog, inspect
from scripts.cn_public_reports import collect, resolve
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_halt_notices import ADDITIONS, HALTS, OBSERVATIONS
from scripts.report_cn_interim_comparisons import extract, norm
from scripts.report_cn_listing_gaps import pinned_sessions
from scripts.report_cn_statement_evidence import require
from scripts.report_cn_vintage_bridge import EVIDENCE

SPECIAL = "cn-halt-special-20261226"
INDEX = "a4c8a74d79e837e66508005c46f60e391ff670dca72be0c669f919c9ad5415a0"
RECEIPTS = "c27e3b1b98d85a52e7fce1123483f83d91d37f151ddea92d7e9fecf55ddf94ef"
INVENTORY = "6794c1432a60a1ce7e73427cbee6255f403b4e88d8e2772fde009038bf91fdf0"
PRESS = "157bd1e8f8033ba3457dd3656503730895914c5a3a65312f4b6c59b3c6688170"
URL = "https://msn.finance.sina.com.cn/gp/20110829/0717262976.html"
RANGES = {"600615": ("20110629", "20110712"), "600860": ("20120709", "20120714"),
          "000587": ("20110822", "20110901"), "002388": ("20130912", "20130924"),
          "002619": ("20120724", "20120728")}
# Each entry binds the inspected issuer, target trading date, directory date, and literal evidence.
DOCUMENTS = {
    "59663206": ("600615.SH", "20110704", "20110712", "continuation", "\u672c\u516c\u53f8\u80a1\u7968\u5c06\u7ee7\u7eed\u505c\u724c"),
    "59634718": ("600615.SH", "20110704", "20110705", "afternoon_start", "2011\u5e747\u67084\u65e513:00\u8d77\u505c\u724c"),
    "61250710": ("600860.SH", "20120711", "20120711", "opening_duration", "2012\u5e747\u670811\u65e5\u4e0a\u5348\u5f00\u5e02\u8d77\u505c\u724c1\u5c0f\u65f6"),
    "59883904": ("000587.SZ", "20110829", "20110829", "prior_day_only", "2011\u5e748\u670824\u65e59:30\u5206\u8d77\u505c\u724c"),
    "59862207": ("000587.SZ", "20110829", "20110824", "earlier_start", "2011\u5e748\u670824\u65e59:30\u5206\u8d77\u505c\u724c"),
    "63096787": ("002388.SZ", "20130917", "20130923", "later_trading_reference", "2013\u5e749\u670817\u65e5\u30019\u670818\u65e5\u8fde\u7eed\u4e24\u4e2a\u4ea4\u6613\u65e5"),
    "63089859": ("002388.SZ", "20130917", "20130917", "open_resumption", "2013\u5e749\u670817\u65e5\u5f00\u5e02\u8d77\u590d\u724c"),
    "61323663": ("002619.SZ", "20120726", "20120726", "first_hour", "2012\u5e747\u670826\u65e5\u4e0a\u53489:30-10:30\u505c\u724c\u4e00\u5c0f\u65f6"),
}


def bulletin(text):
    require("2011-08-29" in text and "8\u670829\u65e5" in text and "\u80a1\u6d77\u5bfc\u822a" in text
            and re.search(r"000587\s*\*ST\u5149\u660e", text) and text.count("*ST\u5149\u660e\u505c\u724c\u4e00\u5c0f\u65f6\u3002") == 1,
            "Missing dated bulletin or historical symbol")
    return "duration_only"


def press(folder):
    p = folder / "press-20110829.html.gz"
    info = json.loads(p.with_suffix(".json").read_bytes())
    require(info["url"] == URL and info["http"] == 200 and digest(p) == info["sha256"] == PRESS
            and datetime.fromisoformat(info["received_at"]).utcoffset() is not None, "Changed public bulletin")
    return bulletin(gzip.decompress(p.read_bytes()).decode("gb18030", errors="replace"))


def reading(row, pages):
    symbol, day, publication, label, phrase = DOCUMENTS[Path(row[1]).stem]
    require(row[0] == symbol[:6] and row[1][10:20].replace("-", "") == publication, "Wrong issuer or date")
    text = norm("".join(pages))
    require(re.search(r"(?<!\d)" + symbol[:6] + r"(?!\d)", text[:100]) and "\u80a1\u4efd\u6709\u9650\u516c\u53f8" in text[-100:]
            and phrase in norm(pages[0]), "Missing dated statement on page one")
    if label == "prior_day_only":
        require(not re.search("\u590d\u724c|\u6062\u590d\u4ea4\u6613|2011\u5e748\u670829\u65e5", text), "Unexpected same-day information")
    return dict(symbol=symbol, day=day, publication=publication, statement=label, page=1)


def report(base):
    root = base / SPECIAL
    groups = catalog(root)
    index, receipts, selected = {}, {}, {}
    for symbol, (start, end) in RANGES.items():
        entries, hashes = inspect(groups, symbol, start, end, "")
        receipts.update(hashes)
        index[symbol] = [r[:4] for r in entries]
        for r in entries:
            if Path(r[1]).stem in DOCUMENTS:
                selected[r[1]] = r
    require(len(groups) == len(RANGES) and pin(index) == INDEX and pin(receipts) == RECEIPTS
            and len(selected) == len(DOCUMENTS), "Changed unfiltered issuer searches")
    reuse = [base / EVIDENCE.name, base / ADDITIONS.name, base / HALTS]
    require(collect(list(selected), root, reuse, "special") == INVENTORY, "Changed supplementary disclosures")
    observations = [reading(row, extract(resolve(path, [*reuse, root])[0])) for path, row in selected.items()]
    file = base / HALTS / "observation" / (OBSERVATIONS + ".json.gz")
    memo = json.loads(gzip.decompress(file.read_bytes()))
    require(pin(memo) == OBSERVATIONS, "Changed secondary evidence")
    focus = [r for r in memo["observations"] if (r.get("memo") or {}).get("label") in ("ambiguous", "no_halt_row")]
    require({(r["orig"], r["day"]) for r in focus} == {(v["symbol"], v["day"]) for v in observations}
            and len(focus) == 5, "Incomplete exceptional dates")
    _, days, _, read = pinned_sessions(base / DEFAULT.name)
    status = []
    for r in focus:
        i = days.index(r["day"])
        flags = [[d, row["suspend_type"], row.get("suspend_timing")] for d in days[i-3:i+3]
                 for row in read(d, "suspend_d") if row["ts_code"] == r["orig"]]
        require([r["day"], "S", None] in flags, "Missing historical conflict")
        status.append([r["orig"], r["day"], r["memo"]["label"], flags])
    return dict(selected=observations, dates=status, bulletin=press(root), total=sum(map(len, index.values())),
                inventory=INVENTORY, source=OBSERVATIONS, press=PRESS,
                strategy_input_approved=False, outcomes_examined=False, holdout_locked=True, input_changes=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(cli.parse_args().base), sort_keys=True))
