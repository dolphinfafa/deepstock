"""Signed native occurrences, named pages and exact component arithmetic, separate from the historical screen."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import unicodedata

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_contemporary_covers import identify
from scripts.cn_native_components import AREA, ENGINES, GEOMETRY, GOOD, ORIGINAL, iterate, pages, selection
from scripts.report_cn_component_catalog import DOCUMENTS
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_statement_evidence import require

PLAN = "7fbff08a118b03f8b5ae5c2415e8f0decb13e65997d0cbf22690cc71cf95a36b"
READINGS = "235dff9ea2d50963acf68e60cfe35fc32bbe2cd8b6d921b46eb497f80fb8bdfd"
REGISTER = "a367bc8d2dbadd8d1a789230764cbe0d944bd8cfe21485a5a4657e04f93ff75b"
TARGET = re.compile(r"(?<![\d,.\-+])(-?)([1-9]\d{0,2}(?:,\d{3})+|[1-9]\d{3,})\.(\d{2})(?![\d.])", re.ASCII)
PARENT = re.compile(r"\u5f52\u5c5e(?:\u4e8e)?(?:\u4e0a\u5e02\u516c\u53f8|\u6bcd\u516c\u53f8|\u516c\u53f8)(?:\u6240\u6709\u8005|\u666e\u901a\u80a1\u80a1\u4e1c|\u80a1\u4e1c)?(?:\u7684)?(?:\u51c0\u5229\u6da6|\u51c0\u4e8f\u635f)"
                    r"(?:[(](?:\u4e8f\u635f\u4ee5.{0,5}\u53f7\u586b\u5217|\u5143|\u4eba\u6c11\u5e01\u5143)[)])?")
BLOCKED = re.compile(r"\u6263\u9664|\u975e\u7ecf\u5e38|\u6bcd\u516c\u53f8\u5229\u6da6\u8868|\u8c03\u6574\u524d\u540e|\u6a21\u62df|\u4e07\u5143|\u5343\u5143|\u767e\u4e07|\u6bcf\u80a1|\u4e0a\u5e74\u540c\u671f")
Y = re.compile(r"\u5355\u4f4d[:\u4e3a]?(?:[(]?\u4eba\u6c11\u5e01[)]?)?\u5143|[\uff08(](?:\u4eba\u6c11\u5e01)?\u5143[\uff09)]")
HEADS = ("current", "annual", "interim")


def figures(text):
    """Record standalone signed numbers first. The scan has no target amount or fiscal reference."""
    text = unicodedata.normalize("NFKC", text).replace("\u2212", "-")
    for hit in TARGET.finditer(text):
        left, right = text[:hit.start()].rstrip(), text[hit.end():].lstrip()
        if left.endswith(("-", "+", "(", "\u2013", "\u2014", "\u00b1")) or right.startswith(("%", ")", "\u2030")):
            continue
        if re.match(r"(?:[\u5343\u767e\u5341\u4e07\u4ebf]+\u5143|\u5143/\u80a1|\u7f8e\u5143|\u6e2f\u5143|\u65e5\u5143|\u6b27\u5143)", right):
            continue
        prefix = norm(left[-135:])
        matches = list(PARENT.finditer(prefix))
        near = False
        if matches:
            heading = matches[-1]
            after = prefix[heading.end():].strip(":")
            near = not after and not BLOCKED.search(prefix[max(0, heading.start() - 12):heading.end()])
        fen = int(hit[2].replace(",", "") + hit[3]) * (-1 if hit[1] else 1)
        yield fen, hit.start(), bool(near), bool(Y.search(prefix[-54:]))


def read_one(target, data):
    found, values = [], set()
    for key, page in data["pages"].items():
        for value, offset, near, unit in figures(page):
            if amount(value) == target["token"]:
                values.add(value)
                found.append([int(key), offset, near, unit])
    require(len(values) <= 1, "More than one signed figure for one digest")
    intro = [data["pages"].get(str(n), "") for n in (1, 2)]
    cover = identify(intro, target["code"], target["period"])
    return dict(positions=sorted(found), cover=cover, issues=data["issues"]), next(iter(values), None)


def reconcile(target, records, identity):
    readings, amounts, raw, near = {}, set(), [], []
    for mode in ENGINES:
        item, value = read_one(target, records[mode])
        readings[mode] = item
        if value is not None:
            amounts.add(value)
        raw.append({v[0] for v in item["positions"]})
        near.append({v[0] for v in item["positions"] if v[2]})
    require(len(amounts) <= 1, "Readers disagree about the signed value")
    shared = set.intersection(*raw)
    named = shared.intersection(target["named"])
    prior = named.intersection(target["prior"])
    covers = [r["cover"] for r in readings.values()]
    signs = {x["printed"] for x in covers}
    names = {c["legal"] for c in covers}
    contrary = ("other_code" in signs or len(names - {None}) > 1
                or any(c["corrected"] in {"multiple", "other"} for c in covers))
    evidence = dict(source=target["digest"], extracted=identity, readers=readings, cited=sorted(prior),
                    named=sorted(named), common=sorted(shared), adjacent=sorted(set.intersection(*near)),
                    unit_near=sorted(set.intersection(*[{v[0] for v in item["positions"] if v[2] and v[3]}
                                                        for item in readings.values()])),
                    two_codes=signs <= {"label", "cover", "market_row"},
                    exact_caption=all(c["corrected"] == "exact" for c in covers),
                    same_legal=len(names) == 1 and None not in names, contrary=contrary,
                    pages=len(pages(target, records["pdfium"]["total"])), complete=not any(d["issues"]
                                                                                          for d in records.values()))
    return evidence, next(iter(amounts), None) if shared else None


def triple(row, earlier, prior, results, amounts):
    """Require every original fact separately before checking the total in integer fen."""
    control = row["parts"]["current"]["period"]
    older = str(int(control[:4]) - 1)
    require(control[4:] in {"0331", "0630", "0930"} and set(row["parts"]) == set(HEADS), "Wrong components")
    periods = (control, older + "1231", older + control[4:])
    paths, terms = {}, {}
    for role, period in zip(HEADS, periods, strict=True):
        component = row["parts"][role]
        path = earlier["sources"][role]["path"]
        day = component["stamp"]
        require(component["period"] == period < day < row["cut"] and path[10:20].replace("-", "") == day
                and component["releases"] == [[day, "unmarked", component["evidence"], path]],
                "Changed release or duration")
        value = amounts[path]
        if value is not None:
            require(type(value) is int and amount(value) == component["token"], "Different component amount")
            terms[role] = value
        paths[role] = path
    complete = len(terms) == 3
    if complete:
        require(amount(terms["current"] + terms["annual"] - terms["interim"]) == row["signed"],
                "Different three-term signed arithmetic")
    components = [results[p] for p in paths.values()]
    flags = {key: min(len(r[key]) for r in components) for key in ("common", "cited", "named", "adjacent", "unit_near")}
    return dict(code=row["c"], cutoff=row["cut"], paths=paths, original=prior["primary"], annual=prior["annual"],
                columns=prior["columns"], complete=complete, clean=all(r["complete"] for r in components),
                contrary=any(r["contrary"] for r in components), **flags)


def measure(base, cache):
    targets, rows, layers, prior = selection(base)
    require(pin(targets) == PLAN, "Different native page scope")
    publications, verified, amounts = {}, {}, {}
    for path, data, version in iterate(base, cache, targets):
        publications[path] = version
        verified[path], amounts[path] = reconcile(targets[path], data, version)
    require(pin(publications) == READINGS and len(verified) == 2069, "Changed native file readings")
    use = [triple(r, a, b, verified, amounts) for r, a, b in zip(rows, layers, prior, strict=True)]
    return dict(plan=PLAN, receipts=READINGS, geometry=GEOMETRY, original=ORIGINAL, records=verified,
                cases=use, holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)


def count_cases(group):
    return dict(months=len(group), signed=sum(r["complete"] for r in group),
                clean=sum(r["clean"] for r in group), opposing=sum(r["contrary"] for r in group),
                fields={k: [sum(r[k] >= n for r in group) for n in (1, 2)]
                        for k in ("common", "cited", "named", "adjacent", "unit_near")},
                second_check=sum(r["cited"] >= 2 and r["clean"] and not r["contrary"] for r in group))


def summary(packet):
    papers = list(packet["records"].values())
    cases = packet["cases"]
    groups = {"complete_scope": cases, "primary": [r for r in cases if r["original"] in GOOD],
              "stricter": [r for r in cases if r["original"] in GOOD and r["columns"]],
              "annual_supplement": [r for r in cases if r["original"] not in GOOD and r["annual"] in GOOD],
              "other": [r for r in cases if r["annual"] not in GOOD]}
    return dict(proof=pin(packet), files=len(papers), pages=sum(r["pages"] for r in papers),
                engines={k: Counter(min(2, len({p[0] for p in r["readers"][k]["positions"]}))
                                    for r in papers) for k in ENGINES},
                common={k: Counter(min(2, len(r[k])) for r in papers)
                        for k in ("common", "cited", "named", "adjacent", "unit_near")},
                introductions={k: sum(r[k] for r in papers)
                               for k in ("exact_caption", "two_codes", "same_legal", "contrary", "complete")},
                cases={k: count_cases(v) for k, v in groups.items()}, holdout_locked=True, outcomes_examined=False,
                input_changes=0, strategy_input_approved=False)


def report(base, cache, save=False):
    data = measure(base, cache)
    result = summary(data)
    require(result["proof"] == REGISTER, "Changed native terms, dates or evidence")
    if save:
        persist(base / DOCUMENTS / AREA, data)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
