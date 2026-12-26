"""Eight mature month-end status gaps, their preceding and next prints, and the other 64 date controls."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime
import json
from pathlib import Path
import re

from deepstock.data.store import ROOT
from deepstock.research.provenance import text_sha256
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_status_history import HOME
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_listing_clock import CHINA, clock, session_state
from scripts.report_cn_listing_gaps import pinned_sessions
from scripts.report_cn_listing_readings import available
from scripts.report_cn_name_windows import EVIDENCE, INDEX, NAMES, PRINTED, WINDOWS, index, key, pinned, sources
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_panel_admission import listing_bounds
from scripts.report_cn_risk_cache import QUERY, fingerprint, prepare
from scripts.report_cn_statement_evidence import require

REFERENCES = ROOT / "docs/research/cn-risk-publication-20261227.csv"
PUBLISHERS = "e892ba3207ad2414ab7b583ddb72c7449e8e21fa7cbcad9a35a6c5cbb555239a"
PROOF = "61c7460f7728ee3ad65f9b9f81ad0ab6d33a7680a4c96885b1bc8a4f1ca1a240"
# Date and wording on the physical page of an already retained notice.
# Each entry remains independent from the normalized directory name.
CLAUSES = {
    ("000958.SZ", "20130426", "before"): [(1, "\u80a1\u7968\u7b80\u79f0:ST\u4e1c\u70ed"), (1, "\u516c\u53f8\u80a1\u7968\u5c06\u7ee7\u7eed\u505c\u724c")],
    ("000958.SZ", "20130426", "on"): [(1, "\u5b9e\u884c\u9000\u5e02\u98ce\u9669\u8b66\u793a\u7684\u8d77\u59cb\u65e5:2013\u5e744\u670826\u65e5"),
                                    (1, "\u5b9e\u884c\u9000\u5e02\u98ce\u9669\u8b66\u793a\u540e\u80a1\u7968\u7b80\u79f0:*ST\u4e1c\u70ed"),
                                    (3, "\u81ea\u516c\u53f8\u80a1\u7968\u590d\u724c\u4e4b\u65e5\u8d77,\u516c\u53f8\u80a1\u7968\u5b9e\u65bd\u9000\u5e02\u98ce\u9669\u8b66\u793a")],
    ("000958.SZ", "20130426", "after"): [(1, "\u80a1\u7968\u7b80\u79f0:*ST\u4e1c\u70ed")],
    ("600074.SH", "20130426", "on"): [(1, "\u9000\u5e02\u98ce\u9669\u8b66\u793a\u8d77\u59cb\u65e5:2013\u5e744\u670826\u65e5"),
                                    (1, "2013\u5e744\u670826\u65e5\u505c\u724c\u4e00\u5929,2013\u5e745\u67082\u65e5\u590d\u724c")],
    ("002568.SZ", "20150731", "on"): [(4, "\u516c\u53f8\u8bc1\u5238\u7b80\u79f0\u62df\u7531\u201c\u767e\u6da6\u80a1\u4efd\u201d\u53d8\u66f4\u4e3a\u4ee5\u4e0b\u6682\u5b9a\u540d:\u201cRIO\u80a1\u4efd\u201d"),
                                    (4, "\u4ee5\u5de5\u5546\u90e8\u95e8\u548c\u6df1\u5733\u8bc1\u5238\u4ea4\u6613\u6240\u6838\u51c6\u7684\u540d\u79f0\u4e3a\u51c6"),
                                    (6, "\u4ee5\u4e0a\u7b2c3-9\u9879\u8bae\u6848\u987b\u63d0\u4ea4\u516c\u53f82015\u5e74\u7b2c\u4e8c\u6b21\u4e34\u65f6\u80a1\u4e1c\u5927\u4f1a\u5ba1\u8bae")],
    ("002568.SZ", "20151223", "on"): [(1, "\u516c\u53f8\u8bc1\u5238\u7b80\u79f0\u4e0d\u53d8:\u4ecd\u4e3a\u201c\u767e\u6da6\u80a1\u4efd\u201d")],
    ("002400.SZ", "20180330", "on"): [(1, "\u81ea2018\u5e743\u670830\u65e5,\u516c\u53f8\u8bc1\u5238\u7b80\u79f0\u7531\u201c\u7701\u5e7f\u80a1\u4efd\u201d\u53d8\u66f4\u4e3a\u201c\u7701\u5e7f\u96c6\u56e2\u201d")],
    ("002929.SZ", "20190430", "before"): [(1, "\u8bc1\u5238\u7b80\u79f0:\u6da6\u5efa\u901a\u4fe1"), (1, "\u6da6\u5efa\u80a1\u4efd\u6709\u9650\u516c\u53f8")],
    ("002929.SZ", "20190430", "on"): [(1, "\u53d8\u66f4\u540e\u516c\u53f8\u8bc1\u5238\u7b80\u79f0\u4e3a:\u6da6\u5efa\u80a1\u4efd"),
                                    (1, "\u8bc1\u5238\u7b80\u79f0\u542f\u7528\u65e5\u671f:2019\u5e744\u670830\u65e5")],
    ("002033.SZ", "20200331", "on"): [(1, "\u516c\u53f8\u8bc1\u5238\u7b80\u79f0\u81ea2020\u5e743\u670831\u65e5\u8d77\u53d1\u751f\u53d8\u66f4,\u53d8\u66f4\u540e\u7684\u8bc1\u5238\u7b80\u79f0\u4e3a\u201c\u4e3d\u6c5f\u80a1\u4efd\u201d")],
    ("600090.SH", "20200630", "on"): [(1, "\u5b9e\u65bd\u9000\u5e02\u98ce\u9669\u8b66\u793a\u7684\u8d77\u59cb\u65e5:2020\u5e746\u670830\u65e5"),
                                    (1, "2020\u5e746\u670830\u65e5\u505c\u724c1\u5929"),
                                    (1, "\u516c\u53f8\u80a1\u7968\u4e8e2020\u5e747\u67081\u65e5\u590d\u724c\u5e76\u5b9e\u65bd\u9000\u5e02\u98ce\u9669\u8b66\u793a")],
    ("002411.SZ", "20201030", "on"): [(1, "\u672c\u6b21\u53d8\u66f4\u4e8b\u9879\u5c1a\u9700\u63d0\u4ea4\u516c\u53f8\u80a1\u4e1c\u5927\u4f1a\u5ba1\u8bae\u901a\u8fc7\u540e\u5b9e\u65bd"),
                                    (1, "\u8bc1\u5238\u7b80\u79f0\u5ef6\u5b89\u5fc5\u5eb7\u5fc5\u5eb7\u5236\u836f")],
    ("002411.SZ", "20201030", "after"): [(1, "\u8bc1\u5238\u7b80\u79f0:\u5ef6\u5b89\u5fc5\u5eb7")],
}


def timing(day, publication, minute):
    day, published = date.fromisoformat(day), date.fromisoformat(publication)
    if minute:
        local = datetime.fromisoformat(minute)
        require(local.tzinfo == CHINA and local.date() == published
                and local.isoformat(timespec="minutes") == minute, "Unverified publisher time")
    if published != day:
        return "earlier" if published < day else "later"
    if not minute:
        return "date_only"
    hm = local.strftime("%H%M")
    return "before_open" if hm < "0930" else "before_close" if hm < "1500" else "at_or_after_close"


def references():
    require(text_sha256(REFERENCES) == PUBLISHERS, "Different risk publication references")
    with REFERENCES.open(encoding="ascii", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for r in rows:
        r["relative"] = timing(r["month_end"], r["source_day"], r["minute"])
    return rows


def cited(base, rows, cache, refresh):
    folder = base / HOME.name / NAMES
    all_paths = json.loads((folder / "manifests/names.json").read_bytes())["records"]
    require(pin(all_paths) == PRINTED, "Changed issuer files")
    positions = {(r["symbol"], r["day"]): r for r in rows}
    support = {}
    for (symbol, day, anchor), expected in CLAUSES.items():
        record = positions[symbol, day]["selection"][anchor]
        path = record["path"]
        file, revision = resolve(path, [*sources(base), folder])
        require(revision == all_paths[path] and path not in support, "Different issuer receipt")
        pages, proof = available(file, revision, cache, refresh=refresh)
        require(proof["complete"] and set(pages) == {"pypdf", "pdfium"}, "Incomplete issuer check")
        checks = {}
        for reader, body in pages.items():
            require(re.search(r"(?<!\d)" + symbol[:6] + r"(?!\d)", body[0]), "Wrong security")
            checks[reader] = []
            for pg, wording in expected:
                require(0 < pg <= len(body) and wording in body[pg - 1], "Changed month-end clause")
                checks[reader].append([pg, body[pg - 1].index(wording), pin(wording)])
        support[path] = dict(symbol=symbol, day=record["day"], anchor=anchor, proof=proof, readings=checks)
    return support


def daily(row, times):
    sym, day, old, new = [row[k] for k in ("symbol", "day", "old", "new")]
    entry = row["selection"]["on"]
    match = [x for x in times if x["adjunctUrl"] == entry["path"]]
    require(len(match) == 1 and match[0]["secCode"] == sym[:6] and row["prior_time"] < day == entry["day"],
            "Different issuer or time")
    stamp = match[0]["announcementTime"]
    require(datetime.fromtimestamp(stamp / 1000, CHINA).strftime("%Y%m%d") == day, "Different date")
    a, b, c = row["controls"]
    # This is only a comparison of the two dated names with the adjacent controls.
    def designation(label):
        return "warning" if label.startswith(("ST", "*ST", "SST", "S*ST")) else "normal"

    require(a == designation(old) and c == designation(new), "Different adjacent states")
    state = "stable" if a == b == c else "on" if a != b == c else "next" if a == b != c else "reversal"
    common = sum(x["announcementTime"] == stamp for x in times)
    return dict(symbol=sym, day=day, status=row["notice"], controls=row["controls"], state=state,
                mature=row["mature"], clock=clock(stamp), duplicates=common, published_before_day=False)


def observed(days, i, state):
    """Record the first confirmed quote, including any intervening halt. Never assume a fill."""
    require(0 < i < len(days) - 1, "Outside development")
    seq = []
    for n in range(i - 1, len(days)):
        value = state(n)
        seq.append([days[n], value])
        if n > i and value == "quote":
            break
    return seq


def inspect(base, cache, refresh=False):
    rows = index(base)
    require(pin(rows) == WINDOWS, "Changed name cases")
    query, groups = prepare(base)
    require(fingerprint(query) == QUERY, "Changed offline daily control list")
    choices = {(c, d): [groups[k][0], list(groups[k][1:]), before, after]
               for k, batch in enumerate(query["groups"]) for c, before, d, after in batch}
    history = pinned(base / EVIDENCE.name / "notice-index.json", INDEX)
    labels = [daily(r, history[key(r["symbol"], r["day"])]) for r in rows]
    all_refs = references()
    extra = {(r["symbol"], r["month_end"]) for r in all_refs}
    mature = {(r["symbol"], r["day"]) for r in labels if r["mature"]}
    require(len(labels) == 72 and len(mature) == 8 and extra <= mature, "Changed calendar coverage")
    evidence = cited(base, rows, cache, refresh)
    _, days, names, read = pinned_sessions(base / DEFAULT.name)
    slots = calendar_slots(days)
    codes = [r["ts_code"] for r in names]
    starts, stops = listing_bounds(names, days)
    for r in labels:
        symbol, day = r["symbol"], r["day"]
        i = days.index(day)
        require(choices[symbol, day] == [r["mature"], r["controls"], days[i - 1], days[i + 1]],
                "Changed previous or next date")
        if r["mature"]:
            require(slots[i] == "month_end" and slots[i + 1] == "first_session", "Wrong calendar slot")
            r["market"] = observed(days, i, lambda j: session_state(symbol, j, days, codes, starts, stops, read))
            r["support"] = [x for x in all_refs if x["symbol"] == symbol and x["month_end"] == day]
    return dict(cases=labels, citations=evidence, press=PUBLISHERS, control_scope=QUERY, windows=WINDOWS,
                holdout_locked=True, returns_examined=False, strategy_input_approved=False, input_changes=0)


def summarize(packet):
    selected = [r for r in packet["cases"] if r["mature"]]
    def counts(rows):
        return dict(events=len(rows), states=Counter(r["state"] for r in rows), times=Counter(r["clock"] for r in rows),
                    repeated=sum(r["duplicates"] > 1 for r in rows))
    stats = [x["proof"]["pages"] for x in packet["citations"].values()]
    return dict(proof=pin(packet), publications=len(stats), pages=sum(stats), all_cases=counts(packet["cases"]),
                mature=counts(selected), calendar=Counter(r["market"][1][1] for r in selected),
                following=Counter(r["market"][2][1] for r in selected),
                supplemental=Counter(x["relative"] for r in selected for x in r["support"]),
                prior_minute=sum(bool(x["minute"]) and x["relative"] == "earlier" for r in selected for x in r["support"]),
                holdout_locked=True, returns_examined=False, strategy_input_approved=False, input_changes=0)


def report(base, cache, refresh=False, save=False):
    packet = inspect(base, cache, refresh)
    result = summarize(packet)
    require(result["proof"] == PROOF, "Changed treatment and announcement evidence")
    if save:
        persist(base / HOME.name / NAMES / "review", packet)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
