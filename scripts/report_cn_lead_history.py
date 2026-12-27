"""Recheck all four roles in each of the five pre-identified months. No changes to any input."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import DATES, DEFAULT, ROOT
from scripts.cn_comparative_gaps import LOCKS, REGISTER, load, pin, require
from scripts.cn_comparative_validation import LEVELS, ROLES, month
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_comparative_register import validated
from scripts.report_cn_lead_context import CONTEXT, STATEMENTS, SUPPORT
from scripts.report_cn_lead_inventory import REGISTRY
from scripts.report_cn_lead_statements import DEST, DOCUMENTS


PAGE_REVIEW = "9f065f94432535146c85686b7f8861983c22aab7db8347b95b0da4242dee7c83"
SUPPLEMENT = "9ca59d5cf9eb636140bbe8aaa1328a678551c386019dc592a007ab0b3cc1b214"
DATES_TO_REVIEW = {202: "20160531", 203: "20160630", 204: "20160729", 309: "20170831", 310: "20170929"}


def references(base):
    root = base / ROOT
    inventory = load(root / REGISTRY, PAGE_REVIEW)
    special = load(root / DEST, STATEMENTS)
    extra = load(root / CONTEXT, SUPPLEMENT)
    require(extra["earlier"] == STATEMENTS and special["documents"] == pin(DOCUMENTS)
            and extra["support"] == pin(SUPPORT) and inventory["claims"] == REGISTER
            and not special["verified_inputs"] and all(not t["provider_values_used"] and not t["input_changes"]
                                                        for t in (inventory, special, extra)), "Invalid source controls")
    q, h = special["values"]["quarter"], special["values"]["half"]
    additional = extra["values"]
    require(len(q) == len(h) == 6 and q[0] == q[1] and q[2] != q[3] and h[0] != h[1]
            and len(additional) == 5 and additional[0] == additional[1] and additional[2] == additional[3]
            and additional[4][1] == h[0], "Different supporting versions")
    return q, h, additional, inventory["records"]


def source(i, q, h, annual):
    # Order determined by the dated source role, never by the provider fingerprint.
    if i < 300:
        previous = dict(attributed=q[2], consolidated_net=q[3], minority=q[4], company_only=q[5])
        return {
            "interim": ("20150430", previous),
            "annual": ("20160428", dict(published=annual[0][0], later_annual=annual[1][0])),
            "current": ("20160428", dict(published=q[0], corrected=q[1])),
            "comparison": ("20160430", previous),
        }
    return {
        "interim": ("20160930", dict(audited=h[1], published=h[0], published_net=h[3],
                                    audited_net=h[4], company_only=h[5])),
        "annual": ("20170413", dict(published=annual[2][0], later_annual=annual[3][0])),
        "current": ("20170823", dict(published=annual[4][0])),
        "comparison": ("20170823", dict(printed=annual[4][1], audited=h[1], published_net=h[3], audited_net=h[4])),
    }


def compare(i, case, row, reference):
    symbol, cut, pair, group, terms = case
    require(i in DATES_TO_REVIEW and DATES_TO_REVIEW[i] == cut and group == "no_exact"
            and symbol == ("600145.SH" if i < 300 else "600777.SH")
            and set(terms) == set(ROLES) == set(reference) and row["source"] == pin(case),
            "Moved or missing evidence")
    detail = {}
    for k, (day, alternatives) in reference.items():
        period, stamp, key, version, paths = terms[k]
        role = row["roles"][k]
        require(day == stamp == role["stamp"] and stamp < cut and role["paths"] == paths
                and role["state"] == version and role["period"] == period
                and all(DIGEST.fullmatch(v) for v in [key, *alternatives.values()]), "Unknown amount or date")
        active = dict(alternatives)
        if k == "annual":
            dates = [p[10:20].replace("-", "") for p in paths]
            scheduled = ["20160428", "20160622"] if i < 300 else ["20170413", "20170613"]
            require(sorted(dates) == [d for d in scheduled if d < cut], "Wrong annual history")
            if scheduled[1] >= cut:
                active.pop("later_annual")
        matches = [name for name, v in active.items() if key == v]
        detail[k] = dict(stamp=day, period=period, available=list(active), matches=matches, version=version,
                         exact=role["exact"]["status"][LEVELS.index("signed")], before=role["exact"]["before"])
    require((row["order"] == "after" if i < 300 else row["order"] == "same")
            and terms["interim"][2] != terms["comparison"][2], "Lost date or amount disagreement")
    return dict(index=i, symbol=symbol, cut=cut, pair=pair, group=group, order=row["order"], detail=detail,
                joint=row["joint"][LEVELS.index("signed")])


def report(base, dated, *, save=False):
    require(DIGEST.fullmatch(dated), "Invalid history key")
    q, h, additional, inventory = references(base)
    inputs = load(base / ROOT / "dates", DATES)["records"]
    cases = load(base / ROOT / "missing", REGISTER)["records"]
    baseline = load(base / ROOT / "dated-fields", dated)
    require(baseline["titles"] == DATES and pin(baseline["keys"]) == baseline["register"]
            and len(inputs) == len(baseline["records"]) == 17432 and not baseline["arithmetic_joined"]
            and len(cases) == len(inventory) == 427, "Incomplete dated comparison")
    group = validated(base, baseline["keys"])
    files = [group[k]["records"] for k in ("fields", "adjustments", "repetition")]
    index = {(r[0], r[1]): (r, row) for r, row in zip(inputs, baseline["records"], strict=True)}
    require(len(index) == 17432, "Duplicate original month")
    rows = []
    for i, date in DATES_TO_REVIEW.items():
        claim = cases[i]
        related = inventory[i]
        require(related["index"] == i and related["symbol"] == claim["symbol"]
                and related["cutoff"] == claim["cutoff"] == date
                and related["role"] == claim["role"] == ("comparison" if i < 300 else "interim")
                and related["paths"], "Different attachment claim")
        case, row = index[claim["symbol"], date]
        require(row == month(case, *files) and claim["pair"] == row["pair"]
                and claim["reported"] == row["roles"][claim["role"]]["stamp"], "Changed source month")
        rows.append(compare(i, case, row, source(i, q, h, additional)))
    require(len({r["pair"] for r in rows}) == 2 and all(r["joint"] not in ("with_before", "without_before")
                                                        for r in rows), "New or erased warning")
    packet = dict(dated=dated, dates=DATES, statements=STATEMENTS, supplementary=SUPPLEMENT,
                  leads=PAGE_REVIEW, records=rows, **LOCKS)
    proof = pin(packet)
    if save:
        require(persist(base / ROOT / "lead-history", packet) == proof, "Different history")
    return dict(proof=proof, dated=dated, months=len(rows), pairs=2, roles=sum(len(r["detail"]) for r in rows),
                groups=Counter(r["joint"] for r in rows),
                versions=[[r["index"], r["order"], {k: [v["matches"], v["exact"], v["version"]]
                                                  for k, v in r["detail"].items()}] for r in rows], **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--dated", required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
