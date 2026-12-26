"""Count signed comparative differences across the development archive. No prices, scores or changes."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from deepstock.data.cn_panel import Archive
from scripts.audit_cn_statement_timeline import persist, replay, verify_scope
from scripts.capture_cn_panel_inputs import DEFAULT, reference, requests_for
from scripts.capture_cn_statement_versions import EXTRA, TYPES, request
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_filing_checks import ISSUER_SHA
from scripts.report_cn_panel_admission import verified_manifests
from scripts.report_cn_statement_evidence import require
from scripts.report_cn_vintage_bridge import EVIDENCE

DEVELOPMENT = "a3443d814e192777a98d1a2d3ab5291f0da5ce6d32ddaae36d9e3a63b35b15e8"
PRECISION_KEY = ("600848.SH", "4", "20160331", "20170428")
FRACTION = "f63b32be4d28d89c3acdfb7330709fce2631f1b3f67f3c329bdae14906bad9b9"
MISMATCH = """
SELECT d.c, d.cut, d.role, d.p, d.stamp, d.token, d.later_date, d.later_value,
       x.p AS current_period, x.stamp AS current_stamp,
       CASE WHEN s.missing>0 THEN 'prior_gap' ELSE 'previously_available' END AS origin
FROM detail d INNER JOIN summary j ON j.c=d.c AND j.cut=d.cut AND j.src=d.src
              INNER JOIN summary s ON s.c=d.c AND s.cut=d.cut AND s.src='1'
              INNER JOIN detail x ON x.c=d.c AND x.cut=d.cut AND x.src=d.src AND x.role='current'
WHERE d.src='joined' AND j.conflict=0 AND j.missing=0
  AND d.later_date>=d.stamp AND d.later_value IS NOT d.token ORDER BY d.c,d.cut,d.role
"""


def signed(archive, req, expected, typ, numbers, fine, row_counts):
    """Reparse raw decimal literals before any arithmetic. Receipts were verified by the replay."""
    receipt = json.loads((archive.root / "requests" / "income" / (req.key + ".json")).read_bytes())
    body = gzip.decompress((archive.root / "native" / "income" / (req.key + ".json.gz")).read_bytes())
    require(receipt["version"] == expected and receipt["request"] == req.body and
            sha256(body).hexdigest() == receipt["response_sha256"], "Unverified exact decimal input")
    source = json.loads(body, parse_float=Decimal)["data"]
    for row in source["items"]:
        r = dict(zip(source["fields"], row, strict=True))
        c, p, d = r["ts_code"], r["end_date"], r["f_ann_date"]
        require(c == req.params["ts_code"] and str(r["report_type"]) == typ, "Different source class")
        if not d or d > "20201231" or p >= d or p[4:] not in ("0331", "0630", "0930", "1231"):
            continue
        row_counts[typ] += 1
        v = r["n_income_attr_p"]
        if v is None:
            continue
        n = Decimal(v) * 100
        require(n.is_finite(), "Invalid source number")
        if n != int(n):
            fine.append(((c, typ, p, d), sha256(str(v).encode()).hexdigest()))
            continue
        token = amount(int(n))
        require(numbers.setdefault(token, int(n)) == int(n), "Different signed arithmetic")


def amounts(db, source, target):
    original, added = Archive(source), Archive(target)
    days, names, refs = reference(original, "development")
    base, meta = verified_manifests(source, "development", ["issuers"], days, names, refs)
    require(meta["issuers"]["versions_sha256"] == ISSUER_SHA, "Wrong master earnings views")
    other = verify_scope(target, "development")
    values, fine, totals = {}, [], Counter()
    for req in requests_for("issuers", "development", days, names):
        if req.api != "income":
            continue
        signed(original, req, base[req.key], "1", values, fine, totals)
        for kind in TYPES:
            r = request(req.params["ts_code"], kind)
            signed(added, r, other[r.key], kind, values, fine, totals)
    require(fine == [(PRECISION_KEY, FRACTION)], "Unexpected raw sub-fen evidence")
    observed = dict(db.execute("SELECT kind,count(*) FROM stream WHERE kind IN ('1','4','5') GROUP BY kind"))
    require(totals == observed, "Different scope in the independent decimal read")
    tokens = {r[0] for r in db.execute("SELECT DISTINCT token FROM stream WHERE kind IN ('1','4','5') "
                                     "AND token NOT IN ('-','!')")}
    require(tokens == values.keys(), "Decimal literals and version identities differ")
    return values, totals


def variation(old, new):
    require(type(old) is int and type(new) is int and old != new, "Expected two different signed amounts in fen")
    gap = abs(old - new)
    result = Counter(different=1)
    result["one_fen" if gap == 1 else "through_100_yuan" if gap <= 10000 else "above_100_yuan"] += 1
    result["opposite_sign"] += int(old * new < 0)
    result["to_or_from_zero"] += int(old == 0 or new == 0)
    result["nonzero_prior"] += int(old != 0)
    result["over_ten_percent"] += int(old != 0 and 10 * gap > abs(old))
    return result


def review(db, values):
    db.execute("CREATE INDEX components_by_role ON detail(c,cut,src,role)")
    db.row_factory = sqlite3.Row
    seen, unique, monthly, cases = set(), {}, defaultdict(set), []
    role, year, magnitude, distinct, clock = (defaultdict(Counter) for _ in range(5))
    for r in db.execute(MISMATCH):
        code, cut, role_name = r["c"], r["cut"], r["role"]
        t = r["later_date"]
        require((code, cut, role_name) not in seen and r["stamp"] <= t < cut, "Wrong comparison clock")
        seen.add((code, cut, role_name))
        ambiguous = r["later_value"] in ("?", "-", "!")
        status = "ambiguous" if ambiguous else "different"
        monthly[r["origin"], code, cut].add(status)
        role[role_name][status] += 1
        year[r["p"][:4]][status] += 1
        key = (code, r["p"], r["stamp"], r["token"], t, r["later_value"])
        flags = Counter(ambiguous=1) if ambiguous else variation(values[r["token"]], values[r["later_value"]])
        magnitude[r["origin"]].update(flags)
        if key not in unique:
            distinct[role_name].update(flags)
            unique[key] = role_name
        require(unique[key] == role_name, "Repeated version in a different accounting role")
        cur = r["current_stamp"]
        clock[status]["before_current" if t < cur else "with_current" if t == cur else "after_current"] += 1
        clock[status]["same_as_prior"] += int(t == r["stamp"])
        cases.append([*key, cut, role_name, r["current_period"], cur, r["origin"]])
    by_month = defaultdict(Counter)
    for (origin, _, _), flags in monthly.items():
        by_month[origin]["ambiguous" if "ambiguous" in flags else "different"] += 1
        by_month[origin]["both"] += int(len(flags) == 2)
    require(by_month["previously_available"]["different"] == 18416
            and by_month["previously_available"]["ambiguous"] == 143
            and by_month["prior_gap"]["different"] == 509 and not by_month["prior_gap"]["ambiguous"]
            and len(cases) == len(monthly) == 19068,
            "Monthly comparative reconciliation failed")
    return dict(monthly=by_month, role=role, fiscal_year=year, components=magnitude, distinct=distinct,
                unique_versions=len(unique), clocks=clock, affected_issuers=len({r[0] for r in unique})), cases


def report(source=DEFAULT, target=EXTRA, evidence=EVIDENCE, save=False):
    db = sqlite3.connect(":memory:")
    try:
        db.execute("PRAGMA temp_store=MEMORY")
        original = replay(db, source, target, evidence, "development", False)
        require(original["packet_sha256"] == DEVELOPMENT, "Unexpected statement timelines")
        numbers, totals = amounts(db, source, target)
        result, rows = review(db, numbers)
    finally:
        db.close()
    packet = dict(records=rows, original=DEVELOPMENT, strategy_input_approved=False, holdout_locked=True,
                  returns_examined=False)
    if save:
        persist(target / "review", packet)
    return dict(result, raw_rows=dict(totals), source=DEVELOPMENT, packet_sha256=pin(packet),
                strategy_input_approved=False, holdout_locked=True, returns_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save-register", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(*(args.base / root.name for root in (DEFAULT, EXTRA, EVIDENCE)), args.save_register),
                     sort_keys=True))
