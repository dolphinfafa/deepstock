"""Reconcile paired fiscal share blocks while preserving corrections and partial readings."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from scripts.cn_paired_fiscal_borders import (
    AREAS, DEFAULT, ENGINES, POSITION, PUBLICATIONS, REPURCHASE, ROOT, SAFETY, load, outlines, persist,
    pin, require, stores, targets,
)
from scripts.cn_paired_table_readings import CONFIRMED, ROOT as PREVIOUS, interpret, norm
from scripts.cn_preceding_share_releases import BUCKET, ISSUERS, PIN as RELEASES, stamp


FISCAL = "9fbde4f38501d49c18798a8bf13b17f489db7c7b729a5140652ba1e2b07efe43"


def repair_label(views):
    """Concatenate the two sides of the interrupted domestic label only. Never concatenate quantities."""
    result = []
    for rows in views:
        left, blank, right = rows[12:15]
        require(len(rows) == 19 and all(len(v) == 10 for v in rows) and left[0] == "1\u3001\u4eba\u6c11\u5e01\u666e\u901a"
                and not any(blank) and right[0] == "\u80a1" and not any(right[1:])
                and rows[15][0].startswith("2\u3001\u5883\u5185\u4e0a\u5e02"), "Ambiguous split domestic label")
        result.append(rows[:12] + [[left[0]+right[0], *left[1:]]] + rows[15:])
    return result


def identity(number, record, data):
    path, doc, _ = record
    value = doc["period"]
    year = value[:4]
    terms = [year + "\u5e74\u534a\u5e74\u5ea6\u62a5\u544a"] if value.endswith("0630") else [year + "\u5e74\u5e74\u5ea6\u62a5\u544a", year + "\u5e74\u5ea6\u62a5\u544a"]
    info = []
    for engine in ENGINES:
        pages = data["pages"][engine]
        lead = norm("".join(pages[:6]))
        table = norm("".join(pages[n-1] for n, _, _ in AREAS[number]))
        info.append(dict(code=bool(re.search(r"(?<![0-9])" + doc["code"] + r"(?![0-9])", lead)),
                         period=any(t in lead for t in terms),
                         unit="\u5355\u4f4d:\u80a1" in table and not re.search(r"\u5355\u4f4d:[\u767e\u5343\u4e07\u4ebf]\u80a1", table)))
    require(Path(path).stem == number and path[10:20].replace("-", "") == doc["day"]
            and doc["day"] > value, "Wrong publication or balance date")
    return {k: all(r[k] for r in info) for k in info[0]}


def reference(number, code, side, key, amount):
    require(number in AREAS and code.isdigit() and len(code) == 6 and side in ("opening", "closing")
            and key in (*ISSUERS, "account") and type(amount) is int and amount >= 0, "Unknown share reference")
    prefix = [POSITION, code, number, side, key]
    return [pin([*prefix, "exact", amount]), pin([*prefix, BUCKET, amount//BUCKET])]


def claims(number, code, states):
    readings = {}
    for side, row in zip(("opening", "closing"), states, strict=True):
        require(row["issued"] == row["open"] + row["limited"] and row["issued"] > 0, "Unbalanced share structure")
        readings[side] = {k: reference(number, code, side, k, row[k]) for k in ISSUERS}
        if "account" in row:
            require(0 <= row["account"] <= row["open"], "Missing unrestricted account")
            readings[side]["account"] = reference(number, code, side, "account", row["account"])
    return readings


def equal(a, b):
    return [k for k in ISSUERS if a[k] == b[k]]


def verify(base):
    records = targets(base)
    controls = load(base / ROOT / "fiscal-grid", POSITION)["records"]
    releases = load(base / ROOT / "releases", RELEASES)["comparisons"]
    earlier = load(base / PREVIOUS / "endpoints", CONFIRMED)["records"]
    roots, facts, readings, checks = stores(base), {}, {}, {}
    for number, entry in sorted(records.items()):
        if number == REPURCHASE:
            continue
        _, doc, _ = entry
        measurement, pair, data = outlines(base, number, entry, roots)
        require(measurement == controls[number], "Unverified physical observations")
        printed = identity(number, entry, data)
        raw, _ = interpret(pair)
        if number == "1206727453":
            require(raw == "row" and AREAS[number][1][1] == 0, "Changed split label")
            pair = repair_label(pair)
        stage, result = interpret(pair)
        same = all("".join(a) == "".join(b) for a, b in zip(*pair, strict=True))
        facts[number] = dict(code=doc["code"], day=doc["day"], period=doc["period"], printed=printed,
                             original=doc["standard"], initial=raw, stage=stage, flat=same)
        if not result:
            continue
        info, opening, closing = result
        code = doc["code"]
        full = all(printed.values()) and doc["standard"] and info["both_endpoints"]
        facts[number].update(table=info, complete=full)
        if all(opening[k] is not None and closing[k] is not None for k in ISSUERS) and all(
                info[s]["sums"] for s in ("opening", "closing")):
            readings[number] = (opening, closing)
            facts[number]["claims"] = claims(number, code, readings[number])
    require(set(facts) == set(AREAS)-{REPURCHASE}, "Changed fiscal selection")
    checks["successive"] = {a+"/"+b: equal(readings[a][1], readings[b][0])
                            for a, b in (("60593752", "61400062"), ("60872720", "62196740"),
                                         ("1205938923", "1206516163"), ("1205938923", "1207648475"),
                                         ("1205953433", "1206727453"), ("1205953433", "1207408953"))}
    checks["same_interim"] = facts["1206516163"]["table"]["readings"] == facts["1207048422"]["table"]["readings"]
    updated, = [v for p, v in earlier.items() if Path(p).stem == "62355706"]
    old = facts["62196740"]
    closing = readings["62196740"][1]
    revised = releases["002357"]["observed"]
    checks["update"] = dict(same_cells=old["table"]["readings"] == updated["table"]["readings"],
                            same_closing=[k for k in ISSUERS if stamp("62115627", "previous_"+k, closing[k]) == revised[k]])
    return dict(host="quantitative", sources=[POSITION, CONFIRMED, RELEASES], records=facts, checks=checks,
                **SAFETY), readings


def stats(packet):
    reports = list(packet["records"].values())
    return dict(records=len(reports), initial=Counter(r["initial"] for r in reports),
                stage=Counter(r["stage"] for r in reports), complete=sum(bool(r.get("complete")) for r in reports),
                arithmetic=sum(bool(r.get("table", {}).get("both_endpoints")) for r in reports),
                original=sum(r["original"] for r in reports), claims=sum("claims" in r for r in reports))


def report(base=DEFAULT.parent, *, save=False):
    data, _ = verify(base)
    require(pin(data) == FISCAL, "Different fiscal share observations")
    if save:
        persist(base / ROOT / "fiscal-shares", data)
    return dict(proof=FISCAL, counts=stats(data), checks=data["checks"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
