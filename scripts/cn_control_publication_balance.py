"""Recover the separate issued and still-restricted quantities printed on March 7."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from scripts.cn_control_availability import (
    DEFAULT, ENGINES, EVENTS, INDEX, PROOF as RELEASE, PUBLICATIONS, ROOT, SAFETY, TABLES, apply, assignments,
    document, intervals, load, local, norm, persist, pin, require, stores, verify,
)
from scripts.cn_paired_table_readings import integer


PROOF = "c48a95a65d212afa4c173fea4df929d6a9f25a506560d35d813f47b524bb4ffc"
COUNT = re.compile(r"\u622a\u81f3\u672c\u516c\u544a\u53d1\u5e03\u4e4b\u65e5,?\u516c\u53f8\u603b\u80a1\u672c\u4e3a([0-9,]+)\u80a1,?\u5c1a\u672a\u89e3\u9664\u9650\u552e\u7684\u80a1\u4efd\u6570\u91cf\u4e3a([0-9,]+)\u80a1")


def before(text):
    found = COUNT.findall(norm(text))
    require(len(found) == 1, "Missing or ambiguous pre-release shares")
    whole, held = map(integer, found[0])
    require(whole and held and 0 < held < whole, "Invalid published amount")
    return dict(issued=whole, limited=held, open=whole-held)


def proposals(original, nominal, actual, comparison):
    require(0 < actual < nominal and comparison["issued"] == original["issued"]
            and comparison["limited"]+comparison["open"] == comparison["issued"],
            "Incompatible distribution or release")
    states = dict(prior=original, nominal=apply(original, nominal), actual=apply(original, actual))
    return {k: dict(markers=intervals(v["open"]), same=[f for f in ("issued", "limited", "open")
                    if v[f] == comparison[f]]) for k, v in states.items()}


def inspect(base):
    previous = load(base / ROOT / "listing-amounts", RELEASE)["events"]["march"]
    tables, facts = verify(base)
    announced, trading, primary, adviser = EVENTS["march"]
    require(pin(tables) == TABLES and previous["published"] == announced and previous["effective"] == trading,
            "Changed distribution or release")
    roots, ledger = stores(base), assignments(base, False)
    texts = load(base / ROOT / "readings-index", INDEX["complete"])["records"]
    titles = load(base / ROOT / "titles", PUBLICATIONS)["documents"]
    observed, steps = [], []
    for n in (primary, adviser):
        path, = [p for p in titles if Path(p).stem == n]
        require(titles[path]["day"] == announced and titles[path]["code"] == "002564", "Notice mismatch")
        details, release, available = document(base, roots, path, ledger[path], texts[path], trading)
        require(details == previous["documents"][n], "Different release grid")
        data, stamp = local(base, path, ledger[path], roots)
        require(stamp == texts[path]["text"], "Changed original pages")
        observed.extend(before("".join(data["pages"][k])) for k in ENGINES)
        steps.append((release, available))
    require(len(observed) == 4 and all(r == observed[0] for r in observed)
            and steps[0] == (steps[1][0], None), "Not corroborated on the original notices")
    opening = facts["64026443"][0]
    hypotheses = proposals(observed[0], *steps[1], opening)
    return dict(host="quantitative", inputs=[RELEASE, TABLES], announced=announced, trading=trading,
                comparison=tables["records"]["64026443"]["day"], records=hypotheses, **SAFETY)


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Different pre-release evidence")
    if save:
        persist(base / ROOT / "published-balance", data)
    return dict(proof=PROOF, matches={k: r["same"] for k, r in data["records"].items()}, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
