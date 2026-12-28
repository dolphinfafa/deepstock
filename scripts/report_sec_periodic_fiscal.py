"""Verify the declared fiscal labels of the retained SEC document pairs. Offline source evidence only."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime
import json
import re

from deepstock.data.store import DataStore, write_json
from scripts.capture_sec_periodic_pairs import OUTPUT, SELECTION, documents, frozen, manifest, pin, receipt
from scripts.report_sec_navigation import NAVIGATION
from scripts.report_sec_periodic_eps import EARLY, IX, NIL, RECENT, classify_context, expanded, unique
from scripts.report_sec_periodic_sections import RECEIPTS, SECTIONS, pair_flags, parse_period
from scripts.report_sec_source_pilot import require


FACTS = {"DocumentFiscalYearFocus": "year", "DocumentFiscalPeriodFocus": "quarter",
         "DocumentType": "form", "DocumentPeriodEndDate": "end", "EntityCentralIndexKey": "issuer",
         "AmendmentFlag": "amendment"}


def parse(body):
    from lxml import etree

    parser = etree.XMLParser(no_network=True, resolve_entities=False, load_dtd=False, recover=False,
                             remove_comments=True)
    root = etree.fromstring(body.encode("utf-8"), parser)
    require(not root.getroottree().docinfo.doctype, "Unexpected DTD in SEC filing")
    return root, unique(root, "context")


NAMESPACES = {"http://xbrl.sec.gov/dei/"+s for s in ("2021q4", "2022", "2023", "2024")}
GUARDS = dict(holdout_locked=True, historical_delivery_verified=False, strategy_input_approved=False,
              similarity_computed=False, trials_run=0, orders_authorized=False)
PROOF = "403e8ea617c66cf5bc9f65c024a18c22b7712fa244275d5bd5cd42e367b8064d"


def decode(node, key):
    if node.get(NIL) is not None or node.get("continuedAt") or node.get("escape") or node.find(".//"+IX+"exclude") is not None:
        return None
    text = " ".join("".join(node.itertext()).split())
    qualified = node.get("format")
    ns, fmt = expanded(node, qualified) if qualified else (None, None)
    if key == "amendment":
        if qualified:
            if (ns in RECENT and fmt == "fixed-false") or (ns in EARLY and fmt == "booleanfalse"):
                return "false"
            return None
        return text if text in ("false", "true") else None
    if key == "end":
        if qualified and not ((ns in RECENT and fmt in ("date-monthname-day-year-en", "date-month-day-year"))
                              or (ns in EARLY and fmt == "datemonthdayyearen")):
            return None
        try:
            return parse_period(text)
        except (ValueError, OverflowError):
            return None
    if qualified:
        return None
    if key == "issuer":
        return int(text) if re.fullmatch(r"[0-9]{1,10}", text) else None
    if key == "year":
        return int(text) if re.fullmatch(r"[0-9]{4}", text) else None
    return text or None


def decide(values, row, periods):
    if set(values) != set(FACTS.values()):
        return "missing"
    if any(None in v for v in values.values()):
        return "unreadable"
    if any(len(v) != 1 for v in values.values()):
        return "competing"
    expected = dict(form=row["form"], issuer=row["cik"], end=row["period"], amendment="false")
    if any(values[k] != {v} for k, v in expected.items()):
        return "identity_or_amendment"
    if not (values["quarter"] <= ({"FY"} if row["form"] == "10-K" else {"Q1", "Q2", "Q3"})):
        return "designation"
    if len(periods) != 1:
        return "duration"
    return "common"


def inspect(body, row, *, include_dei_2021=False):
    """Keep historical replays fixed and allow the dated 2021 DEI taxonomy for separate checks."""
    require(type(include_dei_2021) is bool, "Explicit taxonomy choice required")
    supported = NAMESPACES | {"http://xbrl.sec.gov/dei/2021"} if include_dei_2021 else NAMESPACES
    root, contexts = parse(body)
    readings = defaultdict(set)
    kept, dropped, periods, hidden = Counter(), Counter(), {}, Counter()
    marks, other = [], []
    for node in root.iter(IX+"nonNumeric"):
        namespace, name = expanded(node, node.get("name"))
        if name not in FACTS:
            continue
        key = FACTS[name]
        context = node.get("contextRef")
        state, period = classify_context(contexts.get(context), row["cik"])
        if namespace not in supported:
            state = "unsupported_namespace"
        elif state == "duration" and period[1] != row["period"]:
            state = "other_end"
        mark = [namespace, key, context, state, node.get("id")]
        if state != "duration":
            dropped[state] += 1
            other.append(mark)
            continue
        periods[context] = period
        kept[key] += 1
        if any(parent.tag == IX+"hidden" for parent in node.iterancestors()):
            hidden[key] += 1
        value = decode(node, key)
        readings[key].add(value)
        marks.append([*mark, value])
    status = decide(readings, row, periods)
    result = dict(status=status, retained=kept, skipped=dropped, hidden=hidden, contexts=len(periods),
                  original=pin(marks), other=pin(other), repeated=sum(kept.values())-len(kept))
    if status == "common":
        year, = readings["year"]
        designation, = readings["quarter"]
        start, end = next(iter(periods.values()))
        result.update(year=year, quarter=designation, calendar_difference=year-int(end[:4]),
                      days=(date.fromisoformat(end)-date.fromisoformat(start)).days+1)
    return result


def compare(first, second, a, b):
    gap = (date.fromisoformat(first["period"])-date.fromisoformat(second["period"])).days
    require(350 <= gap <= 380 and first["cik"] == second["cik"] and first["form"] == second["form"]
            and first["filed"] > second["filed"]
            and datetime.fromisoformat(first["accepted"]) > datetime.fromisoformat(second["accepted"]),
            "Different original pair")
    result = dict(gap=gap, status="unresolved")
    if a["status"] == b["status"] == "common":
        aligned = a["quarter"] == b["quarter"] and a["year"] == b["year"]+1
        result.update(status="matched" if aligned else "conflict", same_period=a["quarter"] == b["quarter"],
                      year_step=a["year"]-b["year"], length_step=a["days"]-b["days"],
                      calendar_difference=bool(a["calendar_difference"] or b["calendar_difference"]))
    return result


def pairs_table(pairs, facts, index, nav):
    out = []
    for event in pairs:
        current = event["current"]
        if not current or not event["candidates"]:
            out.append(dict(source=pin(event), status="no_pair" if current else "no_current"))
            continue
        prior, = event["candidates"]
        a, b = current["url"], prior["url"]
        require(index[a]["form"] == index[b]["form"] == current["form"], "Different source form")
        matches = compare(current, prior, facts[a], facts[b])
        flags = pair_flags(index[a], index[b])
        for k in ("mdna", "risk"):
            flags[k+"_linked"] = bool(flags[k+"_long"] and all(nav[t][k]["status"] == "both" for t in (a, b)))
        flags["both_linked"] = flags["mdna_linked"] and flags["risk_linked"]
        out.append(dict(source=pin(event), form=current["form"], flags=flags, **matches))
    return out


def packet(output=OUTPUT, *, progress=False):
    pairs = frozen()
    sections = json.loads((output / "section-index" / (SECTIONS+".json")).read_bytes())
    nav = json.loads((output / "navigation" / (NAVIGATION+".json")).read_bytes())
    require(pin(pairs) == SELECTION and pin(sections) == SECTIONS and pin(nav) == NAVIGATION,
            "Original selection, boundaries or navigation changed")
    store = DataStore(output)
    facts, refs = {}, {}
    for i, (url, row) in enumerate(documents(pairs).items(), 1):
        body, ref = receipt(output, store, row)
        require(datetime.fromisoformat(ref["observed_at"]) > datetime.fromisoformat(row["accepted"]),
                "Unverified acquisition")
        facts[url] = dict(source=pin(ref), form=row["form"], sole=sections[url]["identity"] == "single",
                          **inspect(body, row))
        refs[url] = ref
        if progress and i % 50 == 0:
            print("verified", i, flush=True)
    versions = manifest(refs)
    require(versions == json.loads((output / "verified.json").read_bytes()) and versions["receipts_sha256"] == RECEIPTS
            and len(pairs) == 200 and len(facts) == 364 and facts.keys() == sections.keys() == nav.keys(),
            "Changed receipt or documents")
    table = pairs_table(pairs, facts, sections, nav)
    require(sum("flags" in row for row in table) == 181, "Different pair population")
    return dict(inputs=[SELECTION, RECEIPTS, SECTIONS, NAVIGATION], host="quantitative",
                records=list(facts.values()), pairs=table, **GUARDS)


def counts(data):
    items = data["records"]
    series = data["pairs"]
    result = dict(originals=Counter(r["status"] for r in items), pairs=Counter(r["status"] for r in series),
                  multiple=sum(not r["sole"] for r in items), omitted=Counter(), hidden=Counter(),
                  repeated=Counter(r["repeated"] for r in items), terms=Counter(), forms={})
    for record in items:
        result["omitted"].update(record["skipped"])
        result["hidden"].update(record["hidden"])
        result["terms"].update(record["retained"])
    for form in ("10-K", "10-Q"):
        docs = [r for r in items if r["form"] == form and r["status"] == "common"]
        pairs = [r for r in series if r.get("form") == form and r["status"] == "matched"]
        sets = {"all": pairs, "same_length": [r for r in pairs if not r["length_step"]],
                "seven_day_difference": [r for r in pairs if abs(r["length_step"]) == 7]}
        result["forms"][form] = dict(fiscal=Counter(r["quarter"] for r in docs),
            calendar=Counter(r["calendar_difference"] for r in docs), gap=Counter(r["gap"] for r in pairs),
            length=Counter(r["length_step"] for r in pairs), different_year=sum(r["calendar_difference"] for r in pairs),
            sections={n: {key: sum(r["flags"][key] for r in group) for key in
                      ("pair", "sole_registrant", "mdna_long", "risk_long", "both_long", "both_long_sole",
                       "mdna_linked", "risk_linked", "both_linked")} for n, group in sets.items()})
    return result


def report(output=OUTPUT, *, save=False):
    result = packet(output)
    require(pin(result) == PROOF, "Unverified fiscal facts or section comparison")
    if save:
        path = output / "fiscal-periods" / (PROOF+".json")
        if not path.exists():
            write_json(path, result)
        require(json.loads(path.read_bytes()) == result, "Different retained fiscal evidence")
    return dict(proof=PROOF, counts=counts(result), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
