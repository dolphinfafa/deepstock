"""Preserve original H2 expressions and separately locate employer and timing words. No identity assignment."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import re

from scripts.report_sec_role_links import (
    ACTIVE, APPOINTMENT, BOARD, EXIT, JOB, OFFICER, OWNER, POST, PRE, PREFIX,
)
from scripts.us_h2_quote_grammar import (
    AREA, BASE, CHECK, DataStore, EARLIER, GUARDS, POSITIONS, ROLES, ROOT, SOURCE, checked_section,
    cohort, inspect as previous, links, load, original_text, persist, pin, require, rules,
)
from scripts.us_h2_quote_positions import CONTINGENCY, NEGATION, edges


EXIT_FIRST = re.compile("(?P<exit>" + EXIT + r")\s+(?:from|as)\s+" + JOB +
                    "(?P<owner>" + OWNER + ")" + PREFIX + "(?P<office>" + OFFICER + ")", re.I)
TITLE_FIRST = re.compile("(?P<office>" + OFFICER + r")\s*,?\s+(?P<exit>" + ACTIVE + ")", re.I)
EMPLOYER = re.compile(r"\b(?:(?:the\s+)?(?:company|registrant)['\u2019]s|our|its|the|his|her)\b", re.I)
GROUP = re.compile(r"\b(?:subsidiar(?:y|ies)|affiliates?)\b", re.I)
AFTER = re.compile(r"\s+(?:of|at|for)\s+(?:(?:the|our|its|a|an)\s+)?"
                   r"(company|registrant|subsidiar(?:y|ies)|affiliates?)\b", re.I)
INTENT = re.compile(r"\b(?:intend(?:s|ed)?|intent(?:ion)?|plans?|planned|expects?|expected)\b", re.I)
SUCCESSION = re.compile(r"\b(?:successors?|succeed(?:ed|s|ing)?|replac(?:es?|ed|ing|ement))\b", re.I)
EFFECT = re.compile(r"\beffective(?:\s+as\s+of|\s+on)?\b", re.I)
DATE = re.compile(r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|"
                  r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?\s+[0-3]?\d\b|"
                  r"\b[0-3]?\d[/-][0-3]?\d[/-](?:20)?\d{2}\b|\b20\d\d-\d\d-\d\d\b", re.I)
PROOF = "a159ff17a5963ec877ee3c1f493597f64577383a514865f274f6a815ab032e57"


def owner(raw):
    if not raw:
        return "unqualified"
    phrase = " ".join(raw.lower().split()).removeprefix("the ")
    if phrase.startswith(("company", "registrant")):
        return phrase.split("'")[0].split("\u2019")[0]
    return {"our": "first_person", "its": "third_person", "the": "article",
            "his": "personal", "her": "personal"}[phrase]


def tense(term):
    value = " ".join(term.lower().split())
    if value.startswith("will "):
        return "future"
    if value.startswith("to "):
        return "infinitive"
    if value in ("resignation", "termination", "departure", "dismissal"):
        return "noun"
    if value.startswith(("is ", "resigns", "steps ")):
        return "present"
    return "past_or_perfect"


def references(text):
    return sorted({owner(m[0]) for m in EMPLOYER.finditer(text)} - {"article", "personal"})


def expressions(text):
    found = []
    for expr, detail in ((PRE, EXIT_FIRST), (POST, TITLE_FIRST)):
        for match in expr.finditer(text):
            parsed = detail.fullmatch(match[0])
            require(parsed is not None, "Unrecognized original syntax")
            role, = [k for k, v in rules.ROLE.items() if v.search(parsed["office"])]
            agency = owner(parsed.groupdict().get("owner"))
            a, b = match.span()
            found.append((role, a, b, a+parsed.start("exit"), agency, tense(parsed["exit"]), expr is POST))
    require([(r, i, j) for r, i, j, *_ in found] == [(r, i, j) for r, i, j, _ in links(text)],
            "Changed direct role or departure boundaries")
    return found


def markers(text, limit):
    selected = text[:limit]
    return dict(negation=bool(NEGATION.search(selected)), contingency=bool(CONTINGENCY.search(selected)),
                intent=bool(INTENT.search(selected)), adjacent=references(text), group=bool(GROUP.search(text)),
                effective=bool(EFFECT.search(text)), effective_date=any(DATE.search(text, m.end())
                    for m in EFFECT.finditer(text)), appointment=bool(APPOINTMENT.search(text)),
                successor=bool(SUCCESSION.search(text)), board=bool(BOARD.search(text)))


def classify(text, group, begin=0, end=None):
    """Attach only the optional modifier captured inside the original direct grammar."""
    end = len(text) if end is None else end
    require(0 <= begin <= end <= len(text), "Unverified quote extent")
    hits = expressions(text[begin:end]) if begin or end != len(text) else group
    data = {k: [] for k in ROLES}
    boundaries = edges(text) if hits else []
    for role, i, j, departure, modifier, syntax, after in hits:
        left, right, term = begin+i, begin+j, begin+departure
        relevant = [(lo, hi) for lo, hi in boundaries if lo < right and hi > left]
        require(relevant, "No segment touches the role")
        lo, hi = relevant[0][0], relevant[-1][1]
        inner_start, inner_end = max(lo, begin), min(hi, end)
        prefix, suffix = text[inner_start:left], text[right:inner_end]
        outside = [text[lo:inner_start], text[inner_end:hi]]
        flags = markers(text[inner_start:inner_end], term-inner_start)
        flags["adjacent"] = sorted(set(references(prefix)) | set(references(suffix)))
        context = markers(text[lo:hi], term-lo)
        tail = AFTER.match(suffix)
        data[role].append(dict(modifier=modifier, syntax=syntax, title_first=after,
            original=(role, left, right, term, modifier, syntax, after) in group,
            following=tail[1].lower() if tail else None, flags=flags,
            outside=sorted({key for segment in outside for key in references(segment)}),
            group_outside=any(GROUP.search(v) for v in outside),
            changed=sorted(k for k in flags if k != "adjacent" and context[k] != flags[k])))
    return data


def question(ref, old, text, group):
    require(ref["location"] == old["location"], "Changed original quotation source")
    result = dict(status=old["status"], location=old["location"])
    if result["status"] != "unique":
        return result
    (label, (begin, end)), = ref["offsets"]
    require(label == "unique" and begin < end, "Invalid quotation offsets")
    direct = classify(text, group, begin, end)
    for key, values in direct.items():
        before = old["offices"][key]
        require(bool(values) == before["literal"] and any(v["original"] for v in values) == before["stable"],
                "Changed exact direct expression")
    return dict(result, offices=direct)


def inspect():
    grammar = load(BASE / AREA / "quote-grammar", CHECK)
    intervals = load(BASE / AREA / "quote-offsets", POSITIONS)
    require(grammar == previous() and grammar["inputs"][:2] == [POSITIONS, EARLIER], "Changed original name links")
    sources, keys = cohort(SOURCE)
    store, observed = DataStore(ROOT), []
    for row, key, loc, old in zip(sources, keys, intervals["records"], grammar["records"], strict=True):
        require(key == loc["filing"] == old["filing"], "Wrong filing key")
        text, _ = original_text(SOURCE, store, row)
        section = checked_section(text, row)
        require(pin([section, text]) == loc["original"], "Changed original document")
        context = {label: (s, expressions(s)) for label, s in (("section", section), ("body", text))}
        reports = {k: classify(*v) for k, v in context.items()}
        context["unverified"] = ("", [])
        answers = [question(raw, prior, *context[raw["location"]])
                   for raw, prior in zip(loc["readings"], old["comparisons"], strict=True)]
        observed.append(dict(filing=key, scope=reports, questions=answers))
    require(len(observed) == 117 and sum(len(r["questions"]) for r in observed) == 228, "Incomplete evidence")
    return dict(host="quantitative", inputs=[CHECK, POSITIONS, EARLIER], records=observed, **GUARDS)


def stats(rows):
    totals = Counter()
    for item in rows:
        totals.update(["expressions", "modifier_"+item["modifier"], "syntax_"+item["syntax"]])
        totals.update(k for k in ("original", "title_first", "group_outside") if item[k])
        totals.update(k for k, v in item["flags"].items() if v)
        totals.update("other_"+v for v in item["flags"]["adjacent"])
        totals.update("outside_"+v for v in item["outside"])
        totals.update("changed_"+v for v in item["changed"])
        if item["following"]:
            totals.update(["following_"+item["following"]])
    return totals


def counts(data):
    rows = data["records"]
    groups = {k: [r["scope"][k] for r in rows] for k in ("section", "body")}
    groups["questions"] = [v["offices"] for r in rows for v in r["questions"] if "offices" in v]
    return {k: {role: dict(items=sum(bool(r[role]) for r in group), flags=stats(
        [entry for r in group for entry in r[role]])) for role in ROLES} for k, group in groups.items()}


def report(*, save=False):
    data = inspect()
    require(pin(data) == PROOF, "Changed employer language")
    if save:
        persist(BASE / AREA / "quote-owner", data)
    return dict(proof=PROOF, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
