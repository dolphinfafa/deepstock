"""Test both sides of three annual corrections on all eight dated uses. Do not supply a missing full report."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import DEFAULT, DATES, ROOT
from scripts.cn_comparative_fields import clean
from scripts.cn_comparative_gaps import LOCKS, REGISTER, load, pin, require
from scripts.cn_comparative_validation import LEVELS, ROLES, month
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_annual_notices import REVIEW, SCANS, USES, audit
from scripts.report_cn_comparative_register import validated


NOTICE = "a488065e3bf8313aac3c72276ff26c76c0d8d6235385c1c4cc4af86d6ce48a53"
DATED = "abf7947427a279fab31457b7288a5630ff3117a7eb4e06ce132fc9c2e64c6231"


def version(token, values):
    require(len(values) == 3 and len(set(values)) == 3 and all(DIGEST.fullmatch(v) for v in values),
            "Ambiguous correction")
    if not token:
        return "unavailable"
    require(DIGEST.fullmatch(token), "Invalid value fingerprint")
    for name, v in zip(("earlier", "change", "corrected"), values, strict=True):
        if token == v:
            return name
    return "other"


def compare(code, index, claim, case, row, fields, values):
    fiscal, day, ids, cuts = USES[code]
    symbol, cutoff, pair, group, roles = case
    require(index in ids and cutoff == cuts[ids.index(index)] and claim["role"] == "annual"
            and cutoff == claim["cutoff"] and symbol == code + ".SH" == claim["symbol"]
            and claim["pair"] == row["pair"] and row["source"] == pin(case)
            and claim["reported"] == day < cutoff and fiscal == claim["period"] and group == "no_exact"
            and set(roles) == set(ROLES), "Changed dated observation")
    period, stamp, token, state, paths = roles["annual"]
    annual = row["roles"]["annual"]
    require(period == fiscal and stamp == day == annual["stamp"] and annual["state"] == state
            and paths == annual["paths"] and not annual["exact"]["paths"]
            and annual["exact"]["status"][-1] == "missing", "Wrong annual publication")
    evidence = []
    for path in paths:
        paper = fields[path]
        when = paper["stamp"]
        require(paper["period"] == fiscal and paper["code"] == code and when < cutoff and when != day,
                "Unrelated annual filing")
        evidence.append(dict(path=path, relative="earlier" if when < day else "later", stamp=when,
                             original=version(paper["combined"]["current"], values), usable=clean(paper, "signed"),
                             label=paper["label"], warnings=paper["warnings"]))
    roles = {k: row["roles"][k]["exact"]["status"][LEVELS.index("signed")] for k in ROLES}
    return dict(index=index, symbol=symbol, day=day, cutoff=cutoff, pair=row["pair"], annual=version(token, values),
                separate=evidence, order=row["order"], roles=roles, joint=row["joint"][LEVELS.index("signed")])


def report(base, *, save=False):
    top = base / ROOT
    data = load(top / REVIEW, NOTICE)
    require(data["scans"] == SCANS and data["dates"] == USES and not data["provider_values_used"]
            and data["uses"] == audit(base), "Changed original correction checks")
    original = load(top / "dates", DATES)["records"]
    issues = load(top / "missing", REGISTER)["records"]
    prior = load(top / "dated-fields", DATED)
    require(prior["titles"] == DATES and pin(prior["keys"]) == prior["register"] and not prior["arithmetic_joined"],
            "Changed source population")
    fields = validated(base, prior["keys"])
    args = [fields[k]["records"] for k in ("fields", "adjustments", "repetition")]
    index = {(case[0], case[1]): (case, row) for case, row in zip(original, prior["records"], strict=True)}
    require(len(index) == len(original) == 17432 and len(issues) == 427, "Lost monthly history")
    rows = []
    for code, (_, _, ids, cuts) in USES.items():
        for i, cut in zip(ids, cuts, strict=True):
            case, record = index[code + ".SH", cut]
            require(month(case, *args) == record, "Different role, date or version")
            rows.append(compare(code, i, issues[i], case, record, args[0], data["values"][code]))
    packet = dict(source=NOTICE, dated=DATED, earlier=REGISTER, records=rows, **LOCKS)
    key = pin(packet)
    if save:
        require(persist(top / "annual-notice-controls", packet) == key, "Changed controls")
    return dict(proof=key, months=len(rows), periods=len({r["pair"] for r in rows}),
                annual=Counter(r["annual"] for r in rows), joint=Counter(r["joint"] for r in rows),
                cases=[[r["index"], r["annual"], r["order"], r["roles"], r["separate"]] for r in rows], **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
