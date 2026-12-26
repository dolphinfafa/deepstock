"""Independent SQLite disclosure replay. Keep the private comparison register on the archive host."""
from __future__ import annotations

import argparse
from datetime import date
from decimal import Decimal
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from deepstock.data.cn_panel import Archive
from scripts.capture_cn_panel_inputs import DEFAULT, reference, requests_for
from scripts.capture_cn_statement_versions import EXTRA, SIZES, TYPES, request, records
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_filing_checks import ISSUER_SHA
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_panel_admission import verified_manifests
from scripts.report_cn_statement_evidence import (
    GAP_SHA, PAGES_SHA, REVISION_SHA, filings, read_revisions, require,
)
from scripts.report_cn_vintage_bridge import CAPTURE, EVIDENCE, PINS

FOLLOW_UP = "129a54644855fb9763a5dd572ac8fdb921db206835635b04ab1fe91016328869"
SCHEMA = """
CREATE TABLE stream(c TEXT, kind TEXT, p TEXT, d TEXT, token TEXT, warning INTEGER);
CREATE TABLE months(c TEXT, cut TEXT, PRIMARY KEY(c,cut)) WITHOUT ROWID;
"""

BUILD = """
INSERT INTO stream
  SELECT c, 'joined', p, d, token, warning FROM stream WHERE kind IN ('1','5');
CREATE TABLE versions AS
  SELECT c, kind, p, d,
         CASE WHEN (kind IN ('first','copy') AND COUNT(*)<>1) OR COUNT(DISTINCT token)<>1 THEN '?'
              ELSE MIN(token) END AS token,
         MAX(warning) AS warning
  FROM stream GROUP BY c, kind, p, d;
CREATE UNIQUE INDEX idx ON versions(c,kind,p,d);
CREATE TABLE ends AS
  SELECT c,cut,src,(SELECT MAX(v.p) FROM versions v WHERE v.c=m.c AND v.kind=s.src AND v.d<m.cut) AS p
  FROM months m CROSS JOIN (SELECT '1' AS src UNION ALL SELECT 'joined') s;
CREATE TABLE components AS
  SELECT c, cut, src, p, 'current' AS role FROM ends WHERE p IS NOT NULL
  UNION ALL SELECT c, cut, src, (CAST(substr(p,1,4) AS INTEGER)-1)||'1231', 'annual'
  FROM ends WHERE substr(p,5)<>'1231'
  UNION ALL SELECT c, cut, src, (CAST(substr(p,1,4) AS INTEGER)-1)||substr(p,5), 'interim'
  FROM ends WHERE substr(p,5)<>'1231';
CREATE TABLE detail AS
  SELECT m.*, v.d AS stamp, v.token, b.d AS base_stamp, b.token AS base_value,
         f.d AS later_date, f.token AS later_value
  FROM components m
  LEFT JOIN versions v ON (v.c,v.kind,v.p)=(m.c,m.src,m.p)
       AND v.d=(SELECT MAX(w.d) FROM versions w WHERE (w.c,w.kind,w.p)=(m.c,m.src,m.p) AND w.d<m.cut)
  LEFT JOIN versions b ON (b.c,b.kind,b.p)=(m.c,'1',m.p)
       AND b.d=(SELECT MAX(w.d) FROM versions w WHERE (w.c,w.kind,w.p)=(m.c,'1',m.p) AND w.d<m.cut)
  LEFT JOIN versions f ON (f.c,f.kind,f.p)=(m.c,'4',m.p)
       AND f.d=(SELECT MAX(w.d) FROM versions w WHERE (w.c,w.kind,w.p)=(m.c,'4',m.p) AND w.d<m.cut);
CREATE TABLE summary AS SELECT c,cut,src,MAX(p) AS p,
    SUM(stamp IS NULL OR token='-') AS missing,
    SUM(token IS '?') AS conflict,
    SUM(base_stamp IS NOT NULL AND (base_stamp IS NOT stamp OR base_value IS NOT token)) AS revised,
    SUM(CASE WHEN later_date>=stamp AND (later_value IS NOT token OR later_value IN ('?','-')) THEN 1 ELSE 0 END) AS alerts
  FROM detail GROUP BY c,cut,src;
CREATE UNIQUE INDEX s ON summary(c,cut,src);
CREATE TABLE deficits AS
  SELECT m.c,m.cut,m.p,m.role, v.d AS d5,v.token AS t5,
         a.d AS first_d,a.token AS first_val,a.warning AS first_warning,
         b.d AS last_d,b.token AS last_val,b.warning AS last_warning
  FROM detail m
  LEFT JOIN versions v ON (v.c,v.kind,v.p)=(m.c,'5',m.p)
       AND v.d=(SELECT MAX(w.d) FROM versions w WHERE (w.c,w.kind,w.p)=(m.c,'5',m.p) AND w.d<m.cut)
  LEFT JOIN versions a ON (a.c,a.kind,a.p)=(m.c,'first',m.p) AND a.d<m.cut
  LEFT JOIN versions b ON (b.c,b.kind,b.p)=(m.c,'copy',m.p)
       AND b.d=(SELECT MAX(w.d) FROM versions w WHERE (w.c,w.kind,w.p)=(m.c,'copy',m.p) AND w.d<m.cut)
  WHERE m.src='1' AND m.base_stamp IS NULL;
CREATE TABLE cover AS
  SELECT c,cut,COUNT(*) AS gaps,
         MIN(CASE WHEN length(t5)=64 THEN 1 ELSE 0 END) AS dated,
         MIN(CASE WHEN length(t5)=64 AND first_d=d5 AND first_val=t5 THEN 1 ELSE 0 END) AS earliest,
         MIN(CASE WHEN length(t5)=64 AND last_d=d5 AND last_val=t5 THEN 1 ELSE 0 END) AS recent,
         MIN(CASE WHEN length(t5)=64 AND last_d=d5 AND last_val=t5 AND last_warning=0 THEN 1 ELSE 0 END) AS clean,
         MIN(CASE WHEN length(t5)=64 AND last_d>=d5 AND last_val=t5 AND last_warning=0 THEN 1 ELSE 0 END) AS aligned,
         MIN(CASE WHEN length(last_val)=64 AND last_warning=0 THEN 1 ELSE 0 END) AS readable,
         MAX(CASE WHEN d5 IS NULL THEN 1 ELSE 0 END) AS absent
  FROM deficits GROUP BY c,cut;
CREATE TABLE bridge AS
  SELECT m.*, s.p AS base_period,j.p AS new_period,j.conflict,j.missing,j.revised,j.alerts,
         (s.p=j.p AND j.conflict=0 AND j.missing=0 AND j.revised=0) AS added_only
  FROM cover m JOIN summary s ON s.c=m.c AND s.cut=m.cut AND s.src='1'
               JOIN summary j ON j.c=m.c AND j.cut=m.cut AND j.src='joined';
"""


def amount_token(value):
    if value is None:
        return "-"
    scaled = Decimal(str(value)).scaleb(2)
    require(scaled.is_finite() and scaled == int(scaled), "Unrepresentable consolidated amount")
    return sha256(str(int(scaled)).encode("ascii")).hexdigest()


def load_rows(code, typ, rows):
    for r in rows:
        require(r["ts_code"] == code and str(r["report_type"]) == typ, "Wrong comparison class")
        d = r.get("f_ann_date")
        if not d or d > "20201231":
            continue
        p = r["end_date"]
        if p[4:] not in ("0331", "0630", "0930", "1231") or date.fromisoformat(p) >= date.fromisoformat(d):
            continue
        value = r["n_income_attr_p"]
        decimal = Decimal(str(value)) if typ == "4" and type(value) in (float, int) else None
        if decimal is not None and decimal.is_finite() and decimal.normalize().as_tuple().exponent < -2:
            # Preserve the comparison as adverse evidence, including a same-day competing value.
            token = "!"
        else:
            token = amount_token(value)
        yield code, typ, p, d, token, 0


def public_rows(first, extra):
    for (code, period), row in first.items():
        for i, r in enumerate([row, *extra.get((code, period), [])]):
            warning = int(r["state"] in ("cancelled", "previous"))
            for typ in (("first", "copy") if not i else ("copy",)):
                yield code, typ, period, r["publication"], r["amount_sha256"] or "-", warning


def count(db, sql):
    columns = db.execute(sql)
    row = columns.fetchone()
    return {entry[0]: value for entry, value in zip(columns.description, row, strict=True)}


def statistics(db):
    totals = count(db, """
        SELECT COUNT(*) AS all_months, SUM(s.p IS NULL) AS no_publication,
           SUM(s.missing>0) AS original_incomplete, SUM(s.conflict>0) AS original_conflicts,
           SUM(s.missing=0 AND s.conflict=0) AS original_complete,
           SUM(j.p IS NULL) AS joint_no_publication, SUM(j.missing>0) AS joint_incomplete,
           SUM(j.conflict>0) AS joint_conflicts, SUM(j.missing=0 AND j.conflict=0) AS joint_complete,
           SUM(s.missing=0 AND s.conflict=0 AND j.p>s.p) AS complete_new_period,
           SUM(s.missing=0 AND s.conflict=0 AND j.missing>0) AS complete_to_missing
        FROM months m LEFT JOIN summary s ON s.c=m.c AND s.cut=m.cut AND s.src='1'
        LEFT JOIN summary j ON j.c=m.c AND j.cut=m.cut AND j.src='joined'""")
    summary = count(db, """
        SELECT COUNT(*) AS months, SUM(gaps) AS components, SUM(dated) AS dated,
               SUM(earliest) AS earliest, SUM(recent) AS recent, SUM(clean) AS clean,
               SUM(added_only) AS same_period_added_only, SUM(new_period>base_period) AS period_changed,
               SUM(clean AND added_only AND alerts=0) AS screened,
               SUM(clean AND added_only AND alerts>0) AS different_comparison,
               SUM(clean AND added_only=0) AS not_added_only,
               SUM(aligned AND NOT clean AND added_only AND alerts=0) AS same_value_later_copy,
               SUM(readable AND added_only AND alerts=0 AND NOT aligned) AS readable_other,
               SUM(missing>0) AS incomplete_after, SUM(absent AND missing=0) AS absent_but_other_period
        FROM bridge""")
    return totals, summary


def register(db):
    """Keep date and amount fingerprints, including failures. No raw currency amounts or scores."""
    query = db.execute("""
       SELECT g.*,b.base_period,b.new_period,b.missing,b.conflict,b.revised,b.alerts,b.added_only,
              b.earliest,b.recent,b.clean,b.aligned,(b.clean AND b.added_only AND b.alerts=0) AS screened
       FROM deficits g JOIN bridge b ON g.c=b.c AND g.cut=b.cut ORDER BY g.c,g.cut,g.role""")
    return {"columns": [k[0] for k in query.description], "records": [list(r) for r in query]}


def review_keys(db):
    """Isolate unresolved periods and same-release comparative warnings from the priority run."""
    def data(statement):
        return [list(r) for r in db.execute(statement)]

    rem = data("""SELECT d.c,d.p,group_concat(d.cut),v.d,v.token,v.warning
        FROM detail d LEFT JOIN versions v ON v.c=d.c AND v.p=d.p AND v.kind='first'
        WHERE src='joined' AND stamp IS NULL AND (v.d IS NULL OR v.d<d.cut)
        GROUP BY d.c,d.p ORDER BY d.c,d.p""")
    for row in rem:
        row[2] = ",".join(sorted(row[2].split(",")))
    alerts = data("""SELECT d.c,d.p,d.stamp,d.token,d.later_date,d.later_value,x.p,x.token,
        count(*),min(x.cut),max(x.cut)
        FROM detail d JOIN bridge b ON b.c=d.c AND b.cut=d.cut
        JOIN detail x ON x.c=b.c AND x.cut=b.cut AND x.src='joined' AND x.role='current'
        WHERE d.src='joined' AND b.clean AND b.added_only AND b.alerts>0 AND d.later_date>=d.stamp
        AND d.later_value IS NOT d.token
        GROUP BY d.c,d.p,d.stamp,d.token,d.later_date,d.later_value,x.p,x.token
        ORDER BY d.c,d.p,d.later_date""")
    results = dict(remaining=rem, alerts=alerts)
    require(pin(results) == FOLLOW_UP, "Different publication follow-up")
    return results


def persist(target, packet):
    require(packet.get("strategy_input_approved") is False, "No panel writes")
    target.mkdir(exist_ok=True, parents=True)
    key = pin(packet)
    name = target / (key + ".json.gz")
    if not name.exists():
        content = (json.dumps(packet, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n").encode()
        temp = name.with_suffix(".temp")
        with temp.open("xb") as f:
            f.write(gzip.compress(content, mtime=0))
        temp.replace(name)
    require(json.loads(gzip.decompress(name.read_bytes())) == packet, "Invalid private review register")
    return key


def verify_scope(target, scope):
    saved = json.loads((target / "manifests" / (scope + ".json")).read_bytes())
    require(scope in PINS and saved["scope"] == scope and saved["complete"] is True and saved["commit"] == CAPTURE
            and saved["strategy_input_approved"] is False and saved["base_sha256"] == ISSUER_SHA
            and saved["priority_sha256"] == GAP_SHA and pin(saved["versions"]) == PINS[scope],
            "Unexpected supplemental request map")
    return saved["versions"]


def replay(db, source, target, evidence, scope, save):
    saved = verify_scope(target, scope)
    archive = Archive(source)
    supp = Archive(target)
    days, names, refs = reference(archive, "development")
    versions, pins = verified_manifests(source, "development", ["issuers"], days, names, refs)
    require(pins["issuers"]["versions_sha256"] == ISSUER_SHA, "Unexpected base project capture")
    lookup = {r["ts_code"]: r for r in names}
    cutoffs = sorted(days[i] for i, label in calendar_slots(days).items() if label == "month_end")
    # The captured request map identifies the issuer scope, independent of the old gap detector.
    months, seen = [], set()
    db.executescript(SCHEMA)
    for req in requests_for("issuers", "development", days, names):
        if req.api != "income":
            continue
        c = req.params["ts_code"]
        if request(c, "5").key not in saved:
            continue
        listing = lookup[c]
        for d in cutoffs:
            if d < (listing["delist_date"] or "99991231") and (
                    date.fromisoformat(d) - date.fromisoformat(listing["list_date"])).days >= 365:
                months.append((c, d))
        old, version = archive.read(req)
        require(versions[req.key] == version and c not in seen, "Wrong original versions")
        seen.add(c)
        db.executemany("INSERT INTO stream VALUES (?,?,?,?,?,?)", load_rows(c, "1", old))
        for t in TYPES:
            r = request(c, t)
            data, v = records(supp, r, offline=True)
            require(saved[r.key] == v, "Unpinned supplemental input")
            db.executemany("INSERT INTO stream VALUES (?,?,?,?,?,?)", load_rows(c, t, data))
    require(len(seen) == SIZES[scope] and len(saved) == 2 * len(seen), "Wrong issuer scope")
    db.executemany("INSERT INTO months VALUES (?,?)", months)
    first = filings(evidence=evidence)
    other = read_revisions(first, evidence=evidence)
    db.executemany("INSERT INTO stream VALUES (?,?,?,?,?,?)", public_rows(first, other))
    db.executescript(BUILD)
    totals, summary = statistics(db)
    details = register(db)
    require(summary["months"] == totals["original_incomplete"] == 6204
            and summary["components"] == len(details["records"]) == 6228, "Wrong original deficiency counts")
    if scope == "development":
        bad = db.execute("SELECT c,kind,p,d FROM stream WHERE token='!'").fetchall()
        require(bad == [("600848.SH", "4", "20160331", "20170428")], "Different sub-fen evidence")
        require(totals["all_months"] == 253720 and totals["no_publication"] == 71
                and totals["original_complete"] == 247445, "Wrong original development population")
    version = dict(original=ISSUER_SHA, supplemental=PINS[scope], first=PAGES_SHA, additional=REVISION_SHA,
                   scope=scope, strategy_input_approved=False, outcomes_examined=False, holdout_locked=True)
    if scope == "priority":
        subset = review_keys(db)
        path = target / "review" / (FOLLOW_UP + ".json")
        if save:
            path.parent.mkdir(exist_ok=True)
            if not path.exists():
                from deepstock.data.store import write_json
                write_json(path, subset)
            require(json.loads(path.read_bytes()) == subset, "Changed follow-up records")
    if save:
        persist(target / "review", {**version, **details})
    return {**version, "monthly": totals, "gap_check": summary, "register_sha256": pin(details),
            "packet_sha256": pin({**version, **details})}


def report(source=DEFAULT, target=EXTRA, evidence=EVIDENCE, scope="development", save=False):
    db = sqlite3.connect(":memory:")
    try:
        db.execute("PRAGMA temp_store=MEMORY")
        return replay(db, source, target, evidence, scope, save)
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=DEFAULT.parent)
    parser.add_argument("--scope", choices=SIZES, default="development")
    parser.add_argument("--save-register", action="store_true", help="Save a local exception table with amount hashes")
    args = parser.parse_args()
    print(json.dumps(report(*(args.base / f.name for f in (DEFAULT, EXTRA, EVIDENCE)), args.scope, args.save_register),
                     sort_keys=True, allow_nan=False))
