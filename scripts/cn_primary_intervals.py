"""Review archived earlier report periods without assuming an annual query covers quarters."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from scripts.cn_advanced_identity import CATEGORIES, PAIR, include, ordinal, ranges, target_days
from scripts.cn_issuer_directory import catalog, inspect as directory
from scripts.cn_primary_covers import ADVANCED, ORIGINS, covered, reviewed, start
from scripts.cn_public_reports import resolve
from scripts.report_cn_interim_comparisons import CATEGORIES as FORMS, check_entry, norm
from scripts.report_cn_introduction_links import (
    DEFAULT, EVIDENCE, FOLDER, ORIGINS2, OUTPUT, PROOF, SAFETY, load, persist, pin, require, stores,
)
from scripts.report_cn_primary_links import eligible

ACTIVE = "313f931ba5b3f96a29a035dbc8c18e809220b3c6c10661ee01ab3eb948e6fbd5"
OPEN = "1f4cf4e9a64e568aff56cbf135bc0a839739cee3875bdeac4b2ea50317602304"
PAGES = "79c8fca24e21528a5c65401d9c43bd580e702f7df9a716470fc72f41f366d65a"
SCOPE = "ef672abf52ec073bb6f351dbf52f743526388ef06b7cd0d0b0741d95ebe3f2e5"
FURTHER = ("cn-comparative-identity-20261227", "cn-other-directory-20261228",
           "cn-earlier-reports-20261227", "cn-missing-chronology-20261227")
ORIGIN_LIST = tuple(dict.fromkeys((*ORIGINS, ADVANCED, *ORIGINS2, *FURTHER)))


def issues(base):
    first = load(base / FOLDER / "effects", EVIDENCE)
    latest = load(base / FOLDER / "introduced", OUTPUT)
    text = load(base / FOLDER / "introductions", PROOF)
    ids = reviewed(base)["identities"]
    opened = {p: ids[p] for p, entry in first["documents"].items()
              if not entry["routes"]["combined"] and not latest["documents"].get(p, {}).get("resolved")}
    active = {p: v for p, v in opened.items() if text["decisions"][p]["result"] == "name_only"
              and v["status"] == "unmarked"}
    require(len(first["documents"]) == 111 and len(opened) == 57 and len(active) == 19
            and pin(opened) == OPEN and pin(active) == ACTIVE, "Different issuer review")
    for p, item in active.items():
        decision = text["decisions"][p]
        require(decision["compatible"] and decision["word"] == item["company"] and item["company"],
                "Inexact contemporary name")
    return first, latest, text, ids, opened, active


def collect(base, active):
    wanted, orgs = target_days(active)
    days = {k: set(v) for k, v in wanted.items()}
    partial = {k: set(v) for k, v in wanted.items()}
    records, receipts, spans = {k: {} for k in wanted}, {}, []
    for tree in ORIGIN_LIST:
        archive = catalog(base / tree)
        for (code, dates, category), pages in sorted(archive.items()):
            if code not in wanted or category not in (CATEGORIES, PAIR):
                continue
            lo, hi = [s.replace("-", "") for s in dates.split("~")]
            interval = range(ordinal(lo), ordinal(hi)+1)
            if wanted[code].isdisjoint(interval):
                continue
            batch, registry = directory(archive, code, lo, hi, category)
            require(all(v[1] == orgs[code] for v in pages.values()), "Unexpected organization in directory")
            include(records[code], batch, wanted[code])
            partial[code].difference_update(interval)
            if category == CATEGORIES:
                days[code].difference_update(interval)
            spans.append([tree, code, lo, hi, category])
            for k, digest in registry.items():
                require(receipts.setdefault(k, digest) == digest, "Different versions of issuer response")

    def gaps(remaining):
        return [[code, a, b] for code, missing in sorted(remaining.items()) for a, b in ranges(missing)]
    return records, receipts, spans, gaps(days), gaps(partial)


def title(raw):
    """Preserve all nonstandard suffixes and distinguish abbreviated from full reports."""
    clean = norm(raw)
    for month, form in FORMS.items():
        part = re.fullmatch(r"(20\d{2})\u5e74?" + form + r"\u62a5\u544a(\u5168\u6587|\u6b63\u6587|\u6458\u8981)?(.*)", clean)
        if part:
            year, ending, extra = part.groups()
            period = year + month
            role = {None: "full", "\u5168\u6587": "full", "\u6458\u8981": "summary", "\u6b63\u6587": "body"}[ending]
            standard = not extra and role in ({"full", "summary"} if month in {"0630", "1231"} else {"full", "body"})
            return period, role, standard
    raise ValueError("Unclassified report title")


def options(subject, records, quarterly, annual):
    """Inspect even incomplete intervals but keep their findings outside the strict count."""
    periods = defaultdict(list)
    for row in records:
        stamp = check_entry(row[:4], subject["code"])
        require(row[5] == subject["organization"], "Different earlier issuer")
        if not start(subject["day"]) <= stamp < subject["day"]:
            continue
        period, role, standard = title(row[2])
        if not period < stamp or period >= subject["period"]:
            continue
        meta = dict(path=row[1], code=row[0], organization=row[5], kb=row[4], period=period, day=stamp, role=role)
        require(eligible(subject, meta), "Outside the issuer interval")
        periods[period].append((meta, standard))
    result = {}
    for period, pairs in sorted(periods.items()):
        items = sorted((v for v, clean in pairs), key=lambda x: x["path"])
        quarter = period[4:] in {"0331", "0930"}
        roles = [v["role"] for v in items]
        category = "body" if quarter else "summary"
        result[period] = dict(items=items, complete=quarterly if quarter else annual, quarterly=quarter,
                              both=set(roles) == {"full", category}, tied=len(set(roles)) < len(roles),
                              marked=any(not clean for _, clean in pairs))
    return result


def permitted(entry):
    return entry["complete"] and not entry["tied"] and not entry["marked"] and entry["both"]


def inventory(base):
    first, latest, text, ids, opened, active = issues(base)
    history = collect(base, active)
    require(pin(list(history)) == PAGES, "Changed retained interval history")
    records, receipts, spans, gaps, partial = history
    groups, files = {}, {}
    for path, item in active.items():
        group = options(item, records[item["code"]].values(), covered(item, gaps), covered(item, partial))
        groups[path] = group
        for entry in group.values():
            for file in entry["items"]:
                if not entry["marked"] and not entry["tied"]:
                    require(files.setdefault(file["path"], file) == file, "Changed report assignment")
    roots = stores(base)
    local = {p: r[1] for p in files if (r := resolve(p, roots))}
    cases = {}
    for case in latest["cases"]:
        if case["now"]:
            continue
        needed = sorted(set(case["paths"]) & opened.keys())
        require(needed, "No unresolved role")
        cases.setdefault(case["code"], {})[case["cutoff"]] = dict(paths=needed, normal=case["normal"])
    return dict(directory=PAGES, inputs=[EVIDENCE, PROOF, OUTPUT], annual=partial, quarterly=gaps,
                subjects=active, groups=groups, files=files, local=local, cases=cases,
                pages=len(receipts), spans=len(spans), **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = inventory(base)
    require(pin(packet) == SCOPE, "Earlier inventory changed")
    if save:
        persist(base / FOLDER / "intervals", packet)
    return dict(proof=SCOPE, subjects=len(packet["subjects"]), files=len(packet["files"]),
                local=len(packet["local"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
