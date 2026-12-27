"""Check the dated primary documents without using a supplier value to select a page or column."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_issue_annuals import AREA, annuals
from scripts.cn_primary_issues import FILES, INPUTS, scope
from scripts.cn_prior_text import VERSIONS
from scripts.report_cn_component_catalog import DOCUMENTS
from scripts.report_cn_other_controls import (
    DEFAULT, DIGEST, FOLDER, READINGS, SAFETY, identify, load, panel, persist, pin, require, roster, witness,
)
from scripts.report_cn_other_readings import audit

READING = "f3e3150023a82b577cf92255e1ebf81dbaeca0e01d7fcb2875aba0ba70af5d02"
CASES = "d47103820a84f332cb96f9c0d76cf4c6b0b5131231916cfbfffe7e6d5a6670b3"
EXTRA = "4677b5834e3579a94952710bdd57ef57215f242e3b849a2eb30bfa64eb72a813"
UPSTREAM = [*INPUTS, CASES, EXTRA, READINGS["server"]]
NO_DAY = {"before", "absent", "between", "after"}


def substitute(row, t, alternative):
    """This other evidence can never count as a same-day original."""
    c = row["code"][:6]
    day = row["cutoff"]
    require(t["position"] in NO_DAY and t["period"] < alternative["disclosure"] < day
            and all(v[0] != t["stamp"] for v in t["releases"])
            and [alternative[x] for x in ("code", "period", "vendor", "token")] ==
            [c, t["period"], t["stamp"], t["token"]]
            and [day, "strict"] in alternative["months"] and alternative["citations"] and alternative["reports"],
            "Wrong alternate publication, token or clock")
    return dict(verified=pin(alternative), date=alternative["disclosure"], reason=alternative["reason"],
                reports=alternative["reports"])


def link_alternatives(base, rows):
    extra = load(base / DOCUMENTS / "alternatives", EXTRA)
    entries = {(s["code"], day, s["period"]): s for s in extra["separate"]
               for day, kind in s["months"] if kind == "strict"}
    require(len(entries) == 11, "Missing date alternatives changed")
    for row in rows:
        for t in row["parts"].values():
            if t["position"] in NO_DAY:
                r = entries.pop((row["code"][:6], row["cutoff"], t["period"]))
                t["alternative"] = substitute(row, t, r)
    require(not entries, "Unused alternatives")


def titles(rows, files):
    labels = {}
    for row in rows:
        for item in row["parts"].values():
            for d, title, _, path in item["releases"]:
                require(labels.setdefault(path, title) == title and files[path][2] == d,
                        "Inconsistent title or date on the same document")
    require(labels.keys() == files.keys(), "Missing release title")
    return labels


def combine(item, annual, identity):
    initial = witness(item, identity)
    fields = {}
    notes = set(initial["flags"])

    def add(method, value, location):
        require(DIGEST.fullmatch(value) and type(location) is int and 0 < location <= item["pages"],
                "Invalid signed field or location")
        fields.setdefault(method, []).append([location, value])

    if item["complete"]:
        for entry in item["native"]:
            if entry[2]:
                add("paired", entry[2], entry[0])
        for record in item["table"]["tables"].values():
            add("allocation", record["printed"][0], record["page"])
    if annual:
        require(annual["source"] == item["source"] and annual["text"] == item["text"]
                and annual["complete"] == item["complete"], "Annual and general readings differ on source")
        if item["complete"]:
            require(all(annual[key] == item[key] for key in ("status", "name", "pages")),
                    "Annual and general issuer checks disagree")
            value = annual["field"]["value"]
            if value:
                for p in annual["field"]["pages"]:
                    add("annual", value, p)
        notes.update("annual_" + k for k in annual["field"]["warnings"])
    tokens = {x[1] for v in fields.values() for x in v}
    pages = sorted({x[0] for v in fields.values() for x in v})
    if len(tokens) > 1 or "annual_competing_values" in notes:
        notes.add("dispute")
    if initial["current"]:
        require(initial["current"] in tokens, "Earlier reading absent from field record")
    amount = next(iter(tokens)) if len(tokens) == 1 and "dispute" not in notes else None
    return dict(value=amount, identity=identity, fields=fields, pages=pages, notes=sorted(notes),
                general=pin(item), annual=pin(annual) if annual else None)


def documents(files, labels, general, annual):
    require(files.keys() == labels.keys() == general.keys()
            and annual.keys() == {p for p, (_, period, _, _) in files.items() if period.endswith("1231")},
            "Missing assessed original")
    direct = panel({p: (files[p][0], files[p][2], v) for p, v in general.items()
                    if v["complete"] and labels[p] == "unmarked"})
    docs = {}
    for p, (code, period, day, sha) in sorted(files.items()):
        v = general[p]
        require(v["source"] == sha and p[10:20].replace("-", "") == day and period < day,
                "Changed original report or period")
        status, earlier = identify(v, code, day, direct) if v["complete"] else ("incomplete", [])
        if status == "earlier_name":
            require(earlier and all(files[k][2] < day and files[k][0] == code and labels[k] == "unmarked"
                                    and general[k]["status"] == "direct" for k in earlier),
                    "No direct earlier identity")
        docs[p] = dict(code=code, period=period, day=day, title=labels[p], source=sha,
                       earlier=earlier, **combine(v, annual.get(p), status))
    return docs


def readings(base, *, save=False, progress=False):
    rows, files = scope(base)
    require(pin(rows) == CASES and pin(files) == FILES, "Different unresolved cases")
    link_alternatives(base, rows)
    labels = titles(rows, files)
    past = load(base / FOLDER / "readings", READINGS["server"])
    original = roster(base, "server")
    shared = sorted(files.keys() & original.keys())
    require(past["assignment"] == pin(original) and past["versions"] == VERSIONS and len(shared) == 40
            and all(original[p] == files[p] for p in shared), "Different overlap with earlier readings")
    general = audit(base, "server", files, save=save, progress=progress)
    require(all(general[p] == past["results"][p] for p in shared), "Different earlier fields")
    year = annuals(base, files, save=save, progress=progress)
    docs = documents(files, labels, general, year)
    return dict(inputs=UPSTREAM, versions=VERSIONS, repeated=shared, general=general, annual=year, docs=docs,
                records=rows, **SAFETY)


def report(base=DEFAULT, *, save=False, progress=False):
    record = readings(base, save=save, progress=progress)
    proof = pin(record)
    require(proof == READING, "Changed evidence from the original primary documents")
    if save:
        persist(base / AREA / "readings", record)
    general, annual, documents_read = record["general"], record["annual"], record["docs"]
    return dict(proof=proof, general=pin(general), annual=pin(annual), files=len(general),
                complete=sum(r["complete"] for r in general.values()),
                pages=sum(r.get("pages", 0) for r in general.values()),
                titles=Counter(r["title"] for r in documents_read.values()),
                identities=Counter(r["identity"] for r in documents_read.values()),
                comparable=sum(bool(r["value"]) for r in documents_read.values()),
                repeated=sum(len(r["pages"]) > 1 and bool(r["value"]) for r in documents_read.values()),
                warnings=Counter(x for r in documents_read.values() for x in r["notes"]),
                compared=sum(r["compared"] for r in annual.values()),
                balanced=sum(r["balanced"] for r in annual.values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
