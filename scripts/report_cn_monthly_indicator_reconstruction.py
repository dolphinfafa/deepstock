"""Reconstruct the disputed share fields in a retained private development copy only."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
import json
from pathlib import Path

from deepstock.research.portfolio.adapters.cn_disclosures import (
    FIELDS, WINDOWS, detached, reconstruct, source_for,
)
from scripts.report_cn_monthly_cutoff_classes import (
    CALENDAR, DEFAULT, DOCUMENTS, EXTERNAL, PROOF as CUTOFF, REGISTER, ROOT, SAFETY, batches,
    inputs, load, original_documents, pairing, persist, pin, pinned_sessions, rates, require, verify,
)
from scripts.report_cn_share_exercise import FILES


PROOF = "77332cef542b5a1769dcc29550a4e1840527d57faa1786cc0b5c9bcc8c12b073"
SOURCES = [REGISTER, CUTOFF, CALENDAR, EXTERNAL, DOCUMENTS]
GUARDS = dict(SAFETY, historical_delivery_verified=False, orders_authorized=False)
SCOPE = {"restriction": 219, "distribution": 34, "reclassification": 4, "exercise": 15}
EXPECTED = {"restriction": ["float_share", "circ_mv"], "exercise": ["total_share", "total_mv"],
            "distribution": ["float_share", "total_share"], "reclassification": ["float_share", "total_share"]}
TIES = ["20140424", "20141210", "20141229", "20150114", "20150119"]


def documentary(base):
    # The complete earlier verification is a control only. Retain explicit inputs for each window.
    control = verify(base)
    packet = original_documents(base)
    docs = {}
    for w in WINDOWS:
        if w.issue == "exercise":
            docs[w.issue] = dict(original=FILES["2020-09-17/1208449730"], pages=[5, 6])
            continue
        n = w.document
        identity = packet["notices"][n]
        refs = [v[0] for k, v in packet["documents"].items() if Path(k).stem == n]
        require(len(refs) == 1 and identity["published"] == w.published and identity["code"] == w.symbol[:6],
                "Unverified documentary source")
        docs[w.issue] = dict(original=refs[0], pages=[identity["page"]], text=identity["text"])
    return control, docs


def link_register(records, days):
    positions = {d: i for i, d in enumerate(days)}
    all_days, selected = set(), defaultdict(list)
    for item in records:
        sym, end = item["issuer"], item["cutoff"]
        digest = pin(item)
        for row in item["days"]:
            day, age, issue = row["day"], row["age"], row.get("original")
            key = sym, day
            all_days.add(key)
            window = source_for(sym, day)
            require((window is not None) == (issue in SCOPE), "Changed classification window")
            if window:
                require(window.issue == issue and row["historical"] == item["historical"] == sym
                        and 0 <= age == positions[end] - positions[day] < 250, "Unexpected issue, date or identity")
                selected[key].append(dict(cutoff=end, age=age, source=digest))
    for rows in selected.values():
        require(len({x["cutoff"] for x in rows}) == len(rows), "Repeating cutoff")
        rows.sort(key=lambda v: v["cutoff"])
    return selected, [list(v) for v in sorted(all_days - selected.keys())]


def observe(bar, basic, a, b, links, doc, cutoff):
    symbol, day = bar["ts_code"], bar["trade_date"]
    first = links[0]["cutoff"]
    current = reconstruct(bar, basic, as_of=day)
    p = reconstruct(bar, basic, as_of=first)
    require(p is not None and p.source.published < first and all(r["cutoff"] >= first for r in links),
            "No prior disclosure at feature clock")
    w = p.source
    require((current is None) == (day == w.published) and list(p.changes) == EXPECTED[w.issue],
            "Unexpected source day or fields")
    if current:
        require(current.before == p.before and current.after == p.after, "Proposals depend on later knowledge")
    new = detached(bar, basic, p, as_of=first)
    require(a == (p.shares, p.before[-1]) and a[0] == b[0] and abs(a[1]*100-b[1]) <= 50,
            "Independent quantity or displayed rate conflict")
    support = rates(a, b, p.after[0])
    require(support["first"] != "out" and support["wide"] == "in", "Not supported at reported precision")
    if support["first"] == "edge":
        require(w.issue == "restriction" and 2*(a[0]*1000000 - a[1]*w.floating) == -w.floating
                and b[1] == a[1]*100-50 and b[1]*w.floating == b[0]*100000000 and support["second"] == "in",
                "Unconfirmed rounding boundary")
    direct = links[0]["age"] == 0
    require(direct == (cutoff is not None), "Lost or extra direct use")
    if cutoff is not None:
        floating, issued, cap, full, _ = p.before
        require(cutoff["inputs"] == pin([a, b, floating, issued, p.fen, cap, full])
                and cutoff["source"] == links[0]["source"] and cutoff["filing"] == w.document
                and cutoff["issue"] == w.issue and cutoff["published"] == w.published < day,
                "Mismatch against previous cutoff evidence")
    return dict(symbol=symbol, day=day, issue=w.issue, statement=asdict(w), document=doc, earliest_use=first,
                daily=current is not None, direct=direct, before=basic, proposed=new, bar=pin(bar),
                check=pin([a, b]), support=support, fields=list(p.changes), links=links)


def counts(rows):
    results = {}
    for issue in sorted(SCOPE):
        group = [r for r in rows if r["issue"] == issue]
        use = [v for r in group for v in r["links"]]
        results[issue] = dict(days=len(group), daily=sum(v["daily"] for v in group),
                              direct=sum(r["direct"] for r in group), uses=len(use),
                              months=len({v["cutoff"] for v in use}), short=sum(v["age"] < 20 for v in use),
                              later=sum(len(v["links"]) for v in group if not v["daily"]),
                              ties=sum(v["support"]["first"] == "edge" for v in group),
                              six=sum(v["support"]["second"] == "in" for v in group))
    return results


def inspect(base):
    register = load(base / ROOT / "register", REGISTER)
    check = load(base / ROOT / "at-cutoff", CUTOFF)
    control, docs = documentary(base)
    require(check["exercise"] == control, "Different exercise verification")
    direct = {(r["issuer"], r["cutoff"]): r for r in check["records"] if r["issue"] in SCOPE}
    _, days, _, read = pinned_sessions(base / DEFAULT.name)
    links, other = link_register(register["records"], days)
    require(len(register["records"]) == 625 and len(links) == 272 and len(other) == 389
            and len(direct) == 13, "Different coverage")
    pairs, dates = pairing(base)
    secondary, manifest = batches(base, pairs, dates)
    require(manifest["versions"] == EXTERNAL and len(secondary) == 734, "Changed comparison source")
    output = []
    for (symbol, day), uses in sorted(links.items()):
        data = {k: read(day, k) for k in ("daily", "daily_basic")}
        a, b, count = inputs(day, lambda d, k: data[k], secondary, symbol=symbol)
        bar, basic = (next(row for row in data[k] if row["ts_code"] == symbol) for k in ("daily", "daily_basic"))
        issue = source_for(symbol, day).issue
        result = observe(bar, basic, a, b, uses, docs[issue], direct.get((symbol, day)))
        require(result["symbol"] == symbol and result["day"] == day and result["before"]["float_share"]
                == count / 10000, "Changed economic inputs")
        output.append(result)
    require(Counter(r["issue"] for r in output) == SCOPE and sum(r["direct"] for r in output) == 13 and
            [r["day"] for r in output if r["support"]["first"] == "edge"] == TIES and
            [r["day"] for r in output if not r["daily"]] == ["20140416", "20200819"],
            "Unexpected clock, rounding or field hypothesis")
    return dict(host="server", inputs=SOURCES, control=control, fields=list(FIELDS), records=output,
                unmodified=other, **GUARDS)


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed private reconstruction")
    if save:
        persist(base / ROOT / "indicator-copies", data)
        require(pin(load(base / ROOT / "indicator-copies", PROOF)) == PROOF, "Copy not retained")
    return dict(proof=PROOF, counts=counts(data["records"]), unmodified=len(data["unmodified"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
