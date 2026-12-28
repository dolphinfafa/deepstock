"""Check how the archive splits management stock from its headline free class."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.cn_control_publication_balance import (
    DEFAULT, ENGINES, EVENTS, INDEX, PROOF as NOTICE, RELEASE, ROOT as PRIOR, SAFETY, TABLES, apply, assignments,
    before, document, intervals, load, local, persist, pin, require, stores, verify,
)
from scripts.cn_control_secondary_ledger import (
    DATES, LABELS, PROOF as SOURCE, ROOT, Rows, inspect as original, reopen, units,
)


BASES = {"sum": 10, "difference": 5}
PROOF = "60f6b4185c4c4b7210c0d604e3d4b638ffd814338a9be17b989f25ebc8049157"


def components(base):
    root = base / PRIOR
    tables, facts = verify(base)
    earlier = load(root / "listing-amounts", RELEASE)["events"]
    notice = load(root / "published-balance", NOTICE)["records"]
    require(pin(tables) == TABLES and len(facts) == 7, "Changed original tables")
    result = {n+"/"+str(i): v for n, pair in facts.items() for i, v in enumerate(pair)}
    roots = stores(base)
    ledger = assignments(base, False)
    texts = load(root / "readings-index", INDEX["complete"])["records"]
    steps = {}
    for event, (posted, day, main, adviser) in EVENTS.items():
        release = earlier[event]
        require(release["published"] == posted and release["effective"] == day, "Wrong event dates")
        for n in (main, adviser):
            path, = [p for p in texts if Path(p).stem == n]
            doc, amount, available = document(base, roots, path, ledger[path], texts[path], day)
            require(doc == release["documents"][n], "Different original grid")
            if n == main:
                first = amount
                continue
            require(first == amount and (available is None) == (event == "september"), "Wrong release")
            steps[event] = dict(nominal=amount, actual=available if available is not None else amount)
            if event == "march":
                pages, stamp = local(base, path, ledger[path], roots)
                quotes = [before("".join(pages["pages"][k])) for k in ENGINES]
                require(stamp == texts[path]["text"] and quotes[0] == quotes[1], "Changed March balance")
                result["prior"] = quotes[0]
                result.update({k: apply(quotes[0], qty) for k, qty in steps[event].items()})
                require(all(intervals(result[k]["open"]) == v["markers"] for k, v in notice.items()),
                        "Changed prior hypotheses")
    return result, steps


def amounts(item):
    issued = units(item[4], 1)
    opened, management, locked = (units(v, 3) for v in item[6:9])
    values = dict(sum=opened+management, difference=issued-locked)
    require(0 < min(values.values()) <= max(values.values()) < issued and abs(values["sum"]-values["difference"]) <= 15,
            "Unexpected class total")
    return issued, values


def tests(issued, values, fixed):
    result = {}
    for field, width in BASES.items():
        near = {k: v["open"]-values[field] for k, v in fixed.items()
                if v["issued"] == issued and abs(v["open"]-values[field]) <= width}
        markers = {str(i): intervals(values[field]+i) for i in range(-width, width+1)}
        result[field] = dict(near=near, markers=markers)
    return dict(issued=sorted(k for k, v in fixed.items() if v["issued"] == issued), tests=result)


def movement(earlier, latest, printed):
    require(earlier[0] == latest[0], "Different issuance before release")
    return {field: [k for k, n in printed.items() if abs(latest[1][field]-earlier[1][field]-n) <= 2*width]
            for field, width in BASES.items()}


def inspect(base):
    data = load(base / ROOT / "register", SOURCE)
    require(data == original(base), "Changed HTML source")
    parser = Rows()
    parser.feed(reopen(base)[0].decode("gb18030"))
    parser.close()
    rows = {}
    for n, first in enumerate(parser.rows):
        if first[0] == LABELS[0]:
            for col, day in enumerate(first[1:], 1):
                if day in DATES:
                    item = [r[col] for r in parser.rows[n:n+9]]
                    require(pin(item) == data["rows"][day]["classes"] and day not in rows, "Changed historical row")
                    rows[day] = amounts(item)
    require(rows.keys() == DATES.keys(), "Missing announcement")
    fixed, steps = components(base)
    records = {day: tests(*values, fixed) for day, values in rows.items()}
    changes = {name: movement(rows[prior], rows[EVENTS[name][1]], steps[name])
               for name, prior in (("march", "20140307"), ("september", "20140523"))}
    return dict(host="quantitative", inputs=[SOURCE, TABLES, RELEASE, NOTICE], rows=records, changes=changes, **SAFETY)


def counts(data):
    return dict(changes=data["changes"], cross={k: dict(issued=len(v["issued"]),
                near={f: r["near"] for f, r in v["tests"].items()}) for k, v in data["rows"].items()})


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed class or exposure")
    if save:
        persist(base / ROOT / "classes", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
