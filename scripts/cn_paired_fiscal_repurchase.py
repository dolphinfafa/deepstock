"""Reconcile the June repurchase, treasury account and annual share classes separately."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from scripts.cn_paired_distributions import OBSERVED, QTY, quantities, reference as reference_distribution
from scripts.cn_paired_fiscal_counts import (
    DEFAULT, ENGINES, FISCAL, ISSUERS, POSITION, PREVIOUS, REPURCHASE, ROOT, SAFETY,
    claims, equal, load, norm, outlines, persist, pin, require, stores, targets, verify,
)
from scripts.cn_paired_table_readings import integer, ratio


COMPLETED = re.compile(r"2020\u5e746\u670810\u65e5,\u516c\u53f8\u5b8c\u6210\u4e86\u672c\u6b21\u80a1\u4efd\u56de\u8d2d\u3002\u672c\u6b21\u56de\u8d2d\u516c\u53f8\u80a1\u4efd" + QTY + r"\u80a1")
STRUCTURE = "\u672c\u6b21\u56de\u8d2d\u80a1\u4efd\u524d\u540e,\u516c\u53f8\u80a1\u672c\u7ed3\u6784\u672a\u53d1\u751f\u53d8\u5316"
PROOF = "82df587d54e264d293c6e423c403a2f7080812b6cff2e26b3c606c7b84fd424d"


def read(views):
    a, b = views
    require(len(a) == len(b) == 6 and all(len(v) == 5 for v in a+b) and a[1:] == b[1:]
            and all(not row[0] and "".join(row[1:3]) == "\u672c\u6b21\u56de\u8d2d\u524d" and "".join(row[3:]) == "\u672c\u6b21\u56de\u8d2d\u540e"
                    for row in (a[0], b[0])), "Ambiguous repurchase headers")
    require(a[1] == ["\u80a1\u4efd\u7c7b\u522b", "\u80a1\u4efd\u6570\u91cf(\u80a1)", "\u5360\u603b\u80a1\u672c\u7684\u6bd4\u4f8b", "\u80a1\u4efd\u6570\u91cf(\u80a1)", "\u5360\u603b\u80a1\u672c\u7684\u6bd4\u4f8b"]
            and [r[0] for r in a[2:]] == ["\u6709\u9650\u552e\u80a1\u4efd", "\u65e0\u9650\u552e\u80a1\u4efd", "\u5176\u4e2d:\u56de\u8d2d\u4e13\u7528\u8bc1\u5238\u8d26\u6237", "\u80a1\u4efd\u603b\u6570"],
            "Unverified share classes")
    keys = ["limited", "open", "account", "issued"]
    ends = []
    for k in (1, 3):
        row = {label: integer(a[i][k]) for i, label in enumerate(keys, 2)}
        require(None not in row.values() and row["limited"] + row["open"] == row["issued"]
                and row["account"] <= row["open"] and all(
                    ratio(a[j][k+1], row[label], row["issued"]) == "agrees" for j, label in enumerate(keys, 2)),
                "Recheck repurchase amounts or proportions")
        ends.append(row)
    before, after = ends
    require(equal(before, after) == list(ISSUERS) and after["account"] > before["account"],
            "Different repurchase balances")
    return ends


def evidence(data, views):
    before, after = read(views)
    matches = []
    for engine in ENGINES:
        first, second, third = [norm(p) for p in data["pages"][engine][:3]]
        require(re.search(r"(?<!\d)601126(?!\d)", first) and "\u56de\u8d2d\u5b9e\u65bd\u7ed3\u679c" in first
                and "2019\u5e747\u67089\u65e5,\u516c\u53f8\u9996\u6b21\u5b9e\u65bd\u56de\u8d2d\u80a1\u4efd" in second and STRUCTURE in third,
                "Wrong issuer, release scope or completion context")
        qty, = quantities(COMPLETED, second)
        require(qty > 0 and after["account"]-before["account"] == qty, "Different purchased quantity")
        matches.append(qty)
    require(matches[0] == matches[1], "Unconfirmed completion phrase")
    return [before, after]


def audit(base):
    position = load(base / ROOT / "fiscal-grid", POSITION)
    entry = targets(base)[REPURCHASE]
    measure, views, data = outlines(base, REPURCHASE, entry, stores(base))
    require(measure == position["records"][REPURCHASE] and entry[1]["day"] == "20200612"
            and entry[1]["code"] == "601126", "Wrong repurchase publication")
    states = evidence(data, views)
    fiscal, actual = verify(base)
    require(pin(fiscal) == FISCAL, "Changed filing controls")
    old = load(base / PREVIOUS / "distribution", OBSERVED)["claims"]["601126"]
    before, after = states
    checks = {}
    for key, v in (("prior_total", after["issued"]), ("excluded", after["account"]),
                   ("account", after["account"]), ("payable", after["issued"]-after["account"])):
        checks[key] = reference_distribution("601126", "20201023", key, v) == old[key]
    compare = {n: [equal(r, after) for r in actual[n]] for n in ("1205953433", "1206727453", "1207408953")}
    return dict(host="quantitative", sources=[POSITION, FISCAL, OBSERVED], issuer="601126",
                first="20190709", completed="20200610", disclosed="20200612",
                limited_zero=before["limited"] == after["limited"] == 0, matches=checks, earlier=compare,
                claims=claims(REPURCHASE, "601126", states), **SAFETY)


def report(base=DEFAULT.parent, *, save=False):
    packet = audit(base)
    require(pin(packet) == PROOF, "Repurchase account verification changed")
    if save:
        persist(base / ROOT / "treasury", packet)
    return dict(proof=PROOF, matches=packet["matches"], earlier=packet["earlier"],
                limited_zero=packet["limited_zero"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
