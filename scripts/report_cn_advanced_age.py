"""Dated fiscal lags and arithmetic differences among C1 advances, before any performance use."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
import json
from pathlib import Path
import sqlite3

from scripts.audit_cn_statement_timeline import persist, replay
from scripts.cn_advanced_directory import ADVANCES, FOLDER
from scripts.cn_release_stream import amount, day, roles, total
from scripts.report_cn_advanced_periods import PERIODIC
from scripts.report_cn_comparative_alerts import DEFAULT, DEVELOPMENT, EVIDENCE, EXTRA, amounts, pin, require
from scripts.report_cn_dated_repairs import AREA, STREAM, load
from scripts.report_cn_terminal_control import BUILD

REFERENCE = "80f7ef96ffe137c9312ed5c32efe41c7fbb9afc0518d37d520e4bf3f95c0d6fc"
SQL = """
SELECT m.c,m.cut,m.src,count(*),
       MAX(CASE WHEN role='current' THEN m.p END),
       MAX(CASE WHEN role='current' THEN stamp END),
       MAX(CASE WHEN stamp>=m.cut OR m.p>=stamp THEN 1 ELSE 0 END),
       CASE WHEN count(a.fen)=count(*)
            THEN SUM(CASE WHEN role='interim' THEN -a.fen ELSE a.fen END) END,
       CASE WHEN count(z.fen)=count(*)
            THEN SUM(CASE WHEN role='interim' THEN -z.fen ELSE z.fen END) END,
       MAX(CASE WHEN (d.d IS NOT stamp AND d.d<m.cut) OR d.d<stamp THEN 1 ELSE 0 END)
FROM detail m JOIN scoped t ON (t.c,t.cut)=(m.c,m.cut)
LEFT JOIN terminal d ON (d.c,d.kind,d.p)=(m.c,m.src,m.p)
LEFT JOIN numbers a ON a.token=m.token
LEFT JOIN numbers z ON z.token=d.token
GROUP BY m.c,m.cut,m.src ORDER BY m.c,m.cut,m.src
"""


def number(period):
    roles(day(period))
    return 4 * int(period[:4]) + int(period[4:6]) // 3


def crossing(a, b):
    require(all(v is None or type(v) is int for v in (a, b)) and (a is not None or b is not None),
            "Invalid amount comparison")
    if a is None:
        return "addition"
    if b is None:
        return "new_gap"
    if a == b:
        return "equal"
    if not a or not b:
        return "zero"
    if (a < 0) != (b < 0):
        return "opposite"
    return "same_sign"


def ages(cut, original, updated):
    p, t = original
    q, s = updated
    delta = number(q) - number(p)
    require(delta > 0 and p < day(t) < day(cut) and q < day(s) < cut, "Wrong period or actual date")
    def interval(a, b):
        return (date.fromisoformat(a) - date.fromisoformat(b)).days
    return dict(quarters=delta, old_age=interval(cut, p), new_age=interval(cut, q), age_saved=interval(q, p),
                old_release_age=interval(cut, t), new_release_age=interval(cut, s),
                order="later" if t < s else "earlier" if t > s else "same")


def snapshot(db, values, cases):
    db.executescript(BUILD)
    db.executemany("INSERT INTO numbers VALUES (?,?)", values.items())
    db.execute("CREATE TEMP TABLE scoped(c TEXT,cut TEXT,PRIMARY KEY(c,cut)) WITHOUT ROWID")
    db.executemany("INSERT INTO scoped VALUES(?,?)", [(r[0], r[1]) for r in cases])
    result = {}
    for c, cut, src, n, p, stamp, bad, known, terminal, invalid in db.execute(SQL):
        require(n == len(roles(p)) and src in ("1", "joined") and not bad and not invalid
                and (c, cut, src) not in result, "Inconsistent SQL evidence")
        result[c, cut, src] = ((p, stamp), known, terminal)
    require(len(result) == 2 * len(cases), "Incomplete SQL history")
    return result


def compare(record, versions, values, checks):
    code, cut, history, digest, degree, parts = record
    entry = versions[digest]
    issuer, state, signed, warning = entry
    require(issuer == code and pin(entry) == digest and history in ADVANCES, "Changed issuer state")
    terms, sums = [], []
    for src in ("1", "joined"):
        dated, sql, last = checks.pop((code, cut, src))
        if src == "joined":
            terminal = last
        data = state[src]
        known = total(data, values)
        require(dated == tuple(data[0][1:3]) and known == sql
                and signed[src] == (amount(known) if known is not None else None), "Different signed or dated inputs")
        terms.append(dated)
        sums.append(known)
    require({r[0]: r[1:4] for r in state["joined"] if r[2]} == {k: v[:3] for k, v in parts.items()},
            "Public release keys differ")
    result = crossing(*sums)
    require((result == "addition") == (history == "new_period_addition")
            and (result == "new_gap") == (history == "new_gap"), "Unexpected fiscal completeness")
    chronology = ages(cut, *terms)
    dated = dict(code=code, cutoff=cut, periods=[v[0] for v in terms], dates=[v[1] for v in terms],
                 state=digest, history=history, group=degree, title=parts["current"][3], warning=warning,
                 difference=result, **chronology)
    # Deliberately invalid terminal use is kept separate from every historical record.
    return dated, crossing(sums[1], terminal)


def distribution(values):
    points = sorted(values)
    n = len(points)
    require(n > 0, "No periods to measure")
    return [points[0], points[(n - 1) // 2], points[n // 2], points[-1]]


def profile(rows):
    return dict(months=len(rows), issuers=len({r["code"] for r in rows}),
                cutoffs=len({r["cutoff"] for r in rows}), states=len({r["state"] for r in rows}),
                transitions=len({(r["code"], *r["periods"]) for r in rows}),
                periods=Counter(str(r["quarters"]) for r in rows), order=Counter(r["order"] for r in rows),
                original=distribution(r["old_age"] for r in rows), updated=distribution(r["new_age"] for r in rows),
                difference_days=distribution(r["age_saved"] for r in rows),
                original_release=distribution(r["old_release_age"] for r in rows),
                updated_release=distribution(r["new_release_age"] for r in rows),
                effects=Counter(r["difference"] for r in rows), titles=Counter(r["title"] for r in rows),
                groups=Counter(r["group"] for r in rows), warnings=Counter(r["warning"] or "none" for r in rows))


def reconcile(db, cases, stream, values, *, save_to=None):
    results = snapshot(db, values, cases)
    groups, controls = defaultdict(list), defaultdict(Counter)
    for case in cases:
        dated, final = compare(case, stream["versions"], values, results)
        tags = ["all", dated["history"], dated["group"], "title_" + dated["title"]]
        if dated["warning"]:
            tags.append("comparative")
        if dated["difference"] == "opposite":
            tags.append("opposite")
        for tag in set(tags):
            groups[tag].append(dated)
            controls[tag][final] += 1
    require(not results and Counter(r["history"] for r in groups["all"]) == ADVANCES
            and controls["all"]["addition"] == 37 and controls["all"]["opposite"] == 164,
            "Different terminal changes or incomplete history")
    if save_to is not None:
        require(pin(groups["all"]) == "0247151d6c63cc54f19e540defb3492264088aedd1a2c351c6957d1912783aa3",
                "Changed dated evidence")
        key = persist(save_to, dict(records=groups["all"], strategy_input_approved=False, outcomes_examined=False,
                                    holdout_locked=True, input_changes=0))
        require(key == REFERENCE, "Unexpected dated evidence")
    return dict(histories={k: profile(g) for k, g in groups.items()}, dated=pin(groups["all"]),
                negative=controls, proofs=[PERIODIC, STREAM], holdout_locked=True, strategy_input_approved=False,
                outcomes_examined=False, input_changes=0)


def measure(base, *, save=False):
    cases = load(base / FOLDER / "evidence", PERIODIC)["records"]
    stream = load(base / AREA / "stream", STREAM)
    require([(c, d, h, v) for c, d, h, v, *_ in cases] ==
            [(c, d, h, v) for c, d, h, _, v in stream["records"] if h in ADVANCES], "Changed case history")
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("PRAGMA temp_store=MEMORY")
        original, supplemental = base / DEFAULT.name, base / EXTRA.name
        review = replay(db, original, supplemental, base / EVIDENCE.name, "development", False)
        require(review["packet_sha256"] == DEVELOPMENT, "Changed original history")
        values, _ = amounts(db, original, supplemental)
        return reconcile(db, cases, stream, values, save_to=base / FOLDER / "ages" if save else None)


PROOF = "c5ccba5a51e1c27ada6492c8a8796d136fb430a7bb3d7fb4ce45b2bfda428c29"


def report(base, *, save=False):
    data = measure(base, save=save)
    require(pin(data) == PROOF, "Changed fiscal advance assessment")
    return dict(proof=PROOF, **data)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
