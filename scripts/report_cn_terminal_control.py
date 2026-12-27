"""Independent SQL negative control. Final development versions are never exposed as historical records."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from scripts.audit_cn_statement_timeline import replay
from scripts.report_cn_comparative_alerts import DEVELOPMENT, EVIDENCE, EXTRA, DEFAULT, amounts, pin, require
from scripts.report_cn_dated_repairs import AREA, REGISTER as REPAIRS, STREAM, load

PROOF = "3fdec00fcb6539a7d1e0f50617530523549930a4444b638429bae57e4a595820"
BUILD = """
CREATE TEMP TABLE numbers(token TEXT PRIMARY KEY, fen INTEGER NOT NULL CHECK(typeof(fen)='integer')) WITHOUT ROWID;
CREATE TEMP TABLE terminal AS
  SELECT c, kind, p, d, token FROM (
     SELECT c, kind, p, d, token, row_number() OVER(PARTITION BY c, kind, p ORDER BY d DESC) choice
     FROM versions WHERE kind IN ('1','joined')
  ) WHERE choice = 1;
CREATE UNIQUE INDEX last_release ON terminal(c,kind,p);
"""

CHECK = """
WITH changed AS (
 SELECT m.c, m.cut, m.src, m.role, m.p, m.stamp, m.token,
        t.d AS published, t.token AS last_token,
        CASE WHEN m.role='interim' THEN -1 ELSE 1 END AS weight,
        a.fen AS before, z.fen AS after
 FROM detail m
 LEFT JOIN terminal t ON (t.c,t.kind,t.p)=(m.c,m.src,m.p)
 LEFT JOIN numbers a ON a.token=m.token
 LEFT JOIN numbers z ON z.token=t.token
)
SELECT c,cut,src,count(*),
   SUM(CASE WHEN stamp>=cut OR published<stamp OR
                  (published IS NOT stamp AND published<cut) OR
                  (length(token)=64 AND before IS NULL) OR
                  (length(last_token)=64 AND after IS NULL) THEN 1 ELSE 0 END),
   CASE WHEN count(before)=count(*) THEN SUM(weight*before) END,
   CASE WHEN count(after)=count(*) THEN SUM(weight*after) END,
   SUM(published IS NOT stamp),
   SUM(last_token IS NOT token),
   MAX(CASE WHEN last_token IS NOT token AND role='annual' THEN 1 ELSE 0 END),
   MAX(CASE WHEN last_token IS NOT token AND role='current' THEN 1 ELSE 0 END),
   MAX(CASE WHEN last_token IS NOT token AND role='interim' THEN 1 ELSE 0 END),
   MIN(CASE WHEN published IS NOT stamp THEN published END),
   MAX(CASE WHEN published IS NOT stamp THEN published END),
   MAX(CASE WHEN stamp IS NULL THEN published END)
FROM changed GROUP BY c,cut,src ORDER BY c,cut,src
"""

REVISIONS = """
SELECT m.c, m.cut, m.src, m.role, m.p, m.stamp, m.token, t.d, t.token
  FROM detail m JOIN terminal t ON (t.c,t.kind,t.p)=(m.c,m.src,m.p)
  WHERE t.d>=m.cut ORDER BY m.c,m.cut,m.src,m.role
"""


def alternative(before, after, revised, different):
    if before is None:
        return "still_incomplete" if after is None else "would_fill"
    if after is None:
        return "would_lose"
    if before != after:
        require(different, "Changed total without component changes")
        return "different_total"
    if different:
        require(different >= 2, "A single changed amount cannot cancel")
        return "offsetting"
    return "same_amount" if revised else "unchanged"


def changes(db, values):
    db.executescript(BUILD)
    db.executemany("INSERT INTO numbers VALUES (?,?)", values.items())
    refs = defaultdict(list)
    for c, cutoff, source, role, period, stamp, token, later, final in db.execute(REVISIONS):
        require(period < later and (not stamp or period < stamp < cutoff) and cutoff <= later <= "20201231",
                "Late-version date outside the negative control")
        refs[c, cutoff, source].append([role, period, stamp, token, later, final])
    return refs


def stats(row, revisions):
    c, cut, source, slots, invalid, first, final, n, different, annual, current, interim, lo, hi, added = row
    require(source in ("1", "joined") and slots in (1, 3) and not invalid and n == len(revisions)
            and sum(v[3] != v[5] for v in revisions) == different == annual + current + interim
            and all(x is None or type(x) is int for x in (first, final)), "Different version, period or amount")
    outcome = alternative(first, final, n, different)
    counts = Counter([outcome])
    if n:
        counts["later_version"] += 1
        require(cut <= lo <= hi <= "20201231", "Invalid terminal day")
    if different:
        counts["different_terms"] += 1
        for key, used in (("annual", annual), ("current", current), ("interim", interim)):
            if used:
                counts["role_" + key] += 1
    if outcome == "different_total":
        if (first > 0 > final) or (first < 0 < final):
            counts["opposite"] += 1
        if first == 0 or final == 0:
            counts["zero_transition"] += 1
    if outcome == "would_fill":
        require(added and added >= cut, "Missing input was not dated later")
    return counts


def labels(row, categories, alerts):
    c, cut = row[:2]
    case = categories.get((c, cut))
    status = case["status"] if case else "existing"
    history = case["history"] if case else "original_complete"
    result = ["all", "status_" + status, "history_" + history]
    if (c, cut) in alerts:
        result.append("compared")
    if status in ("two_readers", "manual", "annual_only", "other_evidence", "release_warning"):
        result.append("proposed")
    if status in ("two_readers", "manual"):
        result.append("primary")
    if status in ("later", "same_day"):
        result.append("withheld")
    return result


def count(db, values, stream, proposals):
    categories = {(x["code"], x["cutoff"]): x for x in proposals["records"]}
    alerts = {(c, d) for c, d, _, _, v in stream["records"] if stream["versions"][v][-1]}
    require(len(categories) == 8411 and len(alerts) == 19068, "Changed review populations")
    refs = changes(db, values)
    groups, dates, issuers, patterns = defaultdict(Counter), defaultdict(Counter), defaultdict(set), defaultdict(set)
    timing, affected = defaultdict(Counter), []
    base = {key: Counter() for key in ("1", "joined")}
    counts = Counter()
    for row in db.execute(CHECK):
        c, cut, source = row[:3]
        revision = refs.pop((c, cut, source), [])
        flags = stats(row, revision)
        counts[source] += 1
        base[source].update(flags)
        if source != "joined":
            continue
        for tag in labels(row, categories, alerts):
            groups[tag].update(flags)
            groups[tag]["months"] += 1
        if not revision:
            continue
        affected.append([c, cut, revision, flags])
        for label in ("later_version", "different_terms", "different_total", "opposite", "would_fill", "offsetting"):
            if not flags[label]:
                continue
            active = revision if label == "later_version" else [r for r in revision if r[3] != r[5]]
            if label == "would_fill":
                active = [r for r in active if r[2] is None]
            require(active, "Missing affected term")
            timing[label]["same_cutoff_only" if max(v[4] for v in active) == cut else
                          "mixed" if min(v[4] for v in active) == cut else "later_only"] += 1
            issuers[label].add(c)
            patterns[label].add(pin([c, active]))
            dates[label][cut] += 1
    absent = db.execute("SELECT count(*) FROM months m WHERE NOT EXISTS "
                        "(SELECT 1 FROM summary s WHERE s.c=m.c AND s.cut=m.cut)").fetchone()[0]
    for src, total in base.items():
        total["no_period"] = absent
        require(counts[src] + absent == 253720 and absent == 71 and total == stream["negative_control"][src],
                "Negative control does not reproduce the first implementation")
    require(not refs and groups["proposed"]["months"] == 3694 and groups["primary"]["months"] == 2961
            and groups["withheld"]["months"] == 143, "Missing or repeated late versions")
    totals = {k: dict(companies=len(issuers[k]), distinct_changes=len(patterns[k]), cutoffs=len(dates[k]),
                      concentration=max(dates[k].values()), timing=timing[k]) for k in sorted(issuers)}
    return dict(stream=STREAM, cases=REPAIRS, source=DEVELOPMENT, controls=base, counts=groups, distinct=totals,
                evidence=pin(affected), outcomes_examined=False, strategy_input_approved=False, input_changes=0,
                holdout_locked=True)


def measure(base):
    stream, proposals = [load(base / AREA / f, sha) for f, sha in (("stream", STREAM), ("repairs", REPAIRS))]
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("PRAGMA temp_store=MEMORY")
        origin, extra = base / DEFAULT.name, base / EXTRA.name
        source = replay(db, origin, extra, base / EVIDENCE.name, "development", False)
        require(source["packet_sha256"] == DEVELOPMENT, "Changed SQL component list")
        values = amounts(db, origin, extra)[0]
        return count(db, values, stream, proposals)


def report(base):
    result = measure(base)
    require(pin(result) == PROOF, "Changed SQL redating comparison")
    return dict(proof=PROOF, **result)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
