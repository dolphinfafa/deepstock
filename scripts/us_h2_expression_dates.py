"""Separate explicit date syntax from contingent succession in the frozen departure wording."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
import json
import re

from scripts.report_sec_departure_context import submission
from scripts.us_h2_literal_context import RECEIPTS, STUDY, all_files, displayed
from scripts.us_h2_quote_owner import (
    APPOINTMENT, AREA, BASE, DataStore, EFFECT, GUARDS, INTENT, POSITIONS, PROOF as OWNER, ROLES, ROOT, SOURCE,
    SUCCESSION, checked_section, cohort, edges, expressions, inspect as previous, load, original_text, persist, pin,
    require,
)


PROOF = "e049e3a3f7a9be505bfb45835a9684a253e8f819ec55c137904a366ac1ddf21c"
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
MENTIONS = re.compile(
    r"\b(?:(?P<name>jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|"
    r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?\s+(?P<day>\d{1,2})"
    r"(?:st|nd|rd|th)?(?:(?:\s*,\s*|\s+)(?P<yyyy>\d{4}))?"
    r"|(?P<iso>\d{4}-\d\d-\d\d)|(?P<a>\d{1,2})(?P<sep>[-/])(?P<b>\d{1,2})(?P=sep)(?P<year>\d{4}|\d\d)"
    r"|(?P<bare>(?:19|20)\d\d))\b", re.I | re.ASCII)
APPOINT = re.compile(r"\b(?:appointment|selection|hiring|election|appoint(?:ed|ing)?|elected)\b", re.I)
DEPEND = re.compile(r"\b(?:upon|subject\s+to|conditional\s+on|once|if|when|pending|until)\b", re.I)
IMMEDIATE = re.compile(r"\bimmediate(?:ly)?\b", re.I)
PERIOD = re.compile(r"\b(?:fiscal\s+(?:quarter|year)|year\s+ended|quarter\s+ended)\b", re.I)
LIMIT = re.compile(r"\b(?:prior\s+to|before|by|no\s+later\s+than|after|at\s+least)\s*$", re.I)
EFFECT_END = re.compile(r"\beffective(?:\s+(?:as\s+of|on))?[\s,]*$", re.I)
ON_END = re.compile(r"[\s,]*(?:on|as\s+of)\s+", re.I)


def parse(match):
    """Never supply a year or choose a regional interpretation of an ambiguous date."""
    if match["bare"]:
        return "year_only", None
    try:
        if match["iso"]:
            return "valid", date.fromisoformat(match["iso"])
        if match["name"]:
            m, d = MONTHS.index(match["name"][:3].lower())+1, int(match["day"])
            if not match["yyyy"]:
                date(2000, m, d)
                return "year_missing", None
            return "valid", date(int(match["yyyy"]), m, d)
        if len(match["year"]) == 2:
            return "short_year", None
        year = int(match["year"])
        a, b = int(match["a"]), int(match["b"])
        candidates = set()
        for m, d in ((a, b), (b, a)):
            try:
                candidates.add(date(year, m, d))
            except ValueError:
                pass
        if len(candidates) == 2:
            return "ambiguous", None
        if candidates:
            return "valid", candidates.pop()
    except ValueError:
        pass
    return "invalid", None


def relation(value, anchor):
    return "before" if value < anchor else "after" if value > anchor else "on"


def attachment(segment, match, start, stop):
    if match.end() <= start:
        return "preceding"
    if match.start() < stop:
        return "overlap"
    between = segment[stop:match.start()]
    if PERIOD.search(between):
        return "fiscal_reference"
    if LIMIT.search(between):
        return "time_limit"
    if APPOINT.search(between) or SUCCESSION.search(between) or APPOINTMENT.search(between):
        return "succession_context"
    if DEPEND.search(between):
        return "conditional"
    if EFFECT_END.search(between):
        return "after_effective"
    if ON_END.fullmatch(between):
        return "after_role_on"
    return "other_following"


def describe(segment, start, stop, filed, report):
    require(0 <= start < stop <= len(segment), "Invalid direct expression")
    mentions, explicit, close = [], [], set()
    for match in MENTIONS.finditer(segment):
        quality, value = parse(match)
        kind = attachment(segment, match, start, stop)
        item = dict(quality=quality, kind=kind, after_marker=bool(EFFECT.search(segment, stop, match.start())))
        if value is not None:
            item.update(filed=relation(value, filed), report=relation(value, report))
            explicit.append(value)
            if kind in ("after_effective", "after_role_on"):
                close.add(value)
        mentions.append(item)
    tail = segment[stop:]
    info = dict(mentions=mentions, multiple=len(mentions) > 1, distinct=len(set(explicit)) > 1,
                effective=bool(EFFECT.search(tail)), immediate=bool(IMMEDIATE.search(tail)),
                condition=bool(DEPEND.search(tail)), successor=bool(SUCCESSION.search(tail)),
                appointment=bool(APPOINT.search(tail) or APPOINTMENT.search(tail)),
                intent=bool(INTENT.search(segment[:start])), attached=bool(close), competing=len(close) > 1)
    return info, close


def scope(text, anchors, begin=0, end=None, *, prior=None):
    end = len(text) if end is None else end
    require(0 <= begin <= end <= len(text), "Invalid quote boundaries")
    group = expressions(text[begin:end])
    bounds = edges(text) if group else []
    output = {k: [] for k in ROLES}
    dates = {k: [] for k in ROLES}
    for role, i, j, _, _, syntax, _ in group:
        left, right = begin+i, begin+j
        chosen = [(a, b) for a, b in bounds if a < right and b > left]
        require(chosen, "No clause touching the original expression")
        a, b = chosen[0][0], chosen[-1][1]
        lo, hi = max(a, begin), min(b, end)
        info, attached = describe(text[lo:hi], left-lo, right-lo, *anchors)
        full, other = describe(text[a:b], left-a, right-a, *anchors)
        info.update(syntax=syntax, cut=lo != a or hi != b, extended_changed=info != full or other != attached)
        output[role].append(info)
        dates[role].append(attached)
    if prior is not None:
        for key, rows in output.items():
            require([v["syntax"] for v in rows] == [v["syntax"] for v in prior[key]], "Changed expression sequence")
    return output, dates


def attach(target, answers, exhibits):
    for role, observed in target.items():
        other = [d for doc in exhibits for d in doc[role]]
        for row, own in zip(observed, answers[role], strict=True):
            possibilities = {v for group in other for v in group}
            row["same_office"] = bool(other)
            row["both_dated"] = bool(own and possibilities)
            row["common"] = bool(own & possibilities)
            row["conflict"] = bool(own and possibilities and own != possibilities)
    return target


def inspect():
    old = load(BASE / AREA / "quote-owner", OWNER)
    require(old == previous(), "Changed wording reference")
    clips = load(BASE / AREA / "quote-offsets", POSITIONS)
    record = load(BASE / AREA / "exhibit-language", STUDY)
    ledger, files = all_files()
    require(pin(ledger) == RECEIPTS, "Changed exhibit receipts")
    group = defaultdict(dict)
    for html, item in files:
        i, key = item["request"]["i"], item["evidence"]
        require(key not in group[i], "Repeated exhibit")
        group[i][key] = displayed(html)
    originals, keys = cohort(SOURCE)
    store = DataStore(ROOT)
    rows = []
    unique = zip(originals, keys, clips["records"], old["records"], record["records"], strict=True)
    for i, (row, key, clip, prior, exhibit) in enumerate(unique):
        require(key == clip["filing"] == prior["filing"] == exhibit["filing"]
                and group[i].keys() == exhibit["attachments"].keys(), "Changed filing or exhibit")
        sub = submission(SOURCE, int(row["cik"]), row["accession"])
        require(sub[:2] == [row["primary_document"], row["filing_date"]], "Changed original filing")
        anchors = date.fromisoformat(sub[1]), date.fromisoformat(sub[3])
        text, _ = original_text(SOURCE, store, row)
        section = checked_section(text, row)
        require(pin([section, text]) == clip["original"], "Different original filing")
        support = [scope(group[i][k], anchors) for k in sorted(group[i])]
        attachment_dates = [d for _, d in support]
        docs = dict(section=section, body=text)
        checks = {k: attach(*scope(v, anchors, prior=prior["scope"][k]), attachment_dates) for k, v in docs.items()}
        answers = []
        for q, previous_item in zip(clip["readings"], prior["questions"], strict=True):
            loc = previous_item["location"]
            require(q["location"] == loc, "Changed quotation location")
            answer = dict(location=loc, status=previous_item["status"])
            if answer["status"] == "unique":
                (resolved, (begin, end)), = q["offsets"]
                require(resolved == "unique" and loc in docs and begin < end, "Wrong quotation boundaries")
                results = scope(docs[loc], anchors, begin, end, prior=previous_item["offices"])
                answer["offices"] = attach(*results, attachment_dates)
            answers.append(answer)
        rows.append(dict(filing=key, source=pin(sub), chronology=relation(anchors[1], anchors[0]),
                         scope=checks, exhibits=[v for v, _ in support], questions=answers))
    require(len(rows) == 117 and len(files) == sum(len(r["exhibits"]) for r in rows) == 67
            and sum(len(r["questions"]) for r in rows) == 228, "Changed evidence scope")
    return dict(host="quantitative", inputs=[OWNER, POSITIONS, STUDY, RECEIPTS], records=rows, **GUARDS)


def stats(values):
    counts = Counter()
    for v in values:
        counts.update(["expressions", v["syntax"]])
        counts.update(k for k, flag in v.items() if flag is True)
        for m in v["mentions"]:
            counts.update(["mentions", m["kind"], m["quality"]])
            counts["after_effective_marker"] += m["after_marker"]
            if "filed" in m:
                counts.update([m["kind"]+"_filed_"+m["filed"], m["kind"]+"_report_"+m["report"]])
                counts["clock_difference"] += m["filed"] != m["report"]
    return counts


def counts(data):
    rows = data["records"]
    groups = {k: [r["scope"][k] for r in rows] for k in ("section", "body")}
    groups["questions"] = [v["offices"] for r in rows for v in r["questions"] if "offices" in v]
    groups["exhibits"] = [v for r in rows for v in r["exhibits"]]
    return {k: {role: stats([r for v in items for r in v[role]]) for role in ROLES} for k, items in groups.items()}


def report(*, save=False):
    data = inspect()
    require(pin(data) == PROOF, "Changed calendar or expression timing")
    if save:
        persist(BASE / AREA / "quote-dates", data)
    return dict(proof=PROOF, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
