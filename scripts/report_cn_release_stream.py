"""Reconcile the dated C1 income history against the SQL register, with isolated late-version diagnostics."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from scripts.audit_cn_statement_timeline import persist, replay
from scripts.cn_release_stream import (
    SOURCES, later_effect, ordered_detail, snapshots, terminal, total, verify_reference, warning,
)
from scripts.report_cn_comparative_alerts import (
    DEFAULT, DEVELOPMENT, EXTRA, EVIDENCE, amount, amounts, pin, require,
)
from scripts.report_cn_monthly_overlap import CANDIDATE, MONTHS, fiscal

AREA = "cn-dated-repairs-20261227"
REGISTER = "029496ede2aacda457711ae1cbc18591a2d459b3a56c9dc2f72d9520be5d37db"
HISTORY = """
SELECT c,cut,src,role,p,stamp,token,later_date,later_value
FROM detail ORDER BY c,cut,src,role
"""


def reconcile(db, values, *, observe=None):
    tables = defaultdict(list)
    for c, source, p, d, token in db.execute("SELECT c,kind,p,d,token FROM stream WHERE kind IN ('1','4','5')"):
        tables[c].append((source, p, d, token))
    calendar = defaultdict(list)
    labels = {}
    for symbol, cut, *fields in db.execute(MONTHS):
        flag = bool(fields[7] and fields[8] and not fields[9])
        labels[symbol, cut] = fiscal(*fields[:7]), flag
        calendar[symbol].append(cut)
    require(len(labels) == 253720 and len(calendar) == 2926, "Different issuer months")
    checks, complete, alerts, proposals = Counter(), Counter(), Counter(), Counter()
    evidence, signatures, cases = {}, set(), []
    by_period = Counter()
    late = {k: Counter() for k in SOURCES}
    reference = iter(ordered_detail(db.execute(HISTORY)))
    next_detail = next(reference, None)
    history = sha256()
    for code, cuts in calendar.items():
        entries = tables[code]
        final = terminal(entries)
        for cut, state in snapshots(entries, cuts):
            key = (code, cut)
            current = []
            if next_detail and next_detail[0] == key:
                current = next_detail[1]
                next_detail = next(reference, None)
            verify_reference(state, current)
            joined = state["joined"]
            group, proposed = labels[key]
            checked = {k: total(cells, values) for k, cells in state.items()}
            available = checked["joined"] is not None
            require(available == (group not in {"absent", "new_gap", "still_incomplete"}) and
                    (checked["1"] is not None) == (group in {"original_complete", "advanced_period", "new_gap"}),
                    "Different arithmetic availability")
            for source in SOURCES:
                complete[source] += int(checked[source] is not None)
            issue = warning(joined)
            require(not proposed or (group == CANDIDATE and not issue and available), "Changed proposal criteria")
            checks[group] += 1
            alerts[issue or "none"] += 1
            by_period[cut] += 1
            signed = {k: amount(v) if v is not None else None for k, v in checked.items()}
            identity = [code, state, signed, issue]
            signature = pin(identity)
            if observe is not None:
                observe(code, cut, signature, identity)
            signatures.add(signature)
            history.update(bytes.fromhex(pin([code, cut, signature])))
            if group != "original_complete" or issue:
                evidence.setdefault(signature, identity)
                cases.append([code, cut, group, proposed, signature])
                if proposed:
                    proposals[code] += 1
            # This deliberately uses the final development version. No output can enter an identity or a case.
            for source in SOURCES:
                late[source].update(later_effect(state[source], checked[source], final[source], values, cut))
    require(next_detail is None and len(by_period) == 108 and sum(checks.values()) == 253720
            and complete == {"1": 247445, "joined": 253480}
            and alerts == {"none": 234652, "different": 18925, "ambiguous": 143}
            and sum(proposals.values()) == 3694 and checks["absent"] == 71, "Changed dated evidence coverage")
    counts = dict(issuers=len(calendar), months=len(labels), complete=complete, classifications=checks, alerts=alerts,
                  signatures=len(signatures), review_keys=len(cases), retained_signatures=len(evidence),
                  proposals=sum(proposals.values()), proposed_issuers=len(proposals))
    return dict(history=history.hexdigest(), source=DEVELOPMENT, counts=counts, records=cases,
                versions=evidence, negative_control=late, strategy_input_approved=False,
                holdout_locked=True, outcomes_examined=False, input_changes=0)


def measure(base, progress=False, *, observe=None):
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("PRAGMA temp_store=MEMORY")
        original, supplemental = base / DEFAULT.name, base / EXTRA.name
        result = replay(db, original, supplemental, base / EVIDENCE.name, "development", False)
        require(result["packet_sha256"] == DEVELOPMENT, "Changed original component replay")
        values, _ = amounts(db, original, supplemental)
        if progress:
            print(json.dumps(dict(stage="verified", distinct=len(values))), flush=True)
        return reconcile(db, values, observe=observe)


def report(base, *, save=False, progress=False):
    result = measure(base, progress)
    require(pin(result) == REGISTER, "Different release sequence")
    if save:
        persist(base / AREA / "stream", result)
    return dict(proof=REGISTER, counts=result["counts"], history=result["history"],
                negative_control=result["negative_control"], strategy_input_approved=False,
                holdout_locked=True, outcomes_examined=False, input_changes=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
