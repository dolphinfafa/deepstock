"""Keep dated halts, listing orders and external publications distinct for five same-day starts."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from deepstock.data.store import ROOT
from deepstock.research.portfolio.adapters.cn import status_exceptions
from deepstock.research.provenance import text_sha256
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_listing_directory import FOLDER, inventory
from scripts.cn_prior_sample import open_register
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_listing_clauses import PAGES, choices
from scripts.report_cn_listing_dates import CHECKS
from scripts.report_cn_listing_gaps import pinned_sessions
from scripts.report_cn_listing_inventory import DIRECTORY, VERSIONS, classify
from scripts.report_cn_listing_readings import archive, available
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_panel_admission import listing_bounds
from scripts.report_cn_statement_evidence import require

CALENDAR = "82facd5a325aea22b09f8275afbfff7aa9eea135a9a26f98f63fd7755acbf13a"
REFERENCES = ROOT / "docs/research/cn-listing-publication-20261227.csv"
PUBLISHERS = "bf3002c13f4374c9c723d33cdba5fa40c5c33705bc51676d8ba0fc9aae026750"
LANGUAGE = "e4b09e4286fc822d7d1379cb3276b388f14ee1e194955eb42e6e87a9b7f27453"
CHINA = timezone(timedelta(hours=8))
# Physical page, original halt language and an explicit undecided listing outcome.
HALTS = {
    "000820.SZ": [(1, "2011\u5e744\u670822\u65e5\u62ab\u97322010\u5e74\u5e74\u5ea6\u62a5\u544a\u4e4b\u65e5\u8d77\u505c\u724c"), (1, "\u505a\u51fa\u662f\u5426\u6682\u505c\u516c\u53f8\u80a1\u7968\u4e0a\u5e02\u7684\u51b3\u5b9a")],
    "000545.SZ": [(1, "\u53732012\u5e744\u670826\u65e5)\u8d77\u505c\u724c"), (1, "\u4f5c\u51fa\u662f\u5426\u6682\u505c\u516c\u53f8\u80a1\u7968\u4e0a\u5e02\u7684\u51b3\u5b9a")],
    "000693.SZ": [(2, "\u81ea2018\u5e746\u670829\u65e5\u8d77\u7ee7\u7eed\u505c\u724c"), (1, "\u4f5c\u51fa\u662f\u5426\u6682\u505c\u516c\u53f8\u80a1\u7968\u4e0a\u5e02\u4ea4\u6613\u7684\u51b3\u5b9a")],
    "000939.SZ": [(2, "\u81ea2019\u5e744\u670829\u65e5\u81f3\u76ee\u524d\u4ecd\u5728\u505c\u724c\u4e2d"), (2, "\u5c1a\u672a\u6536\u5230\u662f\u5426\u88ab\u5b9e\u65bd\u6682\u505c\u4e0a\u5e02\u7b49\u76f8\u5173\u901a\u77e5")],
    "000760.SZ": [(1, "\u81ea2020\u5e746\u67084\u65e5\u8d77\u505c\u724c"), (1, "\u505a\u51fa\u662f\u5426\u6682\u505c\u516c\u53f8\u80a1\u7968\u4e0a\u5e02\u7684\u51b3\u5b9a")],
}


def references():
    require(text_sha256(REFERENCES) == PUBLISHERS, "Different public press review")
    with REFERENCES.open(encoding="ascii", newline="") as stream:
        rows = list(csv.DictReader(stream))
    require(len(rows) == len(HALTS) and {r["symbol"] for r in rows} == HALTS.keys(), "Changed five cases")
    return rows


def controls(record, row):
    src = record["proof"]
    require(src["complete"] and record["code"] == row["symbol"][:6] and record["day"] < row["effective"]
            and row["earlier_path"][10:20].replace("-", "") == record["day"], "Changed preceding notice")
    return [src["digest"], src["texts"], pin(HALTS[row["symbol"]])]


def language(texts, symbol):
    require(set(texts) == {"pdfium", "pypdf"} and all(
        all(0 < pg <= len(pages) and wording in pages[pg - 1] for pg, wording in HALTS[symbol])
        for pages in texts.values()), "Halt or unresolved decision language changed")


def quantitative(base, cache, rows):
    originals = archive(base, "quantitative")[1]
    register = open_register(base / FOLDER / "readings", PAGES)
    out = {}
    for row in rows:
        path = row["earlier_path"]
        record = register["records"][path]
        pages, proof = available(*originals[path], cache)
        require(proof == record["proof"], "Unverified halt document")
        language(pages, row["symbol"])
        out[path] = controls(record, row)
    return pin(out)


def session_state(code, j, days, codes, starts, stops, read):
    active = {s for s, on in zip(codes, (starts <= j) & (j < stops), strict=True) if on}
    require(code in active, "Outside listing duration")
    day = days[j]
    daily = read(day, "daily")
    missing, disputed = status_exceptions(day, set(codes), active, daily, read(day, "suspend_d"))
    if code in disputed:
        return "dispute"
    if code in missing:
        return "missing"
    return "quote" if any(r["ts_code"] == code for r in daily) else "halt"


def scope(days, slots, first, effective):
    j = days.index(effective)
    lead = [i for i in range(j) if days[i] >= first]
    require(lead and first < effective, "No dated earlier period")
    if j not in slots:
        return lead, []
    last = max(i for i, k in slots.items() if i < j and k == "month_end")
    window = list(range(last, last + 6))
    require(j in window and [slots.get(i) for i in window] ==
            ["month_end", "first_session"] + ["sessions_2_to_5"] * 4, "Changed cutoff window")
    return lead, window


def press(stamp, effective):
    local = datetime.fromisoformat(stamp)
    require(local.tzinfo == CHINA and local.strftime("%Y%m%d") <= effective, "Unverified press time or zone")
    if local.strftime("%Y%m%d") < effective:
        return "prior_day"
    return "same_before_0930" if local.strftime("%H%M") < "0930" else "same_later"


def clock(ms):
    return datetime.fromtimestamp(ms / 1000, CHINA).strftime("%H:%M:%S")


def server(base, rows, save=False):
    root = base / FOLDER
    earlier = open_register(root / "readings", PAGES)
    original = open_register(root / "review", CALENDAR)
    fixed = choices()
    gaps = original["coverage"]["gaps"]
    require(original["receipts"] == CHECKS and {(g[0], g[1]) for g in gaps if not g[4]} ==
            {(r["effective"], r["symbol"]) for r in rows}, "Different earlier publication gaps")
    catalog, record = inventory(base)
    require(record["records"] == DIRECTORY and record["versions"] == VERSIONS, "Changed issuer timestamps")
    counts = Counter(clock(entry[3]) for batch in catalog.values() for entry in batch)
    _, days, names, read = pinned_sessions(base / DEFAULT.name)
    slots = calendar_slots(days)
    codes = [r["ts_code"] for r in names]
    starts, stops = listing_bounds(names, days)
    proofs, results = {}, []
    for r in rows:
        code, day, prior, now = [r[k] for k in ("symbol", "effective", "earlier_path", "issuer_path")]
        approved = fixed[now]
        require(approved["symbol"] == code and approved["event"] == "start"
                and day == approved["publication"] == approved["effective"], "Different issuer announcement")
        entries = {v[1]: v for v in catalog[approved["window"]]}
        first = entries[prior][6]
        candidates = [v for v in entries.values() if v[6] < day and classify(v[2]) == "notice" and v[7] == "dated"]
        require([v[1] for v in candidates if v[6] >= first] == [prior], "Ambiguous last earlier notice")
        proofs[prior] = controls(earlier["records"][prior], r)
        lead, window = scope(days, slots, first, day)
        at = days.index(day)
        states = {i: session_state(code, i, days, codes, starts, stops, read)
                  for i in sorted({at, *lead, *window})}
        results.append(dict(symbol=code, effective=day, earlier_day=first, issuer_clocks=[clock(entries[k][3])
                            for k in (prior, now)], press=press(r["press_minute"], day), position=at - window[0]
                            if window else None, lead=[[days[i], states[i]] for i in lead], day_state=states[at],
                            calendar=[[days[i], states[i]] for i in window]))
    require(pin(proofs) == LANGUAGE and sum(counts.values()) == 4511, "Different prior halt proofs")
    packet = dict(primary=CALENDAR, earlier=LANGUAGE, references=PUBLISHERS, directory=DIRECTORY,
                  records=results, stamps=dict(counts), holdout_locked=True,
                  returns_examined=False, strategy_input_approved=False)
    if save:
        persist(root / "review", packet)
    return dict(proof=pin(packet), archive=LANGUAGE, comparison=Counter(r["press"] for r in results),
                stamps=counts.most_common(4), total_times=len(counts), records=results, holdout_locked=True,
                returns_examined=False, strategy_input_approved=False)


def report(base, cache=None, save=False):
    rows = references()
    if cache is None:
        return server(base, rows, save)
    require(not save and quantitative(base, cache, rows) == LANGUAGE, "Changed language on collecting host")
    return dict(documents=len(rows), archive=LANGUAGE, holdout_locked=True, returns_examined=False,
                strategy_input_approved=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, help="Check the quantitative computer's original PDF readings only")
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.cache, args.save), sort_keys=True))
