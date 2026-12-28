"""Reconcile prior and expanded DEI support and explain section losses in the 61 pairs."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
import re

from scripts.capture_sec_periodic_other_issuers import (
    GUARDS, PROOFS, QUEUE, ROOT, DataStore, all_receipts, assess, facts, inventories, measure, pin,
    previous, projection, receipt, require, review, source_list, write_json,
)
from scripts.capture_sec_periodic_one_sided import ROOT as PARTIAL
from scripts.report_sec_periodic_fiscal import (
    FACTS, IX, NAMESPACES, classify_context, decode, expanded, parse,
)
from scripts.report_sec_periodic_receipt_inventory import find
from scripts.report_sec_periodic_sections import normalize


PROOF = "646713852bfc3bce845179a4445a8e7e04aa910e2323c922210c0c349bbe60b0"
BASELINE = "6b28d2301d5d55191b748e8900f113cd1079bb13755ad5d36efa1f76ca1bfdc5"
OLDER = "http://xbrl.sec.gov/dei/2021"
EA = 712515
ENDS = {"03-31": "FY", "06-30": "Q1", "09-30": "Q2", "12-31": "Q3"}


def fiscal_evidence(row, body, native, values):
    """Only the issuer with the two exceptions. Keep its March calendar separate from the hidden facts."""
    require(row["cik"] == EA and values["status"] == "common", "Unexpected fiscal review issuer")
    root, contexts = parse(body)
    checked = {}
    for node in root.iter(IX+"nonNumeric"):
        uri, name = expanded(node, node.get("name"))
        if name not in FACTS and name != "CurrentFiscalYearEndDate":
            continue
        c = node.get("contextRef")
        state, dates = classify_context(contexts.get(c), EA)
        require(state == "duration" and uri in NAMESPACES | {OLDER} and
                dates[1] == row["period"] and not node.get("continuedAt"), "Different filing context")
        raw = normalize("".join(node.itertext()))
        value = raw if name not in FACTS else decode(node, FACTS[name])
        common = dict(context=c, namespace=uri, duration=list(dates), value=value)
        item = checked.setdefault(name, dict(common, hidden=[]))
        require(all(item[k] == v for k, v in common.items()), "Different repeated fiscal fact")
        item["hidden"].append(any(f.tag == IX+"hidden" for f in node.iterancestors()))
    end = date.fromisoformat(row["period"])
    year = end.year + int(end.month > 3)
    quarter = ENDS[row["period"][5:]]
    focus, code = checked["DocumentFiscalYearFocus"], checked["DocumentFiscalPeriodFocus"]
    expected = [str(year-1)+"-04-01", row["period"]]
    require(len(checked) == 7 and len({v["context"] for v in checked.values()}) == 1 and
            checked["CurrentFiscalYearEndDate"]["value"] in ("3/31", "March 31") and
            focus["duration"] == expected and values["year"] == focus["value"] and
            values["quarter"] == code["value"] == quarter and any(focus["hidden"]) and all(code["hidden"]) and
            checked["DocumentPeriodEndDate"]["value"] == row["period"] and
            not any(checked["DocumentPeriodEndDate"]["hidden"]), "Unexpected issuer quarter or context")
    text = normalize(native["text"]).lower()
    label = "fiscal year" if quarter == "FY" else "quarterly period"
    mark = "annual" if quarter == "FY" else "quarterly"
    month = {3: "march", 6: "june", 9: "september", 12: "december"}[end.month]
    cover = f"for the {label} ended {month} {end.day}, {end.year}"
    require(cover in text[:1000] and "\u2611 "+mark+" report pursuant to" in text[:1000]
            and "\u2610 transition report" in text[:1000] and
            not re.search(r"[\u2611\u2612] transition report", text[:1000]),
            "Missing printed period or unchecked report")
    return dict(declared=focus["value"], corresponding=year, matches=focus["value"] == year,
                quarter=quarter, duration=expected, printed=pin(cover), facts=pin(checked), year_occurrences=focus["hidden"],
                original=row["url"], accepted=row["accepted"], namespace=focus["namespace"])


def older_receipts():
    entries, _ = inventories()
    refs = all_receipts(entries)
    original, other = find(entries)
    require(not other and len(original) == 461 and len(refs) == 482, "Prior originals changed")
    stores, examined = {}, {}
    for k, key in sorted(refs.items()):
        folder = original[k][0] if k in original else PARTIAL
        if folder not in stores:
            stores[folder] = DataStore(folder)
        body, ref = receipt(folder, stores[folder], entries[k])
        require(pin(ref) == key, "Receipt changed")
        old = facts(body, entries[k])
        extended = facts(body, entries[k], include_dei_2021=True)
        examined[k] = dict(old=pin(old), extended=pin(extended), state=extended["status"], initial=old["status"])
    return examined


def assess_section(section, navigation):
    return dict(state=section["status"], words=section["words"], linked=navigation["status"],
                headings=section["headings"], candidates=section["candidates"], starts=section["unbounded"],
                title_links=navigation.get("caption_links"), changed_qualifier=section.get("qualified", False),
                unchanged=section.get("unchanged", False), reference=section.get("reference", False))


def explain(original, section, nav):
    info = {t: assess_section(section[t], nav[t]) for t in ("risk", "mdna")}
    text = normalize(original["text"])
    heads = re.findall(r"\bitem\s+1\s*a[\s:.\-\u2013]*risk\s+factors?\b", text, re.I)
    return dict(info, explicit_risk=len(heads), risk_words=len(re.findall(r"\brisk\s+factors?\b", text, re.I)),
                projection=nav["same_projection"])


def pair_evidence(event, documents, refs, store):
    figures, alternate, samples = [], [], []
    for side, k in zip(("current", "earlier"), event["keys"], strict=True):
        row = documents[k]
        raw, ref = receipt(ROOT, store, row)
        require(ref == refs[k] and pin(ref) == event[side]["receipt"] and k == event[side]["input"] == pin(row),
                "Receipt differs from verified pair")
        native = projection(raw, ref)
        section = measure(row, native)
        nav = assess(raw, native["text"], section)
        saved = facts(raw, row)
        amended = facts(raw, row, include_dei_2021=True)
        require(pin([section, nav, saved]) == event[side]["terms"] and section["identity"] == event[side]["identity"]
                and saved["status"] == event[side]["status"], "Changed prior receipt measurements")
        changes = pin(saved) != pin(amended)
        require(not changes or saved["skipped"].get("unsupported_namespace"), "Unexplained change")
        figures.append((event[side], section, nav, saved))
        alternate.append((event[side], section, nav, amended))
        issuer = fiscal_evidence(row, raw, native, amended) if row["cik"] == EA else None
        samples.append(dict(key=k, side=side, changed=changes, old=saved["status"], extended=amended["status"],
                            revised=pin(amended), evidence=issuer, **explain(native, section, nav)))
    a, b = (documents[k] for k in event["keys"])
    before = review(a, b, *figures)
    after = review(a, b, *alternate)
    require(before == event["pair"] and before["details"]["flags"] == after["details"]["flags"],
            "Prior pair changed or new section rules")
    return dict(source=pin(event), form=event["form"], cik=event["cik"], first=event["first"], before=before,
                after=after, samples=samples)


def new_records(progress=False):
    data = previous(ROOT / "verified", PROOFS[4])
    queue = source_list()
    refs = {v["key"]: v["receipt"] for v in data["new"]}
    require(pin(queue) == QUEUE and list(refs) == queue["order"] and len(refs) == 122,
            "Different original ordering")
    store, records = DataStore(ROOT), []
    for item, expected in zip(data["records"], queue["pairs"], strict=True):
        require(all(item[k] == v for k, v in expected.items()), "Reordered documents")
        records.append(pair_evidence(item, queue["docs"], refs, store))
        if progress and (len(records) % 10 == 0 or len(records) <= 2):
            print("checked", len(records), flush=True)
    return records


def by_group(rows):
    def profile(values):
        docs = [d for e in values for d in e["samples"]]
        return dict(pairs=len(values), documents=len(docs), status=Counter(r["after"]["details"]["status"] for r in values),
                    new=sum(d["changed"] for d in docs), sole=sum(r["after"]["same"] for r in values),
                    linked={k: sum(r["after"][k] for r in values) for k in ("mdna", "risk", "both")},
                    risk=Counter(d["risk"]["state"] for d in docs), long=Counter(d["risk"]["linked"] for d in docs
                                 if d["risk"]["state"] == "long"), references=sum(d["risk"]["reference"] for d in docs),
                    qualified=sum(d["risk"]["changed_qualifier"] for d in docs),
                    titles=sum(d["explicit_risk"] > 0 for d in docs),
                    lost_titles=sum(d["explicit_risk"] > 0 and not d["risk"]["headings"] for d in docs),
                    title_missing=sum(d["explicit_risk"] == 0 for d in docs),
                    no_words=sum(d["risk_words"] == 0 for d in docs))
    return {s: profile([r for r in rows if r["form"] == s]) for s in ("10-K", "10-Q")}


def wrap(rows, prior):
    require(prior == BASELINE and len(rows) == 61 and len({s["key"] for r in rows for s in r["samples"]}) == 122,
            "Changed original set")
    affected = [s for r in rows for s in r["samples"] if s["changed"]]
    checked = [s for r in rows for s in r["samples"] if s["evidence"]]
    require(len(checked) == 8 and len(affected) == 1 and affected[0]["evidence"]["namespace"] == OLDER and
            affected[0]["old"] == "missing" and affected[0]["extended"] == "common" and
            affected[0]["evidence"]["duration"] == ["2022-04-01", "2022-12-31"] and
            [v["evidence"]["duration"][-1] for v in checked if not v["evidence"]["matches"]] == ["2023-06-30"],
            "Unreviewed prior-namespace or issuer difference")
    return dict(host="quantitative", inputs=[QUEUE, PROOFS[4], prior], records=rows, existing=482,
                outcomes_examined=False, **GUARDS)


def inspect():
    original = older_receipts()
    require(all(v["old"] == v["extended"] and v["initial"] == v["state"] == "common"
                for v in original.values()), "Existing report treatment changed")
    return wrap(new_records(), pin(original))


def report(*, save=False):
    data = inspect()
    require(pin(data) == PROOF, "Different section or fiscal assignment")
    if save:
        path = ROOT / "coverage" / (PROOF+".json")
        if not path.exists():
            write_json(path, data)
        require(previous(path.parent, PROOF) == data, "Changed filing check")
    return dict(proof=PROOF, counts=by_group(data["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
