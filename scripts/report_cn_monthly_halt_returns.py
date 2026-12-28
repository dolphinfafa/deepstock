"""Reconcile continuation notices with the observed suspension and resumption sessions."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import re

from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_monthly_halt_continuations import (
    BASE, CHOSEN, DOCS, HELD, NEW, PLAN, PROOF as DIRECTORY, QUERIES, RETURNS, ROOT, SAFETY, SOURCE, TIMES,
    documents, load, persist, pin, require, resolve, selection, subset,
)
from scripts.report_cn_listing_gaps import SESSION_SHA, pinned_sessions
from scripts.report_cn_listing_readings import available
from scripts.report_cn_monthly_halt_edge_notices import EVIDENCE
from scripts.report_cn_monthly_halt_edge_times import BOOK, REGISTER, keyed, observations
from scripts.report_cn_monthly_minute_gaps import DIAGNOSTIC, match, packet, received, selected, ticks


LOCAL = "ff3f0e993faf2b4cfd55f25c1dfa782d8d765805a3aaafb9bd251c0694226b29"
PROOF = "6420c83ab3ebffd2b46da8b686f95ec3740ef54ca0c04e53e89cb9f8586219fb"
WORDS = re.compile("\u505c\u724c|\u590d\u724c|\u6682\u505c\u4ea4\u6613|\u6062\u590d\u4ea4\u6613|10:30|\u5341\u65f6\u4e09\u5341")
MORNING = "2013\u5e744\u67081\u65e5\u4e0a\u5348\u5373\u65f6\u505c\u724c"
RESUME = "\u5f53\u65e5\u4e0a\u534810:30\u590d\u724c"
CLAUSES = {
    "60811577": ("other_reference", 1, ["\u80a1\u6743\u8f6c\u8ba9\u6846\u67b6\u534f\u8bae\u66a8\u516c\u53f8\u80a1\u7968\u590d\u724c\u516c\u544a"]),
    "60950844": ("resumption_only", 2, [RESUME]),
    "61057863": ("earlier_start", 1, ["2012\u5e745\u670829\u65e5\u8d77\u505c\u724c"]),
    "61353388": ("earlier_return", 1, ["7\u670830\u65e5\u5f00\u5e02\u8d77\u590d\u724c"]),
    "61359014": ("resumption_only", 2, [RESUME]),
    "61364469": ("earlier_return", 1, ["7\u670830\u65e5\u5f00\u5e02\u8d77\u590d\u724c"]),
    "61876093": ("afternoon", 1, ["2012\u5e7412\u67085\u65e5\u4e0b\u5348\u8d77\u505c\u724c"]),
    "61897932": ("continued", 1, ["2012\u5e7412\u670812\u65e5\u5f00\u5e02\u8d77\u7ee7\u7eed\u505c\u724c"]),
    "61924872": ("dated_return", 1, ["2012\u5e7412\u67085\u65e5\u8d77\u505c\u724c", "2012\u5e7412\u670819\u65e5\u8d77\u590d\u724c"]),
    "62311183": ("morning", 1, [MORNING, "\u9884\u8ba1\u4e8e2013\u5e744\u670810\u65e5\u4e0a\u5348\u5f00\u5e02\u8d77\u590d\u724c"]),
    "62312419": ("start_only", 1, ["2013\u5e744\u67081\u65e5\u4e0b\u53481\u70b9\u8d77\u505c\u724c"]),
    "62340439": ("postponed", 1, [MORNING, "\u9884\u8ba1\u4e0d\u665a\u4e8e2013\u5e744\u670817\u65e5\u4e0a\u5348\u5f00\u5e02\u8d77\u590d\u724c"]),
    "62370305": ("postponed", 1, [MORNING, "\u9884\u8ba1\u4e0d\u665a\u4e8e2013\u5e744\u670824\u65e5\u4e0a\u5348\u5f00\u5e02\u8d77\u590d\u724c"]),
    "62403115": ("open_return", 1, [MORNING, "2013\u5e744\u670823\u65e5\u5f00\u5e02\u8d77\u590d\u724c"]),
    "62912835": ("start_only", 1, ["2013\u5e748\u67086\u65e513:00\u8d77\u505c\u724c", "\u9884\u8ba1\u4e0d\u8fdf\u4e8e2013\u5e748\u670813\u65e5"]),
    "62924725": ("open_return", 1, ["2013\u5e748\u67086\u65e513:00\u8d77\u505c\u724c", "2013\u5e748\u670812\u65e5\u5f00\u5e02\u8d77\u590d\u724c"]),
}
# Types refer only to the four dated, individually reviewed cases.
SPANS = {
    "000033": ("afternoon", "date", ["61876093", "61897932", "61924872"]),
    "002260": ("morning", "open", ["62311183", "62340439", "62370305", "62403115"]),
    "600086": ("13:00", "daily_only", ["62312419"]),
    "002089": ("13:00", "open", ["62912835", "62924725"]),
}


def checked(identifier, code, layers):
    require(set(layers) == {"pdfium", "pypdf"} and all(layers.values()), "Missing document layer")
    numbers = [code in "".join(layers[k]) for k in ("pdfium", "pypdf")]
    counts = [sum(len(WORDS.findall(p)) for p in layers[k]) for k in ("pdfium", "pypdf")]
    if identifier not in CLAUSES:
        require(not any(counts), "Review additional clock phrase")
        return dict(category="no_term", printed=numbers, counts=counts)
    label, page, terms = CLAUSES[identifier]
    require(all(numbers) and all(1 <= page <= len(pages) and all(v in pages[page-1] for v in terms)
                                 for pages in layers.values()), "Missing dated issuer statement")
    return dict(category=label, printed=numbers, counts=counts, page=page, terms=pin(terms))


def inspect_docs(base, cache, quantitative):
    group = subset(load(base / ROOT / "inventory", DIRECTORY))
    folder = base / (ROOT if quantitative else EVIDENCE.name)
    ledger = documents(base) if quantitative else {}
    require(not quantitative or pin(ledger) == DOCS, "Different supplementary documents")
    prior, proof = {}, {}
    for path, row in sorted(group.items()):
        n = Path(path).stem
        if (n in NEW) != quantitative:
            continue
        pdf, version = resolve(path, [folder])
        if quantitative:
            require(version == ledger[path][0], "Wrong additional PDF")
        else:
            prior[path] = [folder.name, version]
        layers, reading = available(pdf, version, cache)
        require(reading["complete"], "Incomplete announcement")
        proof[n] = dict(code=row[0], day=row[6], original=version, pages=reading["pages"],
                        reading=pin(reading), file=pin(row), **checked(n, row[0], layers))
    require((quantitative and proof.keys() == NEW) or (not quantitative and pin(prior) == HELD),
            "Different issuer receipts")
    return dict(host="quantitative" if quantitative else "server", inputs=[DIRECTORY, CHOSEN, DOCS if quantitative else HELD],
                records=proof, **SAFETY)


def sequence(symbol, start, stop, days, read):
    span = days[days.index(start):days.index(stop)+1]
    require(len(span) > 2 and span[0] == start and span[-1] == stop and span == sorted(set(span)),
            "Incorrect return date")
    output = []
    for day in span:
        events = [r for r in read(day, "suspend_d") if r["ts_code"] == symbol]
        quote = sum(r["ts_code"] == symbol for r in read(day, "daily"))
        flag = "R" if day == stop else "S"
        require(len(events) == 1 and events[0]["suspend_type"] == flag and not events[0].get("suspend_timing")
                and quote == int(day == start or day == stop), "Different daily history")
        output.append(dict(day=day, flag=flag, quoted=bool(quote), source=pin(events)))
    return output


def evidence(symbol, start, stop, reports):
    state, returned, ids = SPANS[symbol[:6]]
    records = [reports[i] for i in ids]
    require(all(r["code"] == symbol[:6] and all(r["printed"]) for r in records) and
            all(start <= r["day"] <= stop for r in records), "Other issuer or time")
    if returned == "open":
        require(records[-1]["category"] == "open_return", "Projected date is not an actual announcement")
    elif returned == "date":
        require(records[-1]["category"] == "dated_return", "Missing return date")
    else:
        require(returned == "daily_only" and records[-1]["category"] == "start_only", "Unknown return type")
    return dict(start=state, announced=returned, details=[pin(v) for v in records], documents=ids,
                precise=state == "13:00" and returned == "open")


def activity(key, raw, minute, diagnostic, book):
    quantity = raw["daily_shares"]
    point = match(diagnostic, minute, key[0], quantity)
    stamps = ticks(minute["positive"])
    require(point["category"] == book["grid"] and book["first"] == stamps[0] and book["daily_equal"]
            and point["equal"] == book["minute_daily"] and stamps[-1] == minute["last"],
            "Unverified activity source or volume")
    late = [t for t in stamps if t >= 780]
    total = pin([key[0], key[1], int(Decimal(quantity))])
    last = diagnostic["variants"]["last"]
    require((minute["total"] == total) == point["equal"] and len(last) == 2,
            "Missing subtraction test or changed volume")
    return dict(first=stamps[0], last=stamps[-1], last_morning=max(v for v in stamps if v < 780),
                afternoon=late, daily_equal=book["daily_equal"], volume_equal=point["equal"],
                all_but_last_equal=last[0] == total, receipt=pin(minute), check=pin(diagnostic), grid=book["grid"])


def inspect(base, cache):
    plan = selection(base)
    require(pin(plan) == PLAN and pin(plan["queries"]) == QUERIES, "Changed observation list")
    retained = inspect_docs(base, cache, False)
    other = load(base / ROOT / "readings", LOCAL)
    reports = {**retained["records"], **other["records"]}
    require(other["host"] == "quantitative" and other["inputs"] == [DIRECTORY, CHOSEN, DOCS] and
            len(reports) == 42 and {k for k, r in reports.items() if r["category"] != "no_term"} == CLAUSES.keys(),
            "Incomplete document coverage")
    old = keyed(load(base / SOURCE / "edge-times", TIMES)["records"])
    book = keyed(load(base / BOOK / "dates", REGISTER)["records"])
    _, days, _, read = pinned_sessions(base / DEFAULT.name)
    prior, _, _ = selected(base)
    minutes, details = observations(received(base)), observations(packet(base))
    records = []
    for (code, d), stop in sorted(RETURNS.items()):
        symbol, = [s for s, t in old if t == d and s[:6] == code]
        k = symbol, d
        require(not old[k]["periods"] and old[k]["opening_withheld"] and
                old[k]["primary"]["receipt"] == pin(minutes[k]), "Dated observation changed")
        history = sequence(symbol, d, stop, days, read)
        period = evidence(symbol, d, stop, reports)
        volume = activity(k, prior[k], minutes[k], details[k], book[k])
        records.append(dict(symbol=symbol, day=d, stop=stop, clock=period, sequence=history,
                            activity=volume, earlier=pin(old[k]), opening_withheld=True))
    return dict(host="server", inputs=[PLAN, QUERIES, DIRECTORY, pin(retained), LOCAL, TIMES, REGISTER,
                SESSION_SHA, DIAGNOSTIC], records=records, reports=reports, **SAFETY)


def counts(doc):
    papers = list(doc["reports"].values())
    return dict(pages=sum(r["pages"] for r in papers), documents=len(papers),
                readings=Counter(r["category"] for r in papers),
                records=[dict(symbol=r["symbol"], day=r["day"], return_day=r["stop"],
                              intermediate=len(r["sequence"])-2, time=r["clock"]["announced"],
                              precise=r["clock"]["precise"], late=r["activity"]["afternoon"],
                              volume=r["activity"]["volume_equal"]) for r in doc["records"]])


def report(base=BASE, *, host, cache, save=False):
    require(host in ("server", "quantitative"), "Unknown host")
    quant = host == "quantitative"
    doc = inspect_docs(base, cache, True) if quant else inspect(base, cache)
    require(pin(doc) == (LOCAL if quant else PROOF), "Different disclosure check")
    if save:
        persist(base / ROOT / ("readings" if quant else "returns"), doc)
    result = dict(additional=len(doc["records"])) if quant else counts(doc)
    return dict(proof=pin(doc), counts=result, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--host", choices=("server", "quantitative"), required=True)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
