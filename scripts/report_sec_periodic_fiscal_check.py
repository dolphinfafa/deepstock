"""Inspect the issuer calendar and printed dates for all conflicts in the paired fiscal labels."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
import re

from scripts.capture_sec_periodic_pairs import SOURCE, submissions
from scripts.report_sec_periodic_fiscal import (
    DataStore, GUARDS, IX, NAMESPACES, OUTPUT, PROOF as LABELS, classify_context, documents, expanded, frozen, inspect,
    parse, pin, receipt, require, write_json,
)
from scripts.report_sec_periodic_sections import normalize, structural


PROOF = "134ad55edad443fd1e9c800162b4079e8d9b66f48922a3b37f950fd5d93bddbc"
FIELDS = ["CurrentFiscalYearEndDate", "DocumentFiscalPeriodFocus", "DocumentFiscalYearFocus"]
CHANGE = re.compile(r"\b(?:chang(?:e|ed|ing)|transition)\b.{0,40}?\bfiscal year\b|\bfiscal year\b.{0,40}?"
                    r"\b(?:chang(?:e|ed|ing)|transition)\b", re.I)


def printed(text, year):
    text = normalize(text).lower()
    cover = re.findall(r"\bquarterly period ended\s+march 31,\s*(20[0-9]{2})\b", text[:3000])
    current = re.findall(r"\bthree months ended\s+march 31,\s*(20[0-9]{2})\b", text)
    reference = re.findall(r"\b(?:annual report|form 10-k)\b.{0,40}?\byear ended\s+december 31,\s*(20[0-9]{2})\b", text)
    require(cover == [str(year)] and str(year) in current and reference and set(reference) == {str(year-1)},
            "Missing or inconsistent visible period or prior annual link")
    return dict(cover=len(cover), quarter=current.count(str(year)), prior_quarter=current.count(str(year-1)),
                annual=len(reference), change_markers=len(CHANGE.findall(text)), source=pin(text))


def labelled(body, row, source):
    root, contexts = parse(body)
    found = {}
    year = int(row["period"][:4])
    for i, fact in enumerate(root.iter(IX+"nonNumeric")):
        ns, key = expanded(fact, fact.get("name"))
        if key not in FIELDS:
            continue
        context = fact.get("contextRef")
        state, period = classify_context(contexts.get(context), row["cik"])
        require(ns in NAMESPACES and key not in found and state == "duration" and
                period == (str(year)+"-01-01", str(year)+"-03-31") and row["period"] == period[1]
                and not fact.get("continuedAt") and not fact.get("format")
                and any(e.tag == IX+"hidden" for e in fact.iterancestors()), "Different original fiscal facts")
        found[key] = [i, context, normalize("".join(fact.itertext()))]
    require(found.keys() == set(FIELDS) and len({r[1] for r in found.values()}) == 1
            and [found[k][2] for k in FIELDS] == ["--12-31", "Q1", str(source["year"])]
            and source["quarter"] == "Q1" and source["sole"], "Changed quarterly fiscal declaration")
    return dict(hidden=pin(found), positions=[found[k][0] for k in FIELDS], end_year=year, stated_year=source["year"],
                visible=printed(structural(body)["text"], year))


def calendar(history, current, earlier):
    rows = sorted((r for r in history.values() if "2022-01-01" <= r["period"] <= "2024-09-30"),
                  key=lambda r: r["period"])
    pattern = [(str(y)+suffix, f) for y in range(2022, 2025) for suffix, f in
               [("-03-31", "10-Q"), ("-06-30", "10-Q"), ("-09-30", "10-Q"), ("-12-31", "10-K")] if
               (y, suffix) != (2024, "-12-31")]
    require([(r["period"], r["form"]) for r in rows] == pattern and
            all(r["cik"] == current["cik"] and date.fromisoformat(r["period"]) < date.fromisoformat(r["filed"])
                for r in rows) and current == rows[8] and earlier == rows[4], "Different periodic filings")
    return dict(sequence=pin(rows), periods=len(rows), full_years=sum(r["form"] == "10-K" for r in rows),
                filed_before=sum(r["filed"] < current["filed"] for r in rows),
                filed_after=sum(r["filed"] > current["filed"] for r in rows))


def packet(output=OUTPUT):
    data = json.loads((output / "fiscal-periods" / (LABELS+".json")).read_bytes())
    pairs = frozen()
    require(pin(data) == LABELS and len(pairs) == len(data["pairs"]) == 200, "Earlier register changed")
    refs = dict(zip(documents(pairs), data["records"], strict=True))
    store = DataStore(output)
    counts = Counter()
    cases = []
    for pair, previous in zip(pairs, data["pairs"], strict=True):
        require(pin(pair) == previous["source"], "Different original index")
        counts[previous["status"]] += 1
        if previous["status"] != "conflict":
            continue
        current = pair["current"]
        earlier, = pair["candidates"]
        history = submissions(SOURCE, {current["cik"]})[current["cik"]]
        checks = []
        for row in (current, earlier):
            body, ref = receipt(output, store, row)
            retained = refs[row["url"]]
            require(retained == dict(source=pin(ref), form="10-Q", sole=True, **inspect(body, row)),
                    "Different fact, source or entity")
            checks.append(labelled(body, row, retained))
        require(checks[0]["end_year"] == checks[1]["end_year"]+1
                and checks[0]["stated_year"] == checks[1]["stated_year"]+2, "Changed year step")
        cases.append(dict(previous=pin(previous), comparison=checks, calendar=calendar(history, current, earlier)))
    require(counts == {"no_current": 17, "no_pair": 2, "matched": 180, "conflict": 1}, "Different issue count")
    return dict(host="quantitative", source=LABELS, totals=counts, cases=cases, **GUARDS)


def report(output=OUTPUT, *, save=False):
    result = packet(output)
    require(pin(result) == PROOF, "Changed evidence on the earlier report")
    if save:
        path = output / "fiscal-check" / (PROOF+".json")
        if not path.exists():
            write_json(path, result)
        require(json.loads(path.read_bytes()) == result, "Different date or year evidence")
    return dict(proof=PROOF, totals=result["totals"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
