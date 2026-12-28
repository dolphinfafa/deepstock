"""Test a rule-based one-hour interpretation without assigning execution or exact timestamps."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import gzip
import json
from pathlib import Path
import re

from scripts.report_cn_interim_comparisons import extract, norm
from scripts.report_cn_monthly_halt_edge_notices import (
    EVIDENCE, FOCUS, FOCUS_SHA, HOUR, PAST, PAST_SHA, RESUME, URL, bulletin, content, memo_match,
    published, resolve, table,
)
from scripts.report_cn_monthly_halt_edge_times import NOTICES
from scripts.report_cn_monthly_halt_overlay import (
    ALT, BASE, EXTRA, OTHER, PROOF as OVERLAY, ROOT, SAFETY, clock, keyed, load,
    observations, persist, pin, received, require,
)
from scripts.report_cn_native_amounts import body


PROOF = "7d6be9553af4f1b85592c1449611fc77539009784a1dd20351a71efe54988c08"
SOURCES = [OVERLAY, NOTICES, EXTRA, PAST_SHA, FOCUS_SHA, OTHER[3]]
SPLIT = "20120707"
CANDIDATES = {"duration", "resume_1030", "headline"}
HISTORICAL = "https://finance.sina.com.cn/stock/s/20120802/072412736627.shtml"
NOTED = "https://finance.sina.cn/sa/2012-08-01/detail-ikftpnnx7749413.d.html"


def regime(symbol, day):
    require("20120229" <= day <= "20120803" and symbol.endswith((".SZ", ".SH")),
            "Outside reviewed exchange dates")
    if symbol.endswith(".SH"):
        require(day < SPLIT, "Unreviewed Shanghai date")
        return "sh_12_8"
    require(day < SPLIT or day >= "20120801", "Unreviewed Shenzhen transition date")
    return "sz_12_5" if day < SPLIT else "sz_transition"


def language(items, day):
    stamp = date.fromisoformat(day).isoformat()
    dated = "\u4ea4\u6613\u5f02\u5e38\u6ce2\u52a8,\u8fde\u7eed\u505c\u724c,\u505c\u724c\u8d77\u59cb\u65e5:"+stamp+",\u6062\u590d\u4ea4\u6613\u65e5:"+stamp+","+HOUR
    terms = {text for item in items for text in item if HOUR in text}
    reason = {text for text in terms if "\u5f02\u5e38\u6ce2\u52a8" in text}
    other = terms - reason
    parallel = {"\u66f4\u6b63\u516c\u544a,"+HOUR, "\u52df\u96c6\u8d44\u91d1\u8865\u5145\u6d41\u52a8\u8d44\u91d1\u5f52\u8fd8\u8fdb\u5c55,"+HOUR}
    require(reason and all("\u505c\u724c\u8d77\u59cb\u65e5" not in t and "\u6062\u590d\u4ea4\u6613\u65e5" not in t or t == dated for t in reason)
            and (not other or other == parallel and day == "20120601"), "Mixed event or different announcement date")
    return dict(dates=dated in reason, correction=bool(other), concurrent=len(other), unique=len(terms))


def printed(sym, text):
    first = norm(text[0])
    require(sym[:6] in first and "\u80a1\u7968\u4ea4\u6613\u5f02\u5e38\u6ce2\u52a8" in first, "Unconfirmed publication identity")
    return dict(code=True, event=True, restart=any(RESUME in norm(t) for t in text),
                historical_name=("*ST\u7d22\u8299" in first) if sym == "000662.SZ" else None)


def verify_paper(base, sym, day, old, detail):
    ref = old["issuer"]
    require(ref and published(detail["source"]) == ref["day"] == day
            and ref["receipt"] == detail["document_sha256"], "Different statement clock or reference")
    file, digest = resolve(detail["source"].removeprefix(URL), [base / EVIDENCE.name])
    require(ref["receipt"] == digest, "Original PDF mismatch")
    results = [printed(sym, reader(file)) for reader in (extract, body)]
    require(results[0] == results[1] and results[0]["restart"] == (ref["evidence"] == "resume_1030"),
            "Different issuer readings")
    return dict(views=results[0], source=detail["source"], sha256=digest, issued=day)


def verify_memo(base, sym, day, old, group, detail):
    root = base / EVIDENCE.name
    memo_match(detail, root, group)
    n = re.search(r"bw_([0-9]+)\.shtml$", detail["memo_source"])[1]
    raw = gzip.decompress((root / group / "memo" / sym[:6] / (n+".gz")).read_bytes())
    bounds, _, items = content(raw, sym, day)
    require(bounds[0] <= day <= bounds[1] and old["page"] == detail["memo_sha256"]
            and old["source"] == detail["memo_source"] and old["inputs"][0] == pin(detail)
            and bulletin(sym, day, items) == old["notice"] and old["notice"]["hour_mentions"] > 0,
            "Changed one-hour trading record")
    return dict(source=old["source"], receipt=old["page"], page_day=day, **language(items, day))


def evidence(sym, day, memo, issuer, old):
    policy = regime(sym, day)
    require(issuer["issued"] == memo["page_day"] == old["day"] == day and old["symbol"] == sym
            and not old["notice"]["conflict"] and old["opening_withheld"]
            and issuer["views"]["event"] and issuer["views"]["code"], "Different registered observation")
    details = None
    if not memo["dates"]:
        require((sym, day) == ("000662.SZ", "20120802") and issuer["views"]["historical_name"],
                "No independent dated interval")
        details = HISTORICAL
    if (sym, day) == ("002070.SZ", "20120801"):
        details = NOTED
    if memo["correction"]:
        require((sym, day) == ("000594.SZ", "20120601"), "Unknown simultaneous event")
    state = "concurrent" if memo["correction"] else "dated_memo" if memo["dates"] else "undated_headline"
    hour = dict(start=34200, end=37800, start_seconds=False, end_seconds=False)
    return dict(policy=policy, basis=state, supplemental=details, period=hour, simultaneous=memo["correction"],
                issuer_restart=issuer["views"]["restart"], headline=bool(old["notice"]["headline"]))


def compare_grid(original, receipt, scenario):
    if original is None or receipt is None:
        require(original is receipt is None, "Different grid availability")
        return None
    require(clock([], receipt, original["first"]) == original, "Original activity changed")
    estimate = clock([scenario["period"]], receipt, original["first"])
    return dict(receipt=estimate["receipt"], first=estimate["first"], positive=estimate["positive"],
                before=estimate["before"], conflict=estimate["robust"], inside=len(estimate["interior"]))


def inspect(base):
    doc = load(base / ROOT / "overlay", OVERLAY)
    initial = [r for r in doc["records"] if r["observations"] and not r["periods"]]
    additions = keyed(load(base / ROOT / "edge-times", EXTRA)["records"])
    earlier = keyed(load(base / ROOT / "edge-notices", NOTICES)["records"])
    tables = {group: table(f, proof) for group, f, proof in (("past", PAST, PAST_SHA), ("focus", FOCUS, FOCUS_SHA))}
    terms = []
    for row in initial:
        sym, day = key = row["symbol"], row["day"]
        extra = additions[key]
        require(not extra["periods"] and row["supplement"] == pin(extra) and row["opening_withheld"]
                and not row["historical_delivery_verified"] and row["basis"] == extra["assessment"],
                "Different retrospective support")
        packet = dict(symbol=sym, day=day, slot=row["slot"], basis=row["basis"], parent=pin(row),
                      opening_withheld=True, input_approved=False, scenario=None)
        if row["basis"] in CANDIDATES:
            old = earlier[key]
            group, = [g for g in tables if key in tables[g]]
            detail = tables[group][key]
            require(extra["evidence"] == pin(old) and old["stage"] == row["slot"], "Changed notice evidence")
            issuer = verify_paper(base, sym, day, old, detail)
            memo = verify_memo(base, sym, day, old, group, detail)
            packet.update(memo=memo, issuer=issuer, scenario=evidence(sym, day, memo, issuer, old))
        terms.append(packet)
    require(len(terms) == 28 and sum(r["scenario"] is not None for r in terms) == 22, "Changed open questions")
    first = observations(received(base))
    second = observations(load(base / ALT.name / "checks", OTHER[3]))
    for packet, row in zip(terms, initial, strict=True):
        if packet["scenario"] is None:
            continue
        info = row["observations"]
        key = row["symbol"], row["day"]
        link = packet["scenario"]
        packet.update(grid=info["grid"], daily_equal=info["daily_equal"],
                      primary=compare_grid(info["primary"], first[key], link),
                      alternate=compare_grid(info["alternate"], second.get(key), link))
    return dict(inputs=SOURCES, host="server", records=terms, conditional_only=True, **SAFETY)


def counts(doc):
    output = [r for r in doc["records"] if r["scenario"]]
    grids = [r[k] for r in output for k in ("primary", "alternate") if r[k] is not None]
    return dict(policies=Counter(r["scenario"]["policy"] for r in output),
                dates=Counter(r["scenario"]["basis"] for r in output),
                remaining=Counter(r["basis"] for r in doc["records"] if r["scenario"] is None),
                categories=Counter(r["grid"] for r in output), daily=sum(r["daily_equal"] for r in output),
                labels=Counter(g["first"] for g in grids), earlier=sum(g["before"] for g in grids),
                inside=sum(g["inside"] for g in grids), robust=sum(bool(g["conflict"]) for g in grids))


def report(base=BASE, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Different one-hour assessment")
    if save:
        require(persist(base / ROOT / "conditional-times", doc) == PROOF, "Unverified saved assessment")
    return dict(proof=PROOF, counts=counts(doc), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=BASE)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
