"""Compare the original and advanced dated C1 reports, with fiscal-period and file dependence retained."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_preceding_fields import (
    DATES, EARLIER, FOLDER, IDENTITY, PERIODIC, PHYSICAL, READINGS, REFERENCE, REGISTER, controls,
    load, pin, replay, require, sources,
)
from scripts.report_cn_advanced_age import PROOF as ARITHMETIC, report as arithmetic
from scripts.report_cn_advanced_evidence import LOCKS, signature

PAIRED = "d3a3bee040df14e9da98b9c7251802b1ea42ef163330a90c6a0d1366dcbc1dcd"


def view(rows):
    checks = {}
    for key in ("exact", "unmarked", "unmarked_repeated", "first", "latest"):
        checks[key] = dict(before=sum(v[key][0] for v in rows), after=sum(v[key][1] for v in rows),
                           both=sum(all(v[key]) for v in rows))
    strict = [r for r in rows if all(r["unmarked"])]
    same = [r for r in strict if r["paths"]]
    return dict(all=signature(rows), checks=checks, strict=signature(strict), shared=len(same),
                no_common_period=sum(not r["common"] for r in rows),
                terms=Counter(t["state"] for r in rows for t in r["common"]),
                copied=sum(bool(v["paths"]) for v in rows),
                subtract=sum(t["opposite_weight"] and t["state"] == "same" for r in rows for t in r["common"]),
                both_distinct=len(strict) - len(same), common_periods=sum(len(r["common"]) for r in strict))


def profiles(records):
    original, rows = records["before"], records["paired"]
    require(len(original) == len(rows), "Inconsistent fiscal totals")
    classes = {"all", "same_sign", "opposite", "addition", "new_gap", "paired"}
    out = {k: view([r for r in rows if k in ("all", r["difference"]) or
                    (k == "paired" and r["history"] == "advanced_period")]) for k in sorted(classes)}
    roles = [v for row in original for v in row["roles"].values()]
    exact = [v["exact"] for v in roles]
    out["terms"] = dict(states=Counter(r["status"] for r in exact),
                        different=sum(r.get("different", False) for r in exact),
                        publisher=Counter(r["publisher"] for r in exact if "publisher" in r),
                        statuses=Counter(r["tag"] for r in roles),
                        notices=sum(r["notice"] for r in original),
                        warnings=sum(bool(r["warning"]) for r in original),
                        exact_sole=sum(r["exact"] and r["degree"] == "all_sole" for r in original),
                        visible_sole=sum(r["degree"] == "all_sole" for r in original))
    return out


def change(before, after):
    require(len(before) == len(after) and all((a["version"], a["cutoff"], a["unmarked"][1]) ==
            (b["version"], b["cutoff"], b["unmarked"][1]) for a, b in zip(before, after, strict=True)),
            "Irreconcilable new-side controls")
    return {k: dict(gain=sum(not check(a) and check(b) for a, b in zip(before, after, strict=True)),
                    loss=sum(check(a) and not check(b) for a, b in zip(before, after, strict=True)))
            for k, check in (("old", lambda r: r["unmarked"][0]), ("both", lambda r: all(r["unmarked"])))}


def inventory(current, records, papers):
    rows = list(records.values())
    original = [papers[p] for p in records]
    return dict(known=len(current) - len(rows), new=len(rows), pages=sum(r["pages"] for r in rows),
                incomplete=sum(not r["complete"] for r in rows), native=sum(bool(r["common"]) for r in rows),
                physical=sum(bool(r["pages"]) for r in original),
                repeated=sum(len(r["pages"]) >= 2 for r in original),
                warnings=Counter(w for r in original for w in r["warnings"]),
                status=Counter(r["status"] for r in rows), names=Counter(r["label"] for r in original
                                                                         if r["status"] == "name_only"))


def inspect(base):
    batch, records, original = sources(base)
    after, frozen, papers = controls(base, batch, records, original)
    ages = load(base / FOLDER / "ages", REFERENCE)
    audit = arithmetic(base)
    require(audit["proof"] == ARITHMETIC and audit["dated"] == pin(ages["records"]),
            "Wrong independent history")
    methods = {k: replay(base, batch, after, frozen, original, v) for k, v in papers.items()}
    return dict(records=methods, papers=papers, summary={k: profiles(v) for k, v in methods.items()},
                controls=change(methods["direct"]["paired"], methods["earlier"]["paired"]),
                source=inventory(batch["titles"], records, papers["direct"]), readings=READINGS,
                inputs=[REGISTER, DATES, ARITHMETIC, REFERENCE, PERIODIC, PHYSICAL, IDENTITY],
                **LOCKS)


def report(base, *, save=False):
    packet = inspect(base)
    key = pin(packet)
    require(key == PAIRED, "Changed two-sided fiscal controls")
    if save:
        require(persist(base / EARLIER / "paired", packet) == key, "Different preceding controls")
    return dict(proof=key, source=packet["source"], results=packet["summary"], controls=packet["controls"], **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
