"""Reconcile every unchanged consolidated total with a changed parent allocation. No flag selection."""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_balances import AREA
from scripts.capture_cn_statement_versions import EXTRA
from scripts.cn_prior_sample import PRIOR, open_register, results
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_prior_balances import PARENT, analyze, exact, read, residual
from scripts.report_cn_statement_evidence import require

ACCOUNT = "82feb2ed28249fe0e1117e9395d9dea6f0c3a94a380fb1a42d1757c1c4727b40"
ALLOCATION = "b6f80c2ad9d3fd05129ae52c97dcf72f9e767f3318640b1ec011deb2ebb4ab08"
OPPOSITE = "026757037ed10d6d17c7cdc088b69bb22db65f0c05185ad30f40d53d6e3112f7"
ITEMS = ("n_income", PARENT, "minority_gain")
LABEL = "changed/same/changed"


def allocation(rows):
    """Each complete row must balance on its own and the components must agree across repeated flags."""
    require(rows and all(residual(r) == "zero" for r in rows), "Unresolved component or accounting identity")
    terms = {tuple(Fraction(r[k]) * 100 for k in ITEMS) for r in rows}
    require(len(terms) == 1, "Different components across repeated rows")
    values, = terms
    require(all(n.denominator == 1 for n in values), "Unresolved amount precision")
    return tuple(int(amt) for amt in values)


def direction(a, b):
    def sign(n):
        return "zero" if not n else "negative" if n < 0 else "positive"
    return sign(a) + "/" + sign(b)


def compare(earlier, later):
    x, parent, minority = allocation(earlier)
    y, new, other = allocation(later)
    require(x == y and new != parent and new - parent == minority - other, "Expected offsetting movements")
    return dict(prior=[amount(v) for v in (x, parent, minority)], later=[amount(v) for v in (y, new, other)],
                delta=amount(new - parent), swapped=parent == other and minority == new,
                parent=direction(parent, new), minority=direction(minority, other), opposite=parent * new < 0,
                other_opposite=minority * other < 0, parent_up=new > parent, same_net=x == y)


def controls(base, index, archive):
    original = open_register(base / EXTRA.name / "review", PRIOR)
    proof = open_register(base / AREA / "review", ACCOUNT)
    require(proof["source"] == PRIOR and proof["archive"] == archive and len(proof["records"]) == 19068,
            "Different observations or archive")
    records, pairs = [], {}
    for before, study in zip(original["records"], proof["records"], strict=True):
        require(before["item"] == study["item"], "Changed earlier and comparative keys")
        if study["signature"] != LABEL:
            continue
        require(analyze(index, before) == study, "Different additional income components")
        result = compare(exact(index, before, "prior"), exact(index, before, "comparison"))
        key = study["item"]
        require(result["opposite"] == (study["state"] == "opposite") and key[2] <= key[4] < key[6]
                and key[9] < key[6], "Unverified sign or release date")
        require(pairs.setdefault(tuple(key[:6]), result) == result, "Pair changed across cutoffs")
        flag = before["attributes"]["clock"]
        expected = "same" if key[4] == key[9] else "earlier" if key[4] < key[9] else "later"
        require(flag == expected, "Different comparative clock")
        rest = {k: study["change"][k] for k in ("revenue", "total_profit", "basic_eps")}
        records.append(dict(result, **rest, item=key, clock=expected, flags=sorted(study["flags"]),
                            all_four=study["net"], other_variants=study["duplicate"]))
    require(len(pairs) == 154 and len(records) == 581 and len({r["item"][0] for r in records}) == 126
            and pin([r["item"] for r in records]) == ALLOCATION
            and pin([r["item"] for r in records if r["opposite"]]) == OPPOSITE, "Changed allocation sample")
    return records


def report(base=DEFAULT.parent, save=False):
    index, archive = read(base)
    rows = controls(base, index, archive)
    shared = ("parent", "minority", "other_opposite", "parent_up", "swapped", "clock", "opposite",
              "revenue", "total_profit", "basic_eps", "all_four", "other_variants")
    pairs = {tuple(r["item"][:6]): r for r in rows}
    cross = Counter("/".join(p[k] for k in ("revenue", "total_profit", "basic_eps")) for p in pairs.values())
    signs = Counter((r["parent"] + "/" + r["minority"]) for r in pairs.values() if r["swapped"] or r["opposite"])
    packet = dict(original=PRIOR, account=ACCOUNT, fields=list(ITEMS), records=rows, strategy_input_approved=False,
                  returns_examined=False, holdout_locked=True)
    if save:
        persist(base / AREA / "review", packet)
    return dict(results(rows, shared), opposite_or_swapped=signs, paired_fields=cross, proof=pin(packet),
                strategy_input_approved=False, returns_examined=False, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.save), sort_keys=True))
