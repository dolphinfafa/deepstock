"""Describe the complete same-day periodic directory for every earlier term lacking an exact full report."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_preceding_reports import DATES, EARLIER, LOCKS, inventory, load, pin, require
from scripts.report_cn_advanced_periods import check_entry, norm, selected

REVIEW = "8a38adeff803c50d9ff71fa4cb157c7f021beca8c675a86afe2b7babee5ac4be"
END = {"\u4e00\u5b63\u5ea6": "0331", "\u534a\u5e74\u5ea6": "0630", "\u4e09\u5b63\u5ea6": "0930", "\u5e74\u5ea6": "1231"}


def alternative(row, code, period, stamp):
    require(check_entry(row[:4], code, stamp) == stamp and not selected(row, period, True),
            "Overlooked same-day full report")
    title = norm(row[2])
    years = set(re.findall("20[0-9]{2}", title))
    form = next((k for k in END if k in title), None)
    if "\u6458\u8981" in title or "\u6b63\u6587" in title:
        status = "abridged"
    elif len(years) == 1 and period[:4] not in years:
        status = "different_year"
    elif form and END[form] != period[4:]:
        status = "different_period"
    else:
        status = "unclassified"
    return [row[1], status, pin(row)]


def locate(records, papers):
    requests = {}
    for code, cut, _, _, _, parts in records:
        for k, (period, stamp, token, state, paths) in sorted(parts.items()):
            if state not in ("absent", "before", "after", "between"):
                continue
            require(period < stamp < cut and all(p[10:20].replace("-", "") != stamp for p in paths),
                    "Unexpected report date")
            key = code[:6], period, stamp, token
            requests.setdefault(key, []).append([cut, k, state])
    results = []
    for (code, p, stamp, token), uses in sorted(requests.items()):
        rows = [alternative(r, code, p, stamp) for path, r in sorted(papers[code].items())
                if path[10:20].replace("-", "") == stamp]
        results.append(dict(code=code, period=p, stamp=stamp, amount=token, uses=uses, alternatives=rows))
    return results


def report(base, *, save=False):
    _, _, papers, refs = inventory(base)
    original = load(base / EARLIER / "dates", DATES)
    results = locate(original["records"], papers)
    data = dict(records=results, titles=pin(papers), receipts=pin(refs), dates=DATES, **LOCKS)
    key = pin(data)
    require(key == REVIEW, "Changed same-day coverage")
    if save:
        require(persist(base / EARLIER / "unmatched", data) == key, "Changed unmatched-date check")
    missing = [r for r in results if not r["alternatives"]]
    scopes = Counter(scope for _, _, _, _, scope, parts in original["records"]
                     if any(v[3] in ("absent", "before", "after", "between") for v in parts.values()))
    alternatives = Counter(v[1] for r in results for v in r["alternatives"])
    return dict(proof=key, terms=len(results), issuers=len({r["code"] for r in results}),
                uses=Counter(t[2] for r in results for t in r["uses"]),
                roles=Counter(t[1] for r in results for t in r["uses"]),
                calendar=len({(r["code"], r["stamp"]) for r in results}),
                months=len({(r["code"], t[0]) for r in results for t in r["uses"]}),
                empty=len(missing), empty_uses=sum(len(r["uses"]) for r in missing), alternatives=alternatives,
                by_month=scopes, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
