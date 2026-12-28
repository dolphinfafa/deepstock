"""Compare both February 2013 releases with both corresponding calendar-year openings."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.cn_control_next_balances import (
    CLASSES, DEFAULT, PROOF as AMOUNTS, QUANT, RELEASES, ROOT, SAFETY, TARGETS, balanced, claims, gather, intervals,
    load, persist, pin, require, selected,
)
from scripts.cn_paired_fiscal_counts import FISCAL, verify as fiscal
from scripts.cn_preceding_share_releases import ROOT as PRIOR


ISSUERS = {"002357": ("62115627", "62973393", "63617078"), "002358": ("62121114", "63013805", "63846694")}
PROOF = "7005a20a8fa52c3823507a52a2ee030d4c38cbcbef7e4ae965d86af4e8e61874"


def transfer(row, n):
    before = balanced(row)
    require(type(n) is int and n > 0, "Invalid stated quantity")
    if n > before["limited"]:
        return None
    return balanced(dict(open=before["open"]+n, limited=before["limited"]-n, issued=before["issued"]))


def common(a, b):
    return [k for k in CLASSES if a[k] == b[k]]


def issuer(code, release, annual, june):
    (a, b), amount = release
    before = annual[0]
    require(balanced(before) == balanced(june[0]) and transfer(a, amount) == b
            and before["issued"] == a["issued"] == b["issued"], "Conflicting share totals or transfer")
    after = transfer(before, amount)
    out = dict(before=common(a, before), conditional=(code == "002357"), feasible=after is not None)
    if after:
        out.update(same=common(after, b), june=common(after, june[1]), december=common(after, annual[1]),
                   markers=intervals(after["open"], code=code))
    return out


def inspect(base):
    prior = load(base / PRIOR / "releases", RELEASES)
    printed = load(base / ROOT / "printed", AMOUNTS)["records"]
    docs, releases = gather(base)
    _, readings = selected(base)
    years, balances = fiscal(base)
    require(pin(years) == FISCAL, "Wrong fiscal archive")
    results = {}
    for code, (n, interim, year) in ISSUERS.items():
        require(prior["records"][n] == docs[n] and prior["claims"][n] == claims(n, releases[n])
                and TARGETS[n][3] == printed[n]["effective"] == "20130218", "Changed release")
        for name in (interim, year):
            require(printed[name]["code"] == code and printed[name]["tests"] ==
                    [intervals(row["open"], code=code) for row in readings[name]], "Different original endpoint")
        row = issuer(code, releases[n], readings[year], readings[interim])
        row["source"] = [n, interim, year]
        if code == "002357":
            old = balances["62196740"][1]
            row["earlier"] = common(readings[year][0], old)
            row["earlier_day"] = years["records"]["62196740"]["day"]
            row["earlier_open"] = intervals(old["open"], code=code)
        results[code] = row
    return dict(host=QUANT, inputs=[AMOUNTS, RELEASES, FISCAL], records=results, **SAFETY)


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Different comparison of February releases")
    if save:
        persist(base / ROOT / "february", data)
    return dict(proof=PROOF, issuers=len(data["records"]), feasible=sum(r["feasible"] for r in data["records"].values()),
                **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
