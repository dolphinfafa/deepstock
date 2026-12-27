"""Recheck every duration, scale and precision observation against the original identity and conflict evidence."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.cn_comparative_fields import register
from scripts.cn_comparative_issuer import FIELDS
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_income_controls import ALL, DATES, REGISTRY, SEPTEMBER, exclusions
from scripts.report_cn_income_months import CONTROL
from scripts.report_cn_statement_units import BATCH, DEFAULT, LOCKS, ROOT, UNIT, load, pin, require, verify


READINGS = {
    "server": "e381eb0b6a872e69c57a7d69476092807253ddae77cc19e5f01b8ad767dd6715",
    "quantitative": "992956d55d091c887e52fbe737d1e166885f71f005593f6f348fce8c274008a5",
}
AUDIT = "unit-controls"


def precision(row, paper, position, september):
    """Treat integer yuan and scaled positions as documentary comparisons only."""
    step = position["step_fen"]
    period = row["period"]
    exact = position["result"] == "exact"
    require(position["result"] in ("exact", "coarse") and row["period"] == paper["period"]
            and position["scale"] in (1, 1000, 10000, 1000000) and position["precision"] in (0, 2)
            and step == position["scale"] * (100 if not position["precision"] else 1) and exact == (step == 1)
            and position["columns"] == (4 if period.endswith("0930") else 2)
            and len(position["residual"]) == position["columns"] and not any(position["residual"])
            and 0 < position["title"] <= position["page"] <= min(row["pages"], position["title"] + 3)
            and len(position["printed"]) == len(position["rows"]) == len(position["headings"]) == 2
            and position["headings"][0] == position["headings"][1]
            and position["readers"] == ["located", "located"]
            and all(DIGEST.fullmatch(x) for x in [position["money"], position["difference"], *position["printed"],
                                                 *position["rows"], *position["headings"]])
            and (position["issuer"] is None or DIGEST.fullmatch(position["issuer"]))
            and row["complete"] and paper["complete"] and pin(row) == paper["source_record"]
            and bool(september) == period.endswith("0930"), "Unverified monetary precision or source")
    decision = exclusions(row, paper, dict(position, pair=position["printed"]), september)
    if not exact:
        decision = dict(decision, pair=None, status="coarse")
    return dict(decision, step_fen=step, printed=position["printed"], scale=position["scale"])


def inspect(base):
    prior = load(base / ROOT / REGISTRY, CONTROL)
    fields = load(base / ROOT / "fields", FIELDS)
    september = load(base / ROOT / ALL, SEPTEMBER)
    titles = load(base / ROOT / "dates", DATES)["titles"]
    require(prior["fields"] == FIELDS and prior["september"] == SEPTEMBER and fields["titles"] == DATES
            and september["fields"] == FIELDS and all(not s["provider_values_used"] and not s["input_changes"]
            for s in (prior, fields, september)), "Different first-pass exceptions")
    entries = {}
    for host, key in READINGS.items():
        data = load(base / ROOT / UNIT, key)
        selection = verify(base, host, data)
        for scope in BATCH[host]:
            raw, rows, _ = register(base, scope, fields["sources"], titles)
            for p in sorted(rows.keys() & selection.keys()):
                earlier = prior["records"][p]
                row = rows[p]
                paper = fields["records"][p]
                current = data["records"][p]
                result = current["result"]
                require(p not in entries and earlier["status"] == "unavailable" and not earlier["pair"]
                        and earlier["original"] == pin(row) == paper["source_record"] == selection[p]["original"]
                        and earlier["scope"] == scope and earlier["period"] == row["period"]
                        and earlier["result"] == selection[p]["status"] and earlier["check"] == pin(selection[p]),
                        "Changed first reading or previously available position")
                decision = dict(pair=None, status="unresolved")
                if result in ("exact", "coarse"):
                    decision = precision(row, paper, current, september["records"].get(p))
                    if row != raw[p]:
                        decision["reasons"].append("legacy")
                        decision.update(status="legacy" if result == "exact" else "coarse", pair=None)
                entries[p] = dict(original=pin(row), period=row["period"], earlier=earlier["result"],
                                  physical=pin(current), result=result, **decision)
        require(selection.keys() <= entries.keys(), "Lost host evidence")
    require(len(entries) == 610 and sum(bool(r.get("printed")) for r in entries.values()) == 103
            and all(not r["pair"] or r["result"] == "exact" and r["step_fen"] == 1
                    and r["status"] == "clear" and not r["reasons"] for r in entries.values()),
            "Incorrect denominator or rounded input")
    return dict(initial=CONTROL, readings=READINGS, records=entries, provider_values_used=False, **LOCKS)


def summary(entries):
    verdicts = {}
    for tag in ("exact", "coarse"):
        hits = [r for r in entries.values() if r["result"] == tag]
        verdicts[tag] = dict(cases=len(hits), steps=Counter(r["step_fen"] for r in hits),
                             objections=Counter(k for r in hits for k in r["reasons"]),
                             independent=sum(not r["reasons"] for r in hits),
                             quarters=Counter(r["quarter"] for r in hits),
                             identity=sum(r["preparer"] for r in hits), exact_candidates=sum(bool(r["pair"]) for r in hits))
    return dict(total=len(entries), status=Counter(r["status"] for r in entries.values()), groups=verdicts)


def report(base, *, save=False):
    data = inspect(base)
    proof = pin(data)
    if save:
        require(persist(base / ROOT / AUDIT, data) == proof and load(base / ROOT / AUDIT, proof) == data,
                "Unverified scale review")
    return dict(proof=proof, **summary(data["records"]), provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
