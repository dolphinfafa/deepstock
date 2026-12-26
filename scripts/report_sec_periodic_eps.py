"""Compare consolidated EPS contexts in retained original and subsequent SEC primary documents."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal
import json
import re

from deepstock.data.store import DataStore, write_json
from scripts.capture_sec_periodic_pairs import OUTPUT, documents, frozen, manifest, pin, receipt
from scripts.report_sec_periodic_coverage import read_tables, timing
from scripts.report_sec_periodic_sections import RECEIPTS, SECTIONS
from scripts.report_sec_source_pilot import require

IX = "{http://www.xbrl.org/2013/inlineXBRL}"
XB = "{http://www.xbrl.org/2003/instance}"
NIL = "{http://www.w3.org/2001/XMLSchema-instance}nil"
USD = ("http://www.xbrl.org/2003/iso4217", "USD")
SHARES = (XB[1:-1], "shares")
GAAP = {"http://fasb.org/us-gaap/" + s for s in ("2021-01-31", "2022", "2023", "2024")}
SCHEME = "http://www.sec.gov/CIK"
CONCEPTS = {"EarningsPerShareDiluted": "diluted", "EarningsPerShareBasic": "basic"}
KINDS = tuple(CONCEPTS.values())
REGISTRY = "http://www.xbrl.org/inlineXBRL/transformation/"
EARLY = {REGISTRY + v for v in ("2011-07-31", "2015-02-26")}
RECENT = {REGISTRY + v for v in ("2020-02-12", "2022-02-16")}
CHECKS = "57ffdfcc56a131a59afc1d4503e35af37df7292cb23a5b52cf7bdf4bf8501328"


def expanded(node, value):
    prefix, sep, local = (value or "").strip().partition(":")
    return (node.nsmap.get(prefix), local) if sep else (node.nsmap.get(None), prefix)


def per_share(unit):
    """Require the full quotient and both namespace bindings. The unit id is arbitrary."""
    if unit is None or len(unit) != 1 or unit[0].tag != XB + "divide":
        return False
    children = unit[0]
    if [r.tag for r in children] != [XB + "unitNumerator", XB + "unitDenominator"]:
        return False
    return all(len(r) == 1 and r[0].tag == XB + "measure" and len(r[0]) == 0
               and expanded(r[0], r[0].text) == qname for r, qname in zip(children, (USD, SHARES), strict=True))


def classify_context(node, cik):
    if node is None:
        return "missing_context", None
    ids = node.findall(XB + "entity/" + XB + "identifier")
    if (len(ids) != 1 or ids[0].get("scheme") != SCHEME or not re.fullmatch(r"[0-9]{1,10}", ids[0].text or "")
            or int(ids[0].text) != cik):
        return "other_entity", None
    if node.find(".//" + XB + "segment") is not None or node.find(XB + "scenario") is not None:
        return "dimension", None
    if ([r.tag for r in node] != [XB + "entity", XB + "period"] or len(node[0]) != 1
            or [r.tag for r in node[1]] != [XB + "startDate", XB + "endDate"]):
        return "not_duration", None
    start, end = (d.text.strip() for d in node[1])
    require(all(date.fromisoformat(d).isoformat() == d for d in (start, end)) and start <= end,
            "Invalid SEC duration")
    return "duration", (start, end)


def valid_term(form, start, end):
    require(form in ("10-K", "10-Q"), "Unknown SEC fiscal period")
    days = (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
    return (350 <= days <= 380) if form == "10-K" else (76 <= days <= 105)


def number(fact):
    """A strict subset of Inline XBRL 1.1 and known numeric transformations."""
    if fact.get(NIL, "false") not in ("false", "0"):
        return "nil", None
    if fact.get("target") or fact.get("tupleRef") or fact.get("continuedAt"):
        return "outside_instance", None
    if (len(fact) and (len(fact) != 1 or fact[0].tag != IX + "nonFraction"
                       or (fact.text or "").strip() or (fact[0].tail or "").strip())):
        return "unsupported_content", None
    if len(fact) and any(fact.get(k) != fact[0].get(k) for k in ("unitRef", "format", "scale")):
        return "nested_mismatch", None
    decimals, scale, sign = fact.get("decimals", ""), fact.get("scale", "0"), fact.get("sign")
    if (not re.fullmatch(r"INF|-?[0-9]{1,2}", decimals) or fact.get("precision") is not None
            or not re.fullmatch(r"-?[0-9]{1,2}", scale) or sign not in (None, "-")):
        return "unsupported_attributes", None
    raw = "".join(fact.itertext()).strip()
    ns, name = expanded(fact, fact.get("format"))
    if name == "fixed-zero" and ns in RECENT:
        raw = "0"
    elif fact.get("format") is not None:
        if not ((ns in RECENT and name == "num-dot-decimal") or (ns in EARLY and name == "numdotdecimal")):
            return "unsupported_format", None
        if re.fullmatch(r"[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?", raw):
            raw = raw.replace(",", "")
    if len(raw) > 24 or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?|\.[0-9]+", raw):
        return "unsupported_value", None
    value = Decimal(raw).scaleb(int(scale))
    if sign == "-":
        value = -value
    return "parsed", format(value.normalize(), "f")


def unique(tree, kind):
    found = tree.findall(".//" + XB + kind)
    table = {n.get("id"): n for n in found}
    require(len(found) == len(table) and all(table), "Ambiguous SEC XBRL reference")
    return table


def scan(body, row):
    """Resolve original XML namespaces without loading any external resource."""
    from lxml import etree

    parser = etree.XMLParser(no_network=True, resolve_entities=False, load_dtd=False, recover=False,
                             remove_comments=True)
    root = etree.fromstring(body.encode("utf-8"), parser)
    require(not root.getroottree().docinfo.doctype, "Unexpected DTD in SEC filing")
    contexts = unique(root, "context")
    units = unique(root, "unit")
    records = []
    for i, node in enumerate(root.iter(IX + "nonFraction"), 1):
        ns, name = expanded(node, node.get("name"))
        if name not in CONCEPTS:
            continue
        ref = node.get("contextRef")
        state, period = classify_context(contexts.get(ref), row["cik"])
        value = None
        if ns not in GAAP:
            state = "taxonomy"
        elif state == "duration":
            if not per_share(units.get(node.get("unitRef"))):
                state = "wrong_unit"
            else:
                state, value = number(node)
        records.append(dict(i=i, concept=CONCEPTS[name], state=state, signed=value, start=period[0] if period else None,
                            end=period[1] if period else None, context=ref, id=node.get("id"), namespace=ns,
                            decimals=node.get("decimals"), unit=node.get("unitRef"), format=node.get("format"),
                            scale=node.get("scale"), hidden=any(p.tag == IX + "hidden" for p in node.iterancestors())))
    return records


def select(facts, kind, form, end):
    """Require agreement across the entire reported period. Never prefer a later row."""
    pool = [r for r in facts if r["concept"] == kind and r["end"] == end and r["state"] != "taxonomy"]
    rows = [r for r in pool if valid_term(form, r["start"], end)]
    periods = {r["start"] for r in rows}
    values = {r["signed"] for r in rows if r["state"] == "parsed"}
    if not rows:
        state = "duration_only" if pool else "missing"
    elif len(periods) > 1:
        state = "different_starts"
    elif any(r["state"] != "parsed" for r in rows):
        state = "incomplete"
    elif len(values) != 1:
        state = "conflicting_values"
    elif all(r["hidden"] for r in rows):
        state = "hidden_only"
    else:
        state = "unique"
    return dict(state=state, end=end, start=next(iter(periods)) if len(periods) == 1 else None,
                signed=next(iter(values)) if state == "unique" else None, selected=len(rows),
                others=len(pool) - len(rows), precisions=sorted({r["decimals"] or "" for r in rows}))


def compare(earlier, later):
    if earlier["state"] != "unique":
        return "earlier_" + earlier["state"]
    if later["state"] != "unique":
        return "comparison_" + later["state"]
    if any(earlier[k] != later[k] for k in ("start", "end")):
        return "different_period"
    return "same" if earlier["signed"] == later["signed"] else "different"


def examine(pair, event, parsed, sections):
    row = pair["current"]
    require(pair["index"] == int(event["index"]) and pair["session"] == event["session"], "Wrong results event")
    if row is None:
        return dict(index=pair["index"], form=None)
    eligible = timing(datetime.fromisoformat(row["accepted"]), date.fromisoformat(row["filed"]),
                      date.fromisoformat(pair["session"]), datetime.fromisoformat(event["results_accepted_utc"]))[0]
    before = pair["candidates"][0] if len(pair["candidates"]) == 1 else None
    scope = [row, before] if before else [row]
    require(all(x["cik"] == row["cik"] and x["form"] == row["form"] == sections[x["url"]]["form"]
                and sections[x["url"]]["identity"] in ("single", "multiple_registrants") for x in scope),
            "Issuer, period or form mismatch")
    result = dict(index=pair["index"], form=row["form"], possible=eligible.endswith("_possible"),
                  paired=bool(before), single=sections[row["url"]]["identity"] == "single",
                  all_single=all(sections[x["url"]]["identity"] == "single" for x in scope))
    for kind in KINDS:
        current = select(parsed[row["url"]], kind, row["form"], row["period"])
        item = dict(current=current)
        if before:
            prior = select(parsed[before["url"]], kind, row["form"], before["period"])
            copy = select(parsed[row["url"]], kind, row["form"], before["period"])
            item.update(prior=prior, copy=copy, comparison=compare(prior, copy))
        result[kind] = item
    return result


def aggregate(rows):
    paired = [r for r in rows if r["paired"]]
    result = dict(events=len(rows), pairs=len(paired), sole=sum(r["single"] for r in rows),
                  sole_pairs=sum(r["all_single"] for r in paired))
    for kind in KINDS:
        def current(r):
            return r[kind]["current"]["state"] == "unique"

        def both(r):
            return current(r) and r[kind]["prior"]["state"] == "unique"

        def triple(r):
            return current(r) and r[kind]["comparison"] in ("same", "different")

        result[kind] = dict(current=Counter(r[kind]["current"]["state"] for r in rows),
                            current_single=sum(current(r) and r["single"] for r in rows),
                            duplicates=sum(current(r) and r[kind]["current"]["selected"] > 1 for r in rows),
                            prior=Counter(r[kind]["prior"]["state"] for r in paired),
                            copy=Counter(r[kind]["copy"]["state"] for r in paired),
                            comparison=Counter(r[kind]["comparison"] for r in paired),
                            current_and_prior=sum(map(both, paired)),
                            current_and_prior_single=sum(both(r) and r["all_single"] for r in paired),
                            all_three=sum(map(triple, paired)),
                            all_three_single=sum(triple(r) and r["all_single"] for r in paired),
                            all_three_changed=sum(triple(r) and r[kind]["comparison"] == "different" for r in paired))
    return result


def packet(output, progress):
    pairs = frozen()
    sections = json.loads((output / "section-index" / (SECTIONS + ".json")).read_bytes())
    require(pin(sections) == SECTIONS, "Changed retained issuer readings")
    store = DataStore(output)
    parsed, refs = {}, {}
    for i, (url, row) in enumerate(documents(pairs).items(), 1):
        body, ref = receipt(output, store, row)
        require(datetime.fromisoformat(ref["observed_at"]) > datetime.fromisoformat(row["accepted"]),
                "Receipt precedes acceptance")
        refs[url], parsed[url] = ref, scan(body, row)
        if progress and i % 100 == 0:
            print(json.dumps(dict(verified=i)), flush=True)
    saved = manifest(refs)
    require(saved == json.loads((output / "verified.json").read_bytes()) and saved["receipts_sha256"] == RECEIPTS
            and parsed.keys() == sections.keys() and len(parsed) == 364, "Changed primary SEC evidence")
    _, matches = read_tables()
    rows = [examine(p, m, parsed, sections) for p, m in zip(pairs, matches, strict=True)]
    return dict(terms=parsed, events=rows, filings=RECEIPTS, sections=SECTIONS, strategy_input_approved=False,
                historical_delivery_verified=False, holdout_locked=True, orders_authorized=False)


def summarize(data):
    rows = [r for r in data["events"] if r["form"]]
    possible = [r for r in rows if r["possible"]]
    require(len(data["events"]) == 200 and len(rows) == 183 and len(possible) == 40
            and sum(r["paired"] for r in rows) == 181, "Wrong SEC timing population")
    terms = [t for part in data["terms"].values() for t in part]
    groups = {}
    for name, selected in (("matched", rows), ("original_clock", possible)):
        for form in ("10-K", "10-Q"):
            groups[name + "_" + form] = aggregate([r for r in selected if r["form"] == form])
    return dict(checks=pin(data), documents=len(data["terms"]), events=len(data["events"]), unmatched=17,
                terms=Counter(t["state"] for t in terms), hidden_terms=sum(t["hidden"] for t in terms),
                groups=groups, holdout_locked=True, strategy_input_approved=False, trials_run=0,
                historical_delivery_verified=False, orders_authorized=False)


def report(output=OUTPUT, *, save=False, progress=False):
    data = packet(output, progress)
    result = summarize(data)
    require(result["checks"] == CHECKS, "Unverified original and comparative EPS readings")
    if save:
        path = output / "periodic-eps" / (CHECKS + ".json")
        if not path.exists():
            write_json(path, data)
        require(json.loads(path.read_bytes()) == data, "Different retained SEC amount evidence")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save", action="store_true")
    opts = p.parse_args()
    print(json.dumps(report(save=opts.save), sort_keys=True))
