"""Verify the outstanding primary amount questions and available same-day excerpt paths without extracting amounts."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_issuer_directory import catalog, inspect
from scripts.cn_primary_intervals import CATEGORIES, PAIR, title
from scripts.cn_public_reports import resolve
from scripts.report_cn_advance_positions import FOLDER as FULL, HISTORY, INCOME, PHYSICAL, TARGET
from scripts.report_cn_primary_evidence import (
    ADVANCE, AUDIT, DEFAULT, DESTINATION, POSITIONS, SAFETY, TRANSITIONS, keyed, load, persist, pin, require,
)
from scripts.report_cn_sign_readings import stores


LOCATION = "cn-primary-excerpts-20261228"
LEFT = "f0ddb5f383309a0abcbee0db7e2ce703f2b606461b59e27aaa0746baa9772e9f"
INVENTORY = "5e9f51165bcd046e56e0ef44d0fa8bf286ba64f7dcd89a222386f2e565990e69"
HOSTS = ("cn-component-evidence-20261226", "cn-contemporary-identity-20261227")
COMPARED = {("000066", "20100930"): "20110930", ("603863", "20190331"): "20200331"}
SUPPLEMENTAL = {"1206457842": "correction", "1201012577": "listing", "1201012578": "charter"}


def residual(base):
    original = load(base / DESTINATION / "reconciliation", AUDIT)
    uncovered = [r for r in original["records"] if not r["facts"]["numerical"]]
    require(len(uncovered) == 73 and sum(r["normal"] for r in uncovered) == 45 and pin(uncovered) == LEFT,
            "Changed numerical inventory")
    return uncovered


def advanced(base):
    previous = load(base / ADVANCE / "positions", TRANSITIONS)
    one, = [r for r in previous["records"] if any(t["exact"] == "absent" for t in r["roles"].values())]
    source = load(base / FULL / "physical", PHYSICAL)
    prior, = [r for r in source["records"]["strict"] if r["history"] == HISTORY
              and (r["issuer"], r["cutoff"]) == (one["issuer"], one["cutoff"])]
    require(pin(prior) == one["source"] and prior["roles"]["interim"]["exact"]["status"] == "missing",
            "Changed unconfirmed advance")
    states = dict(load(base / TARGET / "income", INCOME)["states"])
    field, = [v for v in states[prior["version"]][1]["joined"] if v[0] == "interim"]
    role, period, stamp, token = field[:4]
    term = prior["roles"][role]
    require((one["issuer"], period, stamp) == ("002450.SZ", "20190331", "20190718")
            and period == term["period"] and stamp == term["stamp"] < prior["cutoff"],
            "Changed missing advanced interim")
    return (one["issuer"], one["cutoff"]), dict(key=[one["issuer"], period, stamp, token],
                                                paths=dict(exact=[]), exact="absent", alternative=term["tag"])


def cases(base):
    after = load(base / DESTINATION / "positions", POSITIONS)
    primary = keyed(after["records"], "code", "cutoff")
    missing, field = advanced(base)
    selected, terms = [], {}
    for record in residual(base):
        if record["facts"]["finding"] not in {"no_stamped_report", "unread"}:
            continue
        k = (record["code"], record["cutoff"])
        if k == missing:
            role, item = "interim", field
        else:
            require(primary[k]["normal"] == record["normal"], "Different original cohort")
            (role, item), = [(j, t) for j, t in primary[k]["fields"].items() if not t["same"]]
        issuer, period, stamp, token = item["key"]
        require(item["exact"] in {"absent", "unknown"} and issuer == k[0] and period < stamp < k[1]
                and (item["exact"] == "unknown") == bool(item["paths"]["exact"]), "Earlier amount disagreement")
        key = "/".join((issuer[:6], period, stamp))
        term = dict(code=issuer[:6], period=period, stamp=stamp, token=token, paths=item["paths"]["exact"])
        require(terms.setdefault(key, term) == term, "Dated component conflict")
        selected.append(dict(source=pin(record), key=key, role=role, code=issuer, cutoff=k[1],
                             kind=item["exact"], warning=item["alternative"], normal=record["normal"]))
    require(len(terms) == 10 and Counter(r["kind"] for r in selected) == {"absent": 12, "unknown": 27},
            "Changed affected periods")
    return selected, terms


def article(code, period, raw, path):
    if Path(path).stem in SUPPLEMENTAL:
        return SUPPLEMENTAL[Path(path).stem]
    end, role, standard = title(raw)
    require(standard, "Retain nonstandard title for separate review")
    expected = COMPARED.get((code, period), period)
    if end != expected:
        return "unrelated"
    if role == "full":
        return "comparative_full" if expected != period else "current_full"
    require(role == ("body" if end[4:] in {"0331", "0930"} else "summary"), "Unknown publication role")
    return "comparative" if expected != period else "current"


def inventory(base):
    subjects, terms = cases(base)
    pages, sources, matched, complete = {}, [], {k: {} for k in terms}, set()
    for tree in HOSTS:
        collection = catalog(base / tree)
        for code, dates, category in sorted(collection):
            a, b = dates.replace("-", "").split("~")
            for key, t in terms.items():
                day = t["stamp"]
                if code != t["code"] or not a <= day <= b:
                    continue
                require(category in {"", CATEGORIES, PAIR}, "Unexpected disclosure category")
                rows, receipts = inspect(collection, code, a, b, category)
                for name, sha in receipts.items():
                    require(pages.setdefault(name, sha) == sha, "Changed issuer directory")
                sources.append([tree, key, a, b, category, sorted(receipts)])
                if category == CATEGORIES:
                    complete.add(key)
                for c, path, name, _, size, org in rows:
                    if path[10:20].replace("-", "") != day:
                        continue
                    tag = article(code, t["period"], name, path)
                    row = dict(key=key, code=c, day=day, organization=org, tag=tag, title=pin(name), kb=size)
                    require(c == code and matched[key].setdefault(path, row) == row, "Changed issuer or title")
    require(terms.keys() == complete, "Incomplete original periodic directory")
    selected = {}
    for key, rows in matched.items():
        full = sorted(p for p, v in rows.items() if v["tag"] == "current_full")
        require(full == terms[key]["paths"] and len({v["organization"] for v in rows.values()}) <= 1,
                "Different earlier full disclosure")
        for p, r in rows.items():
            if r["tag"] in {"current", "comparative"}:
                require(p not in selected and 0 < r["kb"] <= 512, "Repeated or oversized excerpt")
                selected[p] = r
    roots = stores(base)
    held = {p: r[1] for p in sorted(selected) if (r := resolve(p, roots))}
    require(len(selected) == 5 and len(held) == 1, "Changed availability")
    return dict(source=LEFT, history=[AUDIT, POSITIONS, TRANSITIONS, PHYSICAL, INCOME], cases=subjects,
                key_digest=pin(terms), pages=pages, sources=sources, all_days=matched,
                selected=selected, held=held, **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = inventory(base)
    require(pin(packet) == INVENTORY, "Changed excerpt evidence")
    if save:
        persist(base / LOCATION / "inventory", packet)
    return dict(proof=pin(packet), selected=pin(packet["selected"]), pages=len(packet["pages"]),
                spans=len(packet["sources"]), held=len(packet["held"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
