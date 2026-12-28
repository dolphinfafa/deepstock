"""Verify the annual sections that a previously frozen quarterly risk citation actually identifies."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json

from scripts.capture_sec_periodic_risk_annuals import (
    CITATIONS, GUARDS, OUTPUT, PROOFS, QUEUE, ROOT, DataStore, documents, frozen, pin, receipt, require, source_list,
    structural, write_json,
)
from scripts.report_sec_navigation import assess
from scripts.report_sec_periodic_fiscal import PROOF as FISCAL, inspect as designation
from scripts.report_sec_periodic_sections import measure


ANNUALS = PROOFS[3]
PROOF = "d2d4a0061dd1ed0b697aeed744482e6532184237c10d81072c17ebc95fe1cc85"


def previous(folder, key):
    value = json.loads((folder / (key+".json")).read_bytes())
    require(pin(value) == key, "Different quarterly or annual source")
    return value


def read(row, record):
    base = OUTPUT if record["original"] else ROOT
    body, ref = receipt(base, DataStore(base), row)
    require(ref == record["receipt"] and pin(row) == record["selection"]
            and row["form"] == "10-K" and datetime.fromisoformat(ref["observed_at"]) >
            datetime.fromisoformat(row["accepted"]), "Changed source body or observation")
    parsed = structural(body)
    facts, text = parsed["facts"], parsed["text"]
    sections = measure(row, parsed)
    require(pin(facts) == record["facts"] and pin(text) == record["projection"]
            and record["identity"] == sections["identity"] and sections["identity"] in ("single", "multiple_registrants"),
            "Changed earlier annual identity or body")
    nav = assess(body, text, sections)
    stated = designation(body, row)
    return dict(source=pin(record), fiscal=stated, identity=sections["identity"], normalized=sections["normalized_sha256"],
                risk=sections["risk"], navigation=nav["risk"], same=nav["same_projection"],
                boundaries=pin(sections), mapping=pin(nav))


def timing(q, report, detail, qlabel):
    require(q["cik"] == report["cik"] and q["form"] == "10-Q" and report["form"] == "10-K"
            and q["period"] > report["period"] and q["filed"] > report["filed"]
            and datetime.fromisoformat(q["accepted"]) > datetime.fromisoformat(report["accepted"]),
            "Not a prior annual for this registrant")
    annual = detail["fiscal"]
    readable = annual["status"] == "common" and annual["quarter"] == "FY"
    valid = readable and qlabel["status"] == "common" and qlabel["year"] == annual["year"]+1
    return dict(annual=report["url"], gap=(date.fromisoformat(q["period"])-date.fromisoformat(report["period"])).days,
                fiscal=readable, matching=valid, quarter=pin(q), designation=pin(qlabel), detail=pin(detail))


def compare(rows, docs, readings, prior):
    a, b = rows
    require(a["cik"] == b["cik"] and a["accession"] != b["accession"] and a["filed"] > b["filed"]
            and datetime.fromisoformat(a["accepted"]) > datetime.fromisoformat(b["accepted"])
            and [r["annual"] for r in readings] == [a["url"], b["url"]], "Different annual pair or event order")
    gap = (date.fromisoformat(a["period"])-date.fromisoformat(b["period"])).days
    fiscal = all(t["fiscal"] for t in readings) and docs[0]["fiscal"]["year"] == docs[1]["fiscal"]["year"]+1
    bounded = all(r["risk"]["words"] is not None for r in docs)
    long = bounded and all(r["risk"]["status"] == "long" for r in docs)
    single = all(r["identity"] == "single" for r in docs)
    mapped = all(r["same"] and r["navigation"]["status"] == "both" for r in docs)
    dates = 350 <= gap <= 380 and fiscal and prior["matched"] and all(t["matching"] for t in readings)
    annual = dates and long and single and mapped
    quarter = prior["both_linked"] and prior["both_sole"]
    return dict(gap=gap, periodic=350 <= gap <= 380, fiscal=fiscal, dates=dates, bounded=bounded, long=long,
                single=single, mapped=mapped, long_single=long and single, long_mapped=long and single and mapped,
                annual=annual, quarter=quarter, combined=annual and quarter,
                unqualified=annual and quarter and not prior["qualified"])


def events(pairs, queue, cited, annuals, signed):
    results = []
    for event, row, old in zip(pairs, queue["events"], cited["pairs"], strict=True):
        require(row["index"] == event["index"] and row["previous"] == pin(old) and old["source"] == pin(event)
                and row["status"] == old["status"], "Different event assignments")
        obs = dict(index=event["index"], source=pin(row), status=row["status"])
        if row["status"] != "quarterly":
            require(row["annuals"] == [], "Unexpected quarterly reference")
            results.append(obs)
            continue
        prev, = event["candidates"]
        qurls = [event["current"]["url"], prev["url"]]
        refs = [signed.get(k) for k in qurls]
        targets = [r["annual"] if r else None for r in refs]
        require(row["annuals"] == targets and old["both"] == all(refs) and old["one"] == (refs.count(None) == 1),
                "Conflicting earlier reference assignment")
        flags = {key: old[key] for key in ("qualified", "unchanged", "one", "both", "none", "risk_long", "matched",
                                           "both_linked", "both_sole")}
        extra = {}
        if all(refs):
            extra = compare([queue["annuals"][k] for k in targets], [annuals[k] for k in targets], refs, old)
        results.append(dict(obs, **flags, **extra))
    return results


def inspect(*, progress=False):
    queue = source_list()
    verified = previous(ROOT / "verified", ANNUALS)
    cited = previous(OUTPUT / "risk-references", CITATIONS)
    labels = previous(OUTPUT / "fiscal-periods", FISCAL)
    require(pin(queue) == QUEUE and verified["links"] == queue["linked"]
            and verified["records"].keys() == queue["annuals"].keys() and verified["events"] == queue["events"],
            "Different annual coverage")
    pairs = frozen()
    reports = documents(pairs)
    details = {}
    for url, row in sorted(queue["annuals"].items()):
        details[url] = read(row, verified["records"][url])
        if progress and len(details) % 10 == 0:
            print("checked", len(details), flush=True)
    facts = dict(zip(reports, labels["records"], strict=True))
    signed = {}
    for url, linked in queue["linked"].items():
        signed[url] = timing(reports[url], queue["annuals"][linked], details[linked], facts[url])
    reviewed = events(pairs, queue, cited, details, signed)
    require(len(details) == 106 and len(signed) == 122 and len(reviewed) == 200 and
            sum(r["status"] == "quarterly" for r in reviewed) == 131 and sum(r.get("both", False) for r in reviewed) == 56,
            "Changed original periodic coverage")
    return dict(host="quantitative", inputs=[ANNUALS, QUEUE, CITATIONS, FISCAL], records=details, links=signed,
                events=reviewed, **GUARDS)


def counts(data):
    docs = list(data["records"].values())
    signed = list(data["links"].values())
    events = [e for e in data["events"] if e["status"] == "quarterly"]
    result = dict(identities=Counter(r["identity"] for r in docs), fiscal=Counter(r["fiscal"]["status"] for r in docs),
                  section=Counter(r["risk"]["status"] for r in docs),
                  navigation=Counter(r["navigation"]["status"] for r in docs),
                  normalized=sum(r["same"] for r in docs),
                  conflicts=sum(not r["matching"] for r in signed), links=len(signed),
                  lags=[min(r["gap"] for r in signed), max(r["gap"] for r in signed)],
                  gaps=Counter(r["gap"] for r in events if r["both"]))
    groups = {}
    for key in ("all", "unchanged", "qualified", "both_linked", "both_sole", "risk_long"):
        cases = [r for r in events if key == "all" or r[key]]
        labels = ("both", "one", "none", "periodic", "fiscal", "dates", "bounded", "long", "single", "mapped",
                  "long_single", "long_mapped", "annual", "quarter", "combined", "unqualified")
        groups[key] = dict(total=len(cases), **{k: sum(bool(r.get(k)) for r in cases) for k in labels})
    return dict(annuals=result, pairs=groups)


def report(*, save=False):
    data = inspect()
    require(pin(data) == PROOF, "Annual risk text inventory changed")
    if save:
        path = ROOT / "section-audit" / (PROOF+".json")
        if not path.exists():
            write_json(path, data)
        require(previous(path.parent, PROOF) == data, "Changed verification")
    return dict(proof=PROOF, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
